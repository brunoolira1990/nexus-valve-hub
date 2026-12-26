"""App do motorista + canhoto assinado na tela (Onda 2, Expedição).

Desenho aprovado pelo Bruno (2026-12-25): o motorista sai com pedido de
compra para COLETAR ou com NF-e para ENTREGAR na transportadora ou no
cliente (tipo Link Monitoramento). Rota do dia em ordem, status
saiu/chegou/coletado/entregou, ocorrência, foto e assinatura na tela de
quem recebeu — ao assinar, a NF-e fica marcada ENTREGUE (cliente ou
transportadora) com o canhoto anexado.

Motorista vê só a rota dele: expedições com ``motorista_usuario`` igual
ao usuário logado. Gestor/admin (superuser ou sem rota própria e com
permissão do módulo) enxerga todas e pode filtrar por motorista.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from apps.expedicao.models import (
    CanhotoEntrega,
    DestinoExpedicao,
    Expedicao,
    MetodoCanhoto,
    StatusCanhoto,
    StatusExpedicao,
    TipoEventoExpedicao,
)
from apps.expedicao.services.expedicao_service import (
    ExpedicaoErro,
    _registrar_evento,
    _usuario_autenticado,
    carregar_itens_origem_expedicao,
    criar_expedicao,
    montar_prefill_origem_expedicao,
    registrar_conferencia_motorista,
    validar_transicao_status,
)

_STATUS_ROTA_ATIVA = (
    StatusExpedicao.AGUARDANDO_SEPARACAO,
    StatusExpedicao.AGUARDANDO_RETIRADA_FORNECEDOR,
    StatusExpedicao.MOTORISTA_ENVIADO,
    StatusExpedicao.CHEGOU_LOCAL,
    StatusExpedicao.RETIRADO_FORNECEDOR,
    StatusExpedicao.EM_TRANSITO,
    StatusExpedicao.OCORRENCIA,
    StatusExpedicao.ENTREGUE_TRANSPORTADORA,
    StatusExpedicao.ENTREGUE_CLIENTE,
)

_EXT_IMAGEM = {'.png', '.jpg', '.jpeg', '.webp'}
_MAX_BYTES_IMAGEM = 10 * 1024 * 1024


def destino_da_expedicao(expedicao: Expedicao) -> str:
    """CLIENTE, TRANSPORTADORA ou FORNECEDOR (coleta)."""
    if expedicao.destino_tipo:
        return expedicao.destino_tipo
    if expedicao.pedido_compra_id and not expedicao.nfe_saida_id:
        return DestinoExpedicao.FORNECEDOR
    if expedicao.transportadora_id and not expedicao.cliente_id:
        return DestinoExpedicao.TRANSPORTADORA
    if expedicao.tipo_operacao in (
        'RETIRADA_FORNECEDOR_TRANSPORTADORA',
    ):
        return DestinoExpedicao.TRANSPORTADORA
    return DestinoExpedicao.CLIENTE


def _endereco_de(obj) -> dict:
    if obj is None:
        return {}
    partes = [
        getattr(obj, 'logradouro', ''),
        getattr(obj, 'numero', ''),
        getattr(obj, 'complemento', ''),
        getattr(obj, 'bairro', ''),
    ]
    cidade_uf = '/'.join(
        x for x in [getattr(obj, 'cidade', ''), getattr(obj, 'uf', '')] if x
    )
    texto = ', '.join(x for x in partes if x)
    if cidade_uf:
        texto = f'{texto} - {cidade_uf}' if texto else cidade_uf
    cep = getattr(obj, 'cep', '') or ''
    if cep:
        texto = f'{texto} - CEP {cep}' if texto else f'CEP {cep}'
    return {
        'nome': getattr(obj, 'nome_fantasia', '') or getattr(obj, 'razao_social', ''),
        'endereco': texto,
        'cidade': getattr(obj, 'cidade', ''),
        'uf': getattr(obj, 'uf', ''),
        'cep': cep,
        'telefone': getattr(obj, 'celular', '') or getattr(obj, 'telefone', ''),
        'contato': (
            getattr(obj, 'contato_responsavel', '')
            or getattr(obj, 'contato', '')
        ),
    }


def _nome_usuario(usuario) -> str:
    if not usuario:
        return ''
    return usuario.get_full_name() or usuario.username


def _resumo_conferencia(itens, etapa: str) -> dict:
    if etapa == 'motorista':
        feitos = [i for i in itens if i.motorista_conferido]
        por = feitos[-1].motorista_conferido_por if feitos else None
        em = feitos[-1].motorista_conferido_em if feitos else None
    else:
        feitos = [i for i in itens if i.conferido]
        por = feitos[-1].conferido_por if feitos else None
        em = feitos[-1].conferido_em if feitos else None
    return {
        'conferidos': len(feitos),
        'total': len(itens),
        'por_nome': _nome_usuario(por),
        'em': em.isoformat() if em else None,
    }


def parada_da_rota(expedicao: Expedicao) -> dict:
    destino = destino_da_expedicao(expedicao)
    alvo = {
        DestinoExpedicao.CLIENTE: expedicao.cliente,
        DestinoExpedicao.TRANSPORTADORA: expedicao.transportadora,
        DestinoExpedicao.FORNECEDOR: expedicao.fornecedor,
    }.get(destino)
    info = _endereco_de(alvo)
    itens = list(expedicao.itens.all()) if hasattr(expedicao, 'itens') else []
    return {
        'id': expedicao.id,
        'codigo': expedicao.codigo,
        'empresa_id': expedicao.empresa_id,
        'empresa_nome': getattr(expedicao.empresa, 'razao_social', '') or '',
        'status': expedicao.status,
        'status_label': expedicao.get_status_display(),
        'tipo_operacao': expedicao.tipo_operacao,
        'destino_tipo': destino,
        'eh_coleta': destino == DestinoExpedicao.FORNECEDOR,
        'destino_nome': info.get('nome', ''),
        'endereco': info.get('endereco', ''),
        'cidade': info.get('cidade', ''),
        'uf': info.get('uf', ''),
        'cep': info.get('cep', ''),
        'telefone': info.get('telefone', ''),
        'contato': info.get('contato', ''),
        'cliente_nome': (
            getattr(expedicao.cliente, 'razao_social', '') if expedicao.cliente_id else ''
        ),
        'fornecedor_nome': (
            getattr(expedicao.fornecedor, 'razao_social', '')
            if expedicao.fornecedor_id else ''
        ),
        'transportadora_nome': (
            getattr(expedicao.transportadora, 'razao_social', '')
            if expedicao.transportadora_id else ''
        ),
        'motorista_usuario': expedicao.motorista_usuario_id,
        'motorista_nome': expedicao.motorista_nome or (
            expedicao.motorista_usuario.get_full_name()
            or expedicao.motorista_usuario.username
            if expedicao.motorista_usuario_id else ''
        ),
        'placa_veiculo': expedicao.placa_veiculo,
        'volumes': expedicao.volumes,
        'peso_bruto': str(expedicao.peso_bruto) if expedicao.peso_bruto is not None else None,
        'rota_data': expedicao.rota_data.isoformat() if expedicao.rota_data else None,
        'rota_ordem': expedicao.rota_ordem,
        'data_prevista_entrega': (
            expedicao.data_prevista_entrega.isoformat()
            if expedicao.data_prevista_entrega else None
        ),
        'data_prevista_retirada': (
            expedicao.data_prevista_retirada.isoformat()
            if expedicao.data_prevista_retirada else None
        ),
        'saiu_em': expedicao.saiu_em.isoformat() if expedicao.saiu_em else None,
        'chegou_em': expedicao.chegou_em.isoformat() if expedicao.chegou_em else None,
        'data_hora_entrega_real': (
            expedicao.data_hora_entrega_real.isoformat()
            if expedicao.data_hora_entrega_real else None
        ),
        'pedido_compra': expedicao.pedido_compra_id,
        'pedido_compra_numero': (
            getattr(expedicao.pedido_compra, 'numero', '')
            if expedicao.pedido_compra_id else ''
        ),
        'pedido_venda_numero': (
            getattr(expedicao.pedido_venda, 'numero', '')
            if expedicao.pedido_venda_id else ''
        ),
        'nfe_saida': expedicao.nfe_saida_id,
        'nfe_saida_numero': (
            str(getattr(expedicao.nfe_saida, 'numero', '') or '')
            if expedicao.nfe_saida_id else ''
        ),
        'nfe_entregue_em': (
            expedicao.nfe_saida.entregue_em.isoformat()
            if expedicao.nfe_saida_id and expedicao.nfe_saida.entregue_em else None
        ),
        'observacoes': expedicao.observacoes,
        'ocorrencia_descricao': expedicao.ocorrencia_descricao,
        'itens_total': len(itens),
        'itens_conferidos': sum(1 for i in itens if i.conferido),
        'itens_motorista_conferidos': sum(
            1 for i in itens if i.motorista_conferido
        ),
        'divergencias': sum(
            (1 if i.divergencia_separacao_motivo else 0)
            + (1 if i.divergencia_motorista_motivo else 0)
            for i in itens
        ),
        'conferencia_separacao': _resumo_conferencia(itens, 'separacao'),
        'conferencia_motorista': _resumo_conferencia(itens, 'motorista'),
        'itens': [
            {
                'id': i.id,
                'descricao': i.descricao,
                'quantidade_prevista': str(i.quantidade_prevista),
                'quantidade_separada': str(i.quantidade_separada),
                'quantidade_motorista': str(i.quantidade_motorista),
                'unidade': i.unidade,
                'lote_corrida': i.lote_corrida,
                'conferido': i.conferido,
                'conferido_por_nome': _nome_usuario(i.conferido_por),
                'conferido_em': i.conferido_em.isoformat() if i.conferido_em else None,
                'divergencia_separacao_motivo': i.divergencia_separacao_motivo,
                'motorista_conferido': i.motorista_conferido,
                'motorista_conferido_por_nome': _nome_usuario(
                    i.motorista_conferido_por
                ),
                'motorista_conferido_em': (
                    i.motorista_conferido_em.isoformat()
                    if i.motorista_conferido_em else None
                ),
                'divergencia_motorista_motivo': i.divergencia_motorista_motivo,
            }
            for i in itens[:100]
        ],
    }


def _base_rota(empresas_ids=None):
    qs = (
        Expedicao.objects.select_related(
            'empresa', 'cliente', 'fornecedor', 'transportadora',
            'motorista_usuario', 'pedido_compra', 'pedido_venda', 'nfe_saida',
        )
        .prefetch_related('itens__conferido_por', 'itens__motorista_conferido_por')
        .filter(status__in=_STATUS_ROTA_ATIVA)
    )
    if empresas_ids is not None:
        qs = qs.filter(empresa_id__in=tuple(empresas_ids))
    return qs


def rota_do_dia(*, usuario, data_rota: date, empresas_ids=None,
                motorista_id: int | None = None) -> dict:
    """Rota do dia: motorista só vê a dele; gestor vê todas/filtra."""
    from apps.core.rbac import usuario_eh_motorista

    qs = _base_rota(empresas_ids).filter(rota_data=data_rota)
    perfil_motorista = usuario_eh_motorista(usuario)
    eh_motorista = perfil_motorista or Expedicao.objects.filter(
        motorista_usuario=usuario
    ).exists()
    if motorista_id:
        qs = qs.filter(motorista_usuario_id=motorista_id)
    elif eh_motorista and not usuario.is_superuser:
        qs = qs.filter(motorista_usuario=usuario)
    paradas = [parada_da_rota(e) for e in qs.order_by('rota_ordem', 'id')]
    concluidas = sum(
        1 for p in paradas
        if p['status'] in (
            StatusExpedicao.ENTREGUE_CLIENTE,
            StatusExpedicao.ENTREGUE_TRANSPORTADORA,
            StatusExpedicao.RETIRADO_FORNECEDOR,
        )
    )
    return {
        'data': data_rota.isoformat(),
        'eh_motorista': perfil_motorista,
        'usuario_id': usuario.pk,
        'motorista': (
            usuario.get_full_name() or usuario.username
        ) if eh_motorista else '',
        'total_paradas': len(paradas),
        'concluidas': concluidas,
        'pendentes': len(paradas) - concluidas,
        'coletas': sum(1 for p in paradas if p['eh_coleta']),
        'entregas': sum(1 for p in paradas if not p['eh_coleta']),
        'paradas': paradas,
    }


def _geo(valor, campo: str) -> Decimal | None:
    if valor is None or str(valor).strip() == '':
        return None
    try:
        return Decimal(str(valor).replace(',', '.'))
    except (InvalidOperation, ValueError) as exc:
        raise ExpedicaoErro(f'{campo} inválida.') from exc


def _validar_imagem(arquivo, campo: str) -> None:
    if arquivo is None:
        return
    nome = str(getattr(arquivo, 'name', '') or '').lower()
    ext = f".{nome.rsplit('.', 1)[-1]}" if '.' in nome else ''
    if ext not in _EXT_IMAGEM:
        raise ExpedicaoErro(f'{campo}: use imagem PNG, JPG ou WEBP.')
    if int(getattr(arquivo, 'size', 0) or 0) > _MAX_BYTES_IMAGEM:
        raise ExpedicaoErro(f'{campo} excede o limite de 10 MB.')


def _garantir_dono_da_rota(expedicao: Expedicao, usuario) -> None:
    if (
        expedicao.motorista_usuario_id
        and expedicao.motorista_usuario_id != usuario.id
        and not usuario.is_superuser
    ):
        raise ExpedicaoErro('Esta parada é de outro motorista.')


def _aplicar_geo(expedicao, latitude, longitude) -> dict:
    lat, lng = _geo(latitude, 'Latitude'), _geo(longitude, 'Longitude')
    if lat is not None:
        expedicao.ultima_latitude = lat
    if lng is not None:
        expedicao.ultima_longitude = lng
    return {
        'latitude': str(lat) if lat is not None else None,
        'longitude': str(lng) if lng is not None else None,
    }


@transaction.atomic
def acao_motorista(expedicao: Expedicao, *, acao: str, usuario,
                   latitude=None, longitude=None, descricao: str = '') -> Expedicao:
    """sair | chegar | ocorrencia — status simples da rota."""
    _garantir_dono_da_rota(expedicao, usuario)
    ator = _usuario_autenticado(usuario)
    agora = timezone.now()
    anterior = expedicao.status
    geo = _aplicar_geo(expedicao, latitude, longitude)
    if acao == 'sair':
        validar_transicao_status(anterior, StatusExpedicao.MOTORISTA_ENVIADO)
        expedicao.status = StatusExpedicao.MOTORISTA_ENVIADO
        expedicao.saiu_em = expedicao.saiu_em or agora
        tipo, desc = TipoEventoExpedicao.MOTORISTA_SAIU, 'Motorista saiu para a rota.'
    elif acao == 'chegar':
        validar_transicao_status(anterior, StatusExpedicao.CHEGOU_LOCAL)
        expedicao.status = StatusExpedicao.CHEGOU_LOCAL
        expedicao.chegou_em = agora
        tipo, desc = TipoEventoExpedicao.MOTORISTA_CHEGOU, 'Motorista chegou ao local.'
    elif acao == 'ocorrencia':
        texto = str(descricao or '').strip()
        if not texto:
            raise ExpedicaoErro('Descreva a ocorrência.')
        validar_transicao_status(anterior, StatusExpedicao.OCORRENCIA)
        expedicao.status = StatusExpedicao.OCORRENCIA
        expedicao.ocorrencia_descricao = texto
        tipo, desc = TipoEventoExpedicao.OCORRENCIA, f'Ocorrência: {texto}'
    else:
        raise ExpedicaoErro('Ação inválida. Use sair, chegar ou ocorrencia.')
    expedicao.atualizado_por = ator
    expedicao.save()
    _registrar_evento(
        expedicao=expedicao, tipo=tipo, status_anterior=anterior,
        status_novo=expedicao.status, descricao=desc, dados=geo, usuario=ator,
    )
    return expedicao


@transaction.atomic
def concluir_parada(expedicao: Expedicao, *, usuario, recebedor_nome: str,
                    recebedor_documento: str = '', observacao: str = '',
                    assinatura=None, foto=None, arquivo=None,
                    latitude=None, longitude=None) -> CanhotoEntrega:
    """Coleta ou entrega concluída com assinatura na tela (ou upload).

    Entrega: cria canhoto RECEBIDO e marca a NF-e ENTREGUE no cliente ou
    na transportadora. Coleta: status RETIRADO_FORNECEDOR e canhoto de
    coleta com a assinatura de quem entregou a mercadoria.
    """
    _garantir_dono_da_rota(expedicao, usuario)
    if expedicao.status == StatusExpedicao.CANCELADO:
        raise ExpedicaoErro('Expedição cancelada não pode ser concluída.')
    nome = str(recebedor_nome or '').strip()
    if not nome:
        raise ExpedicaoErro('Informe o nome de quem recebeu/entregou.')
    if assinatura is None and arquivo is None:
        raise ExpedicaoErro(
            'Assinatura na tela é obrigatória (ou anexe o canhoto assinado).',
        )
    _validar_imagem(assinatura, 'Assinatura')
    _validar_imagem(foto, 'Foto')
    ator = _usuario_autenticado(usuario)
    agora = timezone.now()
    anterior = expedicao.status
    destino = destino_da_expedicao(expedicao)
    eh_coleta = destino == DestinoExpedicao.FORNECEDOR
    geo = _aplicar_geo(expedicao, latitude, longitude)
    lat, lng = _geo(latitude, 'Latitude'), _geo(longitude, 'Longitude')

    if eh_coleta:
        novo_status = StatusExpedicao.RETIRADO_FORNECEDOR
    elif destino == DestinoExpedicao.TRANSPORTADORA:
        novo_status = StatusExpedicao.ENTREGUE_TRANSPORTADORA
    else:
        novo_status = StatusExpedicao.ENTREGUE_CLIENTE
    if anterior != novo_status:
        validar_transicao_status(anterior, novo_status)

    expedicao.status = novo_status
    expedicao.recebedor_nome = nome[:120]
    expedicao.recebedor_documento = str(recebedor_documento or '').strip()[:32]
    expedicao.canhoto_observacao = str(observacao or '').strip()[:255]
    expedicao.canhoto_registrado_em = agora
    expedicao.canhoto_registrado_por = ator
    if eh_coleta:
        expedicao.data_hora_retirada_real = expedicao.data_hora_retirada_real or agora
    else:
        expedicao.data_hora_entrega_real = agora
    expedicao.atualizado_por = ator
    expedicao.save()

    canhoto = CanhotoEntrega.objects.create(
        empresa_id=expedicao.empresa_id,
        expedicao=expedicao,
        cliente=expedicao.cliente,
        pedido_venda=expedicao.pedido_venda,
        faturamento=expedicao.faturamento,
        nfe_saida=expedicao.nfe_saida,
        status=StatusCanhoto.RECEBIDO,
        metodo=MetodoCanhoto.TELA if assinatura is not None else MetodoCanhoto.UPLOAD,
        local_tipo=destino,
        recebedor_nome=expedicao.recebedor_nome,
        recebedor_documento=expedicao.recebedor_documento,
        data_hora_entrega=agora,
        observacao=expedicao.canhoto_observacao,
        arquivo=arquivo,
        assinatura=assinatura,
        foto=foto,
        latitude=lat,
        longitude=lng,
        registrado_por=ator,
    )

    if not eh_coleta and expedicao.nfe_saida_id:
        nfe = expedicao.nfe_saida
        nfe.entregue_em = agora
        nfe.entrega_local_tipo = destino
        nfe.entrega_recebedor_nome = expedicao.recebedor_nome
        nfe.save(update_fields=[
            'entregue_em', 'entrega_local_tipo', 'entrega_recebedor_nome',
        ])

    tipo = (
        TipoEventoExpedicao.COLETA_REALIZADA if eh_coleta
        else TipoEventoExpedicao.ENTREGA_ASSINADA
    )
    rotulo = 'Coleta realizada' if eh_coleta else 'Entrega assinada na tela'
    _registrar_evento(
        expedicao=expedicao, tipo=tipo, status_anterior=anterior,
        status_novo=novo_status,
        descricao=f'{rotulo} — {nome} ({destino.lower()}).',
        dados={**geo, 'canhoto_id': canhoto.id, 'metodo': canhoto.metodo},
        usuario=ator,
    )
    return canhoto


# ---------------------------------------------------------------------------
# Motorista monta a própria rota + conferência da carga (26/12/2026)
# ---------------------------------------------------------------------------

_STATUS_EXP_ATIVA = (
    StatusExpedicao.RASCUNHO,
    StatusExpedicao.AGUARDANDO_SEPARACAO,
    StatusExpedicao.AGUARDANDO_RETIRADA_FORNECEDOR,
    StatusExpedicao.MOTORISTA_ENVIADO,
    StatusExpedicao.CHEGOU_LOCAL,
    StatusExpedicao.EM_TRANSITO,
    StatusExpedicao.OCORRENCIA,
)


def documentos_disponiveis(*, empresas_ids=None, busca: str = '') -> dict:
    """NF-e para entregar e pedidos de compra para coletar.

    Lista o que o motorista pode adicionar à rota dele: notas não
    entregues/canceladas e pedidos de compra ainda não recebidos.
    """
    from django.db.models import Q

    from apps.comercial.models import PedidoCompra
    from apps.fiscal.models import NFeSaida

    termo = (busca or '').strip()
    # Sem busca, só o recente/pendente de verdade: nota antiga não
    # entregue não pode esconder a coleta no fim de uma lista longa
    # ("só tem entregar?", Bruno 26/12/2026). Buscando pelo número ou
    # nome, documento antigo aparece.
    from datetime import timedelta

    hoje = timezone.localdate()
    nfe_qs = (
        NFeSaida.objects.select_related('cliente', 'transportadora')
        .exclude(cancelada_em__isnull=False)
        .exclude(status__in=['CANCELADA', 'CANCELADA_PRODUCAO', 'CANCELADA_HOMOLOGACAO'])
        .exclude(ambiente_emissao__iexact='HOMOLOGACAO')
        .filter(entregue_em__isnull=True)
        .order_by('-data', '-id')
    )
    pc_qs = (
        PedidoCompra.objects.select_related('fornecedor')
        .exclude(status__icontains='cancel')
        .exclude(status__icontains='recebid')
        .order_by('-data', '-id')
    )
    if empresas_ids:
        nfe_qs = nfe_qs.filter(empresa_emitente_id__in=tuple(empresas_ids))
        pc_qs = pc_qs.filter(empresa_id__in=tuple(empresas_ids))
    if not termo:
        nfe_qs = nfe_qs.filter(data__gte=hoje - timedelta(days=60))
        pc_qs = pc_qs.filter(data__gte=hoje - timedelta(days=180))
    if termo:
        nfe_qs = nfe_qs.filter(
            Q(numero__icontains=termo)
            | Q(numero_nfe__icontains=termo)
            | Q(cliente__razao_social__icontains=termo)
        )
        pc_qs = pc_qs.filter(
            Q(numero__icontains=termo)
            | Q(fornecedor__razao_social__icontains=termo)
        )
    notas = list(nfe_qs[:20])
    pedidos = list(pc_qs[:20])
    exp_nfe = {
        e.nfe_saida_id: e
        for e in Expedicao.objects.filter(
            nfe_saida_id__in=[n.pk for n in notas], status__in=_STATUS_EXP_ATIVA,
        ).select_related('motorista_usuario')
    }
    exp_pc = {
        e.pedido_compra_id: e
        for e in Expedicao.objects.filter(
            pedido_compra_id__in=[p.pk for p in pedidos],
            status__in=_STATUS_EXP_ATIVA,
        ).select_related('motorista_usuario')
    }

    def _ja(exp):
        if exp is None:
            return {'ja_na_rota': False, 'motorista_nome': ''}
        return {
            'ja_na_rota': True,
            'motorista_nome': _nome_usuario(exp.motorista_usuario),
        }

    return {
        'notas': [
            {
                'id': n.pk,
                'numero': str(n.numero_nfe or n.numero or n.pk),
                'cliente_nome': n.cliente.razao_social if n.cliente_id else '',
                'transportadora_nome': (
                    n.transportadora.razao_social if n.transportadora_id else ''
                ),
                'data': n.data.isoformat() if n.data else None,
                **_ja(exp_nfe.get(n.pk)),
            }
            for n in notas
        ],
        'pedidos_compra': [
            {
                'id': p.pk,
                'numero': p.numero,
                'fornecedor_nome': (
                    p.fornecedor.razao_social if p.fornecedor_id else ''
                ),
                'data': p.data.isoformat() if p.data else None,
                **_ja(exp_pc.get(p.pk)),
            }
            for p in pedidos
        ],
    }


def _proxima_ordem(usuario, data_rota) -> int:
    ultima = (
        Expedicao.objects.filter(motorista_usuario=usuario, rota_data=data_rota)
        .order_by('-rota_ordem')
        .values_list('rota_ordem', flat=True)
        .first()
    )
    return int(ultima or 0) + 1


@transaction.atomic
def adicionar_parada(
    *,
    usuario,
    documento_tipo: str,
    documento_id: int,
    destino_tipo: str = '',
    data_rota: date | None = None,
    empresas_ids=None,
    motorista_usuario=None,
) -> Expedicao:
    """O motorista adiciona com o que ele está saindo (26/12/2026).

    NF-e vira entrega (cliente ou transportadora); pedido de compra
    vira coleta no fornecedor. Itens carregados do documento. Se já
    existe expedição ativa do documento sem motorista (montada pelo
    escritório), ela é assumida por ele em vez de duplicar.
    """
    from apps.comercial.models import PedidoCompra
    from apps.fiscal.models import NFeSaida

    data_rota = data_rota or timezone.localdate()
    tipo = (documento_tipo or '').strip().lower()
    # Dono da parada: o próprio motorista, ou o motorista que o gestor
    # escolheu na tela. Sem escolha, entra na rota de quem clicou.
    dono = motorista_usuario or usuario
    nome_motorista = _nome_usuario(dono)[:120]

    if tipo in ('nfe', 'nfe_saida', 'nota'):
        nfe = NFeSaida.objects.select_related('cliente', 'transportadora').filter(
            pk=documento_id
        ).first()
        if nfe is None:
            raise ExpedicaoErro('Nota fiscal não encontrada.')
        if empresas_ids and nfe.empresa_emitente_id not in tuple(empresas_ids):
            raise ExpedicaoErro('Esta nota é de outra empresa.')
        destino = (destino_tipo or '').strip().upper() or (
            DestinoExpedicao.TRANSPORTADORA
            if nfe.transportadora_id and not nfe.cliente_id
            else DestinoExpedicao.CLIENTE
        )
        if destino not in (DestinoExpedicao.CLIENTE, DestinoExpedicao.TRANSPORTADORA):
            raise ExpedicaoErro('Destino da entrega: cliente ou transportadora.')
        if destino == DestinoExpedicao.TRANSPORTADORA and not nfe.transportadora_id:
            raise ExpedicaoErro(
                'Esta nota não tem transportadora cadastrada. '
                'Entregue no cliente ou peça ao escritório para vincular a transportadora.'
            )
        existente = (
            Expedicao.objects.filter(nfe_saida_id=nfe.pk, status__in=_STATUS_EXP_ATIVA)
            .order_by('-id')
            .first()
        )
        if existente is not None:
            return _assumir_parada(existente, dono, data_rota, destino)
        prefill = montar_prefill_origem_expedicao(nfe_saida_id=nfe.pk)
        expedicao = criar_expedicao(
            {
                'tipo_operacao': 'ESTOQUE_PROPRIO',
                'status': StatusExpedicao.AGUARDANDO_SEPARACAO,
                'cliente': prefill.get('cliente'),
                'transportadora': prefill.get('transportadora'),
                'pedido_venda': prefill.get('pedido_venda'),
                'faturamento': prefill.get('faturamento'),
                'nfe_saida': nfe.pk,
                'volumes': prefill.get('volumes') or 0,
                'peso_bruto': prefill.get('peso_bruto'),
                'peso_liquido': prefill.get('peso_liquido'),
                'placa_veiculo': prefill.get('placa_veiculo') or '',
                'motorista_usuario': dono.pk,
                'motorista_nome': nome_motorista,
                'destino_tipo': destino,
                'rota_data': data_rota,
                'rota_ordem': _proxima_ordem(dono, data_rota),
            },
            usuario=usuario,
        )
    elif tipo in ('pedido_compra', 'coleta', 'pc'):
        pc = PedidoCompra.objects.select_related('fornecedor').filter(
            pk=documento_id
        ).first()
        if pc is None:
            raise ExpedicaoErro('Pedido de compra não encontrado.')
        if empresas_ids and pc.empresa_id not in tuple(empresas_ids):
            raise ExpedicaoErro('Este pedido de compra é de outra empresa.')
        existente = (
            Expedicao.objects.filter(pedido_compra_id=pc.pk, status__in=_STATUS_EXP_ATIVA)
            .order_by('-id')
            .first()
        )
        if existente is not None:
            return _assumir_parada(
                existente, dono, data_rota, DestinoExpedicao.FORNECEDOR
            )
        expedicao = criar_expedicao(
            {
                'tipo_operacao': 'RETIRADA_FORNECEDOR',
                'status': StatusExpedicao.AGUARDANDO_RETIRADA_FORNECEDOR,
                'fornecedor': pc.fornecedor_id,
                'pedido_compra': pc.pk,
                'motorista_usuario': dono.pk,
                'motorista_nome': nome_motorista,
                'destino_tipo': DestinoExpedicao.FORNECEDOR,
                'rota_data': data_rota,
                'rota_ordem': _proxima_ordem(dono, data_rota),
            },
            usuario=usuario,
        )
    else:
        raise ExpedicaoErro('Escolha uma nota fiscal ou um pedido de compra.')

    try:
        carregar_itens_origem_expedicao(expedicao, origem='auto', usuario=usuario)
    except ExpedicaoErro:
        # Documento sem itens cadastrados: parada entra mesmo assim e a
        # conferência aponta a falta de itens na tela.
        pass
    expedicao.refresh_from_db()
    return expedicao


def _assumir_parada(expedicao, usuario, data_rota, destino) -> Expedicao:
    # Parada que já tem dono não muda de motorista em silêncio — nem
    # quando quem clica é o gestor. Trocar de motorista é decisão
    # explícita no painel de expedição, não efeito colateral de clique.
    if (
        expedicao.motorista_usuario_id
        and expedicao.motorista_usuario_id != usuario.pk
    ):
        dono_atual = _nome_usuario(expedicao.motorista_usuario)
        raise ExpedicaoErro(
            f'Este documento já está na rota de {dono_atual}. '
            'Para trocar de motorista, use o painel de expedição.'
        )
    expedicao.motorista_usuario = usuario
    expedicao.motorista_nome = _nome_usuario(usuario)[:120]
    expedicao.destino_tipo = destino
    expedicao.rota_data = data_rota
    if not expedicao.rota_ordem:
        expedicao.rota_ordem = _proxima_ordem(usuario, data_rota)
    expedicao.atualizado_por = _usuario_autenticado(usuario)
    expedicao.save()
    if not expedicao.itens.exists():
        try:
            carregar_itens_origem_expedicao(
                expedicao, origem='auto', usuario=usuario
            )
        except ExpedicaoErro:
            pass
    expedicao.refresh_from_db()
    return expedicao


@transaction.atomic
def conferir_carga(expedicao: Expedicao, *, usuario, itens_payload) -> dict:
    """Conferência do motorista na parada dele (carga ou coleta)."""
    _garantir_dono_da_rota(expedicao, usuario)
    return registrar_conferencia_motorista(
        expedicao,
        itens_payload,
        usuario=usuario,
        eh_coleta=destino_da_expedicao(expedicao) == DestinoExpedicao.FORNECEDOR,
    )
