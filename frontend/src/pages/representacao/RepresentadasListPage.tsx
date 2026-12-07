import { useNavigate } from 'react-router-dom';
import { Pencil, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { PageHeader } from '@/components/PageHeader';
import { PaginationControls } from '@/components/list/PaginationControls';
import { EmptyState, ErrorState } from '@/components/list/ListStates';
import { DataTable, DataTableShell } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { TableSkeleton } from '@/components/nexus/Skeleton';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { apiErrorMessage } from '@/services/api/config';
import { representadasService } from '@/services/api/representacao';
import type { EmpresaRepresentada } from '@/types/representacao';

const RepresentadasListPage = () => {
  const navigate = useNavigate();
  const {
    items,
    count,
    page,
    pageSize,
    totalPages,
    search,
    setSearch,
    setPage,
    setPageSize,
    loading,
    error,
    reload,
  } = usePaginatedList<EmpresaRepresentada>({
    fetchPage: representadasService.listPaginated,
  });

  const handleDelete = async (rep: EmpresaRepresentada) => {
    if (!confirm(`Excluir a empresa representada "${rep.razao_social}"?`)) return;
    try {
      await representadasService.delete(rep.id);
      toast.success('Empresa representada excluída.');
      void reload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  return (
    <div>
      <PageHeader
        title="Empresas Representadas"
        description="Cadastro de empresas representadas, filiais autorizadas e contatos para representação comercial."
        onAdd={() => navigate('/representacao/representadas/nova')}
        addLabel="Nova representada"
        searchValue={search}
        onSearch={setSearch}
      />

      {error ? <ErrorState onRetry={() => void reload()} /> : null}
      {loading ? <TableSkeleton rows={6} cols={7} /> : null}

      {!loading && !error ? (
        <DataTableShell>
          <DataTable>
            <thead>
              <tr>
                <th>Razão Social</th>
                <th>CNPJ</th>
                <th>Cidade/UF</th>
                <th>Filiais</th>
                <th>Contratos</th>
                <th>Status</th>
                <th className="w-24">Ações</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={7}>
                    <EmptyState
                      message="Nenhuma empresa representada cadastrada."
                      actionLabel="Nova representada"
                      onAction={() => navigate('/representacao/representadas/nova')}
                    />
                  </td>
                </tr>
              ) : (
                items.map((rep) => (
                  <tr key={rep.id}>
                    <td>
                      <div className="font-medium">{rep.razao_social}</div>
                      {rep.nome_fantasia ? (
                        <div className="text-xs text-muted-foreground">{rep.nome_fantasia}</div>
                      ) : null}
                    </td>
                    <td className="font-mono text-xs">{rep.cnpj}</td>
                    <td>{rep.cidade && rep.uf ? `${rep.cidade}/${rep.uf}` : rep.cidade || rep.uf || '—'}</td>
                    <td>{rep.total_filiais_autorizadas ?? 0}</td>
                    <td>{rep.total_contratos ?? 0}</td>
                    <td>
                      <StatusBadge status={rep.ativo ? 'Ativo' : 'Inativo'} />
                    </td>
                    <td>
                      <div className="flex gap-1">
                        <button
                          type="button"
                          onClick={() => navigate(`/representacao/representadas/${rep.id}`)}
                          className="erp-btn-ghost erp-btn-sm"
                          title="Editar"
                        >
                          <Pencil className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(rep)}
                          className="erp-btn-ghost erp-btn-sm text-destructive"
                          title="Excluir"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </DataTable>
          {count > 0 ? (
            <PaginationControls
              page={page}
              pageSize={pageSize}
              count={count}
              totalPages={totalPages}
              onPageChange={setPage}
              onPageSizeChange={setPageSize}
            />
          ) : null}
        </DataTableShell>
      ) : null}
    </div>
  );
};

export default RepresentadasListPage;
