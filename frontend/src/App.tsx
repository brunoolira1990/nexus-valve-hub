import { lazy, Suspense } from "react";
import { BrowserRouter, Route, Routes, Navigate } from "react-router-dom";
import { Toaster } from "sonner";
import { PrivateRoute } from "./components/PrivateRoute";
import { MainLayout } from "./components/MainLayout";
import Login from "./pages/Login";
import AppsHome from "./pages/Apps/AppsHome";
import DashboardHome from "./pages/dashboard/DashboardHome";
import DashboardComercial from "./pages/dashboard/DashboardComercial";
import DashboardFiscal from "./pages/dashboard/DashboardFiscal";
import DashboardEstoque from "./pages/dashboard/DashboardEstoque";
import DashboardExpedicao from "./pages/dashboard/DashboardExpedicao";
import DashboardCompras from "./pages/dashboard/DashboardCompras";
import DashboardQualidade from "./pages/dashboard/DashboardQualidade";
import DashboardFinanceiro from "./pages/dashboard/DashboardFinanceiro";
import ModuloEmBreve from "./pages/modulos/ModuloEmBreve";
import CRM from "./pages/crm/CRM";
import CRMLeads from "./pages/crm/CRMLeads";
import CRMLeadDetalhe from "./pages/crm/CRMLeadDetalhe";
import CRMOportunidades from "./pages/crm/CRMOportunidades";
import CRMOportunidadeDetalhe from "./pages/crm/CRMOportunidadeDetalhe";
import CRMAtividades from "./pages/crm/CRMAtividades";
import CRMAtividadeDetalhe from "./pages/crm/CRMAtividadeDetalhe";
import CRMContaDetalhe from "./pages/crm/CRMContaDetalhe";
import Notificacoes from "./pages/Notificacoes";
import ContadorExportarXmls from "./pages/contador/ContadorExportarXmls";
import Empresas from "./pages/Empresas";
import ClienteList from "./pages/Clientes/ClienteList";
import ClienteFormPage from "./pages/Clientes/ClienteFormPage";
import FornecedorList from "./pages/Fornecedores/FornecedorList";
import FornecedorFormPage from "./pages/Fornecedores/FornecedorFormPage";
import TransportadoraList from "./pages/Transportadoras/TransportadoraList";
import TransportadoraFormPage from "./pages/Transportadoras/TransportadoraFormPage";
import ColaboradorList from "./pages/Colaboradores/ColaboradorList";
import ColaboradorDetalhe from "./pages/Colaboradores/ColaboradorDetalhe";

