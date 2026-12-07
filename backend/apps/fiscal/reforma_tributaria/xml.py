"""Builders XML Reforma Tributária (IBSCBS / IBSCBSTot / IS / ISTot) — NT 2025.002-RTC."""

from __future__ import annotations

import re
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from apps.fiscal.nfe_saida_reforma_calculo import status_reforma_snapshot
from apps.fiscal.reforma_tributaria.validacoes import reforma_deve_serializar_no_xml
from apps.fiscal.snapshot_fiscal_helpers import get_reforma_tributaria_snapshot

_ZERO = Decimal('0')
_CEM = Decimal('100')


def _text(val: Any) -> str:
    return (str(val) if val is not None else '').strip()


def _dec(val: Any) -> Decimal:
    if val is None or val == '':
        return _ZERO
    try:
        return Decimal(str(val).replace(',', '.'))
    except Exception:
        return _ZERO


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def _q4(val: Decimal) -> Decimal:
    return val.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)


def _fmt2(val: Any) -> str | None:
    d = _dec(val)
    if d == 0 and (val is None or _text(val) == ''):
        return None
    return f'{_q2(d):.2f}'


def _fmt4(val: Any) -> str | None:
    d = _dec(val)
    if d == 0 and (val is None or _text(val) == ''):
        return None
    return f'{_q4(d):.4f}'


def reforma_calculada_no_item(linha: dict[str, Any] | None) -> bool:
    """True quando o snapshot do item possui Reforma calculada (CST + classificação + valores)."""
    if not linha:
        return False
    snap = linha.get('snapshot_fiscal') or {}
    reforma = get_reforma_tributaria_snapshot(snap)
    return status_reforma_snapshot(reforma) == 'CALCULADA'


def imposto_seletivo_no_item(linha: dict[str, Any] | None) -> bool:
    """True quando o snapshot do item possui Imposto Seletivo (IS) parametrizado/calculado."""
    if not linha:
        return False
    ref = _reforma_snapshot_item(linha)
    return (
        _dec(ref.get('valor_is')) > _ZERO
        or _dec(ref.get('aliquota_is')) > _ZERO
        or _dec(ref.get('valor_is_unidade')) > _ZERO
    )


def nf_tem_reforma_calculada(itens: list[dict[str, Any]] | None) -> bool:
    return any(reforma_calculada_no_item(l) for l in itens or [])


def _reforma_snapshot_item(linha: dict[str, Any]) -> dict[str, Any]:
    return get_reforma_tributaria_snapshot(linha.get('snapshot_fiscal') or {}) or {}


def _calcular_subgrupos_tributo(
    *,
    base: Decimal,
    aliq: Decimal,
    reducao_pct: Decimal,
    diferimento_pct: Decimal,
    valor_diferido_explicito: Decimal | None,
    devolucao_pct: Decimal,
    valor_devolvido_explicito: Decimal | None,
) -> dict[str, Any]:
    """Deriva gRed, gDif e gDevTrib a partir do snapshot sem jamais fixar alíquotas em código."""
    aliq_efetiva = aliq * (_CEM - reducao_pct) / _CEM if reducao_pct > _ZERO else aliq
    valor_bruto = _q2(base * aliq_efetiva / _CEM) if (base > _ZERO and aliq_efetiva > _ZERO) else _ZERO

    if valor_diferido_explicito is not None and valor_diferido_explicito > _ZERO:
        v_dif = _q2(valor_diferido_explicito)
    elif diferimento_pct > _ZERO and valor_bruto > _ZERO:
        v_dif = _q2(valor_bruto * diferimento_pct / _CEM)
    else:
        v_dif = _ZERO

    if valor_devolvido_explicito is not None and valor_devolvido_explicito > _ZERO:
        v_dev = _q2(valor_devolvido_explicito)
    elif devolucao_pct > _ZERO and valor_bruto > _ZERO:
        v_dev = _q2(valor_bruto * devolucao_pct / _CEM)
    else:
        v_dev = _ZERO

    return {
        'reducao_pct': reducao_pct,
        'aliq_efetiva': aliq_efetiva,
        'diferimento_pct': diferimento_pct,
        'v_dif': v_dif,
        'devolucao_pct': devolucao_pct,
        'v_dev': v_dev,
        'valor_bruto': valor_bruto,
    }


def _opt_dec(ref: dict[str, Any], *keys: str) -> Decimal | None:
    for k in keys:
        if ref.get(k) not in (None, ''):
            return _dec(ref.get(k))
    return None


