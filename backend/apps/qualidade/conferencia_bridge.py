"""Consulta da conferência de NF-e histórica pelo fluxo de qualidade."""

from __future__ import annotations

from apps.fiscal.entrada_conferencia_servico import completar_itens_faltantes, obter_conferencia
from apps.fiscal.models import NFeEntradaConferencia, NFeEntradaHistoricaImportada


def obter_conferencia_for_nf_historica(
    nf: NFeEntradaHistoricaImportada,
) -> NFeEntradaConferencia | None:
    return obter_conferencia(nf)


def obter_ou_criar_conferencia_for_nf_historica(
    nf: NFeEntradaHistoricaImportada,
) -> NFeEntradaConferencia:
    # Fase 1 da rastreabilidade CF x conferencia: ao preencher um CF a partir
    # de NF historica ainda sem conferencia, abre a conferencia e completa
    # seus itens para permitir o vinculo item_conferencia_id por item.
    conferencia = obter_conferencia(nf)
    if conferencia is None:
        conferencia = NFeEntradaConferencia.objects.create(nf_entrada_historica=nf)
        completar_itens_faltantes(conferencia)
    return conferencia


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
