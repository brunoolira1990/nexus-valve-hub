import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  CalendarClock,
  ChevronLeft,
  ChevronRight,
  Clock3,
  ExternalLink,
  FilePlus2,
  Kanban,
  List,
  Pencil,
  Trash2,
} from 'lucide-react';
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
import { colaboradoresService } from '@/services/api/colaboradores';
import {
  crmService,
  type CrmOportunidade,
  type CrmOportunidadeListParams,
  type CrmResumoFunil,
} from '@/services/api/crm';
import {
  agruparOportunidadesPorEtapa,
  calcularDiasSemMovimentacao,
  calcularReceitaPonderada,
  classificarPrazoData,
  DIAS_ESTAGNACAO_PADRAO,
  ETAPAS_PIPELINE,
  etapaAnteriorPipeline,
  isOportunidadeEstagnada,
  proximaEtapaPipeline,
  resumirFunilLocal,
  validarTransicaoOportunidade,
} from '@/lib/crmPipeline';
import type { ListQueryParams } from '@/lib/apiList';
import type { Colaborador } from '@/types';

const fetchOpportunitiesPage = (params: ListQueryParams) =>
  crmService.oportunidades.listPaginated(params as CrmOportunidadeListParams);

type ViewMode = 'lista' | 'kanban';

const formatBrl = (valor: number) =>
  `R$ ${Number(valor || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2 })}`;

