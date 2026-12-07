"""Integração de auditoria explícita para o módulo de Representação Comercial."""

from __future__ import annotations

from typing import Any

from django.contrib.auth.models import AbstractBaseUser

from apps.auditoria.politicas import (
    CONFIG_NFSE_EMPRESA_ALLOWLIST,
    CONFIG_NFSE_EMPRESA_CAMPOS_MASCARADOS,
    CONTA_RECEBER_COMISSAO_ALLOWLIST,
    CONTA_RECEBER_COMISSAO_CAMPOS_MASCARADOS,
    CONTRATO_REPRESENTACAO_ALLOWLIST,
    CONTRATO_REPRESENTACAO_CAMPOS_MASCARADOS,
    CONTRATO_REPRESENTACAO_VERSAO_ALLOWLIST,
    CONTRATO_REPRESENTACAO_VERSAO_CAMPOS_MASCARADOS,
    DOCUMENTO_TERCEIRO_ALLOWLIST,
    DOCUMENTO_TERCEIRO_CAMPOS_MASCARADOS,
    EMPRESA_REPRESENTADA_ALLOWLIST,
    EMPRESA_REPRESENTADA_CAMPOS_MASCARADOS,
    EVENTO_COMERCIAL_REP_ALLOWLIST,
    EVENTO_COMERCIAL_REP_CAMPOS_MASCARADOS,
    EVENTO_FINANCEIRO_REP_ALLOWLIST,
    EVENTO_FINANCEIRO_REP_CAMPOS_MASCARADOS,
    EVENTO_FISCAL_TERCEIRO_ALLOWLIST,
    EVENTO_FISCAL_TERCEIRO_CAMPOS_MASCARADOS,
    FECHAMENTO_COMISSAO_ALLOWLIST,
    FECHAMENTO_COMISSAO_CAMPOS_MASCARADOS,
    LANCAMENTO_COMISSAO_ALLOWLIST,
    LANCAMENTO_COMISSAO_CAMPOS_MASCARADOS,
    NFSE_COMISSAO_ALLOWLIST,
    NFSE_COMISSAO_CAMPOS_MASCARADOS,
    PARAMETRO_TRIBUTARIO_REP_ALLOWLIST,
    PARAMETRO_TRIBUTARIO_REP_CAMPOS_MASCARADOS,
    PEDIDO_REPRESENTACAO_ALLOWLIST,
    PEDIDO_REPRESENTACAO_CAMPOS_MASCARADOS,
)
from apps.auditoria.servico import capturar_snapshot, registrar_auditoria


def snapshot_representada(instance) -> dict[str, Any]:
    return capturar_snapshot(instance, EMPRESA_REPRESENTADA_ALLOWLIST)


def snapshot_contrato(instance) -> dict[str, Any]:
    return capturar_snapshot(instance, CONTRATO_REPRESENTACAO_ALLOWLIST)


def snapshot_versao_contrato(instance) -> dict[str, Any]:
    return capturar_snapshot(instance, CONTRATO_REPRESENTACAO_VERSAO_ALLOWLIST)


def snapshot_pedido_representacao(instance) -> dict[str, Any]:
    return capturar_snapshot(instance, PEDIDO_REPRESENTACAO_ALLOWLIST)


def snapshot_documento_terceiro(instance) -> dict[str, Any]:
    return capturar_snapshot(instance, DOCUMENTO_TERCEIRO_ALLOWLIST)


def snapshot_evento_fiscal(instance) -> dict[str, Any]:
    return capturar_snapshot(instance, EVENTO_FISCAL_TERCEIRO_ALLOWLIST)


def snapshot_evento_comercial(instance) -> dict[str, Any]:
    return capturar_snapshot(instance, EVENTO_COMERCIAL_REP_ALLOWLIST)


def snapshot_evento_financeiro(instance) -> dict[str, Any]:
    return capturar_snapshot(instance, EVENTO_FINANCEIRO_REP_ALLOWLIST)


