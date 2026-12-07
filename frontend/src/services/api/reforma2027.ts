import api from './config';

type PaginatedOrList<T> = T[] | { results?: T[]; count?: number };

function unwrapList<T>(data: PaginatedOrList<T> | null | undefined): T[] {
  if (Array.isArray(data)) return data;
  if (data && Array.isArray(data.results)) return data.results;
  return [];
}

export type StatusVigencia = 'ATIVA' | 'FUTURA' | 'EXPIRADA' | 'BASE_SEM_DATA';

export interface AliquotaIcmsUFDTO {
  id: number;
  uf: string;
  alias?: string;
  aliquota_interna: string;
  aliquota_interestadual: string;
  aliquota_fcp: string | null;
  usa_base_dupla: boolean;
  vigencia_inicio: string | null;
  vigencia_fim: string | null;
  ativo: boolean;
  atualizado_em?: string;
  atualizado_por_nome?: string;
}

export interface CatalogoCstIbsCbsDTO {
  id: number;
  codigo: string;
  descricao: string;
  tributado_integralmente: boolean;
  permite_reducao_aliquota: boolean;
  permite_diferimento: boolean;
  permite_credito_presumido: boolean;
  sujeito_monofasia: boolean;
  isento_ou_imune: boolean;
  exige_classificacao_tributaria: boolean;
  vigencia_inicio: string;
  vigencia_fim: string | null;
  ativo: boolean;
  fundamento_legal: string;
  observacoes: string;
  atualizado_em?: string;
  atualizado_por_nome?: string;
}

export interface CatalogoClassificacaoTributariaDTO {
  id: number;
  cst: number;
  cst_codigo?: string;
  cst_descricao?: string;
  codigo: string;
  descricao: string;
  percentual_reducao_cbs: string | null;
  percentual_reducao_ibs: string | null;
  permite_diferimento: boolean;
  permite_credito_presumido: boolean;
  permite_aproveitamento_credito: boolean;
  exige_imposto_seletivo: boolean;
  exige_motivo_desoneracao: boolean;
  vigencia_inicio: string;
  vigencia_fim: string | null;
  ativo: boolean;
  fundamento_legal: string;
  observacoes: string;
  atualizado_em?: string;
  atualizado_por_nome?: string;
}

export type FaseTransicaoReforma =
  | 'TESTE'
  | 'TRANSICAO_FEDERAL'
  | 'TRANSICAO_GRADUAL'
  | 'REGIME_PLENO'
  | 'PERSONALIZADA';

export interface CalendarioTransicaoReformaDTO {
  id: number;
  empresa: number | null;
  nome: string;
  fase: FaseTransicaoReforma;
  vigencia_inicio: string;
  vigencia_fim: string | null;
  fator_pis_cofins: string | null;
  fator_icms: string | null;
  fator_iss: string | null;
  fator_ipi: string | null;
  fator_cbs: string | null;
  fator_ibs_uf: string | null;
  fator_ibs_municipal: string | null;
  cbs_ativa: boolean;
  ibs_ativo: boolean;
  is_ativo: boolean;
  compensavel_com_tributos_atuais: boolean;
  parametros_extras_json?: Record<string, unknown>;
  ativo: boolean;
  fundamento_legal: string;
  observacoes: string;
  atualizado_em?: string;
  atualizado_por_nome?: string;
}

export type TributoIbsCbs = 'CBS' | 'IBS_UF' | 'IBS_MUNICIPAL';

export interface AliquotaIbsCbsVigenciaDTO {
  id: number;
  tributo: TributoIbsCbs;
  esfera: 'FEDERAL' | 'ESTADUAL' | 'MUNICIPAL';
  uf: string;
  codigo_municipio_ibge: string;
  nome_localidade: string;
  aliquota: string;
  vigencia_inicio: string;
  vigencia_fim: string | null;
  ativo: boolean;
  fundamento_legal: string;
  observacoes: string;
  atualizado_em?: string;
  atualizado_por_nome?: string;
}