def _derivar_credito_presumido(
    base: Decimal,
    pct: Decimal,
    valor_explicito: Decimal | None,
    valor_cond_sus_explicito: Decimal | None,
) -> tuple[Decimal, Decimal]:
    if valor_explicito is not None and valor_explicito > _ZERO:
        v_cp = _q2(valor_explicito)
    elif pct > _ZERO and base > _ZERO:
        v_cp = _q2(base * pct / _CEM)
    else:
        v_cp = _ZERO
    v_sus = _q2(valor_cond_sus_explicito) if (valor_cond_sus_explicito and valor_cond_sus_explicito > _ZERO) else _ZERO
    return v_cp, v_sus


def build_reforma_tributaria_item_bindings(
    linha: dict[str, Any] | None,
    contexto: dict[str, Any] | None = None,
) -> Any | None:
    """
    Retorna bindings ``TtribNfe`` (imposto/IBSCBS) completos (gRed, gDif, gDevTrib, gCredPresOper)
    quando flags RTC/contexto (empresa/ambiente/vigência) e snapshot permitem serialização.
    """
    if not reforma_deve_serializar_no_xml(contexto=contexto):
        return None
    if not linha or not reforma_calculada_no_item(linha):
        return None

    from nfelib.nfe.bindings.v4_0 import dfe_tipos_basicos_v1_00 as dfe

    ref = _reforma_snapshot_item(linha)
    cst = _text(ref.get('cst_ibs_cbs')) or '000'
    cclass = _text(ref.get('classificacao_tributaria')) or '000001'
    base_d = _dec(ref.get('base_cbs') or ref.get('base_ibs') or ref.get('base_ibs_estadual'))
    base = _fmt2(base_d) or '0.00'

    p_cbs_d = _dec(ref.get('aliquota_cbs'))
    p_ibs_uf_d = _dec(ref.get('aliquota_ibs_estadual'))
    p_ibs_mun_d = _dec(ref.get('aliquota_ibs_municipal'))

    v_cbs = _fmt2(ref.get('valor_cbs'))
    v_ibs_uf = _fmt2(ref.get('valor_ibs_estadual') or ref.get('valor_ibs_uf'))
    v_ibs_mun = _fmt2(ref.get('valor_ibs_municipal') or ref.get('valor_ibs_mun'))
    p_cbs = _fmt4(ref.get('aliquota_cbs'))
    p_ibs_uf = _fmt4(ref.get('aliquota_ibs_estadual'))
    p_ibs_mun = _fmt4(ref.get('aliquota_ibs_municipal'))

    v_ibs = _fmt2(ref.get('valor_ibs'))
    if not v_ibs:
        soma = _dec(v_ibs_uf) + _dec(v_ibs_mun)
        v_ibs = f'{_q2(soma):.2f}' if soma > _ZERO else '0.00'

    # Subgrupos IBS UF (gRed, gDif, gDevTrib)
    sub_uf = _calcular_subgrupos_tributo(
        base=base_d,
        aliq=p_ibs_uf_d,
        reducao_pct=_dec(ref.get('reducao_ibs')),
        diferimento_pct=_dec(ref.get('diferimento_ibs')),
        valor_diferido_explicito=_opt_dec(ref, 'valor_diferimento_ibs_uf', 'v_dif_ibs_uf'),
        devolucao_pct=_dec(ref.get('devolucao_ibs_uf') or ref.get('devolucao_ibs')),
        valor_devolvido_explicito=_opt_dec(ref, 'valor_devolucao_ibs_uf', 'v_dev_trib_ibs_uf'),
    )
    gibsuf = None
    if p_ibs_uf or v_ibs_uf:
        uf_kw: dict[str, Any] = {
            'pIBSUF': p_ibs_uf,
            'vIBSUF': v_ibs_uf or '0.00',
        }
        if sub_uf['diferimento_pct'] > _ZERO or sub_uf['v_dif'] > _ZERO:
            uf_kw['gDif'] = dfe.Tdif(
                pDif=_fmt4(sub_uf['diferimento_pct']) or '0.0000',
                vDif=_fmt2(sub_uf['v_dif']) or '0.00',
            )
        if sub_uf['v_dev'] > _ZERO:
            uf_kw['gDevTrib'] = dfe.TdevTrib(vDevTrib=_fmt2(sub_uf['v_dev']) or '0.00')
        if sub_uf['reducao_pct'] > _ZERO:
            uf_kw['gRed'] = dfe.Tred(
                pRedAliq=_fmt4(sub_uf['reducao_pct']) or '0.0000',
                pAliqEfet=_fmt4(sub_uf['aliq_efetiva']) or '0.0000',
            )
        gibsuf = dfe.TcibsNfe.GIbsuf(**uf_kw)

    # Subgrupos IBS Municipal (gRed, gDif, gDevTrib)
    sub_mun = _calcular_subgrupos_tributo(
        base=base_d,
        aliq=p_ibs_mun_d,
        reducao_pct=_dec(ref.get('reducao_ibs')),
        diferimento_pct=_dec(ref.get('diferimento_ibs')),
        valor_diferido_explicito=_opt_dec(ref, 'valor_diferimento_ibs_municipal', 'v_dif_ibs_mun'),
        devolucao_pct=_dec(ref.get('devolucao_ibs_municipal') or ref.get('devolucao_ibs')),
        valor_devolvido_explicito=_opt_dec(ref, 'valor_devolucao_ibs_municipal', 'v_dev_trib_ibs_mun'),
    )
    mun_kw: dict[str, Any] = {
        'pIBSMun': p_ibs_mun or '0.0000',
        'vIBSMun': v_ibs_mun or '0.00',
    }
    if sub_mun['diferimento_pct'] > _ZERO or sub_mun['v_dif'] > _ZERO:
        mun_kw['gDif'] = dfe.Tdif(
            pDif=_fmt4(sub_mun['diferimento_pct']) or '0.0000',
            vDif=_fmt2(sub_mun['v_dif']) or '0.00',
        )
    if sub_mun['v_dev'] > _ZERO:
        mun_kw['gDevTrib'] = dfe.TdevTrib(vDevTrib=_fmt2(sub_mun['v_dev']) or '0.00')
    if sub_mun['reducao_pct'] > _ZERO and p_ibs_mun_d > _ZERO:
        mun_kw['gRed'] = dfe.Tred(
            pRedAliq=_fmt4(sub_mun['reducao_pct']) or '0.0000',
            pAliqEfet=_fmt4(sub_mun['aliq_efetiva']) or '0.0000',
        )
    gibsmun = dfe.TcibsNfe.GIbsmun(**mun_kw)

    # Subgrupos CBS (gRed, gDif, gDevTrib)
    sub_cbs = _calcular_subgrupos_tributo(
        base=base_d,
        aliq=p_cbs_d,
        reducao_pct=_dec(ref.get('reducao_cbs')),
        diferimento_pct=_dec(ref.get('diferimento_cbs')),
        valor_diferido_explicito=_opt_dec(ref, 'valor_diferimento_cbs', 'v_dif_cbs'),
        devolucao_pct=_dec(ref.get('devolucao_cbs')),
        valor_devolvido_explicito=_opt_dec(ref, 'valor_devolucao_cbs', 'v_dev_trib_cbs'),
    )
    gcbs = None
    if p_cbs or v_cbs:
        cbs_kw: dict[str, Any] = {
            'pCBS': p_cbs,
            'vCBS': v_cbs or '0.00',
        }
        if sub_cbs['diferimento_pct'] > _ZERO or sub_cbs['v_dif'] > _ZERO:
            cbs_kw['gDif'] = dfe.Tdif(
                pDif=_fmt4(sub_cbs['diferimento_pct']) or '0.0000',
                vDif=_fmt2(sub_cbs['v_dif']) or '0.00',
            )
        if sub_cbs['v_dev'] > _ZERO:
            cbs_kw['gDevTrib'] = dfe.TdevTrib(vDevTrib=_fmt2(sub_cbs['v_dev']) or '0.00')
        if sub_cbs['reducao_pct'] > _ZERO:
            cbs_kw['gRed'] = dfe.Tred(
                pRedAliq=_fmt4(sub_cbs['reducao_pct']) or '0.0000',
                pAliqEfet=_fmt4(sub_cbs['aliq_efetiva']) or '0.0000',
            )
        gcbs = dfe.TcibsNfe.GCbs(**cbs_kw)

    # Crédito presumido da operação (gCredPresOper)
    p_cp_ibs = _dec(ref.get('credito_presumido_ibs'))
    p_cp_cbs = _dec(ref.get('credito_presumido_cbs'))
    v_cp_ibs, v_sus_ibs = _derivar_credito_presumido(
        base_d,
        p_cp_ibs,
        _opt_dec(ref, 'valor_credito_presumido_ibs', 'v_cred_pres_ibs'),
        _opt_dec(ref, 'valor_credito_presumido_cond_sus_ibs', 'v_cred_pres_cond_sus_ibs'),
    )
    v_cp_cbs, v_sus_cbs = _derivar_credito_presumido(
        base_d,
        p_cp_cbs,
        _opt_dec(ref, 'valor_credito_presumido_cbs', 'v_cred_pres_cbs'),
        _opt_dec(ref, 'valor_credito_presumido_cond_sus_cbs', 'v_cred_pres_cond_sus_cbs'),
    )
    g_cred_pres = None
    if v_cp_ibs > _ZERO or v_sus_ibs > _ZERO or v_cp_cbs > _ZERO or v_sus_cbs > _ZERO:
        cp_kw: dict[str, Any] = {
            'vBCCredPres': _fmt2(ref.get('base_credito_presumido') or base_d) or '0.00',
            'cCredPres': _text(ref.get('codigo_credito_presumido')) or '01',
        }
        if v_cp_ibs > _ZERO or v_sus_ibs > _ZERO:
            ibs_cp_kw: dict[str, Any] = {'pCredPres': _fmt4(p_cp_ibs) or '0.0000'}
            if v_sus_ibs > _ZERO:
                ibs_cp_kw['vCredPresCondSus'] = _fmt2(v_sus_ibs)
            else:
                ibs_cp_kw['vCredPres'] = _fmt2(v_cp_ibs)
            cp_kw['gIBSCredPres'] = dfe.TcredPres(**ibs_cp_kw)
        if v_cp_cbs > _ZERO or v_sus_cbs > _ZERO:
            cbs_cp_kw: dict[str, Any] = {'pCredPres': _fmt4(p_cp_cbs) or '0.0000'}
            if v_sus_cbs > _ZERO:
                cbs_cp_kw['vCredPresCondSus'] = _fmt2(v_sus_cbs)
            else:
                cbs_cp_kw['vCredPres'] = _fmt2(v_cp_cbs)
            cp_kw['gCBSCredPres'] = dfe.TcredPres(**cbs_cp_kw)
        g_cred_pres = dfe.TcredPresOper(**cp_kw)

    ttrib_kw: dict[str, Any] = {
        'CST': cst.zfill(3)[:3],
        'cClassTrib': cclass.zfill(6)[:6],
        'gIBSCBS': dfe.TcibsNfe(
            vBC=base,
            gIBSUF=gibsuf,
            gIBSMun=gibsmun,
            vIBS=v_ibs or '0.00',
            gCBS=gcbs,
        ),
    }
    if g_cred_pres is not None:
        ttrib_kw['gCredPresOper'] = g_cred_pres

    return dfe.TtribNfe(**ttrib_kw)


