import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  XAxis,
  YAxis,
} from 'recharts';
import type { BIChart } from '@/services/api/dashboard';
import { ChartContainer, ChartTooltip } from '@/components/ui/chart';
import { chartRowsFromChart, hasChartData } from '@/lib/biChartData';
import { BI_CHART_COLORS, formatBiMoeda, formatBiNumero } from './biFormat';
import { BIEmptyChart } from './BIEmptyChart';
import { cn } from '@/lib/utils';
import { useContext } from 'react';
import { UNSAFE_NavigationContext } from 'react-router-dom';
import { prefersReducedMotion } from '@/hooks/useAnimatedNumber';

export type BIPontoSelecionado = { label: string; valor: number };

type BIStatusChartProps = {
  chart: BIChart;
  className?: string;
  emptyTitle?: string;
  emptyMessage?: string;
  /**
   * Rótulo em destaque cruzado (cross-filter estilo Power BI): pontos com
   * outro rótulo ficam esmaecidos neste e nos demais gráficos da página.
   */
  highlightLabel?: string | null;
  /**
   * Quando presente, o clique num ponto SELECIONA o rótulo para destaque
   * cruzado em vez de navegar (o drill-down para a lista fica no link
   * "Ver detalhes" do card). Sem a prop, o clique mantém o drill-down.
   */
  onPointSelect?: (ponto: BIPontoSelecionado) => void;
};

const DEFAULT_CHART_CLASS = 'min-h-[240px] sm:min-h-[280px] h-[280px] sm:h-[320px] w-full min-w-0 aspect-auto';

const PETROL = 'hsl(var(--nexus-blue))';

/** Eixo de valores compacto (1,2 mil / 3,4 mi) — leitura executiva, sem ruído. */
function compactTick(value: number): string {
  return new Intl.NumberFormat('pt-BR', {
    notation: 'compact',
    maximumFractionDigits: 1,
  }).format(Number(value) || 0);
}

/** Rótulos "MM/AAAA" = série temporal mensal (uma só cor, padrão Power BI). */
function isSerieMensal(rows: { name: string }[]): boolean {
  return rows.length > 1 && rows.every((r) => /^\d{2}\/\d{4}$/.test(r.name));
}

type TooltipEntry = {
  name?: string;
  value?: number | string;
  payload?: { name?: string; value?: number };
};

/**
 * Tooltip rico dos gráficos: nome da categoria, valor formatado (R$ quando o
 * gráfico é monetário) e, na rosca, a fatia percentual do total. A API não
 * entrega o período anterior por ponto, então não há comparação aqui — só o
 * valor real do ponto.
 */
function BIChartTooltip({
  active,
  payload,
  isMoeda,
  total,
}: {
  active?: boolean;
  payload?: TooltipEntry[];
  isMoeda: boolean;
  total?: number;
}) {
  if (!active || !payload || payload.length === 0) return null;
  const item = payload[0];
  const nome = item?.name ?? item?.payload?.name ?? '';
  const valor = Number(item?.value ?? item?.payload?.value) || 0;
  const pct = total && total > 0 ? (valor / total) * 100 : null;
  return (
    <div className="min-w-[124px] rounded-xl border border-border/60 bg-card px-3 py-2 shadow-xl">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
        {nome}
      </p>
      <p className="mt-0.5 text-base font-bold tabular-nums text-foreground">
        {isMoeda ? formatBiMoeda(valor) : formatBiNumero(valor)}
      </p>
      {pct !== null ? (
        <p className="mt-0.5 text-[11px] tabular-nums text-muted-foreground">
          {pct.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}% do total
        </p>
      ) : null}
    </div>
  );
}