export type TipoEscopoReforma = 'GERAL' | 'NCM' | 'NCM_PREFIXO' | 'PRODUTO';
export type ModalidadeCalculoIS = 'AD_VALOREM' | 'ESPECIFICA' | 'MISTA';

export interface AliquotaImpostoSeletivoVigenciaDTO {
  id: number;
  descricao: string;
  tipo_escopo: TipoEscopoReforma;
  ncm: string;
  produto: number | null;
  modalidade_calculo: ModalidadeCalculoIS;
  aliquota_ad_valorem: string | null;
  valor_especifico_unidade: string | null;
  unidade_tributavel: string;
  vigencia_inicio: string;
  vigencia_fim: string | null;
  ativo: boolean;
  fundamento_legal: string;
  observacoes: string;
  atualizado_em?: string;
  atualizado_por_nome?: string;
}

export interface RegraReformaTributariaDTO {
  id: number;
  nome: string;
  codigo: string;
  empresa: number | null;
  direcao: 'SAIDA' | 'ENTRADA' | 'AMBAS';
  regra_saida: number | null;
  regra_entrada: number | null;
  tipo_escopo: TipoEscopoReforma;
  ncm: string;
  produto: number | null;
  uf_origem: string;
  uf_destino: string;
  codigo_municipio_destino_ibge: string;
  regime_tributario: string;
  tipo_operacao: string;
  cst: number;
  cst_codigo?: string;
  classificacao_tributaria: number | null;
  classificacao_codigo?: string;
  aliquota_is: number | null;
  aliquota_cbs_override: string | null;
  aliquota_ibs_uf_override: string | null;
  aliquota_ibs_municipal_override: string | null;
  reducao_cbs_override: string | null;
  reducao_ibs_override: string | null;
  diferimento_cbs: string | null;
  diferimento_ibs: string | null;
  credito_presumido_cbs: string | null;
  credito_presumido_ibs: string | null;
  modo_base_ibs_cbs: string;
  deduzir_icms_base: boolean;
  deduzir_pis_base: boolean;
  deduzir_cofins_base: boolean;
  deduzir_ipi_base: boolean;
  deduzir_iss_base: boolean;
  fonte_regra_base: string;
  prioridade: number;
  vigencia_inicio: string;
  vigencia_fim: string | null;
  ativo: boolean;
  fundamento_legal: string;
  observacoes: string;
  atualizado_em?: string;
  atualizado_por_nome?: string;
}

export interface SimulacaoDualTaxItemInput {
  referencia?: string;
  produto_id?: number | null;
  ncm?: string;
  quantidade?: string | number;
  valor_unitario?: string | number | null;
  valor_produtos?: string | number | null;
  valor_frete?: string | number;
  valor_seguro?: string | number;
  valor_outras_despesas?: string | number;
  valor_desconto?: string | number;
  valor_iss?: string | number;
}

export interface SimulacaoDualTaxRequest {
  data_operacao?: string;
  datas_comparacao?: string[];
  anos_comparacao?: number[];
  direcao: 'SAIDA' | 'ENTRADA';
  empresa_id?: number | null;
  cenario_id?: number | null;
  regime_emitente?: string;
  regime_destinatario?: string;
  uf_origem?: string;
  uf_destino?: string;
  municipio_destino_ibge?: string;
  destinatario_contribuinte?: string;
  consumidor_final?: boolean | null;
  tipo_operacao?: string;
  fornecedor_id?: number | null;
  cfop_origem?: string;
  itens: SimulacaoDualTaxItemInput[];
}

export interface MemoriaTributoItem {
  tributo: string;
  bloco: 'ATUAL' | 'REFORMA';
  aplicavel: boolean;
  motivo_nao_aplicacao: string;
  cst: string;
  classificacao_tributaria: string;
  base_bruta: string;
  deducoes_exclusoes: Array<{ tributo_ou_item: string; valor: string }>;
  total_deducoes: string;
  base_calculo: string;
  aliquota_nominal: string;
  fator_transicao_percentual: string;
  reducao_percentual: string;
  aliquota_efetiva: string;
  valor_bruto_tributo: string;
  diferimento_percentual: string;
  valor_diferido: string;
  credito_presumido_percentual: string;
  valor_credito_presumido: string;
  valor_tributo: string;
  valor_credito_destinatario_estimado: string;
  valor_especifico_unidade: string | null;
  unidade_tributavel: string;
  compensavel_com_tributos_atuais: boolean;
  referencia_origem: string;
  fundamento_legal: string;
  vigencia_inicio: string | null;
  vigencia_fim: string | null;
}