def build_imposto_seletivo_item_bindings(
    linha: dict[str, Any] | None,
    contexto: dict[str, Any] | None = None,
) -> Any | None:
    """Retorna bindings ``Tis`` (imposto/IS) quando flags RTC/contexto permitem e item possui IS."""
    if not reforma_deve_serializar_no_xml(contexto=contexto):
        return None
    if not linha or not imposto_seletivo_no_item(linha):
        return None

    from nfelib.nfe.bindings.v4_0 import dfe_tipos_basicos_v1_00 as dfe

    ref = _reforma_snapshot_item(linha)
    cst_is = (_text(ref.get('cst_is')) or '000').zfill(3)[:3]
    cclass_is = (_text(ref.get('classificacao_tributaria_is')) or '000001').zfill(6)[:6]
    base_is = _fmt2(ref.get('base_is') or ref.get('base_cbs') or ref.get('base_ibs'))
    p_is = _fmt4(ref.get('aliquota_is'))
    ad_rem = _fmt4(ref.get('valor_is_unidade'))
    u_trib = _text(ref.get('unidade_tributavel_is') or linha.get('u_trib') or linha.get('u_com'))
    q_trib = _fmt4(ref.get('quantidade_tributavel_is') or linha.get('q_trib') or linha.get('q_com'))
    v_is = _fmt2(ref.get('valor_is')) or '0.00'

    is_kw: dict[str, Any] = {
        'CSTIS': cst_is,
        'cClassTribIS': cclass_is,
        'vIS': v_is,
    }
    if base_is is not None:
        is_kw['vBCIS'] = base_is
    if p_is is not None:
        is_kw['pIS'] = p_is
    if ad_rem is not None:
        is_kw['adRemIS'] = ad_rem
        if u_trib:
            is_kw['uTrib'] = u_trib[:6]
        if q_trib is not None:
            is_kw['qTrib'] = q_trib
    return dfe.Tis(**is_kw)


