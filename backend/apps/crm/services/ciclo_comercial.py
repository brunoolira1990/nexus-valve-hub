"""Sincronização assistida e não destrutiva do ciclo comercial CRM <-> Comercial.

Regras:
- Nunca sobrescreve status final definido manualmente na Oportunidade (GANHA/PERDIDA).
- Nunca retrocede etapa mais avançada na Oportunidade.
- Isola toda escrita em savepoint (`transaction.atomic()`) dentro de `try/except`,
  para jamais bloquear ou reverter criação de proposta, conversão ou exclusão de pedido.
- Registra eventos de forma idempotente em `HistoricoLead` quando houver `oportunidade.lead`.
"""

from __future__ import annotations

import logging
from typing import Any

from django.db import IntegrityError, transaction

from apps.crm.models import (
    ConversaoCrmComercial,
    HistoricoLead,
    HistoricoOportunidade,
    Lead,
    Oportunidade,
)

logger = logging.getLogger(__name__)

ETAPAS_AVANCAVEIS_PARA_PROPOSTA = frozenset(
    {
        Oportunidade.Etapa.QUALIFICACAO,
        Oportunidade.Etapa.ESPECIFICACAO,
    },
)

ETAPAS_AVANCAVEIS_PARA_NEGOCIACAO = frozenset(
    {
        Oportunidade.Etapa.QUALIFICACAO,
        Oportunidade.Etapa.ESPECIFICACAO,
        Oportunidade.Etapa.PROPOSTA,
    },
)


def _colaborador_do_usuario(usuario):
    if usuario is None or not getattr(usuario, 'is_authenticated', False):
        return None
    return getattr(usuario, 'colaborador', None)


def _usuario_autenticado(usuario):
    if usuario is None or not getattr(usuario, 'is_authenticated', False):
        return None
    return usuario


def registrar_historico_oportunidade(
    *,
    oportunidade_id: int | None,
    tipo: str,
    titulo: str = '',
    descricao: str = '',
    usuario=None,
    dados: dict[str, Any] | None = None,
    chave_idempotencia: str = '',
) -> HistoricoOportunidade | None:
    """Grava evento na linha do tempo da Oportunidade de forma isolada, idempotente e não bloqueante."""
    if not oportunidade_id:
        return None

    chave = (chave_idempotencia or '').strip()[:120]
    try:
        with transaction.atomic():
            if chave:
                existente = HistoricoOportunidade.objects.filter(
                    oportunidade_id=oportunidade_id,
                    chave_idempotencia=chave,
                ).first()
                if existente is not None:
                    return existente
            return HistoricoOportunidade.objects.create(
                oportunidade_id=oportunidade_id,
                tipo=tipo,
                titulo=(titulo or '').strip()[:255],
                descricao=(descricao or '').strip(),
                usuario=_usuario_autenticado(usuario),
                chave_idempotencia=chave,
                dados=dados or {},
            )
    except IntegrityError:
        if chave:
            return HistoricoOportunidade.objects.filter(
                oportunidade_id=oportunidade_id,
                chave_idempotencia=chave,
            ).first()
        return None
    except Exception:
        logger.exception(
            'Falha não bloqueante ao registrar HistoricoOportunidade (oportunidade #%s, tipo=%s).',
            oportunidade_id,
            tipo,
        )
        return None


def _atualizar_cache_oportunidade(proposta, oportunidade: Oportunidade) -> None:
    cached = getattr(proposta, '_state', None)
    fields_cache = getattr(cached, 'fields_cache', None)
    if isinstance(fields_cache, dict) and 'oportunidade' in fields_cache:
        opp_cache = fields_cache['oportunidade']
        if opp_cache is not None and opp_cache.pk == oportunidade.pk:
            opp_cache.etapa = oportunidade.etapa
            opp_cache.status = oportunidade.status


