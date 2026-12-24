"""APIs do estoque avancado (Onda 2, Modulo 7).

Escopo de empresa (M1) + modulo ``estoque-logistica`` (M2, o mesmo da
expedicao/canhoto) via ``EmpresaEscopoMixin`` em todas as ViewSets.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.empresa_escopo import EmpresaEscopoMixin, resolver_empresa_ativa
from nexus_erp.pagination import NexusPageNumberPagination

from .estoque_avancado import (
    aplicar_ajustes_inventario,
    concluir_inventario,
    expirar_reservas_vencidas,
    gerar_itens_inventario,
    montar_painel_estoque_avancado,
    registrar_movimentacao_manual,
)
from .estoque_avancado_serializers import (
    DepositoEstoqueSerializer,
    InventarioEstoqueSerializer,
    ItemInventarioEstoqueSerializer,
    LocalizacaoEstoqueSerializer,
    MovimentacaoEstoqueManualSerializer,
    ParametroEstoqueProdutoSerializer,
    ReservaEstoqueSerializer,
)
from .models import (
    DepositoEstoque,
    InventarioEstoque,
    ItemInventarioEstoque,
    LocalizacaoEstoque,
    MovimentacaoEstoqueManual,
    ParametroEstoqueProduto,
    ReservaEstoque,
    StatusInventarioEstoque,
    StatusReservaEstoque,
)


class _BaseEstoqueAvancadoViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    rbac_modulo = 'estoque-logistica'
    empresa_campo = 'empresa'
    permission_classes = [IsAuthenticated]
    pagination_class = NexusPageNumberPagination

    def _empresa_ativa_id(self):
        empresa = resolver_empresa_ativa(self.request, self.request.user)
        return empresa.id if empresa is not None else None

    def create(self, request, *args, **kwargs):
        # Empresa ativa do contexto (M1) entra sem o frontend precisar mandar.
        modelo = self.get_serializer_class().Meta.model
        campos = {f.name for f in modelo._meta.get_fields()}
        if 'empresa' in campos and not request.data.get('empresa'):
            dados = request.data.copy()
            empresa_id = self._empresa_ativa_id()
            if empresa_id:
                dados['empresa'] = empresa_id
                request._full_data = dados
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        extras = {}
        campos = {f.name for f in serializer.Meta.model._meta.get_fields()}
        if 'empresa' in campos and not serializer.validated_data.get('empresa'):
            empresa_id = self._empresa_ativa_id()
            if empresa_id:
                extras['empresa_id'] = empresa_id
        if 'criado_por' in campos:
            extras['criado_por'] = self.request.user
        serializer.save(**extras)


class PainelEstoqueAvancadoViewSet(EmpresaEscopoMixin, viewsets.ViewSet):
    """KPIs, curva ABC, giro/idade, alertas e saldos por deposito."""

    rbac_modulo = 'estoque-logistica'
    permission_classes = [IsAuthenticated]

    def list(self, request):
        expirar_reservas_vencidas()
        empresa = resolver_empresa_ativa(request, request.user)
        return Response(montar_painel_estoque_avancado(
            empresa_id=empresa.id if empresa is not None else None,
        ))


class DepositoEstoqueViewSet(_BaseEstoqueAvancadoViewSet):
    queryset = DepositoEstoque.objects.select_related('empresa').all()
    serializer_class = DepositoEstoqueSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        busca = (self.request.query_params.get('search') or '').strip()
        if busca:
            qs = qs.filter(Q(codigo__icontains=busca) | Q(nome__icontains=busca))
        return qs


class LocalizacaoEstoqueViewSet(_BaseEstoqueAvancadoViewSet):
    # Empresa vem do deposito: escopo pelo campo relacionado.
    empresa_campo = 'deposito__empresa'
    queryset = LocalizacaoEstoque.objects.select_related('deposito', 'deposito__empresa').all()
    serializer_class = LocalizacaoEstoqueSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        deposito = (self.request.query_params.get('deposito') or '').strip()
        if deposito.isdigit():
            qs = qs.filter(deposito_id=int(deposito))
        busca = (self.request.query_params.get('search') or '').strip()
        if busca:
            qs = qs.filter(Q(codigo__icontains=busca) | Q(descricao__icontains=busca))
        return qs

    def perform_create(self, serializer):
        serializer.save()


class ParametroEstoqueProdutoViewSet(_BaseEstoqueAvancadoViewSet):
    queryset = ParametroEstoqueProduto.objects.select_related(
        'empresa', 'produto', 'deposito_padrao', 'localizacao_padrao',
    ).all()
    serializer_class = ParametroEstoqueProdutoSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        produto = (self.request.query_params.get('produto') or '').strip()
        if produto.isdigit():
            qs = qs.filter(produto_id=int(produto))
        busca = (self.request.query_params.get('search') or '').strip()
        if busca:
            qs = qs.filter(
                Q(produto__codigo_completo__icontains=busca)
                | Q(produto__descricao__icontains=busca),
            )
        return qs


class ReservaEstoqueViewSet(_BaseEstoqueAvancadoViewSet):
    queryset = ReservaEstoque.objects.select_related(
        'empresa', 'produto', 'corrida', 'deposito', 'pedido_venda',
        'item_pedido_venda', 'cliente', 'criado_por',
    ).all()
    serializer_class = ReservaEstoqueSerializer

    def get_queryset(self):
        expirar_reservas_vencidas()
        qs = super().get_queryset()
        params = self.request.query_params
        status_filtro = (params.get('status') or '').strip().upper()
        if status_filtro in StatusReservaEstoque.values:
            qs = qs.filter(status=status_filtro)
        for chave, campo in (
            ('produto', 'produto_id'),
            ('pedido_venda', 'pedido_venda_id'),
            ('cliente', 'cliente_id'),
        ):
            valor = (params.get(chave) or '').strip()
            if valor.isdigit():
                qs = qs.filter(**{campo: int(valor)})
        busca = (params.get('search') or '').strip()
        if busca:
            qs = qs.filter(
                Q(produto__codigo_completo__icontains=busca)
                | Q(produto__descricao__icontains=busca)
                | Q(pedido_venda__numero__icontains=busca)
                | Q(cliente__razao_social__icontains=busca),
            )
        return qs

    def _encerrar(self, request, novo_status):
        reserva = self.get_object()
        if reserva.status != StatusReservaEstoque.ATIVA:
            return Response(
                {'detail': 'Somente reserva ativa pode ser encerrada.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        reserva.status = novo_status
        reserva.encerrado_em = timezone.now()
        reserva.save(update_fields=['status', 'encerrado_em', 'atualizado_em'])
        return Response(self.get_serializer(reserva).data)

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        return self._encerrar(request, StatusReservaEstoque.CANCELADA)

    @action(detail=True, methods=['post'], url_path='consumir')
    def consumir(self, request, pk=None):
        return self._encerrar(request, StatusReservaEstoque.CONSUMIDA)

    @action(detail=False, methods=['get'], url_path='resumo')
    def resumo(self, request):
        expirar_reservas_vencidas()
        qs = self.get_queryset()
        contagens = {valor: qs.filter(status=valor).count() for valor in StatusReservaEstoque.values}
        return Response({
            'ativas': contagens[StatusReservaEstoque.ATIVA],
            'consumidas': contagens[StatusReservaEstoque.CONSUMIDA],
            'canceladas': contagens[StatusReservaEstoque.CANCELADA],
            'expiradas': contagens[StatusReservaEstoque.EXPIRADA],
            'total': sum(contagens.values()),
        })


class InventarioEstoqueViewSet(_BaseEstoqueAvancadoViewSet):
    queryset = InventarioEstoque.objects.select_related(
        'empresa', 'deposito', 'criado_por',
    ).all()
    serializer_class = InventarioEstoqueSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        status_filtro = (self.request.query_params.get('status') or '').strip().upper()
        if status_filtro in StatusInventarioEstoque.values:
            qs = qs.filter(status=status_filtro)
        busca = (self.request.query_params.get('search') or '').strip()
        if busca:
            qs = qs.filter(Q(titulo__icontains=busca) | Q(responsavel__icontains=busca))
        return qs

    @action(detail=True, methods=['get'], url_path='itens')
    def itens(self, request, pk=None):
        inventario = self.get_object()
        itens = inventario.itens.select_related(
            'produto', 'corrida', 'localizacao', 'contado_por',
        ).all()
        busca = (request.query_params.get('search') or '').strip()
        if busca:
            itens = itens.filter(
                Q(produto__codigo_completo__icontains=busca)
                | Q(produto__descricao__icontains=busca)
                | Q(corrida__numero__icontains=busca),
            )
        divergentes = (request.query_params.get('divergentes') or '').strip().lower()
        serializer = ItemInventarioEstoqueSerializer(itens, many=True)
        dados = serializer.data
        if divergentes in {'1', 'true', 'sim'}:
            dados = [d for d in dados if d['divergencia'] not in (None, '0.000')]
        return Response(dados)

    @action(detail=True, methods=['post'], url_path='gerar-itens')
    def gerar_itens(self, request, pk=None):
        inventario = self.get_object()
        somente_com_saldo = request.data.get('somente_com_saldo', True)
        criados = gerar_itens_inventario(
            inventario, somente_com_saldo=bool(somente_com_saldo),
        )
        inventario.refresh_from_db()
        return Response({
            'itens_criados': criados,
            'inventario': self.get_serializer(inventario).data,
        })

    @action(detail=True, methods=['post'], url_path='contar')
    def contar(self, request, pk=None):
        """Registra contagem de um item (ou cria item avulso produto+corrida)."""
        inventario = self.get_object()
        if inventario.status in (
            StatusInventarioEstoque.CONCLUIDO, StatusInventarioEstoque.CANCELADO,
        ):
            return Response(
                {'detail': 'Inventario encerrado nao recebe contagem.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            quantidade = Decimal(str(request.data.get('quantidade_contada')))
        except (InvalidOperation, TypeError, ValueError):
            return Response(
                {'quantidade_contada': 'Informe a quantidade contada.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if quantidade < 0:
            return Response(
                {'quantidade_contada': 'Quantidade contada nao pode ser negativa.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        item_id = request.data.get('item_id')
        if item_id:
            item = inventario.itens.filter(pk=item_id).first()
            if item is None:
                return Response(
                    {'item_id': 'Item nao pertence a este inventario.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            produto_id = request.data.get('produto')
            corrida_id = request.data.get('corrida')
            if not produto_id:
                return Response(
                    {'produto': 'Informe item_id ou produto.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            from .models import EstoqueCorrida

            saldo = Decimal('0')
            if corrida_id:
                linha = EstoqueCorrida.objects.filter(
                    produto_id=produto_id, corrida_id=corrida_id,
                ).first()
                saldo = linha.saldo if linha else Decimal('0')
            item, _ = ItemInventarioEstoque.objects.get_or_create(
                inventario=inventario, produto_id=produto_id,
                corrida_id=corrida_id or None,
                defaults={'saldo_sistema': saldo},
            )
        item.quantidade_contada = quantidade
        if request.data.get('observacao') is not None:
            item.observacao = str(request.data.get('observacao') or '')[:255]
        if request.data.get('localizacao'):
            item.localizacao_id = request.data.get('localizacao')
        item.contado_em = timezone.now()
        item.contado_por = request.user
        item.save()
        if inventario.status == StatusInventarioEstoque.ABERTO:
            inventario.status = StatusInventarioEstoque.EM_CONTAGEM
            inventario.save(update_fields=['status', 'atualizado_em'])
        return Response(ItemInventarioEstoqueSerializer(item).data)

    @action(detail=True, methods=['post'], url_path='concluir')
    def concluir(self, request, pk=None):
        inventario = concluir_inventario(self.get_object())
        return Response(self.get_serializer(inventario).data)

    @action(detail=True, methods=['post'], url_path='aplicar-ajustes')
    def aplicar_ajustes(self, request, pk=None):
        movimentacoes = aplicar_ajustes_inventario(
            self.get_object(), usuario=request.user,
        )
        return Response({
            'ajustes_aplicados': len(movimentacoes),
            'movimentacoes': MovimentacaoEstoqueManualSerializer(
                movimentacoes, many=True,
            ).data,
        })

    @action(detail=False, methods=['get'], url_path='resumo')
    def resumo(self, request):
        qs = self.get_queryset()
        contagens = {
            valor: qs.filter(status=valor).count()
            for valor in StatusInventarioEstoque.values
        }
        return Response({
            'abertos': contagens[StatusInventarioEstoque.ABERTO],
            'em_contagem': contagens[StatusInventarioEstoque.EM_CONTAGEM],
            'concluidos': contagens[StatusInventarioEstoque.CONCLUIDO],
            'cancelados': contagens[StatusInventarioEstoque.CANCELADO],
            'total': sum(contagens.values()),
        })


class MovimentacaoEstoqueManualViewSet(_BaseEstoqueAvancadoViewSet):
    queryset = MovimentacaoEstoqueManual.objects.select_related(
        'empresa', 'produto', 'corrida', 'deposito', 'localizacao',
        'inventario', 'criado_por',
    ).all()
    serializer_class = MovimentacaoEstoqueManualSerializer
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        qs = super().get_queryset()
        produto = (self.request.query_params.get('produto') or '').strip()
        if produto.isdigit():
            qs = qs.filter(produto_id=int(produto))
        busca = (self.request.query_params.get('search') or '').strip()
        if busca:
            qs = qs.filter(
                Q(produto__codigo_completo__icontains=busca)
                | Q(produto__descricao__icontains=busca)
                | Q(motivo__icontains=busca),
            )
        return qs

    def create(self, request, *args, **kwargs):
        dados = request.data
        try:
            quantidade = Decimal(str(dados.get('quantidade') or '0'))
        except (InvalidOperation, TypeError, ValueError):
            return Response(
                {'quantidade': 'Quantidade invalida.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not dados.get('produto'):
            return Response(
                {'produto': 'Informe o produto.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        movimentacao = registrar_movimentacao_manual(
            produto_id=int(dados['produto']),
            corrida_id=int(dados['corrida']) if dados.get('corrida') else None,
            tipo=str(dados.get('tipo') or ''),
            quantidade=quantidade,
            motivo=str(dados.get('motivo') or '')[:255],
            empresa_id=int(dados['empresa']) if dados.get('empresa') else self._empresa_ativa_id(),
            deposito_id=int(dados['deposito']) if dados.get('deposito') else None,
            localizacao_id=int(dados['localizacao']) if dados.get('localizacao') else None,
            usuario=request.user,
        )
        return Response(
            self.get_serializer(movimentacao).data,
            status=status.HTTP_201_CREATED,
        )
