import {
  boolTriFromApi,
  boolTriToApi,
  consumidorFinalFromApi,
  consumidorFinalToApi,
  decFieldToForm,
  reformaFromApi,
  reformaToApi,
  toApiDecimal,
  type ReformaTributariaForm,
} from '@/lib/regrasFiscaisSaidaHelpers';
import {
  recomendacoesFromApi,
  recomendacoesToApi,
  type RecomendacoesNfeForm,
} from '@/lib/recomendacoesNfeSaida';
import { emptyFormRegraFiscalSaida } from '@/lib/regraFiscalSaidaForm';
import type { CenarioFiscalSaidaEscopo, RegraFiscalSaida } from '@/types';

/**
 * Forma tipada sem colapso de interseção para edição de `RegraFiscalSaida` em páginas dedicadas.
 * (Mantém compatibilidade em runtime com `FormRegraFiscalSaida` / `EditorRegraFiscalSaidaForm`.)
 */
export type FormRegraFiscalSaidaView = Omit<
  RegraFiscalSaida,
  | 'id'
  | 'criado_em'
  | 'atualizado_em'
  | 'label_configuracao'
  | 'status_configuracao'
  | 'resumo_impostos'
  | 'icms_st_aplicavel'
  | 'difal_aplicavel'
  | 'fcp_aplicavel'
  | 'reforma_tributaria'
  | 'recomendacoes_nfe'
  | 'vigencia_inicio'
  | 'vigencia_fim'
> & {
  vigencia_inicio: string;
  vigencia_fim: string;
  icms_st_aplicavel: '' | 'sim' | 'nao';
  difal_aplicavel: '' | 'sim' | 'nao';
  fcp_aplicavel: '' | 'sim' | 'nao';
  consumidor_final_tri: '' | 'sim' | 'nao';
  reforma_tributaria: ReformaTributariaForm;
  recomendacoes_nfe: RecomendacoesNfeForm;
};

export function labelEscopoSaidaUi(
  e: Pick<CenarioFiscalSaidaEscopo, 'tipo_escopo' | 'ncm' | 'produto_id' | 'label'>,
): string {
  if (e.label) return e.label;
  if (e.tipo_escopo === 'GERAL') return 'Regra geral';
  if (e.tipo_escopo === 'PRODUTO') return `Produto ${e.produto_id ?? '—'}`;
  if (e.tipo_escopo === 'NCM_PREFIXO') return `NCM ${e.ncm} (prefixo)`;
  return `NCM ${e.ncm || '—'}`;
}

export function criarFormSaidaVazio(): FormRegraFiscalSaidaView {
  return {
    ...(emptyFormRegraFiscalSaida as unknown as FormRegraFiscalSaidaView),
    vigencia_inicio: '',
    vigencia_fim: '',
  };
}

export function criarFormSaidaPorEscopo(
  escopoId: number,
  cenarioId: number,
): FormRegraFiscalSaidaView {
  return {
    ...criarFormSaidaVazio(),
    escopo_id: escopoId,
    cenario_id: cenarioId,
    descricao_cenario: '',
  };
}

export function mapearRegraSaidaParaForm(regra: RegraFiscalSaida): FormRegraFiscalSaidaView {
  return {
    ...regra,
    descricao_cenario: '',
    vigencia_inicio: (regra.vigencia_inicio || '').slice(0, 10),
    vigencia_fim: (regra.vigencia_fim || '').slice(0, 10),
    aliquota_icms: decFieldToForm(regra.aliquota_icms),
    reducao_bc_icms: decFieldToForm(regra.reducao_bc_icms),
    aliquota_icms_st: decFieldToForm(regra.aliquota_icms_st),
    mva_st: decFieldToForm(regra.mva_st),
    reducao_bc_st: decFieldToForm(regra.reducao_bc_st),
    aliquota_icms_interestadual: decFieldToForm(regra.aliquota_icms_interestadual),
    aliquota_icms_interna_destino: decFieldToForm(regra.aliquota_icms_interna_destino),
    aliquota_ipi: decFieldToForm(regra.aliquota_ipi),
    valor_ipi_unidade: decFieldToForm(regra.valor_ipi_unidade),
    aliquota_pis: decFieldToForm(regra.aliquota_pis),
    reducao_base_pis: decFieldToForm(regra.reducao_base_pis),
    valor_minimo_pis_unidade: decFieldToForm(regra.valor_minimo_pis_unidade),
    aliquota_pis_st: decFieldToForm(regra.aliquota_pis_st),
    aliquota_cofins: decFieldToForm(regra.aliquota_cofins),
    reducao_base_cofins: decFieldToForm(regra.reducao_base_cofins),
    valor_minimo_cofins_unidade: decFieldToForm(regra.valor_minimo_cofins_unidade),
    aliquota_cofins_st: decFieldToForm(regra.aliquota_cofins_st),
    aliquota_fcp: decFieldToForm(regra.aliquota_fcp),
    aliquota_fcp_st: decFieldToForm(regra.aliquota_fcp_st),
    reducao_bc_fcp: decFieldToForm(regra.reducao_bc_fcp),
    valor_fcp_unidade: decFieldToForm(regra.valor_fcp_unidade),
    icms_st_aplicavel: boolTriFromApi(regra.icms_st_aplicavel),
    difal_aplicavel: boolTriFromApi(regra.difal_aplicavel),
    fcp_aplicavel: boolTriFromApi(regra.fcp_aplicavel),
    consumidor_final_tri: consumidorFinalFromApi(regra.consumidor_final),
    reforma_tributaria: reformaFromApi(regra.reforma_tributaria),
    recomendacoes_nfe: recomendacoesFromApi(
      regra.recomendacoes_nfe as Record<string, unknown> | null,
    ),
  };
}

