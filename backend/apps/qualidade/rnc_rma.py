"""RNC/RMA (Onda 2, Modulo 10): servico de qualidade.

Constroi sobre o que ja existia, sem duplicar:
- Certificados CQ/CF deste app: o RNC pode vincular o certificado.
- Estoque avancado (M7): deposito/localizacao da quarentena e trilha
  ``MovimentacaoEstoqueManual`` (kardex). O saldo em quarentena e um
  ``EstoqueCorrida`` marcado ``em_quarentena`` — fora do disponivel,
  da reserva e da baixa de montagem — numa corrida propria do item.
- Expedicao/canhoto (M5), pedido de venda (M8) e NF-e: vinculos de
  rastreabilidade do RNC/RMA. Nenhuma NF-e e emitida aqui: credito,
  vale, reenvio e ressarcimento sao registros operacionais.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import (
    AcaoCorretiva,
    AutorizacaoDevolucao,
    CompensacaoRma,
    DisposicaoRnc,
    EficaciaAcaoCorretiva,
    EventoQualidade,
    ItemAutorizacaoDevolucao,
    MotivoRnc,
    OrigemRnc,
    RegistroNaoConformidade,
    RessarcimentoRma,
    SeveridadeRnc,
    StatusAcaoCorretiva,
    StatusRma,
    StatusRnc,
    TipoAcaoCorretiva,
    TipoRma,
)

ZERO = Decimal('0')
QTD = Decimal('0.001')
MOEDA = Decimal('0.01')

STATUS_RNC_ABERTOS = [
    StatusRnc.ABERTA, StatusRnc.EM_ANALISE, StatusRnc.AGUARDANDO_CLIENTE,
    StatusRnc.AGUARDANDO_FORNECEDOR, StatusRnc.EM_CORRECAO,
]
STATUS_RMA_ABERTOS = [
    StatusRma.AUTORIZADA, StatusRma.AGUARDANDO_RECEBIMENTO,
    StatusRma.RECEBIDA_PARCIAL, StatusRma.RECEBIDA, StatusRma.EM_INSPECAO,
]


def _dec(valor) -> Decimal:
    if valor is None or valor == '':
        return ZERO
    return Decimal(str(valor))


def _qtd(valor) -> Decimal:
    return _dec(valor).quantize(QTD, rounding=ROUND_HALF_UP)


def _moeda(valor) -> Decimal:
    return _dec(valor).quantize(MOEDA, rounding=ROUND_HALF_UP)


def _usuario_ou_none(usuario):
    return usuario if getattr(usuario, 'is_authenticated', False) else None


def _gerar_numero(modelo, prefixo: str, *, hoje=None) -> str:
    """PREFIXO-AAAA-NNNN sequencial no ano (unique e a trava final)."""
    hoje = hoje or timezone.localdate()
    base = f'{prefixo}-{hoje.year}-'
    ultimo = (
        modelo.objects.filter(numero__startswith=base)
        .order_by('-numero').values_list('numero', flat=True).first()
    )
    sequencia = 1
    if ultimo:
        try:
            sequencia = int(ultimo.rsplit('-', 1)[-1]) + 1
        except (ValueError, IndexError):
            sequencia = modelo.objects.filter(numero__startswith=base).count() + 1
    return f'{base}{sequencia:04d}'


def _evento(*, rnc=None, rma=None, tipo, descricao='', anterior='', novo='', usuario=None):
    return EventoQualidade.objects.create(
        rnc=rnc, rma=rma, tipo=tipo, descricao=(descricao or '').strip(),
        status_anterior=anterior or '', status_novo=novo or '',
        registrado_por=_usuario_ou_none(usuario),
    )


def _existe(modelo_path: str, pk, campo: str):
    """Resolve FK opcional por id, recusando id inexistente."""
    if not pk:
        return None
    from django.apps import apps as django_apps

    app_label, model_name = modelo_path.split('.')
    modelo = django_apps.get_model(app_label, model_name)
    obj = modelo.objects.filter(pk=pk).first()
    if obj is None:
        raise ValidationError({campo: f'{campo} nao encontrado.'})
    return obj


# ---------------------------------------------------------------------------
# RNC
# ---------------------------------------------------------------------------

@transaction.atomic
def criar_rnc(*, dados: dict, usuario=None) -> RegistroNaoConformidade:
    from apps.produtos.models import Produto

    origem = (dados.get('origem') or '').strip().upper()
    if origem not in OrigemRnc.values:
        raise ValidationError({'origem': 'Origem deve ser CLIENTE, FORNECEDOR ou INTERNO.'})
    produto = Produto.objects.filter(pk=dados.get('produto')).first()
    if produto is None:
        raise ValidationError({'produto': 'Produto nao encontrado.'})
    titulo = (dados.get('titulo') or '').strip()
    if not titulo:
        raise ValidationError({'titulo': 'Informe o titulo da nao conformidade.'})
    cliente = _existe('cadastros.Cliente', dados.get('cliente'), 'cliente')
    fornecedor = _existe('cadastros.Fornecedor', dados.get('fornecedor'), 'fornecedor')
    motivo = (dados.get('motivo') or MotivoRnc.OUTRO).strip().upper()
    if motivo not in MotivoRnc.values:
        raise ValidationError({'motivo': 'Motivo invalido.'})
    severidade = (dados.get('severidade') or SeveridadeRnc.MEDIA).strip().upper()
    if severidade not in SeveridadeRnc.values:
        raise ValidationError({'severidade': 'Severidade invalida.'})
    disposicao = (dados.get('disposicao') or DisposicaoRnc.PENDENTE).strip().upper()
    if disposicao not in DisposicaoRnc.values:
        raise ValidationError({'disposicao': 'Disposicao invalida.'})
    quantidade = _qtd(dados.get('quantidade_afetada'))
    if quantidade < ZERO:
        raise ValidationError({'quantidade_afetada': 'Quantidade nao pode ser negativa.'})

    pedido = _existe('comercial.PedidoVenda', dados.get('pedido_venda'), 'pedido_venda')
    item_pedido = _existe(
        'comercial.ItemPedidoVenda', dados.get('item_pedido_venda'),
        'item_pedido_venda',
    )
    if item_pedido is not None:
        if item_pedido.produto_id != produto.id:
            raise ValidationError({
                'item_pedido_venda': 'Item do pedido e de outro produto.',
            })
        if pedido is None:
            pedido = item_pedido.pedido
    if pedido is not None and cliente is None:
        cliente = pedido.cliente
    if origem == OrigemRnc.CLIENTE and cliente is None:
        raise ValidationError({'cliente': 'RNC de cliente exige o cliente.'})
    if origem == OrigemRnc.FORNECEDOR and fornecedor is None:
        raise ValidationError({'fornecedor': 'RNC de fornecedor exige o fornecedor.'})
    empresa_id = dados.get('empresa') or None
    if not empresa_id and pedido is not None and pedido.empresa_emitente_id:
        empresa_id = pedido.empresa_emitente_id

    rnc = RegistroNaoConformidade.objects.create(
        numero=_gerar_numero(RegistroNaoConformidade, 'RNC'),
        empresa_id=empresa_id,
        origem=origem,
        produto=produto,
        quantidade_afetada=quantidade,
        cliente=cliente,
        fornecedor=fornecedor,
        pedido_venda=pedido,
        item_pedido_venda=item_pedido,
        nfe_saida=_existe('fiscal.NFeSaida', dados.get('nfe_saida'), 'nfe_saida'),
        nfe_entrada=_existe('fiscal.NFeEntrada', dados.get('nfe_entrada'), 'nfe_entrada'),
        expedicao=_existe('expedicao.Expedicao', dados.get('expedicao'), 'expedicao'),
        canhoto=_existe('expedicao.CanhotoEntrega', dados.get('canhoto'), 'canhoto'),
        certificado_qualidade=_existe(
            'qualidade.CertificadoQualidade',
            dados.get('certificado_qualidade'), 'certificado_qualidade',
        ),
        corrida=_existe('corridas.Corrida', dados.get('corrida'), 'corrida'),
        titulo=titulo,
        descricao=(dados.get('descricao') or '').strip(),
        motivo=motivo,
        severidade=severidade,
        disposicao=disposicao,
        responsavel=(dados.get('responsavel') or '').strip(),
        prazo_resolucao=dados.get('prazo_resolucao') or None,
        causa_raiz=(dados.get('causa_raiz') or '').strip(),
        criado_por=_usuario_ou_none(usuario),
    )
    _evento(
        rnc=rnc, tipo='ABERTURA', novo=rnc.status, usuario=usuario,
        descricao=f'RNC aberto ({rnc.get_origem_display()}): {titulo}',
    )
    return rnc


_TRANSICOES_RNC = {
    StatusRnc.ABERTA: {
        StatusRnc.EM_ANALISE, StatusRnc.AGUARDANDO_CLIENTE,
        StatusRnc.AGUARDANDO_FORNECEDOR, StatusRnc.EM_CORRECAO,
    },
    StatusRnc.EM_ANALISE: {
        StatusRnc.AGUARDANDO_CLIENTE, StatusRnc.AGUARDANDO_FORNECEDOR,
        StatusRnc.EM_CORRECAO, StatusRnc.ABERTA,
    },
    StatusRnc.AGUARDANDO_CLIENTE: {StatusRnc.EM_ANALISE, StatusRnc.EM_CORRECAO},
    StatusRnc.AGUARDANDO_FORNECEDOR: {StatusRnc.EM_ANALISE, StatusRnc.EM_CORRECAO},
    StatusRnc.EM_CORRECAO: {
        StatusRnc.EM_ANALISE, StatusRnc.AGUARDANDO_CLIENTE,
        StatusRnc.AGUARDANDO_FORNECEDOR,
    },
}


@transaction.atomic
def transicionar_rnc(rnc, *, novo_status, observacao='', usuario=None):
    novo = (novo_status or '').strip().upper()
    if novo not in StatusRnc.values:
        raise ValidationError({'status': 'Status invalido.'})
    if rnc.status in (StatusRnc.CONCLUIDA, StatusRnc.CANCELADA):
        raise ValidationError({'status': 'RNC encerrado nao muda de status.'})
    if novo == StatusRnc.CONCLUIDA:
        return concluir_rnc(rnc, observacao=observacao, usuario=usuario)
    if novo == StatusRnc.CANCELADA:
        return cancelar_rnc(rnc, motivo=observacao, usuario=usuario)
    if novo not in _TRANSICOES_RNC.get(rnc.status, set()):
        raise ValidationError({
            'status': f'Transicao {rnc.status} -> {novo} nao permitida.',
        })
    anterior = rnc.status
    rnc.status = novo
    rnc.save(update_fields=['status', 'atualizado_em'])
    _evento(
        rnc=rnc, tipo='STATUS', anterior=anterior, novo=novo,
        descricao=observacao, usuario=usuario,
    )
    return rnc


@transaction.atomic
def concluir_rnc(rnc, *, disposicao=None, causa_raiz=None, observacao='', usuario=None):
    if rnc.status in (StatusRnc.CONCLUIDA, StatusRnc.CANCELADA):
        raise ValidationError({'status': 'RNC ja encerrado.'})
    if disposicao:
        valor = disposicao.strip().upper()
        if valor not in DisposicaoRnc.values:
            raise ValidationError({'disposicao': 'Disposicao invalida.'})
        rnc.disposicao = valor
    if causa_raiz is not None and causa_raiz.strip():
        rnc.causa_raiz = causa_raiz.strip()
    if rnc.disposicao == DisposicaoRnc.PENDENTE:
        raise ValidationError({
            'disposicao': 'Defina a disposicao antes de concluir o RNC.',
        })
    abertas = rnc.acoes.filter(
        status__in=[StatusAcaoCorretiva.ABERTA, StatusAcaoCorretiva.EM_ANDAMENTO],
    ).count()
    if abertas:
        raise ValidationError({
            'acoes': f'Ha {abertas} acao(oes) do plano ainda abertas; conclua ou cancele antes.',
        })
    nao_eficazes = list(rnc.acoes.filter(
        status=StatusAcaoCorretiva.CONCLUIDA,
        eficacia=EficaciaAcaoCorretiva.NAO_EFICAZ,
    ))
    for acao in nao_eficazes:
        # Superada por acao posterior concluida e verificada eficaz.
        superada = rnc.acoes.filter(
            status=StatusAcaoCorretiva.CONCLUIDA,
            eficacia=EficaciaAcaoCorretiva.EFICAZ,
            criado_em__gt=acao.verificada_em or acao.criado_em,
        ).exists()
        if not superada:
            raise ValidationError({
                'acoes': (
                    'Ha acao verificada como nao eficaz sem nova acao '
                    'eficaz depois dela; trate antes de concluir.'
                ),
            })
    anterior = rnc.status
    rnc.status = StatusRnc.CONCLUIDA
    rnc.concluida_em = timezone.now()
    rnc.save()
    _evento(
        rnc=rnc, tipo='CONCLUSAO', anterior=anterior, novo=rnc.status,
        descricao=observacao or f'Disposicao: {rnc.get_disposicao_display()}',
        usuario=usuario,
    )
    return rnc


@transaction.atomic
def cancelar_rnc(rnc, *, motivo='', usuario=None):
    if rnc.status in (StatusRnc.CONCLUIDA, StatusRnc.CANCELADA):
        raise ValidationError({'status': 'RNC ja encerrado.'})
    anterior = rnc.status
    rnc.status = StatusRnc.CANCELADA
    rnc.cancelada_em = timezone.now()
    rnc.motivo_cancelamento = (motivo or '').strip()
    rnc.save()
    _evento(
        rnc=rnc, tipo='CANCELAMENTO', anterior=anterior, novo=rnc.status,
        descricao=motivo, usuario=usuario,
    )
    return rnc


# ---------------------------------------------------------------------------
# Plano de acao
# ---------------------------------------------------------------------------

@transaction.atomic
def criar_acao(rnc, *, dados: dict, usuario=None) -> AcaoCorretiva:
    if rnc.status in (StatusRnc.CONCLUIDA, StatusRnc.CANCELADA):
        raise ValidationError({'rnc': 'RNC encerrado nao recebe nova acao.'})
    descricao = (dados.get('descricao') or '').strip()
    if not descricao:
        raise ValidationError({'descricao': 'Descreva a acao.'})
    tipo = (dados.get('tipo') or TipoAcaoCorretiva.CORRETIVA).strip().upper()
    if tipo not in TipoAcaoCorretiva.values:
        raise ValidationError({'tipo': 'Tipo de acao invalido.'})
    acao = AcaoCorretiva.objects.create(
        rnc=rnc, tipo=tipo, descricao=descricao,
        responsavel=(dados.get('responsavel') or '').strip(),
        prazo=dados.get('prazo') or None,
        criado_por=_usuario_ou_none(usuario),
    )
    _evento(
        rnc=rnc, tipo='ACAO_CRIADA', usuario=usuario,
        descricao=f'{acao.get_tipo_display()}: {descricao}',
    )
    return acao


@transaction.atomic
def concluir_acao(acao, *, observacao='', usuario=None):
    if acao.status in (StatusAcaoCorretiva.CONCLUIDA, StatusAcaoCorretiva.CANCELADA):
        raise ValidationError({'status': 'Acao ja encerrada.'})
    acao.status = StatusAcaoCorretiva.CONCLUIDA
    acao.concluida_em = timezone.now()
    acao.save(update_fields=['status', 'concluida_em', 'atualizado_em'])
    _evento(
        rnc=acao.rnc, tipo='ACAO_CONCLUIDA', usuario=usuario,
        descricao=observacao or acao.descricao,
    )
    return acao


@transaction.atomic
def cancelar_acao(acao, *, motivo='', usuario=None):
    if acao.status in (StatusAcaoCorretiva.CONCLUIDA, StatusAcaoCorretiva.CANCELADA):
        raise ValidationError({'status': 'Acao ja encerrada.'})
    acao.status = StatusAcaoCorretiva.CANCELADA
    acao.save(update_fields=['status', 'atualizado_em'])
    _evento(
        rnc=acao.rnc, tipo='ACAO_CANCELADA', usuario=usuario,
        descricao=motivo or acao.descricao,
    )
    return acao


@transaction.atomic
def verificar_eficacia(acao, *, eficacia, observacao='', usuario=None):
    if acao.status != StatusAcaoCorretiva.CONCLUIDA:
        raise ValidationError({
            'status': 'Verificacao de eficacia exige a acao concluida.',
        })
    valor = (eficacia or '').strip().upper()
    if valor not in (EficaciaAcaoCorretiva.EFICAZ, EficaciaAcaoCorretiva.NAO_EFICAZ):
        raise ValidationError({'eficacia': 'Informe EFICAZ ou NAO_EFICAZ.'})
    acao.eficacia = valor
    acao.verificada_em = timezone.now()
    acao.verificada_por = _usuario_ou_none(usuario)
    acao.observacao_verificacao = (observacao or '').strip()
    acao.save(update_fields=[
        'eficacia', 'verificada_em', 'verificada_por',
        'observacao_verificacao', 'atualizado_em',
    ])
    _evento(
        rnc=acao.rnc, tipo='ACAO_EFICACIA', usuario=usuario,
        descricao=f'{acao.get_eficacia_display()}: {observacao}'.strip(),
    )
    return acao


# ---------------------------------------------------------------------------
# RMA: autorizacao, recebimento em quarentena, inspecao e destino
# ---------------------------------------------------------------------------

def _deposito_quarentena_padrao(empresa_id):
    """Deposito QUARENTENA da empresa (criado sob demanda, padrao M9)."""
    from apps.core.empresa_escopo import empresa_padrao_pk_ou_criar
    from apps.fiscal.models import DepositoEstoque

    empresa_id = empresa_id or empresa_padrao_pk_ou_criar()
    deposito, _ = DepositoEstoque.objects.get_or_create(
        empresa_id=empresa_id, codigo='QUARENTENA',
        defaults={'nome': 'Quarentena — Qualidade/RMA', 'ativo': True},
    )
    return deposito


def _fornecedor_corrida_quarentena(rma):
    """Corrida exige fornecedor: usa o do ressarcimento ou interno unico."""
    if rma.fornecedor_id:
        return rma.fornecedor
    from apps.cadastros.models import Fornecedor

    existente = Fornecedor.objects.filter(
        razao_social='QUARENTENA QUALIDADE NEXUS',
    ).first()
    if existente is not None:
        return existente
    cnpj = ''
    if rma.empresa_id and rma.empresa and rma.empresa.cnpj:
        cnpj = rma.empresa.cnpj
    if cnpj and Fornecedor.objects.filter(cnpj=cnpj).exists():
        return Fornecedor.objects.filter(cnpj=cnpj).first()
    if not cnpj:
        cnpj = '00.000.000/0001-91'
    fornecedor, _ = Fornecedor.objects.get_or_create(
        cnpj=cnpj,
        defaults={
            'razao_social': 'QUARENTENA QUALIDADE NEXUS',
            'nome_fantasia': 'Quarentena qualidade', 'uf': 'SP',
        },
    )
    return fornecedor


@transaction.atomic
def criar_rma(*, dados: dict, usuario=None) -> AutorizacaoDevolucao:
    from apps.produtos.models import Produto

    rnc = _existe('qualidade.RegistroNaoConformidade', dados.get('rnc'), 'rnc')
    tipo = (dados.get('tipo') or TipoRma.DEVOLUCAO_CLIENTE).strip().upper()
    if tipo not in TipoRma.values:
        raise ValidationError({'tipo': 'Tipo de RMA invalido.'})
    cliente = _existe('cadastros.Cliente', dados.get('cliente'), 'cliente')
    fornecedor = _existe('cadastros.Fornecedor', dados.get('fornecedor'), 'fornecedor')
    pedido = _existe('comercial.PedidoVenda', dados.get('pedido_venda'), 'pedido_venda')
    empresa_id = dados.get('empresa') or None
    if rnc is not None:
        cliente = cliente or rnc.cliente
        fornecedor = fornecedor or rnc.fornecedor
        pedido = pedido or rnc.pedido_venda
        empresa_id = empresa_id or rnc.empresa_id
    if pedido is not None and cliente is None:
        cliente = pedido.cliente
    if tipo in (TipoRma.DEVOLUCAO_CLIENTE, TipoRma.TROCA_CLIENTE) and cliente is None:
        raise ValidationError({'cliente': 'RMA de cliente exige o cliente.'})
    if tipo in (TipoRma.GARANTIA_FORNECEDOR, TipoRma.DEVOLUCAO_FORNECEDOR) \
            and fornecedor is None:
        raise ValidationError({'fornecedor': 'RMA de fornecedor exige o fornecedor.'})

    linhas = dados.get('itens') or []
    if not linhas and rnc is not None:
        linhas = [{
            'produto': rnc.produto_id,
            'quantidade_autorizada': str(rnc.quantidade_afetada or '1'),
            'corrida_origem': rnc.corrida_id,
        }]
    if not linhas:
        raise ValidationError({'itens': 'Informe ao menos um item autorizado.'})

    deposito = _existe(
        'fiscal.DepositoEstoque', dados.get('deposito_quarentena'),
        'deposito_quarentena',
    ) or _deposito_quarentena_padrao(empresa_id)
    if not empresa_id:
        empresa_id = deposito.empresa_id
    localizacao = _existe(
        'fiscal.LocalizacaoEstoque', dados.get('localizacao_quarentena'),
        'localizacao_quarentena',
    )
    if localizacao is not None and localizacao.deposito_id != deposito.id:
        raise ValidationError({
            'localizacao_quarentena': 'Localizacao e de outro deposito.',
        })

    rma = AutorizacaoDevolucao.objects.create(
        numero=_gerar_numero(AutorizacaoDevolucao, 'RMA'),
        empresa_id=empresa_id,
        rnc=rnc,
        tipo=tipo,
        cliente=cliente,
        fornecedor=fornecedor,
        pedido_venda=pedido,
        nfe_saida=_existe('fiscal.NFeSaida', dados.get('nfe_saida'), 'nfe_saida')
        or (rnc.nfe_saida if rnc else None),
        nfe_entrada=_existe('fiscal.NFeEntrada', dados.get('nfe_entrada'), 'nfe_entrada')
        or (rnc.nfe_entrada if rnc else None),
        expedicao=_existe('expedicao.Expedicao', dados.get('expedicao'), 'expedicao')
        or (rnc.expedicao if rnc else None),
        validade_autorizacao=dados.get('validade_autorizacao') or None,
        deposito_quarentena=deposito,
        localizacao_quarentena=localizacao,
        ressarcimento_status=(
            RessarcimentoRma.PENDENTE if fornecedor is not None
            else RessarcimentoRma.NAO_APLICAVEL
        ),
        responsavel=(dados.get('responsavel') or '').strip(),
        observacao=(dados.get('observacao') or '').strip(),
        criado_por=_usuario_ou_none(usuario),
    )
    for linha in linhas:
        produto = Produto.objects.filter(
            pk=linha.get('produto') or linha.get('produto_id'),
        ).first()
        if produto is None:
            raise ValidationError({'itens': 'Produto do item nao encontrado.'})
        quantidade = _qtd(
            linha.get('quantidade_autorizada') or linha.get('quantidade'),
        )
        if quantidade <= ZERO:
            raise ValidationError({
                'itens': 'Quantidade autorizada deve ser positiva.',
            })
        valor = linha.get('valor_unitario')
        ItemAutorizacaoDevolucao.objects.create(
            rma=rma,
            produto=produto,
            corrida_origem=_existe(
                'corridas.Corrida', linha.get('corrida_origem'), 'corrida_origem',
            ),
            quantidade_autorizada=quantidade,
            valor_unitario=(
                _dec(valor).quantize(Decimal('0.0001'))
                if valor not in (None, '')
                else _dec(produto.preco_custo).quantize(Decimal('0.0001'))
            ),
        )
    _evento(
        rma=rma, tipo='AUTORIZACAO', novo=rma.status, usuario=usuario,
        descricao=f'RMA autorizado ({rma.get_tipo_display()})'
        + (f' a partir do {rnc.numero}' if rnc else ''),
    )
    if rnc is not None:
        _evento(
            rnc=rnc, tipo='RMA_AUTORIZADO', usuario=usuario,
            descricao=f'{rma.numero} autorizado a partir deste RNC.',
        )
    return rma


def _atualizar_status_recebimento(rma):
    itens = list(ItemAutorizacaoDevolucao.objects.filter(rma_id=rma.id))
    autorizado = sum((_dec(i.quantidade_autorizada) for i in itens), ZERO)
    recebido = sum((_dec(i.quantidade_recebida) for i in itens), ZERO)
    quarentena = sum((_dec(i.quantidade_em_quarentena) for i in itens), ZERO)
    retrabalho = sum((_dec(i.quantidade_retrabalho) for i in itens), ZERO)
    if rma.status in (StatusRma.CONCLUIDA, StatusRma.CANCELADA):
        return
    if recebido <= ZERO:
        novo = StatusRma.AGUARDANDO_RECEBIMENTO \
            if rma.status != StatusRma.AUTORIZADA else StatusRma.AUTORIZADA
    elif recebido < autorizado:
        novo = StatusRma.RECEBIDA_PARCIAL
    elif quarentena > ZERO or retrabalho > ZERO:
        novo = StatusRma.EM_INSPECAO if rma.status == StatusRma.EM_INSPECAO \
            else StatusRma.RECEBIDA
    else:
        novo = StatusRma.EM_INSPECAO
    if novo != rma.status:
        rma.status = novo
        rma.save(update_fields=['status', 'atualizado_em'])


def _corrida_item(rma, item, sufixo=''):
    from apps.corridas.models import Corrida

    numero = f'{rma.numero}-{item.id}{sufixo}'
    corrida, _ = Corrida.objects.get_or_create(
        numero=numero, produto_id=item.produto_id,
        defaults={
            'fornecedor': _fornecedor_corrida_quarentena(rma),
            'data_recebimento': timezone.localdate(),
            'nf_entrada': '',
        },
    )
    return corrida


def _movimentar(rma, item, corrida, tipo, quantidade, antes, depois,
                deposito_id, localizacao_id, motivo, usuario):
    from apps.fiscal.models import MovimentacaoEstoqueManual

    return MovimentacaoEstoqueManual.objects.create(
        empresa_id=rma.empresa_id,
        produto_id=item.produto_id,
        corrida_id=corrida.id if corrida else None,
        deposito_id=deposito_id,
        localizacao_id=localizacao_id,
        tipo=tipo,
        quantidade_assinada=quantidade,
        saldo_antes=antes,
        saldo_depois=depois,
        motivo=motivo,
        criado_por=_usuario_ou_none(usuario),
    )


@transaction.atomic
def receber_item_rma(rma, *, item_id, quantidade, usuario=None):
    """Entrada do material devolvido na quarentena (fora do disponivel)."""
    from apps.fiscal.models import (
        EstoqueCorrida,
        TipoMovimentacaoEstoqueManual,
    )

    if rma.status in (StatusRma.CONCLUIDA, StatusRma.CANCELADA):
        raise ValidationError({'status': 'RMA encerrado nao recebe material.'})
    if rma.validade_autorizacao and rma.validade_autorizacao < timezone.localdate():
        raise ValidationError({
            'validade_autorizacao': 'Autorizacao vencida; reautorize antes de receber.',
        })
    item = rma.itens.select_related('produto').filter(pk=item_id).first()
    if item is None:
        raise ValidationError({'item': 'Item nao encontrado neste RMA.'})
    qtd = _qtd(quantidade)
    if qtd <= ZERO:
        raise ValidationError({'quantidade': 'Quantidade recebida deve ser positiva.'})
    if qtd > item.quantidade_pendente_recebimento:
        raise ValidationError({
            'quantidade': (
                f'Recebimento acima do autorizado: pendente '
                f'{item.quantidade_pendente_recebimento:.3f}.'
            ),
        })
    if item.corrida_quarentena_id is None:
        item.corrida_quarentena = _corrida_item(rma, item)
    estoque, _ = EstoqueCorrida.objects.select_for_update().get_or_create(
        produto_id=item.produto_id, corrida_id=item.corrida_quarentena_id,
        defaults={'saldo': ZERO, 'em_quarentena': True},
    )
    antes = _dec(estoque.saldo)
    estoque.saldo = antes + qtd
    estoque.em_quarentena = True
    estoque.empresa_id = rma.empresa_id or estoque.empresa_id
    estoque.deposito_id = rma.deposito_quarentena_id or estoque.deposito_id
    estoque.localizacao_id = rma.localizacao_quarentena_id or estoque.localizacao_id
    estoque.save()
    _movimentar(
        rma, item, item.corrida_quarentena,
        TipoMovimentacaoEstoqueManual.ENTRADA_QUARENTENA_RMA,
        qtd, antes, _dec(estoque.saldo),
        estoque.deposito_id, estoque.localizacao_id,
        f'Entrada em quarentena do {rma.numero}', usuario,
    )
    item.quantidade_recebida = _dec(item.quantidade_recebida) + qtd
    item.quantidade_em_quarentena = _dec(item.quantidade_em_quarentena) + qtd
    item.save()
    _atualizar_status_recebimento(rma)
    _evento(
        rma=rma, tipo='RECEBIMENTO_QUARENTENA', novo=rma.status, usuario=usuario,
        descricao=(
            f'{qtd:.3f} x {item.produto.codigo_completo or item.produto.descricao} '
            f'em quarentena ({rma.deposito_quarentena})'
        ),
    )
    return rma


def _liberar_para_estoque_bom(rma, item, qtd, deposito_destino_id, usuario):
    """Move qtd da quarentena para saldo bom em corrida liberada propria."""
    from apps.fiscal.models import (
        EstoqueCorrida,
        TipoMovimentacaoEstoqueManual,
    )

    origem = EstoqueCorrida.objects.select_for_update().filter(
        produto_id=item.produto_id, corrida_id=item.corrida_quarentena_id,
    ).first()
    if origem is None or _dec(origem.saldo) < qtd:
        raise ValidationError({
            'quantidade': 'Saldo em quarentena insuficiente para liberar.',
        })
    antes = _dec(origem.saldo)
    origem.saldo = antes - qtd
    origem.save(update_fields=['saldo'])
    _movimentar(
        rma, item, item.corrida_quarentena,
        TipoMovimentacaoEstoqueManual.SAIDA_QUARENTENA_RMA,
        -qtd, antes, _dec(origem.saldo),
        origem.deposito_id, origem.localizacao_id,
        f'Saida da quarentena do {rma.numero} (aprovado na inspecao)', usuario,
    )
    corrida_ok = _corrida_item(rma, item, sufixo='-OK')
    destino, _ = EstoqueCorrida.objects.select_for_update().get_or_create(
        produto_id=item.produto_id, corrida_id=corrida_ok.id,
        defaults={'saldo': ZERO, 'em_quarentena': False},
    )
    antes_destino = _dec(destino.saldo)
    destino.saldo = antes_destino + qtd
    destino.em_quarentena = False
    destino.empresa_id = rma.empresa_id or destino.empresa_id
    if deposito_destino_id:
        destino.deposito_id = deposito_destino_id
    destino.save()
    _movimentar(
        rma, item, corrida_ok,
        TipoMovimentacaoEstoqueManual.LIBERACAO_QUARENTENA_RMA,
        qtd, antes_destino, _dec(destino.saldo),
        destino.deposito_id, destino.localizacao_id,
        f'Liberacao da quarentena do {rma.numero} para estoque bom', usuario,
    )


def _baixar_quarentena(rma, item, qtd, motivo, usuario):
    from apps.fiscal.models import (
        EstoqueCorrida,
        TipoMovimentacaoEstoqueManual,
    )

    origem = EstoqueCorrida.objects.select_for_update().filter(
        produto_id=item.produto_id, corrida_id=item.corrida_quarentena_id,
    ).first()
    if origem is None or _dec(origem.saldo) < qtd:
        raise ValidationError({
            'quantidade': 'Saldo em quarentena insuficiente para a baixa.',
        })
    antes = _dec(origem.saldo)
    origem.saldo = antes - qtd
    origem.save(update_fields=['saldo'])
    _movimentar(
        rma, item, item.corrida_quarentena,
        TipoMovimentacaoEstoqueManual.SAIDA_QUARENTENA_RMA,
        -qtd, antes, _dec(origem.saldo),
        origem.deposito_id, origem.localizacao_id, motivo, usuario,
    )


@transaction.atomic
def inspecionar_item_rma(rma, *, item_id, destinos: dict, deposito_destino=None,
                        observacao='', usuario=None):
    """Inspecao: distribui a quarentena entre bom/retrabalho/descarte/fornecedor."""
    if rma.status in (StatusRma.CONCLUIDA, StatusRma.CANCELADA):
        raise ValidationError({'status': 'RMA encerrado nao inspeciona.'})
    item = rma.itens.select_related('produto').filter(pk=item_id).first()
    if item is None:
        raise ValidationError({'item': 'Item nao encontrado neste RMA.'})
    bom = _qtd(destinos.get('estoque_bom'))
    retrabalho = _qtd(destinos.get('retrabalho'))
    descarte = _qtd(destinos.get('descarte'))
    dev_fornecedor = _qtd(destinos.get('devolucao_fornecedor'))
    total = bom + retrabalho + descarte + dev_fornecedor
    if total <= ZERO:
        raise ValidationError({
            'destinos': 'Informe ao menos um destino da inspecao.',
        })
    if min(bom, retrabalho, descarte, dev_fornecedor) < ZERO:
        raise ValidationError({'destinos': 'Quantidades nao podem ser negativas.'})
    if total > _dec(item.quantidade_em_quarentena):
        raise ValidationError({
            'destinos': (
                f'Destinos somam {total:.3f}, acima da quarentena '
                f'({item.quantidade_em_quarentena:.3f}).'
            ),
        })
    deposito = _existe(
        'fiscal.DepositoEstoque', deposito_destino, 'deposito_destino',
    )
    if bom > ZERO:
        _liberar_para_estoque_bom(
            rma, item, bom, deposito.id if deposito else None, usuario,
        )
        item.quantidade_estoque_bom = _dec(item.quantidade_estoque_bom) + bom
    if descarte > ZERO:
        _baixar_quarentena(
            rma, item, descarte,
            f'Descarte apos inspecao do {rma.numero}', usuario,
        )
        item.quantidade_descartada = _dec(item.quantidade_descartada) + descarte
    if dev_fornecedor > ZERO:
        _baixar_quarentena(
            rma, item, dev_fornecedor,
            f'Devolucao ao fornecedor do {rma.numero}', usuario,
        )
        item.quantidade_devolvida_fornecedor = (
            _dec(item.quantidade_devolvida_fornecedor) + dev_fornecedor
        )
    # Retrabalho continua fisicamente na quarentena ate concluir.
    item.quantidade_retrabalho = _dec(item.quantidade_retrabalho) + retrabalho
    item.quantidade_em_quarentena = _dec(item.quantidade_em_quarentena) - total
    item.inspecionado_em = timezone.now()
    item.inspecionado_por = _usuario_ou_none(usuario)
    if observacao.strip():
        item.observacao_inspecao = observacao.strip()
    item.save()
    if rma.status == StatusRma.RECEBIDA:
        rma.status = StatusRma.EM_INSPECAO
        rma.save(update_fields=['status', 'atualizado_em'])
    _atualizar_status_recebimento(rma)
    _evento(
        rma=rma, tipo='INSPECAO', novo=rma.status, usuario=usuario,
        descricao=(
            f'Inspecao {item.produto.codigo_completo or item.produto.descricao}: '
            f'bom {bom:.3f}, retrabalho {retrabalho:.3f}, '
            f'descarte {descarte:.3f}, fornecedor {dev_fornecedor:.3f}. '
            f'{observacao}'.strip()
        ),
    )
    return rma


@transaction.atomic
def concluir_retrabalho_rma(rma, *, item_id, quantidade, destino='ESTOQUE_BOM',
                            deposito_destino=None, observacao='', usuario=None):
    if rma.status in (StatusRma.CONCLUIDA, StatusRma.CANCELADA):
        raise ValidationError({'status': 'RMA encerrado.'})
    item = rma.itens.select_related('produto').filter(pk=item_id).first()
    if item is None:
        raise ValidationError({'item': 'Item nao encontrado neste RMA.'})
    qtd = _qtd(quantidade)
    if qtd <= ZERO or qtd > _dec(item.quantidade_retrabalho):
        raise ValidationError({
            'quantidade': (
                f'Quantidade fora do retrabalho pendente '
                f'({item.quantidade_retrabalho:.3f}).'
            ),
        })
    destino = (destino or 'ESTOQUE_BOM').strip().upper()
    if destino == 'ESTOQUE_BOM':
        deposito = _existe(
            'fiscal.DepositoEstoque', deposito_destino, 'deposito_destino',
        )
        _liberar_para_estoque_bom(
            rma, item, qtd, deposito.id if deposito else None, usuario,
        )
        item.quantidade_estoque_bom = _dec(item.quantidade_estoque_bom) + qtd
    elif destino == 'DESCARTE':
        _baixar_quarentena(
            rma, item, qtd,
            f'Descarte apos retrabalho do {rma.numero}', usuario,
        )
        item.quantidade_descartada = _dec(item.quantidade_descartada) + qtd
    else:
        raise ValidationError({'destino': 'Destino deve ser ESTOQUE_BOM ou DESCARTE.'})
    item.quantidade_retrabalho = _dec(item.quantidade_retrabalho) - qtd
    item.save()
    _atualizar_status_recebimento(rma)
    _evento(
        rma=rma, tipo='RETRABALHO_CONCLUIDO', novo=rma.status, usuario=usuario,
        descricao=f'Retrabalho de {qtd:.3f} -> {destino}. {observacao}'.strip(),
    )
    return rma


@transaction.atomic
def registrar_compensacao_rma(rma, *, tipo, valor=None, observacao='', usuario=None):
    """Credito/vale/reenvio/reembolso: registro operacional, sem NF-e."""
    valor_tipo = (tipo or '').strip().upper()
    if valor_tipo not in CompensacaoRma.values or valor_tipo == CompensacaoRma.PENDENTE:
        raise ValidationError({'compensacao_tipo': 'Tipo de compensacao invalido.'})
    rma.compensacao_tipo = valor_tipo
    if valor not in (None, ''):
        rma.valor_credito = _moeda(valor)
    elif valor_tipo in (CompensacaoRma.CREDITO_VALE, CompensacaoRma.REEMBOLSO):
        # Sugestao: valor recebido x valor unitario snapshot dos itens.
        rma.valor_credito = _moeda(sum(
            (_dec(i.quantidade_recebida) * _dec(i.valor_unitario)
             for i in rma.itens.all()), ZERO,
        ))
    if observacao.strip():
        rma.compensacao_observacao = observacao.strip()
    rma.compensacao_registrada_em = timezone.now()
    rma.save()
    _evento(
        rma=rma, tipo='COMPENSACAO', usuario=usuario,
        descricao=(
            f'{rma.get_compensacao_tipo_display()}: '
            f'R$ {rma.valor_credito:.2f}. {observacao}'.strip()
        ),
    )
    return rma


@transaction.atomic
def registrar_ressarcimento_rma(rma, *, status_ressarcimento, valor=None,
                                fornecedor=None, observacao='', usuario=None):
    valor_status = (status_ressarcimento or '').strip().upper()
    if valor_status not in RessarcimentoRma.values:
        raise ValidationError({'ressarcimento_status': 'Status invalido.'})
    if fornecedor:
        rma.fornecedor = _existe('cadastros.Fornecedor', fornecedor, 'fornecedor')
    rma.ressarcimento_status = valor_status
    if valor not in (None, ''):
        rma.valor_ressarcimento = _moeda(valor)
    rma.save()
    _evento(
        rma=rma, tipo='RESSARCIMENTO_FORNECEDOR', usuario=usuario,
        descricao=(
            f'{rma.get_ressarcimento_status_display()}: '
            f'R$ {rma.valor_ressarcimento:.2f}. {observacao}'.strip()
        ),
    )
    return rma


@transaction.atomic
def concluir_rma(rma, *, observacao='', usuario=None):
    if rma.status in (StatusRma.CONCLUIDA, StatusRma.CANCELADA):
        raise ValidationError({'status': 'RMA ja encerrado.'})
    itens = list(ItemAutorizacaoDevolucao.objects.filter(rma_id=rma.id))
    pendente_recebimento = sum(
        (_dec(i.quantidade_pendente_recebimento) for i in itens), ZERO,
    )
    if pendente_recebimento > ZERO:
        raise ValidationError({
            'itens': (
                f'Ainda faltam receber {pendente_recebimento:.3f} do autorizado; '
                'receba tudo ou cancele o RMA.'
            ),
        })
    em_quarentena = sum((_dec(i.quantidade_em_quarentena) for i in itens), ZERO)
    em_retrabalho = sum((_dec(i.quantidade_retrabalho) for i in itens), ZERO)
    if em_quarentena > ZERO or em_retrabalho > ZERO:
        raise ValidationError({
            'itens': (
                f'Ha material sem destino: quarentena {em_quarentena:.3f}, '
                f'retrabalho {em_retrabalho:.3f}. Inspecione antes de concluir.'
            ),
        })
    if rma.tipo in (TipoRma.DEVOLUCAO_CLIENTE, TipoRma.TROCA_CLIENTE) \
            and rma.compensacao_tipo == CompensacaoRma.PENDENTE:
        raise ValidationError({
            'compensacao_tipo': (
                'Registre a compensacao ao cliente (credito/vale, reenvio, '
                'reembolso ou sem compensacao) antes de concluir.'
            ),
        })
    anterior = rma.status
    rma.status = StatusRma.CONCLUIDA
    rma.concluida_em = timezone.now()
    rma.save()
    _evento(
        rma=rma, tipo='CONCLUSAO', anterior=anterior, novo=rma.status,
        descricao=observacao, usuario=usuario,
    )
    return rma


@transaction.atomic
def cancelar_rma(rma, *, motivo='', usuario=None):
    if rma.status in (StatusRma.CONCLUIDA, StatusRma.CANCELADA):
        raise ValidationError({'status': 'RMA ja encerrado.'})
    recebido = sum(
        (_dec(i.quantidade_recebida) for i in rma.itens.all()), ZERO,
    )
    if recebido > ZERO:
        raise ValidationError({
            'status': 'RMA com material recebido nao cancela; inspecione e conclua.',
        })
    anterior = rma.status
    rma.status = StatusRma.CANCELADA
    rma.cancelada_em = timezone.now()
    rma.motivo_cancelamento = (motivo or '').strip()
    rma.save()
    _evento(
        rma=rma, tipo='CANCELAMENTO', anterior=anterior, novo=rma.status,
        descricao=motivo, usuario=usuario,
    )
    return rma


# ---------------------------------------------------------------------------
# Painel (padrao BI)
# ---------------------------------------------------------------------------

def montar_painel_rnc_rma(*, empresa_id=None, hoje: date | None = None) -> dict:
    hoje = hoje or timezone.localdate()
    rncs = RegistroNaoConformidade.objects.select_related(
        'produto', 'cliente', 'fornecedor',
    )
    rmas = AutorizacaoDevolucao.objects.select_related('cliente', 'fornecedor')
    acoes = AcaoCorretiva.objects.select_related('rnc')
    if empresa_id:
        rncs = rncs.filter(empresa_id=empresa_id)
        rmas = rmas.filter(empresa_id=empresa_id)
        acoes = acoes.filter(rnc__empresa_id=empresa_id)
    rncs = list(rncs)
    rmas = list(rmas.prefetch_related('itens__produto'))
    acoes = list(acoes)

    abertos = [r for r in rncs if r.status in STATUS_RNC_ABERTOS]
    concluidos = [r for r in rncs if r.status == StatusRnc.CONCLUIDA]
    inicio_mes = hoje.replace(day=1)
    concluidos_mes = [
        r for r in concluidos
        if r.concluida_em and r.concluida_em.date() >= inicio_mes
    ]
    tempos = [
        (r.concluida_em - r.criado_em).total_seconds() / 86400
        for r in concluidos if r.concluida_em and r.criado_em
    ]
    tempo_medio_dias = (
        Decimal(str(sum(tempos) / len(tempos))).quantize(
            Decimal('0.1'), rounding=ROUND_HALF_UP,
        ) if tempos else ZERO
    )
    criticos = [
        r for r in abertos
        if r.severidade in (SeveridadeRnc.ALTA, SeveridadeRnc.CRITICA)
    ]
    atrasados = [
        r for r in abertos if r.prazo_resolucao and r.prazo_resolucao < hoje
    ]
    acoes_abertas = [
        a for a in acoes
        if a.status in (StatusAcaoCorretiva.ABERTA, StatusAcaoCorretiva.EM_ANDAMENTO)
    ]
    acoes_vencidas = [a for a in acoes_abertas if a.prazo and a.prazo < hoje]
    acoes_eficacia_pendente = [
        a for a in acoes
        if a.status == StatusAcaoCorretiva.CONCLUIDA
        and a.eficacia == EficaciaAcaoCorretiva.PENDENTE
    ]

    rmas_abertos = [r for r in rmas if r.status in STATUS_RMA_ABERTOS]
    valor_quarentena = ZERO
    qtd_quarentena = ZERO
    valor_credito_aberto = ZERO
    for rma in rmas:
        for item in rma.itens.all():
            valor_quarentena += _dec(item.quantidade_em_quarentena) * _dec(
                item.valor_unitario,
            )
            valor_quarentena += _dec(item.quantidade_retrabalho) * _dec(
                item.valor_unitario,
            )
            qtd_quarentena += _dec(item.quantidade_em_quarentena) + _dec(
                item.quantidade_retrabalho,
            )
        if rma.status in STATUS_RMA_ABERTOS:
            valor_credito_aberto += _dec(rma.valor_credito)
    ressarcimento_pendente = sum(
        (_dec(r.valor_ressarcimento) for r in rmas
         if r.ressarcimento_status in (
             RessarcimentoRma.PENDENTE, RessarcimentoRma.ACORDADO,
         )), ZERO,
    )

    def _agrupar(registros, chave_fn, rotulo_fn):
        grupos: dict = {}
        for registro in registros:
            chave = chave_fn(registro)
            if chave is None:
                continue
            grupo = grupos.setdefault(chave, {
                'chave': str(chave), 'rotulo': rotulo_fn(registro),
                'total': 0, 'abertos': 0,
            })
            grupo['total'] += 1
            if registro.status in STATUS_RNC_ABERTOS:
                grupo['abertos'] += 1
        return sorted(grupos.values(), key=lambda g: (-g['total'], g['rotulo']))[:8]

    por_fornecedor = _agrupar(
        rncs,
        lambda r: r.fornecedor_id,
        lambda r: r.fornecedor.razao_social if r.fornecedor_id else '',
    )
    por_cliente = _agrupar(
        rncs,
        lambda r: r.cliente_id,
        lambda r: r.cliente.razao_social if r.cliente_id else '',
    )
    por_produto = _agrupar(
        rncs,
        lambda r: r.produto_id,
        lambda r: (
            f'{r.produto.codigo_completo} — {r.produto.descricao}'
            if r.produto.codigo_completo else r.produto.descricao
        ),
    )
    por_motivo = _agrupar(
        rncs, lambda r: r.motivo, lambda r: r.get_motivo_display(),
    )
    por_origem = _agrupar(
        rncs, lambda r: r.origem, lambda r: r.get_origem_display(),
    )
    por_severidade = _agrupar(
        abertos, lambda r: r.severidade, lambda r: r.get_severidade_display(),
    )

    proximos_prazos = sorted(
        [r for r in abertos if r.prazo_resolucao],
        key=lambda r: (r.prazo_resolucao, r.id),
    )[:8]
    acoes_proximas = sorted(
        [a for a in acoes_abertas if a.prazo], key=lambda a: (a.prazo, a.id),
    )[:8]

    return {
        'empresa_id': empresa_id,
        'gerado_em': timezone.now().isoformat(),
        'kpis': {
            'rnc_abertos': len(abertos),
            'rnc_criticos': len(criticos),
            'rnc_atrasados': len(atrasados),
            'rnc_concluidos_mes': len(concluidos_mes),
            'tempo_medio_resolucao_dias': f'{tempo_medio_dias:.1f}',
            'rma_abertos': len(rmas_abertos),
            'quantidade_em_quarentena': f'{qtd_quarentena:.3f}',
            'valor_em_quarentena': f'{_moeda(valor_quarentena):.2f}',
            'valor_credito_aberto': f'{_moeda(valor_credito_aberto):.2f}',
            'ressarcimento_pendente': f'{_moeda(ressarcimento_pendente):.2f}',
            'acoes_abertas': len(acoes_abertas),
            'acoes_vencidas': len(acoes_vencidas),
            'acoes_eficacia_pendente': len(acoes_eficacia_pendente),
        },
        'por_fornecedor': por_fornecedor,
        'por_cliente': por_cliente,
        'por_produto': por_produto,
        'por_motivo': por_motivo,
        'por_origem': por_origem,
        'por_severidade_abertos': por_severidade,
        'proximos_prazos': [
            {
                'id': r.id, 'numero': r.numero, 'titulo': r.titulo,
                'produto_descricao': r.produto.descricao,
                'origem': r.origem, 'origem_label': r.get_origem_display(),
                'severidade': r.severidade,
                'severidade_label': r.get_severidade_display(),
                'status': r.status, 'status_label': r.get_status_display(),
                'prazo_resolucao': (
                    r.prazo_resolucao.isoformat() if r.prazo_resolucao else None
                ),
                'atrasado': bool(r.prazo_resolucao and r.prazo_resolucao < hoje),
            }
            for r in proximos_prazos
        ],
        'acoes_proximas': [
            {
                'id': a.id, 'rnc_id': a.rnc_id, 'rnc_numero': a.rnc.numero,
                'tipo': a.tipo, 'tipo_label': a.get_tipo_display(),
                'descricao': a.descricao, 'responsavel': a.responsavel,
                'prazo': a.prazo.isoformat() if a.prazo else None,
                'status': a.status, 'status_label': a.get_status_display(),
                'vencida': bool(a.prazo and a.prazo < hoje),
            }
            for a in acoes_proximas
        ],
        'rmas_recentes': [
            {
                'id': r.id, 'numero': r.numero, 'tipo': r.tipo,
                'tipo_label': r.get_tipo_display(),
                'cliente_nome': r.cliente.razao_social if r.cliente_id else '',
                'fornecedor_nome': (
                    r.fornecedor.razao_social if r.fornecedor_id else ''
                ),
                'status': r.status, 'status_label': r.get_status_display(),
                'valor_credito': f'{_moeda(r.valor_credito):.2f}',
                'criado_em': r.criado_em.isoformat() if r.criado_em else None,
            }
            for r in rmas[:8]
        ],
    }
