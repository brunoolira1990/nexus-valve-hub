"""Serviços benchmark do Comercial: preço, venda triangular, alçada."""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models_benchmark import (
    AlcadaCompra,
    AprovacaoPedidoCompra,
    HistoricoAprovacaoCompra,
    ItemTabelaPreco,
    TabelaPreco,
    VendaTriangular,
)

CENTAVO = Decimal('0.01')


def _q(valor: Decimal) -> Decimal:
    return Decimal(valor).quantize(CENTAVO, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# Tabela de preço / política comercial
# ---------------------------------------------------------------------------

def consultar_preco(*, empresa_id, produto, data=None, quantidade=Decimal('1')):
    """Preço vigente para a proposta, ou ``None`` se não há tabela aplicável.

    Prioridade: item do produto > item da família do produto; dentro do
    mesmo alvo, maior ``quantidade_minima`` <= quantidade; tabela ativa
    e vigente na data, da empresa. Devolve dict com preço, teto de
    desconto e preço mínimo (preço já com o desconto máximo).
    """
    data = data or date.today()
    quantidade = Decimal(quantidade)
    tabelas = TabelaPreco.objects.filter(
        empresa_id=empresa_id, ativa=True, vigencia_inicio__lte=data,
    ).filter(Q(vigencia_fim__isnull=True) | Q(vigencia_fim__gte=data))
    itens = (
        ItemTabelaPreco.objects.filter(
            tabela__in=tabelas, quantidade_minima__lte=quantidade,
        )
        .filter(
            Q(produto_id=produto.pk)
            | Q(familia_id=getattr(produto, 'familia_id', None)),
        )
        .select_related('tabela')
    )
    # Produto vence família; depois maior faixa de quantidade; por fim a
    # tabela de vigência mais recente.
    def chave(item):
        return (
            1 if item.produto_id else 0,
            item.quantidade_minima,
            item.tabela.vigencia_inicio,
            item.pk,
        )

    candidatos = [i for i in itens if i.produto_id or i.familia_id]
    if not candidatos:
        return None
    item = max(candidatos, key=chave)
    desconto_max = item.desconto_maximo_efetivo
    preco_minimo = _q(item.preco * (Decimal('1') - desconto_max / Decimal('100')))
    return {
        'tabela_id': item.tabela_id,
        'tabela_nome': item.tabela.nome,
        'item_id': item.pk,
        'origem': 'PRODUTO' if item.produto_id else 'FAMILIA',
        'preco': item.preco,
        'desconto_maximo_percentual': desconto_max,
        'preco_minimo': preco_minimo,
        'quantidade_minima': item.quantidade_minima,
        'vigencia_inicio': item.tabela.vigencia_inicio,
        'vigencia_fim': item.tabela.vigencia_fim,
    }


def validar_desconto(*, empresa_id, produto, desconto_percentual,
                     data=None, quantidade=Decimal('1')) -> dict:
    """Confere se o desconto cabe na política; levanta ValidationError se não."""
    consulta = consultar_preco(
        empresa_id=empresa_id, produto=produto, data=data,
        quantidade=quantidade,
    )
    if consulta is None:
        return {'sem_tabela': True, 'desconto_maximo_percentual': None}
    if Decimal(desconto_percentual) > consulta['desconto_maximo_percentual']:
        raise ValidationError(
            f"Desconto de {desconto_percentual}% acima do máximo da "
            f"tabela '{consulta['tabela_nome']}' "
            f"({consulta['desconto_maximo_percentual']}%)."
        )
    return consulta


# ---------------------------------------------------------------------------
# Venda triangular
# ---------------------------------------------------------------------------

def _validar_chave(chave: str, campo: str) -> None:
    chave = (chave or '').strip()
    if chave and (len(chave) != 44 or not chave.isdigit()):
        raise ValidationError({campo: 'Chave de NF-e deve ter 44 dígitos.'})


def referenciar_nf(venda: VendaTriangular, *, tipo: str, numero='',
                   chave='', data_nf=None) -> VendaTriangular:
    """Referencia a NF de venda ou de remessa (não emite nada)."""
    if venda.status == VendaTriangular.Status.CANCELADA:
        raise ValidationError('Venda triangular cancelada não aceita NF.')
    if tipo not in ('venda', 'remessa'):
        raise ValidationError({'tipo': "Use 'venda' ou 'remessa'."})
    if not (numero or chave):
        raise ValidationError('Informe número ou chave da NF.')
    _validar_chave(chave, f'nf_{tipo}_chave')
    setattr(venda, f'nf_{tipo}_numero', (numero or '').strip())
    setattr(venda, f'nf_{tipo}_chave', (chave or '').strip())
    if data_nf:
        setattr(venda, f'nf_{tipo}_data', data_nf)
    venda.save()  # recalcular_status no save
    return venda


def cancelar_venda_triangular(venda: VendaTriangular) -> VendaTriangular:
    if venda.status == VendaTriangular.Status.CONCLUIDA:
        raise ValidationError('Venda triangular concluída não pode cancelar.')
    venda.status = VendaTriangular.Status.CANCELADA
    # save() recalcula status, mas preserva CANCELADA.
    venda.save(update_fields=['status', 'atualizado_em'])
    return venda


# ---------------------------------------------------------------------------
# Alçada de compras
# ---------------------------------------------------------------------------

def alcada_aplicavel(*, empresa_id, valor: Decimal):
    """Faixa ativa mais específica que cobre o valor, ou None (liberado)."""
    valor = Decimal(valor)
    faixas = [
        f for f in AlcadaCompra.objects.filter(empresa_id=empresa_id, ativa=True)
        if f.cobre(valor)
    ]
    if not faixas:
        return None
    return max(faixas, key=lambda f: (f.valor_minimo, f.pk))


def exige_aprovacao(pedido) -> bool:
    return alcada_aplicavel(
        empresa_id=pedido.empresa_id, valor=pedido.valor_total,
    ) is not None


def pedido_liberado(pedido) -> bool:
    """True se não exige aprovação ou se a última solicitação foi aprovada
    para valor >= valor atual do pedido."""
    if not exige_aprovacao(pedido):
        return True
    ultima = pedido.aprovacoes_alcada.order_by('-criado_em', '-id').first()
    return bool(
        ultima
        and ultima.status == AprovacaoPedidoCompra.Status.APROVADA
        and ultima.valor >= pedido.valor_total
    )


@transaction.atomic
def solicitar_aprovacao(pedido, *, solicitante=None):
    """Cria a solicitação pendente; None se o pedido não exige aprovação.

    Idempotente enquanto houver pendente para o mesmo valor.
    """
    faixa = alcada_aplicavel(
        empresa_id=pedido.empresa_id, valor=pedido.valor_total,
    )
    if faixa is None:
        return None
    pendente = pedido.aprovacoes_alcada.filter(
        status=AprovacaoPedidoCompra.Status.PENDENTE,
        valor=pedido.valor_total,
    ).first()
    if pendente is not None:
        return pendente
    aprovacao = AprovacaoPedidoCompra.objects.create(
        pedido_compra=pedido, alcada=faixa, aprovador=faixa.aprovador,
        valor=pedido.valor_total, solicitado_por=solicitante,
    )
    HistoricoAprovacaoCompra.objects.create(
        aprovacao=aprovacao,
        acao=HistoricoAprovacaoCompra.Acao.SOLICITADA,
        usuario=solicitante,
        observacao=f'Faixa a partir de {faixa.valor_minimo}.',
    )
    return aprovacao


def _pode_decidir(aprovacao, usuario) -> bool:
    if usuario is None:
        return False
    if getattr(usuario, 'is_superuser', False):
        return True
    if usuario.groups.filter(name__in=('admin', 'administrador')).exists():
        return True
    return aprovacao.aprovador_id == usuario.pk


@transaction.atomic
def decidir_aprovacao(aprovacao, *, usuario, aprovar: bool, motivo=''):
    if aprovacao.status != AprovacaoPedidoCompra.Status.PENDENTE:
        raise ValidationError('Solicitação já decidida.')
    if not _pode_decidir(aprovacao, usuario):
        raise ValidationError(
            'Somente o aprovador da faixa (ou admin) pode decidir.'
        )
    if not aprovar and not (motivo or '').strip():
        raise ValidationError({'motivo': 'Rejeição exige motivo.'})
    aprovacao.status = (
        AprovacaoPedidoCompra.Status.APROVADA if aprovar
        else AprovacaoPedidoCompra.Status.REJEITADA
    )
    aprovacao.decidido_por = usuario
    aprovacao.decidido_em = timezone.now()
    aprovacao.motivo = (motivo or '').strip()
    aprovacao.save(update_fields=[
        'status', 'decidido_por', 'decidido_em', 'motivo', 'atualizado_em',
    ])
    HistoricoAprovacaoCompra.objects.create(
        aprovacao=aprovacao,
        acao=(HistoricoAprovacaoCompra.Acao.APROVADA if aprovar
              else HistoricoAprovacaoCompra.Acao.REJEITADA),
        usuario=usuario, observacao=aprovacao.motivo,
    )
    pedido = aprovacao.pedido_compra
    if pedido.status in ('AGUARDANDO_APROVACAO', 'REJEITADO_ALCADA', ''):
        pedido.status = 'APROVADO' if aprovar else 'REJEITADO_ALCADA'
        pedido.save(update_fields=['status'])
    return aprovacao


STATUS_AGUARDANDO_APROVACAO = 'AGUARDANDO_APROVACAO'


def _aprovada_para_valor(pedido, valor) -> bool:
    ultima = pedido.aprovacoes_alcada.order_by('-criado_em', '-id').first()
    return bool(
        ultima
        and ultima.status == AprovacaoPedidoCompra.Status.APROVADA
        and ultima.valor >= Decimal(valor)
    )


@transaction.atomic
def registrar_pedido_criado(pedido, *, usuario=None):
    """Primeiro save: dentro da faixa, registra solicitação e marca o
    pedido AGUARDANDO_APROVACAO (a aprovação precisa do pedido salvo).
    Fora da faixa ou já aprovado, não faz nada. Retorna a solicitação
    ou None."""
    faixa = alcada_aplicavel(
        empresa_id=pedido.empresa_id, valor=pedido.valor_total,
    )
    if faixa is None or _aprovada_para_valor(pedido, pedido.valor_total):
        return None
    aprovacao = solicitar_aprovacao(pedido, solicitante=usuario)
    if pedido.status != STATUS_AGUARDANDO_APROVACAO:
        pedido.status = STATUS_AGUARDANDO_APROVACAO
        pedido.save(update_fields=['status'])
    return aprovacao


def validar_save_pedido(pedido, *, empresa_id, valor_total, usuario=None):
    """Bloqueia o save (edição) de pedido dentro da faixa sem aprovação.

    Levanta ValidationError quando o novo valor cai numa faixa ativa,
    não há aprovação para esse valor e quem salva não é o aprovador da
    faixa (nem admin). A solicitação pendente é criada/mantida para o
    aprovador decidir; reduzir o valor para fora da faixa libera.
    """
    faixa = alcada_aplicavel(empresa_id=empresa_id, valor=valor_total)
    if faixa is None:
        return None
    if _aprovada_para_valor(pedido, valor_total):
        return None
    if usuario is not None and (
        getattr(usuario, 'is_superuser', False)
        or usuario.groups.filter(name__in=('admin', 'administrador')).exists()
        or faixa.aprovador_id == usuario.pk
    ):
        return None
    # Garante a solicitação para o valor pretendido (snapshot) sem
    # aplicar as demais alterações do pedido.
    pendente = pedido.aprovacoes_alcada.filter(
        status=AprovacaoPedidoCompra.Status.PENDENTE, valor=valor_total,
    ).first()
    if pendente is None:
        pendente = AprovacaoPedidoCompra.objects.create(
            pedido_compra=pedido, alcada=faixa,
            aprovador=faixa.aprovador, valor=valor_total,
            solicitado_por=usuario,
        )
        HistoricoAprovacaoCompra.objects.create(
            aprovacao=pendente,
            acao=HistoricoAprovacaoCompra.Acao.SOLICITADA,
            usuario=usuario,
            observacao=f'Faixa a partir de {faixa.valor_minimo}.',
        )
    if pedido.status != STATUS_AGUARDANDO_APROVACAO:
        pedido.status = STATUS_AGUARDANDO_APROVACAO
        pedido.save(update_fields=['status'])
    raise ValidationError(
        'Pedido dentro da faixa de alçada '
        f'(a partir de R$ {faixa.valor_minimo}) aguardando aprovação de '
        f'{faixa.aprovador.get_username()}. Save bloqueado até a decisão '
        'do aprovador ou redução do valor para fora da faixa.'
    )
