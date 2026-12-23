import { Link } from 'react-router-dom';
import { cn } from '@/lib/utils';
import type { BIKpi } from '@/services/api/dashboard';
import { BIKpiVariacao } from './BIKpiVariacao';
import { BIAnimatedValue } from './BIAnimatedValue';
import { kpiLinkIcon } from './BIKpiCard';

type BIKpiHeroCardProps = {
  kpi: BIKpi;
  className?: string;
};

/**
 * KPI de destaque (hero) do painel BI, no padrão das faixas executivas do
 * Power BI: bloco petróleo em degradê, número branco em tipografia forte e o
 * ícone do domínio em marca d'água. É o número que abre o painel — o resto
 * dos indicadores vem nos cards claros ao lado/abaixo.
 */
export function BIKpiHeroCard({ kpi, className = '' }: BIKpiHeroCardProps) {
  const Icon = kpiLinkIcon(kpi.link ?? null);

  const inner = (
    <div className="relative flex min-w-0 items-center gap-5 sm:gap-6">
      <div
        className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-white/10 text-white ring-1 ring-white/15 sm:h-16 sm:w-16"
        aria-hidden
      >
        <Icon className="h-7 w-7 sm:h-8 sm:w-8" />
      </div>
      <div className="min-w-0">
        <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-white/60">
          {kpi.titulo}
        </p>
        <p className="mt-2 break-words text-4xl font-bold tabular-nums tracking-tight text-white sm:text-5xl">
          <BIAnimatedValue kpi={kpi} />
        </p>
        {kpi.subtitulo ? <p className="mt-2 text-sm text-white/70">{kpi.subtitulo}</p> : null}
        <BIKpiVariacao kpi={kpi} className="mt-3" />
      </div>
      <Icon
        className="pointer-events-none absolute -right-4 -top-8 h-36 w-36 text-white/[0.05]"
        aria-hidden
      />
    </div>
  );

  const cls = cn(
    'erp-card bi-rise group relative block min-w-0 overflow-hidden p-6 shadow-md sm:p-7 min-h-[140px]',
    'border-nexus-blue-strong bg-gradient-to-br from-nexus-blue-strong via-nexus-blue to-nexus-blue/90 text-white',
    kpi.link && 'cursor-pointer transition-shadow hover:shadow-lg',
    className,
  );

  if (kpi.link) {
    return (
      <Link to={kpi.link} className={cls} title={`Abrir: ${kpi.titulo}`}>
        {inner}
      </Link>
    );
  }
  return <div className={cls}>{inner}</div>;
}
