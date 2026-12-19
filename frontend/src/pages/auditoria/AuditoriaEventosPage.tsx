import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge } from '@/components/nexus';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import {
  labelAcaoAuditoria,
  labelEntidadeAuditoria,
  labelModuloAuditoria,
  labelOperacaoAuditoria,
} from '@/lib/auditoriaHistorico';
import {
  auditoriaService,
  type AuditoriaEventosParams,
  type AuditoriaFiltros,
  type EventoAuditoria,
} from '@/services/api/auditoria';
import { apiErrorMessage, getApiErrorStatus, isApiForbidden } from '@/services/api/config';

const PAGE_SIZE = 20;

type FiltrosForm = {
  modulo: string;
  entidade: string;
  acao: string;
  operacao: string;
  usuario: string;
  inicio: string;
  fim: string;
};

const FILTROS_VAZIOS: FiltrosForm = {
  modulo: '',
  entidade: '',
  acao: '',
  operacao: '',
  usuario: '',
  inicio: '',
  fim: '',
};

function formatarDataLocal(iso: string): string {
  try {
    return new Date(iso).toLocaleString('pt-BR');
  } catch {
    return iso;
  }
}

/**
 * Módulo Auditoria: lista central de eventos da auditoria (Etapa 5),
 * somente leitura, com filtros por módulo, entidade, ação, usuário e
 * período. O detalhe de cada evento abre em página dedicada.
 */
