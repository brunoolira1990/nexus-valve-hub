import api from './config';
import {
  buildListParams,
  type ListQueryParams,
  type PaginatedResponse,
  unwrapListResults,
} from '@/lib/apiList';

export type CrmLeadOportunidadeResumo = {
  id: number;
  titulo: string;
  status: string;
  etapa: string;
  valor_estimado: string;
  probabilidade: number;
};

export type CrmLead = {
  id: number;
  external_id?: string | null;
  nome: string;
  cnpj: string;
  nome_contato: string;
  email: string;
  telefone: string;
  cidade: string;
  uf: string;
  produto_interesse?: string;
  pagina_origem?: string;
  utm_source?: string;
  utm_medium?: string;
  utm_campaign?: string;
  utm_content?: string;
  utm_term?: string;
  origem: string;
  status: string;
  responsavel_id: number | null;
  responsavel_nome: string;
  cliente_id: number | null;
  cliente_nome: string;
  empresa_id?: number | null;
  observacoes: string;
  oportunidades_count?: number;
  oportunidades_resumo?: CrmLeadOportunidadeResumo[];
  criado_em: string;
  atualizado_em: string;
};

export type CrmOportunidadePedidoPropostaResumo = {
  id: number;
  numero: string;
  status: string;
  valor_total: number;
};

export type CrmOportunidadePropostaResumo = {
  id: number;
  numero: string;
  status: string;
  data: string | null;
  valor_total: number;
  pedidos_gerados_resumo: CrmOportunidadePedidoPropostaResumo[];
};

export type CrmOportunidadePedidoVendaResumo = {
  id: number;
  numero: string;
  status: string;
  data: string | null;
  valor_total: number;
  proposta_id: number;
  proposta_numero: string;
};

export type CrmOportunidadeItemEscopo = {
  id: number;
  oportunidade_id: number;
  produto_id: number | null;
  produto_codigo: string;
  produto_descricao: string;
  produto_unidade: string;
  produto_ncm: string;
  descricao_tecnica: string;
  quantidade: string;
  valor_unitario_estimado: string;
  valor_total_estimado: number;
  observacao_tecnica: string;
  ordem: number;
  criado_em: string;
  atualizado_em: string;
};

export type CrmOportunidadeItemEscopoPayload = {
  produto_id?: number | null;
  descricao_tecnica?: string;
  quantidade?: number | string;
  valor_unitario_estimado?: number | string;
  observacao_tecnica?: string;
  ordem?: number;
  atualizar_valor_estimado?: boolean;
};

export type CrmOportunidadeItemEscopoMutationResponse = CrmOportunidadeItemEscopo & {
  valor_escopo_estimado?: number;
  oportunidade_valor_estimado?: string;
};

export type CrmStakeholderOportunidade = {
  id: number;
  oportunidade_id: number;
  nome: string;
  cargo: string;
  papel: string;
  papel_label: string;
  email: string;
  telefone: string;
  principal: boolean;
  observacoes: string;
  criado_em: string;
  atualizado_em: string;
};

export type CrmStakeholderOportunidadePayload = {
  nome: string;
  cargo?: string;
  papel?: string;
  email?: string;
  telefone?: string;
  principal?: boolean;
  observacoes?: string;
};

