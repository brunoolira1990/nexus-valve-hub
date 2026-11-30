import type {
  NFeSaidaConferenciaPayload,
  NFeSaidaEfeitosEmissaoResponse,
} from '@/services/api/fiscal';

export type SaidaEtapaId = 'conferencia' | 'fiscal' | 'sefaz' | 'financeiro';

/**
 * Semântica de cor única (V4):
 * - concluido: verde
 * - atual: âmbar
 * - pendente: cinza (ainda não chegou a hora — NUNCA vermelho)
 * - erro: vermelho (somente erro/bloqueio real)
 */
export type SaidaEtapaStatus = 'concluido' | 'atual' | 'pendente' | 'erro';

export type SaidaDocumentoTabId =
  | 'itens'
  | 'fiscal'
  | 'sefaz'
  | 'financeiro'
  | 'atendimento'
  | 'historico';

export const SAIDA_ETAPA_TO_TAB: Record<SaidaEtapaId, SaidaDocumentoTabId> = {
  conferencia: 'itens',
  fiscal: 'fiscal',
  sefaz: 'sefaz',
  financeiro: 'financeiro',
};

export const SAIDA_TAB_TO_ETAPA: Record<SaidaDocumentoTabId, SaidaEtapaId | null> = {
  itens: 'conferencia',
  fiscal: 'fiscal',
  sefaz: 'sefaz',
  financeiro: 'financeiro',
  atendimento: null,
  historico: null,
};

export type SaidaEtapaConfig = {
  id: SaidaEtapaId;
  label: string;
  curto: string;
  status: SaidaEtapaStatus;
  contador: number;
  detalhe: string;
  tooltip: string;
};

export type SaidaDivergenciasInput = {
  divergenciasFiscais?: number;
  itensSemCobertura?: number;
  pendenciasSefaz?: number;
};

export type SaidaEstadoEtapasParams = {
  statusConferencia?: string;
  pendenciasConferencia?: number;
  pendenciasSefaz?: number;
  divergenciasFiscais?: number;
  itensSemCobertura?: number;
  statusEmissaoSefaz?: string;
  statusNfe?: string;
  protocoloAutorizacao?: string;
  financeiroGerado?: boolean;
  parcelasCount?: number;
  isDevolucao?: boolean;
  autorizadaOverride?: boolean;
  canceladaOverride?: boolean;
};

export type SaidaEstadoEtapasDerivado = {
  etapas: Record<SaidaEtapaId, SaidaEtapaConfig>;
  lista: SaidaEtapaConfig[];
  prontidao: {
    label: string;
    pct: number;
    corBarra: string;
  };
  divergenciasTotal: number;
  divergenciasFiscais: number;
  itensSemCobertura: number;
  sefazResumo: string;
  autorizada: boolean;
  cancelada: boolean;
  rejeitada: boolean;
};

function norm(v?: string): string {
  return (v || '').trim().toUpperCase();
}

