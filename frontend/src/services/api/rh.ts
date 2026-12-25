import api from './config';
import { buildListParams, unwrapListResults, type ListQueryParams, type PaginatedResponse } from '@/lib/apiList';

/**
 * Módulo 12 Folha/RH (Onda 2). Consome /api/rh/ pelo cliente existente
 * (token + header X-Empresa-Id do interceptor em ./config).
 * Valores monetários chegam como string decimal do DRF; a UI formata.
 */

export type Valor = string | number | null | undefined;

export type PainelRh = {
  colaboradores_ativos: number;
  folha_mes: { competencia: string; liquido: Valor; custo_total: Valor; status: string } | null;
  ferias_proximas: { vinculo_nome: string; inicio: string; fim: string; dias: number }[];
  obrigacoes_pendentes: { tipo: string; prazo: string; status: string; competencia: string }[];
  aniversariantes_mes: { nome: string; data: string }[];
  admissoes_90d: number;
  desligamentos_90d: number;
  custo_por_departamento: { departamento: string; custo: Valor }[];
  provisao_mes: { competencia: string; total: Valor; por_tipo: Record<string, Valor> } | Valor;
};

export type VinculoRh = {
  id: number;
  colaborador: number;
  colaborador_nome: string;
  cpf_mascarado?: string | null;
  empresa: number;
  empresa_nome?: string;
  matricula?: string;
  cargo?: string;
  departamento?: string;
  salario: Valor;
  tipo_contrato: string;
  data_admissao: string;
  data_demissao?: string | null;
  status: string;
  jornada_horas_semanais?: Valor;
  horas_mes?: Valor;
  dependentes_irrf?: number;
  banco?: string;
  agencia?: string;
  conta?: string;
  agencia_mascarada?: string | null;
  conta_mascarada?: string | null;
  chave_pix?: string;
  centro_custo?: string;
  observacoes?: string;
};

export type VinculoRhPayload = {
  colaborador: number;
  empresa: number;
  matricula?: string;
  cargo?: string;
  departamento?: string;
  salario: string;
  tipo_contrato: string;
  jornada_horas_semanais?: string;
  horas_mes?: string;
  data_admissao: string;
  dependentes_irrf?: number;
  banco?: string;
  agencia?: string;
  conta?: string;
  chave_pix?: string;
  centro_custo?: string;
  observacoes?: string;
};

export type SaldoFerias = {
  periodos: {
    aquisitivo_inicio: string;
    aquisitivo_fim: string;
    saldo_dias: number;
    vencimento_concessivo: string;
  }[];
  saldo_total: number;
};

export type BancoHoras = { horas_extras: Valor; horas_falta: Valor; saldo: Valor };

export type ColaboradorSelect = { id: number; nome: string; codigo?: string; ativo?: boolean };

export type Rubrica = {
  id: number;
  codigo: string;
  nome: string;
  tipo: string;
  incide_inss: boolean;
  incide_irrf: boolean;
  incide_fgts: boolean;
  ativa: boolean;
};

export type TabelaLegal = {
  id: number;
  tipo: string;
  vigencia_inicio: string;
  vigencia_fim?: string | null;
  faixas: unknown;
  parametros: unknown;
  observacao?: string;
};

export type Folha = {
  id: number;
  empresa: number;
  empresa_nome?: string;
  competencia_ano: number;
  competencia_mes: number;
  tipo: string;
  status: string;
  data_pagamento?: string | null;
  total_proventos: Valor;
  total_descontos: Valor;
  total_liquido: Valor;
  total_inss: Valor;
  total_irrf: Valor;
  total_fgts: Valor;
  total_encargos_patronais: Valor;
  custo_total: Valor;
};

export type HoleriteItem = {
  rubrica_codigo: string;
  descricao: string;
  tipo: string;
  referencia?: Valor;
  valor: Valor;
};

export type Holerite = {
  id: number;
  vinculo: number;
  vinculo_nome: string;
  cargo?: string;
  departamento?: string;
  salario_base: Valor;
  total_proventos: Valor;
  total_descontos: Valor;
  liquido: Valor;
  inss: Valor;
  irrf: Valor;
  fgts: Valor;
  encargos_patronais: Valor;
  itens: HoleriteItem[];
};

export type Ferias = {
  id: number;
  vinculo: number;
  vinculo_nome: string;
  periodo_aquisitivo_inicio?: string;
  periodo_aquisitivo_fim?: string;
  inicio: string;
  fim: string;
  dias: number;
  dias_abono?: number;
  status: string;
  valor_bruto?: Valor;
  valor_terco?: Valor;
  valor_liquido?: Valor;
};