export type CrmConta360Resumo = {
  cliente: {
    id: number;
    razao_social: string;
    nome_fantasia: string;
    cnpj: string;
    cidade: string;
    uf: string;
    telefone: string;
    email: string;
    contato_responsavel: string;
    ativo: boolean;
    bloqueado: boolean;
  };
  resumo_comercial: {
    oportunidades_abertas: number;
    oportunidades_ganhas: number;
    oportunidades_perdidas: number;
    valor_pipeline_aberto: number;
    receita_ponderada: number;
    valor_ganho: number;
    propostas_total: number;
    pedidos_venda_total: number;
    valor_pedidos_venda: number;
    atividades_pendentes: number;
    nfes_total?: number;
    valor_nfes?: number;
    followups_proposta_pendentes?: number;
    conversoes_total?: number;
  };
  contatos_cadastro: Array<{
    id: number;
    tipo: string;
    nome: string;
    telefone: string;
    celular: string;
    email: string;
    principal: boolean;
  }>;
  stakeholders_oportunidades: Array<{
    id: number;
    oportunidade_id: number;
    oportunidade_titulo: string;
    nome: string;
    cargo: string;
    papel: string;
    papel_label: string;
    email: string;
    telefone: string;
    principal: boolean;
    observacoes: string;
  }>;
  oportunidades: Array<{
    id: number;
    titulo: string;
    status: string;
    etapa: string;
    responsavel_nome: string;
    valor_estimado: string;
    probabilidade: number;
    previsao_fechamento: string | null;
    proxima_acao: string | null;
    atualizado_em: string | null;
  }>;
  propostas: Array<{
    id: number;
    numero: string;
    status: string;
    data: string | null;
    valor_total: number;
    oportunidade_id: number | null;
    oportunidade_titulo: string;
    vendedor_nome: string;
  }>;
  pedidos_venda: Array<{
    id: number;
    numero: string;
    status: string;
    data: string | null;
    valor_total: number;
    proposta_id: number | null;
    proposta_numero: string;
  }>;
  atividades: Array<{
    id: number;
    titulo: string;
    tipo: string;
    status: string;
    agendada_para: string | null;
    oportunidade_id: number | null;
    oportunidade_titulo: string;
    lead_id: number | null;
    lead_nome: string;
    proposta_id?: number | null;
    proposta_numero?: string;
    responsavel_nome: string;
  }>;
  leads: Array<{
    id: number;
    nome: string;
    status: string;
    origem: string;
    origem_label?: string;
    responsavel_nome: string;
  }>;
  nfes?: Array<{
    id: number;
    numero: string;
    status: string;
    data: string | null;
    valor_total: number;
    pedido_venda_id: number | null;
    pedido_venda_numero: string;
  }>;
  conversoes?: CrmConversao[];
  historico_unificado?: CrmEventoHistoricoCliente[];
};

export type CrmConversao = {
  id: number;
  tipo: string;
  tipo_label: string;
  empresa_id: number | null;
  lead_id: number | null;
  lead_nome: string;
  oportunidade_id: number | null;
  oportunidade_titulo: string;
  proposta_id: number | null;
  proposta_numero: string;
  pedido_venda_id: number | null;
  pedido_venda_numero: string;
  origem_lead: string;
  origem_lead_label: string;
  usuario_id: number | null;
  usuario_nome: string;
  valor: number | string;
  criado_em: string;
};

export type CrmEventoHistoricoCliente = {
  categoria: 'CRM' | 'ATIVIDADE' | 'PROPOSTA' | 'PEDIDO' | 'NFE' | 'CONVERSAO' | string;
  quando: string;
  titulo: string;
  descricao: string;
  lead_id?: number | null;
  oportunidade_id?: number | null;
  oportunidade_titulo?: string;
  proposta_id?: number | null;
  proposta_numero?: string;
  pedido_venda_id?: number | null;
  pedido_venda_numero?: string;
  nfe_id?: number | null;
  nfe_numero?: string;
  atividade_id?: number | null;
  status?: string;
  valor?: number;
  responsavel_nome?: string;
};

export type CrmRastreabilidade = {
  lead: {
    id: number;
    nome: string;
    status: string;
    origem: string;
    origem_label: string;
    cliente_id: number | null;
    criado_em: string | null;
  } | null;
  oportunidade: {
    id: number;
    titulo: string;
    status: string;
    etapa: string;
    origem: string;
    cliente_id: number | null;
    valor_estimado: number;
    criado_em: string | null;
  };
  propostas: Array<{
    id: number;
    numero: string;
    status: string;
    data: string | null;
    validade: string | null;
    valor_total: number;
    vendedor_nome: string;
    pedidos: Array<{
      id: number;
      numero: string;
      status: string;
      data: string | null;
      valor_total: number;
      nfes: Array<{
        id: number;
        numero: string;
        status: string;
        data: string | null;
        valor_total: number;
        pedido_venda_id: number | null;
      }>;
    }>;
  }>;
  conversoes: CrmConversao[];
};

