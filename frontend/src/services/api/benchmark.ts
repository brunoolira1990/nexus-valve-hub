import api from './config';
import { unwrapListResults, type PaginatedResponse } from '@/lib/apiList';

/**
 * Funções benchmark: tabela de preço, venda triangular, alçada de
 * compras, ativo fixo, orçamento e ordem de corte.
 * Valores monetários chegam como string decimal do DRF; a UI formata.
 * Multiempresa/RBAC são aplicados no backend (escopo por empresa).
 */

export type Valor = string | number | null | undefined;

export type ItemTabelaPreco = {
  id: number;
  tabela: number;
  produto?: number | null;
  familia?: number | null;
  produto_descricao?: string | null;
  familia_nome?: string | null;
  preco: Valor;
  quantidade_minima: Valor;
  desconto_maximo_percentual?: Valor;
  desconto_maximo_efetivo?: Valor;
};

export type TabelaPreco = {
  id: number;
  empresa: number;
  empresa_nome?: string;
  nome: string;
  vigencia_inicio: string;
  vigencia_fim?: string | null;
  ativa: boolean;
  desconto_maximo_percentual: Valor;
  observacoes?: string;
  itens?: ItemTabelaPreco[];
};

export type ItemVendaTriangular = {
  id: number;
  venda_triangular: number;
  produto: number;
  produto_descricao?: string;
  quantidade: Valor;
  valor_unitario_venda: Valor;
  valor_unitario_custo: Valor;
  total_venda?: Valor;
  total_custo?: Valor;
};

export type VendaTriangular = {
  id: number;
  empresa: number;
  numero: string;
  fornecedor: number;
  cliente: number;
  fornecedor_nome: string;
  cliente_nome: string;
  pedido_venda?: number | null;
  pedido_compra?: number | null;
  data: string;
  status: string;
  status_display: string;
  nf_venda_numero?: string;
  nf_venda_chave?: string;
  nf_venda_data?: string | null;
  nf_remessa_numero?: string;
  nf_remessa_chave?: string;
  nf_remessa_data?: string | null;
  valor_venda: Valor;
  valor_custo: Valor;
  margem: Valor;
  observacoes?: string;
  itens?: ItemVendaTriangular[];
};

export type AlcadaCompra = {
  id: number;
  empresa: number;
  aprovador: number;
  aprovador_nome: string;
  valor_minimo: Valor;
  valor_maximo?: Valor;
  ativa: boolean;
  observacoes?: string;
};

export type AprovacaoCompra = {
  id: number;
  empresa: number;
  pedido_compra: number;
  alcada?: number | null;
  pedido_numero: string;
  aprovador_nome?: string | null;
  valor: Valor;
  status: string;
  status_display: string;
  motivo?: string;
  criado_em: string;
  historico?: Array<{
    id: number;
    acao: string;
    usuario_nome?: string | null;
    observacao?: string;
    criado_em: string;
  }>;
};

export type DepreciacaoAtivoFixo = {
  id: number;
  ativo: number;
  ano: number;
  mes: number;
  competencia: string;
  valor: Valor;
  acumulado: Valor;
  valor_contabil: Valor;
  lancamento_contabil_id?: number | null;
};

export type AtivoFixo = {
  id: number;
  empresa: number;
  codigo: string;
  descricao: string;
  categoria?: string;
  conta_contabil?: number | null;
  conta_contabil_nome?: string | null;
  conta_despesa_depreciacao?: number | null;
  conta_despesa_depreciacao_nome?: string | null;
  conta_depreciacao_acumulada?: number | null;
  conta_depreciacao_acumulada_nome?: string | null;
  centro_custo?: number | null;
  centro_custo_nome?: string | null;
  data_aquisicao: string;
  data_inicio_depreciacao: string;
  valor_aquisicao: Valor;
  valor_residual: Valor;
  vida_util_meses: number;
  depreciacao_mensal: Valor;
  depreciacao_acumulada: Valor;
  valor_contabil_atual: Valor;
  resultado_baixa?: Valor;
  status: string;
  status_display: string;
  data_baixa?: string | null;
  motivo_baixa?: string;
  valor_alienacao?: Valor;
  observacoes?: string;
  depreciacoes?: DepreciacaoAtivoFixo[];
};

export type Orcamento = {
  id: number;
  empresa: number;
  ano: number;
  mes: number;
  competencia: string;
  tipo: string;
  tipo_display: string;
  centro_custo?: number | null;
  categoria?: number | null;
  centro_custo_nome?: string | null;
  categoria_nome?: string | null;
  valor_orcado: Valor;
  valor_realizado: Valor;
  variacao: Valor;
  percentual_realizado?: Valor;
  estourado: boolean;
  observacoes?: string;
};

export type ItemOrdemCorte = {
  id: number;
  ordem: number;
  comprimento_mm: Valor;
  largura_mm: Valor;
  quantidade: number;
  descricao?: string;
};

