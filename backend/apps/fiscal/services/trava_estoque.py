"""Detecção de efeitos físicos vinculados à conferência de entrada.

A leitura opcionalmente bloqueia as linhas na transação externa do chamador.
A serialização depende também dos escritores de estoque respeitarem a mesma ordem.
"""

from __future__ import annotations

from typing import TypedDict

from django.db import connection
from django.db.models import Q
from django.db.transaction import TransactionManagementError

from apps.corridas.models import Corrida
from apps.fiscal.models import (
    AtendimentoEstoque,
    AtendimentoEstoqueLinha,
    EstoqueBarra,
    EstoqueCorrida,
    ItemNFeEntradaConferencia,
    ItemNFeEntradaConferenciaCorridaSplit,
    NFeEntradaConferencia,
)


class ElementosAfetadosEstoque(TypedDict):
    conferencia: list[int]
    itens: list[int]
    splits: list[int]
    barras: list[int]
    linhas_atendimento: list[int]


class TravaEstoque(TypedDict):
    bloqueado: bool
    motivo: str
    elementos_afetados: ElementosAfetadosEstoque


def detectar_trava_estoque(conferencia_id: int, *, for_update: bool = False) -> TravaEstoque:
    """Lê sinais; opcionalmente mantém locks até o fim da transação do chamador."""
    if for_update and not connection.in_atomic_block:
        raise TransactionManagementError('A trava de estoque exige uma transação externa.')
    conferencias = NFeEntradaConferencia.objects.only('id', 'estoque_aplicado_em')
    itens = ItemNFeEntradaConferencia.objects.filter(conferencia_id=conferencia_id)
    if for_update:
        conferencias = conferencias.select_for_update(of=('self',))
    conferencia = conferencias.get(pk=conferencia_id)
    if for_update:
        # Determinístico: cabeçalho, todos os itens, depois estruturas existentes.
        linhas_item = list(itens.select_for_update(of=('self',)).order_by('pk'))
        ids = [item.pk for item in linhas_item]
        linhas_split = list(
            ItemNFeEntradaConferenciaCorridaSplit.objects.filter(item_conferencia_id__in=ids)
            .select_for_update(of=('self',)).order_by('pk')
        )
        list(EstoqueBarra.objects.filter(item_conferencia_id__in=ids)
             .select_for_update(of=('self',)).order_by('pk'))
        linhas_atendimento = list(
            AtendimentoEstoqueLinha.objects.filter(
                Q(conferencia_id=conferencia_id) | Q(item_conferencia_id__in=ids),
            ).select_for_update(of=('self',)).order_by('pk')
        )
        list(AtendimentoEstoque.objects.filter(
            pk__in={linha.atendimento_id for linha in linhas_atendimento},
        ).select_for_update(of=('self',)).order_by('pk'))
        corrida_ids = {obj.corrida_estoque_id for obj in [*linhas_item, *linhas_split] if obj.corrida_estoque_id}
        estoque_ids = {obj.estoque_corrida_id for obj in [*linhas_item, *linhas_split] if obj.estoque_corrida_id}
        list(Corrida.objects.filter(pk__in=corrida_ids).select_for_update(of=('self',)).order_by('pk'))
        list(EstoqueCorrida.objects.filter(pk__in=estoque_ids).select_for_update(of=('self',)).order_by('pk'))
    splits = ItemNFeEntradaConferenciaCorridaSplit.objects.filter(
        item_conferencia__conferencia_id=conferencia_id,
    )
    barras = EstoqueBarra.objects.filter(
        item_conferencia__conferencia_id=conferencia_id,
    ).exclude(status=EstoqueBarra.Status.CANCELADA)
    atendimentos = AtendimentoEstoqueLinha.objects.filter(
        Q(conferencia_id=conferencia_id) | Q(item_conferencia__conferencia_id=conferencia_id),
    ).filter(
        Q(atendimento__estoque_fisico_aplicado=True)
        | Q(atendimento__estoque_aplicado_em__isnull=False),
    )
    elementos: ElementosAfetadosEstoque = {
        'conferencia': [conferencia.pk] if conferencia.estoque_aplicado_em else [],
        'itens': list(itens.filter(
            Q(estoque_aplicado_em__isnull=False)
            | Q(corrida_estoque_id__isnull=False)
            | Q(estoque_corrida_id__isnull=False)
            | Q(quantidade_estoque_aplicada__gt=0),
        ).order_by('pk').values_list('pk', flat=True)),
        'splits': list(splits.filter(
            Q(corrida_estoque_id__isnull=False)
            | Q(estoque_corrida_id__isnull=False)
            | Q(quantidade_aplicada__gt=0),
        ).order_by('pk').values_list('pk', flat=True)),
        'barras': list(barras.order_by('pk').values_list('pk', flat=True)),
        'linhas_atendimento': list(atendimentos.order_by('pk').values_list('pk', flat=True)),
    }
    bloqueado = any(elementos.values())
    return {
        'bloqueado': bloqueado,
        'motivo': 'ESTOQUE_JA_APLICADO' if bloqueado else '',
        'elementos_afetados': elementos,
    }
