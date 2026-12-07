import {
  classificarStatusVigencia,
  type StatusVigencia,
} from '@/services/api/reforma2027';

const STYLES: Record<StatusVigencia, string> = {
  ATIVA: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400 border-emerald-500/30',
  FUTURA: 'bg-blue-500/15 text-blue-700 dark:text-blue-400 border-blue-500/30',
  EXPIRADA: 'bg-muted text-muted-foreground border-border',
  BASE_SEM_DATA: 'bg-slate-500/15 text-slate-700 dark:text-slate-300 border-slate-500/30',
};

const LABELS: Record<StatusVigencia, string> = {
  ATIVA: 'Vigente',
  FUTURA: 'Futura',
  EXPIRADA: 'Expirada',
  BASE_SEM_DATA: 'Base',
};

export function formatarJanelaVigencia(
  inicio?: string | null,
  fim?: string | null,
): string {
  const ini = (inicio || '').trim();
  const f = (fim || '').trim();
  if (!ini && !f) return 'Sem data (base)';
  return `${ini || '∞'} → ${f || 'aberto'}`;
}

export function VigenciaStatusBadge({
  inicio,
  fim,
  dataRef,
  mostrarJanela = false,
}: {
  inicio?: string | null;
  fim?: string | null;
  dataRef?: string;
  mostrarJanela?: boolean;
}) {
  const ref = dataRef || new Date().toISOString().slice(0, 10);
  const st = classificarStatusVigencia(inicio ?? null, fim ?? null, ref);
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <span
        className={`inline-flex rounded border px-1.5 py-0.5 text-[10px] font-semibold ${STYLES[st]}`}
        data-testid={`vigencia-badge-${st}`}
      >
        {LABELS[st]}
      </span>
      {mostrarJanela ? (
        <span className="font-mono text-[11px] text-muted-foreground">
          {formatarJanelaVigencia(inicio, fim)}
        </span>
      ) : null}
    </span>
  );
}