export interface TraceEntradaDescartada {
  id: number | null;
  nome?: string;
  descricao?: string;
  motivo: string;
  vigencia_inicio?: string | null;
  vigencia_fim?: string | null;
  score?: number;
  prioridade?: number;
}

export interface TraceBlocoDecisao {
  total_avaliadas?: number;
  total_avaliados?: number;
  vencedor?: Record<string, unknown> | null;
  vencedora?: {
    id: number | null;
    origem?: string;
    nome?: string;
    descricao?: string;
    cst?: string;
    classificacao_tributaria?: string;
    cfop?: string;
    score?: number;
    prioridade?: number;
    motivos_match?: string[];
    fundamento_legal?: string;
    vigencia_inicio?: string | null;
    vigencia_fim?: string | null;
  } | null;
  descartadas?: TraceEntradaDescartada[];
  descartados?: TraceEntradaDescartada[];
}

export interface ItemDualTaxResultado {
  indice: number;
  referencia: string;
  produto_id: number | null;
  ncm: string;
  quantidade: string;
  base_operacao: string;
  origem_reforma: string;
  trace_decisao: {
    regra_tradicional: TraceBlocoDecisao;
    regra_reforma: TraceBlocoDecisao;
    aliquota_is: TraceBlocoDecisao;
    aliquotas_referencia_ibs_cbs: {
      cbs_id: number | null;
      ibs_uf_id: number | null;
      ibs_municipal_id: number | null;
    };
  };
  memoria_calculo: MemoriaTributoItem[];
  totais_item: {
    total_tributos_atuais: string;
    total_tributos_reforma_bruto: string;
    total_reforma_compensavel: string;
    total_tributos_reforma_efetivo: string;
    carga_tributaria_efetiva: string;
    carga_percentual: string;
    total_credito_destinatario_estimado: string;
  };
}

export interface ResultadoDualTaxData {
  data_operacao: string;
  contexto: Record<string, unknown>;
  alertas: string[];
  trace_global: {
    calendario_transicao: TraceBlocoDecisao;
    cenario_tradicional: TraceBlocoDecisao;
    aliquota_icms_uf_destino: {
      id: number;
      uf: string;
      aliquota_interna: string;
      aliquota_interestadual: string;
      aliquota_fcp: string | null;
      usa_base_dupla: boolean;
      vigencia_inicio: string | null;
      vigencia_fim: string | null;
    } | null;
  };
  itens: ItemDualTaxResultado[];
  totais_operacao: {
    base_operacao_total: string;
    total_tributos_atuais: string;
    total_tributos_reforma_bruto: string;
    total_reforma_compensavel: string;
    total_tributos_reforma_efetivo: string;
    carga_tributaria_efetiva: string;
    carga_percentual: string;
    total_credito_destinatario_estimado: string;
    por_tributo: Record<string, string>;
  };
}

export interface ComparativoAnoResumo {
  data_operacao: string;
  ano: number;
  calendario_nome: string;
  calendario_fase: string;
  total_tributos_atuais: string;
  total_tributos_reforma_bruto: string;
  total_reforma_compensavel: string;
  total_tributos_reforma_efetivo: string;
  carga_tributaria_efetiva: string;
  carga_percentual: string;
  total_credito_destinatario_estimado: string;
  delta_carga_vs_primeira_data: string;
  delta_percentual_vs_primeira_data: string;
  por_tributo: Record<string, string>;
}

