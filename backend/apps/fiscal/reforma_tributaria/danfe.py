"""DANFE — seção Reforma Tributária (somente quando flag/vigência/ambiente + paridade XML)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from apps.fiscal.reforma_tributaria.validacoes import reforma_pode_incluir_no_danfe
from apps.fiscal.reforma_tributaria.xml import totais_reforma_esperados_itens


def _brl(val: Decimal) -> str:
    return f'R$ {val.quantize(Decimal("0.01")):.2f}'.replace('.', ',')


def montar_secao_reforma_danfe(
    dados: dict[str, Any],
    nf: Any = None,
    *,
    contexto: dict[str, Any] | None = None,
) -> str:
    """Texto informativo para DANFE (IBS/CBS/IS); vazio se RTC não estiver habilitada para o DANFE."""
    if not reforma_pode_incluir_no_danfe(nf=nf, contexto=contexto):
        return ''
    itens = list((dados or {}).get('itens') or [])
    tot = totais_reforma_esperados_itens(itens)
    if not tot:
        return ''

    partes: list[str] = [f"BC IBS/CBS: {_brl(tot['base'])}"]
    if tot['valor_cbs'] > 0:
        partes.append(f"CBS: {_brl(tot['valor_cbs'])}")
    if tot['valor_ibs_uf'] > 0:
        partes.append(f"IBS UF: {_brl(tot['valor_ibs_uf'])}")
    if tot['valor_ibs_mun'] > 0:
        partes.append(f"IBS Mun: {_brl(tot['valor_ibs_mun'])}")
    if tot['valor_ibs'] > 0:
        partes.append(f"IBS Total: {_brl(tot['valor_ibs'])}")
    if tot['valor_is'] > 0:
        partes.append(f"IS: {_brl(tot['valor_is'])}")
    v_dif = tot['v_dif_cbs'] + tot['v_dif_ibs_uf'] + tot['v_dif_ibs_mun']
    if v_dif > 0:
        partes.append(f"Diferimento: {_brl(v_dif)}")
    v_cp = tot['v_cred_pres_cbs'] + tot['v_cred_pres_ibs']
    if v_cp > 0:
        partes.append(f"Créd. Presumido: {_brl(v_cp)}")

    return 'REFORMA TRIBUTÁRIA (NT 2025.002-RTC): ' + ' | '.join(partes) + '.'
