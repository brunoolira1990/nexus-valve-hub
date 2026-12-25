"""KPIs das listas do Comercial/Compras (auditoria geral Onda 2).

Só número útil (regra do Bruno): aberto/vencido/a faturar/atrasado —
nada de soma que não diz nada. Escopo de empresa e vendedor externo são
aplicados por quem chama (``aplicar_escopo_empresa`` da ViewSet).
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone


def _soma(qs, campo='valor_total'):
    return qs.aggregate(v=Sum(campo))['v'] or Decimal('0')


def _mes_atual(qs, campo='data'):
    hoje = timezone.localdate()
    return qs.filter(**{f'{campo}__year': hoje.year, f'{campo}__month': hoje.month})


def resumo_propostas(qs):
    hoje = timezone.localdate()
    abertas = qs.exclude(
        Q(status__icontains='convertid')
        | Q(status__icontains='rejeitad')
        | Q(status__icontains='cancelad')
    )
    return {
        'total': qs.count(),
        'abertas': abertas.count(),
        'valor_abertas': str(_soma(abertas)),
        'vencidas': abertas.filter(validade__lt=hoje).count(),
        'vencendo_7d': abertas.filter(
            validade__gte=hoje, validade__lte=hoje + timedelta(days=7),
        ).count(),
        'convertidas_mes': _mes_atual(
            qs.filter(status__icontains='convertid'),
        ).count(),
    }


def resumo_pedidos_venda(qs):
    a_faturar = qs.exclude(
        Q(status__icontains='faturad') | Q(status__icontains='cancelad')
    )
    faturados_mes = _mes_atual(qs.filter(status__icontains='faturad'))
    return {
        'total': qs.count(),
        'a_faturar': a_faturar.count(),
        'valor_a_faturar': str(_soma(a_faturar)),
        'faturados_mes': faturados_mes.count(),
        'valor_faturado_mes': str(_soma(faturados_mes)),
    }


def resumo_pedidos_compra(qs):
    hoje = timezone.localdate()
    aguardando = qs.exclude(
        Q(status__iexact='recebido') | Q(status__icontains='cancelad')
    )
    return {
        'total': qs.count(),
        'aguardando_recebimento': aguardando.count(),
        'valor_aguardando': str(_soma(aguardando)),
        'atrasados': aguardando.filter(data_prevista_entrega__lt=hoje).count(),
        'parcialmente_recebidos': qs.filter(
            status__icontains='parcialmente',
        ).count(),
        'recebidos': qs.filter(status__iexact='recebido').count(),
    }


def resumo_cotacoes(qs):
    hoje = timezone.localdate()
    abertas = qs.exclude(
        Q(status__icontains='conclu') | Q(status__icontains='cancelad')
    )
    return {
        'total': qs.count(),
        'abertas': abertas.count(),
        'prazo_vencido': abertas.filter(prazo_resposta__lt=hoje).count(),
        'concluidas_mes': _mes_atual(
            qs.filter(status__icontains='conclu'), campo='data',
        ).count(),
    }