def snapshot_lancamento_comissao(instance) -> dict[str, Any]:
    return capturar_snapshot(instance, LANCAMENTO_COMISSAO_ALLOWLIST)


def snapshot_fechamento_comissao(instance) -> dict[str, Any]:
    return capturar_snapshot(instance, FECHAMENTO_COMISSAO_ALLOWLIST)


def snapshot_parametro_tributario(instance) -> dict[str, Any]:
    return capturar_snapshot(instance, PARAMETRO_TRIBUTARIO_REP_ALLOWLIST)


def snapshot_config_nfse(instance) -> dict[str, Any]:
    return capturar_snapshot(instance, CONFIG_NFSE_EMPRESA_ALLOWLIST)


def snapshot_nfse_comissao(instance) -> dict[str, Any]:
    return capturar_snapshot(instance, NFSE_COMISSAO_ALLOWLIST)


def snapshot_conta_receber_comissao(instance) -> dict[str, Any]:
    return capturar_snapshot(instance, CONTA_RECEBER_COMISSAO_ALLOWLIST)


def auditar_representada(
    *,
    usuario: AbstractBaseUser | None,
    representada,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
):
    depois = estado_posterior if estado_posterior is not None else snapshot_representada(representada)
    return registrar_auditoria(
        usuario=usuario,
        app_label='representacao',
        model_name='empresarepresentada',
        object_id=representada.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=EMPRESA_REPRESENTADA_ALLOWLIST,
        mascarados=EMPRESA_REPRESENTADA_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def auditar_contrato(
    *,
    usuario: AbstractBaseUser | None,
    contrato,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
):
    depois = estado_posterior if estado_posterior is not None else snapshot_contrato(contrato)
    return registrar_auditoria(
        usuario=usuario,
        app_label='representacao',
        model_name='contratorepresentacao',
        object_id=contrato.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=CONTRATO_REPRESENTACAO_ALLOWLIST,
        mascarados=CONTRATO_REPRESENTACAO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def auditar_versao_contrato(
    *,
    usuario: AbstractBaseUser | None,
    versao,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
):
    depois = estado_posterior if estado_posterior is not None else snapshot_versao_contrato(versao)
    return registrar_auditoria(
        usuario=usuario,
        app_label='representacao',
        model_name='contratorepresentacaoversao',
        object_id=versao.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=CONTRATO_REPRESENTACAO_VERSAO_ALLOWLIST,
        mascarados=CONTRATO_REPRESENTACAO_VERSAO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def auditar_pedido_representacao(
    *,
    usuario: AbstractBaseUser | None,
    pedido,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
):
    depois = (
        estado_posterior
        if estado_posterior is not None
        else snapshot_pedido_representacao(pedido)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='representacao',
        model_name='pedidorepresentacao',
        object_id=pedido.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=PEDIDO_REPRESENTACAO_ALLOWLIST,
        mascarados=PEDIDO_REPRESENTACAO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def auditar_documento_terceiro(
    *,
    usuario: AbstractBaseUser | None,
    documento,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
):
    depois = (
        estado_posterior
        if estado_posterior is not None
        else snapshot_documento_terceiro(documento)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='representacao',
        model_name='documentofiscalterceiro',
        object_id=documento.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=DOCUMENTO_TERCEIRO_ALLOWLIST,
        mascarados=DOCUMENTO_TERCEIRO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def auditar_evento_fiscal(
    *,
    usuario: AbstractBaseUser | None,
    evento,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
):
    depois = (
        estado_posterior
        if estado_posterior is not None
        else snapshot_evento_fiscal(evento)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='representacao',
        model_name='eventofiscaldocumentoterceiro',
        object_id=evento.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=EVENTO_FISCAL_TERCEIRO_ALLOWLIST,
        mascarados=EVENTO_FISCAL_TERCEIRO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def auditar_evento_comercial(
    *,
    usuario: AbstractBaseUser | None,
    evento,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
):
    depois = (
        estado_posterior
        if estado_posterior is not None
        else snapshot_evento_comercial(evento)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='representacao',
        model_name='eventocomercialrepresentacao',
        object_id=evento.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=EVENTO_COMERCIAL_REP_ALLOWLIST,
        mascarados=EVENTO_COMERCIAL_REP_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def auditar_evento_financeiro(
    *,
    usuario: AbstractBaseUser | None,
    evento,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
):
    depois = (
        estado_posterior
        if estado_posterior is not None
        else snapshot_evento_financeiro(evento)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='representacao',
        model_name='eventofinanceirooperacaorepresentacao',
        object_id=evento.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=EVENTO_FINANCEIRO_REP_ALLOWLIST,
        mascarados=EVENTO_FINANCEIRO_REP_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def auditar_lancamento_comissao(
    *,
    usuario: AbstractBaseUser | None,
    lancamento,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
):
    depois = (
        estado_posterior
        if estado_posterior is not None
        else snapshot_lancamento_comissao(lancamento)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='representacao',
        model_name='lancamentocomissao',
        object_id=lancamento.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=LANCAMENTO_COMISSAO_ALLOWLIST,
        mascarados=LANCAMENTO_COMISSAO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def auditar_fechamento_comissao(
    *,
    usuario: AbstractBaseUser | None,
    fechamento,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
):
    depois = (
        estado_posterior
        if estado_posterior is not None
        else snapshot_fechamento_comissao(fechamento)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='representacao',
        model_name='fechamentocomissao',
        object_id=fechamento.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=FECHAMENTO_COMISSAO_ALLOWLIST,
        mascarados=FECHAMENTO_COMISSAO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def auditar_parametro_tributario(
    *,
    usuario: AbstractBaseUser | None,
    parametro,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
):
    depois = (
        estado_posterior
        if estado_posterior is not None
        else snapshot_parametro_tributario(parametro)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='representacao',
        model_name='parametrotributariorepresentacao',
        object_id=parametro.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=PARAMETRO_TRIBUTARIO_REP_ALLOWLIST,
        mascarados=PARAMETRO_TRIBUTARIO_REP_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def auditar_config_nfse(
    *,
    usuario: AbstractBaseUser | None,
    config,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
):
    depois = estado_posterior if estado_posterior is not None else snapshot_config_nfse(config)
    return registrar_auditoria(
        usuario=usuario,
        app_label='representacao',
        model_name='configuracaonfseempresa',
        object_id=config.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=CONFIG_NFSE_EMPRESA_ALLOWLIST,
        mascarados=CONFIG_NFSE_EMPRESA_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def auditar_nfse_comissao(
    *,
    usuario: AbstractBaseUser | None,
    nfse,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
):
    depois = estado_posterior if estado_posterior is not None else snapshot_nfse_comissao(nfse)
    return registrar_auditoria(
        usuario=usuario,
        app_label='representacao',
        model_name='nfsecomissao',
        object_id=nfse.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=NFSE_COMISSAO_ALLOWLIST,
        mascarados=NFSE_COMISSAO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )


def auditar_conta_receber_comissao(
    *,
    usuario: AbstractBaseUser | None,
    conta_receber,
    operacao: str,
    estado_anterior: dict[str, Any],
    estado_posterior: dict[str, Any] | None = None,
    acao: str = '',
    anexos: dict[str, Any] | None = None,
    permitir_evento_sem_diff: bool = False,
):
    depois = (
        estado_posterior
        if estado_posterior is not None
        else snapshot_conta_receber_comissao(conta_receber)
    )
    return registrar_auditoria(
        usuario=usuario,
        app_label='representacao',
        model_name='contarecebercomissao',
        object_id=conta_receber.pk,
        operacao=operacao,
        estado_anterior=estado_anterior,
        estado_posterior=depois,
        allowlist=CONTA_RECEBER_COMISSAO_ALLOWLIST,
        mascarados=CONTA_RECEBER_COMISSAO_CAMPOS_MASCARADOS,
        acao=acao,
        anexos=anexos,
        permitir_evento_sem_diff=permitir_evento_sem_diff,
    )
