"""Configuração e controle granular por empresa, ambiente e vigência — Reforma Tributária NF-e."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from django.conf import settings

from apps.regras_fiscais.vigencia import data_dentro_da_vigencia

ModoReformaNfe = Literal['pesquisa', 'preparacao', 'homologacao', 'producao']

MODOS_VALIDOS = frozenset({'pesquisa', 'preparacao', 'homologacao', 'producao'})


def _parse_date_opt(val: Any) -> date | None:
    if val is None or val == '':
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    try:
        return date.fromisoformat(str(val).strip()[:10])
    except ValueError:
        return None


def _norm_ambiente(ambiente: Any) -> str:
    s = str(ambiente or '').strip().upper()
    if s in ('1', 'PRODUCAO', 'PRODUÇÃO', 'PROD'):
        return 'PRODUCAO'
    if s in ('2', 'HOMOLOGACAO', 'HOMOLOGAÇÃO', 'HOMOLOG'):
        return 'HOMOLOGACAO'
    return ''


def _extrair_contexto_nf(nf: Any, contexto: dict[str, Any] | None = None) -> dict[str, Any]:
    ctx = dict(contexto or {})
    if nf is not None:
        if ctx.get('empresa_id') is None:
            ctx['empresa_id'] = getattr(nf, 'empresa_emitente_id', None) or getattr(nf, 'empresa_id', None)
        if not ctx.get('ambiente'):
            ctx['ambiente'] = getattr(nf, 'ambiente_emissao', '') or ''
        if ctx.get('data_operacao') is None:
            ctx['data_operacao'] = getattr(nf, 'data', None) or getattr(nf, 'data_emissao', None)
    return {
        'empresa_id': ctx.get('empresa_id'),
        'ambiente': _norm_ambiente(ctx.get('ambiente')),
        'data_operacao': _parse_date_opt(ctx.get('data_operacao')),
    }


def _override_empresa_settings(empresa_id: int | None) -> dict[str, Any]:
    if not empresa_id:
        return {}
    mapa = getattr(settings, 'REFORMA_TRIBUTARIA_NFE_EMPRESAS', None)
    if not isinstance(mapa, dict):
        return {}
    entry = mapa.get(empresa_id)
    if entry is None:
        entry = mapa.get(str(empresa_id))
    return dict(entry) if isinstance(entry, dict) else {}


def _override_calendario_vigente(
    empresa_id: int | None,
    data_operacao: date | None,
) -> dict[str, Any]:
    """Lê controles opcionais em `CalendarioTransicaoReforma.parametros_extras_json` (nunca fixo em código)."""
    if data_operacao is None:
        return {}
    try:
        from apps.regras_fiscais.reforma_2027_service import resolver_calendario_transicao_vigente

        cal = resolver_calendario_transicao_vigente(data_operacao, empresa_id=empresa_id)
    except Exception:
        return {}
    if cal is None or not isinstance(cal.parametros_extras_json, dict):
        return {}
    extras = cal.parametros_extras_json
    nfe_cfg = extras.get('nfe') if isinstance(extras.get('nfe'), dict) else extras
    chaves_permitidas = (
        'enabled',
        'modo',
        'incluir_xml',
        'incluir_danfe',
        'producao_bloqueada',
        'ambientes_permitidos',
    )
    out = {k: nfe_cfg[k] for k in chaves_permitidas if k in nfe_cfg}
    if out:
        out['_calendario_id'] = cal.pk
        out['_vigencia_inicio'] = cal.vigencia_inicio.isoformat()
        out['_vigencia_fim'] = cal.vigencia_fim.isoformat() if cal.vigencia_fim else None
    return out


def reforma_nfe_config(
    *,
    empresa_id: int | None = None,
    ambiente: str | None = None,
    data_operacao: date | str | None = None,
    nf: Any = None,
    contexto: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ctx = _extrair_contexto_nf(nf, contexto)
    emp_id = empresa_id if empresa_id is not None else ctx['empresa_id']
    amb = _norm_ambiente(ambiente) or ctx['ambiente']
    dt_op = _parse_date_opt(data_operacao) or ctx['data_operacao']

    modo = (getattr(settings, 'REFORMA_TRIBUTARIA_NFE_MODO', 'pesquisa') or 'pesquisa').strip().lower()
    if modo not in MODOS_VALIDOS:
        modo = 'pesquisa'

    cfg: dict[str, Any] = {
        'enabled': bool(getattr(settings, 'REFORMA_TRIBUTARIA_NFE_ENABLED', False)),
        'modo': modo,
        'ambiente_homologacao': bool(getattr(settings, 'REFORMA_TRIBUTARIA_NFE_AMBIENTE_HOMOLOGACAO', True)),
        'incluir_xml': bool(getattr(settings, 'REFORMA_TRIBUTARIA_NFE_INCLUIR_XML', False)),
        'incluir_danfe': bool(getattr(settings, 'REFORMA_TRIBUTARIA_NFE_INCLUIR_DANFE', False)),
        'producao_bloqueada': bool(getattr(settings, 'REFORMA_TRIBUTARIA_NFE_PRODUCAO_BLOQUEADA', True)),
        'vigencia_inicio': _parse_date_opt(getattr(settings, 'REFORMA_TRIBUTARIA_NFE_VIGENCIA_INICIO', None)),
        'vigencia_fim': _parse_date_opt(getattr(settings, 'REFORMA_TRIBUTARIA_NFE_VIGENCIA_FIM', None)),
        'ambientes_permitidos': None,
        'empresa_id': emp_id,
        'ambiente': amb,
        'data_operacao': dt_op.isoformat() if dt_op else None,
        'dentro_vigencia': True,
        'ambiente_permitido': True,
    }

    # 1) Override por CalendarioTransicaoReforma (banco com vigência)
    cal_ov = _override_calendario_vigente(emp_id, dt_op)
    for k in ('enabled', 'modo', 'incluir_xml', 'incluir_danfe', 'producao_bloqueada', 'ambientes_permitidos'):
        if k in cal_ov:
            cfg[k] = cal_ov[k]

    # 2) Override explícito por empresa em settings (maior precedência operacional)
    emp_ov = _override_empresa_settings(emp_id)
    for k in (
        'enabled',
        'modo',
        'ambiente_homologacao',
        'incluir_xml',
        'incluir_danfe',
        'producao_bloqueada',
        'ambientes_permitidos',
    ):
        if k in emp_ov:
            cfg[k] = emp_ov[k]
    if 'vigencia_inicio' in emp_ov:
        cfg['vigencia_inicio'] = _parse_date_opt(emp_ov['vigencia_inicio'])
    if 'vigencia_fim' in emp_ov:
        cfg['vigencia_fim'] = _parse_date_opt(emp_ov['vigencia_fim'])

    if cfg['modo'] not in MODOS_VALIDOS:
        cfg['modo'] = 'pesquisa'

    # Valida janela de vigência quando data_operacao e vigência forem informadas
    if dt_op is not None and (cfg['vigencia_inicio'] is not None or cfg['vigencia_fim'] is not None):
        cfg['dentro_vigencia'] = data_dentro_da_vigencia(
            dt_op,
            cfg['vigencia_inicio'],
            cfg['vigencia_fim'],
        )

    # Valida ambiente explícito
    ambs = cfg.get('ambientes_permitidos')
    if amb:
        if ambs is not None:
            norm_list = {_norm_ambiente(a) for a in ambs}
            cfg['ambiente_permitido'] = amb in norm_list
        elif amb == 'PRODUCAO' and cfg.get('producao_bloqueada', True):
            cfg['ambiente_permitido'] = False

    return cfg


def status_reforma_nfe_documento(nf, contexto: dict[str, Any] | None = None) -> str:
    """
    Retorno para API/UI:
    nao_aplicavel | nao_preparada | preparacao | homologacao | bloqueada_producao | configurada_sem_xml
    """
    cfg = reforma_nfe_config(nf=nf, contexto=contexto)
    if not cfg['enabled'] or not cfg['dentro_vigencia']:
        return 'nao_aplicavel'
    if cfg['ambiente'] == 'PRODUCAO' and cfg.get('producao_bloqueada', True):
        return 'bloqueada_producao'
    if not cfg['ambiente_permitido']:
        return 'nao_aplicavel'
    if cfg['modo'] == 'pesquisa':
        return 'nao_preparada'
    if cfg['modo'] == 'preparacao':
        if _nf_tem_reforma_configurada(nf):
            return 'preparacao'
        return 'nao_preparada'
    if cfg['modo'] == 'homologacao':
        if cfg['incluir_xml'] or cfg['incluir_danfe']:
            return 'homologacao'
        if _nf_tem_reforma_configurada(nf):
            return 'configurada_sem_xml'
        return 'preparacao'
    if cfg['modo'] == 'producao':
        if cfg.get('producao_bloqueada'):
            return 'bloqueada_producao'
        return 'homologacao'
    return 'nao_preparada'


def _nf_tem_reforma_configurada(nf) -> bool:
    from apps.fiscal.snapshot_fiscal_helpers import reforma_configurada_no_snapshot

    if not hasattr(nf, 'itens'):
        return False
    for item in nf.itens.all():
        if reforma_configurada_no_snapshot(item.snapshot_fiscal):
            return True
    return False
