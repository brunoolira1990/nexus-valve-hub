import api from './config';
import type {
  AnaliseComponenteMontagem,
  OrdemMontagem,
  PainelMontagem,
  RastreabilidadeOrdemMontagem,
  StatusOrdemMontagem,
} from '@/types/ordemMontagem';

const base = 'ordens-montagem/';
type ListResponse<T> = T[] | { results?: T[] };

function unwrapList<T>(payload: ListResponse<T>): T[] {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.results)) return payload.results;
  throw new Error('Resposta inesperada da API de ordens de montagem.');
}

export const ordemMontagemService = {
  painel: async () => (await api.get<PainelMontagem>(`${base}painel/`)).data,

  list: async (params?: { search?: string; status?: StatusOrdemMontagem | '' }) =>
    unwrapList(
      (
        await api.get<ListResponse<OrdemMontagem>>(base, {
          params: {
            search: params?.search || undefined,
            status: params?.status || undefined,
          },
        })
      ).data,
    ),

  get: async (id: number) => (await api.get<OrdemMontagem>(`${base}${id}/`)).data,

  create: async (dados: Record<string, unknown>) =>
    (await api.post<OrdemMontagem>(base, dados)).data,

  criarDePedido: async (dados: Record<string, unknown>) =>
    (await api.post<OrdemMontagem>(`${base}criar-de-pedido/`, dados)).data,

  analiseComponentes: async (id: number) =>
    (
      await api.get<{ componentes: AnaliseComponenteMontagem[] }>(
        `${base}${id}/analise-componentes/`,
      )
    ).data.componentes,

  rastreabilidade: async (id: number) =>
    (await api.get<RastreabilidadeOrdemMontagem>(`${base}${id}/rastreabilidade/`)).data,

  reservar: async (id: number) =>
    (await api.post<OrdemMontagem>(`${base}${id}/reservar/`, {})).data,

  iniciar: async (id: number, dados: { responsavel?: string }) =>
    (await api.post<OrdemMontagem>(`${base}${id}/iniciar/`, dados)).data,

  apontar: async (
    id: number,
    dados: { responsavel?: string; observacao?: string; quantidade_produzida?: string },
  ) => (await api.post<OrdemMontagem>(`${base}${id}/apontar/`, dados)).data,

  concluir: async (
    id: number,
    dados: {
      quantidade_produzida?: string;
      custo_mao_obra?: string;
      custo_outros?: string;
      responsavel?: string;
      observacao?: string;
    },
  ) => (await api.post<OrdemMontagem>(`${base}${id}/concluir/`, dados)).data,

  cancelar: async (id: number, motivo: string) =>
    (await api.post<OrdemMontagem>(`${base}${id}/cancelar/`, { motivo })).data,
};
