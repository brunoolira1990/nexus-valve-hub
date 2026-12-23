import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpRight, BarChart3, ChevronDown, TrendingUp } from 'lucide-react';
import type { BIChart } from '@/services/api/dashboard';
import { hasChartData, chartRowsFromChart } from '@/lib/biChartData';
import { cn } from '@/lib/utils';
import { BIStatusChart, type BIPontoSelecionado } from './BIStatusChart';
import { formatBiMoeda, formatBiNumero } from './biFormat';

const CHART_WRAPPER_CLASS = 'w-full min-w-0 min-h-[280px] h-[320px]';

/**
 * Card de gráfico no padrão Power BI: título com ícone do tipo de visual,
 * link de drill-down para a lista e a tabela de dados do próprio gráfico
 * expansível no rodapé (o "ver dados" do visual — mesmos números, sem API nova).
 */
export function BIChartCard({
  chart,
  emptyTitle,
  emptyMessage,
  highlightLabel,
  onPointSelect,
}: {
  chart: BIChart;
  emptyTitle?: string;
  emptyMessage?: string;
  /** Cross-filter da página (Power BI): rótulo destacado nos gráficos. */
  highlightLabel?: string | null;
  /** Clique num ponto seleciona o rótulo para destaque cruzado. */
  onPointSelect?: (ponto: BIPontoSelecionado) => void;
}) {
  const [showData, setShowData] = useState(false);
  const rows = chartRowsFromChart(chart);
  const canRenderChart = hasChartData(rows);
  const isMoeda = /\(R\$\)/.test(chart.titulo);
  const TipoIcone = chart.tipo === 'line' ? TrendingUp : BarChart3;
  const dadosId = `bi-chart-dados-${String(chart.id).replace(/[^a-zA-Z0-9_-]/g, '')}`;

  return (
    <div className="erp-card bi-rise flex min-w-0 flex-col overflow-visible p-5 transition-shadow hover:shadow-md">
      <div className="mb-1 flex items-center justify-between gap-2">
        <h3 className="flex min-w-0 items-center gap-2 text-sm font-semibold tracking-tight text-foreground">
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-nexus-blue to-nexus-blue-strong text-white shadow-sm">
            <TipoIcone className="h-4 w-4" aria-hidden />
          </span>
          <span className="truncate">{chart.titulo}</span>
        </h3>
        {chart.link ? (
          <Link
            to={chart.link}
            className="inline-flex shrink-0 items-center gap-0.5 rounded text-xs font-medium text-nexus-blue hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            Ver detalhes
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden />
          </Link>
        ) : null}
      </div>
      <div className={CHART_WRAPPER_CLASS}>
        <BIStatusChart
          chart={canRenderChart ? chart : { ...chart, dados: [] }}
          emptyTitle={emptyTitle}
          emptyMessage={emptyMessage}
          className="min-h-[280px] h-[320px] w-full min-w-0 aspect-auto"
          highlightLabel={highlightLabel}
          onPointSelect={onPointSelect}
        />
      </div>
      {canRenderChart ? (
        <div className="mt-3 border-t border-border/60 pt-3">
          <button
            type="button"
            aria-expanded={showData}
            aria-controls={dadosId}
            onClick={() => setShowData((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded text-xs font-medium text-nexus-blue hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <ChevronDown
              className={cn('h-3.5 w-3.5 transition-transform', showData && 'rotate-180')}
              aria-hidden
            />
            {showData ? 'Ocultar dados' : 'Ver dados da tabela'}
          </button>
          {showData ? (
            <div id={dadosId} className="mt-2 max-h-56 overflow-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border/60 text-left">
                    <th className="py-1.5 pr-3 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                      Categoria
                    </th>
                    <th className="py-1.5 text-right text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                      Valor
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr
                      key={r.name}
                      className={cn(
                        'border-b border-border/40 last:border-0',
                        highlightLabel && r.name === highlightLabel && 'bg-nexus-blue/5 font-semibold',
                        highlightLabel && r.name !== highlightLabel && 'opacity-50',
                      )}
                    >
                      <td className="py-1.5 pr-3 text-foreground">{r.name}</td>
                      <td className="py-1.5 text-right font-medium tabular-nums text-foreground">
                        {isMoeda ? formatBiMoeda(r.value) : formatBiNumero(r.value)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
