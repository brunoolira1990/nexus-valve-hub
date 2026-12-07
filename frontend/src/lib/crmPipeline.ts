import type {
  CrmAtividade,
  CrmForecastMensalResumo,
  CrmFunilResponsavelResumo,
  CrmOportunidade,
  CrmResumoFunil,
} from '@/services/api/crm';

export const ETAPAS_PIPELINE = [
  { codigo: 'QUALIFICACAO', label: 'Qualificação' },
  { codigo: 'ESPECIFICACAO', label: 'Especificação técnica' },
  { codigo: 'PROPOSTA', label: 'Proposta' },
  { codigo: 'NEGOCIACAO', label: 'Negociação' },
  { codigo: 'FECHAMENTO', label: 'Fechamento' },
] as const;

export type EtapaPipelineCodigo = (typeof ETAPAS_PIPELINE)[number]['codigo'];
export const DIAS_ESTAGNACAO_PADRAO = 14;

export type StatusPrazo = 'ATRASADA' | 'HOJE' | 'PROXIMA' | 'FUTURA' | 'SEM_DATA';

export type ColunaPipelineKanban = {
  etapa: EtapaPipelineCodigo;
  label: string;
  itens: CrmOportunidade[];
  quantidade: number;
  valor_total: number;
  receita_ponderada: number;
  estagnadas: number;
};

export function hojeLocalIso(agora: Date = new Date()): string {
  const ano = agora.getFullYear();
  const mes = String(agora.getMonth() + 1).padStart(2, '0');
  const dia = String(agora.getDate()).padStart(2, '0');
  return `${ano}-${mes}-${dia}`;
}

export function calcularReceitaPonderada(
  valorEstimado: string | number | null | undefined,
  probabilidade: number | null | undefined,
): number {
  const valor = Number(valorEstimado || 0);
  const prob = Number(probabilidade || 0);
  if (!Number.isFinite(valor) || !Number.isFinite(prob) || valor <= 0 || prob <= 0) {
    return 0;
  }
  return Math.round(valor * (prob / 100) * 100) / 100;
}

export function classificarPrazoData(
  isoDate: string | null | undefined,
  hojeIso: string = hojeLocalIso(),
): StatusPrazo {
  const limpa = (isoDate || '').trim().slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(limpa)) return 'SEM_DATA';
  if (limpa < hojeIso) return 'ATRASADA';
  if (limpa === hojeIso) return 'HOJE';
  const ref = new Date(`${hojeIso}T12:00:00`).getTime();
  const alvo = new Date(`${limpa}T12:00:00`).getTime();
  const dias = Math.round((alvo - ref) / (1000 * 60 * 60 * 24));
  if (dias <= 3) return 'PROXIMA';
  return 'FUTURA';
}

export function classificarAtividadePendente(
  atividade: Pick<CrmAtividade, 'status' | 'agendada_para'>,
  agora: Date = new Date(),
): 'VENCIDA' | 'HOJE' | 'FUTURA' | 'SEM_DATA' {
  if (atividade.status !== 'PENDENTE' || !atividade.agendada_para) return 'SEM_DATA';
  const agendada = new Date(atividade.agendada_para);
  if (Number.isNaN(agendada.getTime())) return 'SEM_DATA';
  if (agendada.getTime() < agora.getTime()) return 'VENCIDA';
  if (hojeLocalIso(agendada) === hojeLocalIso(agora)) return 'HOJE';
  return 'FUTURA';
}

export function calcularDiasSemMovimentacao(
  opp: Pick<CrmOportunidade, 'atualizado_em' | 'ultima_movimentacao_em' | 'dias_sem_movimentacao'>,
  agora: Date = new Date(),
): number {
  if (typeof opp.dias_sem_movimentacao === 'number' && Number.isFinite(opp.dias_sem_movimentacao)) {
    return Math.max(0, Math.floor(opp.dias_sem_movimentacao));
  }
  const refIso = opp.ultima_movimentacao_em || opp.atualizado_em;
  if (!refIso) return 0;
  const dt = new Date(refIso);
  if (Number.isNaN(dt.getTime())) return 0;
  const diffMs = agora.getTime() - dt.getTime();
  if (diffMs <= 0) return 0;
  return Math.floor(diffMs / (1000 * 60 * 60 * 24));
}

