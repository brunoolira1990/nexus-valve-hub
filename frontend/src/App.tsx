import { lazy, Suspense } from "react";
import { BrowserRouter, Route, Routes, Navigate } from "react-router-dom";
import { Toaster } from "sonner";
import { PrivateRoute } from "./components/PrivateRoute";
import { MainLayout } from "./components/MainLayout";
import Login from "./pages/Login";
import AppsHome from "./pages/Apps/AppsHome";
import AcessosPage from "./pages/administracao/AcessosPage";
import VendedoresExternosPage from "./pages/comercial/VendedoresExternosPage";
import ComissoesMetasPage from "./pages/comercial/ComissoesMetasPage";
import FaltaComprarPage from "./pages/comercial/FaltaComprarPage";
import CanhotosPage from "./pages/expedicao/CanhotosPage";
import MotoristaPage from "./pages/expedicao/MotoristaPage";
import AssinaturaEntregaPage from "./pages/expedicao/AssinaturaEntregaPage";
import PedagiosCombustivelPage from "./pages/expedicao/PedagiosCombustivelPage";
import EstoqueAvancadoPage from "./pages/estoque/EstoqueAvancadoPage";
import ReservasEstoquePage from "./pages/estoque/ReservasEstoquePage";
import InventarioEstoquePage from "./pages/estoque/InventarioEstoquePage";
import OrdensMontagemPage from "./pages/estoque/OrdensMontagemPage";
import OrdemMontagemDetalhePage from "./pages/estoque/OrdemMontagemDetalhePage";
import RncRmaPage from "./pages/qualidade/RncRmaPage";
import RncDetalhePage from "./pages/qualidade/RncDetalhePage";
import RmaDetalhePage from "./pages/qualidade/RmaDetalhePage";
import BuscaPage from "./pages/BuscaPage";
import ConsultaNaturalPage from "./pages/ConsultaNaturalPage";
import ModuleHubPage from "./pages/ModuleHubPage";
import NovoPage from "./pages/NovoPage";
import DashboardHome from "./pages/dashboard/DashboardHome";
import DashboardComercial from "./pages/dashboard/DashboardComercial";
import DashboardEstoque from "./pages/dashboard/DashboardEstoque";
import DashboardExpedicao from "./pages/dashboard/DashboardExpedicao";
import DashboardCompras from "./pages/dashboard/DashboardCompras";
import DashboardQualidade from "./pages/dashboard/DashboardQualidade";
import DashboardFinanceiro from "./pages/dashboard/DashboardFinanceiro";
import CRM from "./pages/crm/CRM";
import CRMLeads from "./pages/crm/CRMLeads";
import CRMLeadDetalhe from "./pages/crm/CRMLeadDetalhe";
import CRMOportunidades from "./pages/crm/CRMOportunidades";
import CRMOportunidadeDetalhe from "./pages/crm/CRMOportunidadeDetalhe";
import CRMAtividades from "./pages/crm/CRMAtividades";
import CRMAtividadeDetalhe from "./pages/crm/CRMAtividadeDetalhe";
import CRMContaDetalhe from "./pages/crm/CRMContaDetalhe";
import CRMPonte from "./pages/crm/CRMPonte";
import {
  CRMAtividadeExcluirPage,
  CRMLeadExcluirPage,
  CRMOportunidadeExcluirPage,
} from "./pages/crm/CRMConfirmacoes";
import Notificacoes from "./pages/Notificacoes";
import ContadorPainelPage from "./pages/contador/ContadorPainelPage";
import EmailsPage from "./pages/emails/EmailsPage";
import ComporEmailPage from "./pages/emails/ComporEmailPage";
import MinhasCaixasPage from "./pages/emails/MinhasCaixasPage";
import AdminEmailsPage from "./pages/emails/AdminEmailsPage";
import RhPainelPage from "./pages/rh/RhPainelPage";
import RhColaboradoresPage from "./pages/rh/RhColaboradoresPage";
import RhColaboradorFormPage from "./pages/rh/RhColaboradorFormPage";
import RhColaboradorDetalhePage from "./pages/rh/RhColaboradorDetalhePage";
import RhFolhasPage from "./pages/rh/RhFolhasPage";
import RhFolhaDetalhePage from "./pages/rh/RhFolhaDetalhePage";
import RhFeriasPage from "./pages/rh/RhFeriasPage";
import RhPontoPage from "./pages/rh/RhPontoPage";
import RhBeneficiosPage from "./pages/rh/RhBeneficiosPage";
import RhTabelasPage from "./pages/rh/RhTabelasPage";
import RhObrigacoesPage from "./pages/rh/RhObrigacoesPage";
import RhMeusHoleritesPage from "./pages/rh/RhMeusHoleritesPage";
import {
  AlcadasComprasPage,
  AtivosFixosPage,
  OrcamentosPage,
  OrdensCortePage,
  TabelasPrecoPage,
  VendasTriangularesPage,
} from "./pages/benchmark/BenchmarkPages";
import { TabelaPrecoFormPage } from "./pages/benchmark/TabelaPrecoForm";
import { VendaTriangularFormPage } from "./pages/benchmark/VendaTriangularForm";
import { AlcadaCompraFormPage } from "./pages/benchmark/AlcadaCompraForm";
import { AtivoFixoFormPage } from "./pages/benchmark/AtivoFixoForm";
import { OrcamentoFormPage } from "./pages/benchmark/OrcamentoForm";
import { OrdemCorteFormPage } from "./pages/benchmark/OrdemCorteForm";
import ContadorPacotePage from "./pages/contador/ContadorPacotePage";
import ContadorChecklistPage from "./pages/contador/ContadorChecklistPage";
import ContadorHistoricoPage from "./pages/contador/ContadorHistoricoPage";
import Empresas from "./pages/Empresas";
import EmpresaFormPage from "./pages/EmpresaFormPage";
import {
  ColaboradorExcluirPage,
  EmpresaExcluirPage,
  FornecedorExcluirPage,
  TransportadoraExcluirPage,
} from "./pages/CadastrosConfirmacoes";
import ClienteList from "./pages/Clientes/ClienteList";
import CadastroDetalhePage from "./pages/CadastroDetalhePage";
import ClienteFormPage from "./pages/Clientes/ClienteFormPage";
import ClienteExcluirPage from "./pages/Clientes/ClienteExcluirPage";
import FornecedorList from "./pages/Fornecedores/FornecedorList";
import FornecedorFormPage from "./pages/Fornecedores/FornecedorFormPage";
import TransportadoraList from "./pages/Transportadoras/TransportadoraList";
import TransportadoraFormPage from "./pages/Transportadoras/TransportadoraFormPage";
import ColaboradorList from "./pages/Colaboradores/ColaboradorList";
import ColaboradorDetalhe from "./pages/Colaboradores/ColaboradorDetalhe";

