import { Link } from 'react-router-dom';
import { ArrowUpRight } from 'lucide-react';
import type { BIChart } from '@/services/api/dashboard';
import { hasChartData, chartRowsFromChart } from '@/lib/biChartData';
import { BIStatusChart } from './BIStatusChart';

const CHART_WRAPPER_CLASS = 'w-full min-w-0 min-h-[280px] h-[320px]';

export function BIChartCard({
  chart,
  emptyTitle,
  emptyMessage,
}: {
  chart: BIChart;
  emptyTitle?: string;
  emptyMessage?: string;
}) {
  const rows = chartRowsFromChart(chart);
  const canRenderChart = hasChartData(rows);

  return (
    <div className="erp-card p-5 flex flex-col min-w-0 overflow-visible">
      <div className="mb-1 flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-foreground">{chart.titulo}</h3>
        {chart.link ? (
          <Link
            to={chart.link}
            className="inline-flex shrink-0 items-center gap-0.5 text-xs font-medium text-nexus-blue hover:underline"
          >
            Ver detalhes
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden />
          </Link>
        ) : null}
      </div>
      <div className={CHART_WRAPPER_CLASS}>
        {canRenderChart ? (
          <BIStatusChart
            chart={chart}
            emptyTitle={emptyTitle}
            emptyMessage={emptyMessage}
            className="min-h-[280px] h-[320px] w-full min-w-0 aspect-auto"
          />
        ) : (
          <BIStatusChart
            chart={{ ...chart, dados: [] }}
            emptyTitle={emptyTitle}
            emptyMessage={emptyMessage}
            className="min-h-[280px] h-[320px] w-full min-w-0"
          />
        )}
      </div>
    </div>
  );
}
