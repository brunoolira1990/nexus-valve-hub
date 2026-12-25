"""Troca de empresa direto no documento (proposta/pedido de venda/compra).

Pedido do Bruno (2026-12-25): com outro CNPJ alem da Vex, trocar a empresa
do documento sem refazer. Regras:
- so para empresa que o usuario acessa (RBAC por empresa);
- travado depois de faturado/NF-e emitida (venda) ou recebido (compra);
- historico registrado na auditoria central (acao TROCA_EMPRESA);
- impostos/condicoes recalculados pelo fluxo normal do serializer
  (UF de origem/cenario fiscal da proposta, recalculo de totais).
"""
from __future__ import annotations

from rest_framework import serializers

from apps.auditoria.servico import registrar_auditoria
from apps.core.empresa_escopo import empresas_acessiveis


def _validar_destino(request, nova_empresa, campo_erro: str) -> None:
    user = getattr(request, 'user', None) if request is not None else None
    if user is None or not getattr(user, 'is_authenticated', False):
        return
    if nova_empresa.pk not in {e.pk for e in empresas_acessiveis(user)}:
        raise serializers.ValidationError(
            {campo_erro: 'Voce nao tem acesso a empresa selecionada.'}
        )


def _faturado(pedido_venda) -> bool:
    return pedido_venda.faturamentos.exclude(status='CANCELADO').exists()


def validar_troca_empresa_proposta(serializer, attrs) -> None:
    instance = serializer.instance
    nova = attrs.get('empresa_emitente')
    if not instance or nova is None or nova.pk == instance.empresa_emitente_id:
        return
    _validar_destino(serializer.context.get('request'), nova, 'empresa_emitente_id')
    if any(_faturado(p) for p in instance.pedidos_gerados.all()):
        raise serializers.ValidationError(
            {'empresa_emitente_id': 'Proposta ja gerou pedido faturado/NF-e: empresa nao pode ser trocada.'}
        )


def validar_troca_empresa_pedido_venda(serializer, attrs) -> None:
    instance = serializer.instance
    nova = attrs.get('empresa_emitente')
    if not instance or nova is None or nova.pk == instance.empresa_emitente_id:
        return
    _validar_destino(serializer.context.get('request'), nova, 'empresa_emitente_id')
    if _faturado(instance):
        raise serializers.ValidationError(
            {'empresa_emitente_id': 'Pedido ja faturado/NF-e emitida: empresa nao pode ser trocada.'}
        )


def validar_troca_empresa_pedido_compra(serializer, attrs) -> None:
    instance = serializer.instance
    nova = attrs.get('empresa')
    if not instance or nova is None or nova.pk == instance.empresa_id:
        return
    _validar_destino(serializer.context.get('request'), nova, 'empresa_id')
    from apps.comercial.models import PedidoCompra

    if instance.itens.filter(quantidade_recebida__gt=0).exists():
        raise serializers.ValidationError(
            {'empresa_id': 'Pedido de compra ja recebido: empresa nao pode ser trocada.'}
        )
    if PedidoCompra.objects.filter(empresa=nova, numero=instance.numero).exclude(pk=instance.pk).exists():
        raise serializers.ValidationError(
            {'empresa_id': 'Ja existe pedido de compra com este numero na empresa selecionada.'}
        )


def registrar_troca_empresa(*, usuario, documento, campo: str, empresa_anterior_id) -> None:
    """Historico da troca na auditoria central (se houve troca de fato)."""
    nova_id = getattr(documento, f'{campo}_id', None)
    if not empresa_anterior_id or not nova_id or empresa_anterior_id == nova_id:
        return
    registrar_auditoria(
        usuario=usuario,
        app_label=documento._meta.app_label,
        model_name=documento._meta.model_name,
        object_id=documento.pk,
        operacao='UPDATE',
        estado_anterior={f'{campo}_id': empresa_anterior_id},
        estado_posterior={f'{campo}_id': nova_id},
        allowlist=frozenset({f'{campo}_id'}),
        mascarados=frozenset(),
        acao='TROCA_EMPRESA',
        empresa_id=nova_id,
    )
