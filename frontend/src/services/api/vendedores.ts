import api from './config';
import type {
  CarteiraCliente,
  FaixaComissao,
  FechamentoComissao,
  MetaVendedor,
  PainelComissoes,
  RelatorioComissoes,
  Vendedor,
} from '@/types';

const path = 'vendedores/';
type ListResponse<T> = T[] | { results?: T[] };

function unwrapList<T>(payload: ListResponse<T>): T[] {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.results)) return payload.results;
  throw new Error('Resposta inesperada da API de vendedores.');
}

export const vendedoresService = {
  getById: async (id: number) => (await api.get<Vendedor>(`${path}${id}/`)).data,
  create: async (data: Omit<Vendedor, 'id' | 'criado_em' | 'atualizado_em'>) =>
    (await api.post<Vendedor>(path, data)).data,
  update: async (id: number, data: Partial<Vendedor>) =>
    (await api.patch<Vendedor>(`${path}${id}/`, data)).data,
  delete: async (id: number) => {
    await api.delete(`${path}${id}/`);
  },
  search: async (term: string, limit = 20) => {
    const response = await api.get<ListResponse<Vendedor>>(path, { params: { search: term, limit, ativo: true } });
    return unwrapList(response.data);
  },
  list: async (tipo?: 'INTERNO' | 'EXTERNO') => {
    const response = await api.get<ListResponse<Vendedor>>(path, {
      params: tipo ? { tipo } : undefined,
    });
    return unwrapList(response.data);
  },
  getCarteira: async (vendedorId: number) =>
    (await api.get<CarteiraCliente[]>(`${path}${vendedorId}/carteira/`)).data,
  addCarteira: async (vendedorId: number, clienteId: number) =>
    (await api.post<CarteiraCliente>(`${path}${vendedorId}/carteira/`, { cliente: clienteId })).data,
  removeCarteira: async (vendedorId: number, carteiraId: number) =>
    (await api.delete<CarteiraCliente>(`${path}${vendedorId}/carteira/${carteiraId}/`)).data,
  getComissoes: async (params?: { inicio?: string; fim?: string; vendedor_id?: number }) =>
    (await api.get<RelatorioComissoes>(`${path}comissoes/`, { params })).data,
  getPainelComissoes: async (params?: {
    competencia?: string;
    tipo?: 'INTERNO' | 'EXTERNO' | 'TODOS';
    vendedor_id?: number;
  }) => (await api.get<PainelComissoes>(`${path}painel-comissoes/`, { params })).data,
  getMetas: async (competencia: string) =>
    (await api.get<MetaVendedor[]>(`${path}metas/`, { params: { competencia } })).data,
  salvarMeta: async (data: {
    vendedor_id?: number | null;
    empresa_id?: number | null;
    competencia: string;
    valor_meta: string;
  }) => (await api.post<MetaVendedor>(`${path}metas/`, data)).data,
  getFaixas: async (vendedorId?: number) =>
    (await api.get<FaixaComissao[]>(`${path}faixas-comissao/`, {
      params: vendedorId ? { vendedor_id: vendedorId } : undefined,
    })).data,
  criarFaixa: async (data: {
    vendedor_id: number;
    empresa_id?: number | null;
    atingimento_minimo_percentual: string;
    comissao_percentual: string;
  }) => (await api.post<FaixaComissao>(`${path}faixas-comissao/`, data)).data,
  removerFaixa: async (faixaId: number) => {
    await api.delete(`${path}faixas-comissao/${faixaId}/`);
  },
  registrarAjuste: async (data: {
    vendedor_id: number;
    empresa_id?: number | null;
    competencia: string;
    tipo: string;
    valor: string;
    descricao?: string;
  }) => (await api.post(`${path}ajuste-comissao/`, data)).data,
  fecharComissao: async (data: {
    vendedor_id: number;
    empresa_id: number;
    competencia: string;
    vencimento?: string;
  }) => (await api.post<FechamentoComissao>(`${path}fechar-comissao/`, data)).data,
  getVinculado: async (): Promise<Vendedor | null> => {
    const response = await api.get<Vendedor | null>(`${path}vinculado/`);
    const data = response.data;
    if (!data || typeof data !== 'object' || !('id' in data)) return null;
    return data;
  },
};