import MinhaConta from "./pages/MinhaConta";
import MinhaContaAlterarSenha from "./pages/MinhaContaAlterarSenha";
import Produtos from "./pages/Produtos/ProdutoList";
import ProdutoDetalhe from "./pages/Produtos/ProdutoDetalhe";
import ProdutoFormPage from "./pages/Produtos/ProdutoFormPage";
import MaterialList from "./pages/Materiais/MaterialList";
import MaterialFormPage from "./pages/Materiais/MaterialFormPage";
import FamiliaList from "./pages/Familias/FamiliaList";
import FamiliaFormPage from "./pages/Familias/FamiliaFormPage";
import Corridas from "./pages/Corridas";
import RegrasFiscais from "./pages/RegrasFiscais";
import RegrasFiscaisSaidaPage from "./pages/regrasFiscais/RegrasFiscaisSaidaPage";
import CenarioSaidaDetalhePage from "./pages/regrasFiscais/CenarioSaidaDetalhePage";
import EscopoSaidaMatrizPage from "./pages/regrasFiscais/EscopoSaidaMatrizPage";
import RegraFiscalSaidaFormPage from "./pages/regrasFiscais/RegraFiscalSaidaFormPage";
import RegrasFiscaisEntradaPage from "./pages/regrasFiscais/RegrasFiscaisEntradaPage";
import RegrasFiscaisLegadoPage from "./pages/regrasFiscais/RegrasFiscaisLegadoPage";
import SimuladorDualTaxPage from "./pages/regrasFiscais/SimuladorDualTaxPage";
import CockpitReforma2027Page from "./pages/regrasFiscais/CockpitReforma2027Page";
import Propostas from "./pages/Propostas";
import PropostaDetalhe from "./pages/Propostas/PropostaDetalhe";
import CotacoesFornecedores from "./pages/CotacoesFornecedores";
import CotacaoFornecedorNova from "./pages/CotacaoFornecedorNova";
import CotacaoFornecedorDetalhe from "./pages/CotacaoFornecedorDetalhe";
import PedidosVenda from "./pages/PedidosVenda";
import PedidoVendaDetalhe from "@/pages/PedidosVendaDetalhe.tsx";
import PedidosCompra from "./pages/PedidosCompra";
import PedidoCompraDetalhe from "@/pages/PedidoCompraDetalhe.tsx";
import NFeEntrada from "./pages/NFeEntrada";
import NFeSaida from "./pages/NFeSaida";
import NFeSaidaConferenciaPage from "./pages/NFeSaidaConferencia";
import NFeSefazIntegracao from "./pages/NFeSefazIntegracao";
import CentralDfe from "./pages/CentralDfe";
import ManifestacaoDestinatario from "./pages/ManifestacaoDestinatario";
import NFeHistoricaImportada from "./pages/NFeHistoricaImportada";
import NFeHistoricaEntradaImportada from "./pages/NFeHistoricaEntradaImportada";
import NFeEntradaConferenciaPage from "./pages/NFeEntradaConferencia";
import PainelFiscalGerencialHistorico from "./pages/PainelFiscalGerencialHistorico";
import CTeEntrada from "./pages/CTeEntrada";
import CTeHistoricoImportado from "./pages/CTeHistoricoImportado";
import Certificados from "./pages/Certificados";
import CertificadosFornecedor from "./pages/CertificadosFornecedor";
import CertificadoFornecedorDetalhe from "./pages/CertificadosFornecedor/CertificadoFornecedorDetalhe";
import CertificadoQualidadeDetalhe from "./pages/CertificadosQualidade/CertificadoQualidadeDetalhe";
import Estoque from './pages/Estoque';
import KardexEstoque from './pages/KardexEstoque';
import AtendimentosEstoque from "./pages/AtendimentosEstoque";
import Expedicao from "./pages/Expedicao";
import ExpedicaoDetalhe from "./pages/ExpedicaoDetalhe";
import ApuracaoFiscal from "./pages/ApuracaoFiscal";
import Contabil from "./pages/Contabil";
import FinanceiroVisaoGeral from "./pages/financeiro/FinanceiroVisaoGeral";
import ContasReceber from "./pages/financeiro/ContasReceber";
import ContasPagar from "./pages/financeiro/ContasPagar";
import FinanceiroCadastros from "./pages/financeiro/FinanceiroCadastros";
import Creditos from "./pages/financeiro/Creditos";
import AnalisesFinanceirasPage from "./pages/financeiro/AnalisesFinanceirasPage";
import FinanceiroRelatoriosHub from "./pages/financeiro/relatorios/FinanceiroRelatoriosHub";
import RelatorioContasReceberPage from "./pages/financeiro/relatorios/RelatorioContasReceberPage";
import RelatorioContasPagarPage from "./pages/financeiro/relatorios/RelatorioContasPagarPage";
import RelatorioFluxoPrevistoPage from "./pages/financeiro/relatorios/RelatorioFluxoPrevistoPage";
import RelatorioCategoriasPage from "./pages/financeiro/relatorios/RelatorioCategoriasPage";
import RelatorioClientesPage from "./pages/financeiro/relatorios/RelatorioClientesPage";
import RelatorioFornecedoresPage from "./pages/financeiro/relatorios/RelatorioFornecedoresPage";
import RelatorioAgingPage from "./pages/financeiro/relatorios/RelatorioAgingPage";
import RelatorioCentrosCustoPage from "./pages/financeiro/relatorios/RelatorioCentrosCustoPage";
import RelatorioFluxoCaixaPage from "./pages/financeiro/relatorios/RelatorioFluxoCaixaPage";
import GestaoResultadoPage from "./pages/financeiro/GestaoResultadoPage";
import MargemRentabilidadePage from "./pages/financeiro/MargemRentabilidadePage";
import RepresentadasListPage from "./pages/representacao/RepresentadasListPage";
import RepresentadaFormPage from "./pages/representacao/RepresentadaFormPage";
import ContratosListPage from "./pages/representacao/ContratosListPage";
import ContratoDetalhePage from "./pages/representacao/ContratoDetalhePage";
import PedidosRepresentacaoListPage from "./pages/representacao/PedidosRepresentacaoListPage";
import PedidoRepresentacaoDetalhePage from "./pages/representacao/PedidoRepresentacaoDetalhePage";
import DocumentosTerceirosPage from "./pages/representacao/DocumentosTerceirosPage";
import EventosRepresentacaoPage from "./pages/representacao/EventosRepresentacaoPage";
import FechamentosComissaoListPage from "./pages/representacao/FechamentosComissaoListPage";
import FechamentoComissaoDetalhePage from "./pages/representacao/FechamentoComissaoDetalhePage";
import ParametrosTributariosRepPage from "./pages/representacao/ParametrosTributariosRepPage";
import NfseComissoesPage from "./pages/representacao/NfseComissoesPage";
import FinanceiroComissoesPage from "./pages/representacao/FinanceiroComissoesPage";
import RepresentacaoDashboardPage from "./pages/representacao/RepresentacaoDashboardPage";
import RelatoriosRepresentacaoPage from "./pages/representacao/RelatoriosRepresentacaoPage";