export function isOportunidadeEstagnada(
  opp: Pick<
    CrmOportunidade,
    'status' | 'atualizado_em' | 'ultima_movimentacao_em' | 'dias_sem_movimentacao' | 'estagnada'
  >,
  diasEstagnacao: number = DIAS_ESTAGNACAO_PADRAO,
  agora: Date = new Date(),
): boolean {
  if (opp.status !== 'ABERTA') return false;
  if (typeof opp.estagnada === 'boolean' && diasEstagnacao === DIAS_ESTAGNACAO_PADRAO) {
    return opp.estagnada;
  }
  return calcularDiasSemMovimentacao(opp, agora) >= diasEstagnacao;
}

export function proximaEtapaPipeline(etapa: string): EtapaPipelineCodigo | null {
  const idx = ETAPAS_PIPELINE.findIndex((item) => item.codigo === etapa);
  if (idx < 0 || idx >= ETAPAS_PIPELINE.length - 1) return null;
  return ETAPAS_PIPELINE[idx + 1].codigo;
}

export function etapaAnteriorPipeline(etapa: string): EtapaPipelineCodigo | null {
  const idx = ETAPAS_PIPELINE.findIndex((item) => item.codigo === etapa);
  if (idx <= 0) return null;
  return ETAPAS_PIPELINE[idx - 1].codigo;
}

export function validarTransicaoOportunidade(params: {
  statusAtual: string;
  novoStatus?: string;
  novaEtapa?: string;
  motivoPerda?: string;
}): { permitido: boolean; motivo?: string } {
  const { statusAtual, novoStatus, novaEtapa, motivoPerda } = params;
  if (novoStatus === 'PERDIDA' && !(motivoPerda || '').trim()) {
    return {
      permitido: false,
      motivo: 'Informe o motivo da perda na página de detalhe da oportunidade antes de marcá-la como perdida.',
    };
  }
  if (novaEtapa && statusAtual !== 'ABERTA') {
    return {
      permitido: false,
      motivo: 'Apenas oportunidades abertas podem ser movidas entre etapas no pipeline.',
    };
  }
  if (novaEtapa && !ETAPAS_PIPELINE.some((item) => item.codigo === novaEtapa)) {
    return {
      permitido: false,
      motivo: 'Etapa de pipeline inválida.',
    };
  }
  return { permitido: true };
}

export function agruparOportunidadesPorEtapa(
  oportunidades: CrmOportunidade[],
  diasEstagnacao: number = DIAS_ESTAGNACAO_PADRAO,
  agora: Date = new Date(),
): ColunaPipelineKanban[] {
  const map = new Map<string, ColunaPipelineKanban>(
    ETAPAS_PIPELINE.map((item) => [
      item.codigo,
      {
        etapa: item.codigo,
        label: item.label,
        itens: [],
        quantidade: 0,
        valor_total: 0,
        receita_ponderada: 0,
        estagnadas: 0,
      },
    ]),
  );

  for (const opp of oportunidades) {
    const col = map.get(opp.etapa);
    if (!col) continue;
    col.itens.push(opp);
    col.quantidade += 1;
    const valor = Number(opp.valor_estimado || 0) || 0;
    const pond = calcularReceitaPonderada(valor, opp.probabilidade);
    col.valor_total = Math.round((col.valor_total + valor) * 100) / 100;
    col.receita_ponderada = Math.round((col.receita_ponderada + pond) * 100) / 100;
    if (isOportunidadeEstagnada(opp, diasEstagnacao, agora)) {
      col.estagnadas += 1;
    }
  }

  return Array.from(map.values());
}

