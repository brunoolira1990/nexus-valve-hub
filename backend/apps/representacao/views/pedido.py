"""ViewSet de Pedidos de Representação Comercial (CRUD, ciclo de vida, PDF e timeline)."""

from __future__ import annotations

from django.db.models import Count, Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.response import Response

from apps.core.document_numbering import filtrar_queryset_por_numeros_documento
from apps.core.empresa_escopo import EmpresaEscopoMixin, tem_contexto_empresa
from apps.relatorios.http import pdf_http_response
from apps.relatorios.renderers import PdfBytesRenderer
from apps.representacao.models import PedidoRepresentacao
from apps.representacao.permissions import PodeOperarPedidosRepresentacao
from apps.representacao.serializers import (
    CancelarPedidoSerializer,
    ConfirmarPedidoSerializer,
    EncerrarPedidoSerializer,
    EnviarPedidoSerializer,
    PedidoRepresentacaoDetailSerializer,
    PedidoRepresentacaoHistoricoSerializer,
    PedidoRepresentacaoListSerializer,
    PedidoRepresentacaoWriteSerializer,
)
from apps.representacao.services.pedido_service import (
    PedidoRepresentacaoError,
    atualizar_pedido_representacao,
    cancelar_pedido_representacao,
    confirmar_pedido_representacao,
    criar_pedido_representacao,
    encerrar_pedido_representacao,
    enviar_pedido_representacao,
)
from apps.representacao.services.relatorios_service import gerar_pdf_espelho_pedido_representacao
from nexus_erp.list_mixins import AutocompleteOrPaginationMixin, aplicar_ordering
from nexus_erp.pagination import NexusPageNumberPagination
from nexus_erp.view_mixins import FriendlyDestroyMixin

ORDERING_PEDIDO = {
    'numero': 'numero',
    'data_emissao': 'data_emissao',
    'previsao_faturamento': 'previsao_faturamento',
    'valor_total_estimado': 'valor_total_estimado',
    'status': 'status',
    'representada': 'representada__razao_social',
    'cliente': 'cliente__razao_social',
}


def _erro_pedido(exc: Exception) -> Response:
    msg = str(exc)
    return Response({'detail': msg, 'mensagem': msg}, status=status.HTTP_400_BAD_REQUEST)