export type OrdemCorte = {
  id: number;
  empresa: number;
  numero: string;
  pedido_venda?: number | null;
  produto: number;
  produto_descricao: string;
  tipo_material: string;
  comprimento_original_mm: Valor;
  largura_original_mm: Valor;
  espessura_mm: Valor;
  quantidade_original: Valor;
  perda_corte_mm: Valor;
  status: string;
  status_display: string;
  baixar_estoque: boolean;
  estoque_baixado?: boolean;
  data_prevista?: string | null;
  observacoes?: string;
  itens?: ItemOrdemCorte[];
  sobra?: {
    sobra_mm?: string;
    sobra_mm2?: string;
    aproveitamento_percentual?: string;
    viavel?: boolean;
    total_pecas?: number;
  };
};

export type OpcaoLookup = { id: number; rotulo: string };

async function listar<T>(path: string, params?: Record<string, unknown>): Promise<T[]> {
  const { data } = await api.get<T[] | PaginatedResponse<T>>(path, {
    params: { page_size: 100, ...params },
  });
  return unwrapListResults(data);
}

async function obter<T>(path: string, id: number): Promise<T> {
  return (await api.get<T>(`${path}${id}/`)).data;
}

async function salvar<T>(path: string, payload: Record<string, unknown>, id?: number): Promise<T> {
  if (id) return (await api.patch<T>(`${path}${id}/`, payload)).data;
  return (await api.post<T>(path, payload)).data;
}

async function excluir(path: string, id: number): Promise<void> {
  await api.delete(`${path}${id}/`);
}

type LinhaLookup = Record<string, unknown> & { id: number };

async function lookup(
  path: string,
  rotulo: (linha: LinhaLookup) => string,
  params?: Record<string, unknown>,
): Promise<OpcaoLookup[]> {
  const linhas = await listar<LinhaLookup>(path, { page_size: 500, ...params });
  return linhas
    .map((linha) => ({ id: linha.id, rotulo: rotulo(linha) }))
    .sort((a, b) => a.rotulo.localeCompare(b.rotulo, 'pt-BR'));
}

const texto = (linha: LinhaLookup, ...campos: string[]) => {
  for (const campo of campos) {
    const valor = linha[campo];
    if (typeof valor === 'string' && valor.trim()) return valor.trim();
  }
  return `#${linha.id}`;
};

export const benchmarkLookups = {
  empresas: () =>
    lookup('empresas/', (l) => texto(l, 'nome_fantasia', 'razao_social')),
  produtos: () =>
    lookup('produtos/', (l) => {
      const codigo = texto(l, 'codigo_completo');
      const descricao = texto(l, 'descricao');
      return codigo.startsWith('#') ? descricao : `${codigo} — ${descricao}`;
    }),
  familias: () => lookup('familias-produto/', (l) => texto(l, 'descricao_base')),
  clientes: () =>
    lookup('clientes/', (l) => texto(l, 'nome_fantasia', 'razao_social')),
  fornecedores: () =>
    lookup('fornecedores/', (l) => texto(l, 'nome_fantasia', 'razao_social')),
  usuarios: () =>
    lookup('usuarios/', (l) => {
      const nome = [l.first_name, l.last_name].filter(Boolean).join(' ').trim();
      return nome ? `${nome} (${texto(l, 'username')})` : texto(l, 'username', 'email');
    }),
  contasContabeis: () =>
    lookup('contas/', (l) => `${texto(l, 'codigo')} — ${texto(l, 'nome')}`, {
      page_size: 500,
    }).then((opcoes) => opcoes),
  centrosCusto: () => lookup('financeiro/centros-custo/', (l) => texto(l, 'nome')),
  categoriasFinanceiras: () =>
    lookup('financeiro/categorias/', (l) => texto(l, 'nome')),
  pedidosVenda: () =>
    lookup('pedidos-venda/', (l) => `${texto(l, 'numero')} — ${texto(l, 'cliente_nome')}`),
  pedidosCompra: () =>
    lookup(
      'pedidos-compra/',
      (l) => `${texto(l, 'numero')} — ${texto(l, 'fornecedor_nome')}`,
    ),
};

const TABELAS = 'comercial/tabelas-preco/';
const ITENS_TABELA = 'comercial/itens-tabela-preco/';
const TRIANGULARES = 'comercial/vendas-triangulares/';
const ITENS_TRIANGULAR = 'comercial/itens-venda-triangular/';
const ALCADAS = 'compras/alcadas/';
const APROVACOES = 'compras/aprovacoes/';
const ATIVOS = 'contabil/ativos-fixos/';
const ORCAMENTOS = 'financeiro/orcamentos/';
const CORTES = 'ordens-corte/';
const ITENS_CORTE = 'itens-ordem-corte/';

