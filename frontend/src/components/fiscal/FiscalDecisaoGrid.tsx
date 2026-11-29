import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Lock,
  PenLine,
  RefreshCw,
  Scale,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import { toast } from 'sonner';

import { Modal } from '@/components/Modal';
import { apiErrorMessage } from '@/services/api/config';
import { nfeEntradaConferenciaService } from '@/services/api/nfeEntradaConferencia';
import type {
  DecisaoFiscalItemPayload,
  OrigemSugestaoFiscal,
  RegraConcorrenteDecisaoFiscal,
  SituacaoDecisaoFiscal,
} from '@/types';

type FamiliaTributariaId =
  | 'classificacao'
  | 'icms'
  | 'st_fcp'
  | 'ipi'
  | 'pis'
  | 'cofins';

type CampoDecisaoKey =
  | 'ncm'
  | 'cfop_entrada'
  | 'origem_mercadoria'
  | 'codigo_beneficio'
  | 'motivo_desoneracao'
  | 'cst_icms'
  | 'csosn'
  | 'modalidade_bc_icms'
  | 'base_icms'
  | 'aliquota_icms'
  | 'valor_icms'
  | 'reducao_bc_icms'
  | 'cst_icms_st'
  | 'base_icms_st'
  | 'aliquota_icms_st'
  | 'valor_icms_st'
  | 'mva_st'
  | 'reducao_bc_st'
  | 'aliquota_fcp'
  | 'valor_fcp'
  | 'aliquota_fcp_st'
  | 'valor_fcp_st'
  | 'cst_ipi'
  | 'base_ipi'
  | 'aliquota_ipi'
  | 'valor_ipi'
  | 'cst_pis'
  | 'base_pis'
  | 'aliquota_pis'
  | 'valor_pis'
  | 'reducao_base_pis'
  | 'cst_cofins'
  | 'base_cofins'
  | 'aliquota_cofins'
  | 'valor_cofins'
  | 'reducao_base_cofins';

type LinhaTributoDef = {
  key: CampoDecisaoKey;
  label: string;
  familia: FamiliaTributariaId;
  regraKey?: string;
  regraFallbackKey?: string;
  numerico?: boolean;
  codigo?: boolean;
  placeholder: string;
};

type FamiliaTributariaDef = {
  id: FamiliaTributariaId;
  titulo: string;
  campos: LinhaTributoDef[];
};

const FAMILIAS_TRIBUTARIAS: FamiliaTributariaDef[] = [
  {
    id: 'classificacao',
    titulo: 'Classificação',
    campos: [
      { key: 'ncm', label: 'NCM', familia: 'classificacao', codigo: true, placeholder: '8 dígitos' },
      { key: 'cfop_entrada', label: 'CFOP Entrada', familia: 'classificacao', regraKey: 'cfop_entrada', codigo: true, placeholder: 'Ex.: 2102' },
      { key: 'origem_mercadoria', label: 'Origem Merc.', familia: 'classificacao', codigo: true, placeholder: '0–8' },
      { key: 'codigo_beneficio', label: 'Cód. Benefício', familia: 'classificacao', regraKey: 'codigo_beneficio_icms', codigo: true, placeholder: 'cBenef' },
      { key: 'motivo_desoneracao', label: 'Mot. Desoneração', familia: 'classificacao', regraKey: 'motivo_desoneracao_icms', codigo: true, placeholder: 'Código' },
    ],
  },
  {
    id: 'icms',
    titulo: 'ICMS',
    campos: [
      { key: 'cst_icms', label: 'CST ICMS', familia: 'icms', regraKey: 'cst_icms_esperado', codigo: true, placeholder: 'Ex.: 00, 60' },
      { key: 'csosn', label: 'CSOSN', familia: 'icms', regraKey: 'csosn_esperado', codigo: true, placeholder: 'Ex.: 102' },
      { key: 'modalidade_bc_icms', label: 'Mod. BC ICMS', familia: 'icms', regraKey: 'modalidade_bc_icms', codigo: true, placeholder: '0–3' },
      { key: 'base_icms', label: 'Base ICMS (R$)', familia: 'icms', numerico: true, placeholder: '0.00' },
      { key: 'aliquota_icms', label: 'Alíq. ICMS (%)', familia: 'icms', regraKey: 'aliquota_icms', numerico: true, placeholder: 'Ex.: 18' },
      { key: 'valor_icms', label: 'Valor ICMS (R$)', familia: 'icms', numerico: true, placeholder: '0.00' },
      { key: 'reducao_bc_icms', label: 'Red. BC ICMS (%)', familia: 'icms', regraKey: 'reducao_bc_icms', numerico: true, placeholder: '0.00' },
    ],
  },
  {
    id: 'st_fcp',
    titulo: 'ST / FCP',
    campos: [
      { key: 'cst_icms_st', label: 'CST ICMS ST', familia: 'st_fcp', regraKey: 'cst_icms_st_esperado', codigo: true, placeholder: 'Ex.: 10, 60' },
      { key: 'base_icms_st', label: 'Base ICMS ST (R$)', familia: 'st_fcp', numerico: true, placeholder: '0.00' },
      { key: 'aliquota_icms_st', label: 'Alíq. ICMS ST (%)', familia: 'st_fcp', regraKey: 'aliquota_icms_st', numerico: true, placeholder: '0.00' },
      { key: 'valor_icms_st', label: 'Valor ICMS ST (R$)', familia: 'st_fcp', numerico: true, placeholder: '0.00' },
      { key: 'mva_st', label: 'MVA ST (%)', familia: 'st_fcp', regraKey: 'mva_st', numerico: true, placeholder: '0.00' },
      { key: 'reducao_bc_st', label: 'Red. BC ST (%)', familia: 'st_fcp', regraKey: 'reducao_bc_st', numerico: true, placeholder: '0.00' },
      { key: 'aliquota_fcp', label: 'Alíq. FCP (%)', familia: 'st_fcp', regraKey: 'aliquota_fcp', numerico: true, placeholder: '0.00' },
      { key: 'valor_fcp', label: 'Valor FCP (R$)', familia: 'st_fcp', numerico: true, placeholder: '0.00' },
      { key: 'aliquota_fcp_st', label: 'Alíq. FCP ST (%)', familia: 'st_fcp', regraKey: 'aliquota_fcp_st', numerico: true, placeholder: '0.00' },
      { key: 'valor_fcp_st', label: 'Valor FCP ST (R$)', familia: 'st_fcp', numerico: true, placeholder: '0.00' },
    ],
  },
  {
    id: 'ipi',
    titulo: 'IPI',
    campos: [
      { key: 'cst_ipi', label: 'CST IPI', familia: 'ipi', regraKey: 'cst_ipi_esperado', codigo: true, placeholder: 'Ex.: 00, 49' },
      { key: 'base_ipi', label: 'Base IPI (R$)', familia: 'ipi', numerico: true, placeholder: '0.00' },
      { key: 'aliquota_ipi', label: 'Alíq. IPI (%)', familia: 'ipi', regraKey: 'aliquota_ipi', numerico: true, placeholder: 'Ex.: 5' },
      { key: 'valor_ipi', label: 'Valor IPI (R$)', familia: 'ipi', numerico: true, placeholder: '0.00' },
    ],
  },
  {
    id: 'pis',
    titulo: 'PIS',
    campos: [
      { key: 'cst_pis', label: 'CST PIS', familia: 'pis', regraKey: 'cst_pis_esperado', codigo: true, placeholder: 'Ex.: 50, 70' },
      { key: 'base_pis', label: 'Base PIS (R$)', familia: 'pis', numerico: true, placeholder: '0.00' },
      { key: 'aliquota_pis', label: 'Alíq. PIS (%)', familia: 'pis', regraKey: 'aliquota_pis', numerico: true, placeholder: 'Ex.: 1.65' },
      { key: 'valor_pis', label: 'Valor PIS (R$)', familia: 'pis', numerico: true, placeholder: '0.00' },
      { key: 'reducao_base_pis', label: 'Red. Base PIS (%)', familia: 'pis', regraKey: 'reducao_base_pis', numerico: true, placeholder: '0.00' },
    ],
  },
  {
    id: 'cofins',
    titulo: 'COFINS',
    campos: [
      { key: 'cst_cofins', label: 'CST COFINS', familia: 'cofins', regraKey: 'cst_cofins_esperado', codigo: true, placeholder: 'Ex.: 50, 70' },
      { key: 'base_cofins', label: 'Base COFINS (R$)', familia: 'cofins', numerico: true, placeholder: '0.00' },
      { key: 'aliquota_cofins', label: 'Alíq. COFINS (%)', familia: 'cofins', regraKey: 'aliquota_cofins', numerico: true, placeholder: 'Ex.: 7.60' },
      { key: 'valor_cofins', label: 'Valor COFINS (R$)', familia: 'cofins', numerico: true, placeholder: '0.00' },
      { key: 'reducao_base_cofins', label: 'Red. Base COFINS (%)', familia: 'cofins', regraKey: 'reducao_base_cofins', numerico: true, placeholder: '0.00' },
    ],
  },
];

