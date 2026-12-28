from django.urls import include, path
from apps.contador.views import (
    ChecklistItemView,
    ChecklistView,
    ExportarXmlsView,
    HistoricoView,
    PacoteFechamentoDownloadView,
    PacoteResumoView,
    PainelContadorView,
)
from nexus_erp.dashboard_views import (
    dashboard_comercial,
    dashboard_compras,
    dashboard_estoque,
    dashboard_expedicao,
    dashboard_financeiro,
    dashboard_fiscal,
    dashboard_home,
    dashboard_permissoes,
    dashboard_qualidade,
    dashboard_resumo,
)
from rest_framework.routers import DefaultRouter

from apps.apuracao_fiscal.views import ApuracaoFiscalPersistidaViewSet, ApuracaoView
from apps.core.app_views import app_contexto, busca_global, minha_conta
from apps.core.consulta_natural_views import ConsultaNaturalView
from apps.core.rbac_views import UsuarioEmpresaAcessoViewSet
from apps.core.minha_conta_views import alterar_senha
from apps.cadastros.colaborador_views import (
    ColaboradorViewSet,
    DependenteViewSet,
    EventoVinculoViewSet,
    VinculoViewSet,
)
from apps.cadastros.usuario_views import UsuarioViewSet
from apps.cadastros.views import (
    ClienteViewSet,
    EmpresaViewSet,
    EstadoViewSet,
    FornecedorViewSet,
    PaisViewSet,
    TransportadoraViewSet,
)
from apps.comercial.falta_comprar_views import FaltaComprarViewSet
from apps.comercial.views import PedidoCompraViewSet, PedidoVendaViewSet, PropostaViewSet
from apps.comercial.cotacao_fornecedor_views import CotacaoFornecedorViewSet
from apps.crm.public_views import site_lead_capture
from apps.crm.views import (
    AtividadeViewSet,
    ConversaoCrmComercialViewSet,
    HistoricoLeadViewSet,
    LeadViewSet,
    OportunidadeViewSet,
    conta_crm_historico,
    conta_crm_resumo,
    crm_dashboard,
)
from apps.notificacoes.views import NotificacaoViewSet
from apps.comercial.analise_financeira_views import AnaliseFinanceiraPropostaViewSet
from apps.comercial.vendedor_views import VendedorViewSet
from apps.contabil.views import BalanceteView, ContaViewSet, LancamentoViewSet
from apps.contabil.views_onda2 import (
    BalanceteOnda2View,
    BalancoContabilView,
    DreContabilView,
    LancamentoContabilViewSet,
    MapeamentoContabilViewSet,
    ObrigacaoSpedViewSet,
    PeriodoContabilViewSet,
    RazaoContabilView,
    SeedPlanoContabilView,
)
from apps.financeiro.views import (
    AcaoCobrancaViewSet,
    AprovacaoPagamentoViewSet,
    BaixaFinanceiraViewSet,
    ConfiguracaoFinanceiraViewSet,
    ContratoFinanceiroViewSet,
    PoliticaAprovacaoPagamentoViewSet,
    CategoriaFinanceiraViewSet,
    CentroCustoViewSet,
    ConciliacaoExtratoViewSet,
    ConciliacaoLancamentoViewSet,
    ContaFinanceiraViewSet,
    ContaPagarViewSet,
    ContaReceberViewSet,
    CreditoFinanceiroViewSet,
    conciliacao_importar_extrato,
    conciliacao_resumo,
    financeiro_formas_fixas,
    financeiro_inadimplencia,
    financeiro_painel,
    financeiro_relatorio_aging,
    financeiro_relatorio_categorias,
    financeiro_relatorio_categorias_pdf,
    financeiro_relatorio_centros_custo,
    financeiro_relatorio_clientes,
    financeiro_relatorio_clientes_pdf,
    financeiro_relatorio_contas_pagar,
    financeiro_relatorio_contas_pagar_pdf,
    financeiro_relatorio_contas_receber,
    financeiro_relatorio_contas_receber_pdf,
    financeiro_relatorio_dre,
    financeiro_relatorio_dre_pdf,
    financeiro_relatorio_fluxo_caixa,
    financeiro_relatorio_fluxo_previsto,
    financeiro_relatorio_fluxo_previsto_pdf,
    financeiro_relatorio_fornecedores,
    financeiro_relatorio_fornecedores_pdf,
    financeiro_relatorio_margem,
    financeiro_resumo_operacional,
)
from apps.expedicao.canhoto_views import CanhotoEntregaViewSet
from apps.expedicao.motorista_views import (
    AbastecimentoRotaView,
    AcaoMotoristaView,
    ComprovanteDespesaView,
    DespesasRotaView,
    PedagioRotaView,
    QuilometragemRotaView,
    AdicionarParadaView,
    ConcluirParadaView,
    ConferirCargaView,
    DocumentosDisponiveisView,
    MelhorRotaView,
    OpcoesMotoristaView,
    ReordenarRotaView,
    RotaMotoristaView,
)
from apps.fiscal.ordem_montagem_views import OrdemMontagemViewSet
from apps.comercial.benchmark_views import (
    AlcadaCompraViewSet,
    AprovacaoPedidoCompraViewSet,
    ItemTabelaPrecoViewSet,
    ItemVendaTriangularViewSet,
    TabelaPrecoViewSet,
    VendaTriangularViewSet,
)
from apps.contabil.ativo_fixo_views import AtivoFixoViewSet
from apps.financeiro.orcamento_views import OrcamentoViewSet
from apps.fiscal.ordem_corte_views import ItemOrdemCorteViewSet, OrdemCorteViewSet
from apps.fiscal.estoque_avancado_views import (
    DepositoEstoqueViewSet,
    InventarioEstoqueViewSet,
    LocalizacaoEstoqueViewSet,
    MovimentacaoEstoqueManualViewSet,
    PainelEstoqueAvancadoViewSet,
    ParametroEstoqueProdutoViewSet,
    ReservaEstoqueViewSet,
)
from apps.expedicao.views import ExpedicaoViewSet
from apps.corridas.views import CorridaViewSet
from apps.fiscal.nfe_integracao.views import NFeSefazIntegracaoViewSet
from apps.fiscal.central_dfe.views import CentralDfeViewSet
from apps.fiscal.guia_difal_views import GuiaDifalFcpViewSet
from apps.fiscal.dfe_recebidos.views import DfeRecebidosCapturaView
from apps.fiscal.manifestacao_destinatario.views import ManifestacaoDestinatarioViewSet
from apps.fiscal.redesenho_views import (
    CertificadosDigitaisView,
    LivrosRelatoriosView,
    MdfeViewSet,
    PainelFiscalView,
    TrilhaFiscalView,
)
from apps.fiscal.views import (
    AlocacaoAtendimentoEventoViewSet,
    AlocacaoAtendimentoViewSet,
    AtendimentosOperacionaisViewSet,
    AtendimentoEstoqueViewSet,
    CTeEntradaViewSet,
    CTeHistoricoImportadoViewSet,
    ConferenciaItemFiscalViewSet,
    EstoqueKardexViewSet,
    EstoqueSaldosConsolidadosViewSet,
    EstoqueSaldosViewSet,
    EstoqueViewSet,
    NFeEntradaViewSet,
    NFeEntradaHistoricaImportadaViewSet,
    NFeSaidaHistoricaImportadaViewSet,
    NFeNumeracaoConfiguracaoViewSet,
    NFeSaidaViewSet,
    PainelFiscalGerencialHistoricoViewSet,
)
from apps.produtos.views import (
    FamiliaProdutoViewSet,
    FamiliaProdutoPolegadaPermitidaViewSet,
    FamiliaProdutoRoscaConexaoPermitidaViewSet,
    FamiliaProdutoSchedulePermitidoViewSet,
    NcmViewSet,
    PolegadaViewSet,
    ProdutoViewSet,
    RoscaConexaoViewSet,
    ScheduleEspessuraViewSet,
)
from apps.produtos.material_views import MaterialViewSet
from apps.produtos.views_equivalencia import (
    FornecedorComposicaoEquivalenciaViewSet,
    FornecedorProdutoEquivalenciaViewSet,
    ProdutoComposicaoViewSet,
)
from apps.qualidade.rnc_rma_views import (
    AcaoCorretivaViewSet,
    AutorizacaoDevolucaoViewSet,
    RegistroNaoConformidadeViewSet,
)
from apps.qualidade.views import (
    CertificadoFornecedorEntradaViewSet,
    CertificadoQualidadeViewSet,
    CertificadoViewSet,
)
from apps.regras_fiscais.views import (
    AliquotaIbsCbsVigenciaViewSet,
    AliquotaIcmsUFViewSet,
    AliquotaImpostoSeletivoVigenciaViewSet,
    CalendarioTransicaoReformaViewSet,
    CatalogoClassificacaoTributariaViewSet,
    CatalogoCstIbsCbsViewSet,
    CenarioFiscalEntradaViewSet,
    CenarioFiscalSaidaViewSet,
    RegraFiscalEntradaViewSet,
    RegraFiscalSaidaViewSet,
    RegraFiscalViewSet,
    RegraReformaTributariaViewSet,
)

