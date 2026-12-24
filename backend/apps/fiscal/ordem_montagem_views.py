"""APIs da Ordem de Montagem (Onda 2, Modulo 9).

Escopo de empresa (M1) + modulo ``estoque-logistica`` (M2, o mesmo do
estoque avancado/expedicao) via ``EmpresaEscopoMixin``.
"""

from __future__ import annotations

from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.empresa_escopo import EmpresaEscopoMixin, resolver_empresa_ativa
from nexus_erp.pagination import NexusPageNumberPagination

from .models import OrdemMontagem, StatusOrdemMontagem
from .ordem_montagem import (
    analise_componentes,
    apontar_montagem,
    cancelar_ordem,
    concluir_montagem,
    criar_ordem_de_item_pedido,
    criar_ordem_montagem,
    iniciar_montagem,
    montar_painel_montagem,
    rastreabilidade_ordem,
    reservar_componentes,
)
from .ordem_montagem_serializers import OrdemMontagemSerializer


class OrdemMontagemViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    rbac_modulo = 'estoque-logistica'
    empresa_campo = 'empresa'
    permission_classes = [IsAuthenticated]
    pagination_class = NexusPageNumberPagination
    serializer_class = OrdemMontagemSerializer
    queryset = OrdemMontagem.objects.select_related(
        'empresa', 'produto_final', 'composicao', 'pedido_venda',
        'item_pedido_venda', 'cliente', 'deposito', 'localizacao',
        'corrida_produto_montado', 'criado_por',
    ).prefetch_related(
        'componentes__componente_produto', 'componentes__reserva',
        'apontamentos__registrado_por',
    ).all()

    def _empresa_ativa_id(self):
        empresa = resolver_empresa_ativa(self.request, self.request.user)
        return empresa.id if empresa is not None else None

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        status_filtro = (params.get('status') or '').strip().upper()
        if status_filtro in StatusOrdemMontagem.values:
            qs = qs.filter(status=status_filtro)
        for chave, campo in (
            ('produto_final', 'produto_final_id'),
            ('pedido_venda', 'pedido_venda_id'),
            ('cliente', 'cliente_id'),
        ):
            valor = (params.get(chave) or '').strip()
            if valor.isdigit():
                qs = qs.filter(**{campo: int(valor)})
        if (params.get('atrasadas') or '').strip() in ('1', 'true'):
            qs = qs.filter(
                status__in=[StatusOrdemMontagem.ABERTA, StatusOrdemMontagem.EM_MONTAGEM],
                data_prevista__lt=timezone.localdate(),
            )
        busca = (params.get('search') or '').strip()
        if busca:
            qs = qs.filter(
                Q(numero__icontains=busca)
                | Q(produto_final__codigo_completo__icontains=busca)
                | Q(produto_final__descricao__icontains=busca)
                | Q(pedido_venda__numero__icontains=busca)
                | Q(cliente__razao_social__icontains=busca)
                | Q(responsavel__icontains=busca),
            )
        return qs

    def create(self, request, *args, **kwargs):
        dados = request.data
        ordem = criar_ordem_montagem(
            produto_final_id=dados.get('produto_final'),
            quantidade_planejada=dados.get('quantidade_planejada'),
            empresa_id=dados.get('empresa') or self._empresa_ativa_id(),
            composicao_id=dados.get('composicao'),
            componentes_manuais=dados.get('componentes') or None,
            pedido_venda_id=dados.get('pedido_venda'),
            item_pedido_venda_id=dados.get('item_pedido_venda'),
            cliente_id=dados.get('cliente'),
            deposito_id=dados.get('deposito'),
            localizacao_id=dados.get('localizacao'),
            responsavel=dados.get('responsavel') or '',
            data_prevista=dados.get('data_prevista') or None,
            observacao=dados.get('observacao') or '',
            usuario=request.user,
        )
        ordem = self.get_queryset().get(pk=ordem.pk)
        return Response(
            self.get_serializer(ordem).data, status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        # Edicao cadastral simples; fluxo (status/custos) e por acao.
        ordem = self.get_object()
        if ordem.status in (StatusOrdemMontagem.CONCLUIDA, StatusOrdemMontagem.CANCELADA):
            return Response(
                {'detail': 'Ordem encerrada nao pode ser editada.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        permitidos = ('responsavel', 'data_prevista', 'observacao', 'deposito', 'localizacao')
        dados = {chave: request.data[chave] for chave in permitidos if chave in request.data}
        serializer = self.get_serializer(ordem, data=dados, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        return Response(
            {'detail': 'Ordem de montagem nao e excluida; cancele a ordem.'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    @action(detail=False, methods=['get'], url_path='painel')
    def painel(self, request):
        empresa = resolver_empresa_ativa(request, request.user)
        return Response(montar_painel_montagem(
            empresa_id=empresa.id if empresa is not None else None,
        ))

    @action(detail=False, methods=['post'], url_path='criar-de-pedido')
    def criar_de_pedido(self, request):
        dados = request.data
        ordem = criar_ordem_de_item_pedido(
            item_pedido_venda_id=dados.get('item_pedido_venda'),
            quantidade=dados.get('quantidade'),
            empresa_id=dados.get('empresa') or self._empresa_ativa_id(),
            deposito_id=dados.get('deposito'),
            responsavel=dados.get('responsavel') or '',
            data_prevista=dados.get('data_prevista') or None,
            usuario=request.user,
        )
        ordem = self.get_queryset().get(pk=ordem.pk)
        return Response(
            self.get_serializer(ordem).data, status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['get'], url_path='analise-componentes')
    def analise(self, request, pk=None):
        ordem = self.get_object()
        return Response({
            'ordem_id': ordem.id,
            'numero': ordem.numero,
            'componentes': analise_componentes(ordem),
        })

    @action(detail=True, methods=['get'], url_path='rastreabilidade')
    def rastreabilidade(self, request, pk=None):
        return Response(rastreabilidade_ordem(self.get_object()))

    @action(detail=True, methods=['post'], url_path='reservar')
    def reservar(self, request, pk=None):
        ordem = reservar_componentes(self.get_object(), usuario=request.user)
        ordem = self.get_queryset().get(pk=ordem.pk)
        return Response(self.get_serializer(ordem).data)

    @action(detail=True, methods=['post'], url_path='iniciar')
    def iniciar(self, request, pk=None):
        ordem = iniciar_montagem(
            self.get_object(),
            responsavel=request.data.get('responsavel') or '',
            usuario=request.user,
        )
        ordem = self.get_queryset().get(pk=ordem.pk)
        return Response(self.get_serializer(ordem).data)

    @action(detail=True, methods=['post'], url_path='apontar')
    def apontar(self, request, pk=None):
        ordem = self.get_object()
        apontar_montagem(
            ordem,
            responsavel=request.data.get('responsavel') or '',
            observacao=request.data.get('observacao') or '',
            quantidade_produzida=request.data.get('quantidade_produzida'),
            usuario=request.user,
        )
        ordem = self.get_queryset().get(pk=ordem.pk)
        return Response(self.get_serializer(ordem).data)

    @action(detail=True, methods=['post'], url_path='concluir')
    def concluir(self, request, pk=None):
        ordem = concluir_montagem(
            self.get_object(),
            quantidade_produzida=request.data.get('quantidade_produzida'),
            custo_mao_obra=request.data.get('custo_mao_obra'),
            custo_outros=request.data.get('custo_outros'),
            responsavel=request.data.get('responsavel') or '',
            observacao=request.data.get('observacao') or '',
            usuario=request.user,
        )
        ordem = self.get_queryset().get(pk=ordem.pk)
        return Response(self.get_serializer(ordem).data)

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        ordem = cancelar_ordem(
            self.get_object(),
            motivo=request.data.get('motivo') or '',
            usuario=request.user,
        )
        ordem = self.get_queryset().get(pk=ordem.pk)
        return Response(self.get_serializer(ordem).data)
