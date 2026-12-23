import { useId } from 'react';
import { Area, AreaChart, ResponsiveContainer } from 'recharts';

type BISparklineProps = {
  /** Série numérica real (ex.: valores mensais do gráfico do próprio módulo). */
  valores: number[];
  /** Cor da linha/área. Padrão: petróleo Nexus. */
  cor?: string;
  className?: string;
};

/**
 * Mini-gráfico de tendência (sparkline) no padrão Power BI: sem eixos, só a
 * forma da série. Renderiza SOMENTE com série real de pelo menos 2 pontos e
 * algum valor positivo — sem série, não desenha nada: tendência não se inventa.
 */
export function BISparkline({
  valores,
  cor = 'hsl(var(--nexus-blue))',
  className = '',
}: BISparklineProps) {
  const gradientId = `bi-spark-${useId().replace(/:/g, '')}`;
  if (!valores || valores.length < 2 || !valores.some((v) => v > 0)) return null;

  const data = valores.map((valor, i) => ({ i, valor }));

  return (
    <div className={className} aria-hidden>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 2, right: 0, left: 0, bottom: 2 }}>
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={cor} stopOpacity={0.3} />
              <stop offset="100%" stopColor={cor} stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <Area
            type="monotone"
            dataKey="valor"
            stroke={cor}
            strokeWidth={1.8}
            fill={`url(#${gradientId})`}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