export type CrmDashboardParams = {
  responsavel_id?: number | string;
  dias_estagnacao?: number;
};

export type CrmDashboardResponse = {
  filtro: {
    responsavel_id: number | null;
    dias_estagnacao: number;
  };
  kpis: {
    leads_total: number;
    leads_novos: number;
    leads_qualificando: number;
    leads_convertidos: number;
    leads_descartados: number;
    oportunidades_total: number;
    oportunidades_abertas: number;
    oportunidades_ganhas: number;
    oportunidades_perdidas: number;
    valor_pipeline_aberto: number;
    receita_ponderada: number;
    valor_ganho: number;
    taxa_conversao_ganho: number;
    propostas_vinculadas: number;
    valor_propostas_vinculadas: number;
    pedidos_derivados: number;
    valor_pedidos_derivados: number;
    atividades_pendentes: number;
    atividades_vencidas: number;
    atividades_hoje: number;
    oportunidades_estagnadas: number;
    oportunidades_sem_proxima_acao: number;
  };
  funil_conversao: Array<{
    etapa: string;
    label: string;
    quantidade: number;
    valor_total: number | null;
  }>;
  pipeline_por_etapa: CrmFunilEtapaResumo[];
  taxas_conversao?: {
    lead_oportunidade: number;
    oportunidade_proposta: number;
    proposta_pedido: number;
    oportunidade_pedido: number;
    leads_com_oportunidade: number;
    oportunidades_com_proposta: number;
    propostas_com_pedido: number;
  };
  por_origem?: Array<{
    origem: string;
    label: string;
    leads: number;
    oportunidades: number;
    propostas: number;
    pedidos: number;
    valor_propostas: number;
    valor_pedidos: number;
    taxa_lead_pedido: number;
  }>;
  followups_proposta?: {
    pendentes: number;
    vencidos: number;
    hoje: number;
    proximos: Array<{
      id: number;
      titulo: string;
      tipo: string;
      agendada_para: string | null;
      proposta_id: number | null;
      proposta_numero: string;
      responsavel_nome: string;
      vencida: boolean;
    }>;
  };
  carteira_responsaveis: Array<{
    responsavel_id: number | null;
    responsavel_nome: string;
    oportunidades_abertas: number;
    oportunidades_ganhas: number;
    oportunidades_perdidas: number;
    valor_pipeline_aberto: number;
    receita_ponderada: number;
    valor_ganho: number;
    estagnadas: number;
    atividades_pendentes: number;
  }>;
  motivos_perda: Array<{
    motivo: string;
    quantidade: number;
    valor_total: number;
  }>;
  fila_prioritaria: {
    atividades: Array<{
      id: number;
      titulo: string;
      tipo: string;
      status: string;
      agendada_para: string | null;
      urgencia: 'VENCIDA' | 'HOJE' | 'FUTURA' | 'SEM_DATA';
      oportunidade_id: number | null;
      oportunidade_titulo: string;
      proposta_id?: number | null;
      proposta_numero?: string;
      lead_id: number | null;
      lead_nome: string;
      responsavel_nome: string;
    }>;
    oportunidades: Array<{
      id: number;
      titulo: string;
      etapa: string;
      cliente_id: number | null;
      cliente_nome: string;
      lead_id: number | null;
      lead_nome: string;
      responsavel_nome: string;
      valor_estimado: number;
      probabilidade: number;
      receita_ponderada: number;
      proxima_acao: string | null;
      previsao_fechamento: string | null;
      dias_sem_movimentacao: number;
      alertas: string[];
    }>;
  };
};