export default function AuditoriaEventosPage() {
  const [opcoes, setOpcoes] = useState<AuditoriaFiltros | null>(null);
  const [form, setForm] = useState<FiltrosForm>(FILTROS_VAZIOS);
  const [aplicados, setAplicados] = useState<FiltrosForm>(FILTROS_VAZIOS);
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [eventos, setEventos] = useState<EventoAuditoria[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [semPermissao, setSemPermissao] = useState(false);

  useEffect(() => {
    let active = true;
    void auditoriaService
      .filtros()
      .then((data) => {
        if (active) setOpcoes(data);
      })
      .catch(() => {
        if (active) setOpcoes(null);
      });
    return () => {
      active = false;
    };
  }, []);

  const carregar = useCallback(async () => {
    setLoading(true);
    setError(null);
    setSemPermissao(false);
    const params: AuditoriaEventosParams = { page, page_size: PAGE_SIZE };
    if (aplicados.modulo) params.modulo = aplicados.modulo;
    if (aplicados.entidade) params.entidade = aplicados.entidade;
    if (aplicados.acao) params.acao = aplicados.acao;
    if (aplicados.operacao) params.operacao = aplicados.operacao;
    if (aplicados.usuario) params.usuario = Number(aplicados.usuario);
    if (aplicados.inicio) params.inicio = aplicados.inicio;
    if (aplicados.fim) params.fim = aplicados.fim;
    try {
      const data = await auditoriaService.eventos(params);
      setEventos(data.results || []);
      setCount(data.count || 0);
    } catch (err) {
      if (isApiForbidden(err) || getApiErrorStatus(err) === 403) {
        setSemPermissao(true);
        setError('Você não tem permissão para visualizar a auditoria.');
      } else {
        setError(apiErrorMessage(err, { fallback: 'Não foi possível carregar os eventos de auditoria.' }));
      }
      setEventos([]);
      setCount(0);
    } finally {
      setLoading(false);
    }
  }, [aplicados, page]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const entidadesDoModulo = useMemo(
    () =>
      (opcoes?.entidades ?? []).filter(
        (entidade) => !form.modulo || entidade.app_label === form.modulo,
      ),
    [opcoes, form.modulo],
  );

  const aplicar = () => {
    setPage(1);
    setAplicados(form);
  };

  const limpar = () => {
    setForm(FILTROS_VAZIOS);
    setPage(1);
    setAplicados(FILTROS_VAZIOS);
  };

  const campo = (
    label: string,
    controle: React.ReactNode,
  ) => (
    <label className="flex min-w-40 flex-1 flex-col gap-1 text-[13px] font-semibold text-muted-foreground sm:max-w-56">
      {label}
      {controle}
    </label>
  );

  const selectClass =
    'h-10 rounded-[10px] border border-border bg-card px-3 text-sm font-normal text-foreground';

  return (
    <ListPageShell
      title="Auditoria"
      description="Eventos da auditoria central: quem alterou o quê, quando e em qual registro. Somente leitura; valores protegidos nunca são exibidos."
      loading={loading}
      error={error}
      onRetry={() => void carregar()}
      empty={!loading && !error && eventos.length === 0}
      emptyTitle="Nenhum evento encontrado"
      emptyMessage={
        semPermissao
          ? 'Peça a permissão de visualização de auditoria para consultar os eventos.'
          : 'Ajuste os filtros ou aguarde novas alterações nos registros auditados.'
      }
      pagination={
        count > 0
          ? {
              page,
              pageSize: PAGE_SIZE,
              count,
              totalPages: Math.max(1, Math.ceil(count / PAGE_SIZE)),
              onPageChange: setPage,
              onPageSizeChange: () => undefined,
            }
          : undefined
      }
      filters={
        <div className="flex w-full flex-wrap items-end gap-2.5" data-testid="auditoria-filtros">
          {campo(
            'Módulo',
            <select
              aria-label="Módulo"
              className={selectClass}
              value={form.modulo}
              onChange={(event) =>
                setForm((atual) => ({ ...atual, modulo: event.target.value, entidade: '' }))
              }
            >
              <option value="">Todos</option>
              {(opcoes?.modulos ?? []).map((modulo) => (
                <option key={modulo} value={modulo}>
                  {labelModuloAuditoria(modulo)}
                </option>
              ))}
            </select>,
          )}
          {campo(
            'Entidade',
            <select
              aria-label="Entidade"
              className={selectClass}
              value={form.entidade}
              onChange={(event) => setForm((atual) => ({ ...atual, entidade: event.target.value }))}
            >
              <option value="">Todas</option>
              {entidadesDoModulo.map((entidade) => (
                <option
                  key={`${entidade.app_label}.${entidade.model_name}`}
                  value={entidade.model_name}
                >
                  {labelEntidadeAuditoria(entidade.app_label, entidade.model_name)}
                </option>
              ))}
            </select>,
          )}
          {campo(
            'Ação',
            <select
              aria-label="Ação"
              className={selectClass}
              value={form.acao}
              onChange={(event) => setForm((atual) => ({ ...atual, acao: event.target.value }))}
            >
              <option value="">Todas</option>
              {(opcoes?.acoes ?? []).map((acao) => (
                <option key={acao} value={acao}>
                  {labelAcaoAuditoria(acao)}
                </option>
              ))}
            </select>,
          )}
          {campo(
            'Operação',
            <select
              aria-label="Operação"
              className={selectClass}
              value={form.operacao}
              onChange={(event) => setForm((atual) => ({ ...atual, operacao: event.target.value }))}
            >
              <option value="">Todas</option>
              {(opcoes?.operacoes ?? ['CREATE', 'UPDATE']).map((operacao) => (
                <option key={operacao} value={operacao}>
                  {labelOperacaoAuditoria(operacao)}
                </option>
              ))}
            </select>,
          )}
          {campo(
            'Usuário',
            <select
              aria-label="Usuário"
              className={selectClass}
              value={form.usuario}
              onChange={(event) => setForm((atual) => ({ ...atual, usuario: event.target.value }))}
            >
              <option value="">Todos</option>
              {(opcoes?.usuarios ?? []).map((usuario) => (
                <option key={usuario.id} value={usuario.id}>
                  {usuario.nome}
                </option>
              ))}
            </select>,
          )}
          {campo(
            'De',
            <input
              aria-label="Data inicial"
              type="date"
              className={selectClass}
              value={form.inicio}
              onChange={(event) => setForm((atual) => ({ ...atual, inicio: event.target.value }))}
            />,
          )}
          {campo(
            'Até',
            <input
              aria-label="Data final"
              type="date"
              className={selectClass}
              value={form.fim}
              onChange={(event) => setForm((atual) => ({ ...atual, fim: event.target.value }))}
            />,
          )}
          <button type="button" className="erp-btn-primary" onClick={aplicar}>
            Filtrar
          </button>
          <button type="button" className="erp-btn-outline" onClick={limpar}>
            Limpar
          </button>
        </div>
      }
    >
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] text-sm">
          <thead>
            <tr className="border-b border-border text-left text-[13px] text-muted-foreground">
              <th className="px-4 py-3 font-semibold">Quando</th>
              <th className="px-4 py-3 font-semibold">Módulo / entidade</th>
              <th className="px-4 py-3 font-semibold">Registro</th>
              <th className="px-4 py-3 font-semibold">Evento</th>
              <th className="px-4 py-3 font-semibold">Usuário</th>
              <th className="px-4 py-3 font-semibold">Campos</th>
              <th className="px-4 py-3" aria-label="Ações" />
            </tr>
          </thead>
          <tbody>
            {eventos.map((evento) => (
              <tr
                key={evento.id}
                className="border-b border-border/60 last:border-0 hover:bg-muted/40"
                data-testid={`auditoria-lista-evento-${evento.id}`}
              >
                <td className="whitespace-nowrap px-4 py-3 tabular-nums text-muted-foreground">
                  {formatarDataLocal(evento.criado_em)}
                </td>
                <td className="px-4 py-3">
                  <span className="font-medium text-nexus-petrol">
                    {labelModuloAuditoria(evento.app_label)}
                  </span>
                  <span className="block text-xs text-muted-foreground">
                    {labelEntidadeAuditoria(evento.app_label, evento.model_name)}
                  </span>
                </td>
                <td className="px-4 py-3 tabular-nums">#{evento.object_id}</td>
                <td className="px-4 py-3">
                  {evento.acao ? (
                    <Badge variant="info">{labelAcaoAuditoria(evento.acao)}</Badge>
                  ) : (
                    <Badge variant={evento.operacao === 'CREATE' ? 'info' : 'neutral'}>
                      {labelOperacaoAuditoria(evento.operacao)}
                    </Badge>
                  )}
                </td>
                <td className="px-4 py-3">{evento.ator?.nome || 'Sistema / usuário removido'}</td>
                <td className="px-4 py-3 tabular-nums text-muted-foreground">
                  {Object.keys(evento.alteracoes || {}).length}
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-right">
                  <Link
                    to={`/auditoria/eventos/${evento.id}`}
                    className="font-semibold text-nexus-orange-strong hover:underline"
                  >
                    Detalhe
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </ListPageShell>
  );
}
