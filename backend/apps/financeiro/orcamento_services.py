"""Orçado x realizado: realizado a partir dos títulos financeiros.

Critério do realizado: título não cancelado, da empresa, tipo
RECEBER (receita) ou PAGAR (despesa), competência do mês (campo
``competencia``; sem competência, ``data_emissao``), somando
``valor_original``. Centro/categoria do orçamento, quando preenchidos,
filtram; nulos consolidam todos.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Sum
from django.db.models.functions import Coalesce, ExtractMonth, ExtractYear

from .models import TituloFinanceiro
from .models_orcamento import Orcamento

CENTAVO = Decimal('0.01')


def _q(valor) -> Decimal:
    return Decimal(valor or 0).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def realizado_do_orcamento(orcamento: Orcamento) -> Decimal:
    tipo_titulo = (
        TituloFinanceiro.Tipo.RECEBER
        if orcamento.tipo == Orcamento.Tipo.RECEITA
        else TituloFinanceiro.Tipo.PAGAR
    )
    qs = (
        TituloFinanceiro.objects.filter(
            empresa_id=orcamento.empresa_id,
            tipo=tipo_titulo,
            cancelado=False,
        )
        .annotate(
            _ano=ExtractYear(Coalesce('competencia', 'data_emissao')),
            _mes=ExtractMonth(Coalesce('competencia', 'data_emissao')),
        )
        .filter(_ano=orcamento.ano, _mes=orcamento.mes)
    )
    if orcamento.centro_custo_id:
        qs = qs.filter(centro_custo_id=orcamento.centro_custo_id)
    if orcamento.categoria_id:
        qs = qs.filter(categoria_id=orcamento.categoria_id)
    return _q(qs.aggregate(total=Sum('valor_original'))['total'])


def comparativo(orcamento: Orcamento) -> dict:
    realizado = realizado_do_orcamento(orcamento)
    orcado = _q(orcamento.valor_orcado)
    variacao = _q(realizado - orcado)
    percentual = None
    if orcado:
        percentual = (realizado / orcado * Decimal('100')).quantize(
            CENTAVO, rounding=ROUND_HALF_UP,
        )
    return {
        'orcamento_id': orcamento.pk,
        'competencia': orcamento.competencia,
        'tipo': orcamento.tipo,
        'centro_custo_id': orcamento.centro_custo_id,
        'categoria_id': orcamento.categoria_id,
        'valor_orcado': orcado,
        'valor_realizado': realizado,
        'variacao': variacao,
        'percentual_realizado': percentual,
        # Despesa acima do orçado é estouro; receita abaixo é frustração.
        'estourado': (
            realizado > orcado
            if orcamento.tipo == Orcamento.Tipo.DESPESA
            else realizado < orcado
        ),
    }


def comparativo_empresa(*, empresa_id, ano: int, mes: int) -> dict:
    orcamentos = Orcamento.objects.filter(
        empresa_id=empresa_id, ano=ano, mes=mes,
    ).order_by('tipo', 'centro_custo_id', 'categoria_id')
    linhas = [comparativo(o) for o in orcamentos]
    totais = {}
    for tipo in Orcamento.Tipo.values:
        do_tipo = [l for l in linhas if l['tipo'] == tipo]
        totais[tipo] = {
            'valor_orcado': _q(sum((l['valor_orcado'] for l in do_tipo), Decimal('0'))),
            'valor_realizado': _q(sum((l['valor_realizado'] for l in do_tipo), Decimal('0'))),
        }
    return {
        'competencia': f'{ano:04d}-{mes:02d}',
        'linhas': linhas,
        'totais': totais,
    }
