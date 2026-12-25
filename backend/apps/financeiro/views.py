"""API REST — financeiro operacional."""

from __future__ import annotations

import logging
from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, parser_classes, permission_classes, renderer_classes
from rest_framework.exceptions import MethodNotAllowed
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.auditoria.servico import (
    registrar_categoria_financeira,
    registrar_centro_custo,
    registrar_conta_financeira,
    snapshot_categoria_financeira,
    snapshot_centro_custo,
    snapshot_conta_financeira,
)
from apps.core.empresa_escopo import (
    EmpresaEscopoMixin,
    _VALORES_CONSOLIDADO,
    _grupo_id_do_contexto,
    _valor_contexto_bruto,
    ids_grupo_empresa,
)
from apps.core.rbac import empresas_permitidas_ids, usuario_restrito
from apps.core.rbac import RbacPermission
from apps.financeiro.conciliacao import (
    ConciliacaoError,
    _valor_efetivo_baixa,
    criar_ponte,
    desvincular_lancamento,
    ignorar_lancamento,
    importar_extrato,
    resumo_conciliacao,
    sugerir_vinculos,
    vincular_lancamento,
)
from apps.financeiro.constants import (
    formas_pagamento_api_payload,
    label_tipo_movimento,
    tipos_movimento_api_payload,
)
from apps.financeiro.models import (
    AcaoCobranca,
    AprovacaoPagamento,
    BaixaFinanceira,
    ConfiguracaoFinanceira,
    ContratoFinanceiro,
    PoliticaAprovacaoPagamento,
    CategoriaFinanceira,
    CentroCusto,
    ConciliacaoVinculo,
    ContaFinanceira,
    CreditoFinanceiro,
    ExtratoBancario,
    LancamentoExtrato,
    TituloFinanceiro,
)
from apps.financeiro.serializers import (
    AbatimentoCreateSerializer,
    AcaoCobrancaSerializer,
    AprovacaoPagamentoSerializer,
    ConfiguracaoFinanceiraSerializer,
    ContratoFinanceiroSerializer,
    PoliticaAprovacaoPagamentoSerializer,
    AplicarCreditoSerializer,
    BaixaCreateSerializer,
    BaixaFinanceiraSerializer,
    CancelarCreditoSerializer,
    CancelarTituloSerializer,
    CategoriaFinanceiraSerializer,
    CentroCustoSerializer,
    ContaFinanceiraSerializer,
    CreditoCreateSerializer,
    CreditoFinanceiroSerializer,
    ConciliacaoVinculoSerializer,
    CreditoUpdateSerializer,
    EstornoBaixaSerializer,
    ExcluirMotivoSerializer,
    ExtratoBancarioSerializer,
    IgnorarLancamentoSerializer,
    ImportarExtratoSerializer,
    LancamentoExtratoSerializer,
    PonteLancamentoSerializer,
    RateioFinanceiroSerializer,
    RateiosTituloSerializer,
    ReembolsoCreditoSerializer,
    SugestaoVinculoSerializer,
    TituloFinanceiroCreateSerializer,
    TituloFinanceiroSerializer,
    VincularLancamentoSerializer,
)
from apps.financeiro.services.baixa import BaixaFinanceiraError, estornar_baixa_financeira, registrar_baixa_financeira
from apps.financeiro.services.credito import (
    CreditoFinanceiroError,
    aplicar_credito_em_titulo,
    atualizar_credito_financeiro,
    cancelar_credito_financeiro,
    criar_credito_financeiro,
    excluir_credito_financeiro,
    reembolsar_credito,
)
from apps.financeiro.services.movimento import MovimentoFinanceiroError, registrar_abatimento_devolucao
from apps.financeiro.services.rateio import (
    RateioFinanceiroError,
    prefetch_rateios,
    recalcular_rateios_para_valor,
    substituir_rateios,
)
from apps.financeiro.dre import pdf_dre_gerencial, relatorio_dre_gerencial
from apps.financeiro.filtragem import aplicar_filtros_titulo, resolver_periodo
from apps.financeiro.fluxo_caixa import (
    anotar_saldos_contas_queryset,
    relatorio_fluxo_caixa_previsto_realizado,
    resumo_saldos_contas,
)
from apps.financeiro.gestao_resultado import (
    relatorio_aging_cr_cp,
    relatorio_centros_custo,
)
from apps.financeiro.margem import relatorio_margem_realizada_prevista
from apps.financeiro.relatorios import (
    relatorio_categorias,
    relatorio_clientes,
    relatorio_contas_pagar,
    relatorio_contas_receber,
    relatorio_fluxo_previsto,
    relatorio_fornecedores,
)
from apps.financeiro.relatorios_pdf import (
    pdf_relatorio_categorias,
    pdf_relatorio_clientes,
    pdf_relatorio_contas_pagar,
    pdf_relatorio_contas_receber,
    pdf_relatorio_fluxo_previsto,
    pdf_relatorio_fornecedores,
)
from apps.relatorios.http import pdf_http_response
from apps.relatorios.renderers import PdfBytesRenderer
from apps.financeiro.painel import (
    aprovacao_exigida,
    montar_inadimplencia,
    montar_painel,
    pagamento_aprovado,
)
from apps.financeiro.resumo import montar_resumo_financeiro
from apps.financeiro.services.titulo import (
    cancelar_titulo_financeiro,
    criar_titulo_financeiro,
    excluir_titulo_financeiro,
)
from nexus_erp.list_mixins import AutocompleteOrPaginationMixin, aplicar_ordering
from nexus_erp.pagination import NexusPageNumberPagination
from nexus_erp.view_mixins import FriendlyDestroyMixin

logger = logging.getLogger(__name__)


def _friendly_error(exc: Exception) -> Response:
    msg = str(exc)
    return Response({'mensagem': msg, 'detail': msg}, status=status.HTTP_400_BAD_REQUEST)


def _titulo_detail_data(titulo, request) -> dict:
    return TituloFinanceiroSerializer(
        titulo,
        context={'request': request, 'detail': True},
    ).data


