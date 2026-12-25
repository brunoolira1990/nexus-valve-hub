import { SeletorCompetencia, competenciaLabel } from '../contabil/ContabilPainelPage';

export { SeletorCompetencia, competenciaLabel };

export function competenciaAtual(): { ano: number; mes: number } {
  const hoje = new Date();
  return { ano: hoje.getFullYear(), mes: hoje.getMonth() + 1 };
}

export function StatusFiscalBadge({ status, label }: { status: string; label?: string }) {
  const classe =
    status === 'AUTORIZADO' || status === 'VALIDO' || status === 'ENCERRADO'
      ? 'bg-success-soft text-success-soft-foreground'
      : status === 'CANCELADO' || status === 'VENCIDO'
        ? 'bg-destructive-soft text-destructive-soft-foreground'
        : status === 'VENCENDO' || status === 'SEM_CERTIFICADO' || status === 'SEM_VALIDADE'
          ? 'bg-warning-soft text-warning-soft-foreground'
          : 'bg-muted text-muted-foreground';
  return (
    <span
      className={`inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${classe}`}
    >
      {label ?? status}
    </span>
  );
}

export const ROTULO_SITUACAO_CERTIFICADO: Record<string, string> = {
  VALIDO: 'Válido',
  VENCENDO: 'Vencendo em 30 dias',
  VENCIDO: 'Vencido',
  SEM_CERTIFICADO: 'Sem certificado',
  SEM_VALIDADE: 'Sem validade registrada',
};

export function chaveResumida(chave?: string | null): string {
  if (!chave) return '—';
  return chave.length > 14 ? `${chave.slice(0, 6)}…${chave.slice(-4)}` : chave;
}
