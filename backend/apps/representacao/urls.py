"""Rotas REST do módulo de Representação Comercial (/api/representacao/)."""

from __future__ import annotations

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.representacao.views import (
    ConfiguracaoNfseEmpresaViewSet,
    ContaReceberComissaoViewSet,
    ContatoRepresentadaViewSet,
    ContratoRepresentacaoVersaoViewSet,
    ContratoRepresentacaoViewSet,
    DashboardRepresentacaoAPIView,
    DocumentoFiscalTerceiroViewSet,
    EmpresaRepresentadaViewSet,
    EventoComercialRepresentacaoViewSet,
    EventoFinanceiroOperacaoRepresentacaoViewSet,
    EventoFiscalDocumentoTerceiroViewSet,
    FechamentoComissaoViewSet,
    FilialRepresentadaAutorizadaViewSet,
    LancamentoComissaoViewSet,
    LoteImportacaoXmlRepresentacaoViewSet,
    NfseComissaoViewSet,
    ParametroTributarioRepresentacaoViewSet,
    PedidoRepresentacaoViewSet,
    RegraComissaoFaixaViewSet,
    RelatorioRepresentacaoAPIView,
    TiposRelatoriosRepresentacaoAPIView,
)

router = DefaultRouter()
router.register(r'representadas', EmpresaRepresentadaViewSet, basename='rep-representada')
router.register(r'filiais-autorizadas', FilialRepresentadaAutorizadaViewSet, basename='rep-filial-autorizada')
router.register(r'contatos', ContatoRepresentadaViewSet, basename='rep-contato')
router.register(r'contratos', ContratoRepresentacaoViewSet, basename='rep-contrato')
router.register(r'contrato-versoes', ContratoRepresentacaoVersaoViewSet, basename='rep-contrato-versao')
router.register(r'faixas-comissao', RegraComissaoFaixaViewSet, basename='rep-faixa-comissao')
router.register(r'pedidos', PedidoRepresentacaoViewSet, basename='rep-pedido')
router.register(r'documentos-terceiros', DocumentoFiscalTerceiroViewSet, basename='rep-doc-terceiro')
router.register(r'importacoes-xml', LoteImportacaoXmlRepresentacaoViewSet, basename='rep-lote-xml')
router.register(r'eventos-fiscais', EventoFiscalDocumentoTerceiroViewSet, basename='rep-evento-fiscal')
router.register(r'eventos-comerciais', EventoComercialRepresentacaoViewSet, basename='rep-evento-comercial')
router.register(r'eventos-financeiros', EventoFinanceiroOperacaoRepresentacaoViewSet, basename='rep-evento-financeiro')
router.register(r'lancamentos-comissao', LancamentoComissaoViewSet, basename='rep-lancamento-comissao')
router.register(r'fechamentos', FechamentoComissaoViewSet, basename='rep-fechamento')
router.register(
    r'parametros-tributarios',
    ParametroTributarioRepresentacaoViewSet,
    basename='rep-parametro-tributario',
)
router.register(
    r'nfse-configuracao',
    ConfiguracaoNfseEmpresaViewSet,
    basename='rep-nfse-configuracao',
)
router.register(r'nfse', NfseComissaoViewSet, basename='rep-nfse')
router.register(r'contas-receber', ContaReceberComissaoViewSet, basename='rep-conta-receber')

urlpatterns = [
    path('dashboard/', DashboardRepresentacaoAPIView.as_view(), name='rep-dashboard'),
    path('relatorios/', TiposRelatoriosRepresentacaoAPIView.as_view(), name='rep-relatorios-lista'),
    path(
        'relatorios/<str:tipo>/',
        RelatorioRepresentacaoAPIView.as_view(),
        name='rep-relatorio-detalhe',
    ),
    path('', include(router.urls)),
]
