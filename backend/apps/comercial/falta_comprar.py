"""Visão "o que falta comprar" (item 3, 25/12/2026).

Cruza, por empresa e produto:
  pedidos de venda abertos (quantidade ainda não faturada)
  + estoque mínimo do produto
  − saldo disponível (estoque físico − atendimentos pendentes)
  − compras a caminho (pedido de compra ainda não recebido)
= quantidade sugerida de compra (só entra na lista quem falta > 0).
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from django.db.models import Q, Sum

from apps.cadastros.models import Empresa
from apps.fiscal.models import AtendimentoEstoque, EstoqueCorrida
from apps.produtos.models import Produto

from .models import ItemPedidoCompra, ItemPedidoVenda

ZERO = Decimal('0')
STATUS_VENDA_FECHADO = ('cancelado', 'cancelada', 'faturado', 'faturada', 'concluido', 'concluída')
STATUS_COMPRA_FECHADO = ('cancelado', 'cancelada', 'recebido', 'recebida', 'concluido', 'concluída')


def _dec(v) -> Decimal:
    return Decimal(str(v or 0))


def _pendente_item(item, campo_feito: str) -> Decimal:
    """Quantidade pendente na unidade de estoque do item."""
    base = _dec(item.quantidade_estoque_calculada) or _dec(item.quantidade)
    qtd = _dec(item.quantidade)
    feito = _dec(getattr(item, campo_feito))
    if qtd <= 0:
        return max(base, ZERO)
    fracao_feita = min(feito / qtd, Decimal('1'))
    return max(base * (Decimal('1') - fracao_feita), ZERO)


def _fmt(v: Decimal) -> str:
    return f'{v.quantize(Decimal("0.001"))}'


def montar_falta_comprar(*, empresa_ids=None, busca: str = '') -> dict:
    """empresa_ids None = todas as permitidas (quem chama já aplicou RBAC)."""
    def escopo(qs, campo):
        if empresa_ids is None:
            return qs
        return qs.filter(**{f'{campo}__in': empresa_ids})

    demanda: dict[tuple, Decimal] = defaultdict(lambda: ZERO)
    pedidos_por_chave: dict[tuple, list] = defaultdict(list)
    itens_venda = (
        ItemPedidoVenda.objects.select_related('pedido', 'produto')
        .exclude(status_item='CANCELADO')
        .exclude(pedido__status__in=STATUS_VENDA_FECHADO)
    )
    itens_venda = escopo(itens_venda, 'pedido__empresa_emitente_id')
    for item in itens_venda:
        pendente = _pendente_item(item, 'quantidade_faturada')
        if pendente <= 0:
            continue
        chave = (item.pedido.empresa_emitente_id, item.produto_id)
        demanda[chave] += pendente
        pedidos_por_chave[chave].append(
            {'id': item.pedido_id, 'numero': item.pedido.numero, 'quantidade': _fmt(pendente)}
        )

    a_caminho: dict[tuple, Decimal] = defaultdict(lambda: ZERO)
    compras_por_chave: dict[tuple, list] = defaultdict(list)
    itens_compra = (
        ItemPedidoCompra.objects.select_related('pedido', 'produto')
        .exclude(pedido__status__in=STATUS_COMPRA_FECHADO)
    )
    itens_compra = escopo(itens_compra, 'pedido__empresa_id')
    for item in itens_compra:
        pendente = _pendente_item(item, 'quantidade_recebida')
        if pendente <= 0:
            continue
        chave = (item.pedido.empresa_id, item.produto_id)
        a_caminho[chave] += pendente
        compras_por_chave[chave].append(
            {
                'id': item.pedido_id,
                'numero': item.pedido.numero,
                'fornecedor': item.pedido.fornecedor.razao_social if item.pedido.fornecedor_id else '',
                'quantidade': _fmt(pendente),
                'previsao': item.pedido.data_prevista_entrega.isoformat()
                if item.pedido.data_prevista_entrega
                else None,
            }
        )

    # Produtos candidatos: com demanda, com compra a caminho ou abaixo do mínimo.
    produto_ids = {pid for _, pid in list(demanda) + list(a_caminho)}
    produtos_minimo = Produto.objects.filter(estoque_minimo__gt=0)
    if busca:
        produtos_minimo = produtos_minimo.filter(
            Q(descricao__icontains=busca) | Q(codigo_completo__icontains=busca)
        )
    produto_ids.update(produtos_minimo.values_list('id', flat=True))

    empresas = {e.id: e for e in Empresa.objects.all()}
    if empresa_ids is not None:
        empresas = {i: e for i, e in empresas.items() if i in set(empresa_ids)}
    if not empresas:
        return {'linhas': [], 'resumo': {'produtos_faltando': 0, 'pedidos_abertos': 0, 'compras_a_caminho': 0}}

    produtos = {p.id: p for p in Produto.objects.filter(id__in=produto_ids)}
    if busca:
        termo = busca.strip().lower()
        produtos = {
            i: p
            for i, p in produtos.items()
            if termo in (p.descricao or '').lower() or termo in (p.codigo_completo or '').lower()
        }

    fisico: dict[tuple, Decimal] = defaultdict(lambda: ZERO)
    qs_fisico = EstoqueCorrida.objects.filter(produto_id__in=produtos, em_quarentena=False)
    if empresa_ids is not None:
        qs_fisico = qs_fisico.filter(Q(empresa_id__in=empresa_ids) | Q(empresa__isnull=True))
    for row in qs_fisico.values('empresa_id', 'produto_id').annotate(total=Sum('saldo')):
        # Saldo legado sem empresa vale para a empresa única do escopo;
        # com várias, entra como saldo compartilhado da primeira (sem duplicar).
        emp_id = row['empresa_id'] or next(iter(empresas))
        fisico[(emp_id, row['produto_id'])] += _dec(row['total'])

    comprometido: dict[tuple, Decimal] = defaultdict(lambda: ZERO)
    qs_at = AtendimentoEstoque.objects.filter(
        produto_id__in=produtos,
        status__in=[AtendimentoEstoque.Status.PENDENTE, AtendimentoEstoque.Status.PARCIAL],
    )
    if empresa_ids is not None:
        qs_at = qs_at.filter(nf_saida__empresa_emitente_id__in=empresa_ids)
    for at in qs_at.only('produto_id', 'quantidade_comprometida', 'quantidade_atendida', 'nf_saida_id'):
        pendente = max(_dec(at.quantidade_comprometida) - _dec(at.quantidade_atendida), ZERO)
        emp_id = at.nf_saida.empresa_emitente_id if at.nf_saida_id else None
        comprometido[(emp_id or next(iter(empresas)), at.produto_id)] += pendente

    linhas = []
    for emp_id, empresa in empresas.items():
        for produto in produtos.values():
            chave = (emp_id, produto.id)
            dem = demanda.get(chave, ZERO)
            minimo = _dec(produto.estoque_minimo)
            # Sem demanda e sem mínimo nesta empresa: não é falta daqui.
            if dem <= 0 and minimo <= 0:
                continue
            disponivel = fisico.get(chave, ZERO) - comprometido.get(chave, ZERO)
            caminho = a_caminho.get(chave, ZERO)
            sugerida = dem + minimo - disponivel - caminho
            if sugerida <= 0:
                continue
            linhas.append(
                {
                    'empresa_id': emp_id,
                    'empresa_nome': empresa.nome_fantasia or empresa.razao_social,
                    'produto_id': produto.id,
                    'produto_codigo': produto.codigo_completo or '',
                    'produto_descricao': produto.descricao,
                    'unidade': produto.unidade_estoque or produto.unidade or 'UN',
                    'pedidos_abertos': _fmt(dem),
                    'estoque_minimo': _fmt(minimo),
                    'saldo_disponivel': _fmt(disponivel),
                    'compras_a_caminho': _fmt(caminho),
                    'quantidade_sugerida': _fmt(sugerida),
                    'pedidos_venda': pedidos_por_chave.get(chave, [])[:10],
                    'pedidos_compra': compras_por_chave.get(chave, [])[:10],
                }
            )
    linhas.sort(key=lambda l: -Decimal(l['quantidade_sugerida']))
    return {
        'linhas': linhas,
        'resumo': {
            'produtos_faltando': len(linhas),
            'pedidos_abertos': len({p['id'] for l in linhas for p in l['pedidos_venda']}),
            'compras_a_caminho': len({p['id'] for l in linhas for p in l['pedidos_compra']}),
        },
    }
