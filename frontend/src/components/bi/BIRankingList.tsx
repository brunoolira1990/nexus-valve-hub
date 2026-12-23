import { Link } from 'react-router-dom';
import type { BIRanking } from '@/services/api/dashboard';
import { formatRankingValor } from './biFormat';
import { BIEmptyState } from './BIEmptyState';
import { cn } from '@/lib/utils';

/**
 * Ranking no padrão Power BI: posição numerada, valor em destaque e barra
 * proporcional ao maior item (o 1º lugar em laranja Nexus, os demais em
 * petróleo) — leitura de "quem lidera" em um relance.
 */
export function BIRankingList({
  ranking,
  valorFormato,
  highlightLabel,
}: {
  ranking: BIRanking;
  valorFormato?: string;
  /** Destaque cruzado (cross-filter): item com este rótulo ganha anel; os demais esmaecem. */
  highlightLabel?: string | null;
}) {
  if (!ranking.itens.length) {
    return (
      <div className="erp-card bi-rise p-5">
        <h3 className="text-sm font-semibold mb-3">{ranking.titulo}</h3>
        <BIEmptyState message="Nenhum item no ranking." />
      </div>
    );
  }

  const max = Math.max(...ranking.itens.map((i) => Number(i.valor) || 0), 1);

  return (
    <div className="erp-card bi-rise p-5 h-full">
      <h3 className="text-sm font-semibold tracking-tight text-foreground mb-4">{ranking.titulo}</h3>
      <ul className="space-y-3.5">
        {ranking.itens.map((item, idx) => {
          const pct = Math.min(100, ((Number(item.valor) || 0) / max) * 100);
          const row = (
            <>
              <div className="flex items-center justify-between gap-2 text-sm">
                <span className="flex min-w-0 items-center gap-2">
                  <span
                    className={cn(
                      'flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-bold tabular-nums',
                      idx === 0
                        ? 'bg-nexus-orange/15 text-nexus-orange-strong'
                        : 'bg-nexus-blue/10 text-nexus-blue',
                    )}
                    aria-hidden
                  >
                    {idx + 1}
                  </span>
                  <span className="font-medium text-foreground truncate">{item.label}</span>
                </span>
                <span className="font-semibold tabular-nums text-foreground shrink-0">
                  {formatRankingValor(item.valor, valorFormato)}
                </span>
              </div>
              <div className="mt-1.5 h-1.5 rounded-full bg-muted overflow-hidden">
                <div
                  className={cn(
                    'h-full rounded-full transition-all',
                    idx === 0 ? 'bg-nexus-orange' : 'bg-nexus-blue',
                  )}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </>
          );
          return (
            <li
              key={`${item.label}-${idx}`}
              className={cn(
                'rounded-lg transition-opacity',
                highlightLabel && item.label === highlightLabel && 'ring-1 ring-nexus-blue/40 bg-nexus-blue/5 px-2 py-1.5 -mx-2',
                highlightLabel && item.label !== highlightLabel && 'opacity-50',
              )}
            >
              {item.link ? (
                <Link to={item.link} className="block hover:opacity-90">
                  {row}
                </Link>
              ) : (
                row
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