def _agregar_totais_reforma_itens(itens: list[dict[str, Any]]) -> dict[str, Decimal] | None:
    totais: dict[str, Decimal] = {
        'base': _ZERO,
        'valor_cbs': _ZERO,
        'valor_ibs_uf': _ZERO,
        'valor_ibs_mun': _ZERO,
        'valor_ibs': _ZERO,
        'valor_total_ibs_cbs': _ZERO,
        'v_dif_ibs_uf': _ZERO,
        'v_dev_ibs_uf': _ZERO,
        'v_dif_ibs_mun': _ZERO,
        'v_dev_ibs_mun': _ZERO,
        'v_cred_pres_ibs': _ZERO,
        'v_cred_pres_cond_sus_ibs': _ZERO,
        'v_dif_cbs': _ZERO,
        'v_dev_cbs': _ZERO,
        'v_cred_pres_cbs': _ZERO,
        'v_cred_pres_cond_sus_cbs': _ZERO,
        'valor_is': _ZERO,
    }
    tem = False
    for linha in itens:
        tem_ibscbs = reforma_calculada_no_item(linha)
        tem_is = imposto_seletivo_no_item(linha)
        if not tem_ibscbs and not tem_is:
            continue
        ref = _reforma_snapshot_item(linha)
        if tem_ibscbs:
            tem = True
            base_d = _dec(ref.get('base_cbs') or ref.get('base_ibs') or ref.get('base_ibs_estadual'))
            totais['base'] += base_d
            totais['valor_cbs'] += _dec(ref.get('valor_cbs'))
            totais['valor_ibs_uf'] += _dec(ref.get('valor_ibs_estadual') or ref.get('valor_ibs_uf'))
            totais['valor_ibs_mun'] += _dec(ref.get('valor_ibs_municipal') or ref.get('valor_ibs_mun'))
            totais['valor_total_ibs_cbs'] += _dec(ref.get('valor_total_ibs_cbs'))

            sub_uf = _calcular_subgrupos_tributo(
                base=base_d,
                aliq=_dec(ref.get('aliquota_ibs_estadual')),
                reducao_pct=_dec(ref.get('reducao_ibs')),
                diferimento_pct=_dec(ref.get('diferimento_ibs')),
                valor_diferido_explicito=_opt_dec(ref, 'valor_diferimento_ibs_uf', 'v_dif_ibs_uf'),
                devolucao_pct=_dec(ref.get('devolucao_ibs_uf') or ref.get('devolucao_ibs')),
                valor_devolvido_explicito=_opt_dec(ref, 'valor_devolucao_ibs_uf', 'v_dev_trib_ibs_uf'),
            )
            sub_mun = _calcular_subgrupos_tributo(
                base=base_d,
                aliq=_dec(ref.get('aliquota_ibs_municipal')),
                reducao_pct=_dec(ref.get('reducao_ibs')),
                diferimento_pct=_dec(ref.get('diferimento_ibs')),
                valor_diferido_explicito=_opt_dec(ref, 'valor_diferimento_ibs_municipal', 'v_dif_ibs_mun'),
                devolucao_pct=_dec(ref.get('devolucao_ibs_municipal') or ref.get('devolucao_ibs')),
                valor_devolvido_explicito=_opt_dec(ref, 'valor_devolucao_ibs_municipal', 'v_dev_trib_ibs_mun'),
            )
            sub_cbs = _calcular_subgrupos_tributo(
                base=base_d,
                aliq=_dec(ref.get('aliquota_cbs')),
                reducao_pct=_dec(ref.get('reducao_cbs')),
                diferimento_pct=_dec(ref.get('diferimento_cbs')),
                valor_diferido_explicito=_opt_dec(ref, 'valor_diferimento_cbs', 'v_dif_cbs'),
                devolucao_pct=_dec(ref.get('devolucao_cbs')),
                valor_devolvido_explicito=_opt_dec(ref, 'valor_devolucao_cbs', 'v_dev_trib_cbs'),
            )
            totais['v_dif_ibs_uf'] += sub_uf['v_dif']
            totais['v_dev_ibs_uf'] += sub_uf['v_dev']
            totais['v_dif_ibs_mun'] += sub_mun['v_dif']
            totais['v_dev_ibs_mun'] += sub_mun['v_dev']
            totais['v_dif_cbs'] += sub_cbs['v_dif']
            totais['v_dev_cbs'] += sub_cbs['v_dev']

            v_cp_ibs, v_sus_ibs = _derivar_credito_presumido(
                base_d,
                _dec(ref.get('credito_presumido_ibs')),
                _opt_dec(ref, 'valor_credito_presumido_ibs', 'v_cred_pres_ibs'),
                _opt_dec(ref, 'valor_credito_presumido_cond_sus_ibs', 'v_cred_pres_cond_sus_ibs'),
            )
            v_cp_cbs, v_sus_cbs = _derivar_credito_presumido(
                base_d,
                _dec(ref.get('credito_presumido_cbs')),
                _opt_dec(ref, 'valor_credito_presumido_cbs', 'v_cred_pres_cbs'),
                _opt_dec(ref, 'valor_credito_presumido_cond_sus_cbs', 'v_cred_pres_cond_sus_cbs'),
            )
            totais['v_cred_pres_ibs'] += v_cp_ibs
            totais['v_cred_pres_cond_sus_ibs'] += v_sus_ibs
            totais['v_cred_pres_cbs'] += v_cp_cbs
            totais['v_cred_pres_cond_sus_cbs'] += v_sus_cbs
        if tem_is:
            totais['valor_is'] += _dec(ref.get('valor_is'))
    if not tem and totais['valor_is'] <= _ZERO:
        return None
    totais['valor_ibs'] = totais['valor_ibs_uf'] + totais['valor_ibs_mun']
    if totais['valor_total_ibs_cbs'] <= _ZERO:
        totais['valor_total_ibs_cbs'] = totais['valor_cbs'] + totais['valor_ibs']
    return totais