router = DefaultRouter()
router.register(r'empresas', EmpresaViewSet, basename='empresa')
router.register(r'paises', PaisViewSet, basename='pais')
router.register(r'estados', EstadoViewSet, basename='estado')
router.register(r'rbac/acessos', UsuarioEmpresaAcessoViewSet, basename='rbac-acesso')
router.register(r'colaboradores', ColaboradorViewSet, basename='colaborador')
router.register(r'vinculos', VinculoViewSet, basename='vinculo')
router.register(r'eventos-vinculo', EventoVinculoViewSet, basename='evento-vinculo')
router.register(r'dependentes', DependenteViewSet, basename='dependente')
router.register(r'usuarios', UsuarioViewSet, basename='usuario')
router.register(r'clientes', ClienteViewSet, basename='cliente')
router.register(r'fornecedores', FornecedorViewSet, basename='fornecedor')
router.register(r'transportadoras', TransportadoraViewSet, basename='transportadora')
router.register(r'produtos', ProdutoViewSet, basename='produto')
router.register(r'produto-composicoes', ProdutoComposicaoViewSet, basename='produto-composicao')
router.register(r'fornecedor-produto-equivalencias', FornecedorProdutoEquivalenciaViewSet, basename='fornecedor-produto-equivalencia')
router.register(
    r'fornecedor-composicao-equivalencias',
    FornecedorComposicaoEquivalenciaViewSet,
    basename='fornecedor-composicao-equivalencia',
)
router.register(r'familias-produto', FamiliaProdutoViewSet, basename='familiaproduto')
router.register(r'familias-produto-polegadas-permitidas', FamiliaProdutoPolegadaPermitidaViewSet, basename='familia-polegada-permitida')
router.register(r'familias-produto-roscas-permitidas', FamiliaProdutoRoscaConexaoPermitidaViewSet, basename='familia-rosca-permitida')
router.register(r'familias-produto-schedules-permitidos', FamiliaProdutoSchedulePermitidoViewSet, basename='familia-schedule-permitido')
router.register(r'roscas-conexao', RoscaConexaoViewSet, basename='roscaconexao')
router.register(r'schedules-espessura', ScheduleEspessuraViewSet, basename='scheduleespessura')
router.register(r'polegadas', PolegadaViewSet, basename='polegada')
router.register(r'ncms', NcmViewSet, basename='ncm')
router.register(r'materiais', MaterialViewSet, basename='material')
router.register(r'expedicoes', ExpedicaoViewSet, basename='expedicao')
router.register(r'canhotos', CanhotoEntregaViewSet, basename='canhoto')
router.register(r'estoque-avancado/painel', PainelEstoqueAvancadoViewSet, basename='estoque-avancado-painel')
router.register(r'estoque-avancado/depositos', DepositoEstoqueViewSet, basename='estoque-avancado-deposito')
router.register(r'estoque-avancado/localizacoes', LocalizacaoEstoqueViewSet, basename='estoque-avancado-localizacao')
router.register(r'estoque-avancado/parametros', ParametroEstoqueProdutoViewSet, basename='estoque-avancado-parametro')
router.register(r'estoque-avancado/reservas', ReservaEstoqueViewSet, basename='estoque-avancado-reserva')
router.register(r'estoque-avancado/inventarios', InventarioEstoqueViewSet, basename='estoque-avancado-inventario')
router.register(r'estoque-avancado/movimentacoes', MovimentacaoEstoqueManualViewSet, basename='estoque-avancado-movimentacao')
router.register(r'ordens-montagem', OrdemMontagemViewSet, basename='ordem-montagem')
# Benchmark leva 2: tabela de preço, venda triangular, alçada de compras,
# ativo fixo, orçamento e ordem de corte.
router.register(r'comercial/tabelas-preco', TabelaPrecoViewSet, basename='comercial-tabela-preco')
router.register(r'comercial/itens-tabela-preco', ItemTabelaPrecoViewSet, basename='comercial-item-tabela-preco')
router.register(r'comercial/vendas-triangulares', VendaTriangularViewSet, basename='comercial-venda-triangular')
router.register(r'comercial/itens-venda-triangular', ItemVendaTriangularViewSet, basename='comercial-item-venda-triangular')
router.register(r'compras/alcadas', AlcadaCompraViewSet, basename='compras-alcada')
router.register(r'compras/aprovacoes', AprovacaoPedidoCompraViewSet, basename='compras-aprovacao')
router.register(r'contabil/ativos-fixos', AtivoFixoViewSet, basename='contabil-ativo-fixo')
router.register(r'financeiro/orcamentos', OrcamentoViewSet, basename='financeiro-orcamento')
router.register(r'ordens-corte', OrdemCorteViewSet, basename='ordem-corte')
router.register(r'itens-ordem-corte', ItemOrdemCorteViewSet, basename='item-ordem-corte')
router.register(r'qualidade/rncs', RegistroNaoConformidadeViewSet, basename='qualidade-rnc')
router.register(r'qualidade/rmas', AutorizacaoDevolucaoViewSet, basename='qualidade-rma')
router.register(r'qualidade/acoes-corretivas', AcaoCorretivaViewSet, basename='qualidade-acao-corretiva')
router.register(r'corridas', CorridaViewSet, basename='corrida')
router.register(r'regras-fiscais', RegraFiscalViewSet, basename='regrafiscal')
router.register(r'regras-fiscais-entrada', RegraFiscalEntradaViewSet, basename='regrafiscal-entrada')
router.register(
    r'cenarios-fiscais-entrada',
    CenarioFiscalEntradaViewSet,
    basename='cenario-fiscal-entrada',
)
router.register(r'regras-fiscais-saida', RegraFiscalSaidaViewSet, basename='regrafiscal-saida')
router.register(
    r'cenarios-fiscais-saida',
    CenarioFiscalSaidaViewSet,
    basename='cenario-fiscal-saida',
)
router.register(
    r'aliquotas-icms-uf',
    AliquotaIcmsUFViewSet,
    basename='aliquota-icms-uf',
)
router.register(
    r'reforma-cst-ibs-cbs',
    CatalogoCstIbsCbsViewSet,
    basename='reforma-cst-ibs-cbs',
)
router.register(
    r'reforma-classificacoes-tributarias',
    CatalogoClassificacaoTributariaViewSet,
    basename='reforma-classificacao-tributaria',
)
router.register(
    r'reforma-calendario-transicao',
    CalendarioTransicaoReformaViewSet,
    basename='reforma-calendario-transicao',
)
router.register(
    r'reforma-aliquotas-ibs-cbs',
    AliquotaIbsCbsVigenciaViewSet,
    basename='reforma-aliquota-ibs-cbs',
)
router.register(
    r'reforma-aliquotas-is',
    AliquotaImpostoSeletivoVigenciaViewSet,
    basename='reforma-aliquota-is',
)
router.register(
    r'reforma-regras',
    RegraReformaTributariaViewSet,
    basename='reforma-regra',
)
router.register(r'vendedores', VendedorViewSet, basename='vendedor')
router.register(r'propostas', PropostaViewSet, basename='proposta')
router.register(r'cotacoes-fornecedores', CotacaoFornecedorViewSet, basename='cotacao-fornecedor')
router.register(r'analises-financeiras', AnaliseFinanceiraPropostaViewSet, basename='analise-financeira')
router.register(r'pedidos-venda', PedidoVendaViewSet, basename='pedidovenda')
router.register(r'pedidos-compra', PedidoCompraViewSet, basename='pedidocompra')
router.register(r'compras/falta-comprar', FaltaComprarViewSet, basename='falta-comprar')
router.register(r'crm/leads', LeadViewSet, basename='crm-lead')
router.register(r'crm/oportunidades', OportunidadeViewSet, basename='crm-oportunidade')
router.register(r'crm/atividades', AtividadeViewSet, basename='crm-atividade')
router.register(r'crm/historico-leads', HistoricoLeadViewSet, basename='crm-historico-lead')
router.register(r'crm/conversoes', ConversaoCrmComercialViewSet, basename='crm-conversao')
router.register(r'notificacoes', NotificacaoViewSet, basename='notificacao')
router.register(r'nf-entradas', NFeEntradaViewSet, basename='nfentrada')
router.register(r'nf-saidas', NFeSaidaViewSet, basename='nfsaida')
router.register(r'fiscal/guias-difal-fcp', GuiaDifalFcpViewSet, basename='guia-difal-fcp')
router.register(r'fiscal/mdfe', MdfeViewSet, basename='fiscal-mdfe')
router.register(r'nfe-numeracoes', NFeNumeracaoConfiguracaoViewSet, basename='nfe-numeracao')
router.register(r'nfe-sefaz-status', NFeSefazIntegracaoViewSet, basename='nfe-sefaz-status')
router.register(
    r'nf-saidas-historicas-importadas',
    NFeSaidaHistoricaImportadaViewSet,
    basename='nf-saida-hist-importada',
)
router.register(
    r'nf-entradas-historicas-importadas',
    NFeEntradaHistoricaImportadaViewSet,
    basename='nf-entrada-hist-importada',
)
router.register(r'conferencia/items', ConferenciaItemFiscalViewSet, basename='conferencia-item-fiscal')
router.register(r'cte-entradas', CTeEntradaViewSet, basename='cteentrada')
router.register(r'cte-historicos-importados', CTeHistoricoImportadoViewSet, basename='cte-hist-importado')
router.register(r'painel-fiscal-gerencial-historico', PainelFiscalGerencialHistoricoViewSet, basename='painel-fiscal-gerencial')
router.register(r'central-dfe', CentralDfeViewSet, basename='central-dfe')
router.register(
    r'fiscal/manifestacao-destinatario',
    ManifestacaoDestinatarioViewSet,
    basename='manifestacao-destinatario',
)
router.register(r'estoque', EstoqueViewSet, basename='estoque')
router.register(r'estoque/kardex', EstoqueKardexViewSet, basename='estoque-kardex')
router.register(r'estoque/saldos', EstoqueSaldosViewSet, basename='estoque-saldos')
router.register(
    r'estoque/saldos-consolidados',
    EstoqueSaldosConsolidadosViewSet,
    basename='estoque-saldos-consolidados',
)
router.register(r'atendimentos-estoque', AtendimentoEstoqueViewSet, basename='atendimento-estoque')
router.register(
    r'atendimentos-operacionais',
    AtendimentosOperacionaisViewSet,
    basename='atendimento-operacional',
)
router.register(r'alocacoes-atendimento', AlocacaoAtendimentoViewSet, basename='alocacao-atendimento')
router.register(
    r'alocacoes-atendimento-eventos',
    AlocacaoAtendimentoEventoViewSet,
    basename='alocacao-atendimento-evento',
)
router.register(r'contas', ContaViewSet, basename='conta')
router.register(r'lancamentos', LancamentoViewSet, basename='lancamento')
router.register(r'contabil/lancamentos-contabeis', LancamentoContabilViewSet, basename='contabil-lancamento')
router.register(r'contabil/mapeamentos', MapeamentoContabilViewSet, basename='contabil-mapeamento')
router.register(r'contabil/obrigacoes-sped', ObrigacaoSpedViewSet, basename='contabil-obrigacao-sped')
router.register(r'contabil/periodos', PeriodoContabilViewSet, basename='contabil-periodo')
router.register(r'certificados', CertificadoViewSet, basename='certificado')
router.register(r'certificados-qualidade', CertificadoQualidadeViewSet, basename='certificado-qualidade')
router.register(r'certificados-fornecedor', CertificadoFornecedorEntradaViewSet, basename='certificado-fornecedor')
router.register(r'financeiro/contas', ContaFinanceiraViewSet, basename='financeiro-conta')
router.register(r'financeiro/categorias', CategoriaFinanceiraViewSet, basename='financeiro-categoria')
router.register(r'financeiro/centros-custo', CentroCustoViewSet, basename='financeiro-centro-custo')
router.register(r'financeiro/contas-receber', ContaReceberViewSet, basename='financeiro-conta-receber')
router.register(r'financeiro/contas-pagar', ContaPagarViewSet, basename='financeiro-conta-pagar')
router.register(r'financeiro/baixas', BaixaFinanceiraViewSet, basename='financeiro-baixa')
router.register(r'financeiro/creditos', CreditoFinanceiroViewSet, basename='financeiro-credito')
router.register(r'financeiro/conciliacao/extratos', ConciliacaoExtratoViewSet, basename='financeiro-conciliacao-extrato')
router.register(r'financeiro/conciliacao/lancamentos', ConciliacaoLancamentoViewSet, basename='financeiro-conciliacao-lancamento')
router.register(r'financeiro/configuracao', ConfiguracaoFinanceiraViewSet, basename='financeiro-configuracao')
router.register(r'financeiro/acoes-cobranca', AcaoCobrancaViewSet, basename='financeiro-acao-cobranca')
router.register(r'financeiro/politicas-aprovacao', PoliticaAprovacaoPagamentoViewSet, basename='financeiro-politica-aprovacao')
router.register(r'financeiro/aprovacoes', AprovacaoPagamentoViewSet, basename='financeiro-aprovacao')
router.register(r'financeiro/contratos', ContratoFinanceiroViewSet, basename='financeiro-contrato')
router.register(
    r'fiscal/apuracoes',
    ApuracaoFiscalPersistidaViewSet,
    basename='fiscal-apuracoes',
)