const TODAS_LINHAS_TRIBUTO: LinhaTributoDef[] = FAMILIAS_TRIBUTARIAS.flatMap((f) => f.campos);

const MOTIVO_LABELS: Record<string, string> = {
  EMPRESA_NAO_IDENTIFICADA: 'Empresa não identificada',
  ERRO_CONFIGURACAO_EMPRESA_NAO_IDENTIFICADA: 'Empresa não identificada',
  EMPRESA_DIVERGENTE: 'Empresa divergente',
  CENARIO_ATIVO_INEXISTENTE: 'Sem cenário fiscal ativo',
  MULTIPLOS_CENARIOS_ATIVOS: 'Múltiplos cenários ativos',
  UF_NAO_IDENTIFICADA: 'Falta UF',
  TIPO_OPERACAO_NAO_IDENTIFICADO: 'Tipo de operação não identificado',
  PRODUTO_NAO_VINCULADO: 'Produto não vinculado',
  XML_INVALIDO: 'XML inválido',
  CFOP_OU_NCM_XML_AUSENTE: 'CFOP/NCM ausente no XML',
  CFOP_OU_NCM_XML_INVALIDO: 'CFOP/NCM inválido no XML',
  REGRA_NAO_ENCONTRADA: 'Sem regra configurada',
  REGRAS_EMPATADAS_COM_VALORES_DIFERENTES: 'Regras Conflitantes',
};

function asRecord(val: unknown): Record<string, unknown> | null {
  return val && typeof val === 'object' && !Array.isArray(val) ? (val as Record<string, unknown>) : null;
}

function firstNestedDict(parent: unknown): Record<string, unknown> | null {
  const rec = asRecord(parent);
  if (!rec) return null;
  for (const val of Object.values(rec)) {
    const sub = asRecord(val);
    if (sub) return sub;
  }
  return rec;
}

function strVal(val: unknown): string {
  if (val === null || val === undefined) return '';
  return String(val).trim();
}

function normCompare(val: string, numerico?: boolean): string {
  const s = val.trim();
  if (!s) return '';
  if (numerico) {
    const num = Number(s.replace(',', '.'));
    if (!Number.isNaN(num)) return String(num);
  }
  return s;
}