class PedidoRepresentacaoViewSet(
    EmpresaEscopoMixin, AutocompleteOrPaginationMixin, FriendlyDestroyMixin, viewsets.ModelViewSet
):
    rbac_modulo = 'representacao'
    empresa_campo = 'empresa'
    permission_classes = [PodeOperarPedidosRepresentacao]
    pagination_class = NexusPageNumberPagination
    destroy_entity_label = 'pedido de representação'

    def get_serializer_class(self):
        if self.action in ('create', 'update', 'partial_update'):
            return PedidoRepresentacaoWriteSerializer
        if self.action == 'retrieve':
            return PedidoRepresentacaoDetailSerializer
        return PedidoRepresentacaoListSerializer

    def get_queryset(self):
        qs = (
            PedidoRepresentacao.objects.select_related(
                'empresa',
                'representada',
                'contrato_versao',
                'contrato_versao__contrato',
                'contrato_versao__contrato__representada',
                'cliente',
                'vendedor',
                'colaborador_responsavel',
            )
            .annotate(total_itens=Count('itens', distinct=True))
        )
        if self.action in ('retrieve', 'pdf'):
            qs = qs.prefetch_related('itens', 'itens__produto')

        params = self.request.query_params
        search = (params.get('search') or '').strip()
        if search:
            qs = filtrar_queryset_por_numeros_documento(
                qs,
                search,
                'numero',
                'numero_pedido_cliente',
                'numero_pedido_representada',
                q_extra=(
                    Q(representada__razao_social__icontains=search)
                    | Q(cliente__razao_social__icontains=search)
                ),
            )
        rep_id = (params.get('representada') or '').strip()
        if rep_id.isdigit():
            qs = qs.filter(representada_id=int(rep_id))
        cli_id = (params.get('cliente') or '').strip()
        if cli_id.isdigit():
            qs = qs.filter(cliente_id=int(cli_id))
        # Escopo multiempresa (header X-Empresa-Id / ?empresa= / todas) + RBAC.
        qs = self.aplicar_escopo_empresa(qs)
        st = (params.get('status') or '').strip().upper()
        if st:
            qs = qs.filter(status=st)

        return aplicar_ordering(qs, params.get('ordering'), ORDERING_PEDIDO, '-data_emissao')

    def create(self, request, *args, **kwargs):
        serializer = PedidoRepresentacaoWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        vd = dict(serializer.validated_data)
        if not vd.get('empresa') and tem_contexto_empresa(request):
            # Sem empresa no payload: nasce na empresa ativa do contexto
            # (header X-Empresa-Id / ?empresa=); consolidado nao define empresa.
            ativa = self.empresa_ativa_da_requisicao()
            if ativa is not None:
                vd['empresa'] = ativa
        itens_payload = vd.pop('itens', [])
        try:
            pedido = criar_pedido_representacao(
                dados_pedido=vd,
                itens_payload=itens_payload,
                usuario=request.user,
            )
        except PedidoRepresentacaoError as exc:
            return _erro_pedido(exc)
        # Reload sem escopo: a empresa do payload pode diferir do header.
        pedido = (
            PedidoRepresentacao.objects.select_related(
                'empresa', 'representada', 'contrato_versao', 'cliente',
                'vendedor', 'colaborador_responsavel',
            )
            .prefetch_related('itens', 'itens__produto')
            .get(pk=pedido.pk)
        )
        return Response(
            PedidoRepresentacaoDetailSerializer(pedido, context={'request': request}).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = PedidoRepresentacaoWriteSerializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        vd = dict(serializer.validated_data)
        itens_payload = vd.pop('itens', None)
        try:
            pedido = atualizar_pedido_representacao(
                instance,
                dados_pedido=vd,
                itens_payload=itens_payload,
                usuario=request.user,
            )
        except PedidoRepresentacaoError as exc:
            return _erro_pedido(exc)
        pedido = self.get_queryset().prefetch_related('itens', 'itens__produto').get(pk=pedido.pk)
        return Response(
            PedidoRepresentacaoDetailSerializer(pedido, context={'request': request}).data,
            status=status.HTTP_200_OK,
        )

    def perform_destroy(self, instance):
        if instance.status != PedidoRepresentacao.Status.RASCUNHO:
            raise DRFValidationError('Somente pedidos de representação em rascunho podem ser excluídos.')
        super().perform_destroy(instance)

    @action(detail=True, methods=['post'], url_path='enviar')
    def enviar(self, request, pk=None):
        pedido = self.get_object()
        ser = EnviarPedidoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = enviar_pedido_representacao(
                pedido,
                observacao=ser.validated_data.get('observacao', ''),
                usuario=request.user,
            )
        except PedidoRepresentacaoError as exc:
            return _erro_pedido(exc)
        atualizado = self.get_queryset().prefetch_related('itens', 'itens__produto').get(pk=atualizado.pk)
        return Response(PedidoRepresentacaoDetailSerializer(atualizado, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='confirmar')
    def confirmar(self, request, pk=None):
        pedido = self.get_object()
        ser = ConfirmarPedidoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = confirmar_pedido_representacao(
                pedido,
                numero_pedido_representada=ser.validated_data.get('numero_pedido_representada', ''),
                observacao=ser.validated_data.get('observacao', ''),
                usuario=request.user,
            )
        except PedidoRepresentacaoError as exc:
            return _erro_pedido(exc)
        atualizado = self.get_queryset().prefetch_related('itens', 'itens__produto').get(pk=atualizado.pk)
        return Response(PedidoRepresentacaoDetailSerializer(atualizado, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        pedido = self.get_object()
        ser = CancelarPedidoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = cancelar_pedido_representacao(
                pedido,
                motivo=ser.validated_data['motivo'],
                usuario=request.user,
            )
        except PedidoRepresentacaoError as exc:
            return _erro_pedido(exc)
        atualizado = self.get_queryset().prefetch_related('itens', 'itens__produto').get(pk=atualizado.pk)
        return Response(PedidoRepresentacaoDetailSerializer(atualizado, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='encerrar')
    def encerrar(self, request, pk=None):
        pedido = self.get_object()
        ser = EncerrarPedidoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            atualizado = encerrar_pedido_representacao(
                pedido,
                motivo=ser.validated_data.get('motivo', ''),
                usuario=request.user,
            )
        except PedidoRepresentacaoError as exc:
            return _erro_pedido(exc)
        atualizado = self.get_queryset().prefetch_related('itens', 'itens__produto').get(pk=atualizado.pk)
        return Response(PedidoRepresentacaoDetailSerializer(atualizado, context={'request': request}).data)

    @action(detail=True, methods=['get'], url_path='timeline')
    def timeline(self, request, pk=None):
        pedido = self.get_object()
        eventos = pedido.historico.select_related('ator').all()
        return Response(PedidoRepresentacaoHistoricoSerializer(eventos, many=True).data)

    @action(detail=True, methods=['get'], url_path='pdf', renderer_classes=[PdfBytesRenderer])
    def pdf(self, request, pk=None):
        pedido = self.get_object()
        content = gerar_pdf_espelho_pedido_representacao(pedido)
        return pdf_http_response(content, filename=f'pedido-representacao-{pedido.numero}.pdf')