def sincronizar_criacao_oportunidade_no_crm(oportunidade: Oportunidade, *, usuario=None) -> dict[str, Any]:
    """Sincroniza abertura de Oportunidade a partir de um Lead.

    - Se o Lead estiver em NOVO ou QUALIFICANDO, avança o status para CONVERTIDO.
    - Nunca sobrescreve Lead já DESCARTADO nem bloqueia a criação da Oportunidade.
    - Registra evento idempotente em HistoricoLead.
    """
    if oportunidade is None or not getattr(oportunidade, 'lead_id', None):
        return {'sincronizado': False, 'motivo': 'sem_lead'}

    try:
        with transaction.atomic():
            lead = Lead.objects.filter(pk=oportunidade.lead_id).first()
            if lead is None:
                return {'sincronizado': False, 'motivo': 'lead_inexistente'}

            status_anterior = lead.status
            status_atualizado = False
            if lead.status in (Lead.Status.NOVO, Lead.Status.QUALIFICANDO):
                lead.status = Lead.Status.CONVERTIDO
                lead.save(update_fields=['status', 'atualizado_em'])
                status_atualizado = True

            historico_criado = False
            ja_existe = HistoricoLead.objects.filter(
                lead_id=lead.pk,
                dados__tipo_evento_crm='OPORTUNIDADE_CRIADA',
                dados__oportunidade_id=oportunidade.pk,
            ).exists()
            if not ja_existe:
                descricao = f'Oportunidade "{oportunidade.titulo}" aberta no pipeline ({oportunidade.etapa}).'
                if status_atualizado:
                    descricao += f' Status do lead: {status_anterior} → {lead.status}.'
                HistoricoLead.objects.create(
                    lead_id=lead.pk,
                    evento=HistoricoLead.Evento.CONVERSAO,
                    titulo=f'Oportunidade "{oportunidade.titulo}" aberta a partir do lead',
                    descricao=descricao,
                    realizado_por=_colaborador_do_usuario(usuario),
                    dados={
                        'tipo_evento_crm': 'OPORTUNIDADE_CRIADA',
                        'oportunidade_id': oportunidade.pk,
                        'oportunidade_titulo': oportunidade.titulo,
                        'oportunidade_etapa': oportunidade.etapa,
                        'status_anterior': status_anterior,
                        'status_atual': lead.status,
                        'status_atualizado': status_atualizado,
                    },
                )
                historico_criado = True

            from apps.crm.services.ponte import registrar_conversao

            registrar_conversao(
                tipo=ConversaoCrmComercial.Tipo.LEAD_OPORTUNIDADE,
                lead=lead,
                oportunidade=oportunidade,
                usuario=usuario,
                valor=oportunidade.valor_estimado,
                dados={'via': 'sincronizacao_ciclo'},
            )
            return {
                'sincronizado': True,
                'lead_id': lead.pk,
                'status_atualizado': status_atualizado,
                'status_atual': lead.status,
                'historico_criado': historico_criado,
            }
    except Exception:
        logger.exception(
            'Falha não bloqueante ao sincronizar criação da oportunidade #%s com o lead.',
            getattr(oportunidade, 'pk', None),
        )
        return {'sincronizado': False, 'erro': True}


