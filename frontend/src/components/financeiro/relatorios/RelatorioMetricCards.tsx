import { formatMoneyBRL } from '@/lib/money';
import type { RelatorioMetrica } from '@/services/api/financeiro';

export type RelatorioCardItem = {
  titulo: string;
  metrica?: RelatorioMetrica | number;
  valor?: string;
  subtitulo?: string;
  tone?: 'receber' | 'pagar' | 'neutro' | 'alerta';
};

function toneClass(tone?: string) {
  if (tone === 'receber') return 'border-success/40 bg-success-soft';
  if (tone === 'pagar') return 'text-warning text-warning dark:text-warning';
  if (tone === 'alerta') return 'border-warning/40 bg-warning-soft';
  return 'border-border bg-card';
}

export function RelatorioMetricCards({ cards }: { cards: RelatorioCardItem[] }) {
  if (!cards.length) return null;
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4 gap-3 mb-6">
      {cards.map((c) => {
        const valor =
          c.valor ??
          (typeof c.metrica === 'number'
            ? String(c.metrica)
            : c.metrica
              ? formatMoneyBRL(c.metrica.valor)
              : '—');
        const qtd = typeof c.metrica === 'object' && c.metrica ? c.metrica.quantidade : undefined;
        return (
          <div key={c.titulo} className={`erp-card p-4 border ${toneClass(c.tone)}`}>
            <p className="text-xs text-muted-foreground uppercase tracking-wide">{c.titulo}</p>
            <p className="text-xl font-bold tabular-nums mt-1">{valor}</p>
            {qtd !== undefined && qtd > 0 ? (
              <p className="text-xs text-muted-foreground mt-1">{qtd} título(s)</p>
            ) : null}
            {c.subtitulo ? <p className="text-xs text-muted-foreground mt-1">{c.subtitulo}</p> : null}
          </div>
        );
      })}
    </div>
  );
}
