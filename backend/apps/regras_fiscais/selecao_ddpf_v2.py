"""Seleção de regras DDPF v2 sem fallback global nem efeitos no banco.

Esta função não executa o motor legado e não constitui sugestão ou decisão.
O chamador responsável por gravar uma decisão deve revalidar sob os locks
apropriados: o resultado de leitura pode ficar desatualizado.
"""

from __future__ import annotations

from dataclasses import dataclass

from apps.fiscal.models import NFeEntradaHistoricaImportada
from apps.regras_fiscais.models import CenarioFiscalEntrada, RegraFiscalEntrada


@dataclass(frozen=True)
class SelecaoRegrasDDPFV2:
    empresa_id: int | None
    cenario_id: int | None
    regras: tuple[RegraFiscalEntrada, ...] = ()
    erro: str | None = None


def selecionar_regras_ddpf_v2(nf: NFeEntradaHistoricaImportada) -> SelecaoRegrasDDPFV2:
    empresa_id = nf.empresa_destinataria_id
    if empresa_id is None:
        return SelecaoRegrasDDPFV2(None, None, erro='ERRO_CONFIGURACAO_EMPRESA_NAO_IDENTIFICADA')

    # O limite de dois permite detectar ambiguidade sem escolher por prioridade ou ID.
    cenarios = list(
        CenarioFiscalEntrada.objects.filter(empresa_id=empresa_id, ativo=True)
        .order_by('id')
        .values_list('id', flat=True)[:2],
    )
    if not cenarios:
        return SelecaoRegrasDDPFV2(empresa_id, None, erro='CENARIO_ATIVO_INEXISTENTE')
    if len(cenarios) > 1:
        return SelecaoRegrasDDPFV2(empresa_id, None, erro='MULTIPLOS_CENARIOS_ATIVOS')

    cenario_id = cenarios[0]
    regras = tuple(
        RegraFiscalEntrada.objects.filter(
            cenario_id=cenario_id,
            ativo=True,
            escopo__cenario_id=cenario_id,
            escopo__ativo=True,
        )
        .select_related('cenario', 'escopo')
        .order_by('id'),
    )
    return SelecaoRegrasDDPFV2(empresa_id, cenario_id, regras=regras)
