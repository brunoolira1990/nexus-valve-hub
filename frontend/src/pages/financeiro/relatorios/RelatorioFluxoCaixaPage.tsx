import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { RefreshCw } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState, ErrorState } from '@/components/list/ListStates';
import { TableSkeleton } from '@/components/nexus/Skeleton';
import { apiErrorMessage } from '@/services/api/config';
import {
  financeiroService,
  type CentroCusto,
  type ContaFinanceira,
  type RelatorioFluxoCaixaPrevistoRealizado,
} from '@/services/api/financeiro';
import { GRUPOS_DRE_OPCOES } from '@/lib/financeiroGruposDre';
import { formatMoneyBRL } from '@/lib/money';

type DetalheTab = 'realizado' | 'previsto';

export default function RelatorioFluxoCaixaPage() {
  const [periodo, setPeriodo] = useState('mes');
  const [dataInicio, setDataInicio] = useState('');
  const [dataFim, setDataFim] = useState('');
  const [agrupamento, setAgrupamento] = useState<'diario' | 'mensal'>('diario');
  const [contaFinanceira, setContaFinanceira] = useState('');
  const [centroCusto, setCentroCusto] = useState('');
  const [grupoDre, setGrupoDre] = useState('');
  const [projetarVencidos, setProjetarVencidos] = useState(true);
  const [detalheTab, setDetalheTab] = useState<DetalheTab>('realizado');

  const [contas, setContas] = useState<ContaFinanceira[]>([]);
  const [centros, setCentros] = useState<CentroCusto[]>([]);
  const [data, setData] = useState<RelatorioFluxoCaixaPrevistoRealizado | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([
      financeiroService.listContas({ limit: 200 }),
      financeiroService.listCentrosCusto({ limit: 200 }),
    ])
      .then(([cts, ccs]) => {
        setContas(cts.results ?? []);
        setCentros(ccs.results ?? []);
      })
      .catch(() => {
        setContas([]);
        setCentros([]);
      });
  }, []);

  const carregar = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = {
        periodo,
        agrupamento,
        projetar_vencidos_no_inicio: projetarVencidos ? 'true' : 'false',
      };
      if (periodo === 'personalizado') {
        if (dataInicio) params.data_inicio = dataInicio;
        if (dataFim) params.data_fim = dataFim;
      }
      if (contaFinanceira) params.conta_financeira = contaFinanceira;
      if (centroCusto) params.centro_custo = centroCusto;
      if (grupoDre) params.grupo_dre = grupoDre;
      const resp = await financeiroService.relatorioFluxoCaixa(params);
      setData(resp);
    } catch (e) {
      setError(
        apiErrorMessage(e, {
          fallback: 'Não foi possível carregar o Fluxo de Caixa Previsto × Realizado.',
        }),
      );
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [periodo, dataInicio, dataFim, agrupamento, contaFinanceira, centroCusto, grupoDre, projetarVencidos]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  return (
    <div>
      <PageHeader
        title="Fluxo de Caixa Previsto × Realizado"
        description="Reconciliação de entradas e saídas efetivadas (baixas reais) com o saldo em aberto previsto, partindo do saldo das contas financeiras."
        actions={
          <div className="flex flex-wrap gap-2 items-center">
            <button
              type="button"
              onClick={() => void carregar()}
              className="erp-btn-outline erp-btn-sm"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Atualizar
            </button>
            <Link to="/financeiro/cadastros" className="erp-btn-outline erp-btn-sm">
              Contas / Saldos iniciais
            </Link>
            <Link to="/financeiro/relatorios" className="erp-btn-outline erp-btn-sm">
              Voltar aos relatórios
            </Link>
          </div>
        }
      />

      <div className="erp-card p-4 mb-5 space-y-3">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end">
          <div>
            <label htmlFor="fc-periodo" className="erp-label">Período</label>
            <select
              id="fc-periodo"
              className="erp-select mt-1 w-full"
              value={periodo}
              onChange={(e) => setPeriodo(e.target.value)}
            >
              <option value="mes">Mês atual</option>
              <option value="proximos_30">Próximos 30 dias</option>
              <option value="proximos_15">Próximos 15 dias</option>
              <option value="proximos_7">Próximos 7 dias</option>
              <option value="proximo_mes">Próximo mês</option>
              <option value="semana">Semana atual</option>
              <option value="hoje">Hoje</option>
              <option value="personalizado">Personalizado</option>
            </select>
          </div>
          <div>
            <label htmlFor="fc-agrupamento" className="erp-label">Agrupamento</label>
            <select
              id="fc-agrupamento"
              className="erp-select mt-1 w-full"
              value={agrupamento}
              onChange={(e) => setAgrupamento(e.target.value as 'diario' | 'mensal')}
            >
              <option value="diario">Diário</option>
              <option value="mensal">Mensal</option>
            </select>
          </div>
          <div>
            <label htmlFor="fc-conta" className="erp-label">Conta financeira</label>
            <select
              id="fc-conta"
              className="erp-select mt-1 w-full"
              value={contaFinanceira}
              onChange={(e) => setContaFinanceira(e.target.value)}
            >
              <option value="">Todas as contas ativas</option>
              {contas.map((c) => (
                <option key={c.id} value={String(c.id)}>
                  {c.nome}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="fc-centro-custo" className="erp-label">Centro de custo</label>
            <select
              id="fc-centro-custo"
              className="erp-select mt-1 w-full"
              value={centroCusto}
              onChange={(e) => setCentroCusto(e.target.value)}
            >
              <option value="">Todos</option>
              {centros.map((cc) => (
                <option key={cc.id} value={String(cc.id)}>
                  {cc.nome}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="fc-grupo-dre" className="erp-label">Grupo DRE</label>
            <select
              id="fc-grupo-dre"
              className="erp-select mt-1 w-full"
              value={grupoDre}
              onChange={(e) => setGrupoDre(e.target.value)}
            >
              <option value="">Todos</option>
              <option value="SEM_CLASSIFICACAO">Sem classificação DRE</option>
              {GRUPOS_DRE_OPCOES.map((g) => (
                <option key={g.codigo} value={g.codigo}>
                  {g.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-end gap-4">
          {periodo === 'personalizado' ? (
            <>
              <div>
                <label htmlFor="fc-data-inicio" className="erp-label">Data inicial</label>
                <input
                  id="fc-data-inicio"
                  type="date"
                  className="erp-input mt-1"
                  value={dataInicio}
                  onChange={(e) => setDataInicio(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="fc-data-fim" className="erp-label">Data final</label>
                <input
                  id="fc-data-fim"
                  type="date"
                  className="erp-input mt-1"
                  value={dataFim}
                  onChange={(e) => setDataFim(e.target.value)}
                />
              </div>
            </>
          ) : null}
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={projetarVencidos}
              onChange={(e) => setProjetarVencidos(e.target.checked)}
            />
            Projetar vencidos anteriores no primeiro dia do período
          </label>
        </div>
      </div>

      {loading ? <TableSkeleton rows={6} /> : null}
      {!loading && error ? <ErrorState message={error} onRetry={() => void carregar()} /> : null}

      {!loading && !error && data ? (
        <div className="space-y-6">
          <div className="rounded-lg border border-border bg-muted/20 px-4 py-3 text-xs text-muted-foreground">
            {data.nota_reconciliacao}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Saldo inicial do período</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {formatMoneyBRL(data.cards.saldo_inicial_periodo)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5">
                {data.periodo.data_inicio} a {data.periodo.data_fim}
              </div>
            </div>

            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Realizado líquido (caixa)</div>
              <div
                className={`text-lg font-semibold tabular-nums mt-1 ${
                  Number(data.cards.saldo_realizado_periodo) >= 0
                    ? 'text-emerald-700 dark:text-emerald-400'
                    : 'text-destructive'
                }`}
              >
                {formatMoneyBRL(data.cards.saldo_realizado_periodo)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5 tabular-nums">
                +{formatMoneyBRL(data.cards.entradas_realizadas)} / -{formatMoneyBRL(data.cards.saidas_realizadas)}
              </div>
            </div>

            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Previsto pendente (em aberto)</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {formatMoneyBRL(data.cards.saldo_previsto_periodo)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5 tabular-nums">
                +{formatMoneyBRL(data.cards.entradas_previstas)} / -{formatMoneyBRL(data.cards.saidas_previstas)}
              </div>
            </div>

            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Saldo final realizado</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {formatMoneyBRL(data.cards.saldo_final_realizado)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5">
                {data.total_movimentos_realizados} movimento(s) real(is)
              </div>
            </div>

            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Saldo final projetado</div>
              <div
                className={`text-lg font-semibold tabular-nums mt-1 ${
                  Number(data.cards.saldo_final_projetado) >= 0
                    ? 'text-emerald-700 dark:text-emerald-400'
                    : 'text-destructive'
                }`}
              >
                {formatMoneyBRL(data.cards.saldo_final_projetado)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5">
                Realizado + {data.total_titulos_previstos} título(s) em aberto
              </div>
            </div>
          </div>

          {data.cards.vencidos_anteriores.quantidade > 0 ? (
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-foreground flex flex-wrap items-center justify-between gap-2">
              <span>
                <strong>Vencidos anteriores ao período:</strong>{' '}
                {data.cards.vencidos_anteriores.quantidade} título(s) em aberto (CR{' '}
                {formatMoneyBRL(data.cards.vencidos_anteriores.entradas)} / CP{' '}
                {formatMoneyBRL(data.cards.vencidos_anteriores.saidas)}).
              </span>
              <span className="text-muted-foreground">
                {data.cards.vencidos_anteriores.projetado_no_inicio
                  ? 'Projetados no 1º dia do período.'
                  : 'Fora da projeção diária (somente informativo).'}
              </span>
            </div>
          ) : null}

          <div className="erp-card overflow-x-auto">
            <div className="p-4 border-b border-border flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-semibold text-foreground">Saldos por Conta Financeira</h2>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Evolução do saldo inicial de cada conta somando baixas reais e projeção de títulos previstos.
                </p>
              </div>
              {data.sem_conta_prevista.quantidade > 0 ? (
                <span className="text-xs text-muted-foreground tabular-nums">
                  Sem conta prevista: {data.sem_conta_prevista.quantidade} título(s) (CR{' '}
                  {formatMoneyBRL(data.sem_conta_prevista.entradas_previstas)} / CP{' '}
                  {formatMoneyBRL(data.sem_conta_prevista.saidas_previstas)})
                </span>
              ) : null}
            </div>
            {data.por_conta.length === 0 ? (
              <div className="p-6">
                <EmptyState message="Nenhuma conta financeira ativa encontrada." />
              </div>
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="p-3 font-medium">Conta</th>
                    <th className="p-3 font-medium text-right">Saldo inicial período</th>
                    <th className="p-3 font-medium text-right">Entradas real.</th>
                    <th className="p-3 font-medium text-right">Saídas real.</th>
                    <th className="p-3 font-medium text-right">Saldo realizado</th>
                    <th className="p-3 font-medium text-right">Prev. aberto CR / CP</th>
                    <th className="p-3 font-medium text-right">Saldo projetado</th>
                  </tr>
                </thead>
                <tbody>
                  {data.por_conta.map((c) => (
                    <tr key={c.conta_id} className="border-b border-border/50">
                      <td className="p-3">
                        <div className="font-medium">{c.conta_nome}</div>
                        <div className="text-xs text-muted-foreground">
                          {c.tipo_label}
                          {c.data_saldo_inicial ? ` · Saldo inicial ref. ${c.data_saldo_inicial}` : ''}
                        </div>
                      </td>
                      <td className="p-3 text-right tabular-nums">
                        {formatMoneyBRL(c.saldo_inicial_periodo)}
                      </td>
                      <td className="p-3 text-right tabular-nums text-emerald-700 dark:text-emerald-400">
                        {formatMoneyBRL(c.entradas_realizadas)}
                      </td>
                      <td className="p-3 text-right tabular-nums text-rose-700 dark:text-rose-400">
                        {formatMoneyBRL(c.saidas_realizadas)}
                      </td>
                      <td className="p-3 text-right tabular-nums font-medium">
                        {formatMoneyBRL(c.saldo_final_realizado)}
                      </td>
                      <td className="p-3 text-right tabular-nums text-xs text-muted-foreground">
                        +{formatMoneyBRL(c.entradas_previstas)} / -{formatMoneyBRL(c.saidas_previstas)}
                      </td>
                      <td className="p-3 text-right tabular-nums font-semibold">
                        {formatMoneyBRL(c.saldo_final_projetado)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          <div className="erp-card overflow-x-auto">
            <div className="p-4 border-b border-border">
              <h2 className="font-semibold text-foreground">
                Evolução {data.periodo.agrupamento === 'mensal' ? 'Mensal' : 'Diária'} — Previsto × Realizado
              </h2>
            </div>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="p-3 font-medium">Data / Período</th>
                  <th className="p-3 font-medium text-right">Entradas real.</th>
                  <th className="p-3 font-medium text-right">Saídas real.</th>
                  <th className="p-3 font-medium text-right">Saldo acum. real.</th>
                  <th className="p-3 font-medium text-right">Previsto CR (aberto)</th>
                  <th className="p-3 font-medium text-right">Previsto CP (aberto)</th>
                  <th className="p-3 font-medium text-right">Saldo acum. proj.</th>
                </tr>
              </thead>
              <tbody>
                {data.linhas.map((ln) => (
                  <tr key={ln.chave} className="border-b border-border/50">
                    <td className="p-3 tabular-nums font-medium">{ln.label}</td>
                    <td className="p-3 text-right tabular-nums text-emerald-700 dark:text-emerald-400">
                      {formatMoneyBRL(ln.entradas_realizadas)}
                    </td>
                    <td className="p-3 text-right tabular-nums text-rose-700 dark:text-rose-400">
                      {formatMoneyBRL(ln.saidas_realizadas)}
                    </td>
                    <td className="p-3 text-right tabular-nums font-medium">
                      {formatMoneyBRL(ln.saldo_acumulado_realizado)}
                    </td>
                    <td className="p-3 text-right tabular-nums">{formatMoneyBRL(ln.entradas_previstas)}</td>
                    <td className="p-3 text-right tabular-nums">{formatMoneyBRL(ln.saidas_previstas)}</td>
                    <td className="p-3 text-right tabular-nums font-semibold">
                      {formatMoneyBRL(ln.saldo_acumulado_projetado)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="erp-card overflow-x-auto">
            <div className="p-4 border-b border-border flex flex-wrap items-center justify-between gap-2">
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setDetalheTab('realizado')}
                  className={`erp-btn-sm ${detalheTab === 'realizado' ? 'erp-btn-primary' : 'erp-btn-outline'}`}
                >
                  Movimentos realizados ({data.total_movimentos_realizados})
                </button>
                <button
                  type="button"
                  onClick={() => setDetalheTab('previsto')}
                  className={`erp-btn-sm ${detalheTab === 'previsto' ? 'erp-btn-primary' : 'erp-btn-outline'}`}
                >
                  Títulos em aberto ({data.total_titulos_previstos})
                </button>
              </div>
            </div>

            {detalheTab === 'realizado' ? (
              data.movimentos_realizados.length === 0 ? (
                <div className="p-6">
                  <EmptyState message="Nenhuma movimentação real de caixa no período." />
                </div>
              ) : (
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b text-left text-muted-foreground">
                      <th className="p-3 font-medium">Data</th>
                      <th className="p-3 font-medium">Direção</th>
                      <th className="p-3 font-medium">Documento</th>
                      <th className="p-3 font-medium">Contraparte</th>
                      <th className="p-3 font-medium">Conta</th>
                      <th className="p-3 font-medium">Movimento</th>
                      <th className="p-3 font-medium text-right">Valor</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.movimentos_realizados.map((m) => (
                      <tr key={m.id} className="border-b border-border/50">
                        <td className="p-3 tabular-nums">{m.data_baixa}</td>
                        <td className="p-3 text-xs font-medium">
                          <span
                            className={
                              m.direcao === 'ENTRADA'
                                ? 'text-emerald-700 dark:text-emerald-400'
                                : 'text-rose-700 dark:text-rose-400'
                            }
                          >
                            {m.direcao === 'ENTRADA' ? 'Entrada' : 'Saída'}
                          </span>
                        </td>
                        <td className="p-3 font-mono text-xs">{m.numero_documento}</td>
                        <td className="p-3">{m.contraparte_nome}</td>
                        <td className="p-3">{m.conta_financeira_nome || '—'}</td>
                        <td className="p-3 text-xs text-muted-foreground">{m.tipo_movimento_label}</td>
                        <td className="p-3 text-right tabular-nums font-medium">
                          {formatMoneyBRL(m.valor)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )
            ) : data.titulos_previstos.length === 0 ? (
              <div className="p-6">
                <EmptyState message="Nenhum título em aberto previsto para o período." />
              </div>
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="p-3 font-medium">Vencimento</th>
                    <th className="p-3 font-medium">Tipo</th>
                    <th className="p-3 font-medium">Documento</th>
                    <th className="p-3 font-medium">Contraparte</th>
                    <th className="p-3 font-medium">Conta prevista</th>
                    <th className="p-3 font-medium text-right">Valor original</th>
                    <th className="p-3 font-medium text-right">Saldo em aberto</th>
                  </tr>
                </thead>
                <tbody>
                  {data.titulos_previstos.map((t) => (
                    <tr key={t.id} className="border-b border-border/50">
                      <td className="p-3 tabular-nums">
                        {t.data_vencimento}
                        {t.vencido_anterior ? (
                          <span className="ml-1.5 text-[11px] text-amber-600 font-medium">
                            (vencido ant.)
                          </span>
                        ) : null}
                      </td>
                      <td className="p-3 text-xs font-medium">{t.tipo === 'RECEBER' ? 'CR' : 'CP'}</td>
                      <td className="p-3 font-mono text-xs">{t.numero}</td>
                      <td className="p-3">{t.contraparte_nome}</td>
                      <td className="p-3">{t.conta_financeira_prevista_nome || 'Sem conta'}</td>
                      <td className="p-3 text-right tabular-nums text-muted-foreground">
                        {formatMoneyBRL(t.valor_original)}
                      </td>
                      <td className="p-3 text-right tabular-nums font-medium">
                        {formatMoneyBRL(t.valor_aberto)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}
