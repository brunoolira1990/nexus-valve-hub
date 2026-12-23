import api from './config';
import type { CanhotoEntrega, ResumoCanhotos, StatusCanhoto } from '@/types';

const path = 'canhotos/';
type ListResponse<T> = T[] | { results?: T[] };

function unwrapList<T>(payload: ListResponse<T>): T[] {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.results)) return payload.results;
  throw new Error('Resposta inesperada da API de canhotos.');
}

export interface CanhotoFormData {
  status: StatusCanhoto;
  recebedor_nome?: string;
  recebedor_documento?: string;
  data_hora_entrega?: string | null;
  observacao?: string;
  expedicao?: number | null;
  cliente?: number | null;
  pedido_venda?: number | null;
  faturamento?: number | null;
  nfe_saida?: number | null;
  arquivo?: File | null;
}

function montarForm(dados: CanhotoFormData): FormData {
  const form = new FormData();
  form.append('status', dados.status);
  if (dados.recebedor_nome) form.append('recebedor_nome', dados.recebedor_nome);
  if (dados.recebedor_documento) form.append('recebedor_documento', dados.recebedor_documento);
  if (dados.data_hora_entrega) form.append('data_hora_entrega', dados.data_hora_entrega);
  if (dados.observacao) form.append('observacao', dados.observacao);
  if (dados.expedicao) form.append('expedicao', String(dados.expedicao));
  if (dados.cliente) form.append('cliente', String(dados.cliente));
  if (dados.pedido_venda) form.append('pedido_venda', String(dados.pedido_venda));
  if (dados.faturamento) form.append('faturamento', String(dados.faturamento));
  if (dados.nfe_saida) form.append('nfe_saida', String(dados.nfe_saida));
  if (dados.arquivo) form.append('arquivo', dados.arquivo);
  return form;
}

export const canhotosService = {
  list: async (params?: { search?: string; status?: StatusCanhoto | '' }) => {
    const response = await api.get<ListResponse<CanhotoEntrega>>(path, {
      params: {
        search: params?.search || undefined,
        status: params?.status || undefined,
      },
    });
    return unwrapList(response.data);
  },
  resumo: async () => (await api.get<ResumoCanhotos>(`${path}resumo/`)).data,
  create: async (dados: CanhotoFormData) =>
    (await api.post<CanhotoEntrega>(path, montarForm(dados))).data,
  update: async (id: number, dados: CanhotoFormData) =>
    (await api.patch<CanhotoEntrega>(`${path}${id}/`, montarForm(dados))).data,
  delete: async (id: number) => {
    await api.delete(`${path}${id}/`);
  },
};