export function derivarEstadoEtapasSaidaDeParams({
  statusConferencia,
  pendenciasConferencia = 0,
  pendenciasSefaz = 0,
  divergenciasFiscais = 0,
  itensSemCobertura = 0,
  statusEmissaoSefaz,
  statusNfe,
  protocoloAutorizacao = '',
  financeiroGerado = false,
  parcelasCount = 0,
  isDevolucao = false,
  autorizadaOverride,
  canceladaOverride,
}: SaidaEstadoEtapasParams): SaidaEstadoEtapasDerivado {
  const stConf = norm(statusConferencia) || 'EM_CONFERENCIA';
  const stSefaz = norm(statusEmissaoSefaz);
  const stNf = norm(statusNfe);

  const autorizada =
    autorizadaOverride !== undefined
      ? Boolean(autorizadaOverride)
      : stSefaz === 'AUTORIZADA_PRODUCAO' ||
        stSefaz === 'AUTORIZADA_HOMOLOGACAO' ||
        stNf === 'AUTORIZADA' ||
        stNf === 'AUTORIZADA_PRODUCAO' ||
        stNf === 'AUTORIZADA_HOMOLOGACAO' ||
        stNf === 'AUTORIZADA_INTERNA';

  const cancelada =
    canceladaOverride !== undefined
      ? Boolean(canceladaOverride)
      : stNf.includes('CANCELAD') || stSefaz.includes('CANCELAD');

  const rejeitada =
    stSefaz.includes('REJEITADA') ||
    stSefaz === 'ERRO_TRANSMISSAO' ||
    stSefaz === 'ERRO_RETORNO_SEFAZ';

  const emAndamentoSefaz =
    stSefaz === 'NUMERACAO_RESERVADA' ||
    stSefaz === 'XML_GERADO' ||
    stSefaz === 'XML_ASSINADO' ||
    stSefaz === 'ENVIADA_HOMOLOGACAO' ||
    stSefaz === 'ENVIADA_PRODUCAO' ||
    stSefaz === 'AGUARDANDO_PROCESSAMENTO' ||
    stSefaz === 'LOTE_PROCESSADO_SEM_PROTOCOLO';

  const divFiscais = Math.max(0, divergenciasFiscais);
  const semCobertura = Math.max(0, itensSemCobertura);
  const totalDivergencias = divFiscais + semCobertura;
  const pendConf = Math.max(0, pendenciasConferencia);
  const pendSefaz = Math.max(0, pendenciasSefaz);

  // 1. Conferência
  let statusConf: SaidaEtapaStatus;
  if (autorizada || stConf === 'PRONTA_PARA_EMISSAO' || stConf === 'CONFERIDA') {
    statusConf = 'concluido';
  } else if (stConf === 'COM_PENDENCIAS' || pendConf > 0) {
    statusConf = 'erro';
  } else {
    statusConf = 'atual';
  }

  // 2. Fiscal & Reforma — 100% coerente com KPI Diverg. Fiscal
  let statusFiscal: SaidaEtapaStatus;
  if (semCobertura > 0) {
    statusFiscal = 'erro';
  } else if (divFiscais > 0) {
    statusFiscal = 'atual';
  } else {
    statusFiscal = 'concluido';
  }

  // 3. SEFAZ
  let statusSefaz: SaidaEtapaStatus;
  if (autorizada && !cancelada) {
    statusSefaz = 'concluido';
  } else if (cancelada || rejeitada) {
    statusSefaz = 'erro';
  } else if (stConf === 'PRONTA_PARA_EMISSAO' || emAndamentoSefaz) {
    statusSefaz = 'atual';
  } else {
    statusSefaz = 'pendente';
  }

  // 4. Financeiro — nota não emitida = PENDENTE (CINZA), NUNCA erro/vermelho!
  let statusFin: SaidaEtapaStatus;
  if (cancelada && financeiroGerado) {
    statusFin = 'erro';
  } else if (isDevolucao || financeiroGerado) {
    statusFin = 'concluido';
  } else if (autorizada && !cancelada) {
    statusFin = 'atual';
  } else {
    statusFin = 'pendente';
  }

  // Progresso Prontidão (KPI 1)
  const prontidao = autorizada
    ? { label: 'Autorizada', pct: 100, corBarra: 'bg-emerald-600' }
    : stConf === 'PRONTA_PARA_EMISSAO'
      ? { label: 'Pronta p/ emissão', pct: 100, corBarra: 'bg-emerald-600' }
      : stConf === 'CONFERIDA'
        ? { label: 'Conferida', pct: 75, corBarra: 'bg-sky-600' }
        : stConf === 'COM_PENDENCIAS' || pendConf > 0
          ? { label: 'Com pendências', pct: 30, corBarra: 'bg-red-600' }
          : { label: 'Em conferência', pct: 45, corBarra: 'bg-amber-500 animate-pulse' };

  const labelConfDetalhe =
    stConf === 'PRONTA_PARA_EMISSAO'
      ? 'Pronta para emissão'
      : stConf === 'CONFERIDA'
        ? 'Conferida'
        : stConf === 'COM_PENDENCIAS' || pendConf > 0
          ? `${pendConf} pendência(s)`
          : 'Em conferência';

  const labelFiscalDetalhe =
    totalDivergencias > 0 ? `${totalDivergencias} divergência(s)` : 'Alinhado';

  const sefazResumo = cancelada
    ? 'Cancelada'
    : autorizada && protocoloAutorizacao
      ? `nProt ${protocoloAutorizacao}`
      : autorizada
        ? 'Autorizada'
        : rejeitada
          ? 'Rejeitada / erro'
          : stSefaz
            ? stSefaz.replace(/_/g, ' ')
            : 'Não emitida';

  const labelFinDetalhe =
    cancelada && financeiroGerado
      ? 'Cancelada c/ títulos'
      : isDevolucao
        ? 'Devolução (N/A)'
        : financeiroGerado
          ? 'CR geradas'
          : autorizada
            ? parcelasCount > 0
              ? `${parcelasCount} parcela(s)`
              : 'Pronto p/ gerar CR'
            : 'Aguardando autorização';

  const etapaConferencia: SaidaEtapaConfig = {
    id: 'conferencia',
    label: 'Conferência',
    curto: 'Conferência',
    status: statusConf,
    contador: pendConf,
    detalhe: labelConfDetalhe,
    tooltip: `Conferência — ${labelConfDetalhe}`,
  };

  const etapaFiscal: SaidaEtapaConfig = {
    id: 'fiscal',
    label: 'Fiscal & Reforma',
    curto: 'Fiscal',
    status: statusFiscal,
    contador: totalDivergencias,
    detalhe: labelFiscalDetalhe,
    tooltip:
      totalDivergencias > 0
        ? `Fiscal & Reforma — ${divFiscais} divergente(s), ${semCobertura} sem cobertura`
        : 'Fiscal & Reforma — Alinhado ao cenário vigente (0 divergências)',
  };

  const etapaSefaz: SaidaEtapaConfig = {
    id: 'sefaz',
    label: 'SEFAZ',
    curto: 'SEFAZ',
    status: statusSefaz,
    contador: pendSefaz,
    detalhe: sefazResumo,
    tooltip: `SEFAZ — ${sefazResumo}`,
  };

  const etapaFinanceiro: SaidaEtapaConfig = {
    id: 'financeiro',
    label: 'Financeiro',
    curto: 'Financeiro',
    status: statusFin,
    contador: 0,
    detalhe: labelFinDetalhe,
    tooltip: `Financeiro — ${labelFinDetalhe}`,
  };

  return {
    etapas: {
      conferencia: etapaConferencia,
      fiscal: etapaFiscal,
      sefaz: etapaSefaz,
      financeiro: etapaFinanceiro,
    },
    lista: [etapaConferencia, etapaFiscal, etapaSefaz, etapaFinanceiro],
    prontidao,
    divergenciasTotal: totalDivergencias,
    divergenciasFiscais: divFiscais,
    itensSemCobertura: semCobertura,
    sefazResumo,
    autorizada,
    cancelada,
    rejeitada,
  };
}

