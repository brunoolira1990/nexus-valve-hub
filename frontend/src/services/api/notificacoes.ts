import api from './config';
import {
  buildListParams,
  type ListQueryParams,
  type PaginatedResponse,
} from '@/lib/apiList';

export type Notificacao = {
  id: number;
  modulo: string;
  modulo_label: string;
  tipo: string;
  tipo_label: string;
  prioridade: string;
  prioridade_label: string;
  empresa: number | null;
  empresa_nome: string;
  titulo: string;
  mensagem: string;
  url_destino: string;
  objeto_tipo: string;
  objeto_id: number | null;
  lida: boolean;
  arquivada: boolean;
  criado_em: string;
  lida_em: string | null;
  arquivada_em: string | null;
};

export type NotificacaoListParams = ListQueryParams & {
  modulo?: string;
  tipo?: string;
  prioridade?: string;
  lida?: 'true' | 'false';
  incluir_arquivadas?: 'true';
  busca?: string;
  /** Id da empresa ou 'sem-empresa'. */
  empresa?: string;
};

export type NotificacaoGrupo = {
  valor: string;
  rotulo: string;
  total: number;
  nao_lidas: number;
};

export type NotificacaoResumo = {
  total: number;
  nao_lidas: number;
  alta_prioridade: number;
  hoje: number;
  por_modulo: NotificacaoGrupo[];
  por_tipo: NotificacaoGrupo[];
  por_empresa: Array<{
    empresa_id: number | null;
    empresa_nome: string;
    total: number;
    nao_lidas: number;
  }>;
};

const notificacoesPath = 'notificacoes/';

export const notificacoesService = {
  listPaginated: async (params?: NotificacaoListParams) => {
    const query = { ...(params || {}) };
    if (!query.busca && query.search) query.busca = query.search;
    delete query.search;
    return (await api.get<PaginatedResponse<Notificacao>>(notificacoesPath, {
      params: buildListParams(query),
    })).data;
  },

  countNaoLidas: async () =>
    (await api.get<{ count: number }>(`${notificacoesPath}nao-lidas-count/`)).data.count,

  marcarLida: async (id: number) =>
    (await api.post<Notificacao>(`${notificacoesPath}${id}/marcar-lida/`)).data,

  resumo: async () =>
    (await api.get<NotificacaoResumo>(`${notificacoesPath}resumo/`)).data,

  /** Sem params marca todas; com filtros marca só o recorte filtrado. */
  marcarTodasLidas: async (params?: NotificacaoListParams) =>
    (await api.post<{ atualizadas: number; count: number }>(
      `${notificacoesPath}marcar-todas-lidas/`,
      undefined,
      { params: buildListParams({ ...(params || {}) }) },
    )).data,

  limparAntigas: async (dias = 30) =>
    (await api.post<{ arquivadas: number; dias: number }>(
      `${notificacoesPath}limpar-antigas/`,
      { dias },
    )).data,

  arquivar: async (id: number) =>
    (await api.post<Notificacao>(`${notificacoesPath}${id}/arquivar/`)).data,
};
