import type { ReactNode } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Plus } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { NexusButton } from '@/components/nexus';
import { SearchInput } from '@/components/nexus/inputs';
import { DataTableShell } from '@/components/nexus/DataTable';
import { PaginationControls } from '@/components/list/PaginationControls';
import { EmptyState, ErrorState, LoadingState } from './PageStates';

export interface ListPagination {
  page: number;
  pageSize: number;
  count: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (size: number) => void;
}

export interface ListPageShellProps {
  title: string;
  description?: string;
  actions?: ReactNode;
  searchValue?: string;
  onSearch?: (value: string) => void;
  searchPlaceholder?: string;
  onAdd?: () => void;
  addLabel?: string;
  filters?: ReactNode;
  /** Cartões KPI/resumo acima da toolbar (grade 3 colunas do protótipo). */
  summary?: ReactNode;
  loading?: boolean;
  error?: string | null;
  empty?: boolean;
  emptyTitle?: string;
  emptyMessage?: string;
  emptyActionLabel?: string;
  onEmptyAction?: () => void;
  onRetry?: () => void;
  pagination?: ListPagination;
  children?: ReactNode;
  className?: string;
}

/**
 * Lista do protótipo: título + ação primária, abas do módulo, KPI (quando
 * houver), toolbar com busca e chips de filtro, cartão da tabela e paginação.
 */
export function ListPageShell({
  title,
  description,
  actions,
  searchValue,
  onSearch,
  searchPlaceholder,
  onAdd,
  addLabel = 'Novo',
  filters,
  summary,
  loading = false,
  error,
  empty = false,
  emptyTitle,
  emptyMessage,
  emptyActionLabel,
  onEmptyAction,
  onRetry,
  pagination,
  children,
  className,
}: ListPageShellProps) {
  // Bruno 25/12: lista aberta a partir de um cadastro chega filtrada na
  // entidade — o chip mostra o filtro e permite limpar.
  const location = useLocation();
  const paramsEntidade = new URLSearchParams(location.search);
  const filtroEntidade =
    (paramsEntidade.get('cliente_id') && 'Cliente') ||
    (paramsEntidade.get('fornecedor_id') && 'Fornecedor') ||
    (paramsEntidade.get('transportadora_id') && 'Transportadora') ||
    null;

  const headerActions = actions ?? (onAdd ? (
    <NexusButton type="button" variant="primary" onClick={onAdd} className="shrink-0">
      <Plus className="h-4 w-4" aria-hidden />
      {addLabel}
    </NexusButton>
  ) : undefined);

  return (
    <div className={className}>
      <PageHeader title={title} description={description} actions={headerActions} />
      {filtroEntidade ? (
        <div className="mb-4 flex flex-wrap items-center gap-2" data-testid="filtro-entidade-chip">
          <span className="rounded-full bg-primary/10 px-3 py-1 text-sm font-medium text-primary">
            Filtrado por {filtroEntidade.toLowerCase()} do cadastro
          </span>
          <Link to={location.pathname} className="text-sm font-medium text-primary hover:underline">
            Limpar filtro
          </Link>
        </div>
      ) : null}

      {summary ? <div className="mb-3.5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">{summary}</div> : null}

      {onSearch || filters ? (
        <div className="mb-3.5 flex flex-wrap items-center gap-2.5">
          {onSearch ? (
            <SearchInput
              value={searchValue}
              onChange={onSearch}
              placeholder={searchPlaceholder}
              className="min-w-0 flex-1 basis-60"
            />
          ) : null}
          {filters ? (
            <div className="flex flex-wrap items-center gap-2 [&>button]:nexus-chip [&_select]:h-10 [&_select]:rounded-full [&_select]:border [&_select]:border-border [&_select]:bg-card [&_select]:px-3.5 [&_select]:text-[13.5px] [&_select]:font-semibold [&_select]:text-muted-foreground">
              {filters}
            </div>
          ) : null}
        </div>
      ) : null}

      <DataTableShell>
        {loading ? <LoadingState variant="table" /> : null}
        {!loading && error ? (
          <div className="p-5">
            <ErrorState message={error} onRetry={onRetry} />
          </div>
        ) : null}
        {!loading && !error && empty ? (
          <EmptyState
            title={emptyTitle}
            message={emptyMessage}
            actionLabel={emptyActionLabel}
            onAction={onEmptyAction}
          />
        ) : null}
        {!loading && !error && !empty ? children : null}
        {!loading && !error && pagination && pagination.count > 0 ? (
          <PaginationControls {...pagination} />
        ) : null}
      </DataTableShell>
    </div>
  );
}