function extrairFatosXml(payload: DecisaoFiscalItemPayload | null): Record<CampoDecisaoKey, string> {
  const prod = asRecord(payload?.fato_xml?.produto);
  const imp = asRecord(payload?.fato_xml?.imposto);
  const icms = firstNestedDict(imp?.ICMS);
  const ipiNode = asRecord(imp?.IPI);
  const ipi = asRecord(ipiNode?.IPITrib) ?? asRecord(ipiNode?.IPINT) ?? firstNestedDict(ipiNode);
  const pis = firstNestedDict(imp?.PIS);
  const cofins = firstNestedDict(imp?.COFINS);

  const cstIcms = strVal(icms?.CST);
  const temStXml = Boolean(strVal(icms?.vBCST) || strVal(icms?.vICMSST) || strVal(icms?.pICMSST));

  return {
    ncm: strVal(prod?.NCM),
    cfop_entrada: strVal(prod?.CFOP),
    origem_mercadoria: strVal(icms?.orig),
    codigo_beneficio: strVal(prod?.cBenef),
    motivo_desoneracao: strVal(icms?.motDesICMS),
    cst_icms: cstIcms,
    csosn: strVal(icms?.CSOSN),
    modalidade_bc_icms: strVal(icms?.modBC),
    base_icms: strVal(icms?.vBC),
    aliquota_icms: strVal(icms?.pICMS),
    valor_icms: strVal(icms?.vICMS),
    reducao_bc_icms: strVal(icms?.pRedBC),
    cst_icms_st: temStXml ? cstIcms : '',
    base_icms_st: strVal(icms?.vBCST),
    aliquota_icms_st: strVal(icms?.pICMSST),
    valor_icms_st: strVal(icms?.vICMSST),
    mva_st: strVal(icms?.pMVAST),
    reducao_bc_st: strVal(icms?.pRedBCST),
    aliquota_fcp: strVal(icms?.pFCP),
    valor_fcp: strVal(icms?.vFCP),
    aliquota_fcp_st: strVal(icms?.pFCPST),
    valor_fcp_st: strVal(icms?.vFCPST),
    cst_ipi: strVal(ipi?.CST),
    base_ipi: strVal(ipi?.vBC),
    aliquota_ipi: strVal(ipi?.pIPI),
    valor_ipi: strVal(ipi?.vIPI),
    cst_pis: strVal(pis?.CST),
    base_pis: strVal(pis?.vBC),
    aliquota_pis: strVal(pis?.pPIS),
    valor_pis: strVal(pis?.vPIS),
    reducao_base_pis: '',
    cst_cofins: strVal(cofins?.CST),
    base_cofins: strVal(cofins?.vBC),
    aliquota_cofins: strVal(cofins?.pCOFINS),
    valor_cofins: strVal(cofins?.vCOFINS),
    reducao_base_cofins: '',
  };
}

function extrairValoresSugestao(
  valores: Record<string, unknown> | null | undefined,
): Record<CampoDecisaoKey, string> {
  const out = {} as Record<CampoDecisaoKey, string>;
  for (const linha of TODAS_LINHAS_TRIBUTO) {
    const principal = linha.regraKey ? strVal(valores?.[linha.regraKey]) : '';
    const fallback = linha.regraFallbackKey ? strVal(valores?.[linha.regraFallbackKey]) : '';
    out[linha.key] = principal || fallback;
  }
  return out;
}

function extrairValoresDecisao(
  decisao: DecisaoFiscalItemPayload['decisao_humana'],
  sugestaoValores: Record<CampoDecisaoKey, string>,
  fatosXml: Record<CampoDecisaoKey, string>,
): Record<CampoDecisaoKey, string> {
  const out = {} as Record<CampoDecisaoKey, string>;
  for (const linha of TODAS_LINHAS_TRIBUTO) {
    if (decisao && decisao.valores && Object.prototype.hasOwnProperty.call(decisao.valores, linha.key)) {
      const saved = strVal(decisao.valores[linha.key]);
      out[linha.key] = saved || sugestaoValores[linha.key] || fatosXml[linha.key];
    } else if (sugestaoValores[linha.key]) {
      out[linha.key] = sugestaoValores[linha.key];
    } else {
      out[linha.key] = fatosXml[linha.key];
    }
  }
  return out;
}

export function extrairResumoChaveFiscal(dados: DecisaoFiscalItemPayload | null): {
  ncm: string;
  cfop: string;
  cstIcms: string;
} {
  const fatos = extrairFatosXml(dados);
  const sug = extrairValoresSugestao(dados?.sugestao?.valores);
  const dec = extrairValoresDecisao(dados?.decisao_humana ?? null, sug, fatos);
  return {
    ncm: dec.ncm || fatos.ncm || '—',
    cfop: dec.cfop_entrada || sug.cfop_entrada || fatos.cfop_entrada || '—',
    cstIcms: dec.cst_icms || dec.csosn || sug.cst_icms || sug.csosn || fatos.cst_icms || fatos.csosn || '—',
  };
}

export function resolverSituacaoDecisaoFiscal(
  dados: DecisaoFiscalItemPayload | null,
  estoqueFallback = false,
): SituacaoDecisaoFiscal {
  if (!dados) return estoqueFallback ? 'BLOQUEADO_ESTOQUE' : 'PENDENTE_DECISAO';
  const raw = dados.situacao_atual.situacao;
  // Quando não há regra configurada e o usuário confirmou os próprios valores do XML
  // sem divergir de nenhum campo, exibe CONFIRMADO em vez de AJUSTADO.
  if (raw === 'AJUSTADO' && !dados.sugestao && dados.decisao_humana) {
    const fatosXml = extrairFatosXml(dados);
    const valoresSalvos = dados.decisao_humana.valores || {};
    const divergiuXml = TODAS_LINHAS_TRIBUTO.some((linha) => {
      if (!Object.prototype.hasOwnProperty.call(valoresSalvos, linha.key)) return false;
      return (
        normCompare(strVal(valoresSalvos[linha.key]), linha.numerico) !==
        normCompare(fatosXml[linha.key], linha.numerico)
      );
    });
    if (!divergiuXml) return 'CONFIRMADO';
  }
  return raw;
}

export function labelSituacaoDecisaoFiscal(situacao: SituacaoDecisaoFiscal | string): string {
  switch (situacao) {
    case 'CONFIRMADO':
      return 'CONFIRMADO';
    case 'AJUSTADO':
      return 'AJUSTADO';
    case 'REVISAO_NECESSARIA':
      return 'REVISAO_NECESSARIA';
    case 'BLOQUEADO_ESTOQUE':
      return 'BLOQUEADO_ESTOQUE';
    default:
      return 'PENDENTE_DECISAO';
  }
}