def build_reforma_tributaria_total_bindings(
    itens: list[dict[str, Any]] | None,
    contexto: dict[str, Any] | None = None,
) -> Any | None:
    """Retorna bindings ``TibscbsmonoTot`` (total/IBSCBSTot) agregando diferimento, devolução e crédito presumido."""
    if not reforma_deve_serializar_no_xml(contexto=contexto):
        return None
    agg = _agregar_totais_reforma_itens(list(itens or []))
    if not agg or not nf_tem_reforma_calculada(itens):
        return None

    from nfelib.nfe.bindings.v4_0 import dfe_tipos_basicos_v1_00 as dfe

    return dfe.TibscbsmonoTot(
        vBCIBSCBS=_fmt2(agg['base']) or '0.00',
        gIBS=dfe.TibscbsmonoTot.GIbs(
            gIBSUF=dfe.TibscbsmonoTot.GIbs.GIbsuf(
                vDif=_fmt2(agg['v_dif_ibs_uf']) or '0.00',
                vDevTrib=_fmt2(agg['v_dev_ibs_uf']) or '0.00',
                vIBSUF=_fmt2(agg['valor_ibs_uf']) or '0.00',
            ),
            gIBSMun=dfe.TibscbsmonoTot.GIbs.GIbsmun(
                vDif=_fmt2(agg['v_dif_ibs_mun']) or '0.00',
                vDevTrib=_fmt2(agg['v_dev_ibs_mun']) or '0.00',
                vIBSMun=_fmt2(agg['valor_ibs_mun']) or '0.00',
            ),
            vIBS=_fmt2(agg['valor_ibs']) or '0.00',
            vCredPres=_fmt2(agg['v_cred_pres_ibs']) or '0.00',
            vCredPresCondSus=_fmt2(agg['v_cred_pres_cond_sus_ibs']) or '0.00',
        ),
        gCBS=dfe.TibscbsmonoTot.GCbs(
            vDif=_fmt2(agg['v_dif_cbs']) or '0.00',
            vDevTrib=_fmt2(agg['v_dev_cbs']) or '0.00',
            vCBS=_fmt2(agg['valor_cbs']) or '0.00',
            vCredPres=_fmt2(agg['v_cred_pres_cbs']) or '0.00',
            vCredPresCondSus=_fmt2(agg['v_cred_pres_cond_sus_cbs']) or '0.00',
        ),
    )


