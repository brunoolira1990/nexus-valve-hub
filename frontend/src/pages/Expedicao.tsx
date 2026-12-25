import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Ban, MoreHorizontal, Pencil, Printer, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { DataTable } from '@/components/nexus/DataTable';
import { NexusCard } from '@/components/nexus/NexusCard';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { expedicaoService } from '@/services/api/expedicao';
import { apiErrorMessage } from '@/services/api/config';
import { PopupBlockedError, visualizarPdfEmNovaAba } from '@/lib/downloadBlobFile';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import type { ExpedicaoItem, ExpedicaoResumo, StatusExpedicao, TipoOperacaoExpedicao } from '@/types/expedicao';
import { STATUS_EXPEDICAO, TIPOS_OPERACAO_EXPEDICAO } from '@/types/expedicao';
import {
  fmtDataBr,
  isStatusTerminalExpedicao,
  LABEL_STATUS_EXPEDICAO,
  LABEL_TIPO_OPERACAO,
  vinculosResumo,
} from '@/lib/expedicaoUi';

const KPI_CARDS: { key: Exclude<keyof ExpedicaoResumo, 'por_status'>; label: string; filter?: { status: StatusExpedicao } }[] = [
  { key: 'rota_hoje', label: 'Paradas na rota de hoje' },
  { key: 'coletas_hoje', label: 'Coletas hoje' },
  { key: 'aguardando_separacao', label: 'Aguard. separação', filter: { status: 'AGUARDANDO_SEPARACAO' } },
  { key: 'motorista_enviado', label: 'Motorista na rua', filter: { status: 'MOTORISTA_ENVIADO' } },
  { key: 'chegou_local', label: 'Chegou ao local', filter: { status: 'CHEGOU_LOCAL' } },
  { key: 'entregues_hoje', label: 'Entregues hoje' },
  { key: 'canhotos_pendentes', label: 'Canhotos pendentes' },
  { key: 'ocorrencia', label: 'Ocorrências', filter: { status: 'OCORRENCIA' } },
];

function parseStatusParam(raw: string | null): StatusExpedicao | '' {
  if (!raw) return '';
  const trimmed = raw.trim().toUpperCase();
  return (STATUS_EXPEDICAO as readonly string[]).includes(trimmed)
    ? (trimmed as StatusExpedicao)
    : '';
}

function parseTipoParam(raw: string | null): TipoOperacaoExpedicao | '' {
  if (!raw) return '';
  const trimmed = raw.trim().toUpperCase();
  return (TIPOS_OPERACAO_EXPEDICAO as readonly string[]).includes(trimmed)
    ? (trimmed as TipoOperacaoExpedicao)
    : '';
}

function parsePositiveIdParam(raw: string | null): string {
  if (!raw) return '';
  const trimmed = raw.trim();
  return /^[1-9]\d*$/.test(trimmed) ? trimmed : '';
}

function parseDateParam(raw: string | null): string {
  if (!raw) return '';
  const trimmed = raw.trim();
  return /^\d{4}-\d{2}-\d{2}$/.test(trimmed) ? trimmed : '';
}

function parseBoolParam(raw: string | null): string {
  if (!raw) return '';
  const v = raw.trim().toLowerCase();
  return v === '1' || v === 'true' || v === 'sim' ? '1' : '';
}