export function tooltipSituacaoDecisaoFiscal(
  situacao: SituacaoDecisaoFiscal | string,
  motivoRevisao = '',
): string {
  switch (situacao) {
    case 'CONFIRMADO':
      return 'Classificação fiscal confirmada';
    case 'AJUSTADO':
      return 'Classificação fiscal ajustada manualmente';
    case 'REVISAO_NECESSARIA':
      return motivoRevisao || 'Revisão fiscal necessária';
    case 'BLOQUEADO_ESTOQUE':
      return 'Estoque já aplicado — edição requer estorno prévio';
    default:
      return 'Pendente de decisão fiscal';
  }
}

export function badgeClassSituacaoDecisaoFiscal(situacao: SituacaoDecisaoFiscal | string): string {
  switch (situacao) {
    case 'CONFIRMADO':
      return 'inline-flex items-center gap-1 rounded px-2 py-0.5 text-[10px] font-semibold border bg-emerald-100 text-emerald-900 border-emerald-300 dark:bg-emerald-950/50 dark:text-emerald-200 dark:border-emerald-800';
    case 'AJUSTADO':
      return 'inline-flex items-center gap-1 rounded px-2 py-0.5 text-[10px] font-semibold border bg-blue-100 text-blue-900 border-blue-300 dark:bg-blue-950/50 dark:text-blue-200 dark:border-blue-800';
    case 'REVISAO_NECESSARIA':
      return 'inline-flex items-center gap-1 rounded px-2 py-0.5 text-[10px] font-semibold border bg-red-100 text-red-900 border-red-300 dark:bg-red-950/50 dark:text-red-200 dark:border-red-800';
    case 'BLOQUEADO_ESTOQUE':
      return 'inline-flex items-center gap-1 rounded px-2 py-0.5 text-[10px] font-semibold border bg-slate-200 text-slate-900 border-slate-400 dark:bg-slate-800 dark:text-slate-200 dark:border-slate-600';
    default:
      return 'inline-flex items-center gap-1 rounded px-2 py-0.5 text-[10px] font-semibold border bg-amber-100 text-amber-900 border-amber-300 dark:bg-amber-950/50 dark:text-amber-200 dark:border-amber-800';
  }
}

function badgeClassOrigemSugestao(origem: OrigemSugestaoFiscal): string {
  if (origem === 'REGRA_ESPECIFICA') {
    return 'inline-flex items-center rounded px-1.5 py-0.5 text-[10px] font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-200 dark:border-emerald-800';
  }
  return 'inline-flex items-center rounded px-1.5 py-0.5 text-[10px] font-semibold bg-slate-100 text-slate-700 border border-slate-300 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-600';
}

function renderBadgeCompactoSituacao(
  situacao: SituacaoDecisaoFiscal,
  motivoRevisao: string,
  recemConfirmado: boolean,
) {
  const tip = tooltipSituacaoDecisaoFiscal(situacao, motivoRevisao);
  const cls = badgeClassSituacaoDecisaoFiscal(situacao);

  if (situacao === 'CONFIRMADO') {
    return (
      <span className={cls} title={tip}>
        <CheckCircle2
          className={`h-3.5 w-3.5 text-emerald-600 dark:text-emerald-300 transition-transform duration-300 ${
            recemConfirmado ? 'scale-125 animate-pulse' : 'scale-100'
          }`}
        />
        <span>CONFIRMADO</span>
      </span>
    );
  }
  if (situacao === 'AJUSTADO') {
    return (
      <span className={cls} title={tip}>
        <PenLine className="h-3 w-3" />
        <span>AJUSTADO</span>
      </span>
    );
  }
  if (situacao === 'REVISAO_NECESSARIA') {
    return (
      <span className={cls} title={tip}>
        <AlertTriangle className="h-3 w-3" />
        <span>REVISAR</span>
      </span>
    );
  }
  if (situacao === 'BLOQUEADO_ESTOQUE') {
    return (
      <span className={cls} title={tip}>
        <Lock className="h-3 w-3" />
        <span>BLOQ.</span>
      </span>
    );
  }
  // PENDENTE_DECISAO compacto: ícone + tooltip preservando cor âmbar
  return (
    <span className={cls} title={tip} aria-label="PENDENTE_DECISAO">
      <Clock className="h-3 w-3" />
    </span>
  );
}

export type FiscalDecisaoGridProps = {
  itemId: number;
  numeroItem?: number | string;
  dados: DecisaoFiscalItemPayload | null;
  carregando?: boolean;
  erro?: string;
  defaultExpanded?: boolean;
  onConfirmado: (payload: DecisaoFiscalItemPayload) => void;
  onRecarregar?: () => void;
  onAbrirHistorico?: () => void;
};