def build_imposto_seletivo_total_bindings(
    itens: list[dict[str, Any]] | None,
    contexto: dict[str, Any] | None = None,
) -> Any | None:
    """Retorna bindings ``Tistot`` (total/ISTot) quando flags RTC/contexto permitem e há IS nos itens."""
    if not reforma_deve_serializar_no_xml(contexto=contexto):
        return None
    agg = _agregar_totais_reforma_itens(list(itens or []))
    if not agg or agg['valor_is'] <= _ZERO:
        return None

    from nfelib.nfe.bindings.v4_0 import dfe_tipos_basicos_v1_00 as dfe

    return dfe.Tistot(vIS=_fmt2(agg['valor_is']) or '0.00')


def xml_contem_reforma_tributaria(xml: str) -> bool:
    """Detecta presença de grupos oficiais IBSCBS / IBSCBSTot / ISTot no XML serializado."""
    if not xml:
        return False
    low = xml.lower()
    return 'ibscbs' in low or 'ibscbstot' in low or 'istot>' in low


def _extrair_bloco_xml(xml: str, tag: str) -> str | None:
    """Extrai o conteúdo interno do primeiro bloco <tag>...</tag> do XML."""
    m = re.search(
        rf'<(?:[\w]{{1,12}}:)?{re.escape(tag)}>(.*?)</(?:[\w]{{1,12}}:)?{re.escape(tag)}>',
        xml,
        re.IGNORECASE | re.DOTALL,
    )
    return m.group(1) if m else None