export type Ponto = {
  id: number;
  vinculo: number;
  vinculo_nome: string;
  data: string;
  entrada?: string | null;
  saida_almoco?: string | null;
  retorno_almoco?: string | null;
  saida?: string | null;
  horas_trabalhadas?: Valor;
  horas_extras?: Valor;
  horas_falta?: Valor;
  origem?: string;
};

export type Beneficio = {
  id: number;
  vinculo: number;
  vinculo_nome: string;
  tipo: string;
  descricao?: string;
  valor_empresa: Valor;
  valor_colaborador: Valor;
  ativo: boolean;
  inicio?: string | null;
  fim?: string | null;
};

export type Provisao = {
  id: number;
  competencia_ano: number;
  competencia_mes: number;
  tipo: string;
  valor: Valor;
};

export type Obrigacao = {
  id: number;
  empresa?: number;
  empresa_nome?: string;
  competencia_ano: number;
  competencia_mes: number;
  tipo: string;
  prazo: string;
  status: string;
  observacao?: string;
};

export type MeuHolerite = {
  id: number;
  competencia: string;
  tipo_folha: string;
  liquido: Valor;
  total_proventos: Valor;
  total_descontos: Valor;
};

export type AcaoFolhaResultado = Folha & { detail?: string; criados?: number };

const base = 'rh/';

async function lista<T>(path: string, params?: ListQueryParams): Promise<T[]> {
  const { data } = await api.get<T[] | PaginatedResponse<T>>(path, { params: buildListParams(params) });
  return unwrapListResults(data);
}

async function pagina<T>(path: string, params?: ListQueryParams): Promise<PaginatedResponse<T>> {
  const { data } = await api.get<T[] | PaginatedResponse<T>>(path, { params: buildListParams(params) });
  if (Array.isArray(data)) {
    return { count: data.length, page: 1, page_size: data.length, total_pages: 1, next: null, previous: null, results: data };
  }
  return data;
}

