import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Eye, Trash2 } from 'lucide-react';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { FilterBar } from '@/components/list/FilterBar';
import { DataTable } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { RepresentadaSearchSelect } from '@/components/representacao/RepresentacaoEntitySelects';
import { usePaginatedList } from '@/hooks/usePaginatedList';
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

  return (
    <ListPageShell
      title="Contratos e Regras de Representação"
      description="Contratos versionados por vigência, tomador explícito de NFS-e e regras parametrizáveis de comissão."
      onAdd={() => navigate('/representacao/contratos/novo')}
      addLabel="Novo contrato"
      searchValue={search}
      onSearch={setSearch}
      loading={loading}
      error={error ? 'Não foi possível carregar os contratos.' : null}
      onRetry={() => void reload()}
      empty={!loading && items.length === 0}
      emptyTitle="Nenhum contrato de representação cadastrado."
      emptyActionLabel="Novo contrato"
      onEmptyAction={() => navigate('/representacao/contratos/novo')}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
      filters={(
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
      )}
    >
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
              {items.map((c) => (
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
                          aria-label={`Abrir contrato ${c.numero}`}
                        >
                          <Eye className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => navigate(`/representacao/contratos/${c.id}/excluir`, { state: { voltar: '/representacao/contratos' } })}
                          className="erp-btn-ghost erp-btn-sm text-destructive"
                          title="Excluir"
                          aria-label={`Excluir contrato ${c.numero}`}
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
              ))}
            </tbody>
      </DataTable>
    </ListPageShell>
  );
};

export default ContratosListPage;