ORDERING_TITULO_FINANCEIRO = {
    'data_vencimento': 'data_vencimento',
    'data_emissao': 'data_emissao',
    'numero': 'numero',
    'valor_original': 'valor_original',
    'valor_aberto': 'valor_aberto',
    'status': 'status',
}


class _AuditoriaDestroyFinanceiroMixin:
    """Exclusão de cadastro financeiro na auditoria central (DELETE)."""

    _auditoria_registrar = None
    _auditoria_snapshot = None
    _auditoria_param = ''
    _auditoria_acao_exclusao = ''

    def perform_destroy(self, instance):
        usuario = self.request.user if self.request.user.is_authenticated else None
        with transaction.atomic():
            self._auditoria_registrar(
                usuario=usuario,
                operacao='DELETE',
                estado_anterior=self._auditoria_snapshot(instance),
                estado_posterior={},
                acao=self._auditoria_acao_exclusao,
                **{self._auditoria_param: instance},
            )
            instance.delete()


class ContaFinanceiraViewSet(
    EmpresaEscopoMixin, _AuditoriaDestroyFinanceiroMixin, AutocompleteOrPaginationMixin, FriendlyDestroyMixin, viewsets.ModelViewSet
):
    rbac_modulo = 'financeiro'
    _auditoria_registrar = staticmethod(registrar_conta_financeira)
    _auditoria_snapshot = staticmethod(snapshot_conta_financeira)
    _auditoria_param = 'conta'
    _auditoria_acao_exclusao = 'conta_financeira_excluida'
    queryset = ContaFinanceira.objects.all()
    serializer_class = ContaFinanceiraSerializer
    pagination_class = NexusPageNumberPagination

    def get_queryset(self):
        qs = ContaFinanceira.objects.all()
        ativo = (self.request.query_params.get('ativo') or '').strip().lower()
        if ativo in ('true', '1', 'sim'):
            qs = qs.filter(ativo=True)
        elif ativo in ('false', '0', 'nao', 'não'):
            qs = qs.filter(ativo=False)
        return anotar_saldos_contas_queryset(self.aplicar_escopo_empresa(qs))

    @action(detail=False, methods=['get'], url_path='saldos')
    def saldos(self, request):
        return Response(resumo_saldos_contas(request.query_params))


class CategoriaFinanceiraViewSet(
    EmpresaEscopoMixin, _AuditoriaDestroyFinanceiroMixin, AutocompleteOrPaginationMixin, FriendlyDestroyMixin, viewsets.ModelViewSet
):
    # Config compartilhável: empresa null = de todas; com contexto explícito
    # lista as da empresa ativa + compartilhadas (ver empresa_escopo).
    rbac_modulo = 'financeiro'
    empresa_campo = 'empresa'
    permission_classes = [IsAuthenticated, RbacPermission]
    _auditoria_registrar = staticmethod(registrar_categoria_financeira)
    _auditoria_snapshot = staticmethod(snapshot_categoria_financeira)
    _auditoria_param = 'categoria'
    _auditoria_acao_exclusao = 'categoria_financeira_excluida'
    queryset = CategoriaFinanceira.objects.select_related('categoria_pai').all()
    serializer_class = CategoriaFinanceiraSerializer
    pagination_class = NexusPageNumberPagination

    def get_queryset(self):
        qs = CategoriaFinanceira.objects.select_related('empresa', 'categoria_pai').all()
        qs = self.aplicar_escopo_empresa_compartilhado(qs)
        params = self.request.query_params
        tipo = (params.get('tipo') or '').strip().upper()
        if tipo:
            qs = qs.filter(tipo=tipo)
        ativo = (params.get('ativo') or '').strip().lower()
        if ativo in ('true', '1', 'sim'):
            qs = qs.filter(ativo=True)
        elif ativo in ('false', '0', 'nao', 'não'):
            qs = qs.filter(ativo=False)
        grupo_dre = (params.get('grupo_dre') or '').strip().upper()
        if grupo_dre:
            if grupo_dre in ('SEM_CLASSIFICACAO', 'SEM_GRUPO', 'VAZIO', 'NONE'):
                qs = qs.filter(Q(grupo_dre__isnull=True) | Q(grupo_dre=''))
            else:
                qs = qs.filter(grupo_dre=grupo_dre)
        search = (params.get('search') or params.get('q') or '').strip()
        if search:
            qs = qs.filter(nome__icontains=search)
        return qs

    @action(detail=False, methods=['get'], url_path='grupos-dre')
    def grupos_dre(self, request):
        return Response({
            'grupos_dre': [
                {'codigo': codigo, 'label': label}
                for codigo, label in CategoriaFinanceira.GrupoDRE.choices
            ],
        })


class CentroCustoViewSet(
    EmpresaEscopoMixin, _AuditoriaDestroyFinanceiroMixin, AutocompleteOrPaginationMixin, FriendlyDestroyMixin, viewsets.ModelViewSet
):
    # Config compartilhável: empresa null = de todas; com contexto explícito
    # lista os da empresa ativa + compartilhados (ver empresa_escopo).
    rbac_modulo = 'financeiro'
    empresa_campo = 'empresa'
    permission_classes = [IsAuthenticated, RbacPermission]
    _auditoria_registrar = staticmethod(registrar_centro_custo)
    _auditoria_snapshot = staticmethod(snapshot_centro_custo)
    _auditoria_param = 'centro_custo'
    _auditoria_acao_exclusao = 'centro_custo_excluido'
    queryset = CentroCusto.objects.select_related('empresa').all()
    serializer_class = CentroCustoSerializer
    pagination_class = NexusPageNumberPagination

    def get_queryset(self):
        qs = CentroCusto.objects.select_related('empresa').all()
        return self.aplicar_escopo_empresa_compartilhado(qs)