/**
 * Fonte única de verdade para Stepper e KPIs do cockpit de NF-e de saída.
 */
export function derivarEstadoEtapasSaida(
  conf: NFeSaidaConferenciaPayload,
  efeitos?: NFeSaidaEfeitosEmissaoResponse | null,
  divergencias?: SaidaDivergenciasInput | null,
): SaidaEstadoEtapasDerivado {
  const nfe = (conf.nfe ?? {}) as Record<string, unknown>;
  const cenarioResumo = (
    conf as NFeSaidaConferenciaPayload & {
      cenario_fiscal?: { resumo?: { itens_divergentes?: number; itens_sem_cobertura?: number } };
    }
  ).cenario_fiscal?.resumo;

  const protocolo =
    conf.emissao_sefaz?.nfe?.protocolo ||
    conf.emissao_sefaz?.protocolo_autorizacao ||
    conf.emissao_producao?.protocolo_autorizacao ||
    conf.apresentacao?.protocolo_autorizacao ||
    '';

  const statusNfe = String(efeitos?.status || nfe.status || '');

  return derivarEstadoEtapasSaidaDeParams({
    statusConferencia: conf.prontidao?.status_conferencia ?? conf.emissao_sefaz?.status_conferencia,
    pendenciasConferencia: conf.prontidao?.total_pendencias ?? 0,
    pendenciasSefaz: divergencias?.pendenciasSefaz ?? 0,
    divergenciasFiscais:
      divergencias?.divergenciasFiscais ?? Number(cenarioResumo?.itens_divergentes ?? 0),
    itensSemCobertura:
      divergencias?.itensSemCobertura ?? Number(cenarioResumo?.itens_sem_cobertura ?? 0),
    statusEmissaoSefaz: conf.emissao_sefaz?.status_emissao_sefaz,
    statusNfe,
    protocoloAutorizacao: protocolo,
    financeiroGerado: Boolean(conf.financeiro?.financeiro_gerado),
    parcelasCount: Number(nfe.quantidade_parcelas ?? 0),
    isDevolucao: String(nfe.fin_nfe || '1') === '4',
  });
}