urlpatterns = [
    path(
        'crm/public/site-leads/',
        site_lead_capture,
        name='crm-public-site-leads',
    ),
    path(
        'crm/contas/<int:cliente_id>/resumo/',
        conta_crm_resumo,
        name='crm-conta-resumo',
    ),
    path(
        'crm/dashboard/',
        crm_dashboard,
        name='crm-dashboard',
    ),
    path(
        'crm/contas/<int:cliente_id>/historico/',
        conta_crm_historico,
        name='crm-conta-historico',
    ),
    # Rotas explícitas: garantem endpoints críticos mesmo com runserver --noreload (Docker).
    # Após alterar apps/api_urls.py ou views, reinicie: docker compose restart backend
    path('auditoria/', include('apps.auditoria.urls')),
    path('chatter/', include('apps.chatter.urls')),
    path('representacao/', include('apps.representacao.urls')),
    path('rh/', include('apps.folha_rh.urls')),
    path('emails/', include('apps.emails.urls')),
    path(
        'central-dfe/',
        CentralDfeViewSet.as_view({'get': 'list'}),
        name='central-dfe-list-explicit',
    ),
    path(
        'central-dfe/<int:pk>/armazenar-xml-nfe/',
        CentralDfeViewSet.as_view({'post': 'armazenar_xml_nfe'}),
        name='central-dfe-armazenar-xml-nfe-explicit',
    ),
    path(
        'central-dfe/<int:pk>/armazenar-xml-cte/',
        CentralDfeViewSet.as_view({'post': 'armazenar_xml_cte'}),
        name='central-dfe-armazenar-xml-cte-explicit',
    ),
    path(
        'dfe-recebidos/capturar/',
        DfeRecebidosCapturaView.as_view(),
        name='dfe-recebidos-capturar',
    ),
    path(
        'fiscal/manifestacao-destinatario/',
        ManifestacaoDestinatarioViewSet.as_view({'get': 'list'}),
        name='manifestacao-destinatario-list-explicit',
    ),
    path(
        'fiscal/manifestacao-destinatario/iniciar-por-chave/',
        ManifestacaoDestinatarioViewSet.as_view({'post': 'iniciar_por_chave'}),
        name='manifestacao-destinatario-iniciar-por-chave-explicit',
    ),
    path(
        'fiscal/manifestacao-destinatario/consultar/',
        ManifestacaoDestinatarioViewSet.as_view({'post': 'consultar'}),
        name='manifestacao-destinatario-consultar-explicit',
    ),
    path(
        'fiscal/manifestacao-destinatario/fechamento-preview/',
        ManifestacaoDestinatarioViewSet.as_view({'get': 'fechamento_preview'}),
        name='manifestacao-destinatario-fechamento-explicit',
    ),
    path(
        'fiscal/manifestacao-destinatario/<int:pk>/',
        ManifestacaoDestinatarioViewSet.as_view({'get': 'retrieve'}),
        name='manifestacao-destinatario-detail-explicit',
    ),
    path(
        'fiscal/manifestacao-destinatario/<int:pk>/manifestar/',
        ManifestacaoDestinatarioViewSet.as_view({'post': 'manifestar'}),
        name='manifestacao-destinatario-manifestar-explicit',
    ),
    path(
        'fiscal/manifestacao-destinatario/<int:pk>/baixar-xml/',
        ManifestacaoDestinatarioViewSet.as_view({'post': 'baixar_xml'}),
        name='manifestacao-destinatario-baixar-xml-explicit',
    ),
    path(
        'pedidos-compra/<int:pk>/pdf/',
        PedidoCompraViewSet.as_view({'get': 'pdf'}),
        name='pedidocompra-pdf',
    ),
    path(
        'regras-fiscais/simular/',
        RegraFiscalViewSet.as_view({'post': 'simular'}),
        name='regrafiscal-simular-explicit',
    ),
    path(
        'cenarios-fiscais-saida/',
        CenarioFiscalSaidaViewSet.as_view({'get': 'list', 'post': 'create'}),
        name='cenario-fiscal-saida-list-explicit',
    ),
    path(
        'cenarios-fiscais-saida/<int:pk>/',
        CenarioFiscalSaidaViewSet.as_view({'get': 'retrieve', 'patch': 'partial_update', 'put': 'update', 'delete': 'destroy'}),
        name='cenario-fiscal-saida-detail-explicit',
    ),
    path(
        'cenarios-fiscais-saida/<int:pk>/escopos/',
        CenarioFiscalSaidaViewSet.as_view({'get': 'escopos', 'post': 'escopos'}),
        name='cenario-fiscal-saida-escopos-explicit',
    ),
    path(
        'cenarios-fiscais-saida/<int:pk>/escopos/<int:escopo_id>/matriz/',
        CenarioFiscalSaidaViewSet.as_view({'get': 'matriz_escopo'}),
        name='cenario-fiscal-saida-matriz-explicit',
    ),
    path('', include(router.urls)),
    path('dashboard/permissoes/', dashboard_permissoes, name='dashboard-permissoes'),
    path('dashboard/home/', dashboard_home, name='dashboard-home'),
    path('dashboard/comercial/', dashboard_comercial, name='dashboard-comercial'),
    path('dashboard/fiscal/', dashboard_fiscal, name='dashboard-fiscal'),
    path('dashboard/estoque/', dashboard_estoque, name='dashboard-estoque'),
    path('dashboard/expedicao/', dashboard_expedicao, name='dashboard-expedicao'),
    path('motorista/rota/', RotaMotoristaView.as_view(), name='motorista-rota'),
    path('motorista/opcoes/', OpcoesMotoristaView.as_view(), name='motorista-opcoes'),
    path('motorista/rota/reordenar/', ReordenarRotaView.as_view(), name='motorista-rota-reordenar'),
    path('motorista/rota/melhor-rota/', MelhorRotaView.as_view(), name='motorista-rota-melhor-rota'),
    path('motorista/paradas/<int:pk>/acao/', AcaoMotoristaView.as_view(), name='motorista-parada-acao'),
    path('motorista/paradas/<int:pk>/concluir/', ConcluirParadaView.as_view(), name='motorista-parada-concluir'),
    path('motorista/documentos/', DocumentosDisponiveisView.as_view(), name='motorista-documentos'),
    path('motorista/rota/adicionar/', AdicionarParadaView.as_view(), name='motorista-rota-adicionar'),
    path('motorista/paradas/<int:pk>/conferir-carga/', ConferirCargaView.as_view(), name='motorista-parada-conferir-carga'),
    path('motorista/pedagios/', PedagioRotaView.as_view(), name='motorista-pedagios'),
    path('motorista/abastecimentos/', AbastecimentoRotaView.as_view(), name='motorista-abastecimentos'),
    path('motorista/quilometragem/', QuilometragemRotaView.as_view(), name='motorista-quilometragem'),
    path('motorista/despesas/', DespesasRotaView.as_view(), name='motorista-despesas'),
    path('motorista/despesas/<str:tipo>/<int:pk>/comprovante/', ComprovanteDespesaView.as_view(), name='motorista-despesa-comprovante'),
    path('dashboard/compras/', dashboard_compras, name='dashboard-compras'),
    path('dashboard/qualidade/', dashboard_qualidade, name='dashboard-qualidade'),
    path('dashboard/financeiro/', dashboard_financeiro, name='dashboard-financeiro'),
    path('contador/painel/', PainelContadorView.as_view(), name='contador-painel'),
    path('contador/pacote-fechamento/resumo/', PacoteResumoView.as_view(), name='contador-pacote-resumo'),
    path('contador/pacote-fechamento/baixar/', PacoteFechamentoDownloadView.as_view(), name='contador-pacote-baixar'),
    path('contador/exportar-xmls/', ExportarXmlsView.as_view(), name='contador-exportar-xmls'),
    path('contador/checklist/', ChecklistView.as_view(), name='contador-checklist'),
    path('contador/checklist/<int:pk>/', ChecklistItemView.as_view(), name='contador-checklist-item'),
    path('contador/historico/', HistoricoView.as_view(), name='contador-historico'),
    path('financeiro/resumo/', financeiro_resumo_operacional, name='financeiro-resumo'),
    path('financeiro/painel/', financeiro_painel, name='financeiro-painel'),
    path('financeiro/inadimplencia/', financeiro_inadimplencia, name='financeiro-inadimplencia'),
    path('financeiro/conciliacao/importar/', conciliacao_importar_extrato, name='financeiro-conciliacao-importar'),
    path('financeiro/conciliacao/resumo/', conciliacao_resumo, name='financeiro-conciliacao-resumo'),
    path('financeiro/formas-fixas/', financeiro_formas_fixas, name='financeiro-formas-fixas'),
    path(
        'financeiro/relatorios/contas-receber/',
        financeiro_relatorio_contas_receber,
        name='financeiro-relatorio-cr',
    ),
    path(
        'financeiro/relatorios/contas-pagar/',
        financeiro_relatorio_contas_pagar,
        name='financeiro-relatorio-cp',
    ),
    path(
        'financeiro/relatorios/fluxo-previsto/',
        financeiro_relatorio_fluxo_previsto,
        name='financeiro-relatorio-fluxo',
    ),
    path(
        'financeiro/relatorios/categorias/',
        financeiro_relatorio_categorias,
        name='financeiro-relatorio-categorias',
    ),
    path(
        'financeiro/relatorios/clientes/',
        financeiro_relatorio_clientes,
        name='financeiro-relatorio-clientes',
    ),
    path(
        'financeiro/relatorios/fornecedores/',
        financeiro_relatorio_fornecedores,
        name='financeiro-relatorio-fornecedores',
    ),
    path(
        'financeiro/relatorios/contas-receber/pdf/',
        financeiro_relatorio_contas_receber_pdf,
        name='financeiro-relatorio-cr-pdf',
    ),
    path(
        'financeiro/relatorios/contas-pagar/pdf/',
        financeiro_relatorio_contas_pagar_pdf,
        name='financeiro-relatorio-cp-pdf',
    ),
    path(
        'financeiro/relatorios/fluxo-previsto/pdf/',
        financeiro_relatorio_fluxo_previsto_pdf,
        name='financeiro-relatorio-fluxo-pdf',
    ),
    path(
        'financeiro/relatorios/categorias/pdf/',
        financeiro_relatorio_categorias_pdf,
        name='financeiro-relatorio-categorias-pdf',
    ),
    path(
        'financeiro/relatorios/clientes/pdf/',
        financeiro_relatorio_clientes_pdf,
        name='financeiro-relatorio-clientes-pdf',
    ),
    path(
        'financeiro/relatorios/fornecedores/pdf/',
        financeiro_relatorio_fornecedores_pdf,
        name='financeiro-relatorio-fornecedores-pdf',
    ),
    path(
        'financeiro/relatorios/aging/',
        financeiro_relatorio_aging,
        name='financeiro-relatorio-aging',
    ),
    path(
        'financeiro/relatorios/centros-custo/',
        financeiro_relatorio_centros_custo,
        name='financeiro-relatorio-centros-custo',
    ),
    path(
        'financeiro/relatorios/fluxo-caixa/',
        financeiro_relatorio_fluxo_caixa,
        name='financeiro-relatorio-fluxo-caixa',
    ),
    path(
        'financeiro/relatorios/dre/',
        financeiro_relatorio_dre,
        name='financeiro-relatorio-dre',
    ),
    path(
        'financeiro/relatorios/dre/pdf/',
        financeiro_relatorio_dre_pdf,
        name='financeiro-relatorio-dre-pdf',
    ),
    path(
        'financeiro/relatorios/margem/',
        financeiro_relatorio_margem,
        name='financeiro-relatorio-margem',
    ),
    path('app/contexto/', app_contexto, name='app-contexto'),
    path('busca-global/', busca_global, name='busca-global'),
    path('consulta-natural/', ConsultaNaturalView.as_view(), name='consulta-natural'),
    path('minha-conta/', minha_conta, name='minha-conta'),
    path('minha-conta/alterar-senha/', alterar_senha, name='minha-conta-alterar-senha'),
    path('dashboard/resumo/', dashboard_resumo, name='dashboard-resumo'),
    path('fiscal/apuracao/', ApuracaoView.as_view(), name='fiscal-apuracao'),
    path('fiscal/painel/', PainelFiscalView.as_view(), name='fiscal-painel'),
    path('fiscal/trilha/', TrilhaFiscalView.as_view(), name='fiscal-trilha'),
    path(
        'fiscal/certificados-digitais/',
        CertificadosDigitaisView.as_view(),
        name='fiscal-certificados-digitais',
    ),
    path(
        'fiscal/livros-relatorios/',
        LivrosRelatoriosView.as_view(),
        name='fiscal-livros-relatorios',
    ),
    path('apuracao/', ApuracaoView.as_view(), name='apuracao'),
    path('balancete/', BalanceteView.as_view(), name='balancete'),
    path('contabil/relatorios/balancete/', BalanceteOnda2View.as_view(), name='contabil-balancete-onda2'),
    path('contabil/relatorios/dre/', DreContabilView.as_view(), name='contabil-dre'),
    path('contabil/relatorios/balanco/', BalancoContabilView.as_view(), name='contabil-balanco'),
    path('contabil/relatorios/razao/', RazaoContabilView.as_view(), name='contabil-razao'),
    path('contabil/plano/seed/', SeedPlanoContabilView.as_view(), name='contabil-plano-seed'),
    path(
        'familias/<int:pk>/propagar-descricoes/',
        FamiliaProdutoViewSet.as_view({'post': 'propagar_descricoes'}),
        name='familia-propagar-descricoes',
    ),
]
