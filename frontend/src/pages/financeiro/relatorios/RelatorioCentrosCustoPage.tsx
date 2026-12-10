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
  type RelatorioCentrosCusto,
} from '@/services/api/financeiro';
import { GRUPOS_DRE_OPCOES } from '@/lib/financeiroGruposDre';
import { formatMoneyBRL } from '@/lib/money';

const REGIME_LABELS: Record<'competencia' | 'vencimento' | 'caixa', string> = {
  competencia: 'Competência (data de competência ou emissão)',
  vencimento: 'Vencimento (data de vencimento dos títulos)',
  caixa: 'Caixa (baixas financeiras efetivadas)',
};

export default function RelatorioCentrosCustoPage() {
  const [regime, setRegime] = useState<'competencia' | 'vencimento' | 'caixa'>('competencia');
  const [periodo, setPeriodo] = useState('mes');
  const [dataInicio, setDataInicio] = useState('');
  const [dataFim, setDataFim] = useState('');
  const [tipo, setTipo] = useState<'AMBOS' | 'RECEBER' | 'PAGAR'>('AMBOS');
  const [centroCusto, setCentroCusto] = useState('');
  const [grupoDre, setGrupoDre] = useState('');
  const [incluirSemCentro, setIncluirSemCentro] = useState(true);

  const [centros, setCentros] = useState<CentroCusto[]>([]);
  const [data, setData] = useState<RelatorioCentrosCusto | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void financeiroService
      .listCentrosCusto({ limit: 200 })
      .then((res) => setCentros(res.results ?? []))
      .catch(() => setCentros([]));
  }, []);

  const carregar = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = {
        regime,
        periodo,
        tipo,
        incluir_sem_centro: incluirSemCentro ? 'true' : 'false',
      };
      if (periodo === 'personalizado') {
        if (dataInicio) params.data_inicio = dataInicio;
        if (dataFim) params.data_fim = dataFim;
      }
      if (centroCusto) params.centro_custo = centroCusto;
      if (grupoDre) params.grupo_dre = grupoDre;
      const resp = await financeiroService.relatorioCentrosCusto(params);
      setData(resp);
    } catch (e) {
      setError(apiErrorMessage(e, { fallback: 'Não foi possível carregar a visão por Centro de Custo.' }));
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [regime, periodo, dataInicio, dataFim, tipo, centroCusto, grupoDre, incluirSemCentro]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  return (
    <div>
      <PageHeader
        title="Análise por Centro de Custo"
        description="Receitas, despesas, resultado líquido e títulos/baixas vinculados por centro de custo (somente leitura)."
        actions={
          <div className="flex flex-wrap gap-2 items-center">
            <button
              type="button"
              onClick={() => void carregar()}
              className="erp-btn-outline erp-btn-sm"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Atualizar
            </button>
            <Link to="/financeiro/relatorios" className="erp-btn-outline erp-btn-sm">
              Voltar aos relatórios
            </Link>
          </div>
        }
      />

      <div className="erp-card p-4 mb-5 space-y-3">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end">
          <div>
            <label htmlFor="cc-regime" className="erp-label">Regime</label>
            <select
              id="cc-regime"
              className="erp-select mt-1 w-full"
              value={regime}
              onChange={(e) => setRegime(e.target.value as 'competencia' | 'vencimento' | 'caixa')}
            >
              <option value="competencia">Competência</option>
              <option value="vencimento">Vencimento</option>
              <option value="caixa">Caixa</option>
            </select>
          </div>
          <div>
            <label htmlFor="cc-periodo" className="erp-label">Período</label>
            <select
              id="cc-periodo"
              className="erp-select mt-1 w-full"
              value={periodo}
              onChange={(e) => setPeriodo(e.target.value)}
            >
              <option value="mes">Mês atual</option>
              <option value="semana">Semana atual</option>
              <option value="hoje">Hoje</option>
              <option value="todos">Todo o histórico</option>
              <option value="personalizado">Personalizado</option>
            </select>
          </div>
          <div>
            <label htmlFor="cc-tipo" className="erp-label">Carteira</label>
            <select
              id="cc-tipo"
              className="erp-select mt-1 w-full"
              value={tipo}
              onChange={(e) => setTipo(e.target.value as 'AMBOS' | 'RECEBER' | 'PAGAR')}
            >
              <option value="AMBOS">Receitas e Despesas</option>
              <option value="RECEBER">Somente Receitas (CR)</option>
              <option value="PAGAR">Somente Despesas (CP)</option>
            </select>
          </div>
          <div>
            <label htmlFor="cc-centro" className="erp-label">Centro de custo</label>
            <select
              id="cc-centro"
              className="erp-select mt-1 w-full"
              value={centroCusto}
              onChange={(e) => setCentroCusto(e.target.value)}
            >
              <option value="">Todos</option>
              <option value="SEM_CENTRO">Sem centro de custo</option>
              {centros.map((cc) => (
                <option key={cc.id} value={String(cc.id)}>
                  {cc.nome}
                </option>
              ))}
            </select>
          </div>
          <div className="lg:col-span-2">
            <label htmlFor="cc-grupo-dre" className="erp-label">Grupo DRE</label>
            <select
              id="cc-grupo-dre"
              className="erp-select mt-1 w-full"
              value={grupoDre}
              onChange={(e) => setGrupoDre(e.target.value)}
            >
              <option value="">Todos os grupos DRE</option>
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
                <label htmlFor="cc-data-inicio" className="erp-label">Data inicial</label>
                <input
                  id="cc-data-inicio"
                  type="date"
                  className="erp-input mt-1"
                  value={dataInicio}
                  onChange={(e) => setDataInicio(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="cc-data-fim" className="erp-label">Data final</label>
                <input
                  id="cc-data-fim"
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
              checked={incluirSemCentro}
              onChange={(e) => setIncluirSemCentro(e.target.checked)}
            />
            Incluir lançamentos sem centro de custo
          </label>
        </div>
      </div>

      {loading ? <TableSkeleton rows={6} /> : null}
      {!loading && error ? <ErrorState message={error} onRetry={() => void carregar()} /> : null}

      {!loading && !error && data ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Total de receitas</div>
              <div className="text-lg font-semibold tabular-nums text-emerald-700 dark:text-emerald-400 mt-1">
                {formatMoneyBRL(data.cards.total_receitas)}
              </div>
            </div>
            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Total de despesas</div>
              <div className="text-lg font-semibold tabular-nums text-rose-700 dark:text-rose-400 mt-1">
                {formatMoneyBRL(data.cards.total_despesas)}
              </div>
            </div>
            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Resultado líquido</div>
              <div
                className={`text-lg font-semibold tabular-nums mt-1 ${
                  Number(data.cards.resultado_liquido) >= 0
                    ? 'text-emerald-700 dark:text-emerald-400'
                    : 'text-destructive'
                }`}
              >
                {formatMoneyBRL(data.cards.resultado_liquido)}
              </div>
            </div>
            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Sem centro de custo</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {data.cards.sem_centro_custo.quantidade} item(ns)
              </div>
              <div className="text-xs text-muted-foreground mt-0.5 tabular-nums">
                Movimentado: {formatMoneyBRL(data.cards.sem_centro_custo.valor_movimentado)}
              </div>
            </div>
          </div>

          <div className="erp-card overflow-x-auto">
            <div className="p-4 border-b border-border">
              <h2 className="font-semibold text-foreground">Consolidado por Centro de Custo</h2>
              <p className="text-xs text-muted-foreground mt-0.5">
                Regime: {REGIME_LABELS[data.regime]}
                {data.periodo.data_inicio && data.periodo.data_fim
                  ? ` · ${data.periodo.data_inicio} a ${data.periodo.data_fim}`
                  : ' · Todo o histórico'}
              </p>
            </div>

            {data.linhas.length === 0 ? (
              <div className="p-6">
                <EmptyState message="Nenhum movimento encontrado para os filtros selecionados." />
              </div>
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="p-3 font-medium">Centro de custo</th>
                    <th className="p-3 font-medium text-right">Receitas</th>
                    <th className="p-3 font-medium text-right">% Rec.</th>
                    <th className="p-3 font-medium text-right">Despesas</th>
                    <th className="p-3 font-medium text-right">% Desp.</th>
                    <th className="p-3 font-medium text-right">Resultado</th>
                    <th className="p-3 font-medium text-right">Títulos</th>
                    <th className="p-3 font-medium text-right">Baixas</th>
                  </tr>
                </thead>
                <tbody>
                  {data.linhas.map((ln) => (
                    <tr
                      key={ln.centro_custo_id ?? 'sem-centro'}
                      className="border-b border-border/50 hover:bg-muted/20 cursor-pointer"
                      onClick={() =>
                        setCentroCusto(
                          ln.centro_custo_id === null ? 'SEM_CENTRO' : String(ln.centro_custo_id),
                        )
                      }
                      title="Clique para filtrar os lançamentos deste centro de custo"
                    >
                      <td className="p-3 font-medium">
                        {ln.centro_custo_nome}
                        {ln.sem_centro_custo ? (
                          <span className="ml-2 text-xs text-muted-foreground">(não classificado)</span>
                        ) : null}
                      </td>
                      <td className="p-3 text-right tabular-nums text-emerald-700 dark:text-emerald-400">
                        {formatMoneyBRL(ln.receitas)}
                      </td>
                      <td className="p-3 text-right tabular-nums text-muted-foreground">
                        {ln.participacao_receitas_pct}%
                      </td>
                      <td className="p-3 text-right tabular-nums text-rose-700 dark:text-rose-400">
                        {formatMoneyBRL(ln.despesas)}
                      </td>
                      <td className="p-3 text-right tabular-nums text-muted-foreground">
                        {ln.participacao_despesas_pct}%
                      </td>
                      <td
                        className={`p-3 text-right tabular-nums font-semibold ${
                          Number(ln.resultado) >= 0
                            ? 'text-emerald-700 dark:text-emerald-400'
                            : 'text-destructive'
                        }`}
                      >
                        {formatMoneyBRL(ln.resultado)}
                      </td>
                      <td className="p-3 text-right tabular-nums">{ln.qtd_titulos}</td>
                      <td className="p-3 text-right tabular-nums">{ln.qtd_baixas}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          <div className="erp-card overflow-x-auto">
            <div className="p-4 border-b border-border flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-semibold text-foreground">
                  {data.regime === 'caixa' ? 'Baixas vinculadas' : 'Títulos vinculados'}
                </h2>
                <p className="text-xs text-muted-foreground mt-0.5">
                  {data.total_itens_vinculados} registro(s) no período
                  {centroCusto ? ' para o centro selecionado' : ''}.
                </p>
              </div>
              {centroCusto ? (
                <button
                  type="button"
                  className="erp-btn-outline erp-btn-sm"
                  onClick={() => setCentroCusto('')}
                >
                  Mostrar todos os centros
                </button>
              ) : null}
            </div>

            {data.regime === 'caixa' ? (
              data.baixas.length === 0 ? (
                <div className="p-6">
                  <EmptyState message="Nenhuma baixa vinculada encontrada para os filtros selecionados." />
                </div>
              ) : (
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b text-left text-muted-foreground">
                      <th className="p-3 font-medium">Data baixa</th>
                      <th className="p-3 font-medium">Tipo</th>
                      <th className="p-3 font-medium">Título</th>
                      <th className="p-3 font-medium">Contraparte</th>
                      <th className="p-3 font-medium">Centro de custo</th>
                      <th className="p-3 font-medium">Grupo DRE</th>
                      <th className="p-3 font-medium text-right">Valor</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.baixas.map((b) => (
                      <tr key={b.id} className="border-b border-border/50">
                        <td className="p-3 tabular-nums">{b.data_baixa}</td>
                        <td className="p-3 text-xs font-medium">{b.tipo === 'RECEBER' ? 'CR' : 'CP'}</td>
                        <td className="p-3 font-mono text-xs">{b.numero_titulo}</td>
                        <td className="p-3">{b.contraparte_nome}</td>
                        <td className="p-3">{b.centro_custo_nome}</td>
                        <td className="p-3 text-xs text-muted-foreground">
                          {b.grupo_dre_label || 'Sem classificação'}
                        </td>
                        <td className="p-3 text-right tabular-nums font-medium">
                          {formatMoneyBRL(b.valor)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )
            ) : data.titulos.length === 0 ? (
              <div className="p-6">
                <EmptyState message="Nenhum título vinculado encontrado para os filtros selecionados." />
              </div>
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="p-3 font-medium">Data ref.</th>
                    <th className="p-3 font-medium">Tipo</th>
                    <th className="p-3 font-medium">Título</th>
                    <th className="p-3 font-medium">Contraparte</th>
                    <th className="p-3 font-medium">Centro de custo</th>
                    <th className="p-3 font-medium">Grupo DRE</th>
                    <th className="p-3 font-medium text-right">Valor</th>
                    <th className="p-3 font-medium text-right">Em aberto</th>
                  </tr>
                </thead>
                <tbody>
                  {data.titulos.map((t) => (
                    <tr key={t.id} className="border-b border-border/50">
                      <td className="p-3 tabular-nums">{t.data_referencia || t.data_emissao}</td>
                      <td className="p-3 text-xs font-medium">{t.tipo === 'RECEBER' ? 'CR' : 'CP'}</td>
                      <td className="p-3 font-mono text-xs">{t.numero}</td>
                      <td className="p-3">{t.contraparte_nome}</td>
                      <td className="p-3">{t.centro_custo_nome}</td>
                      <td className="p-3 text-xs text-muted-foreground">
                        {t.grupo_dre_label || 'Sem classificação'}
                      </td>
                      <td className="p-3 text-right tabular-nums font-medium">
                        {formatMoneyBRL(t.valor_original)}
                      </td>
                      <td className="p-3 text-right tabular-nums">{formatMoneyBRL(t.valor_aberto)}</td>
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
