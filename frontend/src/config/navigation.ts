import type { LucideIcon } from 'lucide-react';
import {
  ArrowDownCircle,
  ArrowRightLeft,
  ArrowUpCircle,
  BadgePercent,
  BarChart3,
  Bell,
  BookOpen,
  Boxes,
  Briefcase,
  Building2,
  Calculator,
  CalendarClock,
  ClipboardCheck,
  Coins,
  ContactRound,
  Eye,
  Factory,
  FileCheck2,
  FileDown,
  FileSearch,
  FileText,
  FolderOpen,
  Handshake,
  History,
  Inbox,
  KeyRound,
  Landmark,
  Layers,
  Mail,
  SquarePen,
  Settings2,
  LayoutDashboard,
  ListChecks,
  Package,
  PackageCheck,
  PackageSearch,
  PiggyBank,
  Scissors,
  Stamp,
  Tag,
  Triangle,
  ClipboardList,
  Gauge,
  PieChart,
  Receipt,
  RefreshCw,
  Scale,
  ScrollText,
  ShieldCheck,
  ShoppingBag,
  ShoppingCart,
  Sparkles,
  SlidersHorizontal,
  Target,
  TrendingUp,
  Truck,
  UserCircle,
  Users,
  Wallet,
  Warehouse,
} from 'lucide-react';
import { resolveRegrasFiscaisBreadcrumbs } from '@/lib/regrasFiscaisBreadcrumbs';

export interface BreadcrumbItem {
  label: string;
  path?: string;
}

export interface NavigationRoute {
  pattern: string;
  /** Último item do breadcrumb quando a rota é detalhe, formulário ou ação. */
  label?: string;
}

export interface NavigationFunction {
  id: string;
  label: string;
  path: string;
  description: string;
  group: string;
  /** Ícone e cor próprios da função (cartões do hub e favoritos da home). */
  icon: LucideIcon;
  color: string;
  tabId?: string;
  routes: NavigationRoute[];
  /** Funções alcançáveis por registro não precisam virar cartão no hub. */
  showInHub?: boolean;
}

export interface NavigationTab {
  id: string;
  label: string;
  path: string;
}

export interface NavigationModule {
  id: string;
  label: string;
  description: string;
  icon: LucideIcon;
  /** Cor do módulo no protótipo aprovado (ícone da home/hub). */
  color: string;
  /** Destino do cartão na home. */
  homePath: string;
  /** Página que agrupa as funções; em módulos de tela única pode ser a própria tela. */
  hubPath: string;
  functions: NavigationFunction[];
  tabs: NavigationTab[];
  showTabs?: boolean;
  primary?: boolean;
}

export interface ResolvedNavigation {
  module: NavigationModule | null;
  function: NavigationFunction | null;
  tab: NavigationTab | null;
  breadcrumbs: BreadcrumbItem[];
  /** Rótulo curto para recentes: função ou ação atual. */
  currentLabel: string;
}


/** Ícone + cor por função: nenhum cartão do hub repete o ícone do módulo. */
const FUNCTION_VISUAL: Record<string, { icon: LucideIcon; color: string }> = {
  'dashboard-geral': { icon: LayoutDashboard, color: '#1F3552' },
  'dashboard-comercial': { icon: ShoppingCart, color: '#2563EB' },
  'dashboard-compras': { icon: Truck, color: '#15803D' },
  'dashboard-estoque': { icon: Boxes, color: '#0E7490' },
  'dashboard-expedicao': { icon: PackageCheck, color: '#B45309' },
  'dashboard-fiscal': { icon: Receipt, color: '#7C3AED' },
  'dashboard-qualidade': { icon: ShieldCheck, color: '#0369A1' },
  'dashboard-financeiro': { icon: Wallet, color: '#F57C00' },
  'consulta-natural': { icon: Sparkles, color: '#0F766E' },
  empresas: { icon: Building2, color: '#475569' },
  clientes: { icon: Users, color: '#2563EB' },
  fornecedores: { icon: Factory, color: '#15803D' },
  transportadoras: { icon: Truck, color: '#B45309' },
  colaboradores: { icon: ContactRound, color: '#0F766E' },
  produtos: { icon: Package, color: '#B45309' },
  familias: { icon: Layers, color: '#7C3AED' },
  materiais: { icon: Boxes, color: '#0E7490' },
  corridas: { icon: ListChecks, color: '#0369A1' },
  'pedidos-compra': { icon: ShoppingBag, color: '#15803D' },
  'entrada-propria': { icon: ArrowDownCircle, color: '#0E7490' },
  'cotacoes-fornecedores': { icon: Scale, color: '#B45309' },
  propostas: { icon: FileText, color: '#2563EB' },
  'pedidos-venda': { icon: ShoppingCart, color: '#1F3552' },
  'vendedores-externos': { icon: BadgePercent, color: '#C2410C' },
  'comissoes-metas': { icon: Target, color: '#15803D' },
  'representacao-dashboard': { icon: BarChart3, color: '#9D174D' },
  'representacao-relatorios': { icon: PieChart, color: '#BE185D' },
  representadas: { icon: Building2, color: '#9D174D' },
  'contratos-representacao': { icon: ScrollText, color: '#7C3AED' },
  'pedidos-representacao': { icon: Handshake, color: '#C2410C' },
  'fechamentos-comissao': { icon: Coins, color: '#B45309' },
  'nfse-comissoes': { icon: Receipt, color: '#0369A1' },
  'recebimentos-comissoes': { icon: ArrowDownCircle, color: '#15803D' },
  'parametros-tributarios-rep': { icon: SlidersHorizontal, color: '#475569' },
  'documentos-terceiros': { icon: FolderOpen, color: '#0369A1' },
  'eventos-representacao': { icon: CalendarClock, color: '#0F766E' },
  'estoque-saldos': { icon: Boxes, color: '#0E7490' },
  'estoque-kardex': { icon: ListChecks, color: '#0369A1' },
  'estoque-avancado': { icon: Gauge, color: '#0F766E' },
  'estoque-reservas': { icon: PackageSearch, color: '#B45309' },
  'estoque-inventario': { icon: ClipboardList, color: '#7C3AED' },
  'estoque-montagem': { icon: Factory, color: '#9A3412' },
  expedicao: { icon: PackageCheck, color: '#B45309' },
  canhotos: { icon: FileCheck2, color: '#0F766E' },
  'atendimentos-estoque': { icon: ClipboardCheck, color: '#15803D' },
  'fiscal-visao-geral': { icon: Eye, color: '#7C3AED' },
  'inbox-fiscal': { icon: Inbox, color: '#2563EB' },
  'painel-fiscal': { icon: Gauge, color: '#1F3552' },
  'mdfe': { icon: ScrollText, color: '#0F766E' },
  'certificados-digitais': { icon: KeyRound, color: '#B45309' },
  'livros-relatorios-fiscais': { icon: BookOpen, color: '#475569' },
  'nfe-saida': { icon: ArrowUpCircle, color: '#7C3AED' },
  'status-sefaz': { icon: Landmark, color: '#0369A1' },
  'nfe-entrada-base': { icon: ArrowDownCircle, color: '#0E7490' },
  'cte-base': { icon: Truck, color: '#B45309' },
  'cte-entrada': { icon: PackageCheck, color: '#C2410C' },
  'nfe-saida-base': { icon: FolderOpen, color: '#475569' },
  'painel-fiscal-historico': { icon: BarChart3, color: '#6D28D9' },
  'apuracao-fiscal': { icon: Calculator, color: '#B91C1C' },
  'guias-difal-fcp': { icon: Receipt, color: '#B45309' },
  'regras-fiscais': { icon: Scale, color: '#334155' },
  'certificados-qualidade': { icon: ShieldCheck, color: '#0369A1' },
  'qualidade-rnc-rma': { icon: ClipboardList, color: '#B91C1C' },
  'certificados-fornecedor': { icon: FileCheck2, color: '#0F766E' },
  'financeiro-geral': { icon: Eye, color: '#F57C00' },
  'contas-receber': { icon: ArrowDownCircle, color: '#15803D' },
  'contas-pagar': { icon: ArrowUpCircle, color: '#B91C1C' },
  'creditos-financeiros': { icon: BadgePercent, color: '#0E7490' },
  'rateio-titulo': { icon: PieChart, color: '#7C3AED' },
  'gestao-resultado-financeiro': { icon: TrendingUp, color: '#166534' },
  'conciliacao-bancaria': { icon: RefreshCw, color: '#2563EB' },
  'analises-financeiras': { icon: BarChart3, color: '#B45309' },
  'relatorios-financeiros': { icon: FileSearch, color: '#475569' },
  'cadastros-financeiros': { icon: SlidersHorizontal, color: '#334155' },
  'financeiro-painel': { icon: Gauge, color: '#F57C00' },
  'financeiro-inadimplencia': { icon: Bell, color: '#B91C1C' },
  'financeiro-aprovacoes': { icon: ShieldCheck, color: '#166534' },
  'financeiro-contratos': { icon: Landmark, color: '#1F3552' },
  'dre-gerencial': { icon: TrendingUp, color: '#166534' },
  'margem-rentabilidade': { icon: PieChart, color: '#15803D' },
  'contador-painel': { icon: Gauge, color: '#6D28D9' },
  'contador-pacote': { icon: FileDown, color: '#7C3AED' },
  'contador-checklist': { icon: ListChecks, color: '#15803D' },
  'contador-historico': { icon: History, color: '#1F3552' },
  'emails-inbox': { icon: Inbox, color: '#1F3552' },
  'emails-compor': { icon: SquarePen, color: '#F57C00' },
  'emails-caixas': { icon: Settings2, color: '#0E7490' },
  'emails-admin': { icon: KeyRound, color: '#6D28D9' },
  sped: { icon: FileText, color: '#475569' },
  'crm-geral': { icon: LayoutDashboard, color: '#C2410C' },
  'crm-oportunidades': { icon: Target, color: '#B45309' },
  'crm-leads': { icon: Users, color: '#2563EB' },
  'crm-conta': { icon: Building2, color: '#475569' },
  'crm-atividades': { icon: CalendarClock, color: '#0F766E' },
  'crm-ponte': { icon: ArrowRightLeft, color: '#7C3AED' },
  'folha-rh-painel': { icon: Gauge, color: '#0F766E' },
  'folha-rh-colaboradores': { icon: ContactRound, color: '#0F766E' },
  'folha-rh-folhas': { icon: Receipt, color: '#15803D' },
  'folha-rh-ferias': { icon: CalendarClock, color: '#0369A1' },
  'folha-rh-ponto': { icon: ClipboardList, color: '#B45309' },
  'folha-rh-beneficios': { icon: Wallet, color: '#9D174D' },
  'folha-rh-tabelas': { icon: Scale, color: '#334155' },
  'folha-rh-obrigacoes': { icon: ClipboardCheck, color: '#B91C1C' },
  'folha-rh-meus-holerites': { icon: FileText, color: '#1F3552' },
  'contabil-plano': { icon: BookOpen, color: '#334155' },
  'contabil-balancete': { icon: Scale, color: '#475569' },
  'contabil-painel': { icon: Gauge, color: '#0F766E' },
  'contabil-lancamentos': { icon: ClipboardList, color: '#1F3552' },
  'contabil-relatorios': { icon: BarChart3, color: '#0369A1' },
  'contabil-sped': { icon: FileText, color: '#7C3AED' },
  'contabil-mapeamentos': { icon: ArrowRightLeft, color: '#B45309' },
  'comercial-tabelas-preco': { icon: Tag, color: '#15803D' },
  'comercial-vendas-triangulares': { icon: Triangle, color: '#0369A1' },
  'compras-alcadas': { icon: Stamp, color: '#B45309' },
  'contabil-ativos-fixos': { icon: Landmark, color: '#475569' },
  'financeiro-orcamentos': { icon: PiggyBank, color: '#0F766E' },
  'estoque-ordens-corte': { icon: Scissors, color: '#9A3412' },
  'notificacoes-lista': { icon: Bell, color: '#B91C1C' },
  'auditoria-eventos': { icon: History, color: '#1F3552' },
};

