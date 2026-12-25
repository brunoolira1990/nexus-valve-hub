"""API benchmark do Comercial.

Rotas (em ``apps/api_urls.py``):
- ``comercial/tabelas-preco`` (+ ``consultar-preco``) — módulo comercial
- ``comercial/itens-tabela-preco``
- ``comercial/vendas-triangulares`` (+ ``referenciar-nf``/``cancelar``)
- ``compras/alcadas`` / ``compras/aprovacoes`` (+ aprovar/rejeitar)
  — módulo compras
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.empresa_escopo import EmpresaEscopoMixin, resolver_empresa_ativa
from apps.produtos.models import Produto
from nexus_erp.pagination import NexusPageNumberPagination

from . import benchmark_services as services
from .benchmark_serializers import (
    AlcadaCompraSerializer,
    AprovacaoPedidoCompraSerializer,
    ItemTabelaPrecoSerializer,
    ItemVendaTriangularSerializer,
    TabelaPrecoSerializer,
    VendaTriangularSerializer,
)
from .models import PedidoCompra
from .models_benchmark import (
    AlcadaCompra,
    AprovacaoPedidoCompra,
    ItemTabelaPreco,
    ItemVendaTriangular,
    TabelaPreco,
    VendaTriangular,
)


class _Base(EmpresaEscopoMixin, viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    pagination_class = NexusPageNumberPagination


def _erro(exc: DjangoValidationError):
    return ValidationError(
        exc.message_dict if hasattr(exc, 'message_dict') else exc.messages
    )


class TabelaPrecoViewSet(_Base):
    rbac_modulo = 'comercial'
    queryset = TabelaPreco.objects.select_related('empresa').prefetch_related(
        'itens__produto', 'itens__familia',
    )
    serializer_class = TabelaPrecoSerializer

    @action(detail=False, methods=['get'], url_path='consultar-preco')
    def consultar_preco(self, request):
        """GET ?produto=<id>&quantidade=&data=AAAA-MM-DD (empresa do escopo)."""
        produto_id = request.query_params.get('produto')
        if not produto_id:
            raise ValidationError({'produto': 'Informe o produto.'})
        produto = Produto.objects.filter(pk=produto_id).first()
        if produto is None:
            raise ValidationError({'produto': 'Produto não encontrado.'})
        empresa = resolver_empresa_ativa(request, request.user)
        if empresa is None:
            raise ValidationError(
                {'empresa': 'Consulta de preço exige uma empresa (não consolidado).'}
            )
        try:
            quantidade = Decimal(request.query_params.get('quantidade') or '1')
        except InvalidOperation:
            raise ValidationError({'quantidade': 'Quantidade inválida.'})
        data_param = request.query_params.get('data')
        try:
            data = date.fromisoformat(data_param) if data_param else date.today()
        except ValueError:
            raise ValidationError({'data': 'Use AAAA-MM-DD.'})
        consulta = services.consultar_preco(
            empresa_id=empresa.pk, produto=produto, data=data,
            quantidade=quantidade,
        )
        if consulta is None:
            return Response(
                {'encontrado': False, 'produto_id': produto.pk,
                 'empresa_id': empresa.pk},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response({'encontrado': True, 'produto_id': produto.pk,
                         'empresa_id': empresa.pk, **consulta})


class ItemTabelaPrecoViewSet(_Base):
    rbac_modulo = 'comercial'
    empresa_campo = 'tabela__empresa'
    queryset = ItemTabelaPreco.objects.select_related(
        'tabela', 'produto', 'familia',
    )
    serializer_class = ItemTabelaPrecoSerializer


class VendaTriangularViewSet(_Base):
    rbac_modulo = 'comercial'
    queryset = VendaTriangular.objects.select_related(
        'empresa', 'fornecedor', 'cliente',
    ).prefetch_related('itens__produto')
    serializer_class = VendaTriangularSerializer

    @action(detail=True, methods=['post'], url_path='referenciar-nf')
    def referenciar_nf(self, request, pk=None):
        venda = self.get_object()
        data_nf = request.data.get('data')
        try:
            venda = services.referenciar_nf(
                venda,
                tipo=request.data.get('tipo') or '',
                numero=request.data.get('numero') or '',
                chave=request.data.get('chave') or '',
                data_nf=date.fromisoformat(data_nf) if data_nf else None,
            )
        except (DjangoValidationError, ValueError) as exc:
            raise _erro(exc) if isinstance(exc, DjangoValidationError) else ValidationError({'data': 'Use AAAA-MM-DD.'})
        return Response(self.get_serializer(venda).data)

    @action(detail=True, methods=['post'])
    def cancelar(self, request, pk=None):
        try:
            venda = services.cancelar_venda_triangular(self.get_object())
        except DjangoValidationError as exc:
            raise _erro(exc)
        return Response(self.get_serializer(venda).data)


class ItemVendaTriangularViewSet(_Base):
    rbac_modulo = 'comercial'
    empresa_campo = 'venda_triangular__empresa'
    queryset = ItemVendaTriangular.objects.select_related(
        'venda_triangular', 'produto',
    )
    serializer_class = ItemVendaTriangularSerializer


class AlcadaCompraViewSet(_Base):
    rbac_modulo = 'compras'
    queryset = AlcadaCompra.objects.select_related('empresa', 'aprovador')
    serializer_class = AlcadaCompraSerializer


class AprovacaoPedidoCompraViewSet(_Base):
    rbac_modulo = 'compras'
    queryset = AprovacaoPedidoCompra.objects.select_related(
        'empresa', 'pedido_compra', 'aprovador',
    ).prefetch_related('historico__usuario')
    serializer_class = AprovacaoPedidoCompraSerializer
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        qs = super().get_queryset()
        alcada_id = self.request.query_params.get('alcada')
        if alcada_id:
            qs = qs.filter(alcada_id=alcada_id)
        return qs

    def create(self, request, *args, **kwargs):
        """Solicita aprovação: {pedido_compra: id}. 200 se liberado sem alçada."""
        pedido_id = request.data.get('pedido_compra')
        pedido = PedidoCompra.objects.filter(pk=pedido_id).first()
        if pedido is None:
            raise ValidationError({'pedido_compra': 'Pedido não encontrado.'})
        # Escopo: pedido de empresa fora do acesso não aparece.
        if not self.aplicar_escopo_empresa(
            PedidoCompra.objects.filter(pk=pedido.pk)
        ).exists():
            raise ValidationError({'pedido_compra': 'Pedido fora do escopo.'})
        aprovacao = services.solicitar_aprovacao(
            pedido, solicitante=request.user,
        )
        if aprovacao is None:
            return Response({
                'exige_aprovacao': False, 'liberado': True,
                'pedido_compra_id': pedido.pk, 'valor': pedido.valor_total,
            })
        return Response(
            {'exige_aprovacao': True, 'liberado': False,
             **self.get_serializer(aprovacao).data},
            status=status.HTTP_201_CREATED,
        )

    def _decidir(self, request, aprovar):
        aprovacao = self.get_object()
        try:
            aprovacao = services.decidir_aprovacao(
                aprovacao, usuario=request.user, aprovar=aprovar,
                motivo=request.data.get('motivo') or '',
            )
        except DjangoValidationError as exc:
            raise _erro(exc)
        return Response(self.get_serializer(aprovacao).data)

    @action(detail=True, methods=['post'])
    def aprovar(self, request, pk=None):
        return self._decidir(request, aprovar=True)

    @action(detail=True, methods=['post'])
    def rejeitar(self, request, pk=None):
        return self._decidir(request, aprovar=False)