const CRMOportunidades = () => {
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
    filters,
    setFilter,
    loading,
    error,
    reload,
  } = usePaginatedList<CrmOportunidade>({ fetchPage: fetchOpportunitiesPage });

  const [viewMode, setViewMode] = useState<ViewMode>('lista');
  const [colaboradores, setColaboradores] = useState<Colaborador[]>([]);
  const [resumoFunilApi, setResumoFunilApi] = useState<CrmResumoFunil | null>(null);
  const [kanbanItems, setKanbanItems] = useState<CrmOportunidade[] | null>(null);
  const [kanbanLoading, setKanbanLoading] = useState(false);
  const [kanbanError, setKanbanError] = useState(false);
  const [movingId, setMovingId] = useState<number | null>(null);
  const [refreshTick, setRefreshTick] = useState(0);

  const filterStatus = filters.status || '';
  const filterEtapa = filters.etapa || '';
  const filterResponsavel = filters.responsavel_id || '';
  const filterPrevisaoMes = filters.previsao_mes || '';
  const filterEstagnadas = filters.estagnadas || '';

  useEffect(() => {
    const fetchColabs = colaboradoresService?.getAll;
    if (typeof fetchColabs !== 'function') return;
    let active = true;
    fetchColabs({ ativo: true, limit: 100 })
      .then((rows) => {
        if (active) setColaboradores(Array.isArray(rows) ? rows : []);
      })
      .catch(() => {
        if (active) setColaboradores([]);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const fetchResumo = crmService.oportunidades.resumoFunil;
    if (typeof fetchResumo !== 'function') return;
    let active = true;
    fetchResumo({
      search: search || undefined,
      status: filterStatus || undefined,
      etapa: filterEtapa || undefined,
      responsavel_id: filterResponsavel || undefined,
      previsao_mes: filterPrevisaoMes || undefined,
      estagnadas: filterEstagnadas || undefined,
    })
      .then((data) => {
        if (active) setResumoFunilApi(data);
      })
      .catch(() => {
        if (active) setResumoFunilApi(null);
      });
    return () => {
      active = false;
    };
  }, [search, count, filterStatus, filterEtapa, filterResponsavel, filterPrevisaoMes, filterEstagnadas, refreshTick]);

  useEffect(() => {
    if (viewMode !== 'kanban') return;
    const fetchAll = crmService.oportunidades.getAll;
    if (typeof fetchAll !== 'function') {
      setKanbanItems(null);
      setKanbanLoading(false);
      setKanbanError(false);
      return;
    }
    let active = true;
    setKanbanLoading(true);
    setKanbanError(false);
    fetchAll({
      search: search || undefined,
      status: filterStatus || undefined,
      etapa: filterEtapa || undefined,
      responsavel_id: filterResponsavel || undefined,
      previsao_mes: filterPrevisaoMes || undefined,
      estagnadas: filterEstagnadas || undefined,
      limit: 100,
    })
      .then((rows) => {
        if (!active) return;
        setKanbanItems(Array.isArray(rows) ? rows : []);
      })
      .catch(() => {
        if (!active) return;
        setKanbanError(true);
      })
      .finally(() => {
        if (active) setKanbanLoading(false);
      });
    return () => {
      active = false;
    };
  }, [viewMode, search, filterStatus, filterEtapa, filterResponsavel, filterPrevisaoMes, filterEstagnadas, refreshTick]);

  const oportunidadesBoard = useMemo(
    () => (viewMode === 'kanban' && kanbanItems !== null ? kanbanItems : items),
    [viewMode, kanbanItems, items],
  );

  const resumoFunil = useMemo(
    () => resumoFunilApi ?? resumirFunilLocal(oportunidadesBoard),
    [resumoFunilApi, oportunidadesBoard],
  );

  const diasEstagnacaoLimite = resumoFunil.dias_estagnacao ?? DIAS_ESTAGNACAO_PADRAO;

  const colunasKanban = useMemo(
    () => agruparOportunidadesPorEtapa(oportunidadesBoard, diasEstagnacaoLimite),
    [oportunidadesBoard, diasEstagnacaoLimite],
  );

  const forecastMensal = resumoFunil.forecast_mensal ?? [];
  const porResponsavel = resumoFunil.por_responsavel ?? [];

  const openNew = () => {
    navigate('/crm/oportunidades/nova');
  };

  const openEdit = (opportunity: CrmOportunidade) => {
    navigate(`/crm/oportunidades/${opportunity.id}`);
  };

  const remove = async (opportunity: CrmOportunidade) => {
    if (!confirm(`Excluir a oportunidade "${opportunity.titulo}"?`)) return;
    try {
      await crmService.oportunidades.delete(opportunity.id);
      setRefreshTick((n) => n + 1);
      void reload();
    } catch (err) {
      alert(apiErrorMessage(err));
    }
  };

  const moverEtapa = async (opportunity: CrmOportunidade, novaEtapa: string) => {
    if (!novaEtapa || novaEtapa === opportunity.etapa) return;
    const validacao = validarTransicaoOportunidade({
      statusAtual: opportunity.status,
      novaEtapa,
    });
    if (!validacao.permitido) {
      toast.error(validacao.motivo || 'Transição de etapa não permitida.');
      return;
    }
    setMovingId(opportunity.id);
    try {
      await crmService.oportunidades.update(opportunity.id, { etapa: novaEtapa });
      const labelEtapa = ETAPAS_PIPELINE.find((e) => e.codigo === novaEtapa)?.label ?? novaEtapa;
      toast.success(`"${opportunity.titulo}" movida para ${labelEtapa}.`);
      setRefreshTick((n) => n + 1);
      void reload();
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setMovingId(null);
    }
  };

  const abrirNovaProposta = (oportunidadeId: number) => {
    navigate(`/propostas/nova?oportunidade_id=${oportunidadeId}`);
  };

  const temFiltrosAtivos = Boolean(
    filterStatus || filterEtapa || filterResponsavel || filterPrevisaoMes || filterEstagnadas,
  );

  const limparFiltros = () => {
    setFilter('status', '');
    setFilter('etapa', '');
    setFilter('responsavel_id', '');
    setFilter('previsao_mes', '');
    setFilter('estagnadas', '');
  };

  return (
    <div>
      <PageHeader
        title="Oportunidades"
        description="Acompanhe negociações, previsão de fechamento, forecast e oportunidades estagnadas."
        onAdd={openNew}
        addLabel="Nova oportunidade"
        searchValue={search}
        onSearch={setSearch}
      />

      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-5">
        <NexusCard className="p-3.5">
          <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Pipeline aberto</span>
          <span className="mt-1 block text-lg font-bold tabular-nums text-foreground">
            {formatBrl(resumoFunil.valor_total_aberto)}
          </span>
          <span className="text-xs text-muted-foreground">
            {resumoFunil.total_abertas} aberta(s) · {resumoFunil.total_ganhas} ganha(s) · {resumoFunil.total_perdidas} perdida(s)
          </span>
        </NexusCard>
        <NexusCard className="p-3.5">
          <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Receita ponderada</span>
          <span className="mt-1 block text-lg font-bold tabular-nums text-primary">
            {formatBrl(resumoFunil.receita_ponderada)}
          </span>
          <span className="text-xs text-muted-foreground">Valor estimado × probabilidade</span>
        </NexusCard>
        <NexusCard className="p-3.5">
          <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Próximas ações</span>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <span className="text-lg font-bold tabular-nums text-foreground">
              {resumoFunil.proximas_acoes_atrasadas}
            </span>
            <span className="text-xs font-medium text-destructive">atrasada(s)</span>
          </div>
          <span className="text-xs text-muted-foreground">
            {resumoFunil.proximas_acoes_hoje} para hoje
          </span>
        </NexusCard>
        <NexusCard className="p-3.5">
          <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Previsões vencidas</span>
          <span className="mt-1 block text-lg font-bold tabular-nums text-foreground">
            {resumoFunil.previsoes_vencidas}
          </span>
          <Link to="/crm/atividades" className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline">
            <CalendarClock className="h-3.5 w-3.5" />
            <span>Ver atividades</span>
          </Link>
        </NexusCard>
        <NexusCard className="p-3.5">
          <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Estagnadas</span>
          <div className="mt-1 flex items-center justify-between gap-2">
            <span className="text-lg font-bold tabular-nums text-amber-700 dark:text-amber-400">
              {resumoFunil.estagnadas_total ?? 0}
            </span>
            <button
              type="button"
              onClick={() => setFilter('estagnadas', filterEstagnadas === '1' ? '' : '1')}
              className="text-xs font-medium text-primary hover:underline"
            >
              {filterEstagnadas === '1' ? 'Mostrar todas' : 'Filtrar'}
            </button>
          </div>
          <span className="text-xs text-muted-foreground">
            Abertas há ≥ {diasEstagnacaoLimite}d sem movimentação
          </span>
        </NexusCard>
      </div>

      <NexusCard className="mb-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Funil por etapa (oportunidades abertas)
          </h2>
          {filterEtapa ? (
            <button
              type="button"
              className="text-xs font-medium text-primary hover:underline"
              onClick={() => setFilter('etapa', '')}
            >
              Limpar filtro de etapa
            </button>
          ) : null}
        </div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
          {resumoFunil.por_etapa.map((stage) => {
            const ativo = filterEtapa === stage.etapa;
            const estagnadasEtapa = stage.estagnadas ?? 0;
            return (
              <button
                key={stage.etapa}
                type="button"
                onClick={() => setFilter('etapa', ativo ? '' : stage.etapa)}
                className={
                  ativo
                    ? 'rounded-lg border border-primary bg-primary/10 p-2.5 text-left transition-colors'
                    : 'rounded-lg border border-border bg-muted/15 p-2.5 text-left transition-colors hover:border-primary/40'
                }
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="truncate text-xs font-semibold text-foreground">{stage.label}</span>
                  <span className="rounded-full bg-background px-1.5 py-0.5 text-[11px] font-bold tabular-nums text-foreground">
                    {stage.quantidade}
                  </span>
                </div>
                <div className="mt-1 text-xs font-medium tabular-nums text-foreground">
                  {formatBrl(stage.valor_total)}
                </div>
                <div className="flex items-center justify-between gap-1 text-[11px] tabular-nums text-muted-foreground">
                  <span>Pond.: {formatBrl(stage.receita_ponderada)}</span>
                  {estagnadasEtapa > 0 ? (
                    <span className="rounded bg-amber-500/15 px-1 py-0.5 text-[10px] font-semibold text-amber-700 dark:text-amber-400">
                      {estagnadasEtapa} estag.
                    </span>
                  ) : null}
                </div>
              </button>
            );
          })}
        </div>

        {(forecastMensal.length > 0 || porResponsavel.length > 0) ? (
          <div className="mt-3 grid grid-cols-1 gap-3 border-t border-border pt-3 lg:grid-cols-2">
            {forecastMensal.length > 0 ? (
              <div>
                <span className="mb-1.5 block text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                  Forecast por previsão de fechamento
                </span>
                <div className="flex flex-wrap gap-1.5">
                  {forecastMensal.map((fc) => {
                    const ativo = filterPrevisaoMes === fc.competencia;
                    return (
                      <button
                        key={fc.competencia}
                        type="button"
                        onClick={() => setFilter('previsao_mes', ativo ? '' : fc.competencia)}
                        className={
                          ativo
                            ? 'rounded-md border border-primary bg-primary/10 px-2 py-1 text-left text-xs'
                            : 'rounded-md border border-border bg-background px-2 py-1 text-left text-xs hover:border-primary/40'
                        }
                      >
                        <span className="font-semibold text-foreground">{fc.label}</span>
                        <span className="ml-1 text-muted-foreground">({fc.quantidade})</span>
                        <span className="ml-1.5 tabular-nums text-primary font-medium">
                          {formatBrl(fc.receita_ponderada)}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ) : null}
            {porResponsavel.length > 0 ? (
              <div>
                <span className="mb-1.5 block text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                  Pipeline por responsável
                </span>
                <div className="flex flex-wrap gap-1.5">
                  {porResponsavel.slice(0, 6).map((resp) => {
                    const idStr = resp.responsavel_id ? String(resp.responsavel_id) : '';
                    const ativo = Boolean(idStr && filterResponsavel === idStr);
                    return (
                      <button
                        key={idStr || 'sem-responsavel'}
                        type="button"
                        disabled={!idStr}
                        onClick={() => {
                          if (!idStr) return;
                          setFilter('responsavel_id', ativo ? '' : idStr);
                        }}
                        className={
                          ativo
                            ? 'rounded-md border border-primary bg-primary/10 px-2 py-1 text-left text-xs'
                            : 'rounded-md border border-border bg-background px-2 py-1 text-left text-xs hover:border-primary/40 disabled:cursor-default disabled:opacity-80'
                        }
                      >
                        <span className="font-semibold text-foreground">{resp.responsavel_nome}</span>
                        <span className="ml-1 text-muted-foreground">({resp.quantidade})</span>
                        <span className="ml-1.5 tabular-nums text-primary font-medium">
                          {formatBrl(resp.receita_ponderada)}
                        </span>
                        {resp.estagnadas > 0 ? (
                          <span className="ml-1 text-[10px] font-semibold text-amber-700 dark:text-amber-400">
                            · {resp.estagnadas} estag.
                          </span>
                        ) : null}
                      </button>
                    );
                  })}
                </div>
              </div>
            ) : null}
          </div>
        ) : null}
      </NexusCard>

      <NexusCard className="mb-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center">
            <select
              aria-label="Filtrar por status"
              className="erp-select h-9 w-full text-sm sm:w-auto sm:min-w-[9.5rem]"
              value={filterStatus}
              onChange={(event) => setFilter('status', event.target.value)}
            >
              <option value="">Todos os status</option>
              <option value="ABERTA">Abertas</option>
              <option value="GANHA">Ganhas</option>
              <option value="PERDIDA">Perdidas</option>
            </select>
            <select
              aria-label="Filtrar por etapa"
              className="erp-select h-9 w-full text-sm sm:w-auto sm:min-w-[11.5rem]"
              value={filterEtapa}
              onChange={(event) => setFilter('etapa', event.target.value)}
            >
              <option value="">Todas as etapas</option>
              {ETAPAS_PIPELINE.map((stage) => (
                <option key={stage.codigo} value={stage.codigo}>
                  {stage.label}
                </option>
              ))}
            </select>
            <select
              aria-label="Filtrar por responsável"
              className="erp-select h-9 w-full text-sm sm:w-auto sm:min-w-[11.5rem]"
              value={filterResponsavel}
              onChange={(event) => setFilter('responsavel_id', event.target.value)}
            >
              <option value="">Todos os responsáveis</option>
              {colaboradores.map((colab) => (
                <option key={colab.id} value={String(colab.id)}>
                  {colab.nome}
                </option>
              ))}
            </select>
            <input
              type="month"
              aria-label="Mês de previsão de fechamento"
              className="erp-input h-9 w-full text-sm sm:w-auto"
              value={filterPrevisaoMes === 'SEM_PREVISAO' ? '' : filterPrevisaoMes}
              onChange={(event) => setFilter('previsao_mes', event.target.value)}
            />
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-border px-2.5 py-1.5 text-xs font-medium text-foreground hover:bg-muted/40">
              <input
                type="checkbox"
                checked={filterEstagnadas === '1'}
                onChange={(event) => setFilter('estagnadas', event.target.checked ? '1' : '')}
              />
              <span>Somente estagnadas</span>
            </label>
            {temFiltrosAtivos ? (
              <button
                type="button"
                onClick={limparFiltros}
                className="text-xs font-medium text-primary hover:underline"
              >
                Limpar filtros
              </button>
            ) : null}
          </div>

          <div
            role="group"
            aria-label="Modo de visualização"
            className="inline-flex shrink-0 rounded-lg border border-border bg-muted/30 p-0.5"
          >
            <button
              type="button"
              aria-pressed={viewMode === 'lista'}
              onClick={() => setViewMode('lista')}
              className={
                viewMode === 'lista'
                  ? 'inline-flex items-center gap-1.5 rounded-md bg-background px-3 py-1.5 text-xs font-semibold text-foreground shadow-sm'
                  : 'inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium text-muted-foreground hover:text-foreground'
              }
            >
              <List className="h-3.5 w-3.5" />
              <span>Lista</span>
            </button>
            <button
              type="button"
              aria-pressed={viewMode === 'kanban'}
              onClick={() => setViewMode('kanban')}
              className={
                viewMode === 'kanban'
                  ? 'inline-flex items-center gap-1.5 rounded-md bg-background px-3 py-1.5 text-xs font-semibold text-foreground shadow-sm'
                  : 'inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium text-muted-foreground hover:text-foreground'
              }
            >
              <Kanban className="h-3.5 w-3.5" />
              <span>Pipeline (Kanban)</span>
            </button>
          </div>
        </div>
      </NexusCard>

      {viewMode === 'lista' ? (
        <>
          {error ? <ErrorState onRetry={() => void reload()} /> : null}
          {loading ? <TableSkeleton rows={6} cols={8} /> : null}
          {!loading && !error ? (
            <DataTableShell>
              <DataTable mobileMode="cards">
                <thead>
                  <tr>
                    <th>Oportunidade</th>
                    <th>Cliente/Lead</th>
                    <th>Etapa</th>
                    <th>Valor / Ponderado</th>
                    <th>Previsão / Próx. ação</th>
                    <th>Status</th>
                    <th>Propostas / Pedidos</th>
                    <th className="w-32">Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {items.length === 0 ? (
                    <tr>
                      <td colSpan={8}>
                        <EmptyState message="Nenhuma oportunidade encontrada." actionLabel="Nova oportunidade" onAction={openNew} />
                      </td>
                    </tr>
                  ) : (
                    items.map((opportunity) => {
                      const propostas = opportunity.propostas_resumo ?? [];
                      const pedidos = opportunity.pedidos_venda_resumo ?? [];
                      const ponderado = calcularReceitaPonderada(opportunity.valor_estimado, opportunity.probabilidade);
                      const statusAcao =
                        opportunity.status === 'ABERTA'
                          ? classificarPrazoData(opportunity.proxima_acao)
                          : 'SEM_DATA';
                      const statusPrevisao =
                        opportunity.status === 'ABERTA'
                          ? classificarPrazoData(opportunity.previsao_fechamento)
                          : 'SEM_DATA';
                      const estagnada = isOportunidadeEstagnada(opportunity, diasEstagnacaoLimite);
                      const diasSemMov = calcularDiasSemMovimentacao(opportunity);
                      return (
                        <tr key={opportunity.id}>
                          <td>
                            <Link
                              to={`/crm/oportunidades/${opportunity.id}`}
                              className="font-medium text-foreground hover:text-primary hover:underline"
                            >
                              {opportunity.titulo}
                            </Link>
                            <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                              <span>{opportunity.responsavel_nome || 'Sem responsável'}</span>
                              {estagnada ? (
                                <span
                                  className="inline-flex items-center gap-0.5 rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700 dark:text-amber-400"
                                  title={`Sem atualização ou atividade há ${diasSemMov} dia(s)`}
                                >
                                  <Clock3 className="h-3 w-3" />
                                  Estagnada ({diasSemMov}d)
                                </span>
                              ) : null}
                            </div>
                          </td>
                          <td>
                            {opportunity.cliente_id ? (
                              <Link
                                to={`/crm/contas/${opportunity.cliente_id}`}
                                className="font-medium text-primary hover:underline"
                                title="Abrir Conta 360°"
                              >
                                {opportunity.cliente_nome || `Conta #${opportunity.cliente_id}`}
                              </Link>
                            ) : (
                              opportunity.lead_nome || '—'
                            )}
                          </td>
                          <td>{opportunity.etapa || '—'}</td>
                          <td className="tabular-nums">
                            <div>{formatBrl(Number(opportunity.valor_estimado || 0))}</div>
                            <div className="text-xs text-muted-foreground">
                              {opportunity.probabilidade ?? 0}% · {formatBrl(ponderado)}
                            </div>
                          </td>
                          <td>
                            <div className="flex flex-wrap items-center gap-1.5 text-xs">
                              <span>
                                {opportunity.previsao_fechamento
                                  ? new Date(`${opportunity.previsao_fechamento}T12:00:00`).toLocaleDateString('pt-BR')
                                  : '—'}
                              </span>
                              {statusPrevisao === 'ATRASADA' ? (
                                <span className="inline-flex items-center gap-0.5 rounded bg-destructive/15 px-1.5 py-0.5 text-[10px] font-semibold text-destructive">
                                  <AlertTriangle className="h-3 w-3" />
                                  Vencida
                                </span>
                              ) : null}
                            </div>
                            {opportunity.proxima_acao ? (
                              <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[11px] text-muted-foreground">
                                <span>Próx.: {new Date(`${opportunity.proxima_acao}T12:00:00`).toLocaleDateString('pt-BR')}</span>
                                {statusAcao === 'ATRASADA' ? (
                                  <span className="rounded bg-destructive/15 px-1.5 py-0.5 text-[10px] font-semibold text-destructive">
                                    Atrasada
                                  </span>
                                ) : statusAcao === 'HOJE' ? (
                                  <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700 dark:text-amber-400">
                                    Hoje
                                  </span>
                                ) : null}
                              </div>
                            ) : null}
                          </td>
                          <td><StatusBadge status={opportunity.status || 'Aberta'} /></td>
                          <td>
                            {propostas.length === 0 && pedidos.length === 0 ? (
                              <span className="text-xs text-muted-foreground">—</span>
                            ) : (
                              <div className="flex flex-col gap-1 text-xs">
                                {propostas.slice(0, 2).map((proposta) => (
                                  <Link
                                    key={proposta.id}
                                    to={`/propostas/${proposta.id}`}
                                    className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                                    title={`Abrir proposta ${proposta.numero}`}
                                  >
                                    <span>{proposta.numero}</span>
                                    <ExternalLink className="h-3 w-3 shrink-0" />
                                  </Link>
                                ))}
                                {propostas.length > 2 ? (
                                  <span className="text-muted-foreground">+{propostas.length - 2} proposta(s)</span>
                                ) : null}
                                {pedidos.slice(0, 2).map((pedido) => (
                                  <Link
                                    key={pedido.id}
                                    to={`/pedidos-venda?pedido=${pedido.id}`}
                                    className="inline-flex items-center gap-1 text-muted-foreground hover:text-primary hover:underline"
                                    title={`Abrir pedido ${pedido.numero}`}
                                  >
                                    <span>Pedido {pedido.numero}</span>
                                    <ExternalLink className="h-3 w-3 shrink-0" />
                                  </Link>
                                ))}
                              </div>
                            )}
                          </td>
                          <td>
                            <div className="flex gap-1">
                              <button
                                type="button"
                                onClick={() => abrirNovaProposta(opportunity.id)}
                                className="erp-btn-ghost erp-btn-sm text-primary"
                                title="Gerar proposta"
                                aria-label={`Gerar proposta para ${opportunity.titulo}`}
                              >
                                <FilePlus2 className="h-4 w-4" />
                              </button>
                              <button type="button" onClick={() => openEdit(opportunity)} className="erp-btn-ghost erp-btn-sm" title="Editar">
                                <Pencil className="h-4 w-4" />
                              </button>
                              <button type="button" onClick={() => void remove(opportunity)} className="erp-btn-ghost erp-btn-sm text-destructive" title="Excluir">
                                <Trash2 className="h-4 w-4" />
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </DataTable>
              {count > 0 ? (
                <PaginationControls page={page} pageSize={pageSize} count={count} totalPages={totalPages} onPageChange={setPage} onPageSizeChange={setPageSize} />
              ) : null}
            </DataTableShell>
          ) : null}
        </>
      ) : (
        <>
          {kanbanError ? <ErrorState onRetry={() => setRefreshTick((n) => n + 1)} /> : null}
          {kanbanLoading ? <TableSkeleton rows={4} cols={5} /> : null}
          {!kanbanLoading && !kanbanError ? (
            <div
              data-testid="crm-pipeline-kanban"
              className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-5"
            >
              {colunasKanban.map((coluna) => (
                <section
                  key={coluna.etapa}
                  data-testid={`kanban-col-${coluna.etapa}`}
                  aria-label={`Coluna ${coluna.label}`}
                  className="flex min-h-[24rem] flex-col rounded-xl border border-border bg-muted/20 p-2.5"
                >
                  <header className="mb-2.5 border-b border-border pb-2">
                    <div className="flex items-center justify-between gap-1.5">
                      <h3 className="truncate text-xs font-bold uppercase tracking-wide text-foreground">
                        {coluna.label}
                      </h3>
                      <span className="rounded-full bg-background px-2 py-0.5 text-[11px] font-bold tabular-nums text-foreground">
                        {coluna.quantidade}
                      </span>
                    </div>
                    <div className="mt-1 text-xs font-semibold tabular-nums text-foreground">
                      {formatBrl(coluna.valor_total)}
                    </div>
                    <div className="flex items-center justify-between gap-1 text-[11px] tabular-nums text-muted-foreground">
                      <span>Pond.: {formatBrl(coluna.receita_ponderada)}</span>
                      {coluna.estagnadas > 0 ? (
                        <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700 dark:text-amber-400">
                          {coluna.estagnadas} estag.
                        </span>
                      ) : null}
                    </div>
                  </header>

                  <div className="flex flex-1 flex-col gap-2">
                    {coluna.itens.length === 0 ? (
                      <div className="flex flex-1 items-center justify-center rounded-lg border border-dashed border-border p-4 text-center text-xs text-muted-foreground">
                        Nenhuma oportunidade nesta etapa.
                      </div>
                    ) : (
                      coluna.itens.map((opportunity) => {
                        const ponderado = calcularReceitaPonderada(
                          opportunity.valor_estimado,
                          opportunity.probabilidade,
                        );
                        const statusAcao =
                          opportunity.status === 'ABERTA'
                            ? classificarPrazoData(opportunity.proxima_acao)
                            : 'SEM_DATA';
                        const statusPrevisao =
                          opportunity.status === 'ABERTA'
                            ? classificarPrazoData(opportunity.previsao_fechamento)
                            : 'SEM_DATA';
                        const estagnada = isOportunidadeEstagnada(opportunity, diasEstagnacaoLimite);
                        const diasSemMov = calcularDiasSemMovimentacao(opportunity);
                        const etapaAnt = etapaAnteriorPipeline(opportunity.etapa);
                        const etapaProx = proximaEtapaPipeline(opportunity.etapa);
                        const aberta = opportunity.status === 'ABERTA';
                        const movendo = movingId === opportunity.id;
                        const propostasCount =
                          opportunity.propostas_count ?? opportunity.propostas_resumo?.length ?? 0;

                        return (
                          <article
                            key={opportunity.id}
                            data-testid={`kanban-card-${opportunity.id}`}
                            className="rounded-lg border border-border bg-card p-2.5 shadow-sm transition-colors hover:border-primary/40"
                          >
                            <div className="flex items-start justify-between gap-2">
                              <Link
                                to={`/crm/oportunidades/${opportunity.id}`}
                                className="text-sm font-semibold leading-snug text-foreground hover:text-primary hover:underline"
                              >
                                {opportunity.titulo}
                              </Link>
                              {!aberta ? <StatusBadge status={opportunity.status} /> : null}
                            </div>

                            <div className="mt-1 truncate text-xs text-muted-foreground">
                              {opportunity.cliente_id ? (
                                <Link
                                  to={`/crm/contas/${opportunity.cliente_id}`}
                                  className="text-primary hover:underline"
                                  title="Abrir Conta 360°"
                                >
                                  {opportunity.cliente_nome || `Conta #${opportunity.cliente_id}`}
                                </Link>
                              ) : (
                                opportunity.lead_nome || 'Sem cliente/lead'
                              )}
                            </div>
                            <div className="truncate text-[11px] text-muted-foreground">
                              Resp.: {opportunity.responsavel_nome || 'Sem responsável'}
                            </div>

                            <div className="mt-2 rounded-md bg-muted/35 px-2 py-1 text-xs tabular-nums">
                              <div className="font-semibold text-foreground">
                                {formatBrl(Number(opportunity.valor_estimado || 0))}
                              </div>
                              <div className="text-[11px] text-muted-foreground">
                                {opportunity.probabilidade ?? 0}% · Pond.: {formatBrl(ponderado)}
                              </div>
                            </div>

                            <div className="mt-2 flex flex-wrap gap-1">
                              {estagnada ? (
                                <span className="inline-flex items-center gap-0.5 rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700 dark:text-amber-400">
                                  <Clock3 className="h-3 w-3" />
                                  Estagnada ({diasSemMov}d)
                                </span>
                              ) : null}
                              {statusPrevisao === 'ATRASADA' ? (
                                <span className="inline-flex items-center gap-0.5 rounded bg-destructive/15 px-1.5 py-0.5 text-[10px] font-semibold text-destructive">
                                  <AlertTriangle className="h-3 w-3" />
                                  Previsão vencida
                                </span>
                              ) : null}
                              {statusAcao === 'ATRASADA' ? (
                                <span className="rounded bg-destructive/15 px-1.5 py-0.5 text-[10px] font-semibold text-destructive">
                                  Próx. ação atrasada
                                </span>
                              ) : statusAcao === 'HOJE' ? (
                                <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700 dark:text-amber-400">
                                  Ação hoje
                                </span>
                              ) : null}
                              {propostasCount > 0 ? (
                                <span className="rounded bg-primary/10 px-1.5 py-0.5 text-[10px] font-medium text-primary">
                                  {propostasCount} proposta(s)
                                </span>
                              ) : null}
                            </div>

                            <div className="mt-2.5 flex flex-col gap-1.5 border-t border-border pt-2">
                              {aberta ? (
                                <div className="flex items-center gap-1">
                                  <button
                                    type="button"
                                    disabled={!etapaAnt || movendo}
                                    onClick={() => etapaAnt && void moverEtapa(opportunity, etapaAnt)}
                                    className="erp-btn-ghost erp-btn-sm h-7 px-1.5 disabled:opacity-40"
                                    title="Voltar etapa"
                                    aria-label={`Voltar etapa de ${opportunity.titulo}`}
                                  >
                                    <ChevronLeft className="h-3.5 w-3.5" />
                                  </button>
                                  <select
                                    aria-label={`Mover etapa de ${opportunity.titulo}`}
                                    disabled={movendo}
                                    value={opportunity.etapa}
                                    onChange={(event) => void moverEtapa(opportunity, event.target.value)}
                                    className="erp-select h-7 flex-1 py-0 text-[11px]"
                                  >
                                    {ETAPAS_PIPELINE.map((stage) => (
                                      <option key={stage.codigo} value={stage.codigo}>
                                        {stage.label}
                                      </option>
                                    ))}
                                  </select>
                                  <button
                                    type="button"
                                    disabled={!etapaProx || movendo}
                                    onClick={() => etapaProx && void moverEtapa(opportunity, etapaProx)}
                                    className="erp-btn-ghost erp-btn-sm h-7 px-1.5 disabled:opacity-40"
                                    title="Avançar etapa"
                                    aria-label={`Avançar etapa de ${opportunity.titulo}`}
                                  >
                                    <ChevronRight className="h-3.5 w-3.5" />
                                  </button>
                                </div>
                              ) : (
                                <div className="text-[11px] text-muted-foreground">
                                  Oportunidade encerrada ({opportunity.status}).
                                </div>
                              )}

                              <div className="flex items-center justify-between gap-1">
                                <button
                                  type="button"
                                  onClick={() => abrirNovaProposta(opportunity.id)}
                                  className="inline-flex items-center gap-1 text-[11px] font-medium text-primary hover:underline"
                                  aria-label={`Gerar proposta para ${opportunity.titulo}`}
                                >
                                  <FilePlus2 className="h-3.5 w-3.5" />
                                  <span>Gerar proposta</span>
                                </button>
                                <Link
                                  to={`/crm/oportunidades/${opportunity.id}`}
                                  className="text-[11px] font-medium text-muted-foreground hover:text-foreground hover:underline"
                                >
                                  Abrir detalhe
                                </Link>
                              </div>
                            </div>
                          </article>
                        );
                      })
                    )}
                  </div>
                </section>
              ))}
            </div>
          ) : null}
        </>
      )}
    </div>
  );
};

export default CRMOportunidades;
