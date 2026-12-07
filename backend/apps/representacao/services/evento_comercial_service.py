"""Serviço do Domínio 2 — Eventos Comerciais da Representação Comercial."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.representacao.models import EventoComercialRepresentacao
from apps.representacao.services.auditoria_rep import (
    auditar_evento_comercial,
    snapshot_evento_comercial,
)

TIPOS_QUE_EXIGEM_APROVACAO = {
    EventoComercialRepresentacao.TipoEventoComercial.GLOSA_COMERCIAL,
    EventoComercialRepresentacao.TipoEventoComercial.AJUSTE_COMISSAO_CREDITO,
    EventoComercialRepresentacao.TipoEventoComercial.AJUSTE_COMISSAO_DEBITO,
}


@transaction.atomic
def registrar_evento_comercial(
    *,
    empresa,
    tipo_evento_comercial: str,
    justificativa: str,
    usuario,
    representada=None,
    pedido=None,
    documento=None,
    vinculo_faturamento=None,
    categoria_motivo: str = '',
    valor_base_impacto: Decimal = Decimal('0'),
    valor_comissao_impacto: Decimal = Decimal('0'),
    dados_antes_json: dict[str, Any] | None = None,
    dados_depois_json: dict[str, Any] | None = None,
    exige_aprovacao: bool | None = None,
) -> EventoComercialRepresentacao:
    just_limpa = (justificativa or '').strip()
    if not just_limpa:
        raise ValidationError(
            {'justificativa': 'A justificativa é obrigatória para registrar evento comercial.'}
        )

    if representada is None:
        if documento is not None and documento.representada_id:
            representada = documento.representada
        elif pedido is not None:
            representada = pedido.representada

    if exige_aprovacao is None:
        exige_aprovacao = tipo_evento_comercial in TIPOS_QUE_EXIGEM_APROVACAO

    status_inicial = (
        EventoComercialRepresentacao.Status.PENDENTE_APROVACAO
        if exige_aprovacao
        else EventoComercialRepresentacao.Status.REGISTRADO
    )

    evento = EventoComercialRepresentacao(
        empresa=empresa,
        representada=representada,
        pedido=pedido,
        documento=documento,
        vinculo_faturamento=vinculo_faturamento,
        tipo_evento_comercial=tipo_evento_comercial,
        categoria_motivo=(categoria_motivo or '').strip()[:80],
        justificativa=just_limpa,
        valor_base_impacto=valor_base_impacto or Decimal('0'),
        valor_comissao_impacto=valor_comissao_impacto or Decimal('0'),
        dados_antes_json=dados_antes_json or {},
        dados_depois_json=dados_depois_json or {},
        status=status_inicial,
        registrado_por=usuario,
    )
    evento.full_clean()
    evento.save()

    auditar_evento_comercial(
        usuario=usuario,
        evento=evento,
        operacao='create',
        estado_anterior={},
        acao='registrar_evento_comercial',
    )
    return evento


@transaction.atomic
def aprovar_evento_comercial(
    *,
    evento: EventoComercialRepresentacao,
    usuario,
    motivo_decisao: str = '',
) -> EventoComercialRepresentacao:
    evento = EventoComercialRepresentacao.objects.select_for_update().get(pk=evento.pk)
    if evento.status not in (
        EventoComercialRepresentacao.Status.PENDENTE_APROVACAO,
        EventoComercialRepresentacao.Status.REGISTRADO,
    ):
        raise ValidationError(
            {'status': f'Evento comercial no status {evento.status} não pode ser aprovado.'}
        )

    snap_antes = snapshot_evento_comercial(evento)
    evento.status = EventoComercialRepresentacao.Status.APROVADO
    evento.aprovado_por = usuario
    evento.aprovado_em = timezone.now()
    if motivo_decisao:
        evento.motivo_decisao = motivo_decisao.strip()
    evento.save(
        update_fields=['status', 'aprovado_por', 'aprovado_em', 'motivo_decisao', 'atualizado_em']
    )

    auditar_evento_comercial(
        usuario=usuario,
        evento=evento,
        operacao='update',
        estado_anterior=snap_antes,
        acao='aprovar_evento_comercial',
    )
    return evento


@transaction.atomic
def rejeitar_evento_comercial(
    *,
    evento: EventoComercialRepresentacao,
    usuario,
    motivo_decisao: str,
) -> EventoComercialRepresentacao:
    motivo_limpo = (motivo_decisao or '').strip()
    if not motivo_limpo:
        raise ValidationError(
            {'motivo_decisao': 'Informe o motivo para rejeitar o evento comercial.'}
        )

    evento = EventoComercialRepresentacao.objects.select_for_update().get(pk=evento.pk)
    if evento.status not in (
        EventoComercialRepresentacao.Status.PENDENTE_APROVACAO,
        EventoComercialRepresentacao.Status.REGISTRADO,
    ):
        raise ValidationError(
            {'status': f'Evento comercial no status {evento.status} não pode ser rejeitado.'}
        )

    snap_antes = snapshot_evento_comercial(evento)
    evento.status = EventoComercialRepresentacao.Status.REJEITADO
    evento.aprovado_por = usuario
    evento.aprovado_em = timezone.now()
    evento.motivo_decisao = motivo_limpo
    evento.save(
        update_fields=['status', 'aprovado_por', 'aprovado_em', 'motivo_decisao', 'atualizado_em']
    )

    auditar_evento_comercial(
        usuario=usuario,
        evento=evento,
        operacao='update',
        estado_anterior=snap_antes,
        acao='rejeitar_evento_comercial',
    )
    return evento


@transaction.atomic
def estornar_evento_comercial(
    *,
    evento: EventoComercialRepresentacao,
    usuario,
    motivo_decisao: str,
) -> EventoComercialRepresentacao:
    motivo_limpo = (motivo_decisao or '').strip()
    if not motivo_limpo:
        raise ValidationError(
            {'motivo_decisao': 'Informe o motivo para estornar o evento comercial.'}
        )

    evento = EventoComercialRepresentacao.objects.select_for_update().get(pk=evento.pk)
    if evento.status == EventoComercialRepresentacao.Status.ESTORNADO:
        raise ValidationError({'status': 'Evento comercial já foi estornado.'})

    snap_antes = snapshot_evento_comercial(evento)
    evento.status = EventoComercialRepresentacao.Status.ESTORNADO
    evento.motivo_decisao = motivo_limpo
    evento.save(update_fields=['status', 'motivo_decisao', 'atualizado_em'])

    auditar_evento_comercial(
        usuario=usuario,
        evento=evento,
        operacao='update',
        estado_anterior=snap_antes,
        acao='estornar_evento_comercial',
    )
    return evento
