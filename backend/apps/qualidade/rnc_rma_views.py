"""APIs do RNC/RMA (Onda 2, Modulo 10).

Escopo de empresa (M1) + modulo ``qualidade`` (M2, o mesmo dos
certificados CQ/CF) via ``EmpresaEscopoMixin``.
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

from .models import (
    AcaoCorretiva,
    AutorizacaoDevolucao,
    RegistroNaoConformidade,
    StatusAcaoCorretiva,
    StatusRma,
    StatusRnc,
)
from .rnc_rma import (
    cancelar_acao,
    cancelar_rma,
    cancelar_rnc,
    concluir_acao,
    concluir_retrabalho_rma,
    concluir_rma,
    concluir_rnc,
    criar_acao,
    criar_rma,
    criar_rnc,
    inspecionar_item_rma,
    montar_painel_rnc_rma,
    receber_item_rma,
    registrar_compensacao_rma,
    registrar_ressarcimento_rma,
    transicionar_rnc,
    verificar_eficacia,
)
from .rnc_rma_serializers import (
    AcaoCorretivaSerializer,
    AutorizacaoDevolucaoSerializer,
    RegistroNaoConformidadeSerializer,
)


class _BaseQualidadeViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    rbac_modulo = 'qualidade'
    empresa_campo = 'empresa'
    permission_classes = [IsAuthenticated]
    pagination_class = NexusPageNumberPagination

    def _empresa_ativa_id(self):
        empresa = resolver_empresa_ativa(self.request, self.request.user)
        return empresa.id if empresa is not None else None

    def _recarregar(self, obj):
        return self.get_queryset().get(pk=obj.pk)


class RegistroNaoConformidadeViewSet(_BaseQualidadeViewSet):
    serializer_class = RegistroNaoConformidadeSerializer
    queryset = RegistroNaoConformidade.objects.select_related(
        'empresa', 'produto', 'cliente', 'fornecedor', 'pedido_venda',
        'item_pedido_venda', 'nfe_saida', 'nfe_entrada', 'expedicao',
        'canhoto', 'certificado_qualidade', 'corrida', 'criado_por',
    ).prefetch_related(
        'acoes__verificada_por', 'eventos__registrado_por', 'rmas',
    ).all()

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        for chave, campo, valores in (
            ('status', 'status', StatusRnc.values),
            ('origem', 'origem', ('CLIENTE', 'FORNECEDOR', 'INTERNO')),
            ('severidade', 'severidade', ('BAIXA', 'MEDIA', 'ALTA', 'CRITICA')),
        ):
            valor = (params.get(chave) or '').strip().upper()
            if valor in valores:
                qs = qs.filter(**{campo: valor})
        for chave, campo in (
            ('produto', 'produto_id'), ('cliente', 'cliente_id'),
            ('fornecedor', 'fornecedor_id'), ('pedido_venda', 'pedido_venda_id'),
        ):
            valor = (params.get(chave) or '').strip()
            if valor.isdigit():
                qs = qs.filter(**{campo: int(valor)})
        if (params.get('atrasados') or '').strip() in ('1', 'true'):
            qs = qs.filter(
                prazo_resolucao__lt=timezone.localdate(),
            ).exclude(status__in=[StatusRnc.CONCLUIDA, StatusRnc.CANCELADA])
        if (params.get('abertos') or '').strip() in ('1', 'true'):
            qs = qs.exclude(
                status__in=[StatusRnc.CONCLUIDA, StatusRnc.CANCELADA],
            )
        busca = (params.get('search') or '').strip()
        if busca:
            qs = qs.filter(
                Q(numero__icontains=busca)
                | Q(titulo__icontains=busca)
                | Q(produto__codigo_completo__icontains=busca)
                | Q(produto__descricao__icontains=busca)
                | Q(cliente__razao_social__icontains=busca)
                | Q(fornecedor__razao_social__icontains=busca)
                | Q(pedido_venda__numero__icontains=busca)
                | Q(responsavel__icontains=busca),
            )
        return qs

    def create(self, request, *args, **kwargs):
        dados = dict(request.data)
        dados['empresa'] = dados.get('empresa') or self._empresa_ativa_id()
        rnc = criar_rnc(dados=dados, usuario=request.user)
        return Response(
            self.get_serializer(self._recarregar(rnc)).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        rnc = self.get_object()
        if rnc.status in (StatusRnc.CONCLUIDA, StatusRnc.CANCELADA):
            return Response(
                {'detail': 'RNC encerrado nao pode ser editado.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        permitidos = (
            'titulo', 'descricao', 'motivo', 'severidade', 'disposicao',
            'responsavel', 'prazo_resolucao', 'causa_raiz',
            'quantidade_afetada',
        )
        dados = {
            chave: request.data[chave]
            for chave in permitidos if chave in request.data
        }
        for chave in ('motivo', 'severidade', 'disposicao'):
            if chave in dados and isinstance(dados[chave], str):
                dados[chave] = dados[chave].strip().upper()
        # Serializer e read-only de proposito; edicao cadastral direta.
        for chave, valor in dados.items():
            setattr(rnc, chave, valor)
        rnc.save()
        return Response(self.get_serializer(self._recarregar(rnc)).data)

    def destroy(self, request, *args, **kwargs):
        return Response(
            {'detail': 'RNC nao e excluido; cancele o registro.'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    @action(detail=False, methods=['get'], url_path='painel')
    def painel(self, request):
        empresa = resolver_empresa_ativa(request, request.user)
        return Response(montar_painel_rnc_rma(
            empresa_id=empresa.id if empresa is not None else None,
        ))

    @action(detail=True, methods=['post'], url_path='status')
    def mudar_status(self, request, pk=None):
        rnc = transicionar_rnc(
            self.get_object(),
            novo_status=request.data.get('status'),
            observacao=request.data.get('observacao') or '',
            usuario=request.user,
        )
        return Response(self.get_serializer(self._recarregar(rnc)).data)

    @action(detail=True, methods=['post'], url_path='concluir')
    def concluir(self, request, pk=None):
        rnc = concluir_rnc(
            self.get_object(),
            disposicao=request.data.get('disposicao'),
            causa_raiz=request.data.get('causa_raiz'),
            observacao=request.data.get('observacao') or '',
            usuario=request.user,
        )
        return Response(self.get_serializer(self._recarregar(rnc)).data)

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        rnc = cancelar_rnc(
            self.get_object(),
            motivo=request.data.get('motivo') or '',
            usuario=request.user,
        )
        return Response(self.get_serializer(self._recarregar(rnc)).data)

    @action(detail=True, methods=['post'], url_path='acoes')
    def criar_acao_view(self, request, pk=None):
        rnc = self.get_object()
        criar_acao(rnc, dados=dict(request.data), usuario=request.user)
        return Response(
            self.get_serializer(self._recarregar(rnc)).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['post'], url_path='autorizar-rma')
    def autorizar_rma(self, request, pk=None):
        rnc = self.get_object()
        dados = dict(request.data)
        dados['rnc'] = rnc.id
        dados['empresa'] = dados.get('empresa') or self._empresa_ativa_id()
        rma = criar_rma(dados=dados, usuario=request.user)
        rma = AutorizacaoDevolucaoViewSet.queryset.get(pk=rma.pk)
        return Response(
            AutorizacaoDevolucaoSerializer(rma).data,
            status=status.HTTP_201_CREATED,
        )


class AcaoCorretivaViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    rbac_modulo = 'qualidade'
    empresa_campo = 'rnc__empresa'
    permission_classes = [IsAuthenticated]
    pagination_class = NexusPageNumberPagination
    serializer_class = AcaoCorretivaSerializer
    queryset = AcaoCorretiva.objects.select_related(
        'rnc', 'verificada_por',
    ).all()

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        valor = (params.get('status') or '').strip().upper()
        if valor in StatusAcaoCorretiva.values:
            qs = qs.filter(status=valor)
        rnc = (params.get('rnc') or '').strip()
        if rnc.isdigit():
            qs = qs.filter(rnc_id=int(rnc))
        if (params.get('vencidas') or '').strip() in ('1', 'true'):
            qs = qs.filter(
                prazo__lt=timezone.localdate(),
                status__in=[
                    StatusAcaoCorretiva.ABERTA,
                    StatusAcaoCorretiva.EM_ANDAMENTO,
                ],
            )
        return qs

    def create(self, request, *args, **kwargs):
        rnc_id = request.data.get('rnc')
        rnc = RegistroNaoConformidade.objects.filter(pk=rnc_id).first()
        if rnc is None:
            return Response(
                {'rnc': 'RNC nao encontrado.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        acao = criar_acao(rnc, dados=dict(request.data), usuario=request.user)
        return Response(
            self.get_serializer(acao).data, status=status.HTTP_201_CREATED,
        )

    def destroy(self, request, *args, **kwargs):
        return Response(
            {'detail': 'Acao nao e excluida; cancele a acao.'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    @action(detail=True, methods=['post'], url_path='concluir')
    def concluir(self, request, pk=None):
        acao = concluir_acao(
            self.get_object(),
            observacao=request.data.get('observacao') or '',
            usuario=request.user,
        )
        return Response(self.get_serializer(acao).data)

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        acao = cancelar_acao(
            self.get_object(),
            motivo=request.data.get('motivo') or '',
            usuario=request.user,
        )
        return Response(self.get_serializer(acao).data)

    @action(detail=True, methods=['post'], url_path='verificar-eficacia')
    def verificar(self, request, pk=None):
        acao = verificar_eficacia(
            self.get_object(),
            eficacia=request.data.get('eficacia'),
            observacao=request.data.get('observacao') or '',
            usuario=request.user,
        )
        return Response(self.get_serializer(acao).data)


class AutorizacaoDevolucaoViewSet(_BaseQualidadeViewSet):
    serializer_class = AutorizacaoDevolucaoSerializer
    queryset = AutorizacaoDevolucao.objects.select_related(
        'empresa', 'rnc', 'cliente', 'fornecedor', 'pedido_venda',
        'nfe_saida', 'nfe_entrada', 'expedicao', 'deposito_quarentena',
        'localizacao_quarentena', 'criado_por',
    ).prefetch_related(
        'itens__produto', 'itens__corrida_origem',
        'itens__corrida_quarentena', 'itens__inspecionado_por',
        'eventos__registrado_por',
    ).all()

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        valor = (params.get('status') or '').strip().upper()
        if valor in StatusRma.values:
            qs = qs.filter(status=valor)
        for chave, campo in (
            ('cliente', 'cliente_id'), ('fornecedor', 'fornecedor_id'),
            ('rnc', 'rnc_id'),
        ):
            filtro = (params.get(chave) or '').strip()
            if filtro.isdigit():
                qs = qs.filter(**{campo: int(filtro)})
        if (params.get('abertos') or '').strip() in ('1', 'true'):
            qs = qs.exclude(
                status__in=[StatusRma.CONCLUIDA, StatusRma.CANCELADA],
            )
        busca = (params.get('search') or '').strip()
        if busca:
            qs = qs.filter(
                Q(numero__icontains=busca)
                | Q(rnc__numero__icontains=busca)
                | Q(cliente__razao_social__icontains=busca)
                | Q(fornecedor__razao_social__icontains=busca)
                | Q(pedido_venda__numero__icontains=busca)
                | Q(itens__produto__descricao__icontains=busca),
            ).distinct()
        return qs

    def create(self, request, *args, **kwargs):
        dados = dict(request.data)
        dados['empresa'] = dados.get('empresa') or self._empresa_ativa_id()
        rma = criar_rma(dados=dados, usuario=request.user)
        return Response(
            self.get_serializer(self._recarregar(rma)).data,
            status=status.HTTP_201_CREATED,
        )

    def destroy(self, request, *args, **kwargs):
        return Response(
            {'detail': 'RMA nao e excluido; cancele a autorizacao.'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def _responder(self, rma):
        return Response(self.get_serializer(self._recarregar(rma)).data)

    @action(detail=True, methods=['post'], url_path='receber')
    def receber(self, request, pk=None):
        rma = receber_item_rma(
            self.get_object(),
            item_id=request.data.get('item'),
            quantidade=request.data.get('quantidade'),
            usuario=request.user,
        )
        return self._responder(rma)

    @action(detail=True, methods=['post'], url_path='inspecionar')
    def inspecionar(self, request, pk=None):
        rma = inspecionar_item_rma(
            self.get_object(),
            item_id=request.data.get('item'),
            destinos={
                'estoque_bom': request.data.get('estoque_bom'),
                'retrabalho': request.data.get('retrabalho'),
                'descarte': request.data.get('descarte'),
                'devolucao_fornecedor': request.data.get('devolucao_fornecedor'),
            },
            deposito_destino=request.data.get('deposito_destino'),
            observacao=request.data.get('observacao') or '',
            usuario=request.user,
        )
        return self._responder(rma)

    @action(detail=True, methods=['post'], url_path='concluir-retrabalho')
    def retrabalho(self, request, pk=None):
        rma = concluir_retrabalho_rma(
            self.get_object(),
            item_id=request.data.get('item'),
            quantidade=request.data.get('quantidade'),
            destino=request.data.get('destino') or 'ESTOQUE_BOM',
            deposito_destino=request.data.get('deposito_destino'),
            observacao=request.data.get('observacao') or '',
            usuario=request.user,
        )
        return self._responder(rma)

    @action(detail=True, methods=['post'], url_path='compensacao')
    def compensacao(self, request, pk=None):
        rma = registrar_compensacao_rma(
            self.get_object(),
            tipo=request.data.get('compensacao_tipo') or request.data.get('tipo'),
            valor=request.data.get('valor_credito', request.data.get('valor')),
            observacao=request.data.get('observacao') or '',
            usuario=request.user,
        )
        return self._responder(rma)

    @action(detail=True, methods=['post'], url_path='ressarcimento')
    def ressarcimento(self, request, pk=None):
        rma = registrar_ressarcimento_rma(
            self.get_object(),
            status_ressarcimento=(
                request.data.get('ressarcimento_status')
                or request.data.get('status')
            ),
            valor=request.data.get('valor_ressarcimento', request.data.get('valor')),
            fornecedor=request.data.get('fornecedor'),
            observacao=request.data.get('observacao') or '',
            usuario=request.user,
        )
        return self._responder(rma)

    @action(detail=True, methods=['post'], url_path='concluir')
    def concluir(self, request, pk=None):
        rma = concluir_rma(
            self.get_object(),
            observacao=request.data.get('observacao') or '',
            usuario=request.user,
        )
        return self._responder(rma)

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        rma = cancelar_rma(
            self.get_object(),
            motivo=request.data.get('motivo') or '',
            usuario=request.user,
        )
        return self._responder(rma)