export const benchmarkService = {
  tabelasPreco: () => listar<TabelaPreco>(TABELAS),
  tabelaPreco: (id: number) => obter<TabelaPreco>(TABELAS, id),
  salvarTabelaPreco: (payload: Record<string, unknown>, id?: number) =>
    salvar<TabelaPreco>(TABELAS, payload, id),
  excluirTabelaPreco: (id: number) => excluir(TABELAS, id),
  salvarItemTabelaPreco: (payload: Record<string, unknown>, id?: number) =>
    salvar<ItemTabelaPreco>(ITENS_TABELA, payload, id),
  excluirItemTabelaPreco: (id: number) => excluir(ITENS_TABELA, id),

  vendasTriangulares: () => listar<VendaTriangular>(TRIANGULARES),
  vendaTriangular: (id: number) => obter<VendaTriangular>(TRIANGULARES, id),
  salvarVendaTriangular: (payload: Record<string, unknown>, id?: number) =>
    salvar<VendaTriangular>(TRIANGULARES, payload, id),
  excluirVendaTriangular: (id: number) => excluir(TRIANGULARES, id),
  salvarItemVendaTriangular: (payload: Record<string, unknown>, id?: number) =>
    salvar<ItemVendaTriangular>(ITENS_TRIANGULAR, payload, id),
  excluirItemVendaTriangular: (id: number) => excluir(ITENS_TRIANGULAR, id),
  cancelarVendaTriangular: async (id: number) =>
    (await api.post<VendaTriangular>(`${TRIANGULARES}${id}/cancelar/`, {})).data,

  alcadasCompra: () => listar<AlcadaCompra>(ALCADAS),
  alcadaCompra: (id: number) => obter<AlcadaCompra>(ALCADAS, id),
  salvarAlcadaCompra: (payload: Record<string, unknown>, id?: number) =>
    salvar<AlcadaCompra>(ALCADAS, payload, id),
  excluirAlcadaCompra: (id: number) => excluir(ALCADAS, id),
  aprovacoesCompra: (alcadaId?: number) =>
    listar<AprovacaoCompra>(APROVACOES, alcadaId ? { alcada: alcadaId } : undefined),
  aprovarCompra: async (id: number) =>
    (await api.post<AprovacaoCompra>(`${APROVACOES}${id}/aprovar/`, {})).data,
  rejeitarCompra: async (id: number, motivo: string) =>
    (await api.post<AprovacaoCompra>(`${APROVACOES}${id}/rejeitar/`, { motivo })).data,

  ativosFixos: () => listar<AtivoFixo>(ATIVOS),
  ativoFixo: (id: number) => obter<AtivoFixo>(ATIVOS, id),
  salvarAtivoFixo: (payload: Record<string, unknown>, id?: number) =>
    salvar<AtivoFixo>(ATIVOS, payload, id),
  excluirAtivoFixo: (id: number) => excluir(ATIVOS, id),
  gerarDepreciacaoAtivo: async (id: number, ano: number, mes: number) =>
    (
      await api.post<Record<string, unknown>>(`${ATIVOS}${id}/gerar-depreciacao/`, {
        ano,
        mes,
      })
    ).data,
  baixarAtivoFixo: async (
    id: number,
    payload: { data_baixa: string; motivo_baixa: string; valor_alienacao: string },
  ) => (await api.post<AtivoFixo>(`${ATIVOS}${id}/baixar/`, payload)).data,

  orcamentos: () => listar<Orcamento>(ORCAMENTOS),
  orcamento: (id: number) => obter<Orcamento>(ORCAMENTOS, id),
  salvarOrcamento: (payload: Record<string, unknown>, id?: number) =>
    salvar<Orcamento>(ORCAMENTOS, payload, id),
  excluirOrcamento: (id: number) => excluir(ORCAMENTOS, id),

  ordensCorte: () => listar<OrdemCorte>(CORTES),
  ordemCorte: (id: number) => obter<OrdemCorte>(CORTES, id),
  salvarOrdemCorte: (payload: Record<string, unknown>, id?: number) =>
    salvar<OrdemCorte>(CORTES, payload, id),
  excluirOrdemCorte: (id: number) => excluir(CORTES, id),
  salvarItemOrdemCorte: (payload: Record<string, unknown>, id?: number) =>
    salvar<ItemOrdemCorte>(ITENS_CORTE, payload, id),
  excluirItemOrdemCorte: (id: number) => excluir(ITENS_CORTE, id),
  iniciarCorte: async (id: number) =>
    (await api.post<OrdemCorte>(`${CORTES}${id}/iniciar-corte/`, {})).data,
  concluirCorte: async (id: number) =>
    (await api.post<OrdemCorte>(`${CORTES}${id}/concluir/`, {})).data,
  cancelarCorte: async (id: number) =>
    (await api.post<OrdemCorte>(`${CORTES}${id}/cancelar/`, {})).data,
};