export function BIStatusChart({
  chart,
  className,
  emptyTitle,
  emptyMessage,
  highlightLabel,
  onPointSelect,
}: BIStatusChartProps) {
  // Sem useNavigate: o gráfico também renderiza fora de Router (testes/embeds)
  // e o drill-down só navega quando há contexto de navegação.
  const navigation = useContext(UNSAFE_NavigationContext);
  const rows = chartRowsFromChart(chart);
  const isMoeda = /\(R\$\)/.test(chart.titulo);
  const reduced = prefersReducedMotion();
  const anim = {
    isAnimationActive: !reduced,
    animationDuration: 600,
    animationEasing: 'ease-out' as const,
  };

  // Clique num ponto: com cross-filter ativo na página, seleciona o rótulo;
  // sem ele, drill-down para a lista (link do ponto ou do gráfico).
  const handlePoint = (row: { name?: string; value?: number; link?: string; payload?: { name?: string; value?: number; link?: string } }) => {
    if (onPointSelect) {
      const label = row?.name ?? row?.payload?.name;
      if (label) {
        onPointSelect({ label, valor: Number(row?.value ?? row?.payload?.value) || 0 });
      }
      return;
    }
    const destino = row?.link || row?.payload?.link || chart.link;
    if (destino) navigation?.navigator?.push(destino);
  };
  const cursor =
    onPointSelect || chart.link || rows.some((r) => r.link) ? 'cursor-pointer' : undefined;

  /** Opacidade do ponto com o destaque cruzado (1 = normal/destacado). */
  const opacidade = (name: string) =>
    highlightLabel && name !== highlightLabel ? 0.22 : 1;

  if (!hasChartData(rows)) {
    return (
      <BIEmptyChart
        title={emptyTitle ?? 'Sem dados no período'}
        message={emptyMessage ?? `Não há dados para exibir em «${chart.titulo}».`}
      />
    );
  }

  const config = Object.fromEntries(
    rows.map((r, i) => [
      r.name,
      { label: r.name, color: BI_CHART_COLORS[i % BI_CHART_COLORS.length] },
    ]),
  );

  const heightClass = cn(DEFAULT_CHART_CLASS, className);

  if (chart.tipo === 'line') {
    const gradientId = `bi-area-${String(chart.id).replace(/[^a-zA-Z0-9_-]/g, '')}`;
    return (
      <ChartContainer config={config} className={heightClass}>
        <AreaChart data={rows} margin={{ top: 12, right: 12, left: 4, bottom: 8 }}>
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={PETROL} stopOpacity={0.26} />
              <stop offset="100%" stopColor={PETROL} stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="name" tickLine={false} axisLine={false} fontSize={11} tickMargin={8} />
          <YAxis
            tickLine={false}
            axisLine={false}
            fontSize={11}
            width={52}
            tickFormatter={compactTick}
          />
          <ChartTooltip content={<BIChartTooltip isMoeda={isMoeda} />} />
          <Area
            type="monotone"
            dataKey="value"
            stroke={PETROL}
            strokeWidth={2.5}
            fill={`url(#${gradientId})`}
            dot={{ r: 3 }}
            activeDot={{ r: 5 }}
            className={cursor}
            onClick={(d) => handlePoint(d as { link?: string; payload?: { link?: string } })}
            {...anim}
          />
        </AreaChart>
      </ChartContainer>
    );
  }

  if (chart.tipo === 'donut') {
    const total = rows.reduce((acc, r) => acc + (Number(r.value) || 0), 0);
    return (
      <div className={cn('flex flex-col', heightClass)}>
        <ChartContainer config={config} className="min-h-0 w-full min-w-0 flex-1">
          <PieChart>
            <ChartTooltip content={<BIChartTooltip isMoeda={isMoeda} total={total} />} />
            <Pie
              data={rows}
              dataKey="value"
              nameKey="name"
              innerRadius="52%"
              outerRadius="80%"
              paddingAngle={2}
              className={cursor}
              onClick={(d) => handlePoint(d as { name?: string; value?: number; payload?: { name?: string; value?: number; link?: string } })}
              {...anim}
            >
              {rows.map((r, i) => (
                <Cell
                  key={i}
                  fill={BI_CHART_COLORS[i % BI_CHART_COLORS.length]}
                  fillOpacity={opacidade(r.name)}
                />
              ))}
            </Pie>
          </PieChart>
        </ChartContainer>
        <ul className="flex flex-wrap justify-center gap-x-4 gap-y-1 px-2 pb-1 pt-2" aria-label={`Legenda de ${chart.titulo}`}>
          {rows.map((r, i) => (
            <li
              key={r.name}
              className={cn(
                'inline-flex items-center gap-1.5 text-[11px] text-muted-foreground transition-opacity',
                highlightLabel && r.name !== highlightLabel && 'opacity-40',
              )}
            >
              <span
                className="h-2 w-2 shrink-0 rounded-full"
                style={{ background: BI_CHART_COLORS[i % BI_CHART_COLORS.length] }}
                aria-hidden
              />
              <span>{r.name}</span>
              <span className="font-semibold tabular-nums text-foreground">
                {formatBiNumero(r.value)}
              </span>
              {total > 0 ? (
                <span className="tabular-nums">
                  ({((Number(r.value) / total) * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%)
                </span>
              ) : null}
            </li>
          ))}
        </ul>
      </div>
    );
  }

  const serieMensal = isSerieMensal(rows);

  return (
    <ChartContainer config={config} className={heightClass}>
      <BarChart data={rows} margin={{ top: 12, right: 12, left: 4, bottom: 48 }}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis
          dataKey="name"
          tickLine={false}
          axisLine={false}
          fontSize={10}
          interval="preserveStartEnd"
          angle={-28}
          textAnchor="end"
          height={64}
        />
        <YAxis
          tickLine={false}
          axisLine={false}
          fontSize={11}
          width={52}
          tickFormatter={compactTick}
        />
        <ChartTooltip
          content={<BIChartTooltip isMoeda={isMoeda} />}
          cursor={{ fill: 'hsl(var(--nexus-blue) / 0.07)' }}
        />
        <Bar
          dataKey="value"
          radius={[6, 6, 0, 0]}
          className={cursor}
          onClick={(d) => handlePoint(d as { name?: string; value?: number; payload?: { name?: string; value?: number; link?: string } })}
          {...anim}
        >
          {rows.map((r, i) => (
            <Cell
              key={i}
              fill={serieMensal ? PETROL : BI_CHART_COLORS[i % BI_CHART_COLORS.length]}
              fillOpacity={opacidade(r.name)}
            />
          ))}
        </Bar>
      </BarChart>
    </ChartContainer>
  );
}
