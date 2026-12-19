import api from './config';

export type AuditoriaAtor = {
  id: number | null;
  nome: string | null;
};

/** Valor de FK/enum resolvido pelo backend para exibição (antes era só o id ou o código cru). */
export type AuditoriaValorResolvido = {
  valor: string | number | null;
  id: number | string | null;
  nome: string;
};

export type AuditoriaCampoAlteracao =
  | { antes: unknown; depois: unknown; sensivel?: never; alterado?: never }
  | { sensivel: true; alterado: true; antes?: never; depois?: never };

export type RegistroAuditoria = {
  id: number;
  operacao: 'CREATE' | 'UPDATE' | string;
  /**
   * Nome máquina da ação de domínio (PR 1: coluna `acao` em RegistroAuditoria).
   * ''/ausente = diff de campo comum; presente = renderizar como EVENTO no
   * histórico (label via ACAO_LABELS). Opcional no tipo por retrocompatibilidade
   * com fixtures antigas que não o traziam.
   */
  acao?: string;
  ator: AuditoriaAtor;
  criado_em: string;
  alteracoes: Record<string, AuditoriaCampoAlteracao>;
};

export type AuditoriaHistoricoResponse = {
  count: number;
  next: string | null;
  previous: string | null;
  results: RegistroAuditoria[];
};

export type EventoAuditoria = RegistroAuditoria & {
  app_label: string;
  model_name: string;
  object_id: number;
};

export type AuditoriaEventosResponse = {
  count: number;
  next: string | null;
  previous: string | null;
  results: EventoAuditoria[];
};

export type AuditoriaFiltros = {
  modulos: string[];
  entidades: Array<{ app_label: string; model_name: string }>;
  acoes: string[];
  operacoes: string[];
  usuarios: Array<{ id: number; nome: string }>;
};

export type AuditoriaEventosParams = {
  modulo?: string;
  entidade?: string;
  acao?: string;
  operacao?: string;
  usuario?: number;
  object_id?: number;
  inicio?: string;
  fim?: string;
  page?: number;
  page_size?: number;
};

export const auditoriaService = {
  capacidade: async () =>
    (await api.get<{ pode_visualizar: boolean }>('auditoria/capacidade/')).data,
  historicoObjeto: async (
    appLabel: string,
    modelName: string,
    objectId: number,
    params?: { page?: number; page_size?: number },
  ) =>
    (
      await api.get<AuditoriaHistoricoResponse>(
        `auditoria/objetos/${appLabel}/${modelName}/${objectId}/`,
        { params },
      )
    ).data,
  /** Módulo Auditoria: lista central com filtros (somente leitura). */
  eventos: async (params?: AuditoriaEventosParams) =>
    (await api.get<AuditoriaEventosResponse>('auditoria/eventos/', { params })).data,
  evento: async (id: number) =>
    (await api.get<EventoAuditoria>(`auditoria/eventos/${id}/`)).data,
  filtros: async () => (await api.get<AuditoriaFiltros>('auditoria/filtros/')).data,
};