type FunctionInput = Omit<NavigationFunction, 'routes' | 'icon' | 'color'> & {
  routes?: NavigationRoute[];
};

function fn(input: FunctionInput): NavigationFunction {
  const visual = FUNCTION_VISUAL[input.id] ?? { icon: FileText, color: '#1F3552' };
  return {
    ...input,
    icon: visual.icon,
    color: visual.color,
    routes: input.routes ?? [{ pattern: input.path }],
  };
}

function tabsFromFunctions(functions: NavigationFunction[]): NavigationTab[] {
  return functions
    .filter((item) => item.showInHub !== false)
    .map((item) => ({ id: item.tabId ?? item.id, label: item.label, path: item.path }));
}

const dashboardFunctions = [
  fn({ id: 'dashboard-geral', label: 'Visão geral', path: '/dashboard', description: 'Números gerais da operação.', group: 'Painéis' }),
  fn({ id: 'dashboard-comercial', label: 'Comercial', path: '/dashboard/comercial', description: 'Vendas, propostas e pedidos.', group: 'Painéis' }),
  fn({ id: 'dashboard-compras', label: 'Compras', path: '/dashboard/compras', description: 'Pedidos e recebimentos de compra.', group: 'Painéis' }),
  fn({ id: 'dashboard-estoque', label: 'Estoque', path: '/dashboard/estoque', description: 'Saldos, corridas e pendências.', group: 'Painéis' }),
  fn({ id: 'dashboard-expedicao', label: 'Expedição', path: '/dashboard/expedicao', description: 'Separação, transporte e entregas.', group: 'Painéis' }),
  fn({ id: 'dashboard-fiscal', label: 'Fiscal', path: '/fiscal/painel', description: 'Documentos, autorizações e pendências fiscais.', group: 'Painéis' }),
  fn({ id: 'dashboard-qualidade', label: 'Qualidade', path: '/dashboard/qualidade', description: 'Certificados, rastreabilidade e inspeções.', group: 'Painéis' }),
  fn({ id: 'dashboard-financeiro', label: 'Financeiro', path: '/dashboard/financeiro', description: 'Recebimentos, pagamentos e fluxo.', group: 'Painéis' }),
  fn({ id: 'consulta-natural', label: 'Perguntar ao ERP', path: '/consulta-erp', description: 'Pergunte em português: faturamento, propostas, contas, estoque e comissões.', group: 'Painéis' }),
];

const cadastrosFunctions = [
  fn({
    id: 'empresas', label: 'Empresas', path: '/empresas', description: 'Empresas e ambiente fiscal.', group: 'Cadastros',
    routes: [
      { pattern: '/empresas' },
      { pattern: '/empresas/nova', label: 'Nova empresa' },
      { pattern: '/empresas/:id/editar', label: 'Editar empresa' },
      { pattern: '/empresas/:id/excluir', label: 'Excluir empresa' },
    ],
  }),
  fn({
    id: 'clientes', label: 'Clientes', path: '/clientes', description: 'Clientes, contatos e condições comerciais.', group: 'Cadastros',
    routes: [
      { pattern: '/clientes' },
      { pattern: '/clientes/novo', label: 'Novo cliente' },
      { pattern: '/clientes/:id', label: 'Detalhe do cliente' },
      { pattern: '/clientes/:id/edit', label: 'Editar cliente' },
      { pattern: '/clientes/:id/excluir', label: 'Excluir cliente' },
    ],
  }),
  fn({
    id: 'fornecedores', label: 'Fornecedores', path: '/fornecedores', description: 'Fornecedores e dados de compra.', group: 'Cadastros',
    routes: [
      { pattern: '/fornecedores' },
      { pattern: '/fornecedores/novo', label: 'Novo fornecedor' },
      { pattern: '/fornecedores/:id', label: 'Detalhe do fornecedor' },
      { pattern: '/fornecedores/:id/edit', label: 'Editar fornecedor' },
      { pattern: '/fornecedores/:id/excluir', label: 'Excluir fornecedor' },
    ],
  }),
  fn({
    id: 'transportadoras', label: 'Transportadoras', path: '/transportadoras', description: 'Transportadoras e dados logísticos.', group: 'Cadastros',
    routes: [
      { pattern: '/transportadoras' },
      { pattern: '/transportadoras/novo', label: 'Nova transportadora' },
      { pattern: '/transportadoras/:id/edit', label: 'Editar transportadora' },
      { pattern: '/transportadoras/:id/excluir', label: 'Excluir transportadora' },
    ],
  }),
  fn({
    id: 'colaboradores', label: 'Colaboradores', path: '/colaboradores', description: 'Pessoas, vínculos e acessos.', group: 'Cadastros',
    routes: [
      { pattern: '/colaboradores' },
      { pattern: '/colaboradores/novo', label: 'Novo colaborador' },
      { pattern: '/colaboradores/:id/excluir', label: 'Excluir colaborador' },
      { pattern: '/colaboradores/:id', label: 'Detalhe do colaborador' },
    ],
  }),
  fn({
    id: 'acessos-rbac', label: 'Acessos por empresa e módulo', path: '/administracao/acessos',
    description: 'Quem acessa qual empresa e qual módulo.', group: 'Cadastros',
    routes: [{ pattern: '/administracao/acessos' }],
  }),
];