def _xml_valor_tag(xml: str, tag: str) -> Decimal | None:
    m = re.search(rf'<(?:[\w]{{1,12}}:)?{re.escape(tag)}>([^<]+)</', xml, re.IGNORECASE)
    if not m:
        return None
    return _dec(m.group(1))


def extrair_resumo_reforma_xml(xml: str) -> dict[str, Any] | None:
    """Extrai valores CBS/IBS/IS (incluindo diferimento, devolução e crédito presumido) do bloco de TOTAL."""
    if not xml_contem_reforma_tributaria(xml):
        return None
    bloco_tot = _extrair_bloco_xml(xml, 'IBSCBSTot')
    bloco_is_tot = _extrair_bloco_xml(xml, 'ISTot')
    if bloco_tot is None and bloco_is_tot is None:
        return None

    v_cbs = _xml_valor_tag(bloco_tot, 'vCBS') if bloco_tot else None
    v_ibs_uf = _xml_valor_tag(bloco_tot, 'vIBSUF') if bloco_tot else None
    v_ibs_mun = _xml_valor_tag(bloco_tot, 'vIBSMun') if bloco_tot else None
    v_ibs = _xml_valor_tag(bloco_tot, 'vIBS') if bloco_tot else None
    v_is = _xml_valor_tag(bloco_is_tot, 'vIS') if bloco_is_tot else None

    bloco_gcbs = _extrair_bloco_xml(bloco_tot, 'gCBS') if bloco_tot else None
    bloco_gibs = _extrair_bloco_xml(bloco_tot, 'gIBS') if bloco_tot else None
    bloco_gibsuf = _extrair_bloco_xml(bloco_gibs, 'gIBSUF') if bloco_gibs else None
    bloco_gibsmun = _extrair_bloco_xml(bloco_gibs, 'gIBSMun') if bloco_gibs else None

    v_dif_cbs = _xml_valor_tag(bloco_gcbs, 'vDif') if bloco_gcbs else None
    v_dev_cbs = _xml_valor_tag(bloco_gcbs, 'vDevTrib') if bloco_gcbs else None
    v_cp_cbs = _xml_valor_tag(bloco_gcbs, 'vCredPres') if bloco_gcbs else None
    v_dif_ibs_uf = _xml_valor_tag(bloco_gibsuf, 'vDif') if bloco_gibsuf else None
    v_dif_ibs_mun = _xml_valor_tag(bloco_gibsmun, 'vDif') if bloco_gibsmun else None
    v_cp_ibs = _xml_valor_tag(bloco_gibs, 'vCredPres') if bloco_gibs else None

    return {
        'presente': True,
        'valor_cbs': float(v_cbs) if v_cbs is not None else None,
        'valor_ibs_uf': float(v_ibs_uf) if v_ibs_uf is not None else None,
        'valor_ibs_mun': float(v_ibs_mun) if v_ibs_mun is not None else None,
        'valor_ibs': float(v_ibs) if v_ibs is not None else None,
        'valor_is': float(v_is) if v_is is not None else None,
        'valor_diferimento_cbs': float(v_dif_cbs) if v_dif_cbs is not None else None,
        'valor_devolucao_cbs': float(v_dev_cbs) if v_dev_cbs is not None else None,
        'valor_credito_presumido_cbs': float(v_cp_cbs) if v_cp_cbs is not None else None,
        'valor_diferimento_ibs': (
            float((v_dif_ibs_uf or _ZERO) + (v_dif_ibs_mun or _ZERO))
            if (v_dif_ibs_uf is not None or v_dif_ibs_mun is not None)
            else None
        ),
        'valor_credito_presumido_ibs': float(v_cp_ibs) if v_cp_ibs is not None else None,
    }


