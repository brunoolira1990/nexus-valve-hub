import { SeletorCompetencia, competenciaLabel } from '../contabil/ContabilPainelPage';

export { SeletorCompetencia, competenciaLabel };

export const ROTULO_TIPO_DOC: Record<string, string> = {
  nfe_saida: 'NF-e saída',
  nfe_saida_cancelada: 'NF-e saída cancelada',
  nfe_entrada: 'NF-e entrada',
  nfe_entrada_cancelada: 'NF-e entrada cancelada',
  cte: 'CT-e',
  cte_cancelado: 'CT-e cancelado',
  nfse: 'NFS-e',
  nfse_cancelada: 'NFS-e cancelada',
};

export function rotuloTipoDoc(tipo: string): string {
  return ROTULO_TIPO_DOC[tipo] ?? tipo;
}

export function StatusContadorBadge({
  status,
  label,
  vencido = false,
}: {
  status: string;
  label: string;
  vencido?: boolean;
}) {
  const classe = vencido
    ? 'bg-destructive-soft text-destructive-soft-foreground'
    : status === 'CONCLUIDO' || status === 'ENTREGUE' || status === 'VALIDADO'
      ? 'bg-success-soft text-success-soft-foreground'
      : status === 'EM_ANDAMENTO' || status === 'GERADO'
        ? 'bg-info-soft text-info-soft-foreground'
        : status === 'NAO_APLICAVEL'
          ? 'bg-muted text-muted-foreground'
          : 'bg-warning-soft text-warning-soft-foreground';
  return (
    <span
      className={`inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${classe}`}
    >
      {vencido ? `${label} · vencido` : label}
    </span>
  );
}

export function competenciaAnterior(): { ano: number; mes: number } {
  const hoje = new Date();
  const d = new Date(hoje.getFullYear(), hoje.getMonth() - 1, 1);
  return { ano: d.getFullYear(), mes: d.getMonth() + 1 };
}