const catalogoFunctions = [
  fn({
    id: 'produtos', label: 'Produtos', path: '/produtos', description: 'Produtos, dimensões, composição e rastreabilidade.', group: 'Catálogo',
    routes: [
      { pattern: '/produtos' },
      { pattern: '/produtos/novo', label: 'Novo produto' },
      { pattern: '/produtos/:id/editar', label: 'Editar produto' },
      { pattern: '/produtos/:id/excluir', label: 'Excluir produto' },
      { pattern: '/produtos/:id', label: 'Detalhe do produto' },
    ],
  }),
  fn({
    id: 'familias', label: 'Famílias de produtos', path: '/familias', description: 'Grupos de produtos e medidas padrão de cada grupo.', group: 'Catálogo',
    routes: [
      { pattern: '/familias' },
      { pattern: '/familias/nova', label: 'Nova família' },
      { pattern: '/familias/:id/editar', label: 'Editar família' },
      { pattern: '/familias/:id/excluir', label: 'Excluir família' },
      { pattern: '/familias/:id/inativar', label: 'Inativar família' },
      { pattern: '/familias/:id/reativar', label: 'Reativar família' },
    ],
  }),
  fn({
    id: 'materiais', label: 'Materiais', path: '/materiais', description: 'Materiais, normas e composições.', group: 'Catálogo',
    routes: [
      { pattern: '/materiais' },
      { pattern: '/materiais/novo', label: 'Novo material' },
      { pattern: '/materiais/:id/editar', label: 'Editar material' },
      { pattern: '/materiais/:id/excluir', label: 'Excluir material' },
    ],
  }),
  fn({
    id: 'corridas', label: 'Corridas / Lotes', path: '/corridas', description: 'Corridas, composição e ensaios.', group: 'Catálogo',
    routes: [
      { pattern: '/corridas' },
      { pattern: '/corridas/nova', label: 'Nova corrida' },
      { pattern: '/corridas/:id/editar', label: 'Editar corrida' },
      { pattern: '/corridas/:id/excluir', label: 'Excluir corrida' },
    ],
  }),
];

const comprasFunctions = [
  fn({
    id: 'falta-comprar', label: 'O que falta comprar', path: '/compras/falta-comprar',
    description: 'Pedidos abertos + estoque mínimo menos saldo e compras a caminho.', group: 'Compras',
    routes: [{ pattern: '/compras/falta-comprar' }],
  }),
  fn({
    id: 'pedidos-compra', label: 'Pedidos de Compra', path: '/pedidos-compra', description: 'Pedidos, recebimentos e saldos de compra.', group: 'Compras',
    routes: [
      { pattern: '/pedidos-compra' },
      { pattern: '/pedidos-compra/novo', label: 'Novo pedido de compra' },
      { pattern: '/pedidos-compra/:id', label: 'Detalhe do pedido' },
      { pattern: '/pedidos-compra/:id/excluir', label: 'Excluir pedido de compra' },
    ],
  }),
  fn({ id: 'entrada-propria', label: 'Entrada Própria', path: '/nfe-entrada', description: 'Notas de entrada da operação própria.', group: 'Compras' }),
  fn({
    id: 'cotacoes-fornecedores', label: 'Cotações com Fornecedores', path: '/cotacoes-fornecedores', description: 'Cotações e comparativos de compra.', group: 'Compras',
    routes: [
      { pattern: '/cotacoes-fornecedores' },
      { pattern: '/cotacoes-fornecedores/nova', label: 'Nova cotação' },
      { pattern: '/cotacoes-fornecedores/:id', label: 'Detalhe da cotação' },
    ],
  }),
  fn({
    id: 'compras-alcadas', label: 'Limites de aprovação de compras', path: '/compras/alcadas',
    description: 'Faixas de valor por aprovador e aprovações de pedidos de compra.', group: 'Compras',
    routes: [{ pattern: '/compras/alcadas' }, { pattern: '/compras/alcadas/nova' }, { pattern: '/compras/alcadas/:id' }],
  }),
];

const comercialFunctions = [
  fn({
    id: 'propostas', label: 'Propostas', path: '/propostas', description: 'Propostas comerciais e precificação.', group: 'Comercial',
    routes: [
      { pattern: '/propostas' },
      { pattern: '/propostas/nova', label: 'Nova proposta' },
      { pattern: '/propostas/:id', label: 'Detalhe da proposta' },
      { pattern: '/propostas/:id/excluir', label: 'Excluir proposta' },
      { pattern: '/propostas/:id/converter-pedido', label: 'Converter em pedido de venda' },
    ],
  }),
  fn({
    id: 'pedidos-venda', label: 'Pedidos de Venda', path: '/pedidos-venda', description: 'Pedidos, atendimento e faturamento.', group: 'Comercial',
    routes: [
      { pattern: '/pedidos-venda' },
      { pattern: '/pedidos-venda/novo', label: 'Novo pedido de venda' },
      { pattern: '/pedidos-venda/:id', label: 'Detalhe do pedido' },
      { pattern: '/pedidos-venda/:id/excluir', label: 'Excluir pedido de venda' },
    ],
  }),
  fn({
    id: 'vendedores-externos', label: 'Vendedores Externos', path: '/comercial/vendedores-externos',
    description: 'Vendedores externos, carteira de clientes e comissões.', group: 'Comercial',
    routes: [{ pattern: '/comercial/vendedores-externos' }],
  }),
  fn({
    id: 'comissoes-metas', label: 'Comissões e Metas', path: '/comercial/comissoes-metas',
    description: 'Metas mensais, ranking, faixas e fechamento de comissão dos vendedores.', group: 'Comercial',
    routes: [{ pattern: '/comercial/comissoes-metas' }],
  }),
  fn({
    id: 'comercial-tabelas-preco', label: 'Tabelas de Preço', path: '/comercial/tabelas-preco',
    description: 'Política comercial com vigência, itens por produto/família e desconto máximo.', group: 'Comercial',
    routes: [{ pattern: '/comercial/tabelas-preco' }, { pattern: '/comercial/tabelas-preco/nova' }, { pattern: '/comercial/tabelas-preco/:id' }],
  }),
  fn({
    id: 'comercial-vendas-triangulares', label: 'Vendas Triangulares', path: '/comercial/vendas-triangulares',
    description: 'Venda à ordem: fornecedor entrega ao cliente, NF de venda e remessa referenciadas.', group: 'Comercial',
    routes: [{ pattern: '/comercial/vendas-triangulares' }, { pattern: '/comercial/vendas-triangulares/nova' }, { pattern: '/comercial/vendas-triangulares/:id' }],
  }),
];

const representacaoFunctions = [
  fn({ id: 'representacao-dashboard', label: 'Resumo da representação', path: '/representacao/dashboard', description: 'Indicadores da representação comercial.', group: 'Visão geral', tabId: 'visao-geral', routes: [{ pattern: '/representacao/dashboard' }, { pattern: '/representacao' }] }),
  fn({ id: 'representacao-relatorios', label: 'Relatórios', path: '/representacao/relatorios', description: 'Relatórios de pedidos e comissões.', group: 'Visão geral', tabId: 'visao-geral' }),
  fn({
    id: 'representadas', label: 'Empresas Representadas', path: '/representacao/representadas', description: 'Empresas representadas e seus dados.', group: 'Cadastros e regras', tabId: 'cadastros-regras',
    routes: [
      { pattern: '/representacao/representadas' },
      { pattern: '/representacao/representadas/nova', label: 'Nova representada' },
      { pattern: '/representacao/representadas/:id', label: 'Detalhe da representada' },
      { pattern: '/representacao/representadas/:id/excluir', label: 'Excluir representada' },
    ],
  }),
  fn({
    id: 'contratos-representacao', label: 'Contratos e Regras', path: '/representacao/contratos', description: 'Contratos, vigências e regras de comissão.', group: 'Cadastros e regras', tabId: 'cadastros-regras',
    routes: [
      { pattern: '/representacao/contratos' },
      { pattern: '/representacao/contratos/novo', label: 'Novo contrato' },
      { pattern: '/representacao/contratos/:id', label: 'Detalhe do contrato' },
      { pattern: '/representacao/contratos/:id/termos', label: 'Termos jurídicos' },
      { pattern: '/representacao/contratos/:id/excluir', label: 'Excluir contrato' },
    ],
  }),
  fn({
    id: 'pedidos-representacao', label: 'Pedidos de Representação', path: '/representacao/pedidos', description: 'Pedidos intermediados para as representadas.', group: 'Operação', tabId: 'operacao',
    routes: [
      { pattern: '/representacao/pedidos' },
      { pattern: '/representacao/pedidos/novo', label: 'Novo pedido' },
      { pattern: '/representacao/pedidos/:id', label: 'Detalhe do pedido' },
      { pattern: '/representacao/pedidos/:id/excluir', label: 'Excluir pedido de representação' },
    ],
  }),
  fn({ id: 'documentos-terceiros', label: 'Notas e documentos de terceiros', path: '/representacao/documentos-terceiros', description: 'Notas guardadas de clientes e representadas.', group: 'Operação', tabId: 'operacao' }),
  fn({ id: 'eventos-representacao', label: 'Eventos da Operação', path: '/representacao/eventos', description: 'Eventos e ocorrências da operação.', group: 'Operação', tabId: 'operacao' }),
  fn({
    id: 'fechamentos-comissao', label: 'Comissões e Fechamentos', path: '/representacao/fechamentos', description: 'Apuração e fechamento de comissões.', group: 'Comissões', tabId: 'comissoes',
    routes: [
      { pattern: '/representacao/fechamentos' },
      { pattern: '/representacao/fechamentos/:id', label: 'Detalhe do fechamento' },
    ],
  }),
  fn({ id: 'parametros-tributarios-rep', label: 'Impostos da representação', path: '/representacao/parametros-tributarios', description: 'Impostos que incidem sobre a comissão.', group: 'Fiscal e NFS-e', tabId: 'fiscal-nfse' }),
  fn({ id: 'nfse-comissoes', label: 'Nota de serviço das comissões (NFS-e)', path: '/representacao/nfse', description: 'Notas de serviço das comissões.', group: 'Fiscal e NFS-e', tabId: 'fiscal-nfse' }),
  fn({ id: 'recebimentos-comissoes', label: 'Recebimentos de Comissões', path: '/representacao/recebimentos', description: 'Recebimentos e baixas de comissões.', group: 'Financeiro de comissões', tabId: 'recebimentos' }),
];

