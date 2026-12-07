"""Serviço de vínculos N:M (parcial/total) entre Documentos Fiscais de Terceiros e Pedidos."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum

from apps.representacao.models import (
    DocumentoFiscalTerceiro,
    EventoComercialRepresentacao,
    EventoFiscalDocumentoTerceiro,
    ItemDocumentoFiscalTerceiro,
    ItemPedidoRepresentacao,
    PedidoRepresentacao,
    VinculoFaturamentoHistorico,
    VinculoFaturamentoRepresentacao,
)
from apps.representacao.services.auditoria_rep import (
    auditar_documento_terceiro,
    auditar_pedido_representacao,
    snapshot_documento_terceiro,
    snapshot_pedido_representacao,
)

CENTAVO = Decimal('0.01')
TOLERANCIA_CENTAVOS = Decimal('0.05')


def _to_dec(val: Any, default: Decimal = Decimal('0')) -> Decimal:
    if val is None or val == '':
        return default
    if isinstance(val, Decimal):
        return val
    try:
        return Decimal(str(val).replace(',', '.'))
    except Exception:
        return default


def _serializar_vinculos(vinculos) -> list[dict[str, Any]]:
    return [
        {
            'id': v.pk,
            'documento_id': v.documento_id,
            'item_documento_id': v.item_documento_id,
            'pedido_id': v.pedido_id,
            'pedido_numero': v.pedido.numero,
            'item_pedido_id': v.item_pedido_id,
            'quantidade_vinculada': str(v.quantidade_vinculada),
            'valor_vinculado': str(v.valor_vinculado),
            'modo_vinculo': v.modo_vinculo,
            'ativo': v.ativo,
        }
        for v in vinculos
    ]


def recalcular_saldos_documento_e_pedidos(
    *,
    documento: DocumentoFiscalTerceiro,
    pedido_ids: set[int] | list[int] | None = None,
    usuario=None,
) -> DocumentoFiscalTerceiro:
    """Recalcula saldos e status de vinculação no documento e nos pedidos afetados."""
    ativos_doc = list(
        VinculoFaturamentoRepresentacao.objects.filter(
            documento=documento,
            ativo=True,
        ).select_related('pedido')
    )
    total_vinc_doc = sum(
        (v.valor_vinculado for v in ativos_doc),
        Decimal('0'),
    ).quantize(CENTAVO, rounding=ROUND_HALF_UP)

    referencia_doc = max(documento.v_prod or Decimal('0'), documento.v_nf or Decimal('0'))
    if documento.status_vinculacao != DocumentoFiscalTerceiro.StatusVinculacao.IGNORADA:
        if total_vinc_doc <= Decimal('0'):
            novo_status_vinc = DocumentoFiscalTerceiro.StatusVinculacao.PENDENTE
        elif referencia_doc > Decimal('0') and total_vinc_doc >= (
            min(documento.v_prod or referencia_doc, documento.v_nf or referencia_doc)
            - TOLERANCIA_CENTAVOS
        ):
            novo_status_vinc = DocumentoFiscalTerceiro.StatusVinculacao.VINCULADA
        else:
            novo_status_vinc = DocumentoFiscalTerceiro.StatusVinculacao.PARCIAL
        documento.status_vinculacao = novo_status_vinc

    documento.valor_vinculado_total = total_vinc_doc
    documento.save(update_fields=['valor_vinculado_total', 'status_vinculacao', 'atualizado_em'])

    alvo_pedidos = set(pedido_ids or []) | {v.pedido_id for v in ativos_doc}
    for ped_id in alvo_pedidos:
        recalcular_saldo_pedido(pedido_id=ped_id, usuario=usuario)

    return documento


def recalcular_saldo_pedido(*, pedido_id: int, usuario=None) -> PedidoRepresentacao:
    pedido = PedidoRepresentacao.objects.select_for_update().get(pk=pedido_id)
    snap_antes = snapshot_pedido_representacao(pedido)

    vinculos_ativos = list(
        VinculoFaturamentoRepresentacao.objects.filter(
            pedido=pedido,
            ativo=True,
        ).select_related('documento')
    )

    faturado = Decimal('0')
    cancelado_devolvido = Decimal('0')
    qtd_por_item: dict[int, Decimal] = {}

    # Pré-carregar devoluções fiscais dos documentos vinculados
    doc_ids = {v.documento_id for v in vinculos_ativos}
    devolucoes_por_doc: dict[int, Decimal] = {}
    if doc_ids:
        for row in (
            EventoFiscalDocumentoTerceiro.objects.filter(
                documento_id__in=doc_ids,
                tipo_evento_fiscal=EventoFiscalDocumentoTerceiro.TipoEventoFiscal.NFE_DEVOLUCAO_VINCULADA,
            )
            .values('documento_id')
            .annotate(total=Sum('valor_impacto_fiscal'))
        ):
            devolucoes_por_doc[row['documento_id']] = row['total'] or Decimal('0')

    for vinc in vinculos_ativos:
        doc = vinc.documento
        if doc.status_fiscal == DocumentoFiscalTerceiro.StatusFiscal.CANCELADA:
            cancelado_devolvido += vinc.valor_vinculado
            continue
        faturado += vinc.valor_vinculado
        if vinc.item_pedido_id:
            qtd_por_item[vinc.item_pedido_id] = (
                qtd_por_item.get(vinc.item_pedido_id, Decimal('0')) + vinc.quantidade_vinculada
            )
        dev_doc = devolucoes_por_doc.get(doc.pk, Decimal('0'))
        if dev_doc > Decimal('0'):
            base_doc = max(doc.v_nf or Decimal('0'), doc.valor_vinculado_total or Decimal('0'))
            if base_doc > Decimal('0'):
                proporcao = min(Decimal('1'), vinc.valor_vinculado / base_doc)
                cancelado_devolvido += (dev_doc * proporcao).quantize(
                    CENTAVO, rounding=ROUND_HALF_UP
                )

    faturado = faturado.quantize(CENTAVO, rounding=ROUND_HALF_UP)
    cancelado_devolvido = cancelado_devolvido.quantize(CENTAVO, rounding=ROUND_HALF_UP)

    for item in pedido.itens.all():
        nova_qtd = qtd_por_item.get(item.pk, Decimal('0'))
        if item.quantidade_faturada != nova_qtd:
            item.quantidade_faturada = nova_qtd
            item.save(update_fields=['quantidade_faturada', 'atualizado_em'])

    pedido.valor_faturado_acumulado = faturado
    pedido.valor_cancelado_devolvido = cancelado_devolvido

    if pedido.status not in (
        PedidoRepresentacao.Status.CANCELADO,
        PedidoRepresentacao.Status.ENCERRADO,
    ):
        if faturado <= Decimal('0'):
            if pedido.status in (
                PedidoRepresentacao.Status.PARCIALMENTE_FATURADO,
                PedidoRepresentacao.Status.FATURADO,
            ):
                pedido.status = (
                    PedidoRepresentacao.Status.CONFIRMADO
                    if pedido.confirmado_em
                    else PedidoRepresentacao.Status.ENVIADO_REPRESENTADA
                )
        elif (
            pedido.valor_total_estimado > Decimal('0')
            and faturado >= (pedido.valor_total_estimado - TOLERANCIA_CENTAVOS)
        ):
            pedido.status = PedidoRepresentacao.Status.FATURADO
        else:
            pedido.status = PedidoRepresentacao.Status.PARCIALMENTE_FATURADO

    pedido.save(
        update_fields=[
            'valor_faturado_acumulado',
            'valor_cancelado_devolvido',
            'status',
            'atualizado_em',
        ]
    )

    if usuario is not None:
        auditar_pedido_representacao(
            usuario=usuario,
            pedido=pedido,
            operacao='update',
            estado_anterior=snap_antes,
            acao='atualizar_saldo_faturamento',
        )

    return pedido


def _validar_e_construir_vinculos(
    *,
    documento: DocumentoFiscalTerceiro,
    itens_vinculo: list[dict[str, Any]],
    modo_vinculo: str,
    usuario,
    valor_ja_vinculado: Decimal = Decimal('0'),
) -> list[VinculoFaturamentoRepresentacao]:
    if not itens_vinculo:
        return []

    limite_doc = max(documento.v_nf or Decimal('0'), documento.v_prod or Decimal('0'))
    acumulado = valor_ja_vinculado
    criados: list[VinculoFaturamentoRepresentacao] = []

    for idx, raw in enumerate(itens_vinculo, start=1):
        pedido_id = raw.get('pedido') or raw.get('pedido_id')
        if not pedido_id:
            raise ValidationError(
                {'itens': f'Item de vínculo #{idx}: informe o pedido de representação.'}
            )
        pedido = PedidoRepresentacao.objects.filter(pk=pedido_id).first()
        if pedido is None:
            raise ValidationError(
                {'itens': f'Item de vínculo #{idx}: pedido #{pedido_id} não encontrado.'}
            )
        if pedido.empresa_id != documento.empresa_id:
            raise ValidationError(
                {'itens': f'Item de vínculo #{idx}: pedido {pedido.numero} pertence a outra empresa.'}
            )
        if pedido.status == PedidoRepresentacao.Status.CANCELADO:
            raise ValidationError(
                {'itens': f'Item de vínculo #{idx}: pedido {pedido.numero} está cancelado.'}
            )
        if (
            documento.representada_id
            and pedido.representada_id != documento.representada_id
            and documento.status_validacao_operacional
            != DocumentoFiscalTerceiro.StatusValidacaoOperacional.EXCECAO_AUTORIZADA
        ):
            raise ValidationError(
                {
                    'itens': (
                        f'Item de vínculo #{idx}: pedido {pedido.numero} pertence a outra representada '
                        f'e o documento não possui exceção autorizada.'
                    )
                }
            )

        item_doc = None
        item_doc_id = raw.get('item_documento') or raw.get('item_documento_id')
        if item_doc_id:
            item_doc = ItemDocumentoFiscalTerceiro.objects.filter(
                pk=item_doc_id, documento=documento
            ).first()
            if item_doc is None:
                raise ValidationError(
                    {'itens': f'Item de vínculo #{idx}: item do documento #{item_doc_id} inválido.'}
                )

        item_ped = None
        item_ped_id = raw.get('item_pedido') or raw.get('item_pedido_id')
        if item_ped_id:
            item_ped = ItemPedidoRepresentacao.objects.filter(
                pk=item_ped_id, pedido=pedido
            ).first()
            if item_ped is None:
                raise ValidationError(
                    {'itens': f'Item de vínculo #{idx}: item do pedido #{item_ped_id} inválido.'}
                )

        valor_vinculado = _to_dec(raw.get('valor_vinculado'))
        if valor_vinculado <= Decimal('0'):
            raise ValidationError(
                {'itens': f'Item de vínculo #{idx}: valor_vinculado deve ser maior que zero.'}
            )
        quantidade_vinculada = _to_dec(raw.get('quantidade_vinculada'), Decimal('0'))
        if quantidade_vinculada < Decimal('0'):
            raise ValidationError(
                {'itens': f'Item de vínculo #{idx}: quantidade_vinculada não pode ser negativa.'}
            )

        acumulado += valor_vinculado
        if limite_doc > Decimal('0') and acumulado > (limite_doc + TOLERANCIA_CENTAVOS):
            raise ValidationError(
                {
                    'valor_vinculado': (
                        f'O total vinculado ({acumulado:.2f}) excede o valor total do documento '
                        f'({limite_doc:.2f}).'
                    )
                }
            )

        vinc = VinculoFaturamentoRepresentacao(
            documento=documento,
            item_documento=item_doc,
            pedido=pedido,
            item_pedido=item_ped,
            quantidade_vinculada=quantidade_vinculada,
            valor_vinculado=valor_vinculado.quantize(CENTAVO, rounding=ROUND_HALF_UP),
            modo_vinculo=modo_vinculo,
            ativo=True,
            observacoes=(raw.get('observacoes') or '').strip(),
            vinculado_por=usuario,
        )
        vinc.full_clean()
        vinc.save()
        criados.append(vinc)

    return criados


@transaction.atomic
def vincular_documento_a_pedidos(
    *,
    documento: DocumentoFiscalTerceiro,
    itens_vinculo: list[dict[str, Any]],
    usuario,
    modo_vinculo: str = VinculoFaturamentoRepresentacao.ModoVinculo.MANUAL,
    motivo: str = '',
) -> list[VinculoFaturamentoRepresentacao]:
    documento = DocumentoFiscalTerceiro.objects.select_for_update().get(pk=documento.pk)
    if not documento.apto_para_vinculacao:
        raise ValidationError(
            {
                'status_validacao_operacional': (
                    'Este documento está pendente de autorização de exceção ou rejeitado e não pode '
                    'ser vinculado antes da liberação auditada.'
                )
            }
        )
    if documento.tipo_documento == DocumentoFiscalTerceiro.TipoDocumento.NFE_DEVOLUCAO:
        raise ValidationError(
            {
                'tipo_documento': (
                    'NF-e de devolução deve ser vinculada como evento fiscal à NF-e original, '
                    'não como novo faturamento de pedido.'
                )
            }
        )
    if not itens_vinculo:
        raise ValidationError({'itens': 'Informe ao menos um vínculo de pedido.'})

    snap_doc_antes = snapshot_documento_terceiro(documento)
    valor_existente = (
        VinculoFaturamentoRepresentacao.objects.filter(documento=documento, ativo=True).aggregate(
            total=Sum('valor_vinculado')
        )['total']
        or Decimal('0')
    )

    criados = _validar_e_construir_vinculos(
        documento=documento,
        itens_vinculo=itens_vinculo,
        modo_vinculo=modo_vinculo,
        usuario=usuario,
        valor_ja_vinculado=valor_existente,
    )

    for vinc in criados:
        VinculoFaturamentoHistorico.objects.create(
            vinculo=vinc,
            documento=documento,
            pedido=vinc.pedido,
            acao=VinculoFaturamentoHistorico.Acao.CRIACAO,
            estado_anterior_json={},
            estado_posterior_json=_serializar_vinculos([vinc])[0],
            motivo=(motivo or 'Vínculo de faturamento criado').strip(),
            usuario=usuario,
        )

    pedido_ids = {v.pedido_id for v in criados}
    recalcular_saldos_documento_e_pedidos(
        documento=documento, pedido_ids=pedido_ids, usuario=usuario
    )

    auditar_documento_terceiro(
        usuario=usuario,
        documento=documento,
        operacao='update',
        estado_anterior=snap_doc_antes,
        acao='vincular_pedidos',
        anexos={'vinculos_criados': _serializar_vinculos(criados)},
        permitir_evento_sem_diff=True,
    )
    return criados


@transaction.atomic
def corrigir_vinculos_documento(
    *,
    documento: DocumentoFiscalTerceiro,
    novos_itens_vinculo: list[dict[str, Any]],
    motivo: str,
    usuario,
) -> list[VinculoFaturamentoRepresentacao]:
    """
    Substitui de forma auditada os vínculos ativos de um documento, preservando histórico
    append-only (`VinculoFaturamentoHistorico`) e registrando `EventoComercialRepresentacao`.
    """
    motivo_limpo = (motivo or '').strip()
    if not motivo_limpo:
        raise ValidationError(
            {'motivo': 'Informe uma justificativa obrigatória para corrigir ou desvincular faturamento.'}
        )

    documento = DocumentoFiscalTerceiro.objects.select_for_update().get(pk=documento.pk)
    if novos_itens_vinculo and not documento.apto_para_vinculacao:
        raise ValidationError(
            {
                'status_validacao_operacional': (
                    'Autorize a exceção de XML antes de vincular o documento a pedidos.'
                )
            }
        )

    snap_doc_antes = snapshot_documento_terceiro(documento)
    anteriores = list(
        VinculoFaturamentoRepresentacao.objects.filter(documento=documento, ativo=True).select_related(
            'pedido'
        )
    )
    estado_anterior = _serializar_vinculos(anteriores)
    pedidos_afetados = {v.pedido_id for v in anteriores}

    for v in anteriores:
        v.ativo = False
        v.save(update_fields=['ativo', 'atualizado_em'])

    novos = _validar_e_construir_vinculos(
        documento=documento,
        itens_vinculo=novos_itens_vinculo,
        modo_vinculo=VinculoFaturamentoRepresentacao.ModoVinculo.MANUAL,
        usuario=usuario,
        valor_ja_vinculado=Decimal('0'),
    )
    estado_posterior = _serializar_vinculos(novos)
    pedidos_afetados |= {v.pedido_id for v in novos}

    acao_hist = (
        VinculoFaturamentoHistorico.Acao.CORRECAO
        if novos
        else VinculoFaturamentoHistorico.Acao.DESVINCULACAO
    )
    VinculoFaturamentoHistorico.objects.create(
        vinculo=novos[0] if novos else (anteriores[0] if anteriores else None),
        documento=documento,
        pedido=novos[0].pedido if novos else (anteriores[0].pedido if anteriores else None),
        acao=acao_hist,
        estado_anterior_json={'vinculos': estado_anterior},
        estado_posterior_json={'vinculos': estado_posterior},
        motivo=motivo_limpo,
        usuario=usuario,
    )

    EventoComercialRepresentacao.objects.create(
        empresa=documento.empresa,
        representada=documento.representada,
        pedido=novos[0].pedido if novos else (anteriores[0].pedido if anteriores else None),
        documento=documento,
        vinculo_faturamento=novos[0] if novos else None,
        tipo_evento_comercial=EventoComercialRepresentacao.TipoEventoComercial.CORRECAO_VINCULO,
        categoria_motivo='CORRECAO_VINCULO_FATURAMENTO',
        justificativa=motivo_limpo,
        dados_antes_json={'vinculos': estado_anterior},
        dados_depois_json={'vinculos': estado_posterior},
        status=EventoComercialRepresentacao.Status.REGISTRADO,
        registrado_por=usuario,
    )

    recalcular_saldos_documento_e_pedidos(
        documento=documento, pedido_ids=pedidos_afetados, usuario=usuario
    )

    auditar_documento_terceiro(
        usuario=usuario,
        documento=documento,
        operacao='update',
        estado_anterior=snap_doc_antes,
        acao='corrigir_vinculos',
        anexos={
            'motivo': motivo_limpo,
            'vinculos_anteriores': estado_anterior,
            'vinculos_novos': estado_posterior,
        },
        permitir_evento_sem_diff=True,
    )
    return novos
