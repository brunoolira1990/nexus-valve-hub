import { Archive, ArrowLeft, Bell, BellRing, Check, ExternalLink, RefreshCw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { PageHeader } from '@/components/PageHeader';
import { TableSkeleton } from '@/components/nexus/Skeleton';
import { EmptyState, ErrorState } from '@/components/list/ListStates';
import { PaginationControls } from '@/components/list/PaginationControls';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { apiErrorMessage } from '@/services/api/config';
import {
  notificacoesService,
  type Notificacao,
  type NotificacaoListParams,
} from '@/services/api/notificacoes';
import type { ListQueryParams } from '@/lib/apiList';

const modules = [
  ['CRM', 'CRM'],
  ['COMERCIAL', 'Comercial'],
  ['FINANCEIRO', 'Financeiro'],
  ['ESTOQUE', 'Estoque'],
  ['QUALIDADE', 'Qualidade'],
  ['COMPRAS', 'Compras'],
  ['FISCAL', 'Fiscal'],
  ['SISTEMA', 'Sistema'],
] as const;

const priorities = [
  ['CRITICA', 'Crítica'],
  ['ALTA', 'Alta'],
  ['NORMAL', 'Normal'],
  ['BAIXA', 'Baixa'],
] as const;

const priorityClass: Record<string, string> = {
  CRITICA: 'bg-destructive/10 text-destructive',
  ALTA: 'bg-warning-soft text-warning-soft-foreground',
  NORMAL: 'bg-primary/10 text-primary',
  BAIXA: 'bg-muted text-muted-foreground',
};

const formatDateTime = (value: string) => {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat('pt-BR', {
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(date);
};

const fetchNotificationsPage = (params: ListQueryParams) =>
  notificacoesService.listPaginated(params as NotificacaoListParams);

const Notificacoes = () => {
  const navigate = useNavigate();
  const [actionError, setActionError] = useState<string | null>(null);
  const [markingAll, setMarkingAll] = useState(false);
  const [desktopPermission, setDesktopPermission] = useState<NotificationPermission | 'unsupported'>('unsupported');

  useEffect(() => {
    if (typeof window !== 'undefined' && 'Notification' in window) {
      setDesktopPermission(window.Notification.permission);
    }
  }, []);

  const requestDesktopPermission = async () => {
    if (typeof window === 'undefined' || !('Notification' in window)) {
      setDesktopPermission('unsupported');
      return;
    }
    setDesktopPermission(await window.Notification.requestPermission());
  };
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
  } = usePaginatedList<Notificacao>({ fetchPage: fetchNotificationsPage });

  const markRead = async (item: Notificacao) => {
    if (item.lida) return;
    setActionError(null);
    try {
      await notificacoesService.marcarLida(item.id);
      void reload();
    } catch (err) {
      setActionError(apiErrorMessage(err, { fallback: 'Não foi possível marcar a notificação como lida.' }));
    }
  };

  const archive = async (item: Notificacao) => {
    setActionError(null);
    try {
      await notificacoesService.arquivar(item.id);
      void reload();
    } catch (err) {
      setActionError(apiErrorMessage(err, { fallback: 'Não foi possível arquivar a notificação.' }));
    }
  };

  const markAllRead = async () => {
    setActionError(null);
    setMarkingAll(true);
    try {
      await notificacoesService.marcarTodasLidas();
      void reload();
    } catch (err) {
      setActionError(apiErrorMessage(err, { fallback: 'Não foi possível marcar todas as notificações.' }));
    } finally {
      setMarkingAll(false);
    }
  };

  const openNotification = async (item: Notificacao) => {
    await markRead(item);
    if (item.url_destino) navigate(item.url_destino);
  };

  return (
    <div>
      <Link to="/apps" className="nexus-back-btn">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Voltar para o início
      </Link>
      <PageHeader
        title="Notificações"
        description="Página própria — sem painel deslizando por cima da tela."
        actions={
          <button type="button" className="erp-btn-outline" onClick={() => void markAllRead()} disabled={markingAll}>
            <Check className="h-4 w-4" /> {markingAll ? 'Marcando...' : 'Marcar todas como lidas'}
          </button>
        }
      />

      <div className="mb-3.5 flex flex-wrap items-center gap-2.5">
        <input
          type="search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Buscar notificação..."
          aria-label="Buscar notificação"
          className="h-11 min-w-0 flex-1 basis-60 rounded-[10px] border border-border bg-card px-3.5 outline-none placeholder:text-muted-foreground focus:border-nexus-orange"
        />
        <select
          className="h-10 rounded-full border border-border bg-card px-3.5 text-[13.5px] font-semibold text-muted-foreground"
          value={filters.modulo || ''}
          onChange={(event) => setFilter('modulo', event.target.value)}
          aria-label="Filtrar por módulo"
        >
          <option value="">Todos os módulos</option>
          {modules.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
        <select
          className="h-10 rounded-full border border-border bg-card px-3.5 text-[13.5px] font-semibold text-muted-foreground"
          value={filters.prioridade || ''}
          onChange={(event) => setFilter('prioridade', event.target.value)}
          aria-label="Filtrar por prioridade"
        >
          <option value="">Todas as prioridades</option>
          {priorities.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
        <select
          className="h-10 rounded-full border border-border bg-card px-3.5 text-[13.5px] font-semibold text-muted-foreground"
          value={filters.lida || ''}
          onChange={(event) => setFilter('lida', event.target.value)}
          aria-label="Filtrar por leitura"
        >
          <option value="">Todas</option>
          <option value="false">Não lidas</option>
          <option value="true">Lidas</option>
        </select>
        <label className="inline-flex h-10 items-center gap-2 text-sm text-muted-foreground">
          <input
            type="checkbox"
            checked={filters.incluir_arquivadas === 'true'}
            onChange={(event) => setFilter('incluir_arquivadas', event.target.checked ? 'true' : '')}
          />
          Incluir arquivadas
        </label>
        {desktopPermission === 'default' ? (
          <button type="button" className="erp-btn-outline erp-btn-sm" onClick={() => void requestDesktopPermission()}>
            <BellRing className="h-4 w-4" /> Ativar alertas no PC
          </button>
        ) : desktopPermission === 'denied' ? (
          <span className="inline-flex items-center text-xs text-muted-foreground">Alertas do PC bloqueados no navegador</span>
        ) : null}
        <button type="button" className="erp-btn-outline erp-btn-sm" onClick={() => void reload()} title="Atualizar">
          <RefreshCw className="h-4 w-4" /> Atualizar
        </button>
      </div>

      {actionError ? <p className="mb-4 rounded-[10px] border border-destructive/30 bg-destructive-soft px-3.5 py-2.5 text-sm text-destructive">{actionError}</p> : null}
      {error ? <ErrorState onRetry={() => void reload()} /> : null}
      {loading ? <TableSkeleton rows={7} cols={6} /> : null}
      {!loading && !error ? (
        <div className="nexus-card overflow-hidden">
          {items.length === 0 ? (
            <EmptyState message="Nenhuma notificação encontrada para os filtros selecionados." />
          ) : items.map((item) => (
            <div key={item.id} className={`nexus-list-item ${item.lida ? '' : 'unread'}`}>
              <span className="ic"><Bell className="h-5 w-5" aria-hidden /></span>
              <button type="button" className="min-w-0 flex-1 text-left" onClick={() => void openNotification(item)}>
                <b className="block text-[14.5px]">{item.titulo}</b>
                <span className="mt-0.5 block text-[13px] leading-[1.5] text-muted-foreground">{item.mensagem}</span>
                <span className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                  {item.modulo_label} · {item.tipo_label}
                  <span className={`inline-flex rounded-full px-2 py-0.5 font-semibold ${priorityClass[item.prioridade] || priorityClass.NORMAL}`}>
                    {item.prioridade_label}
                  </span>
                  {item.lida ? 'Lida' : 'Não lida'}
                </span>
              </button>
              <time className="ml-auto whitespace-nowrap text-xs text-muted-foreground">{formatDateTime(item.criado_em)}</time>
              {!item.lida ? <span className="mt-1.5 h-[9px] w-[9px] shrink-0 rounded-full bg-nexus-orange" aria-hidden /> : null}
              <div className="flex shrink-0 gap-1">
                {!item.lida ? (
                  <button type="button" className="erp-btn-ghost erp-btn-sm" title="Marcar como lida" onClick={() => void markRead(item)}>
                    <Check className="h-4 w-4" />
                  </button>
                ) : null}
                {!item.arquivada ? (
                  <button type="button" className="erp-btn-ghost erp-btn-sm" title="Arquivar" onClick={() => void archive(item)}>
                    <Archive className="h-4 w-4" />
                  </button>
                ) : null}
                {item.url_destino ? (
                  <button type="button" className="erp-btn-ghost erp-btn-sm" title="Abrir" onClick={() => void openNotification(item)}>
                    <ExternalLink className="h-4 w-4" />
                  </button>
                ) : null}
              </div>
            </div>
          ))}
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
        </div>
      ) : null}
    </div>
  );
};

export default Notificacoes;
