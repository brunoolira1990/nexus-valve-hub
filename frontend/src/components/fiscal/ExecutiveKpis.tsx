import { AlertTriangle, Lock, Unlock } from 'lucide-react';

import { formatMoneyBRL } from '@/lib/numberFields';

export type ExecutiveKpisProps = {
  itensRevisados: number;
  totalAtivos: number;
  temPendenteDecisao: boolean;
  alertasFiscais: string[];
  estoqueAplicado: boolean;
  estoquePronto: boolean;
  motivoEstoque: string;
  valorTotalNf: number | string;
};

export function ExecutiveKpis({
  itensRevisados,
  totalAtivos,
  temPendenteDecisao,
  alertasFiscais,
  estoqueAplicado,
  estoquePronto,
  motivoEstoque,
  valorTotalNf,
}: ExecutiveKpisProps) {
  const pct = totalAtivos > 0 ? Math.round((itensRevisados / totalAtivos) * 100) : 100;
  const totalAlertas = alertasFiscais.length;
  const prontidaoLabel = estoqueAplicado ? 'Aplicado' : estoquePronto ? 'Pronto' : 'Bloqueado';
  const desbloqueado = estoqueAplicado || estoquePronto;

  return (
    <div
      data-testid="executive-kpis"
      className="grid grid-cols-2 lg:grid-cols-4 gap-1.5 min-w-0"
    >
      {/* KPI 1: Itens Revisados */}
      <div
        data-testid="exec-kpi-revisados"
        className="rounded-md border border-border/70 bg-muted/20 px-2.5 py-1 flex flex-col justify-center min-w-0"
      >
        <div className="flex items-center justify-between gap-1 text-[10px] text-muted-foreground">
          <span className="truncate">Revisados</span>
          <span className="font-mono font-semibold text-foreground">
            {itensRevisados}/{totalAtivos}
          </span>
        </div>
        <div className="mt-1 h-1.5 w-full rounded-full bg-muted overflow-hidden">
          <div
            data-testid="exec-kpi-progress-bar"
            className={`h-full rounded-full transition-all duration-300 ${
              temPendenteDecisao ? 'bg-warning animate-pulse' : 'bg-success'
            }`}
            style={{ width: `${Math.max(pct, temPendenteDecisao ? 10 : 0)}%` }}
          />
        </div>
      </div>

      {/* KPI 2: Alertas Fiscais */}
      <div
        data-testid="exec-kpi-alertas"
        title={totalAlertas > 0 ? alertasFiscais.join('\n') : 'Sem alertas fiscais'}
        className={`rounded-md border px-2.5 py-1 flex items-center justify-between gap-1.5 min-w-0 ${
          totalAlertas > 0
            ? 'border-destructive/40 bg-destructive-soft  '
            : 'border-border/70 bg-muted/20'
        }`}
      >
        <span className="text-[10px] text-muted-foreground truncate">Alertas</span>
        <span
          className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 font-mono text-[10px] font-bold ${
            totalAlertas > 0
              ? 'bg-destructive text-white'
              : 'bg-muted text-foreground'
          }`}
        >
          {totalAlertas > 0 ? <AlertTriangle className="h-2.5 w-2.5" /> : null}
          {totalAlertas}
        </span>
      </div>

      {/* KPI 3: Prontidão Estoque */}
      <div
        data-testid="exec-kpi-estoque"
        title={motivoEstoque}
        className="rounded-md border border-border/70 bg-muted/20 px-2.5 py-1 flex items-center justify-between gap-1.5 min-w-0"
      >
        <span className="text-[10px] text-muted-foreground truncate">Estoque</span>
        <span
          className={`inline-flex items-center gap-1 text-[10px] font-semibold whitespace-nowrap ${
            desbloqueado
              ? 'text-success-soft-foreground '
              : 'text-warning-soft-foreground '
          }`}
        >
          {desbloqueado ? <Unlock className="h-3 w-3" /> : <Lock className="h-3 w-3" />}
          {prontidaoLabel}
        </span>
      </div>

      {/* KPI 4: Valor NF */}
      <div
        data-testid="exec-kpi-valor"
        className="rounded-md border border-border/70 bg-muted/20 px-2.5 py-1 flex flex-col justify-center min-w-0"
      >
        <span className="text-[10px] text-muted-foreground truncate">Valor NF</span>
        <span className="font-mono text-[11px] font-bold tabular-nums text-foreground truncate">
          {formatMoneyBRL(valorTotalNf || 0)}
        </span>
      </div>
    </div>
  );
}