import MinhaConta from "./pages/MinhaConta";
import MinhaContaAlterarSenha from "./pages/MinhaContaAlterarSenha";
import MinhaContaEditar from "./pages/MinhaContaEditar";
import MinhaContaSair from "./pages/MinhaContaSair";
import {
  FamiliaExcluirPage,
  FamiliaStatusPage,
  MaterialExcluirPage,
  ProdutoExcluirPage,
} from "./pages/CatalogoConfirmacoes";
import CorridaFormPage, { CorridaExcluirPage } from "./pages/CorridaFormPage";
import PedidoCompraExcluirPage from "./pages/PedidoCompraExcluirPage";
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
import NovaRegraFiscalPage from "./pages/regrasFiscais/NovaRegraFiscalPage";
import RegrasFiscaisEntradaPage from "./pages/regrasFiscais/RegrasFiscaisEntradaPage";
import RegrasFiscaisLegadoPage from "./pages/regrasFiscais/RegrasFiscaisLegadoPage";
import SimuladorDualTaxPage from "./pages/regrasFiscais/SimuladorDualTaxPage";
import CockpitReforma2027Page from "./pages/regrasFiscais/CockpitReforma2027Page";
import Propostas from "./pages/Propostas";
import {
  PedidoVendaExcluirPage,
  PropostaConverterPedidoPage,
  PropostaExcluirPage,
} from "./pages/ComercialConfirmacoes";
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
import NFeSaidaDetalhePage from "./pages/NFeSaidaDetalhePage";
import NFeSaidaConferenciaPage from "./pages/NFeSaidaConferencia";
import NFeSaidaEmitirContingenciaPage from "./pages/NFeSaidaEmitirContingencia";
import NFeSefazIntegracao from "./pages/NFeSefazIntegracao";
import { NFeEntradaItemPage, NFeSaidaItemPage } from "./pages/fiscal/NFeItemPages";
import {
  NFeEntradaReabrirPage,
  NFeSaidaAutorizacaoInternaPage,
  NFeSaidaDescartarRascunhoPage,
  NFeSaidaEmitirHomologacaoPage,
  NFeSaidaExcluirRascunhoPage,
  NFeSaidaGerarEntradaDevolucaoPage,
} from "./pages/confirmacao/NFeConfirmacoes";
import ChatterAnexoExcluirPage from "./pages/confirmacao/ChatterAnexoExcluirPage";
import AuditoriaEventosPage from "./pages/auditoria/AuditoriaEventosPage";
import AuditoriaEventoDetalhePage from "./pages/auditoria/AuditoriaEventoDetalhePage";
import CentralDfe from "./pages/CentralDfe";
import ManifestacaoDestinatario from "./pages/ManifestacaoDestinatario";
import NFeHistoricaImportada from "./pages/NFeHistoricaImportada";
import NFeHistoricaEntradaImportada from "./pages/NFeHistoricaEntradaImportada";
import NFeEntradaConferenciaPage from "./pages/NFeEntradaConferencia";
import CTeHistoricoImportado from "./pages/CTeHistoricoImportado";
import Certificados from "./pages/Certificados";
import CertificadosFornecedor from "./pages/CertificadosFornecedor";
import CertificadoFornecedorDetalhe from "./pages/CertificadosFornecedor/CertificadoFornecedorDetalhe";
import CertificadoQualidadeDetalhe from "./pages/CertificadosQualidade/CertificadoQualidadeDetalhe";
import CertificadoQualidadeReemitirPage from "./pages/CertificadosQualidade/CertificadoQualidadeReemitirPage";
import Estoque from './pages/Estoque';
import KardexEstoque from './pages/KardexEstoque';
import AtendimentosEstoque from "./pages/AtendimentosEstoque";
import Expedicao from "./pages/Expedicao";
import ExpedicaoDetalhe from "./pages/ExpedicaoDetalhe";
import { ExpedicaoCancelarPage, ExpedicaoExcluirPage, ExpedicaoStatusPage } from "./pages/ExpedicaoAcoesPage";
import ApuracaoFiscal from "./pages/ApuracaoFiscal";
import GuiasDifalFcpListaPage from "./pages/fiscal/GuiasDifalFcpListaPage";
import FiscalPainelPage from "./pages/fiscal/FiscalPainelPage";
import { MdfeDetalhePage, MdfeListaPage } from "./pages/fiscal/MdfePages";
import { CertificadosDigitaisPage, LivrosRelatoriosPage } from "./pages/fiscal/CertificadosLivrosPages";
import GuiaDifalFcpDetalhePage from "./pages/fiscal/GuiaDifalFcpDetalhePage";
import NFeSaidaGuiasDifalGerarPage from "./pages/fiscal/NFeSaidaGuiasDifalGerarPage";
import {
  AjusteFiscalItemPage,
  DevolucaoCompraPage,
  EntradaPropriaCancelarPage,
  EntradaPropriaInutilizarPage,
  GerarContasPagarEntradaPage,
  HistoricoFiscalItemPage,
  InutilizarNumeracaoPage,
  NFeSaidaCancelarPage,
  NFeSaidaInutilizarPage,
  ResolverDivergenciaPage,
} from "./pages/fiscal/FiscalAcaoPages";
import Contabil, {
  ContabilBalancetePage,
  ContabilContaExcluirPage,
  ContabilContaFormPage,
} from "./pages/Contabil";
import ContabilPainelPage from "./pages/contabil/ContabilPainelPage";
import LancamentosContabeisPage from "./pages/contabil/LancamentosContabeisPage";
import LancamentoContabilFormPage from "./pages/contabil/LancamentoContabilFormPage";
import LancamentoContabilDetalhePage from "./pages/contabil/LancamentoContabilDetalhePage";
import RelatoriosContabeisPage from "./pages/contabil/RelatoriosContabeisPage";
import ObrigacoesSpedPage from "./pages/contabil/ObrigacoesSpedPage";
import MapeamentosContabeisPage from "./pages/contabil/MapeamentosContabeisPage";
import FinanceiroVisaoGeral from "./pages/financeiro/FinanceiroVisaoGeral";
import {
  FinanceiroAprovacoesPage,
  FinanceiroContratosPage,
  FinanceiroInadimplenciaPage,
  FinanceiroPainelPage,
} from "./pages/financeiro/FinanceiroRedesenhoPages";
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
import ConciliacaoBancariaPage from "./pages/financeiro/ConciliacaoBancariaPage";
import TituloRateioPage from "./pages/financeiro/TituloRateioPage";
import GestaoResultadoPage from "./pages/financeiro/GestaoResultadoPage";
import MargemRentabilidadePage from "./pages/financeiro/MargemRentabilidadePage";
import {
  CreditoAplicarPage,
  CreditoDetalhePage,
  CreditoEditarPage,
  CreditoNovoPage,
  NovoTituloPage,
  TituloAcaoPage,
  TituloDetalhePage,
} from "./pages/financeiro/FinanceiroTituloCreditoPages";
import RepresentadasListPage from "./pages/representacao/RepresentadasListPage";
import RepresentadaFormPage from "./pages/representacao/RepresentadaFormPage";
import ContratosListPage from "./pages/representacao/ContratosListPage";
import ContratoDetalhePage from "./pages/representacao/ContratoDetalhePage";
import ContratoTermosJuridicosPage from "./pages/representacao/ContratoTermosJuridicosPage";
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
import {
  ContratoRepresentacaoExcluirPage,
  PedidoRepresentacaoExcluirPage,
  RepresentadaExcluirPage,
} from "./pages/representacao/RepresentacaoConfirmacoes";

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
        <Route path="busca" element={<BuscaPage />} />
        <Route path="consulta-erp" element={<ConsultaNaturalPage />} />
        <Route path="novo" element={<NovoPage />} />
        <Route path="dashboard" element={<DashboardHome />} />
        <Route path="dashboard/comercial" element={<DashboardComercial />} />
        <Route path="dashboard/fiscal" element={<Navigate to="/fiscal/painel" replace />} />
        <Route path="dashboard/estoque" element={<DashboardEstoque />} />
        <Route path="dashboard/expedicao" element={<DashboardExpedicao />} />
        <Route path="dashboard/compras" element={<DashboardCompras />} />
        <Route path="dashboard/qualidade" element={<DashboardQualidade />} />
        <Route path="dashboard/financeiro" element={<DashboardFinanceiro />} />
        <Route path="gestao-resultado" element={<GestaoResultadoPage />} />
        <Route path="gestao-resultado/margem" element={<MargemRentabilidadePage />} />
        <Route path="modulos/gestao-resultado" element={<Navigate to="/gestao-resultado" replace />} />
        <Route path="modulos/folha-rh" element={<Navigate to="/rh" replace />} />
        <Route path="rh" element={<RhPainelPage />} />
        <Route path="rh/colaboradores" element={<RhColaboradoresPage />} />
        <Route path="rh/colaboradores/novo" element={<RhColaboradorFormPage />} />
        <Route path="rh/colaboradores/:id/editar" element={<RhColaboradorFormPage />} />
        <Route path="rh/colaboradores/:id" element={<RhColaboradorDetalhePage />} />
        <Route path="rh/folhas" element={<RhFolhasPage />} />
        <Route path="rh/folhas/:id" element={<RhFolhaDetalhePage />} />
        <Route path="rh/ferias" element={<RhFeriasPage />} />
        <Route path="rh/ponto" element={<RhPontoPage />} />
        <Route path="rh/beneficios" element={<RhBeneficiosPage />} />
        <Route path="rh/tabelas" element={<RhTabelasPage />} />
        <Route path="rh/obrigacoes" element={<RhObrigacoesPage />} />
        <Route path="rh/meus-holerites" element={<RhMeusHoleritesPage />} />
        <Route path="modulos/:modulo" element={<ModuleHubPage />} />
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
        <Route path="crm/leads/:id/excluir" element={<CRMLeadExcluirPage />} />
        <Route path="crm/oportunidades/:id/excluir" element={<CRMOportunidadeExcluirPage />} />
        <Route path="crm/atividades/:id/excluir" element={<CRMAtividadeExcluirPage />} />
        <Route path="crm/contas/:clienteId" element={<CRMContaDetalhe />} />
        <Route path="crm/ponte" element={<CRMPonte />} />
        <Route path="notificacoes" element={<Notificacoes />} />
        <Route path="auditoria" element={<AuditoriaEventosPage />} />
        <Route path="auditoria/eventos/:id" element={<AuditoriaEventoDetalhePage />} />
        <Route path="chatter/anexos/:id/excluir" element={<ChatterAnexoExcluirPage />} />
        <Route path="emails" element={<EmailsPage />} />
        <Route path="emails/compor" element={<ComporEmailPage />} />
        <Route path="emails/caixas" element={<MinhasCaixasPage />} />
        <Route path="emails/admin" element={<AdminEmailsPage />} />
        <Route path="contador" element={<Navigate to="/contador/painel" replace />} />
        <Route path="contador/painel" element={<ContadorPainelPage />} />
        <Route path="contador/pacote-fechamento" element={<ContadorPacotePage />} />
        <Route path="contador/exportar-xmls" element={<Navigate to="/contador/pacote-fechamento" replace />} />
        <Route path="contador/checklist" element={<ContadorChecklistPage />} />
        <Route path="contador/historico" element={<ContadorHistoricoPage />} />
        <Route path="contador/sped" element={<Navigate to="/contabil/sped" replace />} />
        <Route path="empresas" element={<Empresas />} />
        <Route path="empresas/nova" element={<EmpresaFormPage />} />
        <Route path="empresas/:id/editar" element={<EmpresaFormPage />} />
        <Route path="empresas/:id/excluir" element={<EmpresaExcluirPage />} />
        <Route path="clientes" element={<ClienteList />} />
        <Route path="clientes/novo" element={<ClienteFormPage />} />
        <Route path="clientes/:id" element={<CadastroDetalhePage tipo="cliente" />} />
        <Route path="clientes/:id/edit" element={<ClienteFormPage />} />
        <Route path="clientes/:id/excluir" element={<ClienteExcluirPage />} />
        <Route path="fornecedores" element={<FornecedorList />} />
        <Route path="fornecedores/novo" element={<FornecedorFormPage />} />
        <Route path="fornecedores/:id" element={<CadastroDetalhePage tipo="fornecedor" />} />
        <Route path="fornecedores/:id/edit" element={<FornecedorFormPage />} />
        <Route path="fornecedores/:id/excluir" element={<FornecedorExcluirPage />} />
        <Route path="transportadoras" element={<TransportadoraList />} />
        <Route path="transportadoras/novo" element={<TransportadoraFormPage />} />
        <Route path="transportadoras/:id/edit" element={<TransportadoraFormPage />} />
        <Route path="transportadoras/:id/excluir" element={<TransportadoraExcluirPage />} />
        <Route path="colaboradores" element={<ColaboradorList />} />
        <Route path="administracao/acessos" element={<AcessosPage />} />
        <Route path="comercial/vendedores-externos" element={<VendedoresExternosPage />} />
        <Route path="comercial/comissoes-metas" element={<ComissoesMetasPage />} />
        <Route path="colaboradores/novo" element={<ColaboradorDetalhe />} />
        <Route path="colaboradores/:id/excluir" element={<ColaboradorExcluirPage />} />
        <Route path="colaboradores/:id" element={<ColaboradorDetalhe />} />
        <Route path="minha-conta" element={<MinhaConta />} />
        <Route path="minha-conta/alterar-senha" element={<MinhaContaAlterarSenha />} />
        <Route path="minha-conta/editar" element={<MinhaContaEditar />} />
        <Route path="minha-conta/sair" element={<MinhaContaSair />} />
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
        <Route path="produtos/:id/excluir" element={<ProdutoExcluirPage />} />
        <Route path="materiais/:id/excluir" element={<MaterialExcluirPage />} />
        <Route path="familias/:id/excluir" element={<FamiliaExcluirPage />} />
        <Route path="familias/:id/inativar" element={<FamiliaStatusPage acao="inativar" />} />
        <Route path="familias/:id/reativar" element={<FamiliaStatusPage acao="reativar" />} />
        <Route path="corridas" element={<Corridas />} />
        <Route path="corridas/nova" element={<CorridaFormPage />} />
        <Route path="corridas/:id/editar" element={<CorridaFormPage />} />
        <Route path="corridas/:id/excluir" element={<CorridaExcluirPage />} />
        <Route path="regras-fiscais" element={<RegrasFiscais />} />
        <Route path="regras-fiscais/nova" element={<NovaRegraFiscalPage />} />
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
        <Route path="comercial/tabelas-preco" element={<TabelasPrecoPage />} />
        <Route path="comercial/tabelas-preco/nova" element={<TabelaPrecoFormPage />} />
        <Route path="comercial/tabelas-preco/:id" element={<TabelaPrecoFormPage />} />
        <Route path="comercial/vendas-triangulares" element={<VendasTriangularesPage />} />
        <Route path="comercial/vendas-triangulares/nova" element={<VendaTriangularFormPage />} />
        <Route path="comercial/vendas-triangulares/:id" element={<VendaTriangularFormPage />} />
        <Route path="propostas/nova" element={<PropostaDetalhe />} />
        <Route path="propostas/:id" element={<PropostaDetalhe />} />
        <Route path="propostas/:id/excluir" element={<PropostaExcluirPage />} />
        <Route path="propostas/:id/converter-pedido" element={<PropostaConverterPedidoPage />} />
        <Route path="cotacoes-fornecedores" element={<CotacoesFornecedores />} />
        <Route path="cotacoes-fornecedores/nova" element={<CotacaoFornecedorNova />} />
        <Route path="cotacoes-fornecedores/:id" element={<CotacaoFornecedorDetalhe />} />
        <Route path="pedidos-venda" element={<PedidosVenda />} />
        <Route path="pedidos-venda/novo" element={<PedidoVendaDetalhe />} />
        <Route path="pedidos-venda/:id" element={<PedidoVendaDetalhe />} />
        <Route path="pedidos-venda/:id/excluir" element={<PedidoVendaExcluirPage />} />
        <Route path="representacao" element={<Navigate to="/representacao/dashboard" replace />} />
        <Route path="representacao/dashboard" element={<RepresentacaoDashboardPage />} />
        <Route path="representacao/relatorios" element={<RelatoriosRepresentacaoPage />} />
        <Route path="representacao/representadas" element={<RepresentadasListPage />} />
        <Route path="representacao/representadas/nova" element={<RepresentadaFormPage />} />
        <Route path="representacao/representadas/:id" element={<RepresentadaFormPage />} />
        <Route path="representacao/representadas/:id/excluir" element={<RepresentadaExcluirPage />} />
        <Route path="representacao/contratos" element={<ContratosListPage />} />
        <Route path="representacao/contratos/novo" element={<ContratoDetalhePage />} />
        <Route path="representacao/contratos/:id" element={<ContratoDetalhePage />} />
        <Route path="representacao/contratos/:id/termos" element={<ContratoTermosJuridicosPage />} />
        <Route path="representacao/contratos/:id/excluir" element={<ContratoRepresentacaoExcluirPage />} />
        <Route path="representacao/pedidos" element={<PedidosRepresentacaoListPage />} />
        <Route path="representacao/pedidos/novo" element={<PedidoRepresentacaoDetalhePage />} />
        <Route path="representacao/pedidos/:id" element={<PedidoRepresentacaoDetalhePage />} />
        <Route path="representacao/pedidos/:id/excluir" element={<PedidoRepresentacaoExcluirPage />} />
        <Route path="representacao/documentos-terceiros" element={<DocumentosTerceirosPage />} />
        <Route path="representacao/eventos" element={<EventosRepresentacaoPage />} />
        <Route path="representacao/fechamentos" element={<FechamentosComissaoListPage />} />
        <Route path="representacao/fechamentos/:id" element={<FechamentoComissaoDetalhePage />} />
        <Route path="representacao/parametros-tributarios" element={<ParametrosTributariosRepPage />} />
        <Route path="representacao/nfse" element={<NfseComissoesPage />} />
        <Route path="representacao/recebimentos" element={<FinanceiroComissoesPage />} />
        <Route path="pedidos-compra" element={<PedidosCompra />} />
        <Route path="compras/falta-comprar" element={<FaltaComprarPage />} />
        <Route path="compras/alcadas" element={<AlcadasComprasPage />} />
        <Route path="compras/alcadas/nova" element={<AlcadaCompraFormPage />} />
        <Route path="compras/alcadas/:id" element={<AlcadaCompraFormPage />} />
        <Route path="pedidos-compra/novo" element={<PedidoCompraDetalhe />} />
        <Route path="pedidos-compra/:id" element={<PedidoCompraDetalhe />} />
        <Route path="pedidos-compra/:id/excluir" element={<PedidoCompraExcluirPage />} />
        <Route path="nfe-entrada" element={<NFeEntrada />} />
        <Route path="nfe-saida" element={<NFeSaida />} />
        <Route path="nfe-saida/:id" element={<NFeSaidaDetalhePage />} />
        <Route path="nfe-saida/:id/conferencia" element={<NFeSaidaConferenciaPage />} />
        <Route path="nfe-saida/:id/emitir-contingencia" element={<NFeSaidaEmitirContingenciaPage />} />
        <Route path="nfe-saida/:id/guias-difal-fcp/gerar" element={<NFeSaidaGuiasDifalGerarPage />} />
        <Route path="nfe-saida/:id/itens/:itemId" element={<NFeSaidaItemPage />} />
        <Route path="nfe-saida/:id/gerar-entrada-devolucao" element={<NFeSaidaGerarEntradaDevolucaoPage />} />
        <Route path="nfe-saida/:id/autorizacao-interna" element={<NFeSaidaAutorizacaoInternaPage />} />
        <Route path="nfe-saida/:id/emitir-homologacao" element={<NFeSaidaEmitirHomologacaoPage />} />
        <Route path="nfe-saida/:id/descartar-rascunho" element={<NFeSaidaDescartarRascunhoPage />} />
        <Route path="nfe-saida/:id/excluir" element={<NFeSaidaExcluirRascunhoPage />} />
        <Route path="nfe-saida/:id/cancelar" element={<NFeSaidaCancelarPage />} />
        <Route path="nfe-saida/:id/inutilizar-numeracao" element={<NFeSaidaInutilizarPage />} />
        <Route path="entrada-propria/:id/cancelar" element={<EntradaPropriaCancelarPage />} />
        <Route path="entrada-propria/:id/inutilizar-numeracao" element={<EntradaPropriaInutilizarPage />} />
        <Route path="nfe-sefaz" element={<NFeSefazIntegracao />} />
        <Route path="nfe-historica-importada" element={<NFeHistoricaImportada />} />
        <Route path="central-dfe" element={<CentralDfe />} />
        <Route path="manifestacao-destinatario" element={<ManifestacaoDestinatario />} />
        <Route path="nfe-entrada-historica-importada" element={<NFeHistoricaEntradaImportada />} />
        <Route path="nfe-entrada/:id/conferencia" element={<NFeEntradaConferenciaPage />} />
        <Route path="nfe-entrada/:id/itens/:itemId" element={<NFeEntradaItemPage />} />
        <Route path="nfe-entrada/:id/reabrir" element={<NFeEntradaReabrirPage />} />
        <Route path="nfe-entrada/:id/gerar-contas-a-pagar" element={<GerarContasPagarEntradaPage />} />
        <Route path="nfe-entrada/:id/devolucao-compra" element={<DevolucaoCompraPage />} />
        <Route path="nfe-entrada/:id/resolver-divergencia" element={<ResolverDivergenciaPage />} />
        <Route path="nfe-entrada/:id/itens/:itemId/ajuste-fiscal" element={<AjusteFiscalItemPage />} />
        <Route path="nfe-entrada/:id/itens/:itemId/historico-fiscal" element={<HistoricoFiscalItemPage />} />
        <Route path="fiscal/inutilizar-numeracao" element={<InutilizarNumeracaoPage />} />
        <Route path="visao-gerencial-nfe-historica" element={<Navigate to="/fiscal/painel" replace />} />
        <Route path="cte-entrada" element={<Navigate to="/cte-historico-importado?estado=CONFERIDO" replace />} />
        <Route path="cte-historico-importado" element={<CTeHistoricoImportado />} />
        <Route path="certificados" element={<Certificados />} />
        <Route path="certificados-fornecedor" element={<CertificadosFornecedor />} />
        <Route path="certificados-fornecedor/novo" element={<CertificadoFornecedorDetalhe />} />
        <Route path="certificados-fornecedor/:id" element={<CertificadoFornecedorDetalhe />} />
        <Route path="certificados-qualidade/novo" element={<CertificadoQualidadeDetalhe />} />
        <Route path="certificados-qualidade/:id" element={<CertificadoQualidadeDetalhe />} />
        <Route path="certificados-qualidade/:id/reemitir" element={<CertificadoQualidadeReemitirPage />} />
        <Route path="estoque" element={<Estoque />} />
        <Route path="estoque/kardex" element={<KardexEstoque />} />
        <Route path="estoque/avancado" element={<EstoqueAvancadoPage />} />
        <Route path="estoque/reservas" element={<ReservasEstoquePage />} />
        <Route path="estoque/inventario" element={<InventarioEstoquePage />} />
        <Route path="estoque/montagem" element={<OrdensMontagemPage />} />
        <Route path="estoque/ordens-corte" element={<OrdensCortePage />} />
        <Route path="estoque/ordens-corte/nova" element={<OrdemCorteFormPage />} />
        <Route path="estoque/ordens-corte/:id" element={<OrdemCorteFormPage />} />
        <Route path="estoque/montagem/:id" element={<OrdemMontagemDetalhePage />} />
        <Route path="qualidade/rnc" element={<RncRmaPage />} />
        <Route path="qualidade/rnc/:id" element={<RncDetalhePage />} />
        <Route path="qualidade/rma/:id" element={<RmaDetalhePage />} />
        <Route path="atendimentos-estoque" element={<AtendimentosEstoque />} />
        <Route path="expedicao" element={<Expedicao />} />
        <Route path="expedicao/canhotos" element={<CanhotosPage />} />
        <Route path="expedicao/motorista" element={<MotoristaPage />} />
        <Route path="expedicao/motorista/:id/assinar" element={<AssinaturaEntregaPage />} />
        <Route path="expedicao/pedagios-combustivel" element={<PedagiosCombustivelPage />} />
        <Route path="expedicao/nova" element={<ExpedicaoDetalhe />} />
        <Route path="expedicao/:id" element={<ExpedicaoDetalhe />} />
        <Route path="expedicao/:id/status" element={<ExpedicaoStatusPage />} />
        <Route path="expedicao/:id/cancelar" element={<ExpedicaoCancelarPage />} />
        <Route path="expedicao/:id/excluir" element={<ExpedicaoExcluirPage />} />
        <Route path="apuracao-fiscal" element={<ApuracaoFiscal />} />
        <Route path="fiscal/painel" element={<FiscalPainelPage />} />
        <Route path="fiscal/mdfe" element={<MdfeListaPage />} />
        <Route path="fiscal/mdfe/novo" element={<MdfeDetalhePage modo="novo" />} />
        <Route path="fiscal/mdfe/importar-xml" element={<MdfeDetalhePage modo="importar" />} />
        <Route path="fiscal/mdfe/:id" element={<MdfeDetalhePage modo="detalhe" />} />
        <Route path="fiscal/certificados-digitais" element={<CertificadosDigitaisPage />} />
        <Route path="fiscal/livros-relatorios" element={<LivrosRelatoriosPage />} />
        <Route path="fiscal/guias-difal-fcp" element={<GuiasDifalFcpListaPage />} />
        <Route path="fiscal/guias-difal-fcp/:id" element={<GuiaDifalFcpDetalhePage />} />
        <Route path="contabil" element={<Contabil />} />
        <Route path="contabil/balancete" element={<ContabilBalancetePage />} />
        <Route path="contabil/painel" element={<ContabilPainelPage />} />
        <Route path="contabil/lancamentos" element={<LancamentosContabeisPage />} />
        <Route path="contabil/lancamentos/novo" element={<LancamentoContabilFormPage />} />
        <Route path="contabil/lancamentos/:id" element={<LancamentoContabilDetalhePage />} />
        <Route path="contabil/relatorios" element={<RelatoriosContabeisPage />} />
        <Route path="contabil/sped" element={<ObrigacoesSpedPage />} />
        <Route path="contabil/mapeamentos" element={<MapeamentosContabeisPage />} />
        <Route path="contabil/ativos-fixos" element={<AtivosFixosPage />} />
        <Route path="contabil/ativos-fixos/novo" element={<AtivoFixoFormPage />} />
        <Route path="contabil/ativos-fixos/:id" element={<AtivoFixoFormPage />} />
        <Route path="contabil/contas/nova" element={<ContabilContaFormPage />} />
        <Route path="contabil/contas/:id/editar" element={<ContabilContaFormPage />} />
        <Route path="contabil/contas/:id/excluir" element={<ContabilContaExcluirPage />} />
        <Route path="financeiro" element={<FinanceiroVisaoGeral />} />
        <Route path="financeiro/painel" element={<FinanceiroPainelPage />} />
        <Route path="financeiro/inadimplencia" element={<FinanceiroInadimplenciaPage />} />
        <Route path="financeiro/aprovacoes" element={<FinanceiroAprovacoesPage />} />
        <Route path="financeiro/orcamentos" element={<OrcamentosPage />} />
        <Route path="financeiro/orcamentos/novo" element={<OrcamentoFormPage />} />
        <Route path="financeiro/orcamentos/:id" element={<OrcamentoFormPage />} />
        <Route path="financeiro/contratos" element={<FinanceiroContratosPage />} />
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
        <Route path="financeiro/conciliacao" element={<ConciliacaoBancariaPage />} />
        <Route path="financeiro/contas-receber/nova" element={<NovoTituloPage variante="receber" />} />
        <Route path="financeiro/contas-pagar/nova" element={<NovoTituloPage variante="fornecedor" />} />
        <Route path="financeiro/contas-pagar/nova-despesa" element={<NovoTituloPage variante="despesa" />} />
        <Route path="financeiro/contas-pagar/novo-tributo" element={<NovoTituloPage variante="tributo" />} />
        <Route path="financeiro/titulos/:id" element={<TituloDetalhePage />} />
        <Route path="financeiro/titulos/:id/baixar" element={<TituloAcaoPage acao="baixar" />} />
        <Route path="financeiro/titulos/:id/aplicar-credito" element={<TituloAcaoPage acao="aplicar-credito" />} />
        <Route path="financeiro/titulos/:id/abater-devolucao" element={<TituloAcaoPage acao="abater-devolucao" />} />
        <Route path="financeiro/titulos/:id/rateio" element={<TituloRateioPage />} />
        <Route path="financeiro/creditos/novo" element={<CreditoNovoPage />} />
        <Route path="financeiro/creditos/:id" element={<CreditoDetalhePage />} />
        <Route path="financeiro/creditos/:id/editar" element={<CreditoEditarPage />} />
        <Route path="financeiro/creditos/:id/aplicar" element={<CreditoAplicarPage />} />
        <Route path="financeiro/cadastros/contas/nova" element={<FinanceiroCadastros cadastro="contas" acao="nova" />} />
        <Route path="financeiro/cadastros/contas/:id/editar" element={<FinanceiroCadastros cadastro="contas" acao="editar" />} />
        <Route path="financeiro/cadastros/contas/:id/excluir" element={<FinanceiroCadastros cadastro="contas" acao="excluir" />} />
        <Route path="financeiro/cadastros/categorias/nova" element={<FinanceiroCadastros cadastro="categorias" acao="nova" />} />
        <Route path="financeiro/cadastros/categorias/:id/editar" element={<FinanceiroCadastros cadastro="categorias" acao="editar" />} />
        <Route path="financeiro/cadastros/categorias/:id/excluir" element={<FinanceiroCadastros cadastro="categorias" acao="excluir" />} />
        <Route path="financeiro/cadastros/centros/nova" element={<FinanceiroCadastros cadastro="centros" acao="nova" />} />
        <Route path="financeiro/cadastros/centros/:id/editar" element={<FinanceiroCadastros cadastro="centros" acao="editar" />} />
        <Route path="financeiro/cadastros/centros/:id/excluir" element={<FinanceiroCadastros cadastro="centros" acao="excluir" />} />
      </Route>
      <Route
        path="*"
        element={
          <div style={{ padding: 40, fontFamily: 'sans-serif' }}>
            <h1>Página não encontrada</h1>
            <p>Este endereço não existe no ERP. Confira o link ou volte para a tela inicial.</p>
            <a href="/">Voltar para a tela inicial</a>
          </div>
        }
      />
    </Routes>
  </BrowserRouter>
);

export default App;