const crmFunctions = [
  fn({ id: 'crm-geral', label: 'Visão geral', path: '/crm', description: 'Funil de vendas e relacionamento com clientes.', group: 'Relacionamento com clientes' }),
  fn({
    id: 'crm-leads', label: 'Interessados', path: '/crm/leads', description: 'Quem demonstrou interesse e ainda não é cliente.', group: 'Relacionamento com clientes',
    routes: [
      { pattern: '/crm/leads' },
      { pattern: '/crm/leads/novo', label: 'Novo interessado' },
      { pattern: '/crm/leads/:id', label: 'Detalhe do interessado' },
      { pattern: '/crm/leads/:id/excluir', label: 'Excluir interessado' },
    ],
  }),
  fn({
    id: 'crm-oportunidades', label: 'Oportunidades', path: '/crm/oportunidades', description: 'Oportunidades e etapas da venda.', group: 'Relacionamento com clientes',
    routes: [
      { pattern: '/crm/oportunidades' },
      { pattern: '/crm/oportunidades/nova', label: 'Nova oportunidade' },
      { pattern: '/crm/oportunidades/:id', label: 'Detalhe da oportunidade' },
      { pattern: '/crm/oportunidades/:id/excluir', label: 'Excluir oportunidade' },
    ],
  }),
  fn({
    id: 'crm-atividades', label: 'Atividades', path: '/crm/atividades', description: 'Tarefas, contatos e retornos combinados.', group: 'Relacionamento com clientes',
    routes: [
      { pattern: '/crm/atividades' },
      { pattern: '/crm/atividades/nova', label: 'Nova atividade' },
      { pattern: '/crm/atividades/:id', label: 'Detalhe da atividade' },
      { pattern: '/crm/atividades/:id/excluir', label: 'Excluir atividade' },
    ],
  }),
  fn({
    id: 'crm-ponte', label: 'Interessados que viraram proposta', path: '/crm/ponte', description: 'Quem virou proposta, de onde veio e retorno combinado.', group: 'Relacionamento com clientes',
    routes: [{ pattern: '/crm/ponte' }],
  }),
  fn({
    id: 'crm-conta', label: 'Conta do cliente', path: '/crm/leads', description: 'Visão consolidada da conta.', group: 'Relacionamento com clientes', tabId: 'crm-leads', showInHub: false,
    routes: [{ pattern: '/crm/contas/:clienteId', label: 'Conta do cliente' }],
  }),
];

const estoqueFunctions = [
  fn({ id: 'estoque-saldos', label: 'Saldos', path: '/estoque', description: 'Saldos por produto, corrida e barra.', group: 'Estoque' }),
  fn({ id: 'estoque-kardex', label: 'Movimentações do estoque', path: '/estoque/kardex', description: 'Movimentações e rastreabilidade do estoque.', group: 'Estoque' }),
  fn({ id: 'estoque-avancado', label: 'Estoque avançado', path: '/estoque/avancado', description: 'Reposição, curva ABC, giro, depósitos e parâmetros.', group: 'Estoque' }),
  fn({ id: 'estoque-reservas', label: 'Reservas de estoque', path: '/estoque/reservas', description: 'Saldo reservado para pedidos de venda.', group: 'Estoque' }),
  fn({ id: 'estoque-inventario', label: 'Inventário rotativo', path: '/estoque/inventario', description: 'Contagem, divergências e ajustes rastreáveis.', group: 'Estoque' }),
  fn({
    id: 'estoque-montagem', label: 'Ordens de Montagem', path: '/estoque/montagem', description: 'Montar conjuntos pela composição: reserva, apontamento, baixa e custo.', group: 'Estoque',
    routes: [
      { pattern: '/estoque/montagem' },
      { pattern: '/estoque/montagem/:id', label: 'Detalhe da ordem' },
    ],
  }),
  fn({
    id: 'estoque-ordens-corte', label: 'Ordens de Corte', path: '/estoque/ordens-corte',
    description: 'Corte de barra/chapa: medidas, peças, sobra calculada e status.', group: 'Estoque',
    routes: [{ pattern: '/estoque/ordens-corte' }, { pattern: '/estoque/ordens-corte/nova' }, { pattern: '/estoque/ordens-corte/:id' }],
  }),
  fn({ id: 'atendimentos-estoque', label: 'Separação e atendimento de pedidos', path: '/atendimentos-estoque', description: 'Reservas e atendimentos de material.', group: 'Logística' }),
  fn({
    id: 'expedicao', label: 'Expedição', path: '/expedicao', description: 'Separação, conferência e embarque.', group: 'Logística',
    routes: [
      { pattern: '/expedicao' },
      { pattern: '/expedicao/nova', label: 'Nova expedição' },
      { pattern: '/expedicao/motorista', label: 'Rota do motorista' },
      { pattern: '/expedicao/motorista/:id/assinar', label: 'Assinatura da entrega' },
      { pattern: '/expedicao/:id', label: 'Detalhe da expedição' },
      { pattern: '/expedicao/:id/status', label: 'Alterar status' },
      { pattern: '/expedicao/:id/cancelar', label: 'Cancelar expedição' },
      { pattern: '/expedicao/:id/excluir', label: 'Excluir expedição' },
    ],
  }),
  fn({
    id: 'canhotos', label: 'Canhotos de Entrega', path: '/expedicao/canhotos',
    description: 'Comprovante de entrega, foto do canhoto e divergências.', group: 'Logística',
    routes: [{ pattern: '/expedicao/canhotos' }],
  }),
  fn({
    id: 'rota-motorista', label: 'Rota do Motorista', path: '/expedicao/motorista',
    description: 'Coleta e entrega com assinatura na tela.', group: 'Logística',
    routes: [
      { pattern: '/expedicao/motorista' },
      { pattern: '/expedicao/motorista/:id/assinar', label: 'Assinatura da entrega' },
    ],
  }),
  fn({
    id: 'pedagios-combustivel', label: 'Pedágios e Combustível', path: '/expedicao/pedagios-combustivel',
    description: 'Pedágios, abastecimentos e quilometragem dos motoristas.', group: 'Logística',
    routes: [{ pattern: '/expedicao/pedagios-combustivel' }],
  }),
];