export type CrmOportunidade = {
  id: number;
  titulo: string;
  status: string;
  etapa: string;
  lead_id: number | null;
  lead_nome: string;
  lead_uf?: string;
  lead_cliente_id?: number | null;
  lead_cliente_nome?: string;
  cliente_id: number | null;
  cliente_nome: string;
  responsavel_id: number | null;
  responsavel_nome: string;
  empresa_id?: number | null;
  origem?: string;
  origem_label?: string;
  vendedor_sugerido_id?: number | null;
  vendedor_sugerido_nome?: string;
  valor_estimado: string;
  probabilidade: number;
  previsao_fechamento: string | null;
  proxima_acao: string | null;
  motivo_perda: string;
  observacoes: string;
  propostas_count?: number;
  propostas_resumo?: CrmOportunidadePropostaResumo[];
  pedidos_venda_resumo?: CrmOportunidadePedidoVendaResumo[];
  itens_escopo?: CrmOportunidadeItemEscopo[];
  itens_escopo_count?: number;
  valor_escopo_estimado?: number;
  stakeholders?: CrmStakeholderOportunidade[];
  stakeholders_count?: number;
  ultima_movimentacao_em?: string | null;
  dias_sem_movimentacao?: number;
  estagnada?: boolean;
  criado_em: string;
  atualizado_em: string;
};

export type CrmLeadPayload = Partial<
  Omit<
    CrmLead,
    | 'id'
    | 'external_id'
    | 'responsavel_nome'
    | 'cliente_nome'
    | 'oportunidades_count'
    | 'oportunidades_resumo'
    | 'criado_em'
    | 'atualizado_em'
  >
>;
export type CrmOportunidadePayload = Partial<
  Omit<
    CrmOportunidade,
    | 'id'
    | 'lead_nome'
    | 'lead_uf'
    | 'lead_cliente_id'
    | 'lead_cliente_nome'
    | 'cliente_nome'
    | 'responsavel_nome'
    | 'origem_label'
    | 'vendedor_sugerido_id'
    | 'vendedor_sugerido_nome'
    | 'propostas_count'
    | 'propostas_resumo'
    | 'pedidos_venda_resumo'
    | 'itens_escopo'
    | 'itens_escopo_count'
    | 'valor_escopo_estimado'
    | 'stakeholders'
    | 'stakeholders_count'
    | 'ultima_movimentacao_em'
    | 'dias_sem_movimentacao'
    | 'estagnada'
    | 'criado_em'
    | 'atualizado_em'
  >
>;

export type CrmAtividade = {
  id: number;
  titulo: string;
  tipo: string;
  status: string;
  lead_id: number | null;
  lead_nome: string;
  oportunidade_id: number | null;
  oportunidade_titulo: string;
  proposta_id?: number | null;
  proposta_numero?: string;
  proposta_cliente_nome?: string;
  empresa_id?: number | null;
  responsavel_id: number | null;
  responsavel_nome: string;
  descricao: string;
  agendada_para: string | null;
  concluida_em: string | null;
  criado_em: string;
  atualizado_em: string;
};

export type CrmAtividadePayload = Partial<Omit<CrmAtividade, 'id' | 'lead_nome' | 'oportunidade_titulo' | 'proposta_numero' | 'proposta_cliente_nome' | 'responsavel_nome' | 'criado_em' | 'atualizado_em'>>;

export type CrmHistoricoLead = {
  id: number;
  lead_id: number;
  lead_nome: string;
  evento: string;
  titulo: string;
  descricao: string;
  atividade_id: number | null;
  realizado_por_id: number | null;
  realizado_por_nome: string;
  dados: Record<string, unknown>;
  criado_em: string;
};

export type CrmHistoricoOportunidade = {
  id: number;
  oportunidade_id: number;
  tipo: string;
  tipo_label: string;
  titulo: string;
  descricao: string;
  usuario_id: number | null;
  usuario_nome: string;
  dados: Record<string, unknown>;
  criado_em: string;
};