class TituloFinanceiroViewSet(EmpresaEscopoMixin, AutocompleteOrPaginationMixin, viewsets.ModelViewSet):
    rbac_modulo = 'financeiro'
    serializer_class = TituloFinanceiroSerializer
    pagination_class = NexusPageNumberPagination
    # PUT só para substituir o rateio (action dedicada); update genérico continua bloqueado abaixo.
    http_method_names = ['get', 'post', 'put', 'patch', 'head', 'options']

    def update(self, request, *args, **kwargs):
        raise MethodNotAllowed('PUT')

    def get_queryset(self):
        qs = TituloFinanceiro.objects.select_related(
            'cliente', 'fornecedor', 'conta_financeira_prevista', 'categoria', 'centro_custo',
        ).prefetch_related('parcelas', 'baixas', 'baixas__conta_financeira', 'eventos', 'eventos__usuario', prefetch_rateios())
        tipo = getattr(self, '_tipo_fixo', None) or (self.request.query_params.get('tipo') or '').strip()
        if tipo:
            qs = qs.filter(tipo=tipo)
        qs = aplicar_filtros_titulo(qs, self.request.query_params)
        qs = self.aplicar_escopo_empresa(qs)
        return aplicar_ordering(
            qs,
            self.request.query_params.get('ordering'),
            ORDERING_TITULO_FINANCEIRO,
            '-data_vencimento',
        )

    def get_serializer_class(self):
        if self.action == 'create':
            return TituloFinanceiroCreateSerializer
        return TituloFinanceiroSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.action == 'retrieve':
            context['detail'] = True
        return context

    def create(self, request, *args, **kwargs):
        ser = TituloFinanceiroCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        tipo = getattr(self, '_tipo_fixo', None) or data.get('tipo') or TituloFinanceiro.Tipo.RECEBER
        try:
            titulo = criar_titulo_financeiro(
                tipo=tipo,
                numero=data.get('numero'),
                cliente_id=data.get('cliente'),
                fornecedor_id=data.get('fornecedor'),
                tipo_lancamento=data.get('tipo_lancamento') or '',
                descricao=data.get('descricao', ''),
                competencia=data.get('competencia'),
                tipo_tributo=data.get('tipo_tributo') or '',
                periodo_apuracao=data.get('periodo_apuracao', ''),
                numero_guia=data.get('numero_guia', ''),
                codigo_receita=data.get('codigo_receita', ''),
                data_emissao=data['data_emissao'],
                data_vencimento=data['data_vencimento'],
                valor_original=data['valor_original'],
                origem_tipo=data.get('origem_tipo') or TituloFinanceiro.OrigemTipo.MANUAL,
                origem_id=data.get('origem_id'),
                origem_numero=data.get('origem_numero', ''),
                origem_descricao=data.get('origem_descricao', ''),
                origem_data=data.get('origem_data'),
                documento_origem=data.get('documento_origem', ''),
                forma_pagamento_prevista_codigo=data.get('forma_pagamento_prevista_codigo', ''),
                conta_financeira_prevista_id=data.get('conta_financeira_prevista'),
                categoria_id=data.get('categoria'),
                centro_custo_id=data.get('centro_custo'),
                observacoes=data.get('observacoes', ''),
                gerar_parcelas=data.get('gerar_parcelas', False),
                quantidade_parcelas=data.get('quantidade_parcelas', 1),
                intervalo_dias=data.get('intervalo_dias', 30),
                primeiro_vencimento_dias=data.get('primeiro_vencimento_dias', 0),
                parcelas_custom=data.get('parcelas'),
                rateios=data.get('rateios') or [],
                usuario=request.user if request.user.is_authenticated else None,
            )
        except ValueError as exc:
            return _friendly_error(exc)
        return Response(TituloFinanceiroSerializer(titulo, context={'request': request}).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, pk=None, *args, **kwargs):
        titulo = self.get_object()
        novo_valor = request.data.get('valor_original') if hasattr(request.data, 'get') else None
        response = super().partial_update(request, pk=pk, *args, **kwargs)
        if novo_valor not in (None, '') and titulo.rateios.exists():
            titulo.refresh_from_db()
            try:
                recalcular_rateios_para_valor(
                    titulo,
                    titulo.valor_original,
                    usuario=request.user if request.user.is_authenticated else None,
                )
            except RateioFinanceiroError as exc:
                return _friendly_error(exc)
            return Response(_titulo_detail_data(titulo, request))
        return response

    @action(detail=True, methods=['get', 'put'], url_path='rateios')
    def rateios(self, request, pk=None):
        titulo = self.get_object()
        if request.method == 'GET':
            return Response(
                {
                    'titulo_id': titulo.id,
                    'valor_original': str(titulo.valor_original),
                    'rateios': RateioFinanceiroSerializer(
                        titulo.rateios.select_related('categoria', 'centro_custo'),
                        many=True,
                    ).data,
                }
            )
        ser = RateiosTituloSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            substituir_rateios(
                titulo,
                ser.validated_data.get('rateios') or [],
                usuario=request.user if request.user.is_authenticated else None,
            )
        except RateioFinanceiroError as exc:
            return _friendly_error(exc)
        titulo.refresh_from_db()
        return Response(
            {
                'titulo': _titulo_detail_data(titulo, request),
                'rateios': RateioFinanceiroSerializer(
                    titulo.rateios.select_related('categoria', 'centro_custo'),
                    many=True,
                ).data,
            }
        )

    @action(detail=True, methods=['post'], url_path='baixar')
    def baixar(self, request, pk=None):
        titulo = self.get_object()
        ser = BaixaCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        if titulo.tipo == TituloFinanceiro.Tipo.PAGAR:
            politica = aprovacao_exigida(titulo, data['valor'])
            if politica is not None and not pagamento_aprovado(titulo, data['valor']):
                return _friendly_error(ValueError(
                    f'Pagamento acima da alçada de R$ {politica.valor_minimo} exige aprovação prévia. '
                    'Solicite em Financeiro > Aprovações.'))
        try:
            baixa = registrar_baixa_financeira(
                titulo,
                data_baixa=data['data_baixa'],
                valor=data['valor'],
                conta_financeira_id=data.get('conta_financeira'),
                forma_pagamento_codigo=data['forma_pagamento_codigo'],
                parcela_id=data.get('parcela'),
                juros=data.get('juros', Decimal('0')),
                multa=data.get('multa', Decimal('0')),
                desconto=data.get('desconto', Decimal('0')),
                tarifa=data.get('tarifa', Decimal('0')),
                observacoes=data.get('observacoes', ''),
                usuario=request.user if request.user.is_authenticated else None,
            )
        except (BaixaFinanceiraError, ValueError) as exc:
            return _friendly_error(exc)
        titulo.refresh_from_db()
        return Response({'baixa': BaixaFinanceiraSerializer(baixa).data, 'titulo': _titulo_detail_data(titulo, request)})

    @action(detail=True, methods=['post'], url_path='abater-devolucao')
    def abater_devolucao(self, request, pk=None):
        titulo = self.get_object()
        ser = AbatimentoCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        try:
            baixa = registrar_abatimento_devolucao(
                titulo,
                valor=data['valor'],
                data_abatimento=data['data'],
                motivo=data['motivo'],
                parcela_id=data.get('parcela'),
                documento_referencia=data.get('documento_referencia', ''),
                observacoes=data.get('observacoes', ''),
                usuario=request.user if request.user.is_authenticated else None,
            )
        except (MovimentoFinanceiroError, ValueError) as exc:
            return _friendly_error(exc)
        titulo.refresh_from_db()
        return Response({'baixa': BaixaFinanceiraSerializer(baixa).data, 'titulo': _titulo_detail_data(titulo, request)})

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        titulo = self.get_object()
        ser = CancelarTituloSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            cancelar_titulo_financeiro(titulo, motivo=ser.validated_data['motivo'], usuario=request.user if request.user.is_authenticated else None)
        except ValueError as exc:
            return _friendly_error(exc)
        titulo.refresh_from_db()
        return Response({'titulo': _titulo_detail_data(titulo, request)})

    @action(detail=True, methods=['post'], url_path='excluir')
    def excluir(self, request, pk=None):
        titulo = self.get_object()
        ser = ExcluirMotivoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            excluir_titulo_financeiro(
                titulo,
                motivo=ser.validated_data['motivo'],
                usuario=request.user if request.user.is_authenticated else None,
            )
        except ValueError as exc:
            return _friendly_error(exc)
        return Response({'mensagem': 'Título excluído com sucesso.'}, status=status.HTTP_200_OK)