const fiscalFunctions = [
  fn({ id: 'fiscal-visao-geral', label: 'Visão geral', path: '/modulos/fiscal', description: 'Funções fiscais agrupadas por área.', group: 'Operação', tabId: 'visao-geral', showInHub: false }),
  fn({ id: 'painel-fiscal', label: 'Painel Fiscal', path: '/fiscal/painel', description: 'Números do mês, pendências e vencimentos fiscais.', group: 'Operação', tabId: 'visao-geral' }),
  fn({
    id: 'inbox-fiscal', label: 'Notas recebidas', path: '/central-dfe', description: 'Documentos fiscais recebidos e pendências.', group: 'Operação', tabId: 'visao-geral',
    routes: [
      { pattern: '/central-dfe' },
      { pattern: '/manifestacao-destinatario', label: 'Manifestação do destinatário' },
    ],
  }),
  fn({
    id: 'nfe-saida', label: 'Notas fiscais de venda (NF-e)', path: '/nfe-saida', description: 'Emissão, conferência e eventos de NF-e de saída.', group: 'Operação', tabId: 'saida',
    routes: [
      { pattern: '/nfe-saida' },
      { pattern: '/nfe-saida/:id', label: 'Detalhe da NF-e' },
      { pattern: '/nfe-saida/:id/conferencia', label: 'Conferência de saída' },
      { pattern: '/nfe-saida/:id/emitir-contingencia', label: 'Emitir em contingência' },
      { pattern: '/nfe-saida/:id/guias-difal-fcp/gerar', label: 'Gerar guias DIFAL/FCP' },
      { pattern: '/nfe-saida/:id/itens/:itemId', label: 'Item da NF-e' },
      { pattern: '/nfe-saida/:id/gerar-entrada-devolucao', label: 'Gerar entrada de devolução' },
      { pattern: '/nfe-saida/:id/autorizacao-interna', label: 'Autorização interna' },
      { pattern: '/nfe-saida/:id/emitir-homologacao', label: 'Emitir homologação' },
      { pattern: '/nfe-saida/:id/descartar-rascunho', label: 'Descartar rascunho' },
      { pattern: '/nfe-saida/:id/excluir', label: 'Excluir rascunho' },
      { pattern: '/nfe-saida/:id/cancelar', label: 'Cancelar nota' },
      { pattern: '/nfe-saida/:id/inutilizar-numeracao', label: 'Inutilizar numeração' },
      { pattern: '/entrada-propria/:id/cancelar', label: 'Cancelar entrada própria' },
      { pattern: '/entrada-propria/:id/inutilizar-numeracao', label: 'Inutilizar numeração' },
      { pattern: '/fiscal/inutilizar-numeracao', label: 'Inutilizar numeração' },
      { pattern: '/nfe-historica-importada', label: 'Arquivo antigo' },
    ],
  }),
  fn({ id: 'status-sefaz', label: 'Situação na Secretaria da Fazenda', path: '/nfe-sefaz', description: 'Se o serviço da Secretaria da Fazenda está no ar e plano B de emissão.', group: 'Operação', tabId: 'visao-geral' }),
  fn({
    id: 'nfe-entrada-base', label: 'Notas de compra', path: '/nfe-entrada-historica-importada', description: 'Conferência das notas de fornecedor: novas, em conferência, conferidas e arquivo antigo.', group: 'Operação', tabId: 'entrada-cte',
    routes: [
      { pattern: '/nfe-entrada-historica-importada' },
      { pattern: '/nfe-entrada/:id/conferencia', label: 'Conferência de entrada' },
      { pattern: '/nfe-entrada/:id/itens/:itemId', label: 'Item da conferência' },
      { pattern: '/nfe-entrada/:id/reabrir', label: 'Reabrir conferência' },
      { pattern: '/nfe-entrada/:id/gerar-contas-a-pagar', label: 'Gerar contas a pagar' },
      { pattern: '/nfe-entrada/:id/devolucao-compra', label: 'Devolução de compra' },
      { pattern: '/nfe-entrada/:id/resolver-divergencia', label: 'Resolver divergência' },
      { pattern: '/nfe-entrada/:id/itens/:itemId/ajuste-fiscal', label: 'Ajuste fiscal do item' },
      { pattern: '/nfe-entrada/:id/itens/:itemId/historico-fiscal', label: 'Histórico de ajustes fiscais' },
    ],
  }),
  fn({
    id: 'cte', label: 'Conhecimentos de transporte (CT-e)', path: '/cte-historico-importado', description: 'Fretes recebidos: a conferir, conferidos, divergentes e arquivo antigo.', group: 'Operação', tabId: 'entrada-cte',
    routes: [
      { pattern: '/cte-historico-importado' },
      { pattern: '/cte-entrada' },
    ],
  }),
  fn({ id: 'apuracao-fiscal', label: 'Apuração Fiscal', path: '/apuracao-fiscal', description: 'Apuração de impostos e fechamento do período.', group: 'Gestão', tabId: 'apuracao' }),
  fn({
    id: 'guias-difal-fcp', label: 'Guias DIFAL/FCP', path: '/fiscal/guias-difal-fcp',
    description: 'Guias de recolhimento DIFAL/FCP por UF de destino, a partir das NF-e de saída.',
    group: 'Gestão', tabId: 'apuracao',
    routes: [
      { pattern: '/fiscal/guias-difal-fcp' },
      { pattern: '/fiscal/guias-difal-fcp/:id', label: 'Guia DIFAL/FCP' },
    ],
  }),
  fn({
    id: 'mdfe', label: 'Manifesto de transporte (MDF-e)', path: '/fiscal/mdfe', description: 'Manifesto de documentos fiscais: cadastro, XML, vínculo e encerramento.', group: 'Operação', tabId: 'entrada-cte',
    routes: [
      { pattern: '/fiscal/mdfe' },
      { pattern: '/fiscal/mdfe/novo', label: 'Novo manifesto de transporte' },
      { pattern: '/fiscal/mdfe/importar-xml', label: 'Importar XML' },
      { pattern: '/fiscal/mdfe/:id', label: 'Detalhe do manifesto' },
    ],
  }),
  fn({ id: 'certificados-digitais', label: 'Certificados Digitais', path: '/fiscal/certificados-digitais', description: 'Validade do certificado A1 por empresa e alertas.', group: 'Gestão', tabId: 'visao-geral' }),
  fn({ id: 'livros-relatorios-fiscais', label: 'Livros e Relatórios', path: '/fiscal/livros-relatorios', description: 'Livro de documentos do período e exportação CSV.', group: 'Gestão', tabId: 'apuracao' }),
  fn({
    id: 'regras-fiscais', label: 'Regras Fiscais', path: '/regras-fiscais', description: 'Cenários, matrizes, simulador e reforma tributária.', group: 'Gestão', tabId: 'regras',
    routes: [
      { pattern: '/regras-fiscais' },
      { pattern: '/regras-fiscais/nova', label: 'Nova regra' },
      { pattern: '/regras-fiscais/saida', label: 'Saída' },
      { pattern: '/regras-fiscais/saida/cenarios/:cenarioId', label: 'Regra de imposto' },
      { pattern: '/regras-fiscais/saida/cenarios/:cenarioId/escopos/:escopoId', label: 'Onde a regra vale' },
      { pattern: '/regras-fiscais/saida/cenarios/:cenarioId/escopos/:escopoId/regras/nova', label: 'Nova regra' },
      { pattern: '/regras-fiscais/saida/regras/:regraId', label: 'Regra' },
      { pattern: '/regras-fiscais/entrada', label: 'Entrada' },
      { pattern: '/regras-fiscais/legado', label: 'Regras antigas' },
      { pattern: '/regras-fiscais/simulador', label: 'Simulador' },
      { pattern: '/regras-fiscais/reforma-2027', label: 'Reforma 2027+' },
    ],
  }),
];

const qualidadeFunctions = [
  fn({
    id: 'certificados-qualidade', label: 'Certificados de Qualidade', path: '/certificados', description: 'Emissão e rastreabilidade de certificados.', group: 'Qualidade',
    routes: [
      { pattern: '/certificados' },
      { pattern: '/certificados-qualidade/novo', label: 'Novo certificado' },
      { pattern: '/certificados-qualidade/:id', label: 'Detalhe do certificado' },
      { pattern: '/certificados-qualidade/:id/reemitir', label: 'Reemitir certificado' },
    ],
  }),
  fn({
    id: 'qualidade-rnc-rma', label: 'Problemas de qualidade e devoluções', path: '/qualidade/rnc', description: 'Não conformidades, plano de ação, devoluções e quarentena.', group: 'Qualidade',
    routes: [
      { pattern: '/qualidade/rnc' },
      { pattern: '/qualidade/rnc/:id', label: 'Detalhe do problema de qualidade' },
      { pattern: '/qualidade/rma/:id', label: 'Detalhe da devolução' },
    ],
  }),
  fn({
    id: 'certificados-fornecedor', label: 'Certificados de Fornecedor', path: '/certificados-fornecedor', description: 'Certificados recebidos de fornecedores.', group: 'Qualidade',
    routes: [
      { pattern: '/certificados-fornecedor' },
      { pattern: '/certificados-fornecedor/novo', label: 'Novo certificado' },
      { pattern: '/certificados-fornecedor/:id', label: 'Detalhe do certificado' },
    ],
  }),
];