export const rhService = {
  painel: async () => (await api.get<PainelRh>(`${base}painel/`)).data,

  // Colaboradores (cadastro existente) para selects: GET /api/colaboradores/?search=
  colaboradoresParaSelect: async (search = ''): Promise<ColaboradorSelect[]> => {
    const params: Record<string, string | number> = { limit: 100, ativo: 'true' };
    if (search.trim()) params.search = search.trim();
    const { data } = await api.get<ColaboradorSelect[] | PaginatedResponse<ColaboradorSelect>>('colaboradores/', { params });
    return unwrapListResults(data);
  },

  // Vínculos (colaboradores na folha)
  listarVinculos: (params?: ListQueryParams) => pagina<VinculoRh>(`${base}vinculos/`, params),
  vinculosParaSelect: async (): Promise<VinculoRh[]> => {
    const ativos = await lista<VinculoRh>(`${base}vinculos/`, { status: 'ATIVO', page_size: 100 });
    if (ativos.length > 0) return ativos;
    return lista<VinculoRh>(`${base}vinculos/`, { page_size: 100 });
  },
  obterVinculo: async (id: number) => (await api.get<VinculoRh>(`${base}vinculos/${id}/`)).data,
  criarVinculo: async (payload: VinculoRhPayload) => (await api.post<VinculoRh>(`${base}vinculos/`, payload)).data,
  atualizarVinculo: async (id: number, payload: Partial<VinculoRhPayload>) =>
    (await api.patch<VinculoRh>(`${base}vinculos/${id}/`, payload)).data,
  desligarVinculo: async (
    id: number,
    payload: { data_demissao: string; motivo_demissao: string; tipo_rescisao: string; aviso_previo_dias: number },
  ) => (await api.post<VinculoRh>(`${base}vinculos/${id}/desligar/`, payload)).data,
  saldoFerias: async (id: number) => (await api.get<SaldoFerias>(`${base}vinculos/${id}/saldo-ferias/`)).data,
  bancoHoras: async (id: number, ano: number, mes: number) =>
    (await api.get<BancoHoras>(`${base}vinculos/${id}/banco-horas/`, { params: { ano, mes } })).data,

  // Rubricas
  listarRubricas: () => lista<Rubrica>(`${base}rubricas/`, { page_size: 100 }),
  criarRubrica: async (payload: Omit<Rubrica, 'id'>) => (await api.post<Rubrica>(`${base}rubricas/`, payload)).data,
  atualizarRubrica: async (id: number, payload: Partial<Omit<Rubrica, 'id'>>) =>
    (await api.patch<Rubrica>(`${base}rubricas/${id}/`, payload)).data,

  // Tabelas legais parametrizadas
  listarTabelas: () => lista<TabelaLegal>(`${base}tabelas-legais/`, { page_size: 100 }),
  criarTabela: async (payload: Omit<TabelaLegal, 'id'>) =>
    (await api.post<TabelaLegal>(`${base}tabelas-legais/`, payload)).data,
  atualizarTabela: async (id: number, payload: Partial<Omit<TabelaLegal, 'id'>>) =>
    (await api.patch<TabelaLegal>(`${base}tabelas-legais/${id}/`, payload)).data,

  // Folhas e holerites
  listarFolhas: (params?: ListQueryParams) => pagina<Folha>(`${base}folhas/`, params),
  obterFolha: async (id: number) => (await api.get<Folha>(`${base}folhas/${id}/`)).data,
  criarFolha: async (payload: {
    empresa: number;
    competencia_ano: number;
    competencia_mes: number;
    tipo: string;
    data_pagamento?: string;
  }) => (await api.post<Folha>(`${base}folhas/`, payload)).data,
  acaoFolha: async (id: number, acao: 'calcular' | 'fechar' | 'gerar-titulos' | 'gerar-lancamentos') =>
    (await api.post<AcaoFolhaResultado>(`${base}folhas/${id}/${acao}/`, {})).data,
  holeritesDaFolha: (id: number) => lista<Holerite>(`${base}folhas/${id}/holerites/`, { page_size: 200 }),
  baixarHoleritePdf: async (id: number, nomeArquivo = `holerite-${id}.pdf`) => {
    const { data } = await api.get(`${base}holerites/${id}/pdf/`, { responseType: 'blob' });
    const url = URL.createObjectURL(data as Blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = nomeArquivo;
    link.click();
    URL.revokeObjectURL(url);
  },
  meusHolerites: async (): Promise<{ itens: MeuHolerite[]; detail?: string }> => {
    const { data } = await api.get<MeuHolerite[] | PaginatedResponse<MeuHolerite> | { detail?: string }>(
      `${base}meus-holerites/`,
    );
    if (Array.isArray(data) || (data && Array.isArray((data as PaginatedResponse<MeuHolerite>).results))) {
      return { itens: unwrapListResults(data as MeuHolerite[] | PaginatedResponse<MeuHolerite>) };
    }
    return { itens: [], detail: (data as { detail?: string })?.detail };
  },

  // Férias
  listarFerias: (params?: ListQueryParams) => pagina<Ferias>(`${base}ferias/`, params),
  criarFerias: async (payload: {
    vinculo: number;
    periodo_aquisitivo_inicio?: string;
    periodo_aquisitivo_fim?: string;
    inicio: string;
    fim: string;
    dias: number;
    dias_abono?: number;
  }) => (await api.post<Ferias>(`${base}ferias/`, payload)).data,
  aprovarFerias: async (id: number) => (await api.post<Ferias>(`${base}ferias/${id}/aprovar/`, {})).data,

  // Ponto
  listarPonto: (params?: ListQueryParams) => pagina<Ponto>(`${base}ponto/`, params),
  criarPonto: async (payload: {
    vinculo: number;
    data: string;
    entrada?: string;
    saida_almoco?: string;
    retorno_almoco?: string;
    saida?: string;
  }) => (await api.post<Ponto>(`${base}ponto/`, payload)).data,
  importarPontoCsv: async (conteudoCsv: string) =>
    (await api.post<{ importados: number; erros: string[] }>(`${base}ponto/importar/`, { conteudo_csv: conteudoCsv })).data,

  // Benefícios
  listarBeneficios: (params?: ListQueryParams) => pagina<Beneficio>(`${base}beneficios/`, params),
  criarBeneficio: async (payload: Omit<Beneficio, 'id' | 'vinculo_nome'>) =>
    (await api.post<Beneficio>(`${base}beneficios/`, payload)).data,
  atualizarBeneficio: async (id: number, payload: Partial<Omit<Beneficio, 'id' | 'vinculo_nome'>>) =>
    (await api.patch<Beneficio>(`${base}beneficios/${id}/`, payload)).data,

  // Provisões (somente leitura) e obrigações
  listarProvisoes: (params?: ListQueryParams) => lista<Provisao>(`${base}provisoes/`, { page_size: 100, ...params }),
  listarObrigacoes: (params?: ListQueryParams) => pagina<Obrigacao>(`${base}obrigacoes/`, params),
  criarObrigacao: async (payload: {
    empresa?: number;
    competencia_ano: number;
    competencia_mes: number;
    tipo: string;
    prazo: string;
    observacao?: string;
  }) => (await api.post<Obrigacao>(`${base}obrigacoes/`, payload)).data,
  marcarObrigacao: async (id: number, status: string) =>
    (await api.post<Obrigacao>(`${base}obrigacoes/${id}/marcar/`, { status })).data,
};
