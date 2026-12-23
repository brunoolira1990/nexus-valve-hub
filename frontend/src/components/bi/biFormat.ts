import type { BIKpi } from '@/services/api/dashboard';

export function formatBiMoeda(value: string | number | undefined) {
  const n = Number(value ?? 0);
  if (Number.isNaN(n)) return String(value ?? '—');
  return n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

export function formatBiNumero(value: string | number | undefined) {
  const n = Number(value ?? 0);
  if (Number.isNaN(n)) return String(value ?? '—');
  return n.toLocaleString('pt-BR');
}

export function formatBiPercentual(value: string | number | undefined) {
  const n = Number(value ?? 0);
  if (Number.isNaN(n)) return String(value ?? '—');
  return `${n.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;
}

export function formatKpiValor(kpi: BIKpi) {
  if (kpi.formato === 'moeda') return formatBiMoeda(kpi.valor);
  if (kpi.formato === 'numero') return formatBiNumero(kpi.valor);
  if (kpi.formato === 'percentual') return formatBiPercentual(kpi.valor);
  return String(kpi.valor ?? '—');
}

/** Rótulo da variação vs período anterior; null quando o KPI não compara. */
export function formatVariacao(kpi: BIKpi): string | null {
  if (kpi.variacao_pct === undefined) return null;
  if (kpi.variacao_pct === null) return 'sem base no período anterior';
  const n = Number(kpi.variacao_pct);
  if (Number.isNaN(n)) return null;
  const sinal = n > 0 ? '+' : '';
  return `${sinal}${formatBiPercentual(n)} vs período anterior`;
}

export function formatRankingValor(valor: string, formato?: string) {
  if (formato === 'moeda') return formatBiMoeda(valor);
  const n = Number(valor);
  if (!Number.isNaN(n) && /^\d+(\.\d+)?$/.test(String(valor).trim())) {
    return formatBiNumero(n);
  }
  return valor;
}

export const BI_CHART_COLORS = [
  'hsl(var(--primary))',
  'hsl(210 70% 52%)',
  'hsl(160 55% 42%)',
  'hsl(38 92% 50%)',
  'hsl(280 55% 55%)',
  'hsl(0 72% 55%)',
  'hsl(195 65% 45%)',
  'hsl(25 80% 52%)',
];

/**
 * Formata um quadro intermediário do contador animado no formato do KPI.
 * Percentual anima com 1 casa (mesma precisão do valor final); número
 * inteiro não mostra centavos dançando no meio do caminho.
 */
export function formatKpiNumeroAnimado(kpi: BIKpi, n: number): string {
  if (kpi.formato === 'moeda') return formatBiMoeda(n);
  if (kpi.formato === 'numero') return formatBiNumero(Math.round(n));
  if (kpi.formato === 'percentual') return formatBiPercentual(n);
  return formatKpiValor(kpi);
}