export interface SimulacaoDualTaxResponse {
  modo: 'DATA_UNICA' | 'COMPARATIVO_MULTI_ANO';
  datas_simuladas: string[];
  comparativo_resumo: ComparativoAnoResumo[];
  resultados_por_data: ResultadoDualTaxData[];
}

export interface ReformaEntradaItemAvaliacao {
  data_referencia: string;
  regime_destinatario: string;
  presente_ibscbs: boolean;
  presente_is: boolean;
  ibscbs_xml?: {
    presente?: boolean;
    cst?: string | null;
    cclass_trib?: string | null;
    base?: number;
    cbs_valor?: number;
    ibs_uf_valor?: number;
    ibs_mun_valor?: number;
    ibs_valor?: number;
  };
  is_xml?: {
    presente?: boolean;
    cst_is?: string | null;
    valor_is?: number;
  };
  calendario_transicao_fase?: string;
  regra_reforma_origem?: string;
  credito_estimado: {
    cbs: string;
    ibs: string;
    total: string;
    imposto_seletivo_xml: string;
    motivo: string;
  };
  divergencias_reforma: Array<{ campo: string; mensagem: string }>;
  alertas: string[];
}

export function classificarStatusVigencia(
  vigenciaInicio: string | null | undefined,
  vigenciaFim: string | null | undefined,
  dataReferenciaIso?: string,
): StatusVigencia {
  if (!vigenciaInicio && !vigenciaFim) return 'BASE_SEM_DATA';
  const ref = (dataReferenciaIso || new Date().toISOString().slice(0, 10)).slice(0, 10);
  if (vigenciaInicio && ref < vigenciaInicio.slice(0, 10)) return 'FUTURA';
  if (vigenciaFim && ref > vigenciaFim.slice(0, 10)) return 'EXPIRADA';
  return 'ATIVA';
}

export function faixasSobrepoem(
  inicioA: string | null | undefined,
  fimA: string | null | undefined,
  inicioB: string | null | undefined,
  fimB: string | null | undefined,
): boolean {
  if (inicioA && fimB && inicioA > fimB) return false;
  if (inicioB && fimA && inicioB > fimA) return false;
  return true;
}

export function detectarSobreposicoesVigencia<
  T extends { id: number; ativo: boolean; vigencia_inicio: string | null; vigencia_fim: string | null },
>(registros: T[], chaveFn: (r: T) => string): Set<number> {
  const conflitos = new Set<number>();
  const grupos = new Map<string, T[]>();
  for (const r of registros) {
    if (!r.ativo || (!r.vigencia_inicio && !r.vigencia_fim)) continue;
    const chave = chaveFn(r);
    const lista = grupos.get(chave) ?? [];
    lista.push(r);
    grupos.set(chave, lista);
  }
  for (const lista of grupos.values()) {
    for (let i = 0; i < lista.length; i += 1) {
      for (let j = i + 1; j < lista.length; j += 1) {
        if (
          faixasSobrepoem(
            lista[i].vigencia_inicio,
            lista[i].vigencia_fim,
            lista[j].vigencia_inicio,
            lista[j].vigencia_fim,
          )
        ) {
          conflitos.add(lista[i].id);
          conflitos.add(lista[j].id);
        }
      }
    }
  }
  return conflitos;
}