def mensagem_reforma_xml_ok(resumo: dict[str, Any] | None) -> str | None:
    if not resumo or not resumo.get('presente'):
        return None
    partes: list[str] = []
    if resumo.get('valor_cbs') is not None:
        partes.append(f"CBS R$ {resumo['valor_cbs']:.2f}".replace('.', ','))
    if resumo.get('valor_ibs_uf') is not None:
        partes.append(f"IBS UF R$ {resumo['valor_ibs_uf']:.2f}".replace('.', ','))
    if resumo.get('valor_is') is not None and resumo['valor_is'] > 0:
        partes.append(f"IS R$ {resumo['valor_is']:.2f}".replace('.', ','))
    if not partes:
        return 'XML contém Reforma Tributária (IBSCBS).'
    return f"XML contém Reforma Tributária: {' · '.join(partes)}."


def totais_reforma_esperados_itens(itens: list[dict[str, Any]] | None) -> dict[str, Decimal] | None:
    return _agregar_totais_reforma_itens(list(itens or []))


def validar_reforma_serializada_em_xml(
    xml: str,
    *,
    itens: list[dict[str, Any]] | None = None,
    contexto: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """
    Compara snapshot calculado com grupos IBSCBS/IS no XML.
    Retorna lista de {tipo, codigo, mensagem}.
    """
    if not nf_tem_reforma_calculada(itens):
        return []
    if not reforma_deve_serializar_no_xml(contexto=contexto):
        if xml_contem_reforma_tributaria(xml):
            return [
                {
                    'tipo': 'PENDENCIA',
                    'codigo': 'REFORMA_XML_INESPERADA',
                    'mensagem': 'XML contém IBSCBS, mas flags RTC não permitem serialização.',
                }
            ]
        return []
    erros: list[dict[str, str]] = []
    if not xml_contem_reforma_tributaria(xml):
        return [
            {
                'tipo': 'PENDENCIA',
                'codigo': 'REFORMA_AUSENTE_XML',
                'mensagem': 'Reforma calculada na conferência, mas ausente no XML.',
            }
        ]
    resumo = extrair_resumo_reforma_xml(xml)
    esperado = totais_reforma_esperados_itens(itens)
    if esperado and resumo:
        tol = Decimal('0.02')
        if abs(_dec(resumo.get('valor_cbs')) - esperado['valor_cbs']) > tol:
            erros.append(
                {
                    'tipo': 'PENDENCIA',
                    'codigo': 'REFORMA_XML_CBS_DIVERGENTE',
                    'mensagem': (
                        f'Valor CBS no XML ({resumo.get("valor_cbs")}) diverge do snapshot '
                        f'({esperado["valor_cbs"]}).'
                    ),
                },
            )
        if abs(_dec(resumo.get('valor_ibs_uf')) - esperado['valor_ibs_uf']) > tol:
            erros.append(
                {
                    'tipo': 'PENDENCIA',
                    'codigo': 'REFORMA_XML_IBS_UF_DIVERGENTE',
                    'mensagem': (
                        f'Valor IBS UF no XML ({resumo.get("valor_ibs_uf")}) diverge do snapshot '
                        f'({esperado["valor_ibs_uf"]}).'
                    ),
                },
            )
        if esperado['valor_is'] > _ZERO and abs(_dec(resumo.get('valor_is')) - esperado['valor_is']) > tol:
            erros.append(
                {
                    'tipo': 'PENDENCIA',
                    'codigo': 'REFORMA_XML_IS_DIVERGENTE',
                    'mensagem': (
                        f'Valor IS no XML ({resumo.get("valor_is")}) diverge do snapshot '
                        f'({esperado["valor_is"]}).'
                    ),
                },
            )
    msg_ok = mensagem_reforma_xml_ok(resumo)
    if msg_ok and not erros:
        return [
            {
                'tipo': 'INFO',
                'codigo': 'REFORMA_XML_OK',
                'mensagem': msg_ok,
            }
        ]
    return erros


def xml_deve_permanecer_sem_reforma(itens: list[dict[str, Any]] | None = None) -> bool:
    """True quando nenhum item possui Reforma calculada no snapshot."""
    return not nf_tem_reforma_calculada(itens)
