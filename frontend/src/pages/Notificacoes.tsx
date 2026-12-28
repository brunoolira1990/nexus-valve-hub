import { Archive, ArrowLeft, Bell, BellRing, Check, ExternalLink, RefreshCw, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { PageHeader } from '@/components/PageHeader';
import { TableSkeleton } from '@/components/nexus/Skeleton';
import { EmptyState, ErrorState } from '@/components/list/ListStates';
import { PaginationControls } from '@/components/list/PaginationControls';
import { KpiLista } from '@/components/list/resumoLista';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { apiErrorMessage } from '@/services/api/config';
import {
  notificacoesService,
  type Notificacao,
  type NotificacaoListParams,
  type NotificacaoResumo,
} from '@/services/api/notificacoes';
import type { ListQueryParams } from '@/lib/apiList';

const modules = [
  ['CRM', 'Relacionamento com clientes'],
  ['COMERCIAL', 'Comercial'],
  ['FINANCEIRO', 'Financeiro'],
  ['ESTOQUE', 'Estoque'],
  ['QUALIDADE', 'Qualidade'],
  ['COMPRAS', 'Compras'],
  ['FISCAL', 'Fiscal'],
  ['CADASTROS', 'Cadastros'],
  ['ATENDIMENTOS', 'Atendimentos'],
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

type Agrupamento = '' | 'tipo' | 'empresa' | 'modulo';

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

function rotuloGrupo(item: Notificacao, agrupamento: Agrupamento): string {
  if (agrupamento === 'tipo') return item.tipo_label;
  if (agrupamento === 'empresa') return item.empresa_nome || 'Sem empresa vinculada';
  if (agrupamento === 'modulo') return item.modulo_label;
  return '';
}

const Notificacoes = () => {
  const navigate = useNavigate();
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionInfo, setActionInfo] = useState<string | null>(null);
  const [markingAll, setMarkingAll] = useState(false);
  const [limpando, setLimpando] = useState(false);
  const [confirmarLimpeza, setConfirmarLimpeza] = useState(false);
  const [resumo, setResumo] = useState<NotificacaoResumo | null>(null);
  const [agrupamento, setAgrupamento] = useState<Agrupamento>('tipo');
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

  const carregarResumo = useCallback(async () => {
    try {
      setResumo(await notificacoesService.resumo());
    } catch {
      // KPI é apoio: a lista continua utilizável sem o resumo.
      setResumo(null);
    }
  }, []);

  useEffect(() => {
    void carregarResumo();
  }, [carregarResumo]);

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

  const recarregarTudo = useCallback(() => {
    void reload();
    void carregarResumo();
  }, [reload, carregarResumo]);

  const markRead = async (item: Notificacao) => {
    if (item.lida) return;
    setActionError(null);
    try {
      await notificacoesService.marcarLida(item.id);
      recarregarTudo();
    } catch (err) {
      setActionError(apiErrorMessage(err, { fallback: 'Não foi possível marcar a notificação como lida.' }));
    }
  };

  const archive = async (item: Notificacao) => {
    setActionError(null);
    try {
      await notificacoesService.arquivar(item.id);
      recarregarTudo();
    } catch (err) {
      setActionError(apiErrorMessage(err, { fallback: 'Não foi possível arquivar a notificação.' }));
    }
  };

  const temFiltroAtivo = Boolean(
    filters.modulo || filters.tipo || filters.prioridade || filters.empresa || filters.lida,
  );

  const markAllRead = async () => {
    setActionError(null);
    setActionInfo(null);
    setMarkingAll(true);
    try {
      const res = await notificacoesService.marcarTodasLidas({
        modulo: filters.modulo || undefined,
        tipo: filters.tipo || undefined,
        prioridade: filters.prioridade || undefined,
        empresa: filters.empresa || undefined,
      });
      setActionInfo(
        res.atualizadas > 0
          ? `${res.atualizadas} notificação(ões) marcada(s) como lida(s).`
          : 'Nenhuma notificação não lida neste recorte.',
      );
      recarregarTudo();
    } catch (err) {
      setActionError(apiErrorMessage(err, { fallback: 'Não foi possível marcar todas as notificações.' }));
    } finally {
      setMarkingAll(false);
    }
  };

  const limparAntigas = async () => {
    if (!confirmarLimpeza) {
      setConfirmarLimpeza(true);
      return;
    }
    setConfirmarLimpeza(false);
    setActionError(null);
    setActionInfo(null);
    setLimpando(true);
    try {
      const res = await notificacoesService.limparAntigas(30);
      setActionInfo(
        res.arquivadas > 0
          ? `${res.arquivadas} notificação(ões) lida(s) com mais de 30 dias arquivada(s).`
          : 'Nenhuma notificação lida com mais de 30 dias para arquivar.',
      );
      recarregarTudo();
    } catch (err) {
      setActionError(apiErrorMessage(err, { fallback: 'Não foi possível limpar as notificações antigas.' }));
    } finally {
      setLimpando(false);
    }
  };

  const openNotification = async (item: Notificacao) => {
    await markRead(item);
    if (item.url_destino) navigate(item.url_destino);
  };

  // Agrupamento visual da página atual (tipo/empresa/módulo), mantendo a
  // ordem cronológica dentro de cada grupo.
  const grupos = useMemo(() => {
    if (!agrupamento) return [{ rotulo: '', itens: items }];
    const mapa = new Map<string, Notificacao[]>();
    for (const item of items) {
      const rotulo = rotuloGrupo(item, agrupamento);
      const lista = mapa.get(rotulo);
      if (lista) lista.push(item);
      else mapa.set(rotulo, [item]);
    }
    return [...mapa.entries()].map(([rotulo, itens]) => ({ rotulo, itens }));
  }, [items, agrupamento]);

  const chipClasse = (ativo: boolean) =>
    `inline-flex h-8 items-center gap-1.5 rounded-full border px-3 text-xs font-semibold transition-colors ${
      ativo
        ? 'border-nexus-orange bg-nexus-orange/10 text-foreground'
        : 'border-border bg-card text-muted-foreground hover:text-foreground'
    }`;

  return (
    <div>
      <Link to="/apps" className="nexus-back-btn">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Voltar para o início
      </Link>
      <PageHeader
        title="Notificações"
        description="Pendências e avisos das suas áreas — comece pelas não lidas de alta prioridade."
        actions={
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className="erp-btn-outline"
              onClick={() => void limparAntigas()}
              disabled={limpando}
              title="Arquiva notificações já lidas com mais de 30 dias (não apaga)"
            >
              <Trash2 className="h-4 w-4" />{' '}
              {limpando
                ? 'Limpando...'
                : confirmarLimpeza
                  ? 'Confirmar: arquivar lidas +30 dias'
                  : 'Limpar antigas'}
            </button>
            <button type="button" className="erp-btn-outline" onClick={() => void markAllRead()} disabled={markingAll}>
              <Check className="h-4 w-4" />{' '}
              {markingAll
                ? 'Marcando...'
                : temFiltroAtivo
                  ? 'Marcar filtradas como lidas'
                  : 'Marcar todas como lidas'}
            </button>
          </div>
        }
      />

      {resumo ? (
        <div className="mb-3.5 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <button type="button" className="text-left" onClick={() => setFilter('lida', 'false')}>
            <KpiLista
              rotulo="Não lidas"
              valor={String(resumo.nao_lidas)}
              detalhe={`de ${resumo.total} no total`}
              alerta={resumo.nao_lidas > 0}
            />
          </button>
          <button type="button" className="text-left" onClick={() => setFilter('prioridade', 'ALTA')}>
            <KpiLista
              rotulo="Alta prioridade"
              valor={String(resumo.alta_prioridade)}
              detalhe="alta ou crítica, ainda não lidas"
              alerta={resumo.alta_prioridade > 0}
            />
          </button>
          <KpiLista rotulo="Hoje" valor={String(resumo.hoje)} detalhe="recebidas hoje" />
          <KpiLista
            rotulo="Empresas"
            valor={String(resumo.por_empresa.filter((e) => e.empresa_id !== null).length)}
            detalhe={
              resumo.por_empresa.some((e) => e.empresa_id === null)
                ? 'mais avisos sem empresa vinculada'
                : 'com avisos para você'
            }
          />
        </div>
      ) : null}

      {/* Agrupamentos clicáveis: tipo e empresa, com não lidas em destaque */}
      {resumo && (resumo.por_tipo.length > 0 || resumo.por_empresa.length > 1) ? (
        <div className="mb-3.5 space-y-2">
          {resumo.por_tipo.length > 0 ? (
            <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Filtrar por tipo">
              <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Tipo</span>
              <button
                type="button"
                className={chipClasse(!filters.tipo)}
                aria-pressed={!filters.tipo}
                onClick={() => setFilter('tipo', '')}
              >
                Todos
              </button>
              {resumo.por_tipo.map((grupo) => (
                <button
                  key={grupo.valor}
                  type="button"
                  className={chipClasse(filters.tipo === grupo.valor)}
                  aria-pressed={filters.tipo === grupo.valor}
                  onClick={() => setFilter('tipo', filters.tipo === grupo.valor ? '' : grupo.valor)}
                >
                  {grupo.rotulo}
                  <span className="tabular-nums">
                    {grupo.nao_lidas > 0 ? `${grupo.nao_lidas} não lida(s)` : grupo.total}
                  </span>
                </button>
              ))}
            </div>
          ) : null}
          {resumo.por_empresa.length > 1 ? (
            <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Filtrar por empresa">
              <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Empresa</span>
              <button
                type="button"
                className={chipClasse(!filters.empresa)}
                aria-pressed={!filters.empresa}
                onClick={() => setFilter('empresa', '')}
              >
                Todas
              </button>
              {resumo.por_empresa.map((grupo) => {
                const valor = grupo.empresa_id === null ? 'sem-empresa' : String(grupo.empresa_id);
                return (
                  <button
                    key={valor}
                    type="button"
                    className={chipClasse(filters.empresa === valor)}
                    aria-pressed={filters.empresa === valor}
                    onClick={() => setFilter('empresa', filters.empresa === valor ? '' : valor)}
                  >
                    {grupo.empresa_nome}
                    <span className="tabular-nums">
                      {grupo.nao_lidas > 0 ? `${grupo.nao_lidas} não lida(s)` : grupo.total}
                    </span>
                  </button>
                );
              })}
            </div>
          ) : null}
        </div>
      ) : null}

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
        <select
          className="h-10 rounded-full border border-border bg-card px-3.5 text-[13.5px] font-semibold text-muted-foreground"
          value={agrupamento}
          onChange={(event) => setAgrupamento(event.target.value as Agrupamento)}
          aria-label="Agrupar notificações"
        >
          <option value="tipo">Agrupar por tipo</option>
          <option value="empresa">Agrupar por empresa</option>
          <option value="modulo">Agrupar por módulo</option>
          <option value="">Sem agrupar</option>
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
        <button type="button" className="erp-btn-outline erp-btn-sm" onClick={recarregarTudo} title="Atualizar">
          <RefreshCw className="h-4 w-4" /> Atualizar
        </button>
      </div>

      {actionError ? <p className="mb-4 rounded-[10px] border border-destructive/30 bg-destructive-soft px-3.5 py-2.5 text-sm text-destructive">{actionError}</p> : null}
      {actionInfo ? <p className="mb-4 rounded-[10px] border border-border bg-card px-3.5 py-2.5 text-sm text-muted-foreground">{actionInfo}</p> : null}
      {error ? <ErrorState onRetry={() => void reload()} /> : null}
      {loading ? <TableSkeleton rows={7} cols={6} /> : null}
      {!loading && !error ? (
        <div className="nexus-card overflow-hidden">
          {items.length === 0 ? (
            <EmptyState message="Nenhuma notificação encontrada para os filtros selecionados." />
          ) : grupos.map((grupo) => (
            <div key={grupo.rotulo || 'sem-grupo'}>
              {grupo.rotulo ? (
                <p className="border-b border-border/60 bg-muted/30 px-4 py-1.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                  {grupo.rotulo} · {grupo.itens.length}
                </p>
              ) : null}
              {grupo.itens.map((item) => (
                <div key={item.id} className={`nexus-list-item ${item.lida ? '' : 'unread'}`}>
                  <span className="ic"><Bell className="h-5 w-5" aria-hidden /></span>
                  <button type="button" className="min-w-0 flex-1 text-left" onClick={() => void openNotification(item)}>
                    <b className="block truncate text-[14.5px]" title={item.titulo}>{item.titulo}</b>
                    <span className="mt-0.5 block text-[13px] leading-[1.5] text-muted-foreground">{item.mensagem}</span>
                    <span className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                      {item.modulo_label} · {item.tipo_label}
                      {item.empresa_nome ? <> · {item.empresa_nome}</> : null}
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