export function resumirFunilLocal(
  oportunidades: CrmOportunidade[],
  hojeIso: string = hojeLocalIso(),
  diasEstagnacao: number = DIAS_ESTAGNACAO_PADRAO,
  agora: Date = new Date(`${hojeIso}T12:00:00`),
): CrmResumoFunil {
  const porEtapaMap = new Map(
    ETAPAS_PIPELINE.map((item) => [
      item.codigo as string,
      {
        etapa: item.codigo as string,
        label: item.label as string,
        quantidade: 0,
        valor_total: 0,
        receita_ponderada: 0,
        estagnadas: 0,
      },
    ]),
  );
  const porResponsavelMap = new Map<string, CrmFunilResponsavelResumo>();
  const forecastMap = new Map<string, CrmForecastMensalResumo>();

  let totalAbertas = 0;
  let totalGanhas = 0;
  let totalPerdidas = 0;
  let valorTotalAberto = 0;
  let receitaPonderada = 0;
  let proximasAcoesAtrasadas = 0;
  let proximasAcoesHoje = 0;
  let previsoesVencidas = 0;
  let estagnadasTotal = 0;

  for (const opp of oportunidades) {
    if (opp.status === 'GANHA') {
      totalGanhas += 1;
      continue;
    }
    if (opp.status === 'PERDIDA') {
      totalPerdidas += 1;
      continue;
    }
    totalAbertas += 1;
    const valor = Number(opp.valor_estimado || 0) || 0;
    const pond = calcularReceitaPonderada(valor, opp.probabilidade);
    valorTotalAberto += valor;
    receitaPonderada += pond;

    const statusAcao = classificarPrazoData(opp.proxima_acao, hojeIso);
    if (statusAcao === 'ATRASADA') proximasAcoesAtrasadas += 1;
    else if (statusAcao === 'HOJE') proximasAcoesHoje += 1;

    if (classificarPrazoData(opp.previsao_fechamento, hojeIso) === 'ATRASADA') {
      previsoesVencidas += 1;
    }

    const estagnada = isOportunidadeEstagnada(opp, diasEstagnacao, agora);
    if (estagnada) estagnadasTotal += 1;

    const bucket = porEtapaMap.get(opp.etapa);
    if (bucket) {
      bucket.quantidade += 1;
      bucket.valor_total = Math.round((bucket.valor_total + valor) * 100) / 100;
      bucket.receita_ponderada = Math.round((bucket.receita_ponderada + pond) * 100) / 100;
      if (estagnada) bucket.estagnadas += 1;
    }

    const respKey = opp.responsavel_id ? String(opp.responsavel_id) : 'NONE';
    const respBucket = porResponsavelMap.get(respKey) ?? {
      responsavel_id: opp.responsavel_id ?? null,
      responsavel_nome: (opp.responsavel_nome || '').trim() || 'Sem responsável',
      quantidade: 0,
      valor_total: 0,
      receita_ponderada: 0,
      estagnadas: 0,
    };
    respBucket.quantidade += 1;
    respBucket.valor_total = Math.round((respBucket.valor_total + valor) * 100) / 100;
    respBucket.receita_ponderada = Math.round((respBucket.receita_ponderada + pond) * 100) / 100;
    if (estagnada) respBucket.estagnadas += 1;
    porResponsavelMap.set(respKey, respBucket);

    const prevLimpa = (opp.previsao_fechamento || '').trim().slice(0, 7);
    const temMes = /^\d{4}-\d{2}$/.test(prevLimpa);
    const comp = temMes ? prevLimpa : 'SEM_PREVISAO';
    const compLabel = temMes ? `${prevLimpa.slice(5, 7)}/${prevLimpa.slice(0, 4)}` : 'Sem previsão';
    const fcBucket = forecastMap.get(comp) ?? {
      competencia: comp,
      label: compLabel,
      quantidade: 0,
      valor_total: 0,
      receita_ponderada: 0,
    };
    fcBucket.quantidade += 1;
    fcBucket.valor_total = Math.round((fcBucket.valor_total + valor) * 100) / 100;
    fcBucket.receita_ponderada = Math.round((fcBucket.receita_ponderada + pond) * 100) / 100;
    forecastMap.set(comp, fcBucket);
  }

  return {
    total_abertas: totalAbertas,
    total_ganhas: totalGanhas,
    total_perdidas: totalPerdidas,
    valor_total_aberto: Math.round(valorTotalAberto * 100) / 100,
    receita_ponderada: Math.round(receitaPonderada * 100) / 100,
    proximas_acoes_atrasadas: proximasAcoesAtrasadas,
    proximas_acoes_hoje: proximasAcoesHoje,
    previsoes_vencidas: previsoesVencidas,
    dias_estagnacao: diasEstagnacao,
    estagnadas_total: estagnadasTotal,
    por_etapa: Array.from(porEtapaMap.values()),
    por_responsavel: Array.from(porResponsavelMap.values()).sort(
      (a, b) =>
        b.receita_ponderada - a.receita_ponderada ||
        b.valor_total - a.valor_total ||
        a.responsavel_nome.localeCompare(b.responsavel_nome),
    ),
    forecast_mensal: Array.from(forecastMap.values()).sort((a, b) =>
      (a.competencia === 'SEM_PREVISAO' ? '9999-99' : a.competencia).localeCompare(
        b.competencia === 'SEM_PREVISAO' ? '9999-99' : b.competencia,
      ),
    ),
  };
}
