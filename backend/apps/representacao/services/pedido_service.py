"""Serviço de domínio para Pedidos de Representação Comercial (ciclo de vida, totais e auditoria)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone

from apps.auditoria.models import RegistroAuditoria
from apps.representacao.models import (
    ItemPedidoRepresentacao,
    PedidoRepresentacao,
    PedidoRepresentacaoHistorico,
    SequenciaRepresentacao,
)
from apps.representacao.services.auditoria_rep import (
    auditar_pedido_representacao,
    snapshot_pedido_representacao,
)
from apps.representacao.services.contrato_service import resolver_versao_vigente
from apps.representacao.services.numeracao import alocar_numero_representacao


class PedidoRepresentacaoError(ValueError):
    """Erro de regra de domínio em pedidos de representação comercial."""


def _ator_autenticado(usuario):
    return usuario if getattr(usuario, 'is_authenticated', False) else None


def _recalcular_total_pedido(pedido: PedidoRepresentacao) -> Decimal:
    total = Decimal('0.00')
    for item in pedido.itens.all():
        total += item.valor_total or Decimal('0.00')
    pedido.valor_total_estimado = total
    pedido.save(update_fields=['valor_total_estimado', 'atualizado_em'])
    return total


def _salvar_itens_pedido(
    pedido: PedidoRepresentacao,
    itens_payload: list[dict[str, Any]],
    *,
    usuario=None,
) -> list[dict[str, Any]]:
    """Substitui os itens do pedido validando cada linha; retorna overrides registrados."""
    pedido.itens.all().delete()
    overrides_registrados: list[dict[str, Any]] = []

    for idx, raw in enumerate(itens_payload, start=1):
        produto = raw.get('produto')
        produto_id = produto.pk if hasattr(produto, 'pk') else raw.get('produto_id')
        item = ItemPedidoRepresentacao(
            pedido=pedido,
            ordem=int(raw.get('ordem') or idx),
            produto_id=produto_id,
            codigo_item_representada=(raw.get('codigo_item_representada') or '').strip(),
            descricao=(raw.get('descricao') or '').strip(),
            ncm=(raw.get('ncm') or '').strip(),
            unidade=(raw.get('unidade') or 'UN').strip() or 'UN',
            quantidade=raw.get('quantidade'),
            valor_unitario=raw.get('valor_unitario'),
            desconto_percentual=raw.get('desconto_percentual')
            if raw.get('desconto_percentual') is not None
            else Decimal('0'),
            aliquota_comissao_override=raw.get('aliquota_comissao_override'),
            justificativa_override_comissao=(raw.get('justificativa_override_comissao') or '').strip(),
            observacoes=(raw.get('observacoes') or '').strip(),
        )
        try:
            item.full_clean()
        except DjangoValidationError as exc:
            raise PedidoRepresentacaoError('; '.join(exc.messages)) from exc
        item.save()

        if item.aliquota_comissao_override is not None:
            overrides_registrados.append(
                {
                    'item_id': item.pk,
                    'ordem': item.ordem,
                    'descricao': item.descricao,
                    'aliquota_comissao_override': str(item.aliquota_comissao_override),
                    'justificativa': item.justificativa_override_comissao,
                }
            )

    ator = _ator_autenticado(usuario)
    for ov in overrides_registrados:
        PedidoRepresentacaoHistorico.objects.create(
            pedido=pedido,
            tipo_evento=PedidoRepresentacaoHistorico.TipoEvento.OVERRIDE_COMISSAO,
            status_anterior=pedido.status,
            status_novo=pedido.status,
            descricao=(
                f'Override de comissão ({ov["aliquota_comissao_override"]}%) '
                f'definido no item #{ov["ordem"]} ({ov["descricao"][:80]}).'
            ),
            motivo=ov['justificativa'],
            dados_json=ov,
            ator=ator,
        )

    return overrides_registrados


@transaction.atomic
def criar_pedido_representacao(
    *,
    dados_pedido: dict[str, Any],
    itens_payload: list[dict[str, Any]] | None = None,
    usuario=None,
) -> PedidoRepresentacao:
    ator = _ator_autenticado(usuario)
    data_emissao: date = dados_pedido.get('data_emissao') or timezone.localdate()
    empresa = dados_pedido.get('empresa')
    empresa_id = empresa.pk if hasattr(empresa, 'pk') else dados_pedido.get('empresa_id')
    numero = (dados_pedido.get('numero') or '').strip()
    if not numero:
        numero = alocar_numero_representacao(
            SequenciaRepresentacao.Tipo.PEDIDO,
            data_referencia=data_emissao,
            empresa=empresa_id,
        )
    representada = dados_pedido.get('representada')
    representada_id = representada.pk if hasattr(representada, 'pk') else dados_pedido.get('representada_id')
    cliente = dados_pedido.get('cliente')
    cliente_id = cliente.pk if hasattr(cliente, 'pk') else dados_pedido.get('cliente_id')
    contrato_versao = dados_pedido.get('contrato_versao')
    contrato_versao_id = (
        contrato_versao.pk if hasattr(contrato_versao, 'pk') else dados_pedido.get('contrato_versao_id')
    )
    if contrato_versao_id is None and empresa_id and representada_id:
        versao_vigente = resolver_versao_vigente(
            empresa_id=empresa_id,
            representada_id=representada_id,
            data_referencia=data_emissao,
        )
        if versao_vigente is not None:
            contrato_versao_id = versao_vigente.pk

    vendedor = dados_pedido.get('vendedor')
    vendedor_id = vendedor.pk if hasattr(vendedor, 'pk') else dados_pedido.get('vendedor_id')
    colab = dados_pedido.get('colaborador_responsavel')
    colab_id = colab.pk if hasattr(colab, 'pk') else dados_pedido.get('colaborador_responsavel_id')

    pedido = PedidoRepresentacao(
        numero=numero,
        empresa_id=empresa_id,
        representada_id=representada_id,
        contrato_versao_id=contrato_versao_id,
        cliente_id=cliente_id,
        vendedor_id=vendedor_id,
        colaborador_responsavel_id=colab_id,
        numero_pedido_cliente=(dados_pedido.get('numero_pedido_cliente') or '').strip(),
        numero_pedido_representada=(dados_pedido.get('numero_pedido_representada') or '').strip(),
        data_emissao=data_emissao,
        previsao_faturamento=dados_pedido.get('previsao_faturamento'),
        condicao_pagamento_texto=(dados_pedido.get('condicao_pagamento_texto') or '').strip(),
        observacoes=(dados_pedido.get('observacoes') or '').strip(),
        status=PedidoRepresentacao.Status.RASCUNHO,
        criado_por=ator,
        atualizado_por=ator,
    )
    try:
        pedido.full_clean()
    except DjangoValidationError as exc:
        raise PedidoRepresentacaoError('; '.join(exc.messages)) from exc
    pedido.save()

    overrides: list[dict[str, Any]] = []
    if itens_payload:
        overrides = _salvar_itens_pedido(pedido, itens_payload, usuario=usuario)
    _recalcular_total_pedido(pedido)

    PedidoRepresentacaoHistorico.objects.create(
        pedido=pedido,
        tipo_evento=PedidoRepresentacaoHistorico.TipoEvento.CRIACAO,
        status_anterior='',
        status_novo=pedido.status,
        descricao=f'Pedido de representação {pedido.numero} criado.',
        dados_json={'total_itens': pedido.itens.count(), 'valor_total_estimado': str(pedido.valor_total_estimado)},
        ator=ator,
    )

    auditar_pedido_representacao(
        usuario=usuario,
        pedido=pedido,
        operacao=RegistroAuditoria.Operacao.CREATE,
        estado_anterior={},
        anexos={'_overrides_comissao': overrides} if overrides else None,
    )
    return pedido


@transaction.atomic
def atualizar_pedido_representacao(
    pedido: PedidoRepresentacao,
    *,
    dados_pedido: dict[str, Any],
    itens_payload: list[dict[str, Any]] | None = None,
    usuario=None,
) -> PedidoRepresentacao:
    pedido_locked = PedidoRepresentacao.objects.select_for_update().get(pk=pedido.pk)
    if not pedido_locked.pode_editar:
        raise PedidoRepresentacaoError(
            'Este pedido de representação não pode mais ser editado no status atual ou após início de faturamento.'
        )

    antes = snapshot_pedido_representacao(pedido_locked)
    ator = _ator_autenticado(usuario)

    campos_editaveis = (
        'contrato_versao',
        'cliente',
        'vendedor',
        'colaborador_responsavel',
        'numero_pedido_cliente',
        'numero_pedido_representada',
        'data_emissao',
        'previsao_faturamento',
        'condicao_pagamento_texto',
        'observacoes',
    )
    for campo in campos_editaveis:
        if campo in dados_pedido:
            val = dados_pedido[campo]
            if isinstance(val, str):
                val = val.strip()
            setattr(pedido_locked, campo, val)

    pedido_locked.atualizado_por = ator
    try:
        pedido_locked.full_clean()
    except DjangoValidationError as exc:
        raise PedidoRepresentacaoError('; '.join(exc.messages)) from exc
    pedido_locked.save()

    overrides: list[dict[str, Any]] = []
    if itens_payload is not None:
        overrides = _salvar_itens_pedido(pedido_locked, itens_payload, usuario=usuario)
    _recalcular_total_pedido(pedido_locked)

    PedidoRepresentacaoHistorico.objects.create(
        pedido=pedido_locked,
        tipo_evento=PedidoRepresentacaoHistorico.TipoEvento.EDICAO,
        status_anterior=pedido_locked.status,
        status_novo=pedido_locked.status,
        descricao=f'Pedido de representação {pedido_locked.numero} atualizado.',
        dados_json={'total_itens': pedido_locked.itens.count(), 'valor_total_estimado': str(pedido_locked.valor_total_estimado)},
        ator=ator,
    )

    auditar_pedido_representacao(
        usuario=usuario,
        pedido=pedido_locked,
        operacao=RegistroAuditoria.Operacao.UPDATE,
        estado_anterior=antes,
        anexos={'_overrides_comissao': overrides} if overrides else None,
        permitir_evento_sem_diff=bool(overrides or itens_payload is not None),
    )
    return pedido_locked


@transaction.atomic
def enviar_pedido_representacao(
    pedido: PedidoRepresentacao,
    *,
    observacao: str = '',
    usuario=None,
) -> PedidoRepresentacao:
    pedido_locked = PedidoRepresentacao.objects.select_for_update().get(pk=pedido.pk)
    if pedido_locked.status != PedidoRepresentacao.Status.RASCUNHO:
        raise PedidoRepresentacaoError('Somente pedidos em rascunho podem ser enviados à representada.')
    if not pedido_locked.itens.exists():
        raise PedidoRepresentacaoError('Adicione ao menos um item antes de enviar o pedido à representada.')

    antes = snapshot_pedido_representacao(pedido_locked)
    status_ant = pedido_locked.status
    ator = _ator_autenticado(usuario)

    pedido_locked.status = PedidoRepresentacao.Status.ENVIADO_REPRESENTADA
    pedido_locked.enviado_em = timezone.now()
    pedido_locked.atualizado_por = ator
    pedido_locked.save(update_fields=['status', 'enviado_em', 'atualizado_por', 'atualizado_em'])

    PedidoRepresentacaoHistorico.objects.create(
        pedido=pedido_locked,
        tipo_evento=PedidoRepresentacaoHistorico.TipoEvento.ENVIO_REPRESENTADA,
        status_anterior=status_ant,
        status_novo=pedido_locked.status,
        descricao='Pedido enviado à empresa representada.',
        motivo=(observacao or '').strip(),
        ator=ator,
    )
    auditar_pedido_representacao(
        usuario=usuario,
        pedido=pedido_locked,
        operacao=RegistroAuditoria.Operacao.UPDATE,
        estado_anterior=antes,
        acao='enviar_pedido_representacao',
    )
    return pedido_locked


@transaction.atomic
def confirmar_pedido_representacao(
    pedido: PedidoRepresentacao,
    *,
    numero_pedido_representada: str = '',
    observacao: str = '',
    usuario=None,
) -> PedidoRepresentacao:
    pedido_locked = PedidoRepresentacao.objects.select_for_update().get(pk=pedido.pk)
    if pedido_locked.status not in (
        PedidoRepresentacao.Status.RASCUNHO,
        PedidoRepresentacao.Status.ENVIADO_REPRESENTADA,
    ):
        raise PedidoRepresentacaoError(
            'Somente pedidos em rascunho ou enviados à representada podem ser confirmados.'
        )
    if not pedido_locked.itens.exists():
        raise PedidoRepresentacaoError('Adicione ao menos um item antes de confirmar o pedido.')

    antes = snapshot_pedido_representacao(pedido_locked)
    status_ant = pedido_locked.status
    ator = _ator_autenticado(usuario)

    update_fields = ['status', 'confirmado_em', 'atualizado_por', 'atualizado_em']
    if (numero_pedido_representada or '').strip():
        pedido_locked.numero_pedido_representada = numero_pedido_representada.strip()
        update_fields.append('numero_pedido_representada')
    pedido_locked.status = PedidoRepresentacao.Status.CONFIRMADO
    pedido_locked.confirmado_em = timezone.now()
    pedido_locked.atualizado_por = ator
    pedido_locked.save(update_fields=update_fields)

    PedidoRepresentacaoHistorico.objects.create(
        pedido=pedido_locked,
        tipo_evento=PedidoRepresentacaoHistorico.TipoEvento.CONFIRMACAO,
        status_anterior=status_ant,
        status_novo=pedido_locked.status,
        descricao='Pedido confirmado pela empresa representada.',
        motivo=(observacao or '').strip(),
        dados_json={'numero_pedido_representada': pedido_locked.numero_pedido_representada},
        ator=ator,
    )
    auditar_pedido_representacao(
        usuario=usuario,
        pedido=pedido_locked,
        operacao=RegistroAuditoria.Operacao.UPDATE,
        estado_anterior=antes,
        acao='confirmar_pedido_representacao',
    )
    return pedido_locked


@transaction.atomic
def cancelar_pedido_representacao(
    pedido: PedidoRepresentacao,
    *,
    motivo: str,
    usuario=None,
) -> PedidoRepresentacao:
    motivo_limpo = (motivo or '').strip()
    if not motivo_limpo:
        raise PedidoRepresentacaoError('Informe o motivo do cancelamento do pedido de representação.')

    pedido_locked = PedidoRepresentacao.objects.select_for_update().get(pk=pedido.pk)
    if pedido_locked.status in (
        PedidoRepresentacao.Status.PARCIALMENTE_FATURADO,
        PedidoRepresentacao.Status.FATURADO,
        PedidoRepresentacao.Status.ENCERRADO,
        PedidoRepresentacao.Status.CANCELADO,
    ) or (pedido_locked.valor_faturado_acumulado or Decimal('0')) > Decimal('0'):
        raise PedidoRepresentacaoError(
            'Não é possível cancelar um pedido já faturado, encerrado ou cancelado.'
        )

    antes = snapshot_pedido_representacao(pedido_locked)
    status_ant = pedido_locked.status
    ator = _ator_autenticado(usuario)

    pedido_locked.status = PedidoRepresentacao.Status.CANCELADO
    pedido_locked.motivo_cancelamento = motivo_limpo
    pedido_locked.cancelado_em = timezone.now()
    pedido_locked.atualizado_por = ator
    pedido_locked.save(
        update_fields=['status', 'motivo_cancelamento', 'cancelado_em', 'atualizado_por', 'atualizado_em']
    )

    PedidoRepresentacaoHistorico.objects.create(
        pedido=pedido_locked,
        tipo_evento=PedidoRepresentacaoHistorico.TipoEvento.CANCELAMENTO,
        status_anterior=status_ant,
        status_novo=pedido_locked.status,
        descricao='Pedido de representação cancelado.',
        motivo=motivo_limpo,
        ator=ator,
    )
    auditar_pedido_representacao(
        usuario=usuario,
        pedido=pedido_locked,
        operacao=RegistroAuditoria.Operacao.UPDATE,
        estado_anterior=antes,
        acao='cancelar_pedido_representacao',
    )
    return pedido_locked


@transaction.atomic
def encerrar_pedido_representacao(
    pedido: PedidoRepresentacao,
    *,
    motivo: str = '',
    usuario=None,
) -> PedidoRepresentacao:
    pedido_locked = PedidoRepresentacao.objects.select_for_update().get(pk=pedido.pk)
    if pedido_locked.status not in (
        PedidoRepresentacao.Status.CONFIRMADO,
        PedidoRepresentacao.Status.PARCIALMENTE_FATURADO,
        PedidoRepresentacao.Status.FATURADO,
    ):
        raise PedidoRepresentacaoError(
            'Somente pedidos confirmados ou faturados podem ser encerrados.'
        )

    antes = snapshot_pedido_representacao(pedido_locked)
    status_ant = pedido_locked.status
    ator = _ator_autenticado(usuario)

    pedido_locked.status = PedidoRepresentacao.Status.ENCERRADO
    pedido_locked.encerrado_em = timezone.now()
    pedido_locked.atualizado_por = ator
    pedido_locked.save(update_fields=['status', 'encerrado_em', 'atualizado_por', 'atualizado_em'])

    PedidoRepresentacaoHistorico.objects.create(
        pedido=pedido_locked,
        tipo_evento=PedidoRepresentacaoHistorico.TipoEvento.ENCERRAMENTO,
        status_anterior=status_ant,
        status_novo=pedido_locked.status,
        descricao='Pedido de representação encerrado.',
        motivo=(motivo or '').strip(),
        ator=ator,
    )
    auditar_pedido_representacao(
        usuario=usuario,
        pedido=pedido_locked,
        operacao=RegistroAuditoria.Operacao.UPDATE,
        estado_anterior=antes,
        acao='encerrar_pedido_representacao',
    )
    return pedido_locked
