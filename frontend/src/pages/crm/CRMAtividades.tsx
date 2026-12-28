import { useMemo } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { CheckCircle2, Pencil, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { PageHeader } from '@/components/PageHeader';
import { NexusCard } from '@/components/nexus/NexusCard';
import { DataTable, DataTableShell } from '@/components/nexus/DataTable';
import { TableSkeleton } from '@/components/nexus/Skeleton';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { EmptyState, ErrorState } from '@/components/list/ListStates';
import { PaginationControls } from '@/components/list/PaginationControls';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { apiErrorMessage } from '@/services/api/config';
import {
  crmService,
  type CrmAtividade,
  type CrmAtividadeListParams,
} from '@/services/api/crm';
import { classificarAtividadePendente } from '@/lib/crmPipeline';
import type { ListQueryParams } from '@/lib/apiList';

const activityTypes = [
  ['LIGACAO', 'Ligação'],
  ['EMAIL', 'E-mail'],
  ['WHATSAPP', 'WhatsApp'],
  ['REUNIAO', 'Reunião'],
  ['VISITA', 'Visita'],
  ['TAREFA', 'Tarefa'],
  ['NOTA', 'Nota'],
  ['OUTRA', 'Outra'],
] as const;

const activityTypeLabel = Object.fromEntries(activityTypes) as Record<string, string>;

const fetchActivitiesPage = (params: ListQueryParams) =>
  crmService.atividades.listPaginated(params as CrmAtividadeListParams);

const formatDateTime = (value: string | null) => {
  if (!value) return 'Sem data';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat('pt-BR', {
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(date);
};

const CRMAtividades = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const somentePropostaInicial = searchParams.get('somente_proposta') || '';
  const clienteIdInicial = searchParams.get('cliente_id') || '';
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
  } = usePaginatedList<CrmAtividade>({
    fetchPage: fetchActivitiesPage,
    initialFilters: {
      ...(somentePropostaInicial
        ? { somente_proposta: somentePropostaInicial }
        : {}),
      ...(clienteIdInicial ? { cliente_id: clienteIdInicial } : {}),
    },
  });

  const openNew = () => {
    navigate('/crm/atividades/nova');
  };

  const openEdit = (atividade: CrmAtividade) => {
    navigate(`/crm/atividades/${atividade.id}`);
  };

  const concluir = async (atividade: CrmAtividade) => {
    try {
      await crmService.atividades.update(atividade.id, { status: 'CONCLUIDA' });
      toast.success(`Atividade "${atividade.titulo}" concluída.`);
      void reload();
    } catch (err) {
      toast.error(apiErrorMessage(err));
    }
  };

  const remove = (atividade: CrmAtividade) => navigate(`/crm/atividades/${atividade.id}/excluir`);

  const resumoAtividades = useMemo(() => {
    let pendentes = 0;
    let vencidas = 0;
    let hoje = 0;
    for (const item of items) {
      if (item.status !== 'PENDENTE') continue;
      pendentes += 1;
      const statusPrazo = classificarAtividadePendente(item);
      if (statusPrazo === 'VENCIDA') vencidas += 1;
      else if (statusPrazo === 'HOJE') hoje += 1;
    }
    return { pendentes, vencidas, hoje };
  }, [items]);

  return (
    <div>
      <PageHeader
        title="Atividades"
        description="Próximas ações, contatos e tarefas do relacionamento comercial."
        onAdd={openNew}
        addLabel="Nova atividade"
        searchValue={search}
        onSearch={setSearch}
      />

      <div className="mb-4 grid grid-cols-3 gap-3">
        <NexusCard className="p-3">
          <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Pendentes (página)</span>
          <span className="mt-0.5 block text-lg font-bold tabular-nums text-foreground">{resumoAtividades.pendentes}</span>
        </NexusCard>
        <NexusCard className="p-3">
          <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Vencidas</span>
          <span className="mt-0.5 block text-lg font-bold tabular-nums text-destructive">{resumoAtividades.vencidas}</span>
        </NexusCard>
        <NexusCard className="p-3">
          <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Para hoje</span>
          <span className="mt-0.5 block text-lg font-bold tabular-nums text-primary">{resumoAtividades.hoje}</span>
        </NexusCard>
      </div>

      <NexusCard className="mb-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap">
          <select
            className="erp-select h-9 w-full text-sm sm:w-auto sm:min-w-[10rem]"
            value={filters.status || ''}
            onChange={(event) => setFilter('status', event.target.value)}
          >
            <option value="">Todos os status</option>
            <option value="PENDENTE">Pendentes</option>
            <option value="CONCLUIDA">Concluídas</option>
            <option value="CANCELADA">Canceladas</option>
          </select>
          <select
            className="erp-select h-9 w-full text-sm sm:w-auto sm:min-w-[10rem]"
            value={filters.tipo || ''}
            onChange={(event) => setFilter('tipo', event.target.value)}
          >
            <option value="">Todos os tipos</option>
            {activityTypes.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
          <select
            className="erp-select h-9 w-full text-sm sm:w-auto sm:min-w-[12rem]"
            value={filters.somente_proposta || ''}
            onChange={(event) => setFilter('somente_proposta', event.target.value)}
            aria-label="Vínculo da atividade"
          >
            <option value="">Todos os vínculos</option>
            <option value="1">Somente retorno de proposta</option>
          </select>
        </div>
      </NexusCard>

      {error ? <ErrorState onRetry={() => void reload()} /> : null}
      {loading ? <TableSkeleton rows={6} cols={6} /> : null}
      {!loading && !error ? (
        <DataTableShell>
          <DataTable mobileMode="cards">
            <thead>
              <tr>
                <th>Atividade</th>
                <th>Vínculo</th>
                <th>Tipo</th>
                <th>Agendamento</th>
                <th>Status</th>
                <th className="w-32">Ações</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={6}>
                    <EmptyState message="Nenhuma atividade encontrada." actionLabel="Nova atividade" onAction={openNew} />
                  </td>
                </tr>
              ) : (
                items.map((atividade) => (
                  <tr key={atividade.id}>
                    <td>
                      <Link
                        to={`/crm/atividades/${atividade.id}`}
                        className="font-medium text-foreground hover:text-primary hover:underline"
                      >
                        {atividade.titulo}
                      </Link>
                      <div className="max-w-[20rem] truncate text-xs text-muted-foreground">{atividade.descricao || 'Sem descrição'}</div>
                    </td>
                    <td>
                      <div>
                        {atividade.lead_id ? (
                          <Link
                            to={`/crm/leads/${atividade.lead_id}`}
                            className="hover:text-primary hover:underline"
                          >
                            {atividade.lead_nome || `Interessado #${atividade.lead_id}`}
                          </Link>
                        ) : (
                          'Sem Interessado'
                        )}
                      </div>
                      {atividade.proposta_id ? (
                        <div className="text-xs">
                          <Link
                            to={`/propostas/${atividade.proposta_id}`}
                            className="font-medium text-primary hover:underline"
                          >
                            Proposta {atividade.proposta_numero || `#${atividade.proposta_id}`}
                          </Link>
                          {atividade.proposta_cliente_nome ? (
                            <span className="text-muted-foreground">
                              {' '}· {atividade.proposta_cliente_nome}
                            </span>
                          ) : null}
                        </div>
                      ) : null}
                      <div className="text-xs text-muted-foreground">
                        {atividade.oportunidade_id ? (
                          <Link
                            to={`/crm/oportunidades/${atividade.oportunidade_id}`}
                            className="hover:text-primary hover:underline"
                          >
                            {atividade.oportunidade_titulo || `Oportunidade #${atividade.oportunidade_id}`}
                          </Link>
                        ) : (
                          'Sem oportunidade'
                        )}
                      </div>
                    </td>
                    <td>{activityTypeLabel[atividade.tipo] || atividade.tipo || 'Outra'}</td>
                    <td>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span>{formatDateTime(atividade.agendada_para)}</span>
                        {classificarAtividadePendente(atividade) === 'VENCIDA' ? (
                          <span className="rounded bg-destructive/15 px-1.5 py-0.5 text-[10px] font-semibold text-destructive">
                            Vencida
                          </span>
                        ) : classificarAtividadePendente(atividade) === 'HOJE' ? (
                          <span className="rounded bg-warning-soft px-1.5 py-0.5 text-[10px] font-semibold text-warning-soft-foreground ">
                            Hoje
                          </span>
                        ) : null}
                      </div>
                    </td>
                    <td><StatusBadge status={atividade.status || 'PENDENTE'} /></td>
                    <td>
                      <div className="flex gap-1">
                        {atividade.status === 'PENDENTE' ? (
                          <button
                            type="button"
                            onClick={() => void concluir(atividade)}
                            className="erp-btn-ghost erp-btn-sm text-primary"
                            title="Concluir atividade"
                          >
                            <CheckCircle2 className="h-4 w-4" />
                          </button>
                        ) : null}
                        <button type="button" onClick={() => openEdit(atividade)} className="erp-btn-ghost erp-btn-sm" title="Editar">
                          <Pencil className="h-4 w-4" />
                        </button>
                        <button type="button" onClick={() => remove(atividade)} className="erp-btn-ghost erp-btn-sm text-destructive" title="Excluir">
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

export default CRMAtividades;
