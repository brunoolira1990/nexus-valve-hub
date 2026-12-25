"""API de ordem de corte: ``ordens-corte`` (módulo estoque-logistica)."""

from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.empresa_escopo import EmpresaEscopoMixin
from nexus_erp.pagination import NexusPageNumberPagination

from . import ordem_corte_services as services
from .models_ordem_corte import ItemOrdemCorte, OrdemCorte
from .ordem_corte_serializers import (
    ItemOrdemCorteSerializer,
    OrdemCorteSerializer,
)


class _Base(EmpresaEscopoMixin, viewsets.ModelViewSet):
    rbac_modulo = 'estoque-logistica'
    permission_classes = [IsAuthenticated]
    pagination_class = NexusPageNumberPagination


class OrdemCorteViewSet(_Base):
    queryset = OrdemCorte.objects.select_related(
        'empresa', 'produto', 'pedido_venda',
    ).prefetch_related('itens')
    serializer_class = OrdemCorteSerializer

    def perform_create(self, serializer):
        serializer.save(criado_por=self.request.user)

    def perform_update(self, serializer):
        if serializer.instance.status in (
            OrdemCorte.Status.CONCLUIDA, OrdemCorte.Status.CANCELADA,
        ):
            raise ValidationError(
                'Ordem concluída/cancelada não pode ser editada.'
            )
        serializer.save()

    def perform_destroy(self, instance):
        if instance.status in (
            OrdemCorte.Status.CONCLUIDA, OrdemCorte.Status.CANCELADA,
        ):
            raise ValidationError(
                'Ordem concluída/cancelada não pode ser excluída.'
            )
        instance.delete()

    def _transicionar(self, request, novo_status):
        try:
            ordem = services.transicionar(
                self.get_object(), novo_status=novo_status,
                usuario=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, 'message_dict')
                else exc.messages
            )
        return Response(self.get_serializer(ordem).data)

    @action(detail=True, methods=['post'], url_path='iniciar-corte')
    def iniciar_corte(self, request, pk=None):
        return self._transicionar(request, OrdemCorte.Status.EM_CORTE)

    @action(detail=True, methods=['post'])
    def concluir(self, request, pk=None):
        return self._transicionar(request, OrdemCorte.Status.CONCLUIDA)

    @action(detail=True, methods=['post'])
    def cancelar(self, request, pk=None):
        return self._transicionar(request, OrdemCorte.Status.CANCELADA)


class ItemOrdemCorteViewSet(_Base):
    empresa_campo = 'ordem__empresa'
    queryset = ItemOrdemCorte.objects.select_related('ordem')
    serializer_class = ItemOrdemCorteSerializer

    def _garantir_ordem_aberta(self, ordem):
        if ordem.status in (
            OrdemCorte.Status.CONCLUIDA, OrdemCorte.Status.CANCELADA,
        ):
            raise ValidationError(
                'Ordem concluída/cancelada não aceita alteração de itens.'
            )

    def perform_create(self, serializer):
        self._garantir_ordem_aberta(serializer.validated_data['ordem'])
        serializer.save()

    def perform_update(self, serializer):
        self._garantir_ordem_aberta(serializer.instance.ordem)
        serializer.save()

    def perform_destroy(self, instance):
        self._garantir_ordem_aberta(instance.ordem)
        instance.delete()