// Ternario com import.meta.env.DEV (substituido por false no build) faz o Rollup
// descartar o import() — o chunk do demo nem chega a existir no build de producao.
const StatusPipelineDemoLazy = import.meta.env.DEV
  ? lazy(() => import("./pages/dev/StatusPipelineDemo"))
  : null;

const LineTableDemoLazy = import.meta.env.DEV
  ? lazy(() => import("./pages/dev/LineTableDemo"))
  : null;

const App = () => (
  <BrowserRouter>
    <Toaster richColors closeButton position="top-right" />
    <Routes>
      <Route path="/login" element={<Login />} />
      {StatusPipelineDemoLazy && (
        <Route
          path="/_status-pipeline-demo"
          element={
            <Suspense fallback={null}>
              <StatusPipelineDemoLazy />
            </Suspense>
          }
        />
      )}
      {LineTableDemoLazy && (
        <Route
          path="/dev/line-table"
          element={
            <Suspense fallback={null}>
              <LineTableDemoLazy />
            </Suspense>
          }
        />
      )}
      <Route path="/" element={<PrivateRoute><MainLayout /></PrivateRoute>}>
        <Route index element={<Navigate to="/apps" replace />} />
        <Route path="apps" element={<AppsHome />} />
        <Route path="dashboard" element={<DashboardHome />} />
        <Route path="dashboard/comercial" element={<DashboardComercial />} />
        <Route path="dashboard/fiscal" element={<DashboardFiscal />} />
        <Route path="dashboard/estoque" element={<DashboardEstoque />} />
        <Route path="dashboard/expedicao" element={<DashboardExpedicao />} />
        <Route path="dashboard/compras" element={<DashboardCompras />} />
        <Route path="dashboard/qualidade" element={<DashboardQualidade />} />
        <Route path="dashboard/financeiro" element={<DashboardFinanceiro />} />
        <Route path="gestao-resultado" element={<GestaoResultadoPage />} />
        <Route path="gestao-resultado/margem" element={<MargemRentabilidadePage />} />
        <Route path="modulos/gestao-resultado" element={<Navigate to="/gestao-resultado" replace />} />
        <Route path="modulos/:modulo" element={<ModuloEmBreve />} />
        <Route path="crm" element={<CRM />} />
        <Route path="crm/leads" element={<CRMLeads />} />
        <Route path="crm/leads/novo" element={<CRMLeadDetalhe />} />
        <Route path="crm/leads/:id" element={<CRMLeadDetalhe />} />
        <Route path="crm/oportunidades" element={<CRMOportunidades />} />
        <Route path="crm/oportunidades/nova" element={<CRMOportunidadeDetalhe />} />
        <Route path="crm/oportunidades/:id" element={<CRMOportunidadeDetalhe />} />
        <Route path="crm/atividades" element={<CRMAtividades />} />
        <Route path="crm/atividades/nova" element={<CRMAtividadeDetalhe />} />
        <Route path="crm/atividades/:id" element={<CRMAtividadeDetalhe />} />
        <Route path="crm/contas/:clienteId" element={<CRMContaDetalhe />} />
        <Route path="notificacoes" element={<Notificacoes />} />
        <Route path="contador/exportar-xmls" element={<ContadorExportarXmls />} />
        <Route path="contador/sped" element={<ModuloEmBreve moduloKey="sped" />} />
        <Route path="empresas" element={<Empresas />} />
        <Route path="clientes" element={<ClienteList />} />
        <Route path="clientes/novo" element={<ClienteFormPage />} />
        <Route path="clientes/:id/edit" element={<ClienteFormPage />} />
        <Route path="fornecedores" element={<FornecedorList />} />
        <Route path="fornecedores/novo" element={<FornecedorFormPage />} />
        <Route path="fornecedores/:id/edit" element={<FornecedorFormPage />} />
        <Route path="transportadoras" element={<TransportadoraList />} />
        <Route path="transportadoras/novo" element={<TransportadoraFormPage />} />
        <Route path="transportadoras/:id/edit" element={<TransportadoraFormPage />} />
        <Route path="colaboradores" element={<ColaboradorList />} />
        <Route path="colaboradores/novo" element={<ColaboradorDetalhe />} />
        <Route path="colaboradores/:id" element={<ColaboradorDetalhe />} />
        <Route path="minha-conta" element={<MinhaConta />} />
        <Route path="minha-conta/alterar-senha" element={<MinhaContaAlterarSenha />} />
        <Route path="produtos" element={<Produtos />} />
        <Route path="produtos/:id" element={<ProdutoDetalhe />} />
        <Route path="produtos/novo" element={<ProdutoFormPage />} />
        <Route path="produtos/:id/editar" element={<ProdutoFormPage />} />
        <Route path="materiais" element={<MaterialList />} />
        <Route path="materiais/novo" element={<MaterialFormPage />} />
        <Route path="materiais/:id/editar" element={<MaterialFormPage />} />
        <Route path="familias" element={<FamiliaList />} />
        <Route path="familias/nova" element={<FamiliaFormPage />} />
        <Route path="familias/:id/editar" element={<FamiliaFormPage />} />
        <Route path="corridas" element={<Corridas />} />
        <Route path="regras-fiscais" element={<RegrasFiscais />} />
        <Route path="regras-fiscais/saida" element={<RegrasFiscaisSaidaPage />} />
        <Route path="regras-fiscais/saida/cenarios/:cenarioId" element={<CenarioSaidaDetalhePage />} />
        <Route
          path="regras-fiscais/saida/cenarios/:cenarioId/escopos/:escopoId"
          element={<EscopoSaidaMatrizPage />}
        />
        <Route
          path="regras-fiscais/saida/cenarios/:cenarioId/escopos/:escopoId/regras/nova"
          element={<RegraFiscalSaidaFormPage />}
        />
        <Route path="regras-fiscais/saida/regras/:regraId" element={<RegraFiscalSaidaFormPage />} />
        <Route path="regras-fiscais/entrada" element={<RegrasFiscaisEntradaPage />} />
        <Route path="regras-fiscais/legado" element={<RegrasFiscaisLegadoPage />} />
        <Route path="regras-fiscais/simulador" element={<SimuladorDualTaxPage />} />
        <Route path="regras-fiscais/reforma-2027" element={<CockpitReforma2027Page />} />
        <Route path="propostas" element={<Propostas />} />
        <Route path="propostas/nova" element={<PropostaDetalhe />} />
        <Route path="propostas/:id" element={<PropostaDetalhe />} />
        <Route path="cotacoes-fornecedores" element={<CotacoesFornecedores />} />
        <Route path="cotacoes-fornecedores/nova" element={<CotacaoFornecedorNova />} />
        <Route path="cotacoes-fornecedores/:id" element={<CotacaoFornecedorDetalhe />} />
        <Route path="pedidos-venda" element={<PedidosVenda />} />
        <Route path="pedidos-venda/novo" element={<PedidoVendaDetalhe />} />
        <Route path="pedidos-venda/:id" element={<PedidoVendaDetalhe />} />
        <Route path="representacao" element={<Navigate to="/representacao/dashboard" replace />} />
        <Route path="representacao/dashboard" element={<RepresentacaoDashboardPage />} />
        <Route path="representacao/relatorios" element={<RelatoriosRepresentacaoPage />} />
        <Route path="representacao/representadas" element={<RepresentadasListPage />} />
        <Route path="representacao/representadas/nova" element={<RepresentadaFormPage />} />
        <Route path="representacao/representadas/:id" element={<RepresentadaFormPage />} />
        <Route path="representacao/contratos" element={<ContratosListPage />} />
        <Route path="representacao/contratos/novo" element={<ContratoDetalhePage />} />
        <Route path="representacao/contratos/:id" element={<ContratoDetalhePage />} />
        <Route path="representacao/pedidos" element={<PedidosRepresentacaoListPage />} />
        <Route path="representacao/pedidos/novo" element={<PedidoRepresentacaoDetalhePage />} />
        <Route path="representacao/pedidos/:id" element={<PedidoRepresentacaoDetalhePage />} />
        <Route path="representacao/documentos-terceiros" element={<DocumentosTerceirosPage />} />
        <Route path="representacao/eventos" element={<EventosRepresentacaoPage />} />
        <Route path="representacao/fechamentos" element={<FechamentosComissaoListPage />} />
        <Route path="representacao/fechamentos/:id" element={<FechamentoComissaoDetalhePage />} />
        <Route path="representacao/parametros-tributarios" element={<ParametrosTributariosRepPage />} />
        <Route path="representacao/nfse" element={<NfseComissoesPage />} />
        <Route path="representacao/recebimentos" element={<FinanceiroComissoesPage />} />
        <Route path="pedidos-compra" element={<PedidosCompra />} />
        <Route path="pedidos-compra/novo" element={<PedidoCompraDetalhe />} />
        <Route path="pedidos-compra/:id" element={<PedidoCompraDetalhe />} />
        <Route path="nfe-entrada" element={<NFeEntrada />} />
        <Route path="nfe-saida" element={<NFeSaida />} />
        <Route path="nfe-saida/:id/conferencia" element={<NFeSaidaConferenciaPage />} />
        <Route path="nfe-sefaz" element={<NFeSefazIntegracao />} />
        <Route path="nfe-historica-importada" element={<NFeHistoricaImportada />} />
        <Route path="central-dfe" element={<CentralDfe />} />
        <Route path="manifestacao-destinatario" element={<ManifestacaoDestinatario />} />
        <Route path="nfe-entrada-historica-importada" element={<NFeHistoricaEntradaImportada />} />
        <Route path="nfe-entrada/:id/conferencia" element={<NFeEntradaConferenciaPage />} />
        <Route path="visao-gerencial-nfe-historica" element={<PainelFiscalGerencialHistorico />} />
        <Route path="cte-entrada" element={<CTeEntrada />} />
        <Route path="cte-historico-importado" element={<CTeHistoricoImportado />} />
        <Route path="certificados" element={<Certificados />} />
        <Route path="certificados-fornecedor" element={<CertificadosFornecedor />} />
        <Route path="certificados-fornecedor/novo" element={<CertificadoFornecedorDetalhe />} />
        <Route path="certificados-fornecedor/:id" element={<CertificadoFornecedorDetalhe />} />
        <Route path="certificados-qualidade/novo" element={<CertificadoQualidadeDetalhe />} />
        <Route path="certificados-qualidade/:id" element={<CertificadoQualidadeDetalhe />} />
        <Route path="estoque" element={<Estoque />} />
        <Route path="estoque/kardex" element={<KardexEstoque />} />
        <Route path="atendimentos-estoque" element={<AtendimentosEstoque />} />
        <Route path="expedicao" element={<Expedicao />} />
        <Route path="expedicao/nova" element={<ExpedicaoDetalhe />} />
        <Route path="expedicao/:id" element={<ExpedicaoDetalhe />} />
        <Route path="apuracao-fiscal" element={<ApuracaoFiscal />} />
        <Route path="contabil" element={<Contabil />} />
        <Route path="financeiro" element={<FinanceiroVisaoGeral />} />
        <Route path="financeiro/contas-receber" element={<ContasReceber />} />
        <Route path="financeiro/contas-pagar" element={<ContasPagar />} />
        <Route path="financeiro/cadastros" element={<FinanceiroCadastros />} />
        <Route path="financeiro/creditos" element={<Creditos />} />
        <Route path="financeiro/analises" element={<AnalisesFinanceirasPage />} />
        <Route path="financeiro/relatorios" element={<FinanceiroRelatoriosHub />} />
        <Route path="financeiro/relatorios/contas-receber" element={<RelatorioContasReceberPage />} />
        <Route path="financeiro/relatorios/contas-pagar" element={<RelatorioContasPagarPage />} />
        <Route path="financeiro/relatorios/fluxo-previsto" element={<RelatorioFluxoPrevistoPage />} />
        <Route path="financeiro/relatorios/categorias" element={<RelatorioCategoriasPage />} />
        <Route path="financeiro/relatorios/clientes" element={<RelatorioClientesPage />} />
        <Route path="financeiro/relatorios/fornecedores" element={<RelatorioFornecedoresPage />} />
        <Route path="financeiro/aging" element={<RelatorioAgingPage />} />
        <Route path="financeiro/centros-custo" element={<RelatorioCentrosCustoPage />} />
        <Route path="financeiro/fluxo-caixa" element={<RelatorioFluxoCaixaPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  </BrowserRouter>
);

export default App;
