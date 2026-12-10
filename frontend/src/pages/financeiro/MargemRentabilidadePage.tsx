import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { RefreshCw } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState, ErrorState } from '@/components/list/ListStates';
import { TableSkeleton } from '@/components/nexus/Skeleton';
import { apiErrorMessage } from '@/services/api/config';
import {
  financeiroService,
  type MargemAgrupamentoLinha,
  type RelatorioMargemRealizadaPrevista,
} from '@/services/api/financeiro';
import { formatMoneyBRL } from '@/lib/money';

type VisaoTab = 'itens' | 'clientes' | 'produtos' | 'vendedores';

function formatPct(v: string | null | undefined): string {
  if (v === null || v === undefined) return '—';
  return `${v}%`;
}

function formatDesvio(v: string | null | undefined): string {
  if (v === null || v === undefined) return '—';
  const n = Number(v);
  if (Number.isNaN(n)) return `${v} p.p.`;
  return `${n > 0 ? '+' : ''}${v} p.p.`;
}

function TabelaAgrupamentoMargem({
  tituloColuna,
  linhas,
}: {
  tituloColuna: string;
  linhas: MargemAgrupamentoLinha[];
}) {
  if (linhas.length === 0) {
    return (
      <div className="p-6">
        <EmptyState message="Nenhum item faturado encontrado para os filtros selecionados." />
      </div>
    );
  }
  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="border-b text-left text-muted-foreground">
          <th className="p-3 font-medium">{tituloColuna}</th>
          <th className="p-3 font-medium text-right">Itens (c/ custo)</th>
          <th className="p-3 font-medium text-right">Rec. Líquida</th>
          <th className="p-3 font-medium text-right">Custo Realizado</th>
          <th className="p-3 font-medium text-right">Frete CT-e</th>
          <th className="p-3 font-medium text-right">Lucro Realizado</th>
          <th className="p-3 font-medium text-right">Margem Real.</th>
          <th className="p-3 font-medium text-right">Margem Prev.</th>
          <th className="p-3 font-medium text-right">Desvio</th>
        </tr>
      </thead>
      <tbody>
        {linhas.map((ln, idx) => (
          <tr key={`${ln.id ?? 'none'}-${idx}`} className="border-b border-border/50">
            <td className="p-3 font-medium">{ln.nome}</td>
            <td className="p-3 text-right tabular-nums">
              {ln.quantidade_itens} ({ln.itens_com_custo})
            </td>
            <td className="p-3 text-right tabular-nums">{formatMoneyBRL(ln.receita_liquida)}</td>
            <td className="p-3 text-right tabular-nums">
              {ln.custo_realizado !== null ? formatMoneyBRL(ln.custo_realizado) : 'Indisponível'}
            </td>
            <td className="p-3 text-right tabular-nums text-muted-foreground">
              {formatMoneyBRL(ln.frete_cte_rateado)}
            </td>
            <td className="p-3 text-right tabular-nums font-medium">
              {ln.lucro_realizado !== null ? formatMoneyBRL(ln.lucro_realizado) : 'Indisponível'}
            </td>
            <td className="p-3 text-right tabular-nums font-semibold">
              {formatPct(ln.margem_realizada_pct)}
            </td>
            <td className="p-3 text-right tabular-nums text-muted-foreground">
              {formatPct(ln.margem_prevista_pct)}
            </td>
            <td
              className={`p-3 text-right tabular-nums font-medium ${
                ln.desvio_margem_pp === null
                  ? 'text-muted-foreground'
                  : Number(ln.desvio_margem_pp) >= 0
                    ? 'text-emerald-700 dark:text-emerald-400'
                    : 'text-destructive'
              }`}
            >
              {formatDesvio(ln.desvio_margem_pp)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function MargemRentabilidadePage() {
  const [periodo, setPeriodo] = useState('mes');
  const [dataInicio, setDataInicio] = useState('');
  const [dataFim, setDataFim] = useState('');
  const [apenasIndisponivel, setApenasIndisponivel] = useState(false);
  const [tab, setTab] = useState<VisaoTab>('itens');

  const [data, setData] = useState<RelatorioMargemRealizadaPrevista | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const carregar = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = {
        periodo,
        apenas_com_custo_indisponivel: apenasIndisponivel ? 'true' : 'false',
      };
      if (periodo === 'personalizado') {
        if (dataInicio) params.data_inicio = dataInicio;
        if (dataFim) params.data_fim = dataFim;
      }
      const resp = await financeiroService.relatorioMargem(params);
      setData(resp);
    } catch (e) {
      setError(
        apiErrorMessage(e, {
          fallback: 'Não foi possível carregar a análise de Margem Realizada × Prevista.',
        }),
      );
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [periodo, dataInicio, dataFim, apenasIndisponivel]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  return (
    <div>
      <PageHeader
        title="Margem & Rentabilidade — Realizada × Prevista"
        description="Confronto entre margem prevista na Proposta/Pedido de Venda e margem realizada na NF-e de Saída com custo rastreável (entrada conferida da corrida + frete rateado de CT-e)."
        actions={
          <div className="flex flex-wrap gap-2 items-center">
            <button
              type="button"
              onClick={() => void carregar()}
              className="erp-btn-outline erp-btn-sm"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Atualizar
            </button>
            <Link to="/gestao-resultado" className="erp-btn-outline erp-btn-sm">
              Voltar à DRE Gerencial
            </Link>
          </div>
        }
      />

      <div className="erp-card p-4 mb-5 flex flex-wrap items-end gap-4">
        <div className="min-w-[180px]">
          <label htmlFor="margem-periodo" className="erp-label">Período</label>
          <select
            id="margem-periodo"
            className="erp-select mt-1 w-full"
            value={periodo}
            onChange={(e) => setPeriodo(e.target.value)}
          >
            <option value="mes">Mês atual</option>
            <option value="anual">Ano atual</option>
            <option value="todos">Todo o histórico</option>
            <option value="personalizado">Personalizado</option>
          </select>
        </div>

        {periodo === 'personalizado' ? (
          <>
            <div>
              <label htmlFor="margem-data-inicio" className="erp-label">Data inicial</label>
              <input
                id="margem-data-inicio"
                type="date"
                className="erp-input mt-1"
                value={dataInicio}
                onChange={(e) => setDataInicio(e.target.value)}
              />
            </div>
            <div>
              <label htmlFor="margem-data-fim" className="erp-label">Data final</label>
              <input
                id="margem-data-fim"
                type="date"
                className="erp-input mt-1"
                value={dataFim}
                onChange={(e) => setDataFim(e.target.value)}
              />
            </div>
          </>
        ) : null}

        <label className="flex items-center gap-2 text-sm pb-1">
          <input
            type="checkbox"
            checked={apenasIndisponivel}
            onChange={(e) => setApenasIndisponivel(e.target.checked)}
          />
          Mostrar apenas itens sem custo rastreável
        </label>
      </div>

      {loading ? <TableSkeleton rows={7} /> : null}
      {!loading && error ? <ErrorState message={error} onRetry={() => void carregar()} /> : null}

      {!loading && !error && data ? (
        <div className="space-y-6">
          <div className="rounded-lg border border-border bg-muted/20 px-4 py-3 text-xs text-muted-foreground">
            {data.nota_metodologica}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Receita Líquida Realizada</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {formatMoneyBRL(data.cards.receita_liquida_realizada)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5 tabular-nums">
                Bruta: {formatMoneyBRL(data.cards.receita_bruta_realizada)} · Trib.: {formatMoneyBRL(data.cards.tributos_vendas)}
              </div>
            </div>

            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Custo Realizado Rastreável</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {data.cards.custo_realizado_total !== null
                  ? formatMoneyBRL(data.cards.custo_realizado_total)
                  : 'Indisponível'}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5 tabular-nums">
                Frete CT-e rateado: {formatMoneyBRL(data.cards.frete_cte_rateado_total)}
              </div>
            </div>

            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Margem Realizada</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {formatPct(data.cards.margem_realizada_pct)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5 tabular-nums">
                Lucro:{' '}
                {data.cards.lucro_realizado_total !== null
                  ? formatMoneyBRL(data.cards.lucro_realizado_total)
                  : 'Indisponível'}
              </div>
            </div>

            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Margem Prevista / Desvio</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {formatPct(data.cards.margem_prevista_pct)}
              </div>
              <div
                className={`text-xs mt-0.5 tabular-nums font-medium ${
                  data.cards.desvio_margem_pp === null
                    ? 'text-muted-foreground'
                    : Number(data.cards.desvio_margem_pp) >= 0
                      ? 'text-emerald-700 dark:text-emerald-400'
                      : 'text-destructive'
                }`}
              >
                Desvio: {formatDesvio(data.cards.desvio_margem_pp)}
              </div>
            </div>

            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Cobertura de Custo</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {data.cards.cobertura.cobertura_custo_pct !== null
                  ? `${data.cards.cobertura.cobertura_custo_pct}%`
                  : '—'}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5">
                {data.cards.cobertura.itens_com_custo_realizado}/{data.cards.cobertura.total_itens} itens ·{' '}
                {data.cards.cobertura.itens_sem_custo_realizado} sem custo
              </div>
            </div>
          </div>

          {data.por_fonte_custo.length > 0 ? (
            <div className="erp-card p-4">
              <h2 className="text-sm font-semibold text-foreground mb-3">
                Rastreabilidade por Fonte de Custo
              </h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                {data.por_fonte_custo.map((f) => (
                  <div
                    key={f.fonte}
                    className={`rounded-md border p-3 ${
                      f.disponivel
                        ? 'border-border bg-background'
                        : 'border-amber-500/40 bg-amber-500/10'
                    }`}
                  >
                    <div className="font-medium text-foreground">{f.label}</div>
                    <div className="text-muted-foreground mt-1 tabular-nums">
                      {f.quantidade_itens} item(ns)
                      {f.custo_total !== null ? ` · Custo: ${formatMoneyBRL(f.custo_total)}` : ' · Custo indisponível'}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : null}

          <div className="erp-card overflow-x-auto">
            <div className="p-4 border-b border-border flex flex-wrap items-center gap-2">
              {(
                [
                  { id: 'itens', label: `Por item (${data.total_itens})` },
                  { id: 'clientes', label: `Por cliente (${data.por_cliente.length})` },
                  { id: 'produtos', label: `Por produto (${data.por_produto.length})` },
                  { id: 'vendedores', label: `Por vendedor (${data.por_vendedor.length})` },
                ] as { id: VisaoTab; label: string }[]
              ).map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setTab(t.id)}
                  className={`erp-btn-sm ${tab === t.id ? 'erp-btn-primary' : 'erp-btn-outline'}`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            {tab === 'itens' ? (
              data.itens.length === 0 ? (
                <div className="p-6">
                  <EmptyState message="Nenhum item faturado encontrado para os filtros selecionados." />
                </div>
              ) : (
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b text-left text-muted-foreground">
                      <th className="p-3 font-medium">Cadeia (Prop. → PV → NF-e)</th>
                      <th className="p-3 font-medium">Cliente / Produto</th>
                      <th className="p-3 font-medium text-right">Rec. Líq.</th>
                      <th className="p-3 font-medium">Fonte do custo</th>
                      <th className="p-3 font-medium text-right">Custo Real.</th>
                      <th className="p-3 font-medium text-right">Margem Real.</th>
                      <th className="p-3 font-medium text-right">Margem Prev.</th>
                      <th className="p-3 font-medium text-right">Desvio</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.itens.map((it) => (
                      <tr key={it.item_nfe_id} className="border-b border-border/50">
                        <td className="p-3">
                          <div className="font-mono text-xs font-medium">NF-e {it.nfe_numero}</div>
                          <div className="text-xs text-muted-foreground">
                            {it.proposta_numero ? `Prop. ${it.proposta_numero}` : 'Sem proposta'} ·{' '}
                            {it.pedido_venda_numero ? `PV ${it.pedido_venda_numero}` : 'Sem pedido'}
                          </div>
                          <div className="text-[11px] text-muted-foreground">{it.data_emissao}</div>
                        </td>
                        <td className="p-3">
                          <div className="font-medium">{it.cliente_nome}</div>
                          <div className="text-xs text-muted-foreground">
                            {it.produto_codigo ? `${it.produto_codigo} — ` : ''}
                            {it.produto_descricao} ({it.quantidade})
                            {it.corrida_numero ? ` · Corrida ${it.corrida_numero}` : ''}
                          </div>
                        </td>
                        <td className="p-3 text-right tabular-nums">
                          {formatMoneyBRL(it.receita_liquida)}
                        </td>
                        <td className="p-3">
                          {it.custo_realizado.disponivel ? (
                            <div>
                              <span className="inline-flex rounded bg-primary/10 px-2 py-0.5 text-xs font-medium text-primary">
                                {it.custo_realizado.fonte_label}
                              </span>
                              {it.custo_realizado.nfe_entrada_ref ? (
                                <div className="text-[11px] text-muted-foreground mt-0.5">
                                  {it.custo_realizado.nfe_entrada_ref}
                                  {it.custo_realizado.frete_cte_rateado_total &&
                                  Number(it.custo_realizado.frete_cte_rateado_total) > 0
                                    ? ` · CT-e +${formatMoneyBRL(it.custo_realizado.frete_cte_rateado_total)}`
                                    : ''}
                                </div>
                              ) : null}
                            </div>
                          ) : (
                            <span className="inline-flex rounded bg-amber-500/15 px-2 py-0.5 text-xs font-medium text-amber-700 dark:text-amber-400">
                              Custo indisponível
                            </span>
                          )}
                        </td>
                        <td className="p-3 text-right tabular-nums">
                          {it.custo_realizado.disponivel && it.custo_realizado.custo_total !== null
                            ? formatMoneyBRL(it.custo_realizado.custo_total)
                            : 'Indisponível'}
                        </td>
                        <td className="p-3 text-right tabular-nums font-semibold">
                          {it.realizado.disponivel ? formatPct(it.realizado.margem_pct) : 'Indisponível'}
                        </td>
                        <td className="p-3 text-right tabular-nums text-muted-foreground">
                          {it.previsto.disponivel ? formatPct(it.previsto.margem_pct) : '—'}
                        </td>
                        <td
                          className={`p-3 text-right tabular-nums font-medium ${
                            it.desvio_margem_pp === null
                              ? 'text-muted-foreground'
                              : Number(it.desvio_margem_pp) >= 0
                                ? 'text-emerald-700 dark:text-emerald-400'
                                : 'text-destructive'
                          }`}
                        >
                          {formatDesvio(it.desvio_margem_pp)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )
            ) : null}

            {tab === 'clientes' ? (
              <TabelaAgrupamentoMargem tituloColuna="Cliente" linhas={data.por_cliente} />
            ) : null}
            {tab === 'produtos' ? (
              <TabelaAgrupamentoMargem tituloColuna="Produto" linhas={data.por_produto} />
            ) : null}
            {tab === 'vendedores' ? (
              <TabelaAgrupamentoMargem tituloColuna="Vendedor" linhas={data.por_vendedor} />
            ) : null}
          </div>
        </div>
      ) : null}
    </div>
  );
}