def sincronizar_proposta_no_crm(proposta, *, usuario=None) -> dict[str, Any]:
    """Sincroniza criação/atualização de Proposta vinculada a uma Oportunidade.

    - Se a Oportunidade estiver ABERTA em QUALIFICACAO ou ESPECIFICACAO, avança para PROPOSTA.
    - Registra evento idempotente em HistoricoLead quando a Oportunidade possui Lead.
    - Nunca lança exceção para o chamador.
    """
    if proposta is None or not getattr(proposta, 'oportunidade_id', None):
        return {'sincronizado': False, 'motivo': 'sem_oportunidade'}

    try:
        with transaction.atomic():
            oportunidade = (
                Oportunidade.objects.select_related('lead')
                .filter(pk=proposta.oportunidade_id)
                .first()
            )
            if oportunidade is None:
                return {'sincronizado': False, 'motivo': 'oportunidade_inexistente'}

            etapa_anterior = oportunidade.etapa
            etapa_avancada = False
            if (
                oportunidade.status == Oportunidade.Status.ABERTA
                and oportunidade.etapa in ETAPAS_AVANCAVEIS_PARA_PROPOSTA
            ):
                oportunidade.etapa = Oportunidade.Etapa.PROPOSTA
                oportunidade.save(update_fields=['etapa', 'atualizado_em'])
                etapa_avancada = True
                _atualizar_cache_oportunidade(proposta, oportunidade)

            historico_criado = False
            if oportunidade.lead_id:
                ja_existe = HistoricoLead.objects.filter(
                    lead_id=oportunidade.lead_id,
                    dados__tipo_evento_crm='PROPOSTA_VINCULADA',
                    dados__oportunidade_id=oportunidade.pk,
                    dados__proposta_id=proposta.pk,
                ).exists()
                if not ja_existe:
                    descricao = (
                        f'Proposta {proposta.numero} vinculada à oportunidade "{oportunidade.titulo}".'
                    )
                    if etapa_avancada:
                        descricao += f' Etapa avançada: {etapa_anterior} → {oportunidade.etapa}.'
                    HistoricoLead.objects.create(
                        lead_id=oportunidade.lead_id,
                        evento=HistoricoLead.Evento.OUTRO,
                        titulo=f'Proposta {proposta.numero} vinculada à oportunidade',
                        descricao=descricao,
                        realizado_por=_colaborador_do_usuario(usuario),
                        dados={
                            'tipo_evento_crm': 'PROPOSTA_VINCULADA',
                            'oportunidade_id': oportunidade.pk,
                            'proposta_id': proposta.pk,
                            'proposta_numero': proposta.numero,
                            'etapa_anterior': etapa_anterior,
                            'etapa_atual': oportunidade.etapa,
                            'etapa_avancada': etapa_avancada,
                        },
                    )
                    historico_criado = True

            descricao_opp = f'Proposta {proposta.numero} vinculada à oportunidade.'
            if etapa_avancada:
                descricao_opp += f' Etapa avançada: {etapa_anterior} → {oportunidade.etapa}.'
            registrar_historico_oportunidade(
                oportunidade_id=oportunidade.pk,
                tipo=HistoricoOportunidade.Tipo.PROPOSTA_VINCULADA,
                titulo=f'Proposta {proposta.numero} vinculada',
                descricao=descricao_opp,
                usuario=usuario,
                chave_idempotencia=f'proposta_vinculada:{proposta.pk}',
                dados={
                    'proposta_id': proposta.pk,
                    'proposta_numero': proposta.numero,
                    'etapa_anterior': etapa_anterior,
                    'etapa_atual': oportunidade.etapa,
                    'etapa_avancada': etapa_avancada,
                },
            )

            from apps.crm.services.ponte import registrar_conversao

            registrar_conversao(
                tipo=ConversaoCrmComercial.Tipo.OPORTUNIDADE_PROPOSTA,
                lead=oportunidade.lead if oportunidade.lead_id else None,
                oportunidade=oportunidade,
                proposta=proposta,
                usuario=usuario,
                valor=getattr(proposta, 'valor_total', None),
                dados={'via': 'sincronizacao_ciclo'},
            )
            return {
                'sincronizado': True,
                'oportunidade_id': oportunidade.pk,
                'etapa_avancada': etapa_avancada,
                'etapa_atual': oportunidade.etapa,
                'historico_criado': historico_criado,
            }
    except Exception:
        logger.exception(
            'Falha não bloqueante ao sincronizar proposta #%s com CRM.',
            getattr(proposta, 'pk', None),
        )
        return {'sincronizado': False, 'erro': True}