export const reforma2027Service = {
  simular: async (payload: SimulacaoDualTaxRequest): Promise<SimulacaoDualTaxResponse> =>
    (await api.post<SimulacaoDualTaxResponse>('regras-fiscais/simular/', payload)).data,

  // Catálogo CST IBS/CBS
  listarCsts: async (params?: { codigo?: string; vigente_em?: string; ativo?: string; search?: string }) =>
    unwrapList((await api.get<PaginatedOrList<CatalogoCstIbsCbsDTO>>('reforma-cst-ibs-cbs/', { params })).data),
  criarCst: async (data: Partial<CatalogoCstIbsCbsDTO>) =>
    (await api.post<CatalogoCstIbsCbsDTO>('reforma-cst-ibs-cbs/', data)).data,
  atualizarCst: async (id: number, data: Partial<CatalogoCstIbsCbsDTO>) =>
    (await api.patch<CatalogoCstIbsCbsDTO>(`reforma-cst-ibs-cbs/${id}/`, data)).data,

  // Catálogo cClassTrib
  listarClassificacoes: async (params?: {
    codigo?: string;
    cst_id?: number;
    vigente_em?: string;
    ativo?: string;
    search?: string;
  }) =>
    unwrapList(
      (
        await api.get<PaginatedOrList<CatalogoClassificacaoTributariaDTO>>(
          'reforma-classificacoes-tributarias/',
          { params },
        )
      ).data,
    ),
  criarClassificacao: async (data: Partial<CatalogoClassificacaoTributariaDTO>) =>
    (await api.post<CatalogoClassificacaoTributariaDTO>('reforma-classificacoes-tributarias/', data)).data,

  // Calendário de Transição
  listarCalendarios: async (params?: { empresa_id?: number; fase?: string; vigente_em?: string; ativo?: string }) =>
    unwrapList(
      (await api.get<PaginatedOrList<CalendarioTransicaoReformaDTO>>('reforma-calendario-transicao/', { params }))
        .data,
    ),
  criarCalendario: async (data: Partial<CalendarioTransicaoReformaDTO>) =>
    (await api.post<CalendarioTransicaoReformaDTO>('reforma-calendario-transicao/', data)).data,

  // Alíquotas IBS/CBS
  listarAliquotasIbsCbs: async (params?: {
    tributo?: string;
    uf?: string;
    codigo_municipio_ibge?: string;
    vigente_em?: string;
    ativo?: string;
  }) =>
    unwrapList(
      (await api.get<PaginatedOrList<AliquotaIbsCbsVigenciaDTO>>('reforma-aliquotas-ibs-cbs/', { params })).data,
    ),
  criarAliquotaIbsCbs: async (data: Partial<AliquotaIbsCbsVigenciaDTO>) =>
    (await api.post<AliquotaIbsCbsVigenciaDTO>('reforma-aliquotas-ibs-cbs/', data)).data,

  // Alíquotas Imposto Seletivo (IS)
  listarAliquotasIS: async (params?: { tipo_escopo?: string; ncm?: string; vigente_em?: string; ativo?: string }) =>
    unwrapList(
      (await api.get<PaginatedOrList<AliquotaImpostoSeletivoVigenciaDTO>>('reforma-aliquotas-is/', { params })).data,
    ),
  criarAliquotaIS: async (data: Partial<AliquotaImpostoSeletivoVigenciaDTO>) =>
    (await api.post<AliquotaImpostoSeletivoVigenciaDTO>('reforma-aliquotas-is/', data)).data,

  // Alíquotas ICMS por UF com Vigência
  listarAliquotasIcmsUf: async (params?: { uf?: string; vigente_em?: string; ativo?: string }) =>
    unwrapList((await api.get<PaginatedOrList<AliquotaIcmsUFDTO>>('aliquotas-icms-uf/', { params })).data),
  criarAliquotaIcmsUf: async (data: Partial<AliquotaIcmsUFDTO>) =>
    (await api.post<AliquotaIcmsUFDTO>('aliquotas-icms-uf/', data)).data,

  // Regras Estruturadas da Reforma
  listarRegrasReforma: async (params?: {
    direcao?: string;
    ncm?: string;
    vigente_em?: string;
    ativo?: string;
    regra_saida_id?: number;
    regra_entrada_id?: number;
  }) =>
    unwrapList((await api.get<PaginatedOrList<RegraReformaTributariaDTO>>('reforma-regras/', { params })).data),
  criarRegraReforma: async (data: Partial<RegraReformaTributariaDTO>) =>
    (await api.post<RegraReformaTributariaDTO>('reforma-regras/', data)).data,
  atualizarRegraReforma: async (id: number, data: Partial<RegraReformaTributariaDTO>) =>
    (await api.patch<RegraReformaTributariaDTO>(`reforma-regras/${id}/`, data)).data,
  excluirRegraReforma: async (id: number) => {
    await api.delete(`reforma-regras/${id}/`);
  },
};