export function FiscalDecisaoGrid({
  itemId,
  numeroItem,
  dados,
  carregando = false,
  erro = '',
  defaultExpanded = false,
  onConfirmado,
  onRecarregar,
  onAbrirHistorico,
}: FiscalDecisaoGridProps) {
  const fatosXml = useMemo(() => extrairFatosXml(dados), [dados]);
  const valoresSugestao = useMemo(
    () => extrairValoresSugestao(dados?.sugestao?.valores),
    [dados?.sugestao?.valores],
  );
  const valoresIniciais = useMemo(
    () => extrairValoresDecisao(dados?.decisao_humana ?? null, valoresSugestao, fatosXml),
    [dados?.decisao_humana, valoresSugestao, fatosXml],
  );

  const [valoresForm, setValoresForm] = useState<Record<CampoDecisaoKey, string>>(valoresIniciais);
  // Em cada nova revisão, o campo de justificativa começa limpo para exigir justificativa explícita.
  const [motivo, setMotivo] = useState<string>('');
  const [salvando, setSalvando] = useState(false);
  const [erroLocal, setErroLocal] = useState('');
  const [modalConflitoAberto, setModalConflitoAberto] = useState(false);
  const [regraSelecionadaId, setRegraSelecionadaId] = useState<number | null>(
    dados?.decisao_humana?.regra_id ?? dados?.sugestao?.regras_equivalentes?.[0] ?? null,
  );
  const [recemConfirmado, setRecemConfirmado] = useState(false);
  const animTimerRef = useRef<number | null>(null);
  const [familiasAbertas, setFamiliasAbertas] = useState<Record<FamiliaTributariaId, boolean>>(() => ({
    classificacao: defaultExpanded,
    icms: defaultExpanded,
    st_fcp: defaultExpanded,
    ipi: defaultExpanded,
    pis: defaultExpanded,
    cofins: defaultExpanded,
  }));

  const todasFamiliasAbertas = useMemo(
    () => FAMILIAS_TRIBUTARIAS.every((f) => familiasAbertas[f.id]),
    [familiasAbertas],
  );

  const toggleTodasFamilias = () => {
    const proximo = !todasFamiliasAbertas;
    setFamiliasAbertas({
      classificacao: proximo,
      icms: proximo,
      st_fcp: proximo,
      ipi: proximo,
      pis: proximo,
      cofins: proximo,
    });
  };

  useEffect(() => {
    return () => {
      if (animTimerRef.current !== null) window.clearTimeout(animTimerRef.current);
    };
  }, []);

  useEffect(() => {
    if (!dados) return;
    setValoresForm(valoresIniciais);
    setMotivo('');
    setRegraSelecionadaId(dados.decisao_humana?.regra_id ?? dados.sugestao?.regras_equivalentes?.[0] ?? null);
    setErroLocal('');
  }, [dados, valoresIniciais]);

  const situacao: SituacaoDecisaoFiscal = resolverSituacaoDecisaoFiscal(dados);
  const possuiDecisaoAnterior = Boolean(dados?.decisao_humana);
  const bloqueadoEstoque = situacao === 'BLOQUEADO_ESTOQUE' || Boolean(dados?.situacao_atual?.estoque_bloqueado);
  const motivoBloqueioRegra = dados?.situacao_atual?.motivo || '';
  const motivoRegraLegivel = MOTIVO_LABELS[motivoBloqueioRegra] || motivoBloqueioRegra || 'Sem sugestão automática';
  const motivoRevisao = dados?.situacao_atual?.motivo_revisao || '';
  const ambiguidade: RegraConcorrenteDecisaoFiscal[] = dados?.ambiguidade ?? [];
  const temAmbiguidade = ambiguidade.length > 0;

  // Detecta alterações:
  // - Sem decisão prévia (primeira vez): diverge da Sugestão/XML -> "Novo Ajuste" (motivo opcional/oculto)
  // - Com decisão prévia (revisão): diverge da decisão anterior -> "Revisão Auditada" (motivo obrigatório)
  const camposDivergentes = useMemo(() => {
    const mapa = {} as Record<CampoDecisaoKey, boolean>;
    for (const linha of TODAS_LINHAS_TRIBUTO) {
      const atual = normCompare(valoresForm[linha.key], linha.numerico);
      if (possuiDecisaoAnterior) {
        const anterior = normCompare(valoresIniciais[linha.key], linha.numerico);
        mapa[linha.key] = atual !== anterior;
      } else {
        const fato = normCompare(fatosXml[linha.key], linha.numerico);
        const sug = normCompare(valoresSugestao[linha.key], linha.numerico);
        const refEsperada = sug || fato;
        mapa[linha.key] = atual !== refEsperada && atual !== fato;
      }
    }
    return mapa;
  }, [valoresForm, valoresIniciais, fatosXml, valoresSugestao, possuiDecisaoAnterior]);

  const alteradoManualmente = useMemo(
    () => TODAS_LINHAS_TRIBUTO.some((linha) => camposDivergentes[linha.key]),
    [camposDivergentes],
  );

  // V2: Justificativa só é exibida e obrigatória em REVISÃO (quando já existe decisao_humana prévia)
  const exigeJustificativa = possuiDecisaoAnterior && alteradoManualmente;
  const primeiraAlteracaoManual = !possuiDecisaoAnterior && alteradoManualmente;

  const decisaoPreenchida = useMemo(
    () => Boolean(valoresForm.cfop_entrada.trim() || valoresForm.cst_icms.trim() || valoresForm.csosn.trim()),
    [valoresForm.cfop_entrada, valoresForm.cst_icms, valoresForm.csosn],
  );

  const podeConfirmar =
    !bloqueadoEstoque &&
    !salvando &&
    decisaoPreenchida &&
    (!exigeJustificativa || motivo.trim().length > 0);

  const dispararAnimacaoConfirmado = () => {
    setRecemConfirmado(true);
    if (animTimerRef.current !== null) window.clearTimeout(animTimerRef.current);
    animTimerRef.current = window.setTimeout(() => setRecemConfirmado(false), 2400);
  };

  const enviarDecisao = async (
    valoresPayload: Record<string, unknown>,
    opts: { motivoEnvio?: string; regraIdEnvio?: number | null } = {},
  ) => {
    setSalvando(true);
    setErroLocal('');
    try {
      const motivoFinal =
        opts.motivoEnvio !== undefined
          ? opts.motivoEnvio
          : exigeJustificativa
            ? motivo.trim()
            : '';

      const atualizado = await nfeEntradaConferenciaService.decidirFiscal(itemId, {
        valores: valoresPayload,
        motivo: motivoFinal,
        regra_id: opts.regraIdEnvio !== undefined ? opts.regraIdEnvio : regraSelecionadaId,
      });
      onConfirmado(atualizado);
      dispararAnimacaoConfirmado();
      toast.success(
        numeroItem !== undefined && numeroItem !== ''
          ? `Classificação confirmada para Item ${numeroItem}`
          : 'Classificação confirmada.',
      );
      setModalConflitoAberto(false);
    } catch (e) {
      const msg = apiErrorMessage(e);
      setErroLocal(msg);
      toast.error(msg || 'Não foi possível registrar a decisão fiscal.');
    } finally {
      setSalvando(false);
    }
  };

  const handleConfirmar = () => {
    if (!podeConfirmar) return;
    const payloadValores: Record<string, unknown> = {};
    for (const linha of TODAS_LINHAS_TRIBUTO) {
      payloadValores[linha.key] = valoresForm[linha.key].trim();
    }
    void enviarDecisao(payloadValores);
  };

  const handleEscolherRegraConcorrente = (concorrente: RegraConcorrenteDecisaoFiscal) => {
    const vals = extrairValoresSugestao(concorrente.valores);
    const mesclado = {} as Record<CampoDecisaoKey, string>;
    const payloadValores: Record<string, unknown> = {};
    for (const linha of TODAS_LINHAS_TRIBUTO) {
      const v = vals[linha.key] || fatosXml[linha.key] || '';
      mesclado[linha.key] = v;
      payloadValores[linha.key] = v;
    }
    setValoresForm(mesclado);
    setRegraSelecionadaId(concorrente.regra_id);
    void enviarDecisao(payloadValores, {
      motivoEnvio: '',
      regraIdEnvio: concorrente.regra_id,
    });
  };

  const toggleFamilia = (id: FamiliaTributariaId) => {
    setFamiliasAbertas((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  if (carregando && !dados) {
    return (
      <div
        className="rounded-md border border-border bg-muted/20 p-3 text-xs text-muted-foreground"
        data-testid={`fiscal-decisao-loading-${itemId}`}
      >
        Carregando grade de decisão fiscal...
      </div>
    );
  }

  if (erro && !dados) {
    return (
      <div className="rounded-md border border-destructive/40 bg-destructive/5 p-3 text-xs text-destructive flex items-center justify-between gap-2">
        <span>{erro}</span>
        {onRecarregar ? (
          <button type="button" className="erp-btn-outline erp-btn-sm" onClick={onRecarregar}>
            <RefreshCw className="h-3 w-3 mr-1 inline" /> Tentar novamente
          </button>
        ) : null}
      </div>
    );
  }

  return (
    <div
      className="rounded-md border border-border bg-card text-xs space-y-2.5 p-3"
      data-testid={`fiscal-decisao-grid-${itemId}`}
      data-situacao={situacao}
    >
      {/* Cabeçalho da grade */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-semibold text-xs uppercase tracking-wide text-foreground">
            Grade de Decisão Fiscal
          </span>
          <span
            className={badgeClassSituacaoDecisaoFiscal(situacao)}
            title={tooltipSituacaoDecisaoFiscal(situacao, motivoRevisao)}
            data-testid={`fiscal-decisao-situacao-${itemId}`}
          >
            {bloqueadoEstoque ? <Lock className="h-3 w-3" /> : null}
            {situacao === 'CONFIRMADO' ? (
              <CheckCircle2
                className={`h-3 w-3 text-emerald-600 dark:text-emerald-300 transition-transform duration-300 ${
                  recemConfirmado ? 'scale-125' : 'scale-100'
                }`}
              />
            ) : null}
            {situacao === 'REVISAO_NECESSARIA' ? <AlertTriangle className="h-3 w-3" /> : null}
            {situacao === 'PENDENTE_DECISAO' ? <Clock className="h-3 w-3" /> : null}
            {labelSituacaoDecisaoFiscal(situacao)}
          </span>
          {primeiraAlteracaoManual && !bloqueadoEstoque ? (
            <span
              className="inline-flex items-center gap-1 rounded px-2 py-0.5 text-[10px] font-semibold border bg-sky-100 text-sky-900 border-sky-300 dark:bg-sky-950/50 dark:text-sky-200 dark:border-sky-800"
              title="Justificativa opcional neste momento"
              data-testid={`badge-novo-ajuste-${itemId}`}
            >
              <Sparkles className="h-3 w-3" />
              Novo Ajuste
            </span>
          ) : null}
          {exigeJustificativa && !bloqueadoEstoque ? (
            <span
              className="inline-flex items-center gap-1 rounded px-2 py-0.5 text-[10px] font-semibold border bg-orange-100 text-orange-900 border-orange-300 dark:bg-orange-950/50 dark:text-orange-200 dark:border-orange-800"
              title="Alteração de decisão anterior exige justificativa obrigatória"
              data-testid={`badge-revisao-auditada-${itemId}`}
            >
              <ShieldAlert className="h-3 w-3" />
              Revisão Auditada
            </span>
          ) : null}
          {dados?.sugestao ? (
            <span className={badgeClassOrigemSugestao(dados.sugestao.origem)}>
              {dados.sugestao.origem}
            </span>
          ) : (
            <span
              className="inline-flex items-center gap-1 rounded px-2 py-0.5 text-[10px] bg-amber-50 text-amber-800 border border-amber-200 dark:bg-amber-950/40 dark:text-amber-200 dark:border-amber-800"
              title={motivoBloqueioRegra || undefined}
            >
              <AlertTriangle className="h-3 w-3 shrink-0" />
              {motivoRegraLegivel}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            className="erp-btn-outline erp-btn-sm text-[11px]"
            onClick={toggleTodasFamilias}
            data-testid={`btn-toggle-todas-familias-${itemId}`}
          >
            {todasFamiliasAbertas ? 'Recolher Todas' : 'Expandir Todas'}
          </button>
          {temAmbiguidade && !bloqueadoEstoque ? (
            <button
              type="button"
              className="erp-btn-outline erp-btn-sm border-amber-500 text-amber-800 hover:bg-amber-50 dark:text-amber-200"
              onClick={() => setModalConflitoAberto(true)}
              data-testid={`btn-resolver-conflito-${itemId}`}
            >
              <Scale className="h-3 w-3 mr-1 inline" />
              Resolver Conflito ({ambiguidade.length})
            </button>
          ) : null}
          {onAbrirHistorico ? (
            <button
              type="button"
              className="text-[11px] text-primary underline"
              onClick={onAbrirHistorico}
            >
              Histórico
            </button>
          ) : null}
        </div>
      </div>

      {/* Avisos de estado */}
      {bloqueadoEstoque ? (
        <div
          className="flex items-center gap-2 rounded border border-slate-300 bg-slate-100 px-3 py-2 text-xs font-medium text-slate-800 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          data-testid={`aviso-bloqueado-estoque-${itemId}`}
        >
          <Lock className="h-3.5 w-3.5 shrink-0" />
          <span>Edição requer estorno prévio</span>
        </div>
      ) : null}

      {situacao === 'REVISAO_NECESSARIA' && motivoRevisao ? (
        <div
          className="flex items-center gap-2 rounded border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-900 dark:border-red-800 dark:bg-red-950/40 dark:text-red-200"
          title={motivoRevisao}
          data-testid={`aviso-revisao-necessaria-${itemId}`}
        >
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
          <span>{motivoRevisao}</span>
        </div>
      ) : null}

      {erroLocal ? (
        <div className="rounded border border-destructive/40 bg-destructive/10 px-3 py-2 text-xs text-destructive">
          {erroLocal}
        </div>
      ) : null}

      {/* Tabela unificada expandida (min 900px, sticky header, accordion por família tributária) */}
      <div className="overflow-x-auto max-h-[520px] overflow-y-auto rounded border border-border/70">
        <table className="w-full min-w-[900px] table-fixed border-collapse text-xs">
          <colgroup>
            <col style={{ width: '17%' }} />
            <col style={{ width: '16%' }} />
            <col style={{ width: '22%' }} />
            <col style={{ width: '28%' }} />
            <col style={{ width: '17%' }} />
          </colgroup>
          <thead className="sticky top-0 z-10 bg-muted/95 backdrop-blur-sm shadow-[0_1px_0_0_hsl(var(--border))]">
            <tr className="text-left text-[11px] uppercase tracking-wide text-muted-foreground">
              <th className="py-2 px-3 font-semibold">Tributo</th>
              <th className="py-2 px-3 font-semibold">Fato XML</th>
              <th className="py-2 px-3 font-semibold">Sugestão Regra</th>
              <th className="py-2 px-3 font-semibold">Decisão Humana</th>
              <th className="py-2 px-3 font-semibold">Situação</th>
            </tr>
          </thead>
          <tbody>
            {FAMILIAS_TRIBUTARIAS.map((familia) => {
              const aberta = familiasAbertas[familia.id];
              const alteradosNaFamilia = familia.campos.filter((c) => camposDivergentes[c.key]).length;
              return (
                <Fragment key={familia.id}>
                  <tr
                    className="border-y border-border/80 bg-muted/35 hover:bg-muted/55 transition-colors"
                    data-testid={`grupo-tributario-${familia.id}-${itemId}`}
                  >
                    <td colSpan={5} className="p-0">
                      <button
                        type="button"
                        onClick={() => toggleFamilia(familia.id)}
                        aria-expanded={aberta}
                        className="flex w-full items-center justify-between px-3 py-1.5 text-left text-[11px] font-semibold uppercase tracking-wider text-foreground"
                        data-testid={`toggle-grupo-${familia.id}-${itemId}`}
                      >
                        <span className="inline-flex items-center gap-1.5">
                          {aberta ? (
                            <ChevronDown className="h-3.5 w-3.5 text-muted-foreground" />
                          ) : (
                            <ChevronRight className="h-3.5 w-3.5 text-muted-foreground" />
                          )}
                          <span>{familia.titulo}</span>
                          <span className="text-[10px] font-normal normal-case text-muted-foreground">
                            ({familia.campos.length} campos)
                          </span>
                        </span>
                        {alteradosNaFamilia > 0 ? (
                          <span className="rounded bg-blue-100 px-1.5 py-0.5 text-[10px] font-medium normal-case text-blue-800 dark:bg-blue-950/60 dark:text-blue-200">
                            {alteradosNaFamilia} alterado{alteradosNaFamilia > 1 ? 's' : ''}
                          </span>
                        ) : null}
                      </button>
                    </td>
                  </tr>
                  {aberta
                    ? familia.campos.map((linha) => {
                        const fato = fatosXml[linha.key];
                        const sug = valoresSugestao[linha.key];
                        const dec = valoresForm[linha.key];
                        const linhaAlterada = camposDivergentes[linha.key];
                        const situacaoLinha: SituacaoDecisaoFiscal = bloqueadoEstoque
                          ? 'BLOQUEADO_ESTOQUE'
                          : linhaAlterada
                            ? 'PENDENTE_DECISAO'
                            : situacao;
                        const monoCls =
                          linha.codigo || linha.numerico ? 'font-mono tabular-nums tracking-tight' : '';
                        return (
                          <tr
                            key={linha.key}
                            className={`border-b border-border/50 last:border-b-0 transition-colors ${
                              linhaAlterada ? 'bg-blue-50/40 dark:bg-blue-950/15' : 'hover:bg-muted/20'
                            }`}
                          >
                            <td className="py-1.5 px-3 font-medium text-foreground truncate" title={linha.label}>
                              {linha.label}
                            </td>
                            <td className="py-1.5 px-3">
                              <span
                                className={`inline-block max-w-full truncate rounded bg-muted px-2 py-0.5 text-[11px] text-muted-foreground ${monoCls}`}
                                title={`XML Fornecedor: ${fato || 'não informado'}`}
                              >
                                {fato || '—'}
                              </span>
                            </td>
                            <td className="py-1.5 px-3">
                              {dados?.sugestao ? (
                                <span
                                  className={`${badgeClassOrigemSugestao(dados.sugestao.origem)} max-w-full truncate ${monoCls}`}
                                  title={`Origem: ${dados.sugestao.origem} · Sugestão: ${sug || 'não definida na regra'}`}
                                >
                                  {sug || '—'}
                                </span>
                              ) : (
                                <span
                                  className="inline-flex items-center gap-1 max-w-full text-[11px] text-amber-700 dark:text-amber-300"
                                  title={`${motivoRegraLegivel}${motivoBloqueioRegra ? ` (${motivoBloqueioRegra})` : ''}`}
                                >
                                  <AlertTriangle className="h-3 w-3 shrink-0" />
                                  <span className="truncate">{motivoRegraLegivel}</span>
                                </span>
                              )}
                            </td>
                            <td className="py-1.5 px-3">
                              <input
                                type="text"
                                aria-label={`${linha.label} (Decisão Humana)`}
                                value={dec}
                                disabled={bloqueadoEstoque || salvando}
                                placeholder={linha.placeholder}
                                onChange={(e) => {
                                  const val = e.target.value;
                                  setValoresForm((prev) => ({ ...prev, [linha.key]: val }));
                                }}
                                className={`w-full rounded border px-2 py-1 text-xs bg-background text-foreground disabled:cursor-not-allowed disabled:opacity-60 ${monoCls} ${
                                  linhaAlterada
                                    ? 'border-blue-500 ring-1 ring-blue-300/60'
                                    : 'border-input'
                                }`}
                              />
                            </td>
                            <td className="py-1.5 px-3 whitespace-nowrap">
                              {renderBadgeCompactoSituacao(
                                situacaoLinha,
                                motivoRevisao,
                                recemConfirmado && situacaoLinha === 'CONFIRMADO',
                              )}
                            </td>
                          </tr>
                        );
                      })
                    : null}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Justificativa V2: aparece e é obrigatória SOMENTE na revisão (quando já existe decisao_humana prévia) */}
      {!bloqueadoEstoque && exigeJustificativa ? (
        <div
          className="space-y-1.5 rounded-md border border-orange-300 bg-orange-50/50 p-2.5 dark:border-orange-900 dark:bg-orange-950/25"
          data-testid={`justificativa-correcao-box-${itemId}`}
        >
          <label
            htmlFor={`motivo-decisao-${itemId}`}
            className="block text-[11px] font-semibold text-foreground"
          >
            Justificativa da correção (obrigatória ao alterar decisão anterior){' '}
            <span className="text-destructive">*</span>
          </label>
          <input
            id={`motivo-decisao-${itemId}`}
            type="text"
            required
            value={motivo}
            disabled={salvando}
            onChange={(e) => setMotivo(e.target.value)}
            placeholder="Descreva o motivo fiscal da revisão auditada..."
            className="w-full rounded border border-input bg-background px-2.5 py-1.5 text-xs text-foreground"
          />
        </div>
      ) : null}

      {/* Rodapé com ação de confirmação */}
      <div className="flex flex-wrap items-center justify-between gap-2 pt-1.5 border-t border-border/60">
        <div className="text-[11px] text-muted-foreground">
          {exigeJustificativa ? (
            'Revisão auditada: informe a justificativa obrigatória para confirmar a nova alteração.'
          ) : primeiraAlteracaoManual ? (
            'Novo ajuste detectado: justificativa opcional na primeira gravação.'
          ) : dados?.decisao_humana?.confirmado_em ? (
            <>
              Última decisão por <strong>{dados.decisao_humana.confirmado_por_nome || 'usuário'}</strong> em{' '}
              {new Date(dados.decisao_humana.confirmado_em).toLocaleString('pt-BR')}
            </>
          ) : (
            'Valores alinhados ao XML/regra: clique em Confirmar para liberar o item.'
          )}
        </div>
        {!bloqueadoEstoque ? (
          <button
            type="button"
            className="erp-btn-primary erp-btn-sm inline-flex items-center gap-1.5 disabled:cursor-not-allowed disabled:opacity-50"
            disabled={!podeConfirmar}
            onClick={handleConfirmar}
            data-testid={`btn-confirmar-decisao-${itemId}`}
          >
            <Check className="h-3.5 w-3.5" />
            {salvando ? 'Confirmando...' : 'Confirmar'}
          </button>
        ) : null}
      </div>

      {/* Modal de resolução de ambiguidade */}
      <Modal
        isOpen={modalConflitoAberto}
        onClose={() => setModalConflitoAberto(false)}
        title="Resolver Conflito de Regras Fiscais"
      >
        <div className="space-y-3 text-xs">
          <p className="text-muted-foreground">
            Foram encontradas <strong>{ambiguidade.length}</strong> regras empatadas com valores divergentes.
            Escolha a regra aplicável para registrar a decisão fiscal deste item:
          </p>
          <div className="space-y-2 max-h-[55vh] overflow-y-auto">
            {ambiguidade.map((regra) => {
              const vals = extrairValoresSugestao(regra.valores);
              return (
                <div
                  key={regra.regra_id}
                  className="rounded-md border border-border p-3 flex flex-col gap-2 hover:bg-muted/30"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-foreground">
                      #{regra.regra_id} · {regra.nome}
                    </span>
                    <button
                      type="button"
                      className="erp-btn-primary erp-btn-sm"
                      disabled={salvando}
                      onClick={() => handleEscolherRegraConcorrente(regra)}
                      data-testid={`btn-escolher-regra-${regra.regra_id}`}
                    >
                      Escolher esta regra
                    </button>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-1.5 font-mono text-[10px] text-muted-foreground">
                    <span>CFOP: <strong className="text-foreground">{vals.cfop_entrada || '—'}</strong></span>
                    <span>CST ICMS: <strong className="text-foreground">{vals.cst_icms || '—'}</strong></span>
                    <span>Alíq. ICMS: <strong className="text-foreground">{vals.aliquota_icms || '—'}</strong></span>
                    <span>CST IPI: <strong className="text-foreground">{vals.cst_ipi || '—'}</strong></span>
                    <span>CST PIS: <strong className="text-foreground">{vals.cst_pis || '—'}</strong></span>
                    <span>Alíq. PIS: <strong className="text-foreground">{vals.aliquota_pis || '—'}</strong></span>
                    <span>CST COFINS: <strong className="text-foreground">{vals.cst_cofins || '—'}</strong></span>
                    <span>Alíq. COFINS: <strong className="text-foreground">{vals.aliquota_cofins || '—'}</strong></span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </Modal>
    </div>
  );
}