export type CrmHistoricoOportunidadeListParams = ListQueryParams & {
  tipo?: string;
};

export type CrmNotaOportunidadePayload = {
  titulo?: string;
  descricao: string;
};

export type CrmFunilEtapaResumo = {
  etapa: string;
  label: string;
  quantidade: number;
  valor_total: number;
  receita_ponderada: number;
  estagnadas?: number;
};

export type CrmFunilResponsavelResumo = {
  responsavel_id: number | null;
  responsavel_nome: string;
  quantidade: number;
  valor_total: number;
  receita_ponderada: number;
  estagnadas: number;
};

export type CrmForecastMensalResumo = {
  competencia: string;
  label: string;
  quantidade: number;
  valor_total: number;
  receita_ponderada: number;
};

export type CrmResumoFunil = {
  total_abertas: number;
  total_ganhas: number;
  total_perdidas: number;
  valor_total_aberto: number;
  receita_ponderada: number;
  proximas_acoes_atrasadas: number;
  proximas_acoes_hoje: number;
  previsoes_vencidas: number;
  dias_estagnacao?: number;
  estagnadas_total?: number;
  por_etapa: CrmFunilEtapaResumo[];
  por_responsavel?: CrmFunilResponsavelResumo[];
  forecast_mensal?: CrmForecastMensalResumo[];
};

export type CrmLeadListParams = ListQueryParams & {
  status?: string;
  origem?: string;
  responsavel_id?: number | string;
};

export type CrmOportunidadeListParams = ListQueryParams & {
  status?: string;
  etapa?: string;
  responsavel_id?: number | string;
  cliente_id?: number | string;
  lead_id?: number | string;
  previsao_inicio?: string;
  previsao_fim?: string;
  previsao_mes?: string;
  estagnadas?: boolean | string;
  dias_estagnacao?: number;
};

export type CrmAtividadeListParams = ListQueryParams & {
  status?: string;
  tipo?: string;
  lead_id?: number | string;
  oportunidade_id?: number | string;
  proposta_id?: number | string;
  responsavel_id?: number | string;
  vencidas?: boolean | string;
  somente_proposta?: boolean | string;
};

export type CrmConversaoListParams = ListQueryParams & {
  tipo?: string;
  origem_lead?: string;
  lead_id?: number | string;
  oportunidade_id?: number | string;
  proposta_id?: number | string;
};

export type CrmHistoricoLeadListParams = ListQueryParams & {
  lead_id?: number | string;
  evento?: string;
};

const leadsPath = 'crm/leads/';
const oportunidadesPath = 'crm/oportunidades/';
const atividadesPath = 'crm/atividades/';
const historicoLeadsPath = 'crm/historico-leads/';