def sincronizar_conversao_proposta_no_crm(
    proposta,
    pedido,
    *,
    parcial: bool = False,
    usuario=None,
) -> dict[str, Any]:
    """Sincroniza conversão de Proposta em PedidoVenda com a Oportunidade/Lead.

    - Conversão total de proposta em oportunidade ABERTA: avança etapa para FECHAMENTO e status para GANHA.
    - Conversão parcial em oportunidade ABERTA: mantém status ABERTA e avança etapa para NEGOCIACAO
      se ainda estiver em QUALIFICACAO/ESPECIFICACAO/PROPOSTA.
    - Nunca sobrescreve oportunidade já GANHA ou PERDIDA e nunca bloqueia a conversão.
    """
    if proposta is None or pedido is None or not getattr(proposta, 'oportunidade_id', None):
        return {'sincronizado': False, 'motivo': 'sem_oportunidade'}

    try:
        from apps.comercial.proposta_comercial_status import proposta_totalmente_convertida

        with transaction.atomic():
            oportunidade = (
                Oportunidade.objects.select_related('lead')
                .filter(pk=proposta.oportunidade_id)
                .first()
            )
            if oportunidade is None:
                return {'sincronizado': False, 'motivo': 'oportunidade_inexistente'}

            etapa_anterior = oportunidade.etapa
            status_anterior = oportunidade.status
            totalmente_convertida = bool(proposta_totalmente_convertida(proposta))

            update_fields: list[str] = []
            if oportunidade.status == Oportunidade.Status.ABERTA:
                if totalmente_convertida:
                    if oportunidade.etapa != Oportunidade.Etapa.FECHAMENTO:
                        oportunidade.etapa = Oportunidade.Etapa.FECHAMENTO
                        update_fields.append('etapa')
                    if oportunidade.status != Oportunidade.Status.GANHA:
                        oportunidade.status = Oportunidade.Status.GANHA
                        update_fields.append('status')
                elif oportunidade.etapa in ETAPAS_AVANCAVEIS_PARA_NEGOCIACAO:
                    oportunidade.etapa = Oportunidade.Etapa.NEGOCIACAO
                    update_fields.append('etapa')

                if update_fields:
                    oportunidade.save(update_fields=[*update_fields, 'atualizado_em'])
                    _atualizar_cache_oportunidade(proposta, oportunidade)

            historico_criado = False
            if oportunidade.lead_id:
                ja_existe = HistoricoLead.objects.filter(
                    lead_id=oportunidade.lead_id,
                    dados__tipo_evento_crm='PEDIDO_GERADO',
                    dados__pedido_venda_id=pedido.pk,
                ).exists()
                if not ja_existe:
                    tipo_conv = 'total' if totalmente_convertida else 'parcial'
                    descricao = (
                        f'Conversão {tipo_conv}: pedido de venda {pedido.numero} gerado a partir da '
                        f'proposta {proposta.numero} na oportunidade "{oportunidade.titulo}".'
                    )
                    if status_anterior != oportunidade.status or etapa_anterior != oportunidade.etapa:
                        descricao += (
                            f' Oportunidade: {etapa_anterior}/{status_anterior} '
                            f'→ {oportunidade.etapa}/{oportunidade.status}.'
                        )
                    HistoricoLead.objects.create(
                        lead_id=oportunidade.lead_id,
                        evento=HistoricoLead.Evento.CONVERSAO,
                        titulo=f'Pedido de venda {pedido.numero} gerado da proposta {proposta.numero}',
                        descricao=descricao,
                        realizado_por=_colaborador_do_usuario(usuario),
                        dados={
                            'tipo_evento_crm': 'PEDIDO_GERADO',
                            'oportunidade_id': oportunidade.pk,
                            'proposta_id': proposta.pk,
                            'proposta_numero': proposta.numero,
                            'pedido_venda_id': pedido.pk,
                            'pedido_venda_numero': pedido.numero,
                            'parcial': bool(parcial),
                            'totalmente_convertida': totalmente_convertida,
                            'etapa_anterior': etapa_anterior,
                            'etapa_atual': oportunidade.etapa,
                            'status_anterior': status_anterior,
                            'status_atual': oportunidade.status,
                        },
                    )
                    historico_criado = True

            tipo_conv_opp = 'total' if totalmente_convertida else 'parcial'
            descricao_conv_opp = (
                f'Conversão {tipo_conv_opp}: pedido de venda {pedido.numero} gerado da proposta {proposta.numero}.'
            )
            if status_anterior != oportunidade.status or etapa_anterior != oportunidade.etapa:
                descricao_conv_opp += (
                    f' Oportunidade: {etapa_anterior}/{status_anterior} '
                    f'→ {oportunidade.etapa}/{oportunidade.status}.'
                )
            registrar_historico_oportunidade(
                oportunidade_id=oportunidade.pk,
                tipo=HistoricoOportunidade.Tipo.CONVERSAO,
                titulo=f'Pedido de venda {pedido.numero} gerado',
                descricao=descricao_conv_opp,
                usuario=usuario,
                chave_idempotencia=f'pedido_gerado:{pedido.pk}',
                dados={
                    'proposta_id': proposta.pk,
                    'proposta_numero': proposta.numero,
                    'pedido_venda_id': pedido.pk,
                    'pedido_venda_numero': pedido.numero,
                    'parcial': bool(parcial),
                    'totalmente_convertida': totalmente_convertida,
                    'etapa_anterior': etapa_anterior,
                    'etapa_atual': oportunidade.etapa,
                    'status_anterior': status_anterior,
                    'status_atual': oportunidade.status,
                },
            )

            from apps.crm.services.ponte import registrar_conversao

            registrar_conversao(
                tipo=ConversaoCrmComercial.Tipo.PROPOSTA_PEDIDO,
                lead=oportunidade.lead if oportunidade.lead_id else None,
                oportunidade=oportunidade,
                proposta=proposta,
                pedido_venda=pedido,
                usuario=usuario,
                valor=getattr(pedido, 'valor_total', None),
                dados={
                    'via': 'sincronizacao_ciclo',
                    'parcial': bool(parcial),
                    'totalmente_convertida': totalmente_convertida,
                },
            )
            return {
                'sincronizado': True,
                'oportunidade_id': oportunidade.pk,
                'oportunidade_atualizada': bool(update_fields),
                'etapa_atual': oportunidade.etapa,
                'status_atual': oportunidade.status,
                'historico_criado': historico_criado,
            }
    except Exception:
        logger.exception(
            'Falha não bloqueante ao sincronizar conversão da proposta #%s (pedido #%s) com CRM.',
            getattr(proposta, 'pk', None),
            getattr(pedido, 'pk', None),
        )
        return {'sincronizado': False, 'erro': True}


