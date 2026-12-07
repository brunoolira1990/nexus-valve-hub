import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Eye, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { PageHeader } from '@/components/PageHeader';
import { FilterBar } from '@/components/list/FilterBar';
import { PaginationControls } from '@/components/list/PaginationControls';
import { EmptyState, ErrorState } from '@/components/list/ListStates';
import { DataTable, DataTableShell } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { TableSkeleton } from '@/components/nexus/Skeleton';
import { RepresentadaSearchSelect } from '@/components/representacao/RepresentacaoEntitySelects';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { apiErrorMessage } from '@/services/api/config';
import { contratosRepresentacaoService } from '@/services/api/representacao';
import type { ContratoRepresentacao, EmpresaRepresentada } from '@/types/representacao';

const STATUS_OPTIONS = [
  { value: 'RASCUNHO', label: 'Rascunho' },
  { value: 'ATIVO', label: 'Ativo' },
  { value: 'SUSPENSO', label: 'Suspenso' },
  { value: 'ENCERRADO', label: 'Encerrado' },
];

const ContratosListPage = () => {
  const navigate = useNavigate();
  const [selectedRepresentada, setSelectedRepresentada] = useState<EmpresaRepresentada | null>(null);
  const {
    items,
    count,
    page,
    pageSize,
    totalPages,
    search,
    setSearch,
    filters,
    setFilter,
    setPage,
    setPageSize,
    loading,
    error,
    reload,
  } = usePaginatedList<ContratoRepresentacao>({
    fetchPage: contratosRepresentacaoService.listPaginated,
  });

  const handleDelete = async (c: ContratoRepresentacao) => {
    if (!confirm(`Excluir o contrato "${c.numero}"?`)) return;
    try {
      await contratosRepresentacaoService.delete(c.id);
      toast.success('Contrato excluído.');
      void reload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  return (
    <div>
      <PageHeader
        title="Contratos e Regras de Representação"
        description="Contratos versionados por vigência, tomador explícito de NFS-e e regras parametrizáveis de comissão."
        onAdd={() => navigate('/representacao/contratos/novo')}
        addLabel="Novo contrato"
        searchValue={search}
        onSearch={setSearch}
      />

      <div className="mb-4 grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3 items-end">
        <div>
          <span className="text-xs font-medium text-muted-foreground">Filtrar por Empresa Representada</span>
          <RepresentadaSearchSelect
            valueId={selectedRepresentada?.id ?? null}
            selectedRepresentada={selectedRepresentada}
            showShortcutAction={false}
            placeholder="Buscar empresa representada..."
            onSelect={(r) => {
              setSelectedRepresentada(r);
              setFilter('representada', String(r.id));
            }}
            onClear={() => {
              setSelectedRepresentada(null);
              setFilter('representada', '');
            }}
          />
        </div>
        <div className="md:col-span-1 lg:col-span-2">
          <FilterBar
            filters={[
              {
                key: 'status',
                label: 'Status',
                value: filters.status ?? '',
                options: STATUS_OPTIONS,
              },
            ]}
            onChange={(key, value) => setFilter(key, value)}
          />
        </div>
      </div>

      {error ? <ErrorState onRetry={() => void reload()} /> : null}
      {loading ? <TableSkeleton rows={6} cols={7} /> : null}

      {!loading && !error ? (
        <DataTableShell>
          <DataTable>
            <thead>
              <tr>
                <th>Número</th>
                <th>Título</th>
                <th>Representada</th>
                <th>Versão vigente</th>
                <th>Total versões</th>
                <th>Status</th>
                <th className="w-24">Ações</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={7}>
                    <EmptyState
                      message="Nenhum contrato de representação cadastrado."
                      actionLabel="Novo contrato"
                      onAction={() => navigate('/representacao/contratos/novo')}
                    />
                  </td>
                </tr>
              ) : (
                items.map((c) => (
                  <tr key={c.id}>
                    <td className="font-mono text-xs font-medium">{c.numero}</td>
                    <td className="font-medium">{c.titulo}</td>
                    <td>
                      <div>{c.representada_nome}</div>
                      {c.representada_cnpj ? (
                        <div className="text-xs font-mono text-muted-foreground">{c.representada_cnpj}</div>
                      ) : null}
                    </td>
                    <td>{c.versao_vigente_numero ? `v${c.versao_vigente_numero}` : '—'}</td>
                    <td>{c.total_versoes ?? 0}</td>
                    <td>
                      <StatusBadge status={c.status_label || c.status} />
                    </td>
                    <td>
                      <div className="flex gap-1">
                        <button
                          type="button"
                          onClick={() => navigate(`/representacao/contratos/${c.id}`)}
                          className="erp-btn-ghost erp-btn-sm"
                          title="Abrir contrato"
                        >
                          <Eye className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(c)}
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

export default ContratosListPage;