export const crmService = {
  leads: {
    listPaginated: async (params?: CrmLeadListParams) =>
      (await api.get<PaginatedResponse<CrmLead>>(leadsPath, { params: buildListParams(params) })).data,
    getAll: async (params?: CrmLeadListParams) =>
      unwrapListResults(await api.get<CrmLead[] | PaginatedResponse<CrmLead>>(leadsPath, { params: { ...buildListParams(params), limit: params?.limit ?? 100 } }).then((response) => response.data)),
    getById: async (id: number) =>
      (await api.get<CrmLead>(`${leadsPath}${id}/`)).data,
    create: async (payload: CrmLeadPayload) => (await api.post<CrmLead>(leadsPath, payload)).data,
    update: async (id: number, payload: CrmLeadPayload) =>
      (await api.patch<CrmLead>(`${leadsPath}${id}/`, payload)).data,
    delete: async (id: number) => {
      await api.delete(`${leadsPath}${id}/`);
    },
    converterOportunidade: async (id: number, payload?: { titulo?: string; forcar?: boolean }) =>
      (
        await api.post<{
          oportunidade_id: number;
          oportunidade_titulo: string;
          criada: boolean;
          lead_id: number;
          origem: string;
        }>(`${leadsPath}${id}/converter-oportunidade/`, payload ?? {})
      ).data,
    gerarProposta: async (id: number, payload?: { validade_dias?: number }) =>
      (
        await api.post<{
          proposta_id: number;
          proposta_numero: string;
          oportunidade_id: number;
          lead_id: number;
          origem: string;
          valor_total: number;
        }>(`${leadsPath}${id}/gerar-proposta/`, payload ?? {})
      ).data,
  },
  atividades: {
    listPaginated: async (params?: CrmAtividadeListParams) =>
      (await api.get<PaginatedResponse<CrmAtividade>>(atividadesPath, { params: buildListParams(params) })).data,
    getAll: async (params?: CrmAtividadeListParams) =>
      unwrapListResults(await api.get<CrmAtividade[] | PaginatedResponse<CrmAtividade>>(atividadesPath, { params: { ...buildListParams(params), limit: params?.limit ?? 100 } }).then((response) => response.data)),
    getById: async (id: number) =>
      (await api.get<CrmAtividade>(`${atividadesPath}${id}/`)).data,
    create: async (payload: CrmAtividadePayload) =>
      (await api.post<CrmAtividade>(atividadesPath, payload)).data,
    update: async (id: number, payload: CrmAtividadePayload) =>
      (await api.patch<CrmAtividade>(`${atividadesPath}${id}/`, payload)).data,
    delete: async (id: number) => {
      await api.delete(`${atividadesPath}${id}/`);
    },
  },
  historicoLeads: {
    listPaginated: async (params?: CrmHistoricoLeadListParams) =>
      (await api.get<PaginatedResponse<CrmHistoricoLead>>(historicoLeadsPath, { params: buildListParams(params) })).data,
  },
  oportunidades: {
    listPaginated: async (params?: CrmOportunidadeListParams) =>
      (await api.get<PaginatedResponse<CrmOportunidade>>(oportunidadesPath, { params: buildListParams(params) })).data,
    getAll: async (params?: CrmOportunidadeListParams) =>
      unwrapListResults(await api.get<CrmOportunidade[] | PaginatedResponse<CrmOportunidade>>(oportunidadesPath, { params: { ...buildListParams(params), limit: params?.limit ?? 100 } }).then((response) => response.data)),
    getById: async (id: number) =>
      (await api.get<CrmOportunidade>(`${oportunidadesPath}${id}/`)).data,
    resumoFunil: async (params?: CrmOportunidadeListParams) =>
      (await api.get<CrmResumoFunil>(`${oportunidadesPath}resumo-funil/`, { params: buildListParams(params) })).data,
    historico: async (id: number, params?: CrmHistoricoOportunidadeListParams) =>
      (await api.get<PaginatedResponse<CrmHistoricoOportunidade>>(`${oportunidadesPath}${id}/historico/`, { params: buildListParams(params) })).data,
    criarNota: async (id: number, payload: CrmNotaOportunidadePayload) =>
      (await api.post<CrmHistoricoOportunidade>(`${oportunidadesPath}${id}/notas/`, payload)).data,
    listarItensEscopo: async (id: number) =>
      (
        await api.get<{
          count: number;
          valor_escopo_estimado: number;
          results: CrmOportunidadeItemEscopo[];
        }>(`${oportunidadesPath}${id}/itens-escopo/`)
      ).data,
    criarItemEscopo: async (id: number, payload: CrmOportunidadeItemEscopoPayload) =>
      (
        await api.post<CrmOportunidadeItemEscopoMutationResponse>(
          `${oportunidadesPath}${id}/itens-escopo/`,
          payload,
        )
      ).data,
    atualizarItemEscopo: async (
      id: number,
      itemId: number,
      payload: CrmOportunidadeItemEscopoPayload,
    ) =>
      (
        await api.patch<CrmOportunidadeItemEscopoMutationResponse>(
          `${oportunidadesPath}${id}/itens-escopo/${itemId}/`,
          payload,
        )
      ).data,
    excluirItemEscopo: async (
      id: number,
      itemId: number,
      options?: { atualizar_valor_estimado?: boolean },
    ) =>
      (
        await api.delete<{
          deleted: boolean;
          valor_escopo_estimado: number;
          oportunidade_valor_estimado: string;
        }>(`${oportunidadesPath}${id}/itens-escopo/${itemId}/`, {
          params: options?.atualizar_valor_estimado ? { atualizar_valor_estimado: '1' } : undefined,
        })
      ).data,
    gerarProposta: async (id: number, payload?: { validade_dias?: number }) =>
      (
        await api.post<{
          proposta_id: number;
          proposta_numero: string;
          oportunidade_id: number;
          lead_id: number | null;
          origem: string;
          valor_total: number;
          itens: number;
        }>(`${oportunidadesPath}${id}/gerar-proposta/`, payload ?? {})
      ).data,
    rastreabilidade: async (id: number) =>
      (await api.get<CrmRastreabilidade>(`${oportunidadesPath}${id}/rastreabilidade/`)).data,
    aplicarValorEscopo: async (id: number) =>
      (
        await api.post<{
          oportunidade_id: number;
          valor_estimado: string;
          valor_escopo_estimado: number;
        }>(`${oportunidadesPath}${id}/aplicar-valor-escopo/`)
      ).data,
    listarStakeholders: async (id: number) =>
      (
        await api.get<{
          count: number;
          results: CrmStakeholderOportunidade[];
        }>(`${oportunidadesPath}${id}/stakeholders/`)
      ).data,
    criarStakeholder: async (id: number, payload: CrmStakeholderOportunidadePayload) =>
      (
        await api.post<CrmStakeholderOportunidade>(
          `${oportunidadesPath}${id}/stakeholders/`,
          payload,
        )
      ).data,
    atualizarStakeholder: async (
      id: number,
      stakeholderId: number,
      payload: Partial<CrmStakeholderOportunidadePayload>,
    ) =>
      (
        await api.patch<CrmStakeholderOportunidade>(
          `${oportunidadesPath}${id}/stakeholders/${stakeholderId}/`,
          payload,
        )
      ).data,
    excluirStakeholder: async (id: number, stakeholderId: number) =>
      (
        await api.delete<{ deleted: boolean }>(
          `${oportunidadesPath}${id}/stakeholders/${stakeholderId}/`,
        )
      ).data,
    create: async (payload: CrmOportunidadePayload) =>
      (await api.post<CrmOportunidade>(oportunidadesPath, payload)).data,
    update: async (id: number, payload: CrmOportunidadePayload) =>
      (await api.patch<CrmOportunidade>(`${oportunidadesPath}${id}/`, payload)).data,
    delete: async (id: number) => {
      await api.delete(`${oportunidadesPath}${id}/`);
    },
  },
  contas: {
    resumo: async (clienteId: number) =>
      (await api.get<CrmConta360Resumo>(`crm/contas/${clienteId}/resumo/`)).data,
    historico: async (clienteId: number, params?: { limite?: number; tipo?: string }) =>
      (
        await api.get<{
          cliente_id: number;
          eventos: CrmEventoHistoricoCliente[];
          nfes: NonNullable<CrmConta360Resumo['nfes']>;
          conversoes: CrmConversao[];
          resumo: { nfes_total: number; valor_nfes: number; conversoes_total: number };
        }>(`crm/contas/${clienteId}/historico/`, { params })
      ).data,
  },
  conversoes: {
    listPaginated: async (params?: CrmConversaoListParams) =>
      (
        await api.get<PaginatedResponse<CrmConversao>>('crm/conversoes/', {
          params: buildListParams(params),
        })
      ).data,
  },
  dashboard: {
    get: async (params?: CrmDashboardParams) =>
      (await api.get<CrmDashboardResponse>('crm/dashboard/', { params: buildListParams(params) })).data,
  },
};
