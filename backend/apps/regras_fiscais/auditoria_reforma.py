"""Integração de auditoria para vigências, catálogos, alíquotas e regras da Reforma Tributária 2027+."""

from __future__ import annotations

from typing import Any

from django.contrib.auth.models import AbstractBaseUser

from apps.auditoria.models import RegistroAuditoria
from apps.auditoria.politicas import (
    ALIQUOTA_IBS_CBS_VIGENCIA_ALLOWLIST,
    ALIQUOTA_IBS_CBS_VIGENCIA_CAMPOS_MASCARADOS,
    ALIQUOTA_ICMS_UF_ALLOWLIST,
    ALIQUOTA_ICMS_UF_CAMPOS_MASCARADOS,
    ALIQUOTA_IS_VIGENCIA_ALLOWLIST,
    ALIQUOTA_IS_VIGENCIA_CAMPOS_MASCARADOS,
    CALENDARIO_TRANSICAO_REFORMA_ALLOWLIST,
    CALENDARIO_TRANSICAO_REFORMA_CAMPOS_MASCARADOS,
    CATALOGO_CCLASS_TRIB_ALLOWLIST,
    CATALOGO_CCLASS_TRIB_CAMPOS_MASCARADOS,
    CATALOGO_CST_IBS_CBS_ALLOWLIST,
    CATALOGO_CST_IBS_CBS_CAMPOS_MASCARADOS,
    REGRA_FISCAL_ENTRADA_ALLOWLIST,
    REGRA_FISCAL_ENTRADA_CAMPOS_MASCARADOS,
    REGRA_FISCAL_SAIDA_ALLOWLIST,
    REGRA_FISCAL_SAIDA_CAMPOS_MASCARADOS,
    REGRA_REFORMA_TRIBUTARIA_ALLOWLIST,
    REGRA_REFORMA_TRIBUTARIA_CAMPOS_MASCARADOS,
)
from apps.auditoria.servico import capturar_snapshot, registrar_auditoria

_POLITICAS_REGRAS_FISCAIS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    'aliquotaicmsuf': (
        ALIQUOTA_ICMS_UF_ALLOWLIST,
        ALIQUOTA_ICMS_UF_CAMPOS_MASCARADOS,
    ),
    'catalogocstibscbs': (
        CATALOGO_CST_IBS_CBS_ALLOWLIST,
        CATALOGO_CST_IBS_CBS_CAMPOS_MASCARADOS,
    ),
    'catalogoclassificacaotributaria': (
        CATALOGO_CCLASS_TRIB_ALLOWLIST,
        CATALOGO_CCLASS_TRIB_CAMPOS_MASCARADOS,
    ),
    'calendariotransicaoreforma': (
        CALENDARIO_TRANSICAO_REFORMA_ALLOWLIST,
        CALENDARIO_TRANSICAO_REFORMA_CAMPOS_MASCARADOS,
    ),
    'aliquotaibscbsvigencia': (
        ALIQUOTA_IBS_CBS_VIGENCIA_ALLOWLIST,
        ALIQUOTA_IBS_CBS_VIGENCIA_CAMPOS_MASCARADOS,
    ),
    'aliquotaimpostoseletivovigencia': (
        ALIQUOTA_IS_VIGENCIA_ALLOWLIST,
        ALIQUOTA_IS_VIGENCIA_CAMPOS_MASCARADOS,
    ),
    'regrareformatributaria': (
        REGRA_REFORMA_TRIBUTARIA_ALLOWLIST,
        REGRA_REFORMA_TRIBUTARIA_CAMPOS_MASCARADOS,
    ),
    'regrafiscalsaida': (
        REGRA_FISCAL_SAIDA_ALLOWLIST,
        REGRA_FISCAL_SAIDA_CAMPOS_MASCARADOS,
    ),
    'regrafiscalentrada': (
        REGRA_FISCAL_ENTRADA_ALLOWLIST,
        REGRA_FISCAL_ENTRADA_CAMPOS_MASCARADOS,
    ),
}


def snapshot_modelo_regras_fiscais(instance: Any) -> dict[str, Any]:
    model_name = instance._meta.model_name
    allowlist, _ = _POLITICAS_REGRAS_FISCAIS[model_name]
    return capturar_snapshot(instance, allowlist)


def registrar_auditoria_regras_fiscais(
    *,
    usuario: AbstractBaseUser | None,
    instance: Any,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    object_id: int | None = None,
    acao: str = '',
) -> RegistroAuditoria | None:
    model_name = instance._meta.model_name
    allowlist, mascarados = _POLITICAS_REGRAS_FISCAIS[model_name]
    depois = (
        estado_posterior
        if estado_posterior is not None
        else capturar_snapshot(instance, allowlist)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='regras_fiscais',
        model_name=model_name,
        object_id=object_id if object_id is not None else instance.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=allowlist,
        mascarados=mascarados,
        acao=acao,
    )