const financeiroFunctions = [
  fn({ id: 'financeiro-geral', label: 'Visão geral', path: '/financeiro', description: 'Resumo financeiro e pendências.', group: 'Visão geral', tabId: 'visao-geral' }),
  fn({ id: 'financeiro-painel', label: 'Painel Financeiro', path: '/financeiro/painel', description: 'Saldo em bancos, vencimentos e fluxo projetado de 30 dias.', group: 'Visão geral', tabId: 'visao-geral' }),
  fn({ id: 'financeiro-inadimplencia', label: 'Inadimplência e cobrança', path: '/financeiro/inadimplencia', description: 'Vencidos, régua de cobrança, multa e juros.', group: 'Cobrança', tabId: 'cobranca' }),
  fn({ id: 'financeiro-aprovacoes', label: 'Aprovações de pagamento', path: '/financeiro/aprovacoes', description: 'Alçadas de aprovação de pagamentos.', group: 'Cobrança', tabId: 'cobranca' }),
  fn({
    id: 'financeiro-orcamentos', label: 'Orçamento (orçado x realizado)', path: '/financeiro/orcamentos',
    description: 'Gestão orçamentária por centro de custo e conta, com o realizado do mês.', group: 'Relatórios', tabId: 'relatorios',
    routes: [
      { pattern: '/financeiro/orcamentos' },
      { pattern: '/financeiro/orcamentos/novo', label: 'Novo orçamento' },
      { pattern: '/financeiro/orcamentos/:id', label: 'Detalhe do orçamento' },
    ],
  }),
  fn({ id: 'financeiro-contratos', label: 'Aplicações e empréstimos', path: '/financeiro/contratos', description: 'Contratos financeiros, saldos e taxas.', group: 'Cobrança', tabId: 'cobranca' }),
  fn({
    id: 'contas-receber', label: 'Contas a Receber', path: '/financeiro/contas-receber', description: 'Títulos, baixas e vencimentos a receber.', group: 'Títulos', tabId: 'titulos',
    routes: [
      { pattern: '/financeiro/contas-receber' },
      { pattern: '/financeiro/contas-receber/nova', label: 'Nova conta a receber' },
      { pattern: '/financeiro/titulos/:id', label: 'Detalhe do título' },
      { pattern: '/financeiro/titulos/:id/baixar', label: 'Baixar título' },
      { pattern: '/financeiro/titulos/:id/aplicar-credito', label: 'Aplicar crédito' },
      { pattern: '/financeiro/titulos/:id/abater-devolucao', label: 'Abater devolução' },
    ],
  }),
  fn({
    id: 'contas-pagar', label: 'Contas a Pagar', path: '/financeiro/contas-pagar', description: 'Títulos, baixas e vencimentos a pagar.', group: 'Títulos', tabId: 'titulos',
    routes: [
      { pattern: '/financeiro/contas-pagar' },
      { pattern: '/financeiro/contas-pagar/nova', label: 'Nova conta a pagar' },
      { pattern: '/financeiro/contas-pagar/nova-despesa', label: 'Nova despesa' },
      { pattern: '/financeiro/contas-pagar/novo-tributo', label: 'Novo tributo a pagar' },
    ],
  }),
  fn({
    id: 'creditos-financeiros', label: 'Créditos', path: '/financeiro/creditos', description: 'Créditos, aplicações e reembolsos.', group: 'Títulos', tabId: 'titulos',
    routes: [
      { pattern: '/financeiro/creditos' },
      { pattern: '/financeiro/creditos/novo', label: 'Novo crédito' },
      { pattern: '/financeiro/creditos/:id', label: 'Detalhe do crédito' },
      { pattern: '/financeiro/creditos/:id/editar', label: 'Editar crédito' },
      { pattern: '/financeiro/creditos/:id/aplicar', label: 'Aplicar crédito em título' },
    ],
  }),
  fn({
    id: 'rateio-titulo', label: 'Rateio do título', path: '/financeiro/contas-pagar', description: 'Divisão por categoria e centro de custo.', group: 'Títulos', tabId: 'titulos', showInHub: false,
    routes: [{ pattern: '/financeiro/titulos/:id/rateio', label: 'Rateio do título' }],
  }),
  fn({ id: 'gestao-resultado-financeiro', label: 'Resultado da empresa', path: '/gestao-resultado', description: 'DRE e margem, respeitando o rateio.', group: 'Relatórios', tabId: 'resultado', showInHub: false }),
  fn({ id: 'conciliacao-bancaria', label: 'Conciliação Bancária', path: '/financeiro/conciliacao', description: 'Extratos, vínculos e pendências de conciliação.', group: 'Conciliação', tabId: 'conciliacao' }),
  fn({ id: 'analises-financeiras', label: 'Análises Financeiras', path: '/financeiro/analises', description: 'Indicadores e análises do financeiro.', group: 'Relatórios', tabId: 'relatorios' }),
  fn({
    id: 'relatorios-financeiros', label: 'Relatórios', path: '/financeiro/relatorios', description: 'Relatórios financeiros e exportações.', group: 'Relatórios', tabId: 'relatorios',
    routes: [
      { pattern: '/financeiro/relatorios' },
      { pattern: '/financeiro/relatorios/contas-receber', label: 'Contas a Receber' },
      { pattern: '/financeiro/relatorios/contas-pagar', label: 'Contas a Pagar' },
      { pattern: '/financeiro/relatorios/fluxo-previsto', label: 'Fluxo previsto' },
      { pattern: '/financeiro/relatorios/categorias', label: 'Por categoria' },
      { pattern: '/financeiro/relatorios/clientes', label: 'Por cliente' },
      { pattern: '/financeiro/relatorios/fornecedores', label: 'Por fornecedor' },
      { pattern: '/financeiro/aging', label: 'Aging CR / CP' },
      { pattern: '/financeiro/centros-custo', label: 'Centros de Custo' },
      { pattern: '/financeiro/fluxo-caixa', label: 'Fluxo de Caixa' },
    ],
  }),
  fn({
    id: 'cadastros-financeiros', label: 'Cadastros Financeiros', path: '/financeiro/cadastros', description: 'Contas, categorias e centros de custo.', group: 'Cadastros', tabId: 'cadastros',
    routes: [
      { pattern: '/financeiro/cadastros' },
      { pattern: '/financeiro/cadastros/contas/nova', label: 'Nova conta' },
      { pattern: '/financeiro/cadastros/contas/:id/editar', label: 'Editar conta' },
      { pattern: '/financeiro/cadastros/contas/:id/excluir', label: 'Excluir conta' },
      { pattern: '/financeiro/cadastros/categorias/nova', label: 'Nova categoria' },
      { pattern: '/financeiro/cadastros/categorias/:id/editar', label: 'Editar categoria' },
      { pattern: '/financeiro/cadastros/categorias/:id/excluir', label: 'Excluir categoria' },
      { pattern: '/financeiro/cadastros/centros/nova', label: 'Novo centro de custo' },
      { pattern: '/financeiro/cadastros/centros/:id/editar', label: 'Editar centro de custo' },
      { pattern: '/financeiro/cadastros/centros/:id/excluir', label: 'Excluir centro de custo' },
    ],
  }),
];

const gestaoResultadoFunctions = [
  fn({ id: 'dre-gerencial', label: 'DRE Gerencial', path: '/gestao-resultado', description: 'Resultado, receitas, custos e despesas.', group: 'Gestão de Resultado' }),
  fn({ id: 'margem-rentabilidade', label: 'Margem e Rentabilidade', path: '/gestao-resultado/margem', description: 'Margem prevista e realizada.', group: 'Gestão de Resultado' }),
];

const contadorFunctions = [
  fn({ id: 'contador-painel', label: 'Painel do Contador', path: '/contador/painel', description: 'Pendências do fechamento por competência e empresa.', group: 'Contador' }),
  fn({ id: 'contador-pacote', label: 'Pacote de fechamento', path: '/contador/pacote-fechamento', description: 'Arquivo do mês com notas, guias e relatórios.', group: 'Contador' }),
  fn({ id: 'contador-checklist', label: 'Lista de conferência do fechamento', path: '/contador/checklist', description: 'Obrigações com prazo e responsável.', group: 'Contador' }),
  fn({ id: 'contador-historico', label: 'Histórico de envios', path: '/contador/historico', description: 'Downloads e envios ao contador com hash.', group: 'Contador' }),
];

const folhaRhFunctions = [
  fn({ id: 'folha-rh-painel', label: 'Painel RH', path: '/rh', description: 'Ativos, custo da folha, férias e obrigações.', group: 'Folha / RH' }),
  fn({
    id: 'folha-rh-colaboradores', label: 'Colaboradores', path: '/rh/colaboradores', description: 'Vínculos, cargos, salários e desligamento.', group: 'Folha / RH',
    routes: [
      { pattern: '/rh/colaboradores' },
      { pattern: '/rh/colaboradores/novo', label: 'Novo vínculo' },
      { pattern: '/rh/colaboradores/:id/editar', label: 'Editar vínculo' },
      { pattern: '/rh/colaboradores/:id', label: 'Detalhe do colaborador' },
    ],
  }),
  fn({
    id: 'folha-rh-folhas', label: 'Folhas de pagamento', path: '/rh/folhas', description: 'Calcular, fechar, títulos, lançamentos e holerites.', group: 'Folha / RH',
    routes: [
      { pattern: '/rh/folhas' },
      { pattern: '/rh/folhas/:id', label: 'Detalhe da folha' },
    ],
  }),
  fn({ id: 'folha-rh-ferias', label: 'Férias', path: '/rh/ferias', description: 'Programação, aprovação e valores.', group: 'Folha / RH' }),
  fn({ id: 'folha-rh-ponto', label: 'Ponto', path: '/rh/ponto', description: 'Registros, importação CSV e banco de horas.', group: 'Folha / RH' }),
  fn({ id: 'folha-rh-beneficios', label: 'Benefícios', path: '/rh/beneficios', description: 'VT, VR, plano de saúde e outros.', group: 'Folha / RH' }),
  fn({ id: 'folha-rh-tabelas', label: 'Tabelas legais', path: '/rh/tabelas', description: 'INSS, IRRF, FGTS e rubricas por vigência.', group: 'Folha / RH' }),
  fn({ id: 'folha-rh-obrigacoes', label: 'Obrigações', path: '/rh/obrigacoes', description: 'Prazos, conferência e provisões do mês.', group: 'Folha / RH' }),
  fn({ id: 'folha-rh-meus-holerites', label: 'Meus holerites', path: '/rh/meus-holerites', description: 'Demonstrativos do colaborador logado.', group: 'Folha / RH' }),
];

const emailsFunctions = [
  fn({ id: 'emails-inbox', label: 'Caixa de entrada', path: '/emails', description: 'Entrada unificada ou por conta, pastas e busca.', group: 'E-mails' }),
  fn({ id: 'emails-compor', label: 'Novo e-mail', path: '/emails/compor', description: 'Enviar como qualquer caixa sua, com assinatura.', group: 'E-mails' }),
  fn({ id: 'emails-caixas', label: 'Minhas caixas', path: '/emails/caixas', description: 'Suas contas Nexus, Vex e outras, com assinatura por caixa.', group: 'E-mails' }),
  fn({ id: 'emails-admin', label: 'Caixas de e-mail da empresa', path: '/emails/admin', description: 'Criar caixas, trocar senhas e redirecionamentos.', group: 'E-mails' }),
];