def sincronizar_exclusao_pedido_no_crm(
    proposta,
    *,
    pedido_id: int,
    pedido_numero: str,
    usuario=None,
) -> dict[str, Any]:
    """Registra reversão/exclusão de PedidoVenda mantendo o vínculo Proposta -> Oportunidade intacto.

    - Nunca apaga `proposta.oportunidade` e nunca sobrescreve status/etapa da Oportunidade.
    - Registra evento idempotente em `HistoricoLead` quando houver `oportunidade.lead`.
    - Nunca lança exceção para o chamador.
    """
    if proposta is None or not getattr(proposta, 'oportunidade_id', None):
        return {'sincronizado': False, 'motivo': 'sem_oportunidade'}

    try:
        with transaction.atomic():
            oportunidade = (
                Oportunidade.objects.select_related('lead')
                .filter(pk=proposta.oportunidade_id)
                .first()
            )
            if oportunidade is None:
                return {'sincronizado': False, 'motivo': 'oportunidade_inexistente'}

            historico_criado = False
            if oportunidade.lead_id:
                ja_existe = HistoricoLead.objects.filter(
                    lead_id=oportunidade.lead_id,
                    dados__tipo_evento_crm='PEDIDO_EXCLUIDO',
                    dados__pedido_venda_id=pedido_id,
                ).exists()
                if not ja_existe:
                    HistoricoLead.objects.create(
                        lead_id=oportunidade.lead_id,
                        evento=HistoricoLead.Evento.OUTRO,
                        titulo=f'Pedido de venda {pedido_numero} excluído / revertido',
                        descricao=(
                            f'O pedido de venda {pedido_numero} da proposta {proposta.numero} foi excluído; '
                            f'o vínculo com a oportunidade "{oportunidade.titulo}" foi preservado.'
                        ),
                        realizado_por=_colaborador_do_usuario(usuario),
                        dados={
                            'tipo_evento_crm': 'PEDIDO_EXCLUIDO',
                            'oportunidade_id': oportunidade.pk,
                            'proposta_id': proposta.pk,
                            'proposta_numero': proposta.numero,
                            'pedido_venda_id': pedido_id,
                            'pedido_venda_numero': pedido_numero,
                            'proposta_status_atual': proposta.status,
                        },
                    )
                    historico_criado = True

            registrar_historico_oportunidade(
                oportunidade_id=oportunidade.pk,
                tipo=HistoricoOportunidade.Tipo.PEDIDO_EXCLUIDO,
                titulo=f'Pedido de venda {pedido_numero} excluído / revertido',
                descricao=(
                    f'O pedido de venda {pedido_numero} da proposta {proposta.numero} foi excluído; '
                    'o vínculo da proposta com a oportunidade foi preservado.'
                ),
                usuario=usuario,
                chave_idempotencia=f'pedido_excluido:{pedido_id}',
                dados={
                    'proposta_id': proposta.pk,
                    'proposta_numero': proposta.numero,
                    'pedido_venda_id': pedido_id,
                    'pedido_venda_numero': pedido_numero,
                    'proposta_status_atual': proposta.status,
                },
            )

            return {
                'sincronizado': True,
                'oportunidade_id': oportunidade.pk,
                'historico_criado': historico_criado,
            }
    except Exception:
        logger.exception(
            'Falha não bloqueante ao sincronizar exclusão do pedido #%s (proposta #%s) com CRM.',
            pedido_id,
            getattr(proposta, 'pk', None),
        )
        return {'sincronizado': False, 'erro': True}
