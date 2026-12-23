import { Link } from 'react-router-dom';
import {
  ArrowUpRight,
  BadgeCent,
  Boxes,
  CalendarClock,
  ClipboardCheck,
  FileSearch,
  PackageSearch,
  Truck,
  type LucideIcon,
} from 'lucide-react';
import type { BIKpi } from '@/services/api/dashboard';
import { cn } from '@/lib/utils';
import { BIKpiVariacao } from './BIKpiVariacao';
import { BIAnimatedValue } from './BIAnimatedValue';
import { BISparkline } from './BISparkline';
import { kpiTom, type KpiTom } from './dashboardBiConfig';

/**
 * Deriva um ícone de contexto a partir do link de destino do KPI.
 * O ícone comunica o domínio da métrica (vendas, fiscal, estoque etc.),
 * substituindo o visual "órfão" da seta genérica.
 */
export function kpiLinkIcon(link: string | null | undefined): LucideIcon {
  if (!link) return ArrowUpRight;
  if (link.startsWith('/pedidos-venda')) return ClipboardCheck;
  if (link.startsWith('/propostas')) return FileSearch;
  if (link.startsWith('/nfe-saida')) return CalendarClock;
  if (link.startsWith('/central-dfe') || link.startsWith('/nfe-entrada') || link.startsWith('/cte-entrada'))
    return FileSearch;
  if (link.startsWith('/produtos') || link.startsWith('/estoque')) return Boxes;
  if (link.startsWith('/pedidos-compra') || link.startsWith('/pc-')) return PackageSearch;
  if (link.startsWith('/expedicao') || link.startsWith('/romaneio')) return Truck;
  if (link.startsWith('/certificados') || link.startsWith('/certificado')) return ClipboardCheck;
  if (link.startsWith('/financeiro') || link.startsWith('/contas-a-') || link.startsWith('/titulos'))
    return BadgeCent;
  return ArrowUpRight;
}

const ICONE_TOM_CLS: Record<KpiTom, string> = {
  neutro: 'bg-nexus-blue/10 text-nexus-blue',
  positivo: 'bg-success-soft text-success-soft-foreground',
  alerta: 'bg-warning-soft text-warning-soft-foreground',
  erro: 'bg-destructive-soft text-destructive-soft-foreground',
};

type BIKpiCardProps = {
  kpi: BIKpi;
  /** Rótulo curto acima do título (ex.: nome do módulo, na faixa executiva). */
  eyebrow?: string;
  /**
   * Série real da mesma métrica do KPI (sparkline). Só é passada quando o
   * payload do módulo traz um gráfico que agrega exatamente este indicador —
   * ver KPI_SPARK_CHART em dashboardBiConfig.
   */
  spark?: number[];
};

/**
 * Card de KPI no padrão Power BI: rótulo pequeno em caixa alta, número grande
 * em tipografia forte, chip de variação vs período anterior e, quando existe
 * série real da métrica, a sparkline de tendência no rodapé do card.
 */
export function BIKpiCard({ kpi, eyebrow, spark }: BIKpiCardProps) {
  const Icon = kpiLinkIcon(kpi.link ?? null);
  const tom = kpiTom(kpi);

  const inner = (
    <div className="flex h-full min-w-0 flex-col">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          {eyebrow ? (
            <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-nexus-orange">
              {eyebrow}
            </p>
          ) : null}
          <p className="mt-0.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground line-clamp-2">
            {kpi.titulo}
          </p>
        </div>
        <span
          className={cn(
            'flex h-8 w-8 shrink-0 items-center justify-center rounded-lg',
            ICONE_TOM_CLS[tom],
          )}
          aria-hidden
        >
          <Icon className="h-4 w-4" />
        </span>
      </div>
      <p className="mt-2.5 break-words text-[28px] font-bold leading-none tabular-nums tracking-tight text-foreground">
        <BIAnimatedValue kpi={kpi} />
      </p>
      {kpi.subtitulo ? (
        <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{kpi.subtitulo}</p>
      ) : null}
      <div className="mt-auto pt-3">
        <BIKpiVariacao kpi={kpi} />
        {spark ? <BISparkline valores={spark} className="mt-2 h-9 w-full" /> : null}
      </div>
    </div>
  );

  const className =
    'erp-card bi-rise group min-w-0 p-5 min-h-[118px] transition-shadow ' +
    (kpi.link ? ' hover:shadow-md cursor-pointer' : '');

  if (kpi.link) {
    return (
      <Link to={kpi.link} className={className} title={`Abrir: ${kpi.titulo}`}>
        {inner}
      </Link>
    );
  }

  return <div className={className}>{inner}</div>;
}
