import api from './config';
import { unwrapListResults, type PaginatedResponse } from '@/lib/apiList';

/**
 * Funções benchmark (leva 2): tabela de preço, venda triangular,
 * alçada de compras, ativo fixo, orçamento e ordem de corte.
 * Valores monetários chegam como string decimal do DRF; a UI formata.
 */

export type Valor = string | number | null | undefined;

export type TabelaPreco = {
  id: number;
  nome: string;
  vigencia_inicio: string;
  vigencia_fim?: string | null;
  ativa: boolean;
  desconto_maximo_percentual: Valor;
  itens?: unknown[];
};

export type VendaTriangular = {
  id: number;
  numero: string;
  fornecedor_nome: string;
  cliente_nome: string;
  data: string;
  status: string;
  status_display: string;
  nf_venda_numero?: string;
  nf_remessa_numero?: string;
  valor_venda: Valor;
  valor_custo: Valor;
  margem: Valor;
};

export type AlcadaCompra = {
  id: number;
  aprovador_nome: string;
  valor_minimo: Valor;
  valor_maximo?: Valor;
  ativa: boolean;
};

export type AprovacaoCompra = {
  id: number;
  pedido_numero: string;
  aprovador_nome?: string | null;
  valor: Valor;
  status: string;
  status_display: string;
  criado_em: string;
};

export type AtivoFixo = {
  id: number;
  codigo: string;
  descricao: string;
  categoria?: string;
  data_aquisicao: string;
  valor_aquisicao: Valor;
  depreciacao_mensal: Valor;
  depreciacao_acumulada: Valor;
  valor_contabil_atual: Valor;
  status: string;
  status_display: string;
};

export type Orcamento = {
  id: number;
  competencia: string;
  tipo: string;
  tipo_display: string;
  centro_custo_nome?: string | null;
  categoria_nome?: string | null;
  valor_orcado: Valor;
  valor_realizado: Valor;
  variacao: Valor;
  percentual_realizado?: Valor;
  estourado: boolean;
};

export type OrdemCorte = {
  id: number;
  numero: string;
  produto_descricao: string;
  tipo_material: string;
  comprimento_original_mm: Valor;
  largura_original_mm: Valor;
  status: string;
  status_display: string;
  sobra?: {
    sobra_mm?: string;
    sobra_mm2?: string;
    aproveitamento_percentual?: string;
    viavel?: boolean;
    total_pecas?: number;
  };
};

async function listar<T>(path: string): Promise<T[]> {
  const { data } = await api.get<T[] | PaginatedResponse<T>>(path, {
    params: { page_size: 100 },
  });
  return unwrapListResults(data);
}

export const benchmarkService = {
  tabelasPreco: () => listar<TabelaPreco>('comercial/tabelas-preco/'),
  vendasTriangulares: () =>
    listar<VendaTriangular>('comercial/vendas-triangulares/'),
  alcadasCompra: () => listar<AlcadaCompra>('compras/alcadas/'),
  aprovacoesCompra: () => listar<AprovacaoCompra>('compras/aprovacoes/'),
  aprovarCompra: async (id: number) =>
    (await api.post<AprovacaoCompra>(`compras/aprovacoes/${id}/aprovar/`, {})).data,
  rejeitarCompra: async (id: number, motivo: string) =>
    (await api.post<AprovacaoCompra>(`compras/aprovacoes/${id}/rejeitar/`, { motivo })).data,
  ativosFixos: () => listar<AtivoFixo>('contabil/ativos-fixos/'),
  orcamentos: () => listar<Orcamento>('financeiro/orcamentos/'),
  ordensCorte: () => listar<OrdemCorte>('ordens-corte/'),
  iniciarCorte: async (id: number) =>
    (await api.post<OrdemCorte>(`ordens-corte/${id}/iniciar-corte/`, {})).data,
  concluirCorte: async (id: number) =>
    (await api.post<OrdemCorte>(`ordens-corte/${id}/concluir/`, {})).data,
};