export function normalizarFormSaidaParaApi(
  form: FormRegraFiscalSaidaView,
  ctx: { escopoId?: number | null; cenarioId?: number | null },
): Partial<RegraFiscalSaida> {
  return {
    ...form,
    escopo_id: ctx.escopoId ?? form.escopo_id,
    cenario_id: ctx.cenarioId ?? form.cenario_id,
    nome: (form.nome || '').trim() || 'Configuração',
    descricao_cenario: '',
    vigencia_inicio: form.vigencia_inicio.trim() || null,
    vigencia_fim: form.vigencia_fim.trim() || null,
    consumidor_final: consumidorFinalToApi(form.consumidor_final_tri),
    aliquota_icms: toApiDecimal(form.aliquota_icms),
    reducao_bc_icms: toApiDecimal(form.reducao_bc_icms),
    aliquota_icms_st: toApiDecimal(form.aliquota_icms_st),
    mva_st: toApiDecimal(form.mva_st),
    reducao_bc_st: toApiDecimal(form.reducao_bc_st),
    aliquota_ipi: toApiDecimal(form.aliquota_ipi),
    valor_ipi_unidade: toApiDecimal(form.valor_ipi_unidade),
    aliquota_pis: toApiDecimal(form.aliquota_pis),
    reducao_base_pis: toApiDecimal(form.reducao_base_pis),
    valor_minimo_pis_unidade: toApiDecimal(form.valor_minimo_pis_unidade),
    aliquota_pis_st: toApiDecimal(form.aliquota_pis_st),
    aliquota_cofins: toApiDecimal(form.aliquota_cofins),
    reducao_base_cofins: toApiDecimal(form.reducao_base_cofins),
    valor_minimo_cofins_unidade: toApiDecimal(form.valor_minimo_cofins_unidade),
    aliquota_cofins_st: toApiDecimal(form.aliquota_cofins_st),
    icms_st_aplicavel: boolTriToApi(form.icms_st_aplicavel),
    difal_aplicavel: boolTriToApi(form.difal_aplicavel),
    aliquota_icms_interestadual: toApiDecimal(form.aliquota_icms_interestadual),
    aliquota_icms_interna_destino: toApiDecimal(form.aliquota_icms_interna_destino),
    fcp_aplicavel: boolTriToApi(form.fcp_aplicavel),
    aliquota_fcp: toApiDecimal(form.aliquota_fcp),
    aliquota_fcp_st: toApiDecimal(form.aliquota_fcp_st),
    reducao_bc_fcp: toApiDecimal(form.reducao_bc_fcp),
    valor_fcp_unidade: toApiDecimal(form.valor_fcp_unidade),
    reforma_tributaria: reformaToApi(form.reforma_tributaria),
    recomendacoes_nfe: recomendacoesToApi(form.recomendacoes_nfe),
  };
}

export function buildSimuladorSaidaUrl(params: {
  uf_origem?: string;
  uf_destino?: string;
  ncm?: string;
}): string {
  const qs = new URLSearchParams({ direcao: 'SAIDA' });
  if (params.uf_origem?.trim()) qs.set('uf_origem', params.uf_origem.trim().toUpperCase());
  if (params.uf_destino?.trim()) qs.set('uf_destino', params.uf_destino.trim().toUpperCase());
  const ncmLimpo = (params.ncm || '').replace(/\D/g, '');
  if (ncmLimpo) qs.set('ncm', ncmLimpo);
  return `/regras-fiscais/simulador?${qs.toString()}`;
}
