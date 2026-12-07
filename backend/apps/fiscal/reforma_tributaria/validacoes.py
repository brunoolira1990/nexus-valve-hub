"""Validações e alertas — Reforma Tributária NF-e (controle por empresa, ambiente e vigência)."""

from __future__ import annotations

from typing import Any

from apps.fiscal.models import NFeSaida
from apps.fiscal.reforma_tributaria.config import reforma_nfe_config


MSG_REFORMA_NAO_PREPARADA = (
    'Reforma Tributária ainda não preparada para geração de XML/DANFE. '
    'Conclua a configuração antes de novo teste de homologação.'
)


def reforma_pode_incluir_no_xml(
    *,
    nf: Any = None,
    contexto: dict[str, Any] | None = None,
) -> bool:
    """Flag de homologação/produção RTC ativa respeitando empresa, ambiente e vigência."""
    cfg = reforma_nfe_config(nf=nf, contexto=contexto)
    if not cfg['enabled'] or not cfg['dentro_vigencia'] or not cfg['ambiente_permitido']:
        return False
    if cfg['ambiente'] == 'PRODUCAO' and cfg.get('producao_bloqueada', True):
        return False
    if cfg['modo'] == 'producao':
        return not cfg.get('producao_bloqueada', True)
    return cfg['modo'] in ('homologacao', 'preparacao')


def reforma_deve_serializar_no_xml(
    *,
    nf: Any = None,
    contexto: dict[str, Any] | None = None,
) -> bool:
    """True quando grupos IBSCBS/IBSCBSTot/IS/ISTot devem entrar no XML oficial de emissão."""
    cfg = reforma_nfe_config(nf=nf, contexto=contexto)
    return reforma_pode_incluir_no_xml(nf=nf, contexto=contexto) and bool(cfg['incluir_xml'])


def reforma_pode_incluir_no_danfe(
    *,
    nf: Any = None,
    contexto: dict[str, Any] | None = None,
) -> bool:
    cfg = reforma_nfe_config(nf=nf, contexto=contexto)
    modo_ok = cfg['modo'] == 'homologacao' or (
        cfg['modo'] == 'producao' and not cfg.get('producao_bloqueada', True)
    )
    return (
        cfg['enabled']
        and cfg['dentro_vigencia']
        and cfg['ambiente_permitido']
        and bool(cfg['incluir_danfe'])
        and modo_ok
        and reforma_pode_incluir_no_xml(nf=nf, contexto=contexto)
    )


def alerta_reforma_antes_homologacao(
    nf: NFeSaida | None = None,
    contexto: dict[str, Any] | None = None,
) -> str | None:
    """
    Alerta quando modo producao está bloqueado.
    Com flags padrão (pesquisa), retorna None — emissão atual não é bloqueada.
    """
    cfg = reforma_nfe_config(nf=nf, contexto=contexto)
    if not cfg['enabled']:
        return None
    if cfg['modo'] in ('pesquisa', 'preparacao'):
        return None
    if cfg['modo'] == 'producao' and cfg.get('producao_bloqueada', True):
        return 'Geração da Reforma Tributária em produção bloqueada nesta fase.'
    if cfg['ambiente'] == 'PRODUCAO' and cfg.get('producao_bloqueada', True):
        return 'Geração da Reforma Tributária em produção bloqueada nesta fase.'
    return None
