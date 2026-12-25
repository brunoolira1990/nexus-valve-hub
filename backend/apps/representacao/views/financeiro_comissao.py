"""Views REST de Contas a Receber de Comissões, Conciliação e Ponte ERP (Etapa 6)."""

from __future__ import annotations

from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.empresa_escopo import EmpresaEscopoMixin
from apps.financeiro.constants import formas_pagamento_api_payload
from apps.financeiro.models import CategoriaFinanceira, CentroCusto, ContaFinanceira
from apps.representacao.models import (
    BaixaComissaoRepresentacao,
    ContaReceberComissao,
    FechamentoComissao,
    NfseComissao,
)
from apps.representacao.permissions import PodeConciliarRecebimentosRepresentacao
from apps.representacao.serializers.financeiro_comissao import (
    CancelarContaReceberComissaoInputSerializer,
    ContaReceberComissaoDetailSerializer,
    ContaReceberComissaoListSerializer,
    EstornarBaixaComissaoInputSerializer,
    GerarContaReceberComissaoInputSerializer,
    RegistrarBaixaComissaoInputSerializer,
    SincronizarFinanceiroErpInputSerializer,
)
from apps.representacao.services.financeiro_service import (
    FinanceiroComissaoError,
    cancelar_conta_receber_comissao,
    estornar_baixa_comissao,
    gerar_conta_receber_comissao,
    registrar_baixa_comissao,
    resumo_contas_receber_comissao,
    sincronizar_conta_comissao_com_financeiro_erp,
)


class ContaReceberComissaoViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    """
    Sub-ledger de Contas a Receber de Comissões (`/api/representacao/contas-receber/`).

    - Leitura aberta a usuários com permissão de leitura do módulo de representação.
    - Geração, baixas, estornos, cancelamentos e sincronização com o Financeiro do ERP
      exigem `representacao.conciliar_recebimentos`.
    """

    rbac_modulo = 'representacao'
    empresa_campo = 'empresa'
    permission_classes = [PodeConciliarRecebimentosRepresentacao]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        qs = (
            ContaReceberComissao.objects.select_related(
                'empresa',
                'representada',
                'fechamento',
                'nfse',
                'pagador_cliente_erp',
                'titulo_financeiro_erp',
            )
            .prefetch_related('baixas', 'baixas__conta_financeira', 'baixas__registrada_por')
            .order_by('-data_vencimento', '-id')
        )
        # Escopo multiempresa (header X-Empresa-Id / ?empresa= / todas) + RBAC.
        qs = self.aplicar_escopo_empresa(qs)
        p = self.request.query_params
        if p.get('representada'):
            qs = qs.filter(representada_id=p['representada'])
        if p.get('fechamento'):
            qs = qs.filter(fechamento_id=p['fechamento'])
        if p.get('status'):
            qs = qs.filter(status=p['status'])
        if p.get('sincronizada_erp') in ('true', '1'):
            qs = qs.filter(titulo_financeiro_erp__isnull=False)
        elif p.get('sincronizada_erp') in ('false', '0'):
            qs = qs.filter(titulo_financeiro_erp__isnull=True)
        search = (p.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(numero__icontains=search)
                | Q(fechamento__numero__icontains=search)
                | Q(pagador_razao_social__icontains=search)
                | Q(pagador_cnpj__icontains=search)
                | Q(nfse__numero_nfse__icontains=search)
                | Q(titulo_financeiro_erp__numero__icontains=search)
            )
        return qs

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return ContaReceberComissaoDetailSerializer
        return ContaReceberComissaoListSerializer

    def create(self, request, *args, **kwargs):
        ser = GerarContaReceberComissaoInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data

        fech = FechamentoComissao.objects.filter(pk=d['fechamento']).first()
        if fech is None:
            return Response({'detail': 'Fechamento de comissão não encontrado.'}, status=status.HTTP_404_NOT_FOUND)

        nfse = None
        if d.get('nfse'):
            nfse = NfseComissao.objects.filter(pk=d['nfse']).first()
            if nfse is None:
                return Response({'detail': 'NFS-e informada não encontrada.'}, status=status.HTTP_404_NOT_FOUND)

        try:
            conta = gerar_conta_receber_comissao(
                fechamento=fech,
                nfse=nfse,
                numero_parcela=d.get('numero_parcela', 1),
                data_emissao=d.get('data_emissao'),
                data_vencimento=d.get('data_vencimento'),
                sincronizar_financeiro_erp=d.get('sincronizar_financeiro_erp', False),
                cliente_erp_id=d.get('cliente_erp'),
                conta_financeira_prevista_id=d.get('conta_financeira_prevista'),
                categoria_id=d.get('categoria'),
                centro_custo_id=d.get('centro_custo'),
                forma_pagamento_prevista_codigo=d.get('forma_pagamento_prevista_codigo', ''),
                observacoes=d.get('observacoes', ''),
                usuario=request.user,
            )
        except FinanceiroComissaoError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        conta.refresh_from_db()
        return Response(
            ContaReceberComissaoDetailSerializer(conta).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=['get'], url_path='resumo')
    def resumo(self, request):
        qs = self.get_queryset()
        return Response(resumo_contas_receber_comissao(qs))

    @action(detail=False, methods=['get'], url_path='opcoes-erp')
    def opcoes_erp(self, request):
        contas = list(
            ContaFinanceira.objects.filter(ativo=True)
            .order_by('nome')
            .values('id', 'nome', 'tipo', 'banco')
        )
        categorias = list(
            CategoriaFinanceira.objects.filter(
                ativo=True,
                tipo__in=(CategoriaFinanceira.Tipo.RECEITA, CategoriaFinanceira.Tipo.AMBOS),
            )
            .order_by('nome')
            .values('id', 'nome', 'tipo')
        )
        centros = list(
            CentroCusto.objects.filter(ativo=True).order_by('nome').values('id', 'nome')
        )
        return Response(
            {
                'contas_financeiras': contas,
                'categorias': categorias,
                'centros_custo': centros,
                'formas_pagamento': formas_pagamento_api_payload(),
            }
        )

    @action(detail=True, methods=['post'], url_path='sincronizar-erp')
    def sincronizar_erp(self, request, pk=None):
        conta = self.get_object()
        ser = SincronizarFinanceiroErpInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        try:
            conta_atualizada, titulo, criada = sincronizar_conta_comissao_com_financeiro_erp(
                conta_receber=conta,
                cliente_erp_id=d.get('cliente_erp'),
                conta_financeira_prevista_id=d.get('conta_financeira_prevista'),
                categoria_id=d.get('categoria'),
                centro_custo_id=d.get('centro_custo'),
                forma_pagamento_prevista_codigo=d.get('forma_pagamento_prevista_codigo', ''),
                usuario=request.user,
            )
        except FinanceiroComissaoError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        conta_atualizada.refresh_from_db()
        return Response(
            {
                'criado_agora': criada,
                'titulo_financeiro_erp_id': titulo.pk,
                'titulo_financeiro_erp_numero': titulo.numero,
                'conta_receber': ContaReceberComissaoDetailSerializer(conta_atualizada).data,
            },
            status=status.HTTP_201_CREATED if criada else status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], url_path='registrar-baixa')
    def registrar_baixa(self, request, pk=None):
        conta = self.get_object()
        ser = RegistrarBaixaComissaoInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        try:
            baixa, criada = registrar_baixa_comissao(
                conta_receber=conta,
                data_recebimento=d['data_recebimento'],
                valor_recebido=d['valor_recebido'],
                forma_pagamento_codigo=d.get('forma_pagamento_codigo', ''),
                conta_financeira_id=d.get('conta_financeira'),
                juros=d.get('juros', '0'),
                multa=d.get('multa', '0'),
                desconto=d.get('desconto', '0'),
                tarifa=d.get('tarifa', '0'),
                referencia_bancaria=d.get('referencia_bancaria', ''),
                chave_idempotencia=d.get('chave_idempotencia', ''),
                observacoes=d.get('observacoes', ''),
                usuario=request.user,
            )
        except FinanceiroComissaoError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        conta.refresh_from_db()
        return Response(
            {
                'criada_agora': criada,
                'baixa_id': baixa.pk,
                'conta_receber': ContaReceberComissaoDetailSerializer(conta).data,
            },
            status=status.HTTP_201_CREATED if criada else status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], url_path='estornar-baixa')
    def estornar_baixa(self, request, pk=None):
        conta = self.get_object()
        ser = EstornarBaixaComissaoInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        baixa = BaixaComissaoRepresentacao.objects.filter(
            pk=d['baixa_id'],
            conta_receber=conta,
        ).first()
        if baixa is None:
            return Response(
                {'detail': 'Baixa não encontrada para esta conta a receber.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            estornar_baixa_comissao(
                baixa=baixa,
                motivo=d['motivo'],
                usuario=request.user,
            )
        except FinanceiroComissaoError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        conta.refresh_from_db()
        return Response(ContaReceberComissaoDetailSerializer(conta).data)

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        conta = self.get_object()
        ser = CancelarContaReceberComissaoInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            conta = cancelar_conta_receber_comissao(
                conta_receber=conta,
                motivo=ser.validated_data['motivo'],
                usuario=request.user,
            )
        except FinanceiroComissaoError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        conta.refresh_from_db()
        return Response(ContaReceberComissaoDetailSerializer(conta).data)
