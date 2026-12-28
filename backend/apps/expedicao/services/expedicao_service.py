"""Serviços Expedição/Logística — Fase 1B.1 (máquina de estados, eventos, auditoria e guardas NF-e)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.auditoria.servico import registrar_expedicao, snapshot_expedicao
from apps.comercial.models import (
    FaturamentoPedidoVenda,
    ItemPedidoCompra,
    ItemPedidoVenda,
    PedidoCompra,
    PedidoVenda,
)
from apps.expedicao.models import (
    CanhotoEntrega,
    Expedicao,
    ExpedicaoEvento,
    ItemExpedicao,
    StatusCanhoto,
    StatusExpedicao,
    TipoEventoExpedicao,
    TipoOperacaoExpedicao,
)
from apps.fiscal.models import AlocacaoAtendimento, CTeEntrada, ItemNFeSaida, NFeEntrada, NFeSaida
from apps.produtos.models import Produto


class ExpedicaoErro(ValueError):
    pass


_STATUS_TERMINAIS = frozenset(
    {
        StatusExpedicao.ENTREGUE_CLIENTE,
        StatusExpedicao.CANCELADO,
    },
)

TRANSICOES_STATUS_VALIDAS: dict[str, tuple[str, ...]] = {
    StatusExpedicao.RASCUNHO: (
        StatusExpedicao.AGUARDANDO_SEPARACAO,
        StatusExpedicao.AGUARDANDO_RETIRADA_FORNECEDOR,
        StatusExpedicao.MOTORISTA_ENVIADO,
        StatusExpedicao.CHEGOU_LOCAL,
        StatusExpedicao.EM_TRANSITO,
        StatusExpedicao.OCORRENCIA,
        StatusExpedicao.CANCELADO,
    ),
    StatusExpedicao.AGUARDANDO_SEPARACAO: (
        StatusExpedicao.AGUARDANDO_RETIRADA_FORNECEDOR,
        StatusExpedicao.MOTORISTA_ENVIADO,
        StatusExpedicao.CHEGOU_LOCAL,
        StatusExpedicao.EM_TRANSITO,
        StatusExpedicao.ENTREGUE_TRANSPORTADORA,
        StatusExpedicao.ENTREGUE_CLIENTE,
        StatusExpedicao.OCORRENCIA,
        StatusExpedicao.CANCELADO,
    ),
    StatusExpedicao.AGUARDANDO_RETIRADA_FORNECEDOR: (
        StatusExpedicao.MOTORISTA_ENVIADO,
        StatusExpedicao.CHEGOU_LOCAL,
        StatusExpedicao.RETIRADO_FORNECEDOR,
        StatusExpedicao.EM_TRANSITO,
        StatusExpedicao.OCORRENCIA,
        StatusExpedicao.CANCELADO,
    ),
    StatusExpedicao.MOTORISTA_ENVIADO: (
        StatusExpedicao.CHEGOU_LOCAL,
        StatusExpedicao.RETIRADO_FORNECEDOR,
        StatusExpedicao.EM_TRANSITO,
        StatusExpedicao.ENTREGUE_TRANSPORTADORA,
        StatusExpedicao.ENTREGUE_CLIENTE,
        StatusExpedicao.OCORRENCIA,
        StatusExpedicao.CANCELADO,
    ),
    StatusExpedicao.CHEGOU_LOCAL: (
        StatusExpedicao.RETIRADO_FORNECEDOR,
        StatusExpedicao.EM_TRANSITO,
        StatusExpedicao.ENTREGUE_TRANSPORTADORA,
        StatusExpedicao.ENTREGUE_CLIENTE,
        StatusExpedicao.OCORRENCIA,
        StatusExpedicao.CANCELADO,
    ),
    StatusExpedicao.RETIRADO_FORNECEDOR: (
        StatusExpedicao.EM_TRANSITO,
        StatusExpedicao.ENTREGUE_TRANSPORTADORA,
        StatusExpedicao.ENTREGUE_CLIENTE,
        StatusExpedicao.OCORRENCIA,
        StatusExpedicao.CANCELADO,
    ),
    StatusExpedicao.EM_TRANSITO: (
        StatusExpedicao.CHEGOU_LOCAL,
        StatusExpedicao.ENTREGUE_TRANSPORTADORA,
        StatusExpedicao.ENTREGUE_CLIENTE,
        StatusExpedicao.OCORRENCIA,
        StatusExpedicao.CANCELADO,
    ),
    StatusExpedicao.ENTREGUE_TRANSPORTADORA: (
        StatusExpedicao.EM_TRANSITO,
        StatusExpedicao.ENTREGUE_CLIENTE,
        StatusExpedicao.OCORRENCIA,
        StatusExpedicao.CANCELADO,
    ),
    StatusExpedicao.OCORRENCIA: (
        StatusExpedicao.AGUARDANDO_SEPARACAO,
        StatusExpedicao.AGUARDANDO_RETIRADA_FORNECEDOR,
        StatusExpedicao.MOTORISTA_ENVIADO,
        StatusExpedicao.CHEGOU_LOCAL,
        StatusExpedicao.RETIRADO_FORNECEDOR,
        StatusExpedicao.EM_TRANSITO,
        StatusExpedicao.ENTREGUE_TRANSPORTADORA,
        StatusExpedicao.ENTREGUE_CLIENTE,
        StatusExpedicao.CANCELADO,
    ),
    StatusExpedicao.ENTREGUE_CLIENTE: (),
    StatusExpedicao.CANCELADO: (),
}


def transicoes_permitidas_para(status_atual: str) -> list[str]:
    return list(TRANSICOES_STATUS_VALIDAS.get(status_atual, ()))


def validar_transicao_status(status_atual: str, novo_status: str) -> None:
    if novo_status not in StatusExpedicao.values:
        raise ExpedicaoErro('Status inválido.')
    if status_atual == StatusExpedicao.CANCELADO:
        raise ExpedicaoErro('Expedição cancelada não pode ter status alterado.')
    if status_atual == StatusExpedicao.ENTREGUE_CLIENTE:
        raise ExpedicaoErro('Expedição já entregue ao cliente não pode ter status alterado.')
    if status_atual == novo_status:
        return
    permitidos = TRANSICOES_STATUS_VALIDAS.get(status_atual, ())
    if novo_status not in permitidos:
        raise ExpedicaoErro(
            f'Transição de status não permitida: {status_atual} → {novo_status}.',
        )


def _validar_conferencia_itens_para_transito(expedicao: Expedicao, novo_status: str) -> None:
    """Bloqueia avanço para EM_TRANSITO quando há itens pendentes de conferência na expedição."""
    if novo_status != StatusExpedicao.EM_TRANSITO:
        return
    resumo = expedicao.itens.aggregate(
        total=Count('id'),
        pendentes=Count('id', filter=Q(conferido=False)),
    )
    total = int(resumo.get('total') or 0)
    pendentes = int(resumo.get('pendentes') or 0)
    if total > 0 and pendentes > 0:
        raise ExpedicaoErro(
            f'Não é possível avançar para Em trânsito: {pendentes} de {total} item(ns) ainda não conferido(s) na separação.',
        )


def _aplicar_timestamps_transicao(expedicao: Expedicao, novo_status: str) -> None:
    agora = timezone.now()
    if novo_status == StatusExpedicao.RETIRADO_FORNECEDOR and not expedicao.data_hora_retirada_real:
        expedicao.data_hora_retirada_real = agora
    if (
        novo_status in (StatusExpedicao.ENTREGUE_TRANSPORTADORA, StatusExpedicao.ENTREGUE_CLIENTE)
        and not expedicao.data_hora_entrega_real
    ):
        expedicao.data_hora_entrega_real = agora


def _usuario_autenticado(usuario):
    if usuario is not None and getattr(usuario, 'is_authenticated', False):
        return usuario
    return None


def _registrar_evento(
    *,
    expedicao: Expedicao,
    tipo: str,
    status_anterior: str = '',
    status_novo: str = '',
    descricao: str = '',
    dados: dict[str, Any] | None = None,
    usuario=None,
) -> ExpedicaoEvento:
    return ExpedicaoEvento.objects.create(
        expedicao=expedicao,
        tipo=tipo,
        status_anterior=status_anterior,
        status_novo=status_novo,
        descricao=descricao,
        dados=dados or {},
        usuario=_usuario_autenticado(usuario),
    )


def _dec_opcional(v: Any) -> Decimal | None:
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    s = str(v).strip().replace(',', '.')
    if not s or s.lower() in {'none', 'null', 'nan', '-'}:
        return None
    try:
        d = Decimal(s)
    except Exception as exc:
        raise ExpedicaoErro(f'Valor numérico inválido: {v!r}') from exc
    if d < 0:
        raise ExpedicaoErro('Pesos não podem ser negativos.')
    return d


def _int_opcional(v: Any, *, default: int = 0) -> int:
    if v is None:
        return default
    if isinstance(v, bool):
        return default
    s = str(v).strip()
    if not s:
        return default
    try:
        i = int(s)
    except (TypeError, ValueError) as exc:
        raise ExpedicaoErro(f'Valor inteiro inválido: {v!r}') from exc
    if i < 0:
        raise ExpedicaoErro('Volumes não podem ser negativos.')
    return i


def gerar_codigo_expedicao(*, quando: date | None = None) -> str:
    ref = quando or timezone.localdate()
    prefixo = f'EXP-{ref.strftime("%Y%m%d")}-'
    ultimo = (
        Expedicao.objects.filter(codigo__startswith=prefixo)
        .order_by('-codigo')
        .values_list('codigo', flat=True)
        .first()
    )
    seq = 1
    if ultimo:
        try:
            seq = int(str(ultimo).split('-')[-1]) + 1
        except (TypeError, ValueError):
            seq = Expedicao.objects.filter(codigo__startswith=prefixo).count() + 1
    return f'{prefixo}{seq:04d}'


_FK_FIELDS = frozenset(
    {
        'empresa',
        'cliente',
        'fornecedor',
        'transportadora',
        'pedido_venda',
        'pedido_compra',
        'faturamento',
        'nfe_saida',
        'alocacao_atendimento',
        'nfe_entrada',
        'cte_entrada',
        'motorista_usuario',
    },
)

_SKIP_PAYLOAD_FIELDS = frozenset(
    {
        'codigo',
        'id',
        'criado_por',
        'atualizado_por',
        'criado_em',
        'atualizado_em',
    },
)


def _pk_opcional(v: Any) -> int | None:
    if v is None:
        return None
    if isinstance(v, str):
        s = v.strip()
        if not s:
            return None
        try:
            pk = int(s)
        except ValueError:
            return None
        return pk if pk > 0 else None
    try:
        pk = int(v)
    except (TypeError, ValueError):
        return None
    return pk if pk > 0 else None


def _payload_para_campos(payload: dict[str, Any]) -> dict[str, Any]:
    """Mapeia FKs recebidas como PK (`cliente: 1`) para `cliente_id`."""
    campos: dict[str, Any] = {}
    for k, v in payload.items():
        if k in _SKIP_PAYLOAD_FIELDS:
            continue
        base = k[:-3] if k.endswith('_id') else k
        if base in _FK_FIELDS:
            if base == 'empresa' and _pk_opcional(v) is None:
                # Empresa é obrigatória: vazio não limpa nem força null —
                # criação resolve por herança/ativa/default, update mantém.
                continue
            campos[f'{base}_id'] = _pk_opcional(v)
            continue
        if hasattr(Expedicao, k):
            campos[k] = v
    return campos


def _aplicar_campos(expedicao: Expedicao, payload: dict[str, Any]) -> None:
    for k, v in _payload_para_campos(payload).items():
        setattr(expedicao, k, v)


def _tem_vinculo_operacional(dados: dict[str, Any]) -> bool:
    chaves = (
        'cliente',
        'cliente_id',
        'fornecedor',
        'fornecedor_id',
        'pedido_venda',
        'pedido_venda_id',
        'pedido_compra',
        'pedido_compra_id',
        'faturamento',
        'faturamento_id',
        'nfe_saida',
        'nfe_saida_id',
        'alocacao_atendimento',
        'alocacao_atendimento_id',
        'nfe_entrada',
        'nfe_entrada_id',
        'cte_entrada',
        'cte_entrada_id',
    )
    for k in chaves:
        if dados.get(k):
            return True
    return False


def validar_minimo_expedicao(dados: dict[str, Any]) -> None:
    tipo = str(dados.get('tipo_operacao') or '').strip()
    if not tipo:
        raise ExpedicaoErro('Informe o tipo de operação.')
    if tipo not in TipoOperacaoExpedicao.values:
        raise ExpedicaoErro('Tipo de operação inválido.')
    status = str(dados.get('status') or StatusExpedicao.RASCUNHO).strip()
    if status not in StatusExpedicao.values:
        raise ExpedicaoErro('Status inválido.')
    if not _tem_vinculo_operacional(dados):
        raise ExpedicaoErro(
            'Informe ao menos cliente, fornecedor ou um vínculo operacional (pedido, NF-e, faturamento, etc.).',
        )


def _nfe_autorizada(nfe: NFeSaida) -> bool:
    return bool(
        nfe.efeitos_autorizacao_aplicados_em
        or nfe.autorizada_em
        or nfe.xml_autorizado
        or nfe.protocolo_autorizacao
        or nfe.status_emissao_sefaz
        in {
            NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
            NFeSaida.StatusEmissaoSefaz.AUTORIZADA_HOMOLOGACAO,
        }
        or str(nfe.status or '').strip().upper() == 'AUTORIZADA'
    )


def _nfe_cancelada(nfe: NFeSaida) -> bool:
    status_upper = str(nfe.status or '').strip().upper()
    sefaz_upper = str(nfe.status_emissao_sefaz or '').strip().upper()
    return bool(
        nfe.cancelada_em
        or status_upper in {'CANCELADA', 'CANCELADA_PRODUCAO', 'CANCELADA_HOMOLOGACAO'}
        or sefaz_upper.startswith('CANCELADA')
    )


def _nfe_homologacao(nfe: NFeSaida) -> bool:
    ambiente_lower = str(nfe.ambiente_emissao or '').strip().lower()
    sefaz_upper = str(nfe.status_emissao_sefaz or '').strip().upper()
    return bool(
        ambiente_lower == NFeSaida.AmbienteEmissao.HOMOLOGACAO
        or sefaz_upper.endswith('_HOMOLOGACAO')
    )


def _validar_nfe_saida_vinculo(nfe_saida_id: int | None) -> None:
    if not nfe_saida_id:
        return
    nfe = NFeSaida.objects.filter(pk=nfe_saida_id).first()
    if nfe is None:
        raise ExpedicaoErro('NF-e de saída não encontrada.')
    if _nfe_homologacao(nfe):
        raise ExpedicaoErro('NF-e de homologação não pode ser vinculada à expedição operacional.')
    if _nfe_cancelada(nfe):
        raise ExpedicaoErro('NF-e cancelada não pode ser vinculada à expedição.')


def sincronizar_numeracao_nfe(expedicao: Expedicao) -> None:
    if not expedicao.nfe_saida_id:
        return
    nfe = NFeSaida.objects.select_for_update().get(pk=expedicao.nfe_saida_id)
    if _nfe_autorizada(nfe) or _nfe_cancelada(nfe) or _nfe_homologacao(nfe):
        # NF-e transmitida/autorizada/cancelada/homologação é imutável pela Expedição.
        return
    if (nfe.modalidade_frete or '9').strip() == '9':
        # Modalidade 9 (sem ocorrência de transporte): não preencher numeracao_volumes
        # para não introduzir incoerência fiscal TRANSPORTE_MOD9_INCOERENTE.
        return
    atual = (nfe.numeracao_volumes or '').strip()
    if atual != expedicao.codigo:
        nfe.numeracao_volumes = expedicao.codigo
        nfe.save(update_fields=['numeracao_volumes'])


@transaction.atomic
def sincronizar_numeracao_nfe_explicitamente(expedicao: Expedicao, *, usuario=None) -> Expedicao:
    """Aplica explicitamente o código EXP-... na numeração de volumes da NF-e em rascunho.

    Nunca altera NF-e autorizada, cancelada, homologação ou modalidade_frete='9'.
    """
    if expedicao.status == StatusExpedicao.CANCELADO:
        raise ExpedicaoErro('Expedição cancelada não pode sincronizar numeração de volumes.')
    if not expedicao.nfe_saida_id:
        raise ExpedicaoErro('Vincule uma NF-e de saída antes de sincronizar a numeração de volumes.')
    nfe = NFeSaida.objects.select_for_update().get(pk=expedicao.nfe_saida_id)
    if _nfe_autorizada(nfe):
        raise ExpedicaoErro('NF-e já autorizada é imutável; a numeração de volumes não pode ser alterada.')
    if _nfe_cancelada(nfe):
        raise ExpedicaoErro('NF-e cancelada não pode ter a numeração de volumes alterada.')
    if _nfe_homologacao(nfe):
        raise ExpedicaoErro('NF-e de homologação não pode ser sincronizada pela expedição operacional.')
    if (nfe.modalidade_frete or '9').strip() == '9':
        raise ExpedicaoErro(
            'NF-e está na modalidade 9 (sem ocorrência de transporte). Altere a modalidade de frete antes de aplicar a numeração de volumes.',
        )

    atual = (nfe.numeracao_volumes or '').strip()
    if atual != expedicao.codigo:
        nfe.numeracao_volumes = expedicao.codigo
        nfe.save(update_fields=['numeracao_volumes'])
        ator = _usuario_autenticado(usuario)
        _registrar_evento(
            expedicao=expedicao,
            tipo=TipoEventoExpedicao.ATUALIZADA,
            status_anterior=expedicao.status,
            status_novo=expedicao.status,
            descricao=f'Numeração de volumes (nVol) da NF-e em rascunho sincronizada com {expedicao.codigo}.',
            dados={'nfe_saida_id': nfe.pk, 'numeracao_volumes': expedicao.codigo},
            usuario=ator,
        )
    expedicao.nfe_saida = nfe
    return expedicao


def _empresa_herdada_da_origem(campos: dict[str, Any]) -> int | None:
    """Empresa do documento de origem (multiempresa), na ordem NF-e →
    faturamento → pedido de venda → pedido de compra."""
    consultas = (
        ('nfe_saida_id', NFeSaida, 'empresa_emitente_id'),
        ('faturamento_id', FaturamentoPedidoVenda, 'pedido__empresa_emitente_id'),
        ('pedido_venda_id', PedidoVenda, 'empresa_emitente_id'),
        ('pedido_compra_id', PedidoCompra, 'empresa_id'),
    )
    for chave, modelo, campo in consultas:
        origem_id = campos.get(chave)
        if origem_id:
            empresa_id = (
                modelo.objects.filter(pk=origem_id)
                .values_list(campo, flat=True)
                .first()
            )
            if empresa_id:
                return int(empresa_id)
    return None


def _garantir_empresa_acessivel(usuario, empresa_id: int | None) -> None:
    """Usuário restrito (RBAC) não cria/move expedição para empresa sem
    vínculo — vale para empresa informada, herdada ou ativa."""
    if not empresa_id:
        return
    ator = _usuario_autenticado(usuario)
    if ator is None:
        return
    from apps.core.rbac import empresas_permitidas_ids, usuario_restrito

    if usuario_restrito(ator):
        permitidas = empresas_permitidas_ids(ator) or []
        if int(empresa_id) not in permitidas:
            raise ExpedicaoErro('Você não tem acesso à empresa desta expedição.')


def _normalizar_payload(dados: dict[str, Any]) -> dict[str, Any]:
    out = dict(dados)
    if 'volumes' in out:
        out['volumes'] = _int_opcional(out.get('volumes'))
    for campo in ('peso_bruto', 'peso_liquido'):
        if campo in out:
            out[campo] = _dec_opcional(out.get(campo))
    return out


@transaction.atomic
def criar_expedicao(
    dados: dict[str, Any], *, usuario, empresa_padrao_id: int | None = None,
) -> Expedicao:
    """Cria a expedição resolvendo a empresa (multiempresa), nesta ordem:
    informada no payload → herdada da origem (NF-e/faturamento/pedidos) →
    ``empresa_padrao_id`` (empresa ativa da requisição, via ViewSet) →
    default do model (Nexus)."""
    payload = _normalizar_payload(dict(dados))
    validar_minimo_expedicao(payload)
    codigo_informado = str(payload.pop('codigo', '') or '').strip()
    if codigo_informado and Expedicao.objects.filter(codigo=codigo_informado).exists():
        raise ExpedicaoErro(f'Código {codigo_informado} já existe.')

    campos = _payload_para_campos(payload)
    _validar_nfe_saida_vinculo(campos.get('nfe_saida_id'))
    if not campos.get('empresa_id'):
        empresa_id = _empresa_herdada_da_origem(campos) or empresa_padrao_id
        if empresa_id:
            campos['empresa_id'] = int(empresa_id)
    _garantir_empresa_acessivel(usuario, campos.get('empresa_id'))

    ator = _usuario_autenticado(usuario)
    exp: Expedicao | None = None
    tentativas = 1 if codigo_informado else 5
    for _ in range(tentativas):
        codigo = codigo_informado or gerar_codigo_expedicao()
        try:
            with transaction.atomic():
                exp = Expedicao.objects.create(
                    codigo=codigo,
                    criado_por=ator,
                    atualizado_por=ator,
                    **campos,
                )
            break
        except IntegrityError as exc:
            if codigo_informado:
                raise ExpedicaoErro(f'Código {codigo_informado} já existe.') from exc
    if exp is None:
        raise ExpedicaoErro('Não foi possível gerar código único para a expedição. Tente novamente.')

    _aplicar_timestamps_transicao(exp, exp.status)
    if exp.data_hora_retirada_real or exp.data_hora_entrega_real:
        exp.save(update_fields=['data_hora_retirada_real', 'data_hora_entrega_real'])

    sincronizar_numeracao_nfe(exp)
    _registrar_evento(
        expedicao=exp,
        tipo=TipoEventoExpedicao.CRIADA,
        status_novo=exp.status,
        descricao=f'Expedição {exp.codigo} criada ({exp.get_tipo_operacao_display()}).',
        dados={'tipo_operacao': exp.tipo_operacao},
        usuario=ator,
    )
    registrar_expedicao(
        usuario=ator,
        expedicao=exp,
        operacao='CREATE',
        estado_anterior={},
        acao='expedicao_criada',
    )
    return exp


@transaction.atomic
def atualizar_expedicao(expedicao: Expedicao, dados: dict[str, Any], *, usuario) -> Expedicao:
    if expedicao.status == StatusExpedicao.CANCELADO:
        raise ExpedicaoErro('Expedição cancelada não pode ser editada.')
    if expedicao.status == StatusExpedicao.ENTREGUE_CLIENTE:
        raise ExpedicaoErro('Expedição já entregue ao cliente não pode ser editada.')

    estado_anterior = snapshot_expedicao(expedicao)
    status_anterior = expedicao.status
    payload = _normalizar_payload(dict(dados))
    novo_status = str(payload.get('status', expedicao.status) or expedicao.status).strip()
    validar_transicao_status(status_anterior, novo_status)
    if novo_status != status_anterior:
        _validar_conferencia_itens_para_transito(expedicao, novo_status)

    merged: dict[str, Any] = {
        'tipo_operacao': payload.get('tipo_operacao', expedicao.tipo_operacao),
        'status': novo_status,
        'cliente_id': payload.get('cliente_id', payload.get('cliente', expedicao.cliente_id)),
        'fornecedor_id': payload.get('fornecedor_id', payload.get('fornecedor', expedicao.fornecedor_id)),
        'pedido_venda_id': payload.get('pedido_venda_id', payload.get('pedido_venda', expedicao.pedido_venda_id)),
        'pedido_compra_id': payload.get('pedido_compra_id', payload.get('pedido_compra', expedicao.pedido_compra_id)),
        'faturamento_id': payload.get('faturamento_id', payload.get('faturamento', expedicao.faturamento_id)),
        'nfe_saida_id': payload.get('nfe_saida_id', payload.get('nfe_saida', expedicao.nfe_saida_id)),
        'alocacao_atendimento_id': payload.get(
            'alocacao_atendimento_id',
            payload.get('alocacao_atendimento', expedicao.alocacao_atendimento_id),
        ),
        'nfe_entrada_id': payload.get('nfe_entrada_id', payload.get('nfe_entrada', expedicao.nfe_entrada_id)),
        'cte_entrada_id': payload.get('cte_entrada_id', payload.get('cte_entrada', expedicao.cte_entrada_id)),
    }
    validar_minimo_expedicao(merged)

    if 'nfe_saida' in payload or 'nfe_saida_id' in payload:
        novo_nfe_id = _pk_opcional(payload.get('nfe_saida_id', payload.get('nfe_saida')))
        if novo_nfe_id != expedicao.nfe_saida_id:
            _validar_nfe_saida_vinculo(novo_nfe_id)

    if 'empresa' in payload or 'empresa_id' in payload:
        _garantir_empresa_acessivel(
            usuario,
            _pk_opcional(payload.get('empresa_id', payload.get('empresa'))),
        )

    ator = _usuario_autenticado(usuario)
    _aplicar_campos(expedicao, payload)
    if status_anterior != expedicao.status:
        _aplicar_timestamps_transicao(expedicao, expedicao.status)
    expedicao.atualizado_por = ator
    expedicao.save()
    sincronizar_numeracao_nfe(expedicao)

    if status_anterior != expedicao.status:
        tipo_ev = (
            TipoEventoExpedicao.OCORRENCIA
            if expedicao.status == StatusExpedicao.OCORRENCIA
            else TipoEventoExpedicao.STATUS_ALTERADO
        )
        desc = f'{status_anterior} → {expedicao.status}'
        if expedicao.status == StatusExpedicao.OCORRENCIA and expedicao.ocorrencia_descricao:
            desc += f' ({expedicao.ocorrencia_descricao})'
        _registrar_evento(
            expedicao=expedicao,
            tipo=tipo_ev,
            status_anterior=status_anterior,
            status_novo=expedicao.status,
            descricao=desc,
            usuario=ator,
        )
    else:
        _registrar_evento(
            expedicao=expedicao,
            tipo=TipoEventoExpedicao.ATUALIZADA,
            status_anterior=status_anterior,
            status_novo=expedicao.status,
            descricao='Dados operacionais da expedição atualizados.',
            usuario=ator,
        )

    registrar_expedicao(
        usuario=ator,
        expedicao=expedicao,
        operacao='UPDATE',
        estado_anterior=estado_anterior,
        acao='expedicao_atualizada',
    )
    return expedicao


@transaction.atomic
def alterar_status_expedicao(
    expedicao: Expedicao,
    *,
    status: str,
    ocorrencia_descricao: str = '',
    usuario,
) -> Expedicao:
    novo = str(status or '').strip()
    status_anterior = expedicao.status
    validar_transicao_status(status_anterior, novo)
    if novo != status_anterior:
        _validar_conferencia_itens_para_transito(expedicao, novo)

    estado_anterior = snapshot_expedicao(expedicao)
    ator = _usuario_autenticado(usuario)
    expedicao.status = novo
    if novo == StatusExpedicao.OCORRENCIA and ocorrencia_descricao:
        expedicao.ocorrencia_descricao = ocorrencia_descricao.strip()
    elif ocorrencia_descricao:
        expedicao.ocorrencia_descricao = ocorrencia_descricao.strip()
    _aplicar_timestamps_transicao(expedicao, novo)
    expedicao.atualizado_por = ator
    expedicao.save(
        update_fields=[
            'status',
            'ocorrencia_descricao',
            'data_hora_retirada_real',
            'data_hora_entrega_real',
            'atualizado_por',
            'atualizado_em',
        ],
    )

    tipo_ev = (
        TipoEventoExpedicao.OCORRENCIA
        if novo == StatusExpedicao.OCORRENCIA
        else TipoEventoExpedicao.STATUS_ALTERADO
    )
    desc = f'{status_anterior} → {novo}'
    if ocorrencia_descricao.strip():
        desc += f' ({ocorrencia_descricao.strip()})'
    _registrar_evento(
        expedicao=expedicao,
        tipo=tipo_ev,
        status_anterior=status_anterior,
        status_novo=novo,
        descricao=desc,
        dados={'ocorrencia_descricao': ocorrencia_descricao.strip()} if ocorrencia_descricao.strip() else {},
        usuario=ator,
    )
    registrar_expedicao(
        usuario=ator,
        expedicao=expedicao,
        operacao='UPDATE',
        estado_anterior=estado_anterior,
        acao='expedicao_status_alterado',
    )
    return expedicao


@transaction.atomic
def cancelar_expedicao(expedicao: Expedicao, *, motivo: str = '', usuario=None) -> Expedicao:
    if expedicao.status == StatusExpedicao.CANCELADO:
        return expedicao
    if expedicao.status == StatusExpedicao.ENTREGUE_CLIENTE:
        raise ExpedicaoErro('Expedição já entregue ao cliente não pode ser cancelada.')

    estado_anterior = snapshot_expedicao(expedicao)
    status_anterior = expedicao.status
    ator = _usuario_autenticado(usuario)
    expedicao.status = StatusExpedicao.CANCELADO
    motivo_limpo = motivo.strip()
    if motivo_limpo:
        obs = (expedicao.observacoes or '').strip()
        linha = f'Cancelamento: {motivo_limpo}'
        expedicao.observacoes = f'{obs}\n{linha}'.strip() if obs else linha
    if ator:
        expedicao.atualizado_por = ator
    expedicao.save()


    _registrar_evento(
        expedicao=expedicao,
        tipo=TipoEventoExpedicao.CANCELADA,
        status_anterior=status_anterior,
        status_novo=StatusExpedicao.CANCELADO,
        descricao=f'Expedição cancelada. Motivo: {motivo_limpo}' if motivo_limpo else 'Expedição cancelada.',
        dados={'motivo': motivo_limpo} if motivo_limpo else {},
        usuario=ator,
    )
    registrar_expedicao(
        usuario=ator,
        expedicao=expedicao,
        operacao='UPDATE',
        estado_anterior=estado_anterior,
        acao='expedicao_cancelada',
    )
    return expedicao


@transaction.atomic
def excluir_expedicao_rascunho(expedicao: Expedicao, *, usuario=None) -> None:
    if expedicao.status != StatusExpedicao.RASCUNHO:
        raise ExpedicaoErro('Somente expedições em rascunho podem ser excluídas. Use cancelamento.')
    estado_anterior = snapshot_expedicao(expedicao)
    ator = _usuario_autenticado(usuario)
    registrar_expedicao(
        usuario=ator,
        expedicao=expedicao,
        operacao='DELETE',
        estado_anterior=estado_anterior,
        estado_posterior={},
        acao='expedicao_excluida',
    )
    expedicao.delete()


def resumo_expedicoes_por_status(empresas_ids=None) -> dict[str, Any]:
    base = Expedicao.objects.all()
    if empresas_ids is not None:
        base = base.filter(empresa_id__in=tuple(empresas_ids))
    contagem = base.values('status').annotate(total=Count('id'))
    por_status = {row['status']: row['total'] for row in contagem}
    hoje = timezone.localdate()
    atrasadas = (
        base.filter(data_prevista_entrega__lt=hoje)
        .exclude(status__in=_STATUS_TERMINAIS)
        .count()
    )
    ativas = base.exclude(status__in=_STATUS_TERMINAIS)
    rota_hoje = ativas.filter(rota_data=hoje).count()
    coletas_hoje = ativas.filter(
        rota_data=hoje, pedido_compra__isnull=False,
    ).count()
    entregues_hoje = base.filter(data_hora_entrega_real__date=hoje).count()
    canhotos_pendentes = CanhotoEntrega.objects.filter(
        status=StatusCanhoto.PENDENTE,
    )
    if empresas_ids is not None:
        canhotos_pendentes = canhotos_pendentes.filter(
            empresa_id__in=tuple(empresas_ids),
        )
    sem_motorista = ativas.filter(motorista_usuario__isnull=True).exclude(
        status__in=(StatusExpedicao.RASCUNHO,),
    ).count()
    return {
        'rota_hoje': rota_hoje,
        'coletas_hoje': coletas_hoje,
        'entregues_hoje': entregues_hoje,
        'canhotos_pendentes': canhotos_pendentes.count(),
        'sem_motorista': sem_motorista,
        'chegou_local': por_status.get(StatusExpedicao.CHEGOU_LOCAL, 0),
        'entregue_transportadora': por_status.get(
            StatusExpedicao.ENTREGUE_TRANSPORTADORA, 0,
        ),
        'total': sum(por_status.values()),
        'aguardando_separacao': por_status.get(StatusExpedicao.AGUARDANDO_SEPARACAO, 0),
        'aguardando_retirada_fornecedor': por_status.get(StatusExpedicao.AGUARDANDO_RETIRADA_FORNECEDOR, 0),
        'motorista_enviado': por_status.get(StatusExpedicao.MOTORISTA_ENVIADO, 0),
        'em_transito': por_status.get(StatusExpedicao.EM_TRANSITO, 0),
        'entregue_cliente': por_status.get(StatusExpedicao.ENTREGUE_CLIENTE, 0),
        'ocorrencia': por_status.get(StatusExpedicao.OCORRENCIA, 0),
        'cancelado': por_status.get(StatusExpedicao.CANCELADO, 0),
        'atrasadas': atrasadas,
        'por_status': por_status,
    }


def _sugerir_tipo_operacao_de_alocacao(tipo_atendimento: str | None) -> str:
    mapa = {
        'ESTOQUE_PROPRIO': TipoOperacaoExpedicao.ESTOQUE_PROPRIO,
        'RETIRADA_FORNECEDOR': TipoOperacaoExpedicao.RETIRADA_FORNECEDOR,
        'ENTREGA_DIRETA_FORNECEDOR_CLIENTE': TipoOperacaoExpedicao.ENTREGA_DIRETA_FORNECEDOR_CLIENTE,
        'RETIRADA_FORNECEDOR_TRANSPORTADORA': TipoOperacaoExpedicao.RETIRADA_FORNECEDOR_TRANSPORTADORA,
    }
    return mapa.get(str(tipo_atendimento or '').strip().upper(), TipoOperacaoExpedicao.ESTOQUE_PROPRIO)


def montar_prefill_origem_expedicao(
    *,
    nfe_saida_id: int | None = None,
    pedido_venda_id: int | None = None,
    alocacao_atendimento_id: int | None = None,
) -> dict[str, Any]:
    """Monta dados assistidos de pré-preenchimento a partir de NF-e Saída, PV ou Alocação (sem N+1)."""
    if not (nfe_saida_id or pedido_venda_id or alocacao_atendimento_id):
        raise ExpedicaoErro('Informe nfe_saida_id, pedido_venda_id ou alocacao_atendimento_id.')

    nfe: NFeSaida | None = None
    pv: PedidoVenda | None = None
    fat: FaturamentoPedidoVenda | None = None
    pc: PedidoCompra | None = None
    nfe_ent: NFeEntrada | None = None
    aloc: AlocacaoAtendimento | None = None
    fornecedor = None
    tipo_operacao = TipoOperacaoExpedicao.ESTOQUE_PROPRIO

    if alocacao_atendimento_id:
        aloc = (
            AlocacaoAtendimento.objects.select_related(
                'fornecedor',
                'pedido_venda_item__pedido__cliente',
                'faturamento_item__faturamento__pedido__cliente',
                'item_nf_saida__nf__cliente',
                'item_nf_saida__nf__transportadora',
                'item_nf_saida__nf__pedido_venda__cliente',
                'item_nf_saida__nf__faturamento_pedido_venda',
                'pedido_compra_item__pedido__fornecedor',
                'nf_entrada_item__nf',
            )
            .filter(pk=alocacao_atendimento_id)
            .first()
        )
        if aloc is None:
            raise ExpedicaoErro('Alocação de atendimento não encontrada.')
        tipo_operacao = _sugerir_tipo_operacao_de_alocacao(aloc.tipo_atendimento)
        fornecedor = aloc.fornecedor
        if aloc.pedido_compra_item_id and aloc.pedido_compra_item and aloc.pedido_compra_item.pedido:
            pc = aloc.pedido_compra_item.pedido
            if fornecedor is None:
                fornecedor = pc.fornecedor
        if aloc.nf_entrada_item_id and aloc.nf_entrada_item and aloc.nf_entrada_item.nf:
            nfe_ent = aloc.nf_entrada_item.nf
        if aloc.item_nf_saida_id and aloc.item_nf_saida and aloc.item_nf_saida.nf:
            cand_nf = aloc.item_nf_saida.nf
            if not _nfe_homologacao(cand_nf) and not _nfe_cancelada(cand_nf):
                nfe = cand_nf
        if aloc.faturamento_item_id and aloc.faturamento_item and aloc.faturamento_item.faturamento:
            fat = aloc.faturamento_item.faturamento
            if fat.pedido_id and fat.pedido:
                pv = fat.pedido
        if pv is None and aloc.pedido_venda_item_id and aloc.pedido_venda_item and aloc.pedido_venda_item.pedido:
            pv = aloc.pedido_venda_item.pedido

    if nfe_saida_id:
        _validar_nfe_saida_vinculo(nfe_saida_id)
        nfe = (
            NFeSaida.objects.select_related(
                'cliente',
                'transportadora',
                'pedido_venda__cliente',
                'faturamento_pedido_venda',
            )
            .filter(pk=nfe_saida_id)
            .first()
        )
        if nfe is None:
            raise ExpedicaoErro('NF-e de saída não encontrada.')

    if nfe is not None:
        if pv is None and nfe.pedido_venda_id and nfe.pedido_venda:
            pv = nfe.pedido_venda
        if fat is None and nfe.faturamento_pedido_venda_id and nfe.faturamento_pedido_venda:
            fat = nfe.faturamento_pedido_venda

    if pedido_venda_id and pv is None:
        pv = PedidoVenda.objects.select_related('cliente').filter(pk=pedido_venda_id).first()
        if pv is None:
            raise ExpedicaoErro('Pedido de venda não encontrado.')

    cliente = (nfe.cliente if nfe and nfe.cliente_id else None) or (pv.cliente if pv and pv.cliente_id else None)
    transportadora = nfe.transportadora if nfe and nfe.transportadora_id else None

    pedido_cliente_numero = ''
    if nfe and (nfe.pedido_cliente_numero or '').strip():
        pedido_cliente_numero = nfe.pedido_cliente_numero.strip()
    elif pv and (pv.pedido_cliente_numero or '').strip():
        pedido_cliente_numero = pv.pedido_cliente_numero.strip()

    nfe_saida_numero = ''
    if nfe:
        nfe_saida_numero = str(getattr(nfe, 'numero_nfe', None) or getattr(nfe, 'numero', '') or nfe.pk)

    exp_qs = Expedicao.objects.none()
    if nfe is not None:
        exp_qs = Expedicao.objects.filter(nfe_saida_id=nfe.pk)
    elif aloc is not None:
        exp_qs = Expedicao.objects.filter(alocacao_atendimento_id=aloc.pk)
    elif pv is not None:
        exp_qs = Expedicao.objects.filter(pedido_venda_id=pv.pk)

    existentes = [
        {
            'id': row.pk,
            'codigo': row.codigo,
            'status': row.status,
            'status_label': row.get_status_display(),
        }
        for row in exp_qs.only('id', 'codigo', 'status').order_by('-criado_em', '-id')[:10]
    ]

    return {
        'tipo_operacao_sugerido': tipo_operacao,
        'cliente': cliente.pk if cliente else None,
        'cliente_nome': cliente.razao_social if cliente else '',
        'fornecedor': fornecedor.pk if fornecedor else None,
        'fornecedor_nome': fornecedor.razao_social if fornecedor else '',
        'transportadora': transportadora.pk if transportadora else None,
        'transportadora_nome': transportadora.razao_social if transportadora else '',
        'placa_veiculo': (nfe.placa_veiculo or '').strip() if nfe else '',
        'volumes': int(nfe.quantidade_volumes or 0) if nfe else 0,
        'peso_bruto': str(nfe.peso_bruto) if (nfe and nfe.peso_bruto) else None,
        'peso_liquido': str(nfe.peso_liquido) if (nfe and nfe.peso_liquido) else None,
        'pedido_venda': pv.pk if pv else None,
        'pedido_venda_numero': pv.numero if pv else '',
        'pedido_compra': pc.pk if pc else None,
        'pedido_compra_numero': pc.numero if pc else '',
        'faturamento': fat.pk if fat else None,
        'faturamento_numero': fat.numero_faturamento if fat else '',
        'nfe_saida': nfe.pk if nfe else None,
        'nfe_saida_numero': nfe_saida_numero,
        'nfe_saida_chave_acesso': (nfe.chave_acesso or '').strip() if nfe else '',
        'nfe_saida_status': (nfe.status_emissao_sefaz or nfe.status or '').strip() if nfe else '',
        'nfe_saida_autorizada': _nfe_autorizada(nfe) if nfe else False,
        'nfe_saida_numeracao_volumes': (nfe.numeracao_volumes or '').strip() if nfe else '',
        'nfe_saida_modalidade_frete': (nfe.modalidade_frete or '9').strip() if nfe else '',
        'alocacao_atendimento': aloc.pk if aloc else None,
        'nfe_entrada': nfe_ent.pk if nfe_ent else None,
        'nfe_entrada_numero': str(getattr(nfe_ent, 'numero', '') or '') if nfe_ent else '',
        'cte_entrada': None,
        'cte_entrada_numero': '',
        'pedido_cliente_numero': pedido_cliente_numero,
        'expedicoes_existentes': existentes,
    }


def buscar_opcoes_vinculos_expedicao(
    *,
    tipo: str,
    search: str = '',
    limit: int = 20,
    pedido_venda_id: int | None = None,
) -> list[dict[str, Any]]:
    """Opções leves de autocomplete para vínculos operacionais da Expedição (sem N+1)."""
    tipo_norm = (tipo or '').strip().lower()
    termo = (search or '').strip()
    lim = max(1, min(int(limit or 20), 50))

    if tipo_norm == 'pedido_venda':
        qs = PedidoVenda.objects.select_related('cliente').order_by('-data', '-id')
        if termo:
            from django.db.models import Q

            qs = qs.filter(
                Q(numero__icontains=termo)
                | Q(cliente__razao_social__icontains=termo)
                | Q(pedido_cliente_numero__icontains=termo),
            )
        return [
            {
                'id': pv.pk,
                'titulo': pv.numero or f'PV #{pv.pk}',
                'subtitulo': ' · '.join(
                    p
                    for p in (
                        pv.cliente.razao_social if pv.cliente else '',
                        f'OC: {pv.pedido_cliente_numero}' if (pv.pedido_cliente_numero or '').strip() else '',
                    )
                    if p
                ),
            }
            for pv in qs[:lim]
        ]

    if tipo_norm == 'pedido_compra':
        qs = PedidoCompra.objects.select_related('fornecedor').order_by('-data', '-id')
        if termo:
            from django.db.models import Q

            qs = qs.filter(Q(numero__icontains=termo) | Q(fornecedor__razao_social__icontains=termo))
        return [
            {
                'id': pc.pk,
                'titulo': pc.numero or f'PC #{pc.pk}',
                'subtitulo': pc.fornecedor.razao_social if pc.fornecedor else '',
            }
            for pc in qs[:lim]
        ]

    if tipo_norm == 'faturamento':
        qs = FaturamentoPedidoVenda.objects.select_related('pedido__cliente').order_by('-id')
        if pedido_venda_id:
            qs = qs.filter(pedido_id=pedido_venda_id)
        if termo:
            from django.db.models import Q

            qs = qs.filter(
                Q(numero_faturamento__icontains=termo)
                | Q(pedido__numero__icontains=termo)
                | Q(pedido__cliente__razao_social__icontains=termo),
            )
        return [
            {
                'id': fat.pk,
                'titulo': fat.numero_faturamento or f'FAT #{fat.pk}',
                'subtitulo': ' · '.join(
                    p
                    for p in (
                        f'PV {fat.pedido.numero}' if fat.pedido else '',
                        fat.pedido.cliente.razao_social if (fat.pedido and fat.pedido.cliente) else '',
                    )
                    if p
                ),
            }
            for fat in qs[:lim]
        ]

    if tipo_norm == 'alocacao_atendimento':
        qs = AlocacaoAtendimento.objects.select_related(
            'produto',
            'pedido_venda_item__pedido',
            'fornecedor',
        ).order_by('-id')
        if termo:
            from django.db.models import Q

            filtro = (
                Q(produto__descricao__icontains=termo)
                | Q(produto__codigo_completo__icontains=termo)
                | Q(pedido_venda_item__pedido__numero__icontains=termo)
                | Q(fornecedor__razao_social__icontains=termo)
            )
            if termo.isdigit():
                filtro |= Q(pk=int(termo))
            qs = qs.filter(filtro)
        return [
            {
                'id': aloc.pk,
                'titulo': f'Alocação #{aloc.pk}',
                'subtitulo': ' · '.join(
                    p
                    for p in (
                        f'PV {aloc.pedido_venda_item.pedido.numero}'
                        if (aloc.pedido_venda_item and aloc.pedido_venda_item.pedido)
                        else '',
                        aloc.produto.codigo_completo or aloc.produto.descricao if aloc.produto else '',
                        aloc.fornecedor.razao_social if aloc.fornecedor else '',
                    )
                    if p
                ),
            }
            for aloc in qs[:lim]
        ]

    if tipo_norm == 'nfe_saida':
        from django.db.models import Q

        qs = (
            NFeSaida.objects.select_related('cliente')
            .exclude(ambiente_emissao__iexact=NFeSaida.AmbienteEmissao.HOMOLOGACAO)
            .exclude(status_emissao_sefaz__iendswith='_HOMOLOGACAO')
            .exclude(cancelada_em__isnull=False)
            .exclude(status__in=['CANCELADA', 'CANCELADA_PRODUCAO', 'CANCELADA_HOMOLOGACAO'])
            .order_by('-data', '-id')
        )
        if termo:
            qs = qs.filter(
                Q(numero__icontains=termo)
                | Q(numero_nfe__icontains=termo)
                | Q(cliente__razao_social__icontains=termo)
                | Q(pedido_cliente_numero__icontains=termo),
            )
        return [
            {
                'id': nf.pk,
                'titulo': f'NF-e {nf.numero_nfe or nf.numero or nf.pk}',
                'subtitulo': ' · '.join(
                    p
                    for p in (
                        nf.cliente.razao_social if nf.cliente else '',
                        nf.status_emissao_sefaz or nf.status or '',
                        f'OC: {nf.pedido_cliente_numero}' if (nf.pedido_cliente_numero or '').strip() else '',
                    )
                    if p
                ),
            }
            for nf in qs[:lim]
        ]

    if tipo_norm == 'nfe_entrada':
        from django.db.models import Q

        qs = NFeEntrada.objects.select_related('fornecedor').order_by('-id')
        if termo:
            qs = qs.filter(Q(numero__icontains=termo) | Q(fornecedor__razao_social__icontains=termo))
        return [
            {
                'id': nf.pk,
                'titulo': f'NF-e Ent. {nf.numero or nf.pk}',
                'subtitulo': nf.fornecedor.razao_social if nf.fornecedor else '',
            }
            for nf in qs[:lim]
        ]

    if tipo_norm == 'cte_entrada':
        from django.db.models import Q

        qs = CTeEntrada.objects.select_related('transportadora').order_by('-id')
        if termo:
            qs = qs.filter(Q(numero__icontains=termo) | Q(transportadora__razao_social__icontains=termo))
        return [
            {
                'id': cte.pk,
                'titulo': f'CT-e {cte.numero or cte.pk}',
                'subtitulo': cte.transportadora.razao_social if cte.transportadora else '',
            }
            for cte in qs[:lim]
        ]

    raise ExpedicaoErro('Tipo de vínculo inválido para busca de opções.')


# ---------------------------------------------------------------------------
# Fase 1B.3 — Itens & Conferência de Separação (sem baixa direta de estoque)
# ---------------------------------------------------------------------------


def _validar_expedicao_editavel_itens(expedicao: Expedicao) -> None:
    if expedicao.status == StatusExpedicao.CANCELADO:
        raise ExpedicaoErro('Expedição cancelada não permite alteração de itens.')
    if expedicao.status == StatusExpedicao.ENTREGUE_CLIENTE:
        raise ExpedicaoErro('Expedição já entregue ao cliente não permite alteração de itens.')


def _dec_nao_negativo(val: Any, campo: str) -> Decimal:
    if val in (None, ''):
        return Decimal('0')
    try:
        dec = Decimal(str(val).replace(',', '.'))
    except Exception as exc:
        raise ExpedicaoErro(f'Valor inválido para {campo}.') from exc
    if dec < Decimal('0'):
        raise ExpedicaoErro(f'{campo} não pode ser negativo.')
    return dec


def _unidade_do_produto(produto: Produto | None, fallback: str = 'UN') -> str:
    if produto is None:
        return fallback
    for attr in ('unidade_venda_padrao', 'unidade_especifica', 'unidade', 'unidade_estoque'):
        v = (getattr(produto, attr, '') or '').strip()
        if v:
            return v[:16]
    return fallback


def _codigo_do_produto(produto: Produto | None, snapshot: dict[str, Any] | None = None) -> str:
    if produto is not None:
        cod = (getattr(produto, 'codigo_completo', '') or '').strip()
        if cod:
            return cod[:128]
    if isinstance(snapshot, dict):
        for k in ('codigo_completo', 'codigo', 'sku'):
            v = str(snapshot.get(k) or '').strip()
            if v:
                return v[:128]
    return ''


def _descricao_do_produto(produto: Produto | None, snapshot: dict[str, Any] | None = None) -> str:
    if isinstance(snapshot, dict):
        for k in ('descricao', 'xProd'):
            v = str(snapshot.get(k) or '').strip()
            if v:
                return v[:512]
    if produto is not None:
        desc = (getattr(produto, 'descricao', '') or '').strip()
        if desc:
            return desc[:512]
    return 'Item sem descrição'


def resumo_itens_expedicao(itens: list[ItemExpedicao]) -> dict[str, Any]:
    total = len(itens)
    conferidos = sum(1 for it in itens if it.conferido)
    pendentes = total - conferidos
    motorista_conferidos = sum(1 for it in itens if it.motorista_conferido)
    divergencias = sum(
        (1 if it.divergencia_separacao_motivo else 0)
        + (1 if it.divergencia_motorista_motivo else 0)
        for it in itens
    )
    return {
        'total': total,
        'conferidos': conferidos,
        'pendentes': pendentes,
        'pronto_para_transito': pendentes == 0,
        'motorista_conferidos': motorista_conferidos,
        'motorista_pendentes': total - motorista_conferidos,
        'divergencias': divergencias,
    }


@transaction.atomic
def carregar_itens_origem_expedicao(
    expedicao: Expedicao,
    *,
    origem: str = 'auto',
    substituir: bool = False,
    usuario=None,
) -> dict[str, Any]:
    """Carrega itens operacionais da NF-e Saída, Pedido de Venda ou Alocação (sem tocar em estoque)."""
    _validar_expedicao_editavel_itens(expedicao)

    origem_norm = (origem or 'auto').strip().lower()
    if origem_norm not in ('auto', 'nfe_saida', 'pedido_venda', 'pedido_compra', 'alocacao_atendimento'):
        raise ExpedicaoErro('Origem inválida. Use auto, nfe_saida, pedido_venda, pedido_compra ou alocacao_atendimento.')

    if origem_norm == 'auto':
        if expedicao.nfe_saida_id:
            origem_efetiva = 'nfe_saida'
        elif expedicao.pedido_venda_id:
            origem_efetiva = 'pedido_venda'
        elif expedicao.pedido_compra_id:
            origem_efetiva = 'pedido_compra'
        elif expedicao.alocacao_atendimento_id:
            origem_efetiva = 'alocacao_atendimento'
        else:
            raise ExpedicaoErro(
                'Vincule uma NF-e de saída, Pedido de venda, Pedido de compra ou Alocação antes de carregar itens da origem.',
            )
    else:
        origem_efetiva = origem_norm

    novos: list[ItemExpedicao] = []
    ignorados = 0

    if origem_efetiva == 'nfe_saida':
        if not expedicao.nfe_saida_id:
            raise ExpedicaoErro('Expedição não possui NF-e de saída vinculada.')
        _validar_nfe_saida_vinculo(expedicao.nfe_saida_id)
        itens_nf = list(
            ItemNFeSaida.objects.filter(nf_id=expedicao.nfe_saida_id)
            .select_related('produto', 'corrida', 'nf')
            .order_by('id'),
        )
        if not itens_nf:
            raise ExpedicaoErro('A NF-e de saída vinculada não possui itens cadastrados.')
        existentes_ids = (
            set()
            if substituir
            else set(
                expedicao.itens.exclude(item_nf_saida_id__isnull=True).values_list(
                    'item_nf_saida_id',
                    flat=True,
                ),
            )
        )
        for it in itens_nf:
            if it.pk in existentes_ids:
                ignorados += 1
                continue
            snap = it.snapshot_produto if isinstance(it.snapshot_produto, dict) else {}
            unidade = str(snap.get('unidade') or '').strip()[:16] or _unidade_do_produto(it.produto)
            oc_num = (it.pedido_cliente_numero or '').strip() or (
                getattr(it.nf, 'pedido_cliente_numero', '') or ''
            ).strip()
            novos.append(
                ItemExpedicao(
                    expedicao=expedicao,
                    produto=it.produto,
                    item_nf_saida=it,
                    codigo_produto=_codigo_do_produto(it.produto, snap),
                    descricao=_descricao_do_produto(it.produto, snap),
                    unidade=unidade,
                    lote_corrida=(it.corrida.numero if it.corrida_id and it.corrida else '')[:120],
                    pedido_cliente_numero=oc_num[:64],
                    pedido_cliente_item=(it.pedido_cliente_item or '').strip()[:64],
                    quantidade_prevista=it.quantidade or Decimal('0'),
                    quantidade_separada=Decimal('0'),
                    conferido=False,
                ),
            )

    elif origem_efetiva == 'pedido_venda':
        if not expedicao.pedido_venda_id:
            raise ExpedicaoErro('Expedição não possui Pedido de venda vinculado.')
        itens_pv = list(
            ItemPedidoVenda.objects.filter(pedido_id=expedicao.pedido_venda_id)
            .exclude(status_item=ItemPedidoVenda.StatusItem.CANCELADO)
            .select_related('produto', 'corrida', 'pedido')
            .order_by('id'),
        )
        if not itens_pv:
            raise ExpedicaoErro('O Pedido de venda vinculado não possui itens ativos.')
        existentes_ids = (
            set()
            if substituir
            else set(
                expedicao.itens.exclude(item_pedido_venda_id__isnull=True).values_list(
                    'item_pedido_venda_id',
                    flat=True,
                ),
            )
        )
        for it in itens_pv:
            if it.pk in existentes_ids:
                ignorados += 1
                continue
            snap = it.snapshot_produto if isinstance(it.snapshot_produto, dict) else {}
            unidade = (it.unidade_negociada or '').strip()[:16] or _unidade_do_produto(it.produto)
            oc_num = (it.pedido_cliente_numero or '').strip() or (
                getattr(it.pedido, 'pedido_cliente_numero', '') or ''
            ).strip()
            novos.append(
                ItemExpedicao(
                    expedicao=expedicao,
                    produto=it.produto,
                    item_pedido_venda=it,
                    codigo_produto=_codigo_do_produto(it.produto, snap),
                    descricao=_descricao_do_produto(it.produto, snap),
                    unidade=unidade,
                    lote_corrida=(it.corrida.numero if it.corrida_id and it.corrida else '')[:120],
                    pedido_cliente_numero=oc_num[:64],
                    pedido_cliente_item=(it.pedido_cliente_item or '').strip()[:64],
                    quantidade_prevista=it.quantidade or Decimal('0'),
                    quantidade_separada=Decimal('0'),
                    conferido=False,
                ),
            )

    elif origem_efetiva == 'pedido_compra':
        if not expedicao.pedido_compra_id:
            raise ExpedicaoErro('Expedição não possui Pedido de compra vinculado.')
        itens_pc = list(
            ItemPedidoCompra.objects.filter(pedido_id=expedicao.pedido_compra_id)
            .select_related('produto', 'pedido')
            .order_by('id'),
        )
        if not itens_pc:
            raise ExpedicaoErro('O Pedido de compra vinculado não possui itens.')
        existentes_ids = (
            set()
            if substituir
            else set(
                expedicao.itens.exclude(item_pedido_compra_id__isnull=True).values_list(
                    'item_pedido_compra_id',
                    flat=True,
                ),
            )
        )
        for it in itens_pc:
            if it.pk in existentes_ids:
                ignorados += 1
                continue
            snap = it.snapshot_produto if isinstance(it.snapshot_produto, dict) else {}
            unidade = (it.unidade_negociada or '').strip()[:16] or _unidade_do_produto(it.produto)
            novos.append(
                ItemExpedicao(
                    expedicao=expedicao,
                    produto=it.produto,
                    item_pedido_compra=it,
                    codigo_produto=_codigo_do_produto(it.produto, snap),
                    descricao=_descricao_do_produto(it.produto, snap),
                    unidade=unidade,
                    quantidade_prevista=it.quantidade or Decimal('0'),
                    quantidade_separada=Decimal('0'),
                    conferido=False,
                ),
            )

    else:  # alocacao_atendimento
        if not expedicao.alocacao_atendimento_id:
            raise ExpedicaoErro('Expedição não possui Alocação de atendimento vinculada.')
        aloc = (
            AlocacaoAtendimento.objects.filter(pk=expedicao.alocacao_atendimento_id)
            .select_related(
                'produto',
                'pedido_venda_item__pedido',
                'pedido_venda_item__corrida',
                'item_nf_saida__nf',
                'item_nf_saida__corrida',
            )
            .first()
        )
        if aloc is None:
            raise ExpedicaoErro('Alocação de atendimento não encontrada.')
        ja_existe = (
            False
            if substituir
            else expedicao.itens.filter(alocacao_atendimento_id=aloc.pk).exists()
        )
        if ja_existe:
            ignorados = 1
        else:
            it_nf = aloc.item_nf_saida
            it_pv = aloc.pedido_venda_item
            corrida = (it_nf.corrida if it_nf and it_nf.corrida_id else None) or (
                it_pv.corrida if it_pv and it_pv.corrida_id else None
            )
            oc_num = ''
            oc_item = ''
            if it_nf:
                oc_num = (it_nf.pedido_cliente_numero or '').strip() or (
                    getattr(it_nf.nf, 'pedido_cliente_numero', '') or ''
                ).strip()
                oc_item = (it_nf.pedido_cliente_item or '').strip()
            elif it_pv:
                oc_num = (it_pv.pedido_cliente_numero or '').strip() or (
                    getattr(it_pv.pedido, 'pedido_cliente_numero', '') or ''
                ).strip()
                oc_item = (it_pv.pedido_cliente_item or '').strip()
            novos.append(
                ItemExpedicao(
                    expedicao=expedicao,
                    produto=aloc.produto,
                    item_nf_saida=it_nf,
                    item_pedido_venda=it_pv,
                    alocacao_atendimento=aloc,
                    codigo_produto=_codigo_do_produto(aloc.produto),
                    descricao=_descricao_do_produto(aloc.produto),
                    unidade=_unidade_do_produto(aloc.produto),
                    lote_corrida=(corrida.numero if corrida else '')[:120],
                    pedido_cliente_numero=oc_num[:64],
                    pedido_cliente_item=oc_item[:64],
                    quantidade_prevista=aloc.quantidade_necessaria or Decimal('0'),
                    quantidade_separada=Decimal('0'),
                    conferido=False,
                ),
            )

    if substituir:
        expedicao.itens.all().delete()
    if novos:
        ItemExpedicao.objects.bulk_create(novos)

    ator = _usuario_autenticado(usuario)
    total_itens = expedicao.itens.count()
    if novos or substituir:
        _registrar_evento(
            expedicao=expedicao,
            tipo=TipoEventoExpedicao.ITENS_CARREGADOS,
            status_anterior=expedicao.status,
            status_novo=expedicao.status,
            descricao=(
                f'{len(novos)} item(ns) carregado(s) a partir de {origem_efetiva}'
                + (' (lista substituída).' if substituir else '.')
            ),
            dados={
                'origem': origem_efetiva,
                'criados': len(novos),
                'ignorados': ignorados,
                'substituir': substituir,
                'total_itens': total_itens,
            },
            usuario=ator,
        )

    return {
        'origem': origem_efetiva,
        'criados': len(novos),
        'ignorados': ignorados,
        'total_itens': total_itens,
    }


@transaction.atomic
def adicionar_item_expedicao(
    expedicao: Expedicao,
    dados: dict[str, Any],
    *,
    usuario=None,
) -> ItemExpedicao:
    _validar_expedicao_editavel_itens(expedicao)

    produto: Produto | None = None
    produto_id = _pk_opcional(dados.get('produto'))
    if produto_id:
        produto = Produto.objects.filter(pk=produto_id).first()
        if produto is None:
            raise ExpedicaoErro('Produto informado não encontrado.')

    descricao = str(dados.get('descricao') or '').strip()
    if not descricao and produto is not None:
        descricao = _descricao_do_produto(produto)
    if not descricao:
        raise ExpedicaoErro('Informe a descrição do item da expedição.')

    codigo_produto = str(dados.get('codigo_produto') or '').strip()
    if not codigo_produto and produto is not None:
        codigo_produto = _codigo_do_produto(produto)

    unidade = str(dados.get('unidade') or '').strip()
    if not unidade:
        unidade = _unidade_do_produto(produto)

    qtd_prevista = _dec_nao_negativo(dados.get('quantidade_prevista', Decimal('0')), 'quantidade_prevista')
    qtd_separada = _dec_nao_negativo(dados.get('quantidade_separada', Decimal('0')), 'quantidade_separada')
    conferido = bool(dados.get('conferido', False))
    if conferido and qtd_prevista > Decimal('0') and qtd_separada <= Decimal('0'):
        raise ExpedicaoErro('Informe a quantidade separada maior que zero antes de marcar o item como conferido.')

    ator = _usuario_autenticado(usuario)
    item = ItemExpedicao.objects.create(
        expedicao=expedicao,
        produto=produto,
        codigo_produto=codigo_produto[:128],
        descricao=descricao[:512],
        unidade=unidade[:16],
        lote_corrida=str(dados.get('lote_corrida') or '').strip()[:120],
        quantidade_prevista=qtd_prevista,
        quantidade_separada=qtd_separada,
        conferido=conferido,
        conferido_em=timezone.now() if conferido else None,
        conferido_por=ator if conferido else None,
        observacao=str(dados.get('observacao') or '').strip()[:255],
    )
    _registrar_evento(
        expedicao=expedicao,
        tipo=TipoEventoExpedicao.ITEM_CONFERIDO if conferido else TipoEventoExpedicao.ATUALIZADA,
        status_anterior=expedicao.status,
        status_novo=expedicao.status,
        descricao=f'Item adicionado à expedição: {item.descricao[:80]} (prev. {item.quantidade_prevista} {item.unidade}).',
        dados={'item_id': item.pk, 'conferido': conferido},
        usuario=ator,
    )
    return item


@transaction.atomic
def atualizar_item_expedicao(
    expedicao: Expedicao,
    item: ItemExpedicao,
    dados: dict[str, Any],
    *,
    usuario=None,
) -> ItemExpedicao:
    _validar_expedicao_editavel_itens(expedicao)
    if item.expedicao_id != expedicao.pk:
        raise ExpedicaoErro('Item não pertence a esta expedição.')

    conferido_antes = item.conferido
    if 'descricao' in dados:
        desc = str(dados.get('descricao') or '').strip()
        if not desc:
            raise ExpedicaoErro('Descrição do item não pode ficar vazia.')
        item.descricao = desc[:512]
    if 'unidade' in dados:
        item.unidade = (str(dados.get('unidade') or '').strip() or 'UN')[:16]
    if 'lote_corrida' in dados:
        item.lote_corrida = str(dados.get('lote_corrida') or '').strip()[:120]
    if 'observacao' in dados:
        item.observacao = str(dados.get('observacao') or '').strip()[:255]
    if 'divergencia_separacao_motivo' in dados:
        item.divergencia_separacao_motivo = str(
            dados.get('divergencia_separacao_motivo') or ''
        ).strip()[:255]
    if 'quantidade_prevista' in dados:
        item.quantidade_prevista = _dec_nao_negativo(dados.get('quantidade_prevista'), 'quantidade_prevista')
    if 'quantidade_separada' in dados:
        item.quantidade_separada = _dec_nao_negativo(dados.get('quantidade_separada'), 'quantidade_separada')

    novo_conferido = bool(dados['conferido']) if 'conferido' in dados else item.conferido
    if novo_conferido and item.quantidade_prevista > Decimal('0') and item.quantidade_separada <= Decimal('0'):
        raise ExpedicaoErro('Informe a quantidade separada maior que zero antes de marcar o item como conferido.')
    if (
        novo_conferido
        and item.quantidade_separada != item.quantidade_prevista
        and not item.divergencia_separacao_motivo
    ):
        raise ExpedicaoErro(
            'Quantidade separada diferente da prevista: informe o motivo da divergência para registrar e seguir.'
        )

    ator = _usuario_autenticado(usuario)
    item.conferido = novo_conferido
    if novo_conferido and not conferido_antes:
        item.conferido_em = timezone.now()
        item.conferido_por = ator
    elif not novo_conferido:
        item.conferido_em = None
        item.conferido_por = None
    item.save()

    acao_desc = (
        f'Item conferido: {item.descricao[:80]} ({item.quantidade_separada}/{item.quantidade_prevista} {item.unidade}).'
        if item.conferido
        else f'Conferência atualizada/pendente: {item.descricao[:80]} ({item.quantidade_separada}/{item.quantidade_prevista} {item.unidade}).'
    )
    _registrar_evento(
        expedicao=expedicao,
        tipo=TipoEventoExpedicao.CONFERENCIA_SEPARACAO,
        status_anterior=expedicao.status,
        status_novo=expedicao.status,
        descricao=acao_desc,
        dados={
            'item_id': item.pk,
            'conferido': item.conferido,
            'quantidade_separada': str(item.quantidade_separada),
            'quantidade_prevista': str(item.quantidade_prevista),
            'divergencia_motivo': item.divergencia_separacao_motivo,
        },
        usuario=ator,
    )
    return item


@transaction.atomic
def conferir_todos_itens_expedicao(expedicao: Expedicao, *, usuario=None) -> dict[str, Any]:
    _validar_expedicao_editavel_itens(expedicao)
    itens = list(expedicao.itens.all().order_by('id'))
    if not itens:
        raise ExpedicaoErro('Nenhum item cadastrado nesta expedição para conferir.')

    ator = _usuario_autenticado(usuario)
    agora = timezone.now()
    atualizados: list[ItemExpedicao] = []
    pendentes_divergencia = 0
    for it in itens:
        if not it.conferido:
            if it.quantidade_separada <= Decimal('0') and it.quantidade_prevista > Decimal('0'):
                it.quantidade_separada = it.quantidade_prevista
            if (
                it.quantidade_separada != it.quantidade_prevista
                and not it.divergencia_separacao_motivo
            ):
                # Divergência sem motivo não é conferida em lote: fica
                # pendente para o conferente apontar o motivo no item.
                pendentes_divergencia += 1
                continue
            it.conferido = True
            it.conferido_em = agora
            it.conferido_por = ator
            atualizados.append(it)

    if atualizados:
        ItemExpedicao.objects.bulk_update(
            atualizados,
            ['quantidade_separada', 'conferido', 'conferido_em', 'conferido_por'],
        )
        _registrar_evento(
            expedicao=expedicao,
            tipo=TipoEventoExpedicao.CONFERENCIA_SEPARACAO,
            status_anterior=expedicao.status,
            status_novo=expedicao.status,
            descricao=f'Conferência do conferente em lote: {len(atualizados)} item(ns) conferido(s).',
            dados={
                'conferidos_lote': len(atualizados),
                'total_itens': len(itens),
                'pendentes_divergencia': pendentes_divergencia,
            },
            usuario=ator,
        )

    return {
        'conferidos_lote': len(atualizados),
        'total_itens': len(itens),
        'pendentes_divergencia': pendentes_divergencia,
    }


@transaction.atomic
def registrar_conferencia_motorista(
    expedicao: Expedicao,
    itens_payload: list[dict[str, Any]],
    *,
    usuario=None,
    eh_coleta: bool = False,
    ocorrido_em=None,
    feito_sem_internet: bool = False,
) -> dict[str, Any]:
    """Segunda conferência: o motorista confere a carga (26/12/2026).

    Entrega: confere contra o que o conferente separou (ou o previsto,
    se a separação ainda não foi apontada). Coleta: confere o que
    retira no fornecedor contra o pedido de compra. Divergência exige
    motivo, fica registrada e não trava o fluxo.
    """
    _validar_expedicao_editavel_itens(expedicao)
    if not itens_payload:
        raise ExpedicaoErro('Informe os itens conferidos.')
    itens_por_id = {it.pk: it for it in expedicao.itens.all()}
    ator = _usuario_autenticado(usuario)
    # Horário real do aparelho quando a conferência foi feita sem
    # internet; sem isso, o horário de agora.
    agora = ocorrido_em or timezone.now()
    conferidos = 0
    divergencias = 0
    for entrada in itens_payload:
        item_id = _pk_opcional(entrada.get('id') or entrada.get('item_id'))
        item = itens_por_id.get(item_id)
        if item is None:
            raise ExpedicaoErro('Item não pertence a esta expedição.')
        qtd = _dec_nao_negativo(
            entrada.get('quantidade_motorista', item.quantidade_prevista),
            'quantidade_motorista',
        )
        motivo = str(
            entrada.get('divergencia_motivo')
            or entrada.get('divergencia_motorista_motivo')
            or ''
        ).strip()[:255]
        referencia = item.quantidade_prevista
        if not eh_coleta and item.quantidade_separada > Decimal('0'):
            referencia = item.quantidade_separada
        if qtd != referencia and not motivo:
            raise ExpedicaoErro(
                f'"{item.descricao[:60]}": quantidade conferida diferente '
                f'de {referencia} {item.unidade}. Informe o motivo da '
                'divergência para registrar e seguir.'
            )
        item.quantidade_motorista = qtd
        item.motorista_conferido = True
        item.motorista_conferido_em = agora
        item.motorista_conferido_por = ator
        item.divergencia_motorista_motivo = motivo if qtd != referencia else ''
        item.save(update_fields=[
            'quantidade_motorista', 'motorista_conferido',
            'motorista_conferido_em', 'motorista_conferido_por',
            'divergencia_motorista_motivo', 'atualizado_em',
        ])
        conferidos += 1
        if item.divergencia_motorista_motivo:
            divergencias += 1
    _registrar_evento(
        expedicao=expedicao,
        tipo=TipoEventoExpedicao.CONFERENCIA_MOTORISTA,
        status_anterior=expedicao.status,
        status_novo=expedicao.status,
        descricao=(
            (
                'Registro feito sem internet em '
                + timezone.localtime(agora).strftime('%d/%m às %H:%M')
                + ' e recebido depois. '
                if feito_sem_internet else ''
            )
            + f'Conferência do motorista: {conferidos} item(ns) conferido(s)'
            + (f', {divergencias} com divergência registrada.' if divergencias else '.')
        ),
        dados={
            'conferidos': conferidos,
            'divergencias': divergencias,
            'eh_coleta': eh_coleta,
            'ocorrido_em': agora.isoformat(),
            'feito_sem_internet': bool(feito_sem_internet),
        },
        usuario=ator,
    )
    return {'conferidos': conferidos, 'divergencias': divergencias}


@transaction.atomic
def remover_item_expedicao(expedicao: Expedicao, item: ItemExpedicao, *, usuario=None) -> None:
    _validar_expedicao_editavel_itens(expedicao)
    if item.expedicao_id != expedicao.pk:
        raise ExpedicaoErro('Item não pertence a esta expedição.')
    desc = item.descricao[:80]
    item_id = item.pk
    item.delete()
    _registrar_evento(
        expedicao=expedicao,
        tipo=TipoEventoExpedicao.ATUALIZADA,
        status_anterior=expedicao.status,
        status_novo=expedicao.status,
        descricao=f'Item removido da expedição: {desc}.',
        dados={'item_id': item_id},
        usuario=_usuario_autenticado(usuario),
    )


# ---------------------------------------------------------------------------
# Fase 1B.4 — Registro de Canhoto / Comprovante de Entrega
# ---------------------------------------------------------------------------

_EXTENSOES_CANHOTO_PERMITIDAS = frozenset({'.pdf', '.png', '.jpg', '.jpeg', '.webp'})
_MAX_BYTES_CANHOTO = 10 * 1024 * 1024  # 10 MB


@transaction.atomic
def registrar_canhoto_expedicao(
    expedicao: Expedicao,
    *,
    recebedor_nome: str,
    recebedor_documento: str = '',
    canhoto_observacao: str = '',
    data_hora_entrega_real=None,
    marcar_entregue: bool = False,
    arquivo=None,
    usuario=None,
) -> Expedicao:
    """Registra canhoto/comprovante de entrega (dados do recebedor e anexo opcional)."""
    if expedicao.status == StatusExpedicao.CANCELADO:
        raise ExpedicaoErro('Expedição cancelada não permite registro de canhoto.')

    nome_limpo = str(recebedor_nome or '').strip()
    if not nome_limpo:
        raise ExpedicaoErro('Informe o nome de quem recebeu a entrega.')

    if arquivo is not None:
        nome_arq = str(getattr(arquivo, 'name', '') or '').lower()
        ext = ''
        if '.' in nome_arq:
            ext = f".{nome_arq.rsplit('.', 1)[-1]}"
        if ext not in _EXTENSOES_CANHOTO_PERMITIDAS:
            raise ExpedicaoErro('Formato de comprovante inválido. Use PDF, PNG, JPG ou WEBP.')
        tamanho = int(getattr(arquivo, 'size', 0) or 0)
        if tamanho > _MAX_BYTES_CANHOTO:
            raise ExpedicaoErro('O arquivo de comprovante excede o limite de 10 MB.')

    status_anterior = expedicao.status
    destino = (expedicao.destino_tipo or '').strip().upper()
    status_entrega = (
        StatusExpedicao.ENTREGUE_TRANSPORTADORA
        if destino == 'TRANSPORTADORA'
        else StatusExpedicao.ENTREGUE_CLIENTE
    )
    if marcar_entregue and status_anterior != status_entrega:
        validar_transicao_status(status_anterior, status_entrega)

    estado_anterior = snapshot_expedicao(expedicao)
    ator = _usuario_autenticado(usuario)
    agora = timezone.now()

    expedicao.recebedor_nome = nome_limpo[:120]
    expedicao.recebedor_documento = str(recebedor_documento or '').strip()[:32]
    expedicao.canhoto_observacao = str(canhoto_observacao or '').strip()[:255]
    expedicao.canhoto_registrado_em = agora
    expedicao.canhoto_registrado_por = ator
    if arquivo is not None:
        expedicao.canhoto_arquivo = arquivo
    if data_hora_entrega_real is not None:
        expedicao.data_hora_entrega_real = data_hora_entrega_real
    elif marcar_entregue and not expedicao.data_hora_entrega_real:
        expedicao.data_hora_entrega_real = agora
    if marcar_entregue and status_anterior != status_entrega:
        expedicao.status = status_entrega

    if ator:
        expedicao.atualizado_por = ator
    expedicao.save()

    # Onda 2, Módulo 5: o registro rápido também vira canhoto histórico
    # consultável (status recebido), sem sobrescrever registros anteriores.
    CanhotoEntrega.objects.create(
        expedicao=expedicao,
        cliente=expedicao.cliente,
        pedido_venda=expedicao.pedido_venda,
        faturamento=expedicao.faturamento,
        nfe_saida=expedicao.nfe_saida,
        # Multiempresa: canhoto nasce na empresa da expedição.
        empresa_id=expedicao.empresa_id
        or getattr(expedicao.nfe_saida, 'empresa_emitente_id', None)
        or getattr(expedicao.pedido_venda, 'empresa_emitente_id', None),
        status=StatusCanhoto.RECEBIDO,
        metodo='UPLOAD' if arquivo is not None else 'MANUAL',
        local_tipo=destino if destino in ('CLIENTE', 'TRANSPORTADORA') else '',
        recebedor_nome=expedicao.recebedor_nome,
        recebedor_documento=expedicao.recebedor_documento,
        data_hora_entrega=expedicao.data_hora_entrega_real or agora,
        observacao=expedicao.canhoto_observacao,
        arquivo=expedicao.canhoto_arquivo.name if expedicao.canhoto_arquivo else None,
        registrado_por=ator,
    )

    if marcar_entregue and expedicao.nfe_saida_id:
        expedicao.nfe_saida.entregue_em = expedicao.data_hora_entrega_real or agora
        expedicao.nfe_saida.entrega_local_tipo = (
            'TRANSPORTADORA' if destino == 'TRANSPORTADORA' else 'CLIENTE'
        )
        expedicao.nfe_saida.entrega_recebedor_nome = expedicao.recebedor_nome
        expedicao.nfe_saida.save(update_fields=[
            'entregue_em', 'entrega_local_tipo', 'entrega_recebedor_nome',
        ])

    desc = f'Canhoto registrado — recebedor: {expedicao.recebedor_nome}.'
    if arquivo is not None:
        desc += ' Comprovante anexado.'
    if marcar_entregue and status_anterior != status_entrega:
        desc += f' Status atualizado: {status_anterior} → {status_entrega}.'

    _registrar_evento(
        expedicao=expedicao,
        tipo=TipoEventoExpedicao.CANHOTO_REGISTRADO,
        status_anterior=status_anterior,
        status_novo=expedicao.status,
        descricao=desc,
        dados={
            'recebedor_nome': expedicao.recebedor_nome,
            'possui_arquivo': bool(expedicao.canhoto_arquivo),
            'marcar_entregue': bool(marcar_entregue),
        },
        usuario=ator,
    )
    registrar_expedicao(
        usuario=ator,
        expedicao=expedicao,
        operacao='UPDATE',
        estado_anterior=estado_anterior,
        acao='expedicao_canhoto_registrado',
    )
    return expedicao
