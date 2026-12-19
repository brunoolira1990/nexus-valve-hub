import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ChevronRight, Eye, Wallet } from 'lucide-react';
import {
  TituloFinanceiroFiltrosPanel,
  tituloFiltrosFromSearchParams,
  tituloFiltrosToQuery,
  type TituloFiltrosState,
} from '@/components/financeiro/TituloFinanceiroFiltrosPanel';
import { NexusButton } from '@/components/nexus';
import { DataTable } from '@/components/nexus/DataTable';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { formatDateBr } from '@/lib/dateBr';
import {
  FINANCEIRO_ACTION_LABELS,
  FINANCEIRO_FORNECEDOR_MESSAGES,
  labelTipoLancamentoPagar,
  statusBadgeFinanceiro,
  tituloModoConfig,
  type TituloModo,
} from '@/lib/financeiroUi';
import { formatMoneyBRL } from '@/lib/money';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { financeiroService, type TituloFinanceiro } from '@/services/api/financeiro';

type Props = { modo: TituloModo };

export function TitulosFinanceirosPage({ modo }: Props) {
  const cfg = tituloModoConfig(modo);
  const navigate = useNavigate();
  const listaPath = modo === 'RECEBER' ? '/financeiro/contas-receber' : '/financeiro/contas-pagar';
  const detalhePath = (id: number) => `/financeiro/titulos/${id}?tipo=${modo}&origem=${encodeURIComponent(listaPath)}`;
  const [searchParams, setSearchParams] = useSearchParams();
  const filtrosIniciais = useMemo(() => tituloFiltrosFromSearchParams(searchParams), []);
  const fetchPage = useCallback(
    (params: Parameters<typeof financeiroService.listContasReceber>[0]) =>
      modo === 'RECEBER'
        ? financeiroService.listContasReceber(params)
        : financeiroService.listContasPagar(params),
    [modo],
  );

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
    filters,
    setFilters,
  } = usePaginatedList<TituloFinanceiro>({ fetchPage, initialFilters: tituloFiltrosToQuery(filtrosIniciais) });

  const [filtrosUi, setFiltrosUi] = useState<TituloFiltrosState>(filtrosIniciais);
  const [categorias, setCategorias] = useState<{ id: number; nome: string }[]>([]);
  const [centros, setCentros] = useState<{ id: number; nome: string }[]>([]);
  const [contasOpts, setContasOpts] = useState<{ id: number; nome: string }[]>([]);

  useEffect(() => {
    void Promise.all([
      financeiroService.listCategorias({ limit: 200 }),
      financeiroService.listCentrosCusto({ limit: 200 }),
      financeiroService.listContasAtivas(),
    ]).then(([cat, cc, contas]) => {
      setCategorias((cat.results ?? []).filter((c) => c.ativo).map((c) => ({ id: c.id, nome: c.nome })));
      setCentros((cc.results ?? []).filter((c) => c.ativo).map((c) => ({ id: c.id, nome: c.nome })));
      setContasOpts(contas.map((c) => ({ id: c.id, nome: c.nome })));
    });
  }, []);

  const aplicarFiltrosUi = (next: TituloFiltrosState) => {
    setFiltrosUi(next);
    setFilters(tituloFiltrosToQuery(next));
    const sp = new URLSearchParams(tituloFiltrosToQuery(next));
    setSearchParams(sp, { replace: true });
  };


  useEffect(() => {
    const tituloParam = searchParams.get('titulo');
    if (!tituloParam) return;
    const id = Number(tituloParam);
    if (Number.isFinite(id) && id > 0) {
      navigate(detalhePath(id), { replace: true });
      const next = new URLSearchParams(searchParams);
      next.delete('titulo');
      setSearchParams(next, { replace: true });
    }
  }, [searchParams, setSearchParams, navigate, modo]);

  const linhaPrincipal = (t: TituloFinanceiro) => {
    if (modo === 'RECEBER') return t.cliente_nome || '—';
    if (t.descricao?.trim()) return t.descricao.trim();
    if (t.fornecedor_nome?.trim()) return t.fornecedor_nome.trim();
    if (t.tipo_lancamento === 'DESPESA_OPERACIONAL' || t.tipo_lancamento === 'SERVICO') {
      return t.titulo_resumo || FINANCEIRO_FORNECEDOR_MESSAGES.semFornecedor;
    }
    return t.titulo_resumo || '—';
  };

  const headerActions =
    modo === 'PAGAR' ? (
      <>
        <NexusButton type="button" variant="outline" onClick={() => navigate('/financeiro/contas-pagar/nova-despesa')}>
          {FINANCEIRO_ACTION_LABELS.novaDespesa}
        </NexusButton>
        <NexusButton type="button" variant="outline" onClick={() => navigate('/financeiro/contas-pagar/novo-tributo')}>
          {FINANCEIRO_ACTION_LABELS.novoTributo}
        </NexusButton>
        <NexusButton type="button" onClick={() => navigate('/financeiro/contas-pagar/nova')}>
          {FINANCEIRO_ACTION_LABELS.novaContaPagar}
        </NexusButton>
      </>
    ) : undefined;

  return (
    <ListPageShell
      title={cfg.tituloPagina}
      description={cfg.descricao}
      onAdd={modo === 'RECEBER' ? () => navigate('/financeiro/contas-receber/nova') : undefined}
      addLabel={cfg.novoLabel}
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar por cliente, fornecedor ou número..."
      actions={headerActions}
      filters={
        <TituloFinanceiroFiltrosPanel
          modo={modo}
          filtros={filtrosUi}
          onChange={aplicarFiltrosUi}
          categorias={categorias}
          centros={centros}
          contas={contasOpts}
        />
      }
      loading={loading}
      error={error ? 'Não foi possível carregar os títulos.' : null}
      onRetry={() => void reload()}
      empty={!loading && !error && items.length === 0}
      emptyTitle="Nenhum título encontrado."
      emptyActionLabel={modo === 'PAGAR' ? FINANCEIRO_ACTION_LABELS.novaDespesa : cfg.novoLabel}
      onEmptyAction={() =>
        navigate(modo === 'PAGAR' ? '/financeiro/contas-pagar/nova-despesa' : '/financeiro/contas-receber/nova')
      }
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
    >
          <DataTable mobileMode="cards">
            <thead>
              <tr>
                <th>Número</th>
                <th>Cliente / fornecedor</th>
                <th>Vencimento</th>
                <th className="text-right">Valor</th>
                <th>Status</th>
                {modo === 'PAGAR' ? <th>Tipo</th> : null}
                <th className="text-right">Saldo</th>
                <th>Origem</th>
                <th className="w-28">Ações</th>
                <th aria-label="Abrir" />
              </tr>
            </thead>
            <tbody>
              {items.map((t) => (
                  <tr key={t.id} className="cursor-pointer" onClick={() => navigate(detalhePath(t.id))}>
                    <td className="font-bold tabular-nums text-nexus-petrol">{t.numero}</td>
                    <td className="max-w-[260px]" title={linhaPrincipal(t)}>
                      <b className="block truncate text-[14.5px]">{linhaPrincipal(t)}</b>
                      <span className="block truncate text-[12.5px] text-muted-foreground">
                        {t.origem_descricao || t.origem_numero || 'Manual'}
                      </span>
                    </td>
                    <td className="whitespace-nowrap text-[13.5px] tabular-nums text-muted-foreground">
                      Vence {formatDateBr(t.data_vencimento)}
                    </td>
                    <td className={`text-right font-bold tabular-nums ${modo === 'PAGAR' ? 'text-destructive' : 'text-success'}`}>
                      {formatMoneyBRL(t.valor_original)}
                    </td>
                    <td>
                      <div className="flex flex-col gap-1 items-start">
                        <StatusBadge status={statusBadgeFinanceiro(t)} />
                        {t.alerta_origem_cancelada ? (
                          <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-warning-soft text-warning-soft-foreground">
                            Origem cancelada
                          </span>
                        ) : null}
                      </div>
                    </td>
                    {modo === 'PAGAR' ? (
                      <td className="text-xs text-muted-foreground">
                        {labelTipoLancamentoPagar(t.tipo_lancamento, t.tipo_lancamento_label)}
                      </td>
                    ) : null}
                    <td className="text-right font-bold tabular-nums">{formatMoneyBRL(t.valor_aberto)}</td>
                    <td className="text-xs text-muted-foreground max-w-[160px] truncate" title={t.origem_exibicao}>
                      {t.origem_descricao || t.origem_numero || 'Manual'}
                    </td>
                    <td onClick={(event) => event.stopPropagation()}>
                      <div className="flex flex-col sm:flex-row gap-1 w-full sm:w-auto">
                        <button
                          type="button"
                          className="erp-btn-ghost erp-btn-sm w-full sm:w-auto"
                          title={FINANCEIRO_ACTION_LABELS.verDetalhes}
                          onClick={() => navigate(detalhePath(t.id))}
                        >
                          <Eye className="h-3.5 w-3.5" />
                        </button>
                        {t.pode_baixar ? (
                          <button
                            type="button"
                            className="erp-btn-ghost erp-btn-sm w-full sm:w-auto"
                            title={cfg.baixarLabel}
                            onClick={() => navigate(`/financeiro/titulos/${t.id}/baixar?tipo=${modo}&origem=${encodeURIComponent(listaPath)}`)}
                          >
                            <Wallet className="h-3.5 w-3.5" />
                          </button>
                        ) : null}
                      </div>
                    </td>
                    <td className="text-muted-foreground/50"><ChevronRight className="h-4 w-4" aria-hidden /></td>
                  </tr>
              ))}
            </tbody>
          </DataTable>
    </ListPageShell>
  );
}

export default TitulosFinanceirosPage;
