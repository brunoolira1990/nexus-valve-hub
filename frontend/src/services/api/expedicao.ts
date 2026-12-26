import api from './config';
import { buildListParams, type ListQueryParams, type PaginatedResponse } from '@/lib/apiList';
import type {
  CarregarItensOrigemResponse,
  ConferirTodosItensResponse,
  ExpedicaoCanhotoPayload,
  ExpedicaoEvento,
  ExpedicaoItem,
  ExpedicaoListResponse,
  ExpedicaoPayload,
  ExpedicaoPrefillOrigem,
  ExpedicaoResumo,
  ExpedicaoVinculoOpcao,
  ItemExpedicao,
  ItemExpedicaoListResponse,
  ItemExpedicaoPayload,
  StatusExpedicao,
  TipoVinculoExpedicao,
} from '@/types/expedicao';

const path = 'expedicoes/';

export const expedicaoService = {
  listPaginated: async (params?: ListQueryParams) => {
    const response = await api.get<ExpedicaoListResponse>(path, { params: buildListParams(params) });
    return response.data;
  },
  getById: async (id: number) => (await api.get<ExpedicaoItem>(`${path}${id}/`)).data,
  create: async (data: ExpedicaoPayload) => (await api.post<ExpedicaoItem>(path, data)).data,
  update: async (id: number, data: Partial<ExpedicaoPayload>) =>
    (await api.patch<ExpedicaoItem>(`${path}${id}/`, data)).data,
  delete: async (id: number) => {
    await api.delete(`${path}${id}/`);
  },
  resumo: async () => (await api.get<ExpedicaoResumo>(`${path}resumo/`)).data,
  alterarStatus: async (id: number, payload: { status: StatusExpedicao; ocorrencia_descricao?: string }) =>
    (await api.post<ExpedicaoItem>(`${path}${id}/alterar-status/`, payload)).data,
  cancelar: async (id: number, motivo?: string) =>
    (await api.post<ExpedicaoItem>(`${path}${id}/cancelar/`, { motivo: motivo || '' })).data,
  etiquetasPdf: async (id: number) =>
    (await api.post<Blob>(`${path}${id}/etiquetas-pdf/`, undefined, { responseType: 'blob' })).data,
  sincronizarNumeracaoNfe: async (id: number) =>
    (await api.post<ExpedicaoItem>(`${path}${id}/sincronizar-numeracao-nfe/`, {})).data,
  romaneioPdf: async (id: number) =>
    (await api.get<Blob>(`${path}${id}/romaneio-pdf/`, { responseType: 'blob' })).data,
  registrarCanhoto: async (id: number, payload: ExpedicaoCanhotoPayload) => {
    if (payload.canhoto_arquivo) {
      const fd = new FormData();
      fd.append('recebedor_nome', payload.recebedor_nome);
      if (payload.recebedor_documento) fd.append('recebedor_documento', payload.recebedor_documento);
      if (payload.canhoto_observacao) fd.append('canhoto_observacao', payload.canhoto_observacao);
      if (payload.data_hora_entrega_real) fd.append('data_hora_entrega_real', payload.data_hora_entrega_real);
      fd.append('marcar_entregue', payload.marcar_entregue ? 'true' : 'false');
      fd.append('canhoto_arquivo', payload.canhoto_arquivo);
      return (
        await api.post<ExpedicaoItem>(`${path}${id}/canhoto/`, fd, {
          headers: { 'Content-Type': 'multipart/form-data' },
        })
      ).data;
    }
    return (
      await api.post<ExpedicaoItem>(`${path}${id}/canhoto/`, {
        recebedor_nome: payload.recebedor_nome,
        recebedor_documento: payload.recebedor_documento || '',
        canhoto_observacao: payload.canhoto_observacao || '',
        data_hora_entrega_real: payload.data_hora_entrega_real || null,
        marcar_entregue: Boolean(payload.marcar_entregue),
      })
    ).data;
  },
  canhotoArquivoBlob: async (id: number) =>
    (await api.get<Blob>(`${path}${id}/canhoto-arquivo/`, { responseType: 'blob' })).data,
  eventos: async (id: number, params?: ListQueryParams) =>
    (await api.get<PaginatedResponse<ExpedicaoEvento>>(`${path}${id}/eventos/`, { params: buildListParams(params) })).data,
  preencherOrigem: async (params: {
    nfe_saida_id?: number;
    pedido_venda_id?: number;
    alocacao_atendimento_id?: number;
  }) =>
    (await api.get<ExpedicaoPrefillOrigem>(`${path}preencher-origem/`, { params: buildListParams(params) })).data,
  opcoesVinculos: async (
    tipo: TipoVinculoExpedicao,
    search: string,
    extra?: { limit?: number; pedido_venda_id?: number | null },
  ) =>
    (
      await api.get<ExpedicaoVinculoOpcao[]>(`${path}opcoes-vinculos/`, {
        params: buildListParams({
          tipo,
          search: search || undefined,
          limit: extra?.limit ?? 20,
          pedido_venda_id: extra?.pedido_venda_id ?? undefined,
        }),
      })
    ).data,
  listarItens: async (id: number) =>
    (await api.get<ItemExpedicaoListResponse>(`${path}${id}/itens/`)).data,
  adicionarItem: async (id: number, payload: ItemExpedicaoPayload) =>
    (await api.post<ItemExpedicao>(`${path}${id}/itens/`, payload)).data,
  atualizarItem: async (id: number, itemId: number, payload: ItemExpedicaoPayload) =>
    (await api.patch<ItemExpedicao>(`${path}${id}/itens/${itemId}/`, payload)).data,
  removerItem: async (id: number, itemId: number) => {
    await api.delete(`${path}${id}/itens/${itemId}/`);
  },
  carregarItensOrigem: async (
    id: number,
    payload?: { origem?: 'auto' | 'nfe_saida' | 'pedido_venda' | 'pedido_compra' | 'alocacao_atendimento'; substituir?: boolean },
  ) =>
    (await api.post<CarregarItensOrigemResponse>(`${path}${id}/itens/carregar-origem/`, payload || {})).data,
  conferirTodosItens: async (id: number) =>
    (await api.post<ConferirTodosItensResponse>(`${path}${id}/itens/conferir-todos/`, {})).data,
};
