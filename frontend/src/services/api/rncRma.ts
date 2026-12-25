import api from './config';
import type {
  AcaoCorretiva,
  AutorizacaoDevolucao,
  PainelRncRma,
  RegistroNaoConformidade,
} from '@/types/rncRma';

type ListResponse<T> = T[] | { results?: T[] };

function unwrapList<T>(payload: ListResponse<T>): T[] {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.results)) return payload.results;
  throw new Error('Resposta inesperada da API de qualidade (RNC/RMA).');
}

export const rncRmaService = {
  painel: async () =>
    (await api.get<PainelRncRma>('qualidade/rncs/painel/')).data,

  listRncs: async (params?: { search?: string; status?: string; origem?: string }) =>
    unwrapList(
      (
        await api.get<ListResponse<RegistroNaoConformidade>>('qualidade/rncs/', {
          params: {
            search: params?.search || undefined,
            status: params?.status || undefined,
            origem: params?.origem || undefined,
          },
        })
      ).data,
    ),

  getRnc: async (id: number) =>
    (await api.get<RegistroNaoConformidade>(`qualidade/rncs/${id}/`)).data,

  createRnc: async (dados: Record<string, unknown>) =>
    (await api.post<RegistroNaoConformidade>('qualidade/rncs/', dados)).data,

  mudarStatusRnc: async (id: number, status: string, observacao = '') =>
    (
      await api.post<RegistroNaoConformidade>(`qualidade/rncs/${id}/status/`, {
        status,
        observacao,
      })
    ).data,

  concluirRnc: async (
    id: number,
    dados: { disposicao?: string; causa_raiz?: string; observacao?: string },
  ) =>
    (await api.post<RegistroNaoConformidade>(`qualidade/rncs/${id}/concluir/`, dados))
      .data,

  cancelarRnc: async (id: number, motivo: string) =>
    (
      await api.post<RegistroNaoConformidade>(`qualidade/rncs/${id}/cancelar/`, {
        motivo,
      })
    ).data,

  criarAcao: async (rncId: number, dados: Record<string, unknown>) =>
    (
      await api.post<RegistroNaoConformidade>(
        `qualidade/rncs/${rncId}/acoes/`,
        dados,
      )
    ).data,

  concluirAcao: async (acaoId: number) =>
    (
      await api.post<AcaoCorretiva>(
        `qualidade/acoes-corretivas/${acaoId}/concluir/`,
        {},
      )
    ).data,

  cancelarAcao: async (acaoId: number, motivo = '') =>
    (
      await api.post<AcaoCorretiva>(
        `qualidade/acoes-corretivas/${acaoId}/cancelar/`,
        { motivo },
      )
    ).data,

  verificarEficacia: async (acaoId: number, eficacia: string, observacao = '') =>
    (
      await api.post<AcaoCorretiva>(
        `qualidade/acoes-corretivas/${acaoId}/verificar-eficacia/`,
        { eficacia, observacao },
      )
    ).data,

  autorizarRmaDeRnc: async (rncId: number, dados: Record<string, unknown>) =>
    (
      await api.post<AutorizacaoDevolucao>(
        `qualidade/rncs/${rncId}/autorizar-rma/`,
        dados,
      )
    ).data,

  listRmas: async (params?: { search?: string; status?: string }) =>
    unwrapList(
      (
        await api.get<ListResponse<AutorizacaoDevolucao>>('qualidade/rmas/', {
          params: {
            search: params?.search || undefined,
            status: params?.status || undefined,
          },
        })
      ).data,
    ),

  getRma: async (id: number) =>
    (await api.get<AutorizacaoDevolucao>(`qualidade/rmas/${id}/`)).data,

  createRma: async (dados: Record<string, unknown>) =>
    (await api.post<AutorizacaoDevolucao>('qualidade/rmas/', dados)).data,

  receberRma: async (id: number, item: number, quantidade: string) =>
    (
      await api.post<AutorizacaoDevolucao>(`qualidade/rmas/${id}/receber/`, {
        item,
        quantidade,
      })
    ).data,

  inspecionarRma: async (id: number, dados: Record<string, unknown>) =>
    (await api.post<AutorizacaoDevolucao>(`qualidade/rmas/${id}/inspecionar/`, dados))
      .data,

  concluirRetrabalhoRma: async (id: number, dados: Record<string, unknown>) =>
    (
      await api.post<AutorizacaoDevolucao>(
        `qualidade/rmas/${id}/concluir-retrabalho/`,
        dados,
      )
    ).data,

  compensacaoRma: async (id: number, dados: Record<string, unknown>) =>
    (await api.post<AutorizacaoDevolucao>(`qualidade/rmas/${id}/compensacao/`, dados))
      .data,

  ressarcimentoRma: async (id: number, dados: Record<string, unknown>) =>
    (
      await api.post<AutorizacaoDevolucao>(
        `qualidade/rmas/${id}/ressarcimento/`,
        dados,
      )
    ).data,

  concluirRma: async (id: number, observacao = '') =>
    (
      await api.post<AutorizacaoDevolucao>(`qualidade/rmas/${id}/concluir/`, {
        observacao,
      })
    ).data,

  cancelarRma: async (id: number, motivo: string) =>
    (
      await api.post<AutorizacaoDevolucao>(`qualidade/rmas/${id}/cancelar/`, {
        motivo,
      })
    ).data,
};