export const NAVIGATION_MODULES: NavigationModule[] = [
  {
    id: 'dashboard', label: 'Painel de indicadores', description: 'Indicadores da operação por área.', icon: LayoutDashboard, color: '#1F3552',
    homePath: '/dashboard', hubPath: '/dashboard', functions: dashboardFunctions,
    tabs: tabsFromFunctions(dashboardFunctions), showTabs: false, primary: true,
  },
  {
    id: 'catalogo', label: 'Catálogo', description: 'Produtos, famílias e especificações técnicas.', icon: Package, color: '#B45309',
    homePath: '/modulos/catalogo', hubPath: '/modulos/catalogo', functions: catalogoFunctions,
    tabs: tabsFromFunctions(catalogoFunctions), showTabs: false, primary: true,
  },
  {
    id: 'compras', label: 'Compras', description: 'Pedidos de compra e recebimento.', icon: ShoppingBag, color: '#15803D',
    homePath: '/modulos/compras', hubPath: '/modulos/compras', functions: comprasFunctions,
    tabs: tabsFromFunctions(comprasFunctions), showTabs: false, primary: true,
  },
  {
    id: 'comercial', label: 'Comercial', description: 'Propostas, pedidos de venda e faturamento.', icon: Handshake, color: '#1F3552',
    homePath: '/modulos/comercial', hubPath: '/modulos/comercial', functions: comercialFunctions,
    tabs: tabsFromFunctions(comercialFunctions), showTabs: false, primary: true,
  },
  {
    id: 'representacao', label: 'Representação Comercial', description: 'Fornecedores representados e comissões.', icon: Briefcase, color: '#9D174D',
    homePath: '/modulos/representacao', hubPath: '/modulos/representacao', functions: representacaoFunctions,
    tabs: [
      { id: 'visao-geral', label: 'Visão geral', path: '/representacao/dashboard' },
      { id: 'cadastros-regras', label: 'Cadastros e regras', path: '/representacao/representadas' },
      { id: 'operacao', label: 'Operação', path: '/representacao/pedidos' },
      { id: 'comissoes', label: 'Comissões', path: '/representacao/fechamentos' },
      { id: 'fiscal-nfse', label: 'Fiscal e NFS-e', path: '/representacao/parametros-tributarios' },
      { id: 'recebimentos', label: 'Recebimentos', path: '/representacao/recebimentos' },
    ],
    showTabs: false,
    primary: true,
  },
  {
    id: 'estoque-logistica', label: 'Estoque & Logística', description: 'Saldo, movimentações, expedição e entregas.', icon: Warehouse, color: '#0E7490',
    homePath: '/modulos/estoque-logistica', hubPath: '/modulos/estoque-logistica', functions: estoqueFunctions,
    tabs: tabsFromFunctions(estoqueFunctions), showTabs: false, primary: true,
  },
  {
    id: 'fiscal', label: 'Fiscal', description: 'NF-e de saída e entrada, apuração e regras fiscais.', icon: Receipt, color: '#7C3AED',
    homePath: '/modulos/fiscal', hubPath: '/modulos/fiscal', functions: fiscalFunctions,
    tabs: [
      { id: 'visao-geral', label: 'Visão geral', path: '/modulos/fiscal' },
      { id: 'saida', label: 'Saída', path: '/nfe-saida' },
      { id: 'entrada-cte', label: 'Entrada', path: '/central-dfe' },
      { id: 'apuracao', label: 'Apuração', path: '/apuracao-fiscal' },
      { id: 'regras', label: 'Regras', path: '/regras-fiscais' },
    ],
    primary: true,
  },
  {
    id: 'qualidade', label: 'Qualidade', description: 'Certificados e rastreabilidade.', icon: ShieldCheck, color: '#0369A1',
    homePath: '/modulos/qualidade', hubPath: '/modulos/qualidade', functions: qualidadeFunctions,
    tabs: tabsFromFunctions(qualidadeFunctions), showTabs: false, primary: true,
  },
  {
    id: 'financeiro', label: 'Financeiro', description: 'Títulos, conciliação bancária e relatórios.', icon: Wallet, color: '#F57C00',
    homePath: '/financeiro', hubPath: '/financeiro', functions: financeiroFunctions,
    tabs: [
      { id: 'visao-geral', label: 'Visão geral', path: '/financeiro' },
      { id: 'titulos', label: 'Títulos', path: '/financeiro/contas-receber' },
      { id: 'cobranca', label: 'Cobrança e alçadas', path: '/financeiro/inadimplencia' },
      { id: 'conciliacao', label: 'Conciliação bancária', path: '/financeiro/conciliacao' },
      { id: 'relatorios', label: 'Relatórios', path: '/financeiro/relatorios' },
      { id: 'resultado', label: 'Resultado da empresa', path: '/gestao-resultado' },
    ],
    primary: true,
  },
  {
    id: 'cadastros', label: 'Cadastros', description: 'Clientes, fornecedores e transportadoras.', icon: Building2, color: '#475569',
    homePath: '/modulos/cadastros', hubPath: '/modulos/cadastros', functions: cadastrosFunctions,
    tabs: tabsFromFunctions(cadastrosFunctions), showTabs: false,
  },
  {
    id: 'crm', label: 'Relacionamento com clientes', description: 'Interessados, oportunidades e retornos para clientes.', icon: Users, color: '#C2410C',
    homePath: '/modulos/crm', hubPath: '/modulos/crm', functions: crmFunctions,
    tabs: tabsFromFunctions(crmFunctions), showTabs: false,
  },
  {
    id: 'gestao-resultado', label: 'Resultado da empresa', description: 'Lucro, margens e resultado por período.', icon: TrendingUp, color: '#166534',
    homePath: '/gestao-resultado', hubPath: '/gestao-resultado', functions: gestaoResultadoFunctions,
    tabs: tabsFromFunctions(gestaoResultadoFunctions), showTabs: false,
  },
  {
    id: 'folha-rh', label: 'Folha / RH', description: 'Colaboradores, folha, férias, ponto e obrigações.', icon: UserCircle, color: '#0F766E',
    homePath: '/rh', hubPath: '/modulos/folha-rh', functions: folhaRhFunctions,
    tabs: tabsFromFunctions(folhaRhFunctions), showTabs: false,
  },
  {
    id: 'contabil', label: 'Contábil', description: 'Lançamentos, balancete e plano de contas.', icon: BookOpen, color: '#334155',
    homePath: '/contabil', hubPath: '/contabil',
    functions: [
      fn({ id: 'contabil-painel', label: 'Painel Contábil', path: '/contabil/painel', description: 'Números do mês, pendências e lançamentos automáticos.', group: 'Contábil' }),
      fn({
        id: 'contabil-lancamentos', label: 'Lançamentos', path: '/contabil/lancamentos', description: 'Lançamentos manuais e automáticos, postagem e estorno.', group: 'Contábil',
        routes: [
          { pattern: '/contabil/lancamentos' },
          { pattern: '/contabil/lancamentos/novo', label: 'Novo lançamento contábil' },
          { pattern: '/contabil/lancamentos/:id', label: 'Detalhe do lançamento' },
        ],
      }),
      fn({ id: 'contabil-relatorios', label: 'Relatórios', path: '/contabil/relatorios', description: 'Balancete, DRE e balanço patrimonial da competência.', group: 'Contábil' }),
      fn({ id: 'contabil-sped', label: 'Arquivos fiscais do governo (SPED)', path: '/contabil/sped', description: 'Arquivos fiscais do governo: gerar, conferir, baixar e marcar entregue.', group: 'Contábil' }),
      fn({
        id: 'contabil-ativos-fixos', label: 'Ativo Fixo / Patrimônio', path: '/contabil/ativos-fixos',
        description: 'Bens com depreciação linear mensal, valor contábil e baixa.', group: 'Contábil',
        routes: [
          { pattern: '/contabil/ativos-fixos' },
          { pattern: '/contabil/ativos-fixos/novo', label: 'Novo ativo fixo' },
          { pattern: '/contabil/ativos-fixos/:id', label: 'Detalhe do ativo fixo' },
        ],
      }),
      fn({ id: 'contabil-mapeamentos', label: 'Contas de cada operação', path: '/contabil/mapeamentos', description: 'Qual conta entra em cada tipo de lançamento.', group: 'Contábil' }),
      fn({
        id: 'contabil-plano', label: 'Plano de Contas', path: '/contabil', description: 'Contas sintéticas e analíticas.', group: 'Contábil',
        routes: [
          { pattern: '/contabil' },
          { pattern: '/contabil/contas/nova', label: 'Nova conta contábil' },
          { pattern: '/contabil/contas/:id/editar', label: 'Editar conta contábil' },
          { pattern: '/contabil/contas/:id/excluir', label: 'Excluir conta contábil' },
        ],
      }),
      fn({ id: 'contabil-balancete', label: 'Balancete', path: '/contabil/balancete', description: 'Saldos por conta no período.', group: 'Contábil' }),
    ],
    tabs: [
      { id: 'contabil-painel', label: 'Painel Contábil', path: '/contabil/painel' },
      { id: 'contabil-lancamentos', label: 'Lançamentos', path: '/contabil/lancamentos' },
      { id: 'contabil-relatorios', label: 'Relatórios', path: '/contabil/relatorios' },
      { id: 'contabil-sped', label: 'Arquivos fiscais do governo (SPED)', path: '/contabil/sped' },
      { id: 'contabil-mapeamentos', label: 'Contas de cada operação', path: '/contabil/mapeamentos' },
      { id: 'contabil-plano', label: 'Plano de Contas', path: '/contabil' },
      { id: 'contabil-balancete', label: 'Balancete', path: '/contabil/balancete' },
    ],
    showTabs: false,
  },
  {
    id: 'contador', label: 'Contador', description: 'Documentos e arquivos para a contabilidade.', icon: Calculator, color: '#6D28D9',
    homePath: '/modulos/contador', hubPath: '/modulos/contador', functions: contadorFunctions,
    tabs: tabsFromFunctions(contadorFunctions), showTabs: false,
  },
  {
    id: 'emails', label: 'E-mails', description: 'Suas caixas Nexus e Vex dentro do ERP, tipo Outlook.', icon: Mail, color: '#1F3552',
    homePath: '/emails', hubPath: '/modulos/emails', functions: emailsFunctions,
    tabs: tabsFromFunctions(emailsFunctions), showTabs: false,
  },
  {
    id: 'auditoria', label: 'Auditoria', description: 'Eventos da auditoria central: quem alterou o quê e quando.', icon: History, color: '#1F3552',
    homePath: '/modulos/auditoria', hubPath: '/modulos/auditoria',
    functions: [
      fn({
        id: 'auditoria-eventos', label: 'Eventos de auditoria', path: '/auditoria', description: 'Lista central de eventos com filtros por módulo, entidade, ação, usuário e período.', group: 'Auditoria',
        routes: [
          { pattern: '/auditoria' },
          { pattern: '/auditoria/eventos/:id', label: 'Detalhe do evento' },
          { pattern: '/chatter/anexos/:id/excluir', label: 'Excluir anexo' },
        ],
      }),
    ],
    tabs: [{ id: 'auditoria-eventos', label: 'Eventos', path: '/auditoria' }],
  },
  {
    id: 'notificacoes', label: 'Notificações', description: 'Avisos de vencimento, estoque e aprovações.', icon: Bell, color: '#B91C1C',
    homePath: '/notificacoes', hubPath: '/notificacoes',
    functions: [fn({ id: 'notificacoes-lista', label: 'Notificações', path: '/notificacoes', description: 'Central de notificações.', group: 'Sistema' })],
    tabs: [],
  },
];

