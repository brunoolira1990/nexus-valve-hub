import type { ReactNode } from 'react';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState, ErrorState, LoadingState } from './PageStates';

export interface ReportShellProps {
  title: string;
  description?: string;
  actions?: ReactNode;
  exportActions?: ReactNode;
  filters?: ReactNode;
  periodLabel?: ReactNode;
  summary?: ReactNode;
  loading?: boolean;
  error?: string | null;
  empty?: boolean;
  emptyMessage?: string;
  onRetry?: () => void;
  children?: ReactNode;
  className?: string;
}

/**
 * Anatomia oficial de relatório: filtros e período sempre visíveis,
 * exportação junto das ações e estados completos antes da tabela analítica.
 */
export function ReportShell({
  title,
  description,
  actions,
  exportActions,
  filters,
  periodLabel,
  summary,
  loading = false,
  error,
  empty = false,
  emptyMessage = 'Nenhum dado encontrado para os filtros selecionados.',
  onRetry,
  children,
  className,
}: ReportShellProps) {
  const headerActions = actions || exportActions ? (
    <div className="flex flex-wrap items-center gap-2">
      {exportActions}
      {actions}
    </div>
  ) : undefined;

  return (
    <div className={className}>
      <PageHeader title={title} description={description} actions={headerActions} />
      {filters}
      {periodLabel ? (
        <p className="mb-3.5 text-sm text-muted-foreground">
          Período: <span className="font-medium text-foreground">{periodLabel}</span>
        </p>
      ) : null}
      {summary ? <div className="mb-3.5 grid gap-3.5 sm:grid-cols-2 xl:grid-cols-3">{summary}</div> : null}
      {loading ? <LoadingState variant="table" /> : null}
      {!loading && error ? <ErrorState message={error} onRetry={onRetry} /> : null}
      {!loading && !error && empty ? (
        <div className="nexus-card">
          <EmptyState message={emptyMessage} />
        </div>
      ) : null}
      {!loading && !error && !empty ? children : null}
    </div>
  );
}