class ContaReceberViewSet(TituloFinanceiroViewSet):
    _tipo_fixo = TituloFinanceiro.Tipo.RECEBER


class ContaPagarViewSet(TituloFinanceiroViewSet):
    _tipo_fixo = TituloFinanceiro.Tipo.PAGAR


class CreditoFinanceiroViewSet(EmpresaEscopoMixin, AutocompleteOrPaginationMixin, viewsets.ModelViewSet):
    rbac_modulo = 'financeiro'
    queryset = CreditoFinanceiro.objects.select_related('cliente', 'fornecedor').prefetch_related(
        'eventos',
        'eventos__usuario',
        'movimentos',
        'movimentos__conta_financeira',
    ).all()
    serializer_class = CreditoFinanceiroSerializer
    pagination_class = NexusPageNumberPagination
    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.action == 'retrieve':
            context['detail'] = True
        return context

    def get_queryset(self):
        qs = super().get_queryset()
        tipo = (self.request.query_params.get('tipo') or '').strip()
        if tipo:
            qs = qs.filter(tipo=tipo)
        st = (self.request.query_params.get('status') or '').strip()
        if st:
            qs = qs.filter(status=st)
        origem = (self.request.query_params.get('origem_tipo') or '').strip()
        if origem:
            qs = qs.filter(origem_tipo=origem)
        cliente_id = (self.request.query_params.get('cliente') or '').strip()
        if cliente_id.isdigit():
            qs = qs.filter(cliente_id=int(cliente_id))
        fornecedor_id = (self.request.query_params.get('fornecedor') or '').strip()
        if fornecedor_id.isdigit():
            qs = qs.filter(fornecedor_id=int(fornecedor_id))
        data_de = (self.request.query_params.get('data_de') or '').strip()
        if data_de:
            qs = qs.filter(data_credito__gte=data_de)
        data_ate = (self.request.query_params.get('data_ate') or '').strip()
        if data_ate:
            qs = qs.filter(data_credito__lte=data_ate)
        disponivel = (self.request.query_params.get('disponivel') or '').strip().lower()
        if disponivel in ('1', 'true', 'sim'):
            qs = qs.filter(cancelado=False, saldo__gt=Decimal('0.01'))
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            from apps.core.document_numbering import filtrar_queryset_por_numeros_documento

            qs = filtrar_queryset_por_numeros_documento(
                qs,
                search,
                'origem_numero',
                q_extra=(
                    Q(motivo__icontains=search)
                    | Q(origem_descricao__icontains=search)
                ),
            )
        return qs.order_by('-data_credito', '-pk')

    def get_serializer_class(self):
        if self.action == 'create':
            return CreditoCreateSerializer
        if self.action in ('partial_update', 'update'):
            return CreditoUpdateSerializer
        return CreditoFinanceiroSerializer

    def create(self, request, *args, **kwargs):
        ser = CreditoCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        try:
            credito = criar_credito_financeiro(
                tipo=d['tipo'],
                cliente_id=d.get('cliente'),
                fornecedor_id=d.get('fornecedor'),
                valor_original=d['valor_original'],
                data_credito=d['data_credito'],
                motivo=d['motivo'],
                origem_tipo=d.get('origem_tipo') or CreditoFinanceiro.OrigemTipo.MANUAL,
                origem_descricao=d.get('origem_descricao', ''),
                origem_numero=d.get('origem_numero', ''),
                observacoes=d.get('observacoes', ''),
                usuario=request.user if request.user.is_authenticated else None,
            )
        except (CreditoFinanceiroError, ValueError) as exc:
            return _friendly_error(exc)
        return Response(CreditoFinanceiroSerializer(credito).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        credito = self.get_object()
        ser = CreditoUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        try:
            credito = atualizar_credito_financeiro(
                credito,
                usuario=request.user if request.user.is_authenticated else None,
                cliente_id=data.get('cliente'),
                fornecedor_id=data.get('fornecedor'),
                valor_original=data.get('valor_original'),
                origem_tipo=data.get('origem_tipo'),
                origem_numero=data.get('origem_numero'),
                origem_descricao=data.get('origem_descricao'),
                data_credito=data.get('data_credito'),
                motivo=data.get('motivo'),
                observacoes=data.get('observacoes'),
            )
        except (CreditoFinanceiroError, ValueError) as exc:
            return _friendly_error(exc)
        credito.refresh_from_db()
        return Response(
            CreditoFinanceiroSerializer(credito, context={'request': request, 'detail': True}).data,
        )

    @action(detail=True, methods=['post'], url_path='aplicar')
    def aplicar(self, request, pk=None):
        credito = self.get_object()
        ser = AplicarCreditoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        titulo = TituloFinanceiro.objects.filter(pk=d['titulo']).first()
        if not titulo:
            return _friendly_error(ValueError('Título não encontrado.'))
        try:
            baixa = aplicar_credito_em_titulo(
                credito,
                titulo,
                valor=d['valor'],
                data_aplicacao=d['data'],
                parcela_id=d.get('parcela'),
                motivo=d.get('motivo', ''),
                observacoes=d.get('observacoes', ''),
                usuario=request.user if request.user.is_authenticated else None,
            )
        except (CreditoFinanceiroError, ValueError) as exc:
            return _friendly_error(exc)
        credito.refresh_from_db()
        titulo.refresh_from_db()
        return Response({'baixa': BaixaFinanceiraSerializer(baixa).data, 'credito': CreditoFinanceiroSerializer(credito).data, 'titulo': _titulo_detail_data(titulo, request)})

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        credito = self.get_object()
        ser = CancelarCreditoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            credito = cancelar_credito_financeiro(credito, motivo=ser.validated_data['motivo'], usuario=request.user if request.user.is_authenticated else None)
        except (CreditoFinanceiroError, ValueError) as exc:
            return _friendly_error(exc)
        return Response(CreditoFinanceiroSerializer(credito).data)

    @action(detail=True, methods=['post'], url_path='excluir')
    def excluir(self, request, pk=None):
        credito = self.get_object()
        ser = ExcluirMotivoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            excluir_credito_financeiro(
                credito,
                motivo=ser.validated_data['motivo'],
                usuario=request.user if request.user.is_authenticated else None,
            )
        except (CreditoFinanceiroError, ValueError) as exc:
            return _friendly_error(exc)
        return Response({'mensagem': 'Crédito excluído com sucesso.'}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='reembolsar')
    def reembolsar(self, request, pk=None):
        credito = self.get_object()
        ser = ReembolsoCreditoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        try:
            baixa = reembolsar_credito(
                credito,
                valor=d['valor'],
                data_reembolso=d['data'],
                conta_financeira_id=d['conta_financeira'],
                forma_pagamento_codigo=d['forma_pagamento_codigo'],
                observacoes=d['observacoes'],
                usuario=request.user if request.user.is_authenticated else None,
            )
        except (CreditoFinanceiroError, ValueError) as exc:
            return _friendly_error(exc)
        credito.refresh_from_db()
        return Response({'baixa': BaixaFinanceiraSerializer(baixa).data, 'credito': CreditoFinanceiroSerializer(credito).data})


class BaixaFinanceiraViewSet(EmpresaEscopoMixin, viewsets.ReadOnlyModelViewSet):
    rbac_modulo = 'financeiro'
    queryset = BaixaFinanceira.objects.select_related('titulo', 'conta_financeira', 'credito').all()
    serializer_class = BaixaFinanceiraSerializer
    pagination_class = NexusPageNumberPagination

    @action(detail=True, methods=['post'], url_path='estornar')
    def estornar(self, request, pk=None):
        baixa = self.get_object()
        ser = EstornoBaixaSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            estornar_baixa_financeira(baixa, motivo=ser.validated_data['motivo'], usuario=request.user if request.user.is_authenticated else None)
        except (BaixaFinanceiraError, ValueError) as exc:
            return _friendly_error(exc)
        baixa.refresh_from_db()
        titulo = baixa.titulo
        payload = {'baixa': BaixaFinanceiraSerializer(baixa).data}
        if titulo:
            titulo.refresh_from_db()
            payload['titulo'] = _titulo_detail_data(titulo, request)
        if baixa.credito_id:
            baixa.credito.refresh_from_db()
            payload['credito'] = CreditoFinanceiroSerializer(baixa.credito).data
        return Response(payload)



def _empresas_ids_request(request):
    """Escopo multiempresa p/ views de função: None=consolidado permitido."""
    user = getattr(request, 'user', None)
    permitidas = empresas_permitidas_ids(user) if usuario_restrito(user) else None
    bruto = _valor_contexto_bruto(request)
    if bruto and bruto.lower() not in _VALORES_CONSOLIDADO:
        grupo_id = _grupo_id_do_contexto(bruto)
        if grupo_id is not None:
            ids = ids_grupo_empresa(grupo_id)
            return [i for i in ids if permitidas is None or i in permitidas]
        if bruto.isdigit():
            alvo = int(bruto)
            return [alvo] if permitidas is None or alvo in permitidas else []
    return permitidas


class _FinanceiroEscopoViewSet(EmpresaEscopoMixin, AutocompleteOrPaginationMixin, viewsets.ModelViewSet):
    rbac_modulo = 'financeiro'
    pagination_class = NexusPageNumberPagination


class ConfiguracaoFinanceiraViewSet(_FinanceiroEscopoViewSet):
    queryset = ConfiguracaoFinanceira.objects.all()
    serializer_class = ConfiguracaoFinanceiraSerializer


class AcaoCobrancaViewSet(_FinanceiroEscopoViewSet):
    queryset = AcaoCobranca.objects.select_related('titulo', 'responsavel').all()
    serializer_class = AcaoCobrancaSerializer

    def perform_create(self, serializer):
        serializer.save(responsavel=self.request.user if self.request.user.is_authenticated else None)


class PoliticaAprovacaoPagamentoViewSet(_FinanceiroEscopoViewSet):
    queryset = PoliticaAprovacaoPagamento.objects.all()
    serializer_class = PoliticaAprovacaoPagamentoSerializer


class AprovacaoPagamentoViewSet(_FinanceiroEscopoViewSet):
    queryset = AprovacaoPagamento.objects.select_related(
        'titulo', 'titulo__fornecedor', 'solicitado_por', 'decidido_por').all()
    serializer_class = AprovacaoPagamentoSerializer

    def perform_create(self, serializer):
        serializer.save(solicitado_por=self.request.user if self.request.user.is_authenticated else None)

    @action(detail=True, methods=['post'], url_path='aprovar')
    def aprovar(self, request, pk=None):
        return self._decidir(request, AprovacaoPagamento.Status.APROVADA)

    @action(detail=True, methods=['post'], url_path='rejeitar')
    def rejeitar(self, request, pk=None):
        return self._decidir(request, AprovacaoPagamento.Status.REJEITADA)

    def _decidir(self, request, novo_status):
        aprovacao = self.get_object()
        if aprovacao.status != AprovacaoPagamento.Status.PENDENTE:
            return _friendly_error(ValueError('Esta aprovação já foi decidida.'))
        aprovacao.status = novo_status
        aprovacao.decidido_por = request.user if request.user.is_authenticated else None
        aprovacao.decidido_em = timezone.now()
        aprovacao.motivo = (request.data.get('motivo') or '') if hasattr(request.data, 'get') else ''
        aprovacao.save(update_fields=['status', 'decidido_por', 'decidido_em', 'motivo', 'atualizado_em'])
        return Response(AprovacaoPagamentoSerializer(aprovacao).data)


class ContratoFinanceiroViewSet(_FinanceiroEscopoViewSet):
    queryset = ContratoFinanceiro.objects.select_related('conta_financeira').all()
    serializer_class = ContratoFinanceiroSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        tipo = (self.request.query_params.get('tipo') or '').strip().upper()
        if tipo:
            qs = qs.filter(tipo=tipo)
        return qs


@api_view(['GET'])
@permission_classes([IsAuthenticated, RbacPermission])
def financeiro_painel(request):
    return Response(montar_painel(_empresas_ids_request(request)))


@api_view(['GET'])
@permission_classes([IsAuthenticated, RbacPermission])
def financeiro_inadimplencia(request):
    return Response(montar_inadimplencia(_empresas_ids_request(request)))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def financeiro_formas_fixas(request):
    return Response({'formas_pagamento': formas_pagamento_api_payload(), 'tipos_movimento': tipos_movimento_api_payload()})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def financeiro_resumo_operacional(request):
    """ERP 4.0.14.5 — visão geral financeira operacional."""
    payload = montar_resumo_financeiro(
        periodo=request.query_params.get('periodo'),
        data_inicio=request.query_params.get('data_inicio'),
        data_fim=request.query_params.get('data_fim'),
        empresas_ids=_empresas_ids_request(request),
    )
    return Response(payload)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def financeiro_relatorio_contas_receber(request):
    return Response(relatorio_contas_receber(request.query_params))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def financeiro_relatorio_contas_pagar(request):
    return Response(relatorio_contas_pagar(request.query_params))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def financeiro_relatorio_fluxo_previsto(request):
    return Response(relatorio_fluxo_previsto(request.query_params))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def financeiro_relatorio_categorias(request):
    return Response(relatorio_categorias(request.query_params))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def financeiro_relatorio_clientes(request):
    return Response(relatorio_clientes(request.query_params))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def financeiro_relatorio_fornecedores(request):
    return Response(relatorio_fornecedores(request.query_params))


_PDF_SLUGS = {
    pdf_relatorio_contas_receber: 'relatorio-contas-a-receber',
    pdf_relatorio_contas_pagar: 'relatorio-contas-a-pagar',
    pdf_relatorio_fluxo_previsto: 'fluxo-previsto',
    pdf_relatorio_categorias: 'receitas-despesas-categoria',
    pdf_relatorio_clientes: 'relatorio-por-cliente',
    pdf_relatorio_fornecedores: 'relatorio-por-fornecedor',
    pdf_dre_gerencial: 'dre-gerencial',
}


def _pdf_financeiro_response(request, builder):
    """PDF operacional — isolado do motor fiscal/DANFE."""
    try:
        content = builder(request.query_params, user=request.user)
    except Exception:
        logger.exception('financeiro_relatorio_pdf_falhou')
        return Response(
            {'detail': 'Não foi possível gerar o PDF do relatório. Tente novamente.'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    slug = _PDF_SLUGS.get(builder, 'relatorio-financeiro')
    fname = f'{slug}-{timezone.localdate().isoformat()}.pdf'
    resp = pdf_http_response(content, filename=fname)
    # DRF: expor bytes para PdfBytesRenderer quando Accept: application/pdf
    return Response(
        resp.content,
        content_type='application/pdf',
        headers={
            'Content-Disposition': resp['Content-Disposition'],
            'Cache-Control': resp['Cache-Control'],
        },
    )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
@renderer_classes([PdfBytesRenderer])
def financeiro_relatorio_contas_receber_pdf(request):
    return _pdf_financeiro_response(request, pdf_relatorio_contas_receber)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
@renderer_classes([PdfBytesRenderer])
def financeiro_relatorio_contas_pagar_pdf(request):
    return _pdf_financeiro_response(request, pdf_relatorio_contas_pagar)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
@renderer_classes([PdfBytesRenderer])
def financeiro_relatorio_fluxo_previsto_pdf(request):
    return _pdf_financeiro_response(request, pdf_relatorio_fluxo_previsto)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
@renderer_classes([PdfBytesRenderer])
def financeiro_relatorio_categorias_pdf(request):
    return _pdf_financeiro_response(request, pdf_relatorio_categorias)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
@renderer_classes([PdfBytesRenderer])
def financeiro_relatorio_clientes_pdf(request):
    return _pdf_financeiro_response(request, pdf_relatorio_clientes)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
@renderer_classes([PdfBytesRenderer])
def financeiro_relatorio_fornecedores_pdf(request):
    return _pdf_financeiro_response(request, pdf_relatorio_fornecedores)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def financeiro_relatorio_aging(request):
    """Aging de Contas a Receber e Contas a Pagar + PMR/PMP (somente leitura)."""
    return Response(relatorio_aging_cr_cp(request.query_params))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def financeiro_relatorio_centros_custo(request):
    """Análise consolidada por Centro de Custo (somente leitura)."""
    return Response(relatorio_centros_custo(request.query_params))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def financeiro_relatorio_fluxo_caixa(request):
    """Fluxo de Caixa Previsto × Realizado com saldos de contas (somente leitura)."""
    return Response(relatorio_fluxo_caixa_previsto_realizado(request.query_params))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def financeiro_relatorio_dre(request):
    """DRE Gerencial (competência e caixa) com drill-down (somente leitura)."""
    return Response(relatorio_dre_gerencial(request.query_params))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
@renderer_classes([PdfBytesRenderer])
def financeiro_relatorio_dre_pdf(request):
    """Exportação PDF da DRE Gerencial (somente leitura)."""
    return _pdf_financeiro_response(request, pdf_dre_gerencial)


# ---------------------------------------------------------------------------
# Conciliação bancária (Etapa 5, item 1)
# ---------------------------------------------------------------------------

_PONTUACAO_LABELS = {'EXATA': 'Exata', 'PROVAVEL': 'Provável', 'POSSIVEL': 'Possível'}


def _sugestao_payload(sugestao: dict) -> dict:
    baixa = sugestao['baixa']
    return {
        'baixa_id': baixa.pk,
        'baixa_tipo_movimento': baixa.tipo_movimento,
        'baixa_tipo_movimento_label': label_tipo_movimento(baixa.tipo_movimento),
        'baixa_data': baixa.data_baixa,
        'baixa_valor': str(baixa.valor),
        'baixa_valor_efetivo': str(_valor_efetivo_baixa(baixa)),
        'baixa_titulo_id': baixa.titulo_id,
        'baixa_titulo_descricao': str(baixa.titulo) if baixa.titulo_id else '',
        'pontuacao': sugestao['pontuacao'],
        'pontuacao_label': _PONTUACAO_LABELS[sugestao['pontuacao']],
        'diferenca_dias': sugestao['diferenca_dias'],
        'base_valor': sugestao['base_valor'],
        'descricao_relacionada': sugestao['descricao_relacionada'],
    }


def _anotar_extratos_queryset(qs):
    return qs.annotate(
        _contagem_total=Count('lancamentos', distinct=True),
        _contagem_PENDENTE=Count(
            'lancamentos', filter=Q(lancamentos__status=LancamentoExtrato.Status.PENDENTE), distinct=True
        ),
        _contagem_CONCILIADO=Count(
            'lancamentos', filter=Q(lancamentos__status=LancamentoExtrato.Status.CONCILIADO), distinct=True
        ),
        _contagem_IGNORADO=Count(
            'lancamentos', filter=Q(lancamentos__status=LancamentoExtrato.Status.IGNORADO), distinct=True
        ),
        _contagem_PONTE=Count(
            'lancamentos', filter=Q(lancamentos__status=LancamentoExtrato.Status.PONTE), distinct=True
        ),
        _soma_entradas=Sum('lancamentos__valor', filter=Q(lancamentos__valor__gt=0)),
        _soma_saidas=Sum('lancamentos__valor', filter=Q(lancamentos__valor__lt=0)),
    )


class ConciliacaoExtratoViewSet(EmpresaEscopoMixin, AutocompleteOrPaginationMixin, viewsets.ReadOnlyModelViewSet):
    rbac_modulo = 'financeiro'
    queryset = ExtratoBancario.objects.select_related('conta_financeira').all()
    serializer_class = ExtratoBancarioSerializer
    pagination_class = NexusPageNumberPagination

    def get_queryset(self):
        qs = ExtratoBancario.objects.select_related('conta_financeira').all()
        params = self.request.query_params
        conta_id = (params.get('conta_financeira') or '').strip()
        if conta_id.isdigit():
            qs = qs.filter(conta_financeira_id=int(conta_id))
        status_param = (params.get('status') or '').strip().upper()
        if status_param:
            qs = qs.filter(status=status_param)
        search = (params.get('search') or params.get('q') or '').strip()
        if search:
            qs = qs.filter(arquivo_nome__icontains=search)
        return _anotar_extratos_queryset(self.aplicar_escopo_empresa(qs))

    @action(detail=True, methods=['get'], url_path='lancamentos')
    def lancamentos(self, request, pk=None):
        extrato = self.get_object()
        qs = (
            LancamentoExtrato.objects
            .filter(extrato=extrato)
            .select_related('vinculo__baixa__titulo', 'vinculo__categoria', 'vinculo__centro_custo')
            .order_by('data', 'pk')
        )
        status_param = (request.query_params.get('status') or '').strip().upper()
        if status_param:
            qs = qs.filter(status=status_param)
        search = (request.query_params.get('search') or request.query_params.get('q') or '').strip()
        if search:
            qs = qs.filter(
                Q(descricao__icontains=search)
                | Q(documento__icontains=search)
                | Q(fitid__icontains=search)
            )
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(LancamentoExtratoSerializer(page, many=True).data)
        return Response(LancamentoExtratoSerializer(qs, many=True).data)

    @action(detail=True, methods=['get'], url_path='sugestoes')
    def sugestoes(self, request, pk=None):
        extrato = self.get_object()
        lancamento_id = (request.query_params.get('lancamento_id') or '').strip()
        if lancamento_id.isdigit():
            lancamentos = LancamentoExtrato.objects.filter(extrato=extrato, pk=int(lancamento_id))
        else:
            lancamentos = LancamentoExtrato.objects.filter(
                extrato=extrato, status=LancamentoExtrato.Status.PENDENTE
            ).order_by('data', 'pk')[:50]
        resultado = []
        for lancamento in lancamentos:
            sugestoes = sugerir_vinculos(extrato.conta_financeira, lancamento)
            resultado.append({
                'lancamento_id': lancamento.pk,
                'sugestoes': [
                    SugestaoVinculoSerializer(_sugestao_payload(s)).data for s in sugestoes
                ],
            })
        return Response(resultado)


class ConciliacaoLancamentoViewSet(EmpresaEscopoMixin, AutocompleteOrPaginationMixin, viewsets.ReadOnlyModelViewSet):
    rbac_modulo = 'financeiro'
    queryset = LancamentoExtrato.objects.select_related('extrato', 'vinculo__baixa').all()
    serializer_class = LancamentoExtratoSerializer
    pagination_class = NexusPageNumberPagination

    def get_queryset(self):
        qs = LancamentoExtrato.objects.select_related(
            'extrato', 'vinculo__baixa__titulo', 'vinculo__categoria', 'vinculo__centro_custo'
        ).all()
        params = self.request.query_params
        extrato_id = (params.get('extrato') or '').strip()
        if extrato_id.isdigit():
            qs = qs.filter(extrato_id=int(extrato_id))
        status_param = (params.get('status') or '').strip().upper()
        if status_param:
            qs = qs.filter(status=status_param)
        search = (params.get('search') or params.get('q') or '').strip()
        if search:
            qs = qs.filter(
                Q(descricao__icontains=search)
                | Q(documento__icontains=search)
                | Q(fitid__icontains=search)
            )
        return self.aplicar_escopo_empresa(qs).order_by('data', 'pk')

    @action(detail=True, methods=['post'], url_path='vincular')
    def vincular(self, request, pk=None):
        lancamento = self.get_object()
        serializer = VincularLancamentoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        baixa = get_object_or_404(BaixaFinanceira, pk=serializer.validated_data['baixa_id'])
        try:
            vincular_lancamento(lancamento=lancamento, baixa=baixa, usuario=request.user)
        except ConciliacaoError as exc:
            return _friendly_error(exc)
        lancamento.refresh_from_db()
        return Response(LancamentoExtratoSerializer(lancamento).data)

    @action(detail=True, methods=['post'], url_path='desvincular')
    def desvincular(self, request, pk=None):
        lancamento = self.get_object()
        try:
            desvincular_lancamento(lancamento=lancamento, usuario=request.user)
        except ConciliacaoError as exc:
            return _friendly_error(exc)
        lancamento.refresh_from_db()
        return Response(LancamentoExtratoSerializer(lancamento).data)

    @action(detail=True, methods=['post'], url_path='ignorar')
    def ignorar(self, request, pk=None):
        lancamento = self.get_object()
        serializer = IgnorarLancamentoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            ignorar_lancamento(
                lancamento=lancamento,
                motivo=serializer.validated_data['motivo'],
                usuario=request.user,
            )
        except ConciliacaoError as exc:
            return _friendly_error(exc)
        lancamento.refresh_from_db()
        return Response(LancamentoExtratoSerializer(lancamento).data)

    @action(detail=True, methods=['post'], url_path='ponte')
    def ponte(self, request, pk=None):
        lancamento = self.get_object()
        serializer = PonteLancamentoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dados = serializer.validated_data
        categoria = None
        centro_custo = None
        if dados.get('categoria'):
            categoria = get_object_or_404(CategoriaFinanceira, pk=dados['categoria'])
        if dados.get('centro_custo'):
            centro_custo = get_object_or_404(CentroCusto, pk=dados['centro_custo'])
        try:
            criar_ponte(
                lancamento=lancamento,
                tipo=dados['tipo'],
                motivo=dados['motivo'],
                categoria=categoria,
                centro_custo=centro_custo,
                observacoes=dados.get('observacoes', ''),
                usuario=request.user,
            )
        except ConciliacaoError as exc:
            return _friendly_error(exc)
        lancamento.refresh_from_db()
        return Response(LancamentoExtratoSerializer(lancamento).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def conciliacao_importar_extrato(request):
    """Importa um extrato OFX/CSV para uma conta financeira."""
    serializer = ImportarExtratoSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    conta = get_object_or_404(ContaFinanceira, pk=serializer.validated_data['conta_financeira'])
    arquivo = serializer.validated_data['arquivo']
    try:
        extrato, resumo = importar_extrato(
            conta=conta,
            arquivo_nome=arquivo.name,
            conteudo_bytes=arquivo.read(),
            usuario=request.user,
        )
    except ConciliacaoError as exc:
        return _friendly_error(exc)
    extrato = _anotar_extratos_queryset(
        ExtratoBancario.objects.select_related('conta_financeira').filter(pk=extrato.pk)
    ).first()
    return Response(
        {'extrato': ExtratoBancarioSerializer(extrato).data, 'resumo': resumo},
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def conciliacao_resumo(request):
    """Resumo de conciliação de uma conta no período (ERP × extrato)."""
    conta_id = (request.query_params.get('conta_financeira') or '').strip()
    if not conta_id.isdigit():
        return Response(
            {'mensagem': 'Informe conta_financeira.', 'detail': 'Informe conta_financeira.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    conta = get_object_or_404(ContaFinanceira, pk=int(conta_id))
    data_inicio, data_fim = resolver_periodo(
        request.query_params.get('periodo'),
        data_inicio=request.query_params.get('data_inicio'),
        data_fim=request.query_params.get('data_fim'),
    )
    return Response(resumo_conciliacao(conta=conta, data_inicio=data_inicio, data_fim=data_fim))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def financeiro_relatorio_margem(request):
    """Análise de Margem Realizada × Prevista (Proposta → Pedido → NF-e Saída, somente leitura)."""
    return Response(relatorio_margem_realizada_prevista(request.query_params))
