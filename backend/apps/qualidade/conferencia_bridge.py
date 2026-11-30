"""Consulta da conferência de NF-e histórica pelo fluxo de qualidade."""

from __future__ import annotations

from apps.fiscal.entrada_conferencia_servico import obter_conferencia
from apps.fiscal.models import NFeEntradaConferencia, NFeEntradaHistoricaImportada


def obter_conferencia_for_nf_historica(
    nf: NFeEntradaHistoricaImportada,
) -> NFeEntradaConferencia | None:
    return obter_conferencia(nf)


def map_itens_conferencia_por_n_item(conferencia: NFeEntradaConferencia) -> dict[int, object]:
    return {
        ic.item_nfe_historico.n_item: ic
        for ic in conferencia.itens.select_related(
            'item_nfe_historico',
            'produto',
            'item_pedido_compra__pedido',
            'item_pedido_compra__produto',
        ).prefetch_related('corridas_split').all()
    }
