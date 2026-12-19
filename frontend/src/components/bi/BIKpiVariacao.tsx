import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react';
import type { BIKpi } from '@/services/api/dashboard';
import { formatVariacao } from './biFormat';

/**
 * Chip de variação vs período anterior (janela de mesma duração).
 * KPIs de foto não trazem `variacao_pct` e nada é renderizado.
 */
export function BIKpiVariacao({ kpi, className = '' }: { kpi: BIKpi; className?: string }) {
  const label = formatVariacao(kpi);
  if (!label) return null;
  const n = kpi.variacao_pct === null ? null : Number(kpi.variacao_pct);
  const tom =
    n === null || n === 0
      ? 'bg-muted text-muted-foreground'
      : n > 0
        ? 'bg-success-soft text-success-soft-foreground'
        : 'bg-destructive-soft text-destructive-soft-foreground';
  const Icon = n === null || n === 0 ? Minus : n > 0 ? ArrowUpRight : ArrowDownRight;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium tabular-nums ${tom} ${className}`}
    >
      <Icon className="h-3 w-3" aria-hidden />
      {label}
    </span>
  );
}