const SPECIAL_ROUTES: Record<string, BreadcrumbItem[]> = {
  '/apps': [{ label: 'Início' }],
  '/busca': [{ label: 'Início', path: '/apps' }, { label: 'Busca' }],
  '/novo': [{ label: 'Início', path: '/apps' }, { label: 'Novo' }],
  '/minha-conta': [{ label: 'Início', path: '/apps' }, { label: 'Minha conta' }],
  '/minha-conta/alterar-senha': [
    { label: 'Início', path: '/apps' },
    { label: 'Minha conta', path: '/minha-conta' },
    { label: 'Alterar senha' },
  ],
  '/minha-conta/sair': [
    { label: 'Início', path: '/apps' },
    { label: 'Minha conta', path: '/minha-conta' },
    { label: 'Sair' },
  ],
  '/minha-conta/editar': [
    { label: 'Início', path: '/apps' },
    { label: 'Minha conta', path: '/minha-conta' },
    { label: 'Editar meus dados' },
  ],
};

function normalizePathname(pathname: string): string {
  if (pathname.length > 1 && pathname.endsWith('/')) return pathname.slice(0, -1);
  return pathname || '/apps';
}

function matchPattern(pattern: string, pathname: string): Record<string, string> | null {
  const patternParts = pattern.split('/').filter(Boolean);
  const pathParts = pathname.split('/').filter(Boolean);
  if (patternParts.length !== pathParts.length) return null;
  const params: Record<string, string> = {};
  for (let index = 0; index < patternParts.length; index += 1) {
    const expected = patternParts[index];
    const actual = pathParts[index];
    if (expected.startsWith(':')) {
      params[expected.slice(1)] = decodeURIComponent(actual);
    } else if (expected !== actual) {
      return null;
    }
  }
  return params;
}

function patternScore(pattern: string): number {
  return pattern
    .split('/')
    .filter(Boolean)
    .reduce((score, part) => score + (part.startsWith(':') ? 1 : 10), 0);
}

export function getNavigationModule(moduleId: string | undefined): NavigationModule | null {
  if (!moduleId) return null;
  return NAVIGATION_MODULES.find((module) => module.id === moduleId) ?? null;
}

export function resolveNavigation(pathnameInput: string): ResolvedNavigation {
  const pathname = normalizePathname(pathnameInput);

  const hubMatch = pathname.match(/^\/modulos\/([^/]+)$/);
  if (hubMatch) {
    const module = getNavigationModule(hubMatch[1]);
    if (module) {
      return {
        module,
        function: null,
        // No hub, a aba do próprio endereço fica ativa (ex.: Fiscal >
        // Visão geral com sublinhado laranja, como nas listas).
        tab: module.tabs.find((candidate) => candidate.path === pathname) ?? null,
        breadcrumbs: [{ label: 'Início', path: '/apps' }, { label: module.label }],
        currentLabel: module.label,
      };
    }
  }

  const special = SPECIAL_ROUTES[pathname];
  if (special) {
    return {
      module: null,
      function: null,
      tab: null,
      breadcrumbs: special,
      currentLabel: special[special.length - 1]?.label ?? 'Início',
    };
  }

  let best: {
    module: NavigationModule;
    function: NavigationFunction;
    route: NavigationRoute;
    score: number;
  } | null = null;

  for (const module of NAVIGATION_MODULES) {
    for (const item of module.functions) {
      for (const route of item.routes) {
        if (!matchPattern(route.pattern, pathname)) continue;
        const score = patternScore(route.pattern);
        if (!best || score > best.score) best = { module, function: item, route, score };
      }
    }
  }

  if (!best) {
    const fallback = pathname
      .split('/')
      .filter(Boolean)
      .pop()
      ?.replace(/-/g, ' ')
      .replace(/^\w/, (letter) => letter.toUpperCase()) ?? 'Início';
    return {
      module: null,
      function: null,
      tab: null,
      breadcrumbs: [{ label: 'Início', path: '/apps' }, { label: fallback }],
      currentLabel: fallback,
    };
  }

  const { module, function: item, route } = best;
  const tabId = item.tabId ?? item.id;
  const tab = module.tabs.find((candidate) => candidate.id === tabId) ?? null;

  if (pathname.startsWith('/regras-fiscais')) {
    const fiscalTrail = resolveRegrasFiscaisBreadcrumbs(pathname) ?? [{ label: 'Fiscal' }, { label: 'Regras Fiscais' }];
    const breadcrumbs: BreadcrumbItem[] = [
      { label: 'Início', path: '/apps' },
      ...fiscalTrail.map((crumb, index) =>
        index === 0 ? { ...crumb, path: module.hubPath } : crumb,
      ),
    ];
    return {
      module,
      function: item,
      tab,
      breadcrumbs,
      currentLabel: breadcrumbs[breadcrumbs.length - 1]?.label ?? item.label,
    };
  }

  const breadcrumbs: BreadcrumbItem[] = [{ label: 'Início', path: '/apps' }];
  if (module.id === 'dashboard') {
    breadcrumbs.push(
      item.id === 'dashboard-geral'
        ? { label: 'Painel de indicadores' }
        : { label: 'Painel de indicadores', path: '/dashboard' },
    );
    if (item.id !== 'dashboard-geral') breadcrumbs.push({ label: item.label });
  } else if (module.id === 'notificacoes') {
    breadcrumbs.push({ label: module.label });
  } else {
    breadcrumbs.push({ label: module.label, path: module.hubPath });
    if (pathname === item.path && !route.label) {
      breadcrumbs.push({ label: item.label });
    } else {
      breadcrumbs.push({ label: item.label, path: item.path });
      if (route.label) breadcrumbs.push({ label: route.label });
    }
  }

  return {
    module,
    function: item,
    tab,
    breadcrumbs,
    currentLabel: route.label ?? item.label,
  };
}

export interface NavigationSearchItem {
  id: string;
  label: string;
  description: string;
  path: string;
  moduleLabel: string;
  group: string;
}

export function searchNavigationFunctions(query: string): NavigationSearchItem[] {
  const normalized = query
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
  if (!normalized) return [];

  return NAVIGATION_MODULES.flatMap((module) =>
    module.functions
      .filter((item) => item.showInHub !== false)
      .map((item) => ({
        id: `${module.id}:${item.id}`,
        label: item.label,
        description: item.description,
        path: item.path,
        moduleLabel: module.label,
        group: item.group,
        haystack: `${module.label} ${item.group} ${item.label} ${item.description}`
          .normalize('NFD')
          .replace(/[\u0300-\u036f]/g, '')
          .toLowerCase(),
      })),
  )
    .filter((item) => normalized.split(/\s+/).every((term) => item.haystack.includes(term)))
    .map(({ haystack: _haystack, ...item }) => item);
}
