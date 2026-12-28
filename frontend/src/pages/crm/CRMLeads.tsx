import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Clock3, Pencil, Trash2 } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { NexusCard } from '@/components/nexus/NexusCard';
import { DataTable, DataTableShell } from '@/components/nexus/DataTable';
import { TableSkeleton } from '@/components/nexus/Skeleton';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { EmptyState, ErrorState } from '@/components/list/ListStates';
import { PaginationControls } from '@/components/list/PaginationControls';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import {
  crmService,
  type CrmLead,
  type CrmLeadListParams,
} from '@/services/api/crm';
import type { ListQueryParams } from '@/lib/apiList';

const fetchLeadsPage = (params: ListQueryParams) =>
  crmService.leads.listPaginated(params as CrmLeadListParams);

const CRMLeads = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const origemInicial = searchParams.get('origem') || '';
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
    filters,
    setFilter,
    loading,
    error,
    reload,
  } = usePaginatedList<CrmLead>({
    fetchPage: fetchLeadsPage,
    initialFilters: origemInicial ? { origem: origemInicial } : {},
  });

  const openNew = () => {
    navigate('/crm/leads/novo');
  };

  const openEdit = (lead: CrmLead) => {
    navigate(`/crm/leads/${lead.id}`);
  };

  const openHistory = (lead: CrmLead) => {
    navigate(`/crm/leads/${lead.id}#historico`);
  };

  const remove = (lead: CrmLead) => navigate(`/crm/leads/${lead.id}/excluir`);

  return (
    <div>
      <PageHeader
        title="Interessados"
        description="Interessados, origens de contato e próximos potenciais clientes."
        onAdd={openNew}
        addLabel="Novo interessado"
        searchValue={search}
        onSearch={setSearch}
      />

      <NexusCard className="mb-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap">
          <select
            className="erp-select h-9 w-full text-sm sm:w-auto sm:min-w-[10rem]"
            value={filters.status || ''}
            onChange={(event) => setFilter('status', event.target.value)}
          >
            <option value="">Todos os status</option>
            <option value="NOVO">Novos</option>
            <option value="QUALIFICANDO">Em qualificação</option>
            <option value="CONVERTIDO">Convertidos</option>
            <option value="DESCARTADO">Descartados</option>
          </select>
          <select
            className="erp-select h-9 w-full text-sm sm:w-auto sm:min-w-[10rem]"
            value={filters.origem || ''}
            onChange={(event) => setFilter('origem', event.target.value)}
          >
            <option value="">Todas as origens</option>
            <option value="INDICACAO">Indicação</option>
            <option value="SITE">Site</option>
            <option value="WHATSAPP">WhatsApp</option>
            <option value="TELEFONE">Telefone</option>
            <option value="EVENTO">Evento</option>
            <option value="OUTRA">Outra</option>
          </select>
        </div>
      </NexusCard>

      {error ? <ErrorState onRetry={() => void reload()} /> : null}
      {loading ? <TableSkeleton rows={6} cols={7} /> : null}
      {!loading && !error ? (
        <DataTableShell>
          <DataTable mobileMode="cards">
            <thead>
              <tr>
                <th>Interessado</th>
                <th>Contato</th>
                <th>Cidade/UF</th>
                <th>Origem</th>
                <th>Status</th>
                <th>Responsável</th>
                <th className="w-24">Ações</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={7}>
                    <EmptyState message="Nenhum interessado encontrado." actionLabel="Novo interessado" onAction={openNew} />
                  </td>
                </tr>
              ) : (
                items.map((lead) => (
                  <tr key={lead.id}>
                    <td>
                      <Link
                        to={`/crm/leads/${lead.id}`}
                        className="font-medium text-foreground hover:text-primary hover:underline"
                      >
                        {lead.nome}
                      </Link>
                      <div className="text-xs text-muted-foreground">{lead.cnpj || 'CNPJ não informado'}</div>
                    </td>
                    <td>
                      <div>{lead.nome_contato || '—'}</div>
                      <div className="text-xs text-muted-foreground">{lead.email || lead.telefone || '—'}</div>
                    </td>
                    <td>{lead.cidade && lead.uf ? `${lead.cidade}/${lead.uf}` : lead.cidade || lead.uf || '—'}</td>
                    <td>{lead.origem || '—'}</td>
                    <td><StatusBadge status={lead.status || 'Novo'} /></td>
                    <td>{lead.responsavel_nome || 'Não atribuído'}</td>
                    <td>
                      <div className="flex gap-1">
                        <button type="button" onClick={() => openHistory(lead)} className="erp-btn-ghost erp-btn-sm" title="Ver histórico">
                          <Clock3 className="h-4 w-4" />
                        </button>
                        <button type="button" onClick={() => openEdit(lead)} className="erp-btn-ghost erp-btn-sm" title="Editar">
                          <Pencil className="h-4 w-4" />
                        </button>
                        <button type="button" onClick={() => remove(lead)} className="erp-btn-ghost erp-btn-sm text-destructive" title="Excluir">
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

export default CRMLeads;