const Expedicao = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const statusFromUrl = parseStatusParam(searchParams.get('status'));
  const tipoFromUrl = parseTipoParam(searchParams.get('tipo_operacao'));
  const motoristaFromUrl = (searchParams.get('motorista') || '').trim();
  const prevEntregaDeFromUrl = parseDateParam(searchParams.get('prev_entrega_de'));
  const prevEntregaAteFromUrl = parseDateParam(searchParams.get('prev_entrega_ate'));
  const atrasadasFromUrl = parseBoolParam(searchParams.get('atrasadas') || searchParams.get('atraso'));
  const pedidoVendaIdFromUrl = parsePositiveIdParam(searchParams.get('pedido_venda_id'));
  const nfeSaidaIdFromUrl = parsePositiveIdParam(searchParams.get('nfe_saida_id'));
  const alocacaoIdFromUrl = parsePositiveIdParam(searchParams.get('alocacao_atendimento_id'));
  const expedicaoIdFromUrl = parsePositiveIdParam(searchParams.get('expedicao'));

  const initialFilters = useMemo(() => {
    const out: Record<string, string> = {};
    if (statusFromUrl) out.status = statusFromUrl;
    if (tipoFromUrl) out.tipo_operacao = tipoFromUrl;
    if (motoristaFromUrl) out.motorista = motoristaFromUrl;
    if (prevEntregaDeFromUrl) out.prev_entrega_de = prevEntregaDeFromUrl;
    if (prevEntregaAteFromUrl) out.prev_entrega_ate = prevEntregaAteFromUrl;
    if (atrasadasFromUrl) out.atrasadas = atrasadasFromUrl;
    if (pedidoVendaIdFromUrl) out.pedido_venda_id = pedidoVendaIdFromUrl;
    if (nfeSaidaIdFromUrl) out.nfe_saida_id = nfeSaidaIdFromUrl;
    if (alocacaoIdFromUrl) out.alocacao_atendimento_id = alocacaoIdFromUrl;
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const [resumo, setResumo] = useState<ExpedicaoResumo | null>(null);
  const [etiquetaLoadingId, setEtiquetaLoadingId] = useState<number | null>(null);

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
    setFilters,
    loading,
    error,
    reload,
  } = usePaginatedList<ExpedicaoItem>({
    initialFilters,
    fetchPage: async (params) => {
      const data = await expedicaoService.listPaginated(params);
      if (data.resumo) setResumo(data.resumo);
      return data;
    },
  });

  useEffect(() => {
    if (expedicaoIdFromUrl) {
      navigate(`/expedicao/${expedicaoIdFromUrl}`, { replace: true });
    }
  }, [expedicaoIdFromUrl, navigate]);

  useEffect(() => {
    setFilters((prev) => {
      const next: Record<string, string> = {};
      if (statusFromUrl) next.status = statusFromUrl;
      if (tipoFromUrl) next.tipo_operacao = tipoFromUrl;
      if (motoristaFromUrl) next.motorista = motoristaFromUrl;
      if (prevEntregaDeFromUrl) next.prev_entrega_de = prevEntregaDeFromUrl;
      if (prevEntregaAteFromUrl) next.prev_entrega_ate = prevEntregaAteFromUrl;
      if (atrasadasFromUrl) next.atrasadas = atrasadasFromUrl;
      if (pedidoVendaIdFromUrl) next.pedido_venda_id = pedidoVendaIdFromUrl;
      if (nfeSaidaIdFromUrl) next.nfe_saida_id = nfeSaidaIdFromUrl;
      if (alocacaoIdFromUrl) next.alocacao_atendimento_id = alocacaoIdFromUrl;
      const same =
        (prev.status || '') === (next.status || '') &&
        (prev.tipo_operacao || '') === (next.tipo_operacao || '') &&
        (prev.motorista || '') === (next.motorista || '') &&
        (prev.prev_entrega_de || '') === (next.prev_entrega_de || '') &&
        (prev.prev_entrega_ate || '') === (next.prev_entrega_ate || '') &&
        (prev.atrasadas || '') === (next.atrasadas || '') &&
        (prev.pedido_venda_id || '') === (next.pedido_venda_id || '') &&
        (prev.nfe_saida_id || '') === (next.nfe_saida_id || '') &&
        (prev.alocacao_atendimento_id || '') === (next.alocacao_atendimento_id || '');
      return same ? prev : next;
    });
  }, [
    statusFromUrl,
    tipoFromUrl,
    motoristaFromUrl,
    prevEntregaDeFromUrl,
    prevEntregaAteFromUrl,
    atrasadasFromUrl,
    pedidoVendaIdFromUrl,
    nfeSaidaIdFromUrl,
    alocacaoIdFromUrl,
    setFilters,
  ]);

  const filterParams = useMemo(
    () => ({
      search: filters.search || search || '',
      status: filters.status || '',
      tipo_operacao: filters.tipo_operacao || '',
      motorista: filters.motorista || '',
      prev_entrega_de: filters.prev_entrega_de || '',
      prev_entrega_ate: filters.prev_entrega_ate || '',
      atrasadas: filters.atrasadas || '',
    }),
    [filters, search],
  );

  const updateUrlParam = useCallback(
    (patch: Record<string, string>) => {
      const next = new URLSearchParams(searchParams);
      for (const [k, v] of Object.entries(patch)) {
        if (v) next.set(k, v);
        else next.delete(k);
      }
      setSearchParams(next, { replace: true });
    },
    [searchParams, setSearchParams],
  );

  const handleStatusFilterChange = (value: string) => {
    setFilter('status', value);
    updateUrlParam({ status: value });
  };

  const handleTipoFilterChange = (value: string) => {
    setFilter('tipo_operacao', value);
    updateUrlParam({ tipo_operacao: value });
  };

  const handleMotoristaFilterChange = (value: string) => {
    setFilter('motorista', value);
    updateUrlParam({ motorista: value.trim() });
  };

  const handlePrevEntregaDeChange = (value: string) => {
    setFilter('prev_entrega_de', value);
    updateUrlParam({ prev_entrega_de: value });
  };

  const handlePrevEntregaAteChange = (value: string) => {
    setFilter('prev_entrega_ate', value);
    updateUrlParam({ prev_entrega_ate: value });
  };

  const handleAtrasadasToggle = (checked: boolean) => {
    const val = checked ? '1' : '';
    setFilter('atrasadas', val);
    updateUrlParam({ atrasadas: val, atraso: '' });
  };

  const temFiltrosOperacionaisAtivos = Boolean(
    filterParams.status ||
      filterParams.tipo_operacao ||
      filterParams.motorista ||
      filterParams.prev_entrega_de ||
      filterParams.prev_entrega_ate ||
      filterParams.atrasadas,
  );

  const limparFiltrosOperacionais = () => {
    const nextFilters: Record<string, string> = {};
    if (pedidoVendaIdFromUrl) nextFilters.pedido_venda_id = pedidoVendaIdFromUrl;
    if (nfeSaidaIdFromUrl) nextFilters.nfe_saida_id = nfeSaidaIdFromUrl;
    if (alocacaoIdFromUrl) nextFilters.alocacao_atendimento_id = alocacaoIdFromUrl;
    setFilters(nextFilters);
    updateUrlParam({
      status: '',
      tipo_operacao: '',
      motorista: '',
      prev_entrega_de: '',
      prev_entrega_ate: '',
      atrasadas: '',
      atraso: '',
    });
  };

  const applyKpiFilter = (filter?: { status: StatusExpedicao }) => {
    const nextStatus = filter?.status || '';
    const nextFilters: Record<string, string> = {};
    if (nextStatus) nextFilters.status = nextStatus;
    if (pedidoVendaIdFromUrl) nextFilters.pedido_venda_id = pedidoVendaIdFromUrl;
    if (nfeSaidaIdFromUrl) nextFilters.nfe_saida_id = nfeSaidaIdFromUrl;
    if (alocacaoIdFromUrl) nextFilters.alocacao_atendimento_id = alocacaoIdFromUrl;
    setFilters(nextFilters);
    updateUrlParam({
      status: nextStatus,
      tipo_operacao: '',
      motorista: '',
      prev_entrega_de: '',
      prev_entrega_ate: '',
      atrasadas: '',
      atraso: '',
    });
  };

  const openCreate = () => {
    const params = new URLSearchParams();
    if (pedidoVendaIdFromUrl) params.set('pedido_venda_id', pedidoVendaIdFromUrl);
    if (nfeSaidaIdFromUrl) params.set('nfe_saida_id', nfeSaidaIdFromUrl);
    if (alocacaoIdFromUrl) params.set('alocacao_atendimento_id', alocacaoIdFromUrl);
    const qs = params.toString();
    navigate(qs ? `/expedicao/nova?${qs}` : '/expedicao/nova');
  };

  const openEdit = (item: ExpedicaoItem) => {
    navigate(`/expedicao/${item.id}`);
  };

  const handleDelete = (item: ExpedicaoItem) => {
    navigate(`/expedicao/${item.id}/excluir`, { state: { voltar: '/expedicao' } });
  };

  const handleEtiquetas = async (item: ExpedicaoItem) => {
    setEtiquetaLoadingId(item.id);
    try {
      await visualizarPdfEmNovaAba(() => expedicaoService.etiquetasPdf(item.id));
      toast.success(`Etiquetas ${item.codigo} prontas para impressão.`);
    } catch (e) {
      const mensagem = e instanceof PopupBlockedError ? e.message : apiErrorMessage(e, { fallback: 'Não foi possível gerar as etiquetas.' });
      toast.error(mensagem);
    } finally {
      setEtiquetaLoadingId(null);
    }
  };

  const openStatusPage = (item: ExpedicaoItem) => {
    navigate(`/expedicao/${item.id}/status`, { state: { voltar: '/expedicao' } });
  };

  const openCancelPage = (item: ExpedicaoItem) => {
    navigate(`/expedicao/${item.id}/cancelar`, { state: { voltar: '/expedicao' } });
  };

  const temFiltroVinculoUrl = Boolean(pedidoVendaIdFromUrl || nfeSaidaIdFromUrl || alocacaoIdFromUrl);

  return (
    <ListPageShell
      title="Expedição / Logística"
      description="Separação, conferência, rota do motorista (coleta com pedido de compra, entrega com NF-e na transportadora ou no cliente) e canhoto assinado na tela."
      onAdd={openCreate}
      addLabel="Nova expedição"
      searchValue={search}
      onSearch={setSearch}
      loading={loading}
      error={error ? 'Não foi possível carregar as expedições.' : null}
      onRetry={() => void reload()}
      empty={!loading && items.length === 0}
      emptyTitle="Nenhuma expedição encontrada."
      emptyActionLabel="Nova expedição"
      onEmptyAction={openCreate}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
      filters={
        <>

      <div className="mb-4 flex flex-wrap gap-2">
        <Link to="/expedicao/motorista" className="inline-flex min-h-[44px] items-center rounded-[10px] bg-nexus-orange px-4 text-[14px] font-bold text-white">
          Rota do motorista
        </Link>
        <Link to="/expedicao/canhotos" className="inline-flex min-h-[44px] items-center rounded-[10px] border border-border bg-card px-4 text-[14px] font-semibold">
          Canhotos assinados
        </Link>
        {resumo && (resumo.sem_motorista ?? 0) > 0 ? (
          <span className="inline-flex min-h-[44px] items-center rounded-[10px] bg-amber-50 px-3 text-[13.5px] font-semibold text-amber-800">
            {resumo.sem_motorista} expedição(ões) ativa(s) sem motorista atribuído
          </span>
        ) : null}
      </div>

      {resumo ? (
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2 mb-4">
          {KPI_CARDS.map((card) => (
            <button
              key={card.key}
              type="button"
              className="text-left rounded-lg border border-border bg-card px-3 py-2 hover:bg-muted/50 transition-colors"
              onClick={() => applyKpiFilter(card.filter)}
            >
              <div className="text-2xl font-semibold tabular-nums">{resumo[card.key] ?? 0}</div>
              <div className="text-xs text-muted-foreground leading-snug">{card.label}</div>
            </button>
          ))}
        </div>
      ) : null}

      <NexusCard className="p-4 mb-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div>
            <label htmlFor="expedicao-filtro-status" className="erp-label">Status</label>
            <select
              id="expedicao-filtro-status"
              aria-label="Filtrar por status"
              className="erp-select mt-1 w-full"
              value={filterParams.status}
              onChange={(e) => handleStatusFilterChange(e.target.value)}
            >
              <option value="">Todos</option>
              {STATUS_EXPEDICAO.map((s) => (
                <option key={s} value={s}>
                  {LABEL_STATUS_EXPEDICAO[s]}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="expedicao-filtro-tipo" className="erp-label">Tipo de operação</label>
            <select
              id="expedicao-filtro-tipo"
              aria-label="Filtrar por tipo de operação"
              className="erp-select mt-1 w-full"
              value={filterParams.tipo_operacao}
              onChange={(e) => handleTipoFilterChange(e.target.value)}
            >
              <option value="">Todos</option>
              {TIPOS_OPERACAO_EXPEDICAO.map((t) => (
                <option key={t} value={t}>
                  {LABEL_TIPO_OPERACAO[t]}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="expedicao-filtro-motorista" className="erp-label">Motorista / Transportadora</label>
            <input
              id="expedicao-filtro-motorista"
              aria-label="Filtrar por motorista ou transportadora"
              className="erp-input mt-1 w-full"
              placeholder="Nome do motorista ou transportadora..."
              value={filterParams.motorista}
              onChange={(e) => handleMotoristaFilterChange(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="expedicao-filtro-prev-de" className="erp-label">Prev. entrega (de)</label>
            <input
              id="expedicao-filtro-prev-de"
              type="date"
              aria-label="Previsão de entrega a partir de"
              className="erp-input mt-1 w-full"
              value={filterParams.prev_entrega_de}
              onChange={(e) => handlePrevEntregaDeChange(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="expedicao-filtro-prev-ate" className="erp-label">Prev. entrega (até)</label>
            <input
              id="expedicao-filtro-prev-ate"
              type="date"
              aria-label="Previsão de entrega até"
              className="erp-input mt-1 w-full"
              value={filterParams.prev_entrega_ate}
              onChange={(e) => handlePrevEntregaAteChange(e.target.value)}
            />
          </div>
        </div>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2.5 text-xs">
          <label className="inline-flex items-center gap-2 font-medium text-foreground cursor-pointer">
            <input
              type="checkbox"
              aria-label="Filtrar somente expedições em atraso"
              checked={Boolean(filterParams.atrasadas)}
              onChange={(e) => handleAtrasadasToggle(e.target.checked)}
            />
            <span>
              Somente em atraso
              {typeof resumo?.atrasadas === 'number' && resumo.atrasadas > 0 ? ` (${resumo.atrasadas})` : ''}
            </span>
          </label>
          {temFiltrosOperacionaisAtivos ? (
            <button
              type="button"
              className="font-medium text-primary hover:underline"
              onClick={limparFiltrosOperacionais}
            >
              Limpar filtros
            </button>
          ) : null}
        </div>
        {temFiltroVinculoUrl ? (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-2.5 text-xs">
            <span className="text-muted-foreground">
              Filtrado por vínculo de origem:
              {pedidoVendaIdFromUrl ? ` PV #${pedidoVendaIdFromUrl}` : ''}
              {nfeSaidaIdFromUrl ? ` NF-e #${nfeSaidaIdFromUrl}` : ''}
              {alocacaoIdFromUrl ? ` Alocação #${alocacaoIdFromUrl}` : ''}
            </span>
            <button
              type="button"
              className="font-medium text-primary hover:underline"
              onClick={() => {
                setFilters({});
                setSearchParams(new URLSearchParams(), { replace: true });
              }}
            >
              Limpar filtro de vínculo
            </button>
          </div>
        ) : null}
      </NexusCard>
        </>
      }
    >
          <DataTable mobileMode="cards">
            <thead>
              <tr>
                <th>Código</th>
                <th>Tipo</th>
                <th>Status</th>
                <th>Cliente / Fornecedor</th>
                <th>Transportadora / Motorista</th>
                <th>Prev. entrega</th>
                <th>Vínculos</th>
                <th className="w-28">Ações</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => {
                  const terminal = isStatusTerminalExpedicao(item.status);
                  return (
                    <tr key={item.id}>
                      <td className="font-medium tabular-nums">
                        <Link
                          to={`/expedicao/${item.id}`}
                          className="text-foreground hover:text-primary hover:underline"
                        >
                          {item.codigo}
                        </Link>
                      </td>
                      <td className="text-sm">{item.tipo_operacao_label || LABEL_TIPO_OPERACAO[item.tipo_operacao]}</td>
                      <td>
                        <StatusBadge status={item.status_label || LABEL_STATUS_EXPEDICAO[item.status]} />
                      </td>
                      <td className="text-sm">
                        <div>{item.cliente_nome || '—'}</div>
                        {item.fornecedor_nome ? (
                          <div className="text-xs text-muted-foreground">{item.fornecedor_nome}</div>
                        ) : null}
                      </td>
                      <td className="text-sm">
                        <div>{item.transportadora_nome || '—'}</div>
                        {item.motorista_nome ? (
                          <div className="text-xs text-muted-foreground">{item.motorista_nome}</div>
                        ) : null}
                      </td>
                      <td className="text-sm tabular-nums">
                        <div>{fmtDataBr(item.data_prevista_entrega)}</div>
                        {item.em_atraso ? (
                          <span className="mt-0.5 inline-block rounded bg-destructive/15 px-1.5 py-0.5 text-[10px] font-semibold text-destructive">
                            Em atraso
                          </span>
                        ) : null}
                      </td>
                      <td className="text-xs text-muted-foreground max-w-[200px] truncate" title={vinculosResumo(item)}>
                        <div>{vinculosResumo(item)}</div>
                        {item.pedido_cliente_numero ? (
                          <div className="font-mono text-[10px] text-foreground">
                            OC: {item.pedido_cliente_numero}
                          </div>
                        ) : null}
                      </td>
                      <td>
                        <div className="flex flex-wrap gap-1">
                          <button type="button" className="erp-btn-ghost erp-btn-sm" title="Abrir detalhe" onClick={() => openEdit(item)}>
                            <Pencil className="h-4 w-4" />
                          </button>
                          {item.status !== 'CANCELADO' ? (
                            <button
                              type="button"
                              className="erp-btn-ghost erp-btn-sm"
                              title="Imprimir etiquetas"
                              aria-label={`Imprimir etiquetas da expedição ${item.codigo}`}
                              onClick={() => void handleEtiquetas(item)}
                              disabled={etiquetaLoadingId === item.id}
                            >
                              <Printer className={`h-4 w-4 ${etiquetaLoadingId === item.id ? 'animate-pulse' : ''}`} />
                            </button>
                          ) : null}
                          {!terminal ? (
                            <button
                              type="button"
                              className="erp-btn-ghost erp-btn-sm"
                              title="Alterar status"
                              aria-label={`Alterar status da expedição ${item.codigo}`}
                              onClick={() => openStatusPage(item)}
                            >
                              <MoreHorizontal className="h-4 w-4" />
                            </button>
                          ) : null}
                          {!terminal ? (
                            <button
                              type="button"
                              className="erp-btn-ghost erp-btn-sm text-destructive"
                              title="Cancelar"
                              aria-label={`Cancelar expedição ${item.codigo}`}
                              onClick={() => openCancelPage(item)}
                            >
                              <Ban className="h-4 w-4" />
                            </button>
                          ) : null}
                          {item.status === 'RASCUNHO' ? (
                            <button
                              type="button"
                              className="erp-btn-ghost erp-btn-sm text-destructive"
                              title="Excluir rascunho"
                              onClick={() => handleDelete(item)}
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  );
              })}
            </tbody>
          </DataTable>
    </ListPageShell>
  );
};

export default Expedicao;
