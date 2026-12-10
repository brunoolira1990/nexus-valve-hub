import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight, Download, RefreshCw } from 'lucide-react';
import { toast } from 'sonner';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState, ErrorState } from '@/components/list/ListStates';
import { TableSkeleton } from '@/components/nexus/Skeleton';
import { apiErrorMessage } from '@/services/api/config';
import {
  financeiroService,
  type CentroCusto,
  type DreLinha,
  type RelatorioDreGerencial,
} from '@/services/api/financeiro';
import { formatMoneyBRL } from '@/lib/money';

function mesAtualIso(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  return `${y}-${m}`;
}

function anoAtualStr(): string {
  return String(new Date().getFullYear());
}

export default function GestaoResultadoPage() {
  const [regime, setRegime] = useState<'competencia' | 'caixa'>('competencia');
  const [visao, setVisao] = useState<'mensal' | 'anual'>('mensal');
  const [mes, setMes] = useState(mesAtualIso);
  const [ano, setAno] = useState(anoAtualStr);
  const [centroCusto, setCentroCusto] = useState('');

  const [centros, setCentros] = useState<CentroCusto[]>([]);
  const [data, setData] = useState<RelatorioDreGerencial | null>(null);
  const [selectedDrilldown, setSelectedDrilldown] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [exportingPdf, setExportingPdf] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void financeiroService
      .listCentrosCusto({ limit: 200 })
      .then((res) => setCentros(res.results ?? []))
      .catch(() => setCentros([]));
  }, []);

  const queryParams = useMemo(() => {
    const params: Record<string, string> = { regime, visao };
    if (visao === 'anual') {
      if (ano) params.ano = ano;
    } else if (mes) {
      params.mes = mes;
    }
    if (centroCusto) params.centro_custo = centroCusto;
    return params;
  }, [regime, visao, mes, ano, centroCusto]);

  const carregar = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await financeiroService.relatorioDre(queryParams);
      setData(resp);
      setSelectedDrilldown((prev) => (prev && resp.drilldown[prev] ? prev : null));
    } catch (e) {
      setError(apiErrorMessage(e, { fallback: 'Não foi possível carregar a DRE Gerencial.' }));
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [queryParams]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const exportarPdf = async () => {
    setExportingPdf(true);
    try {
      const blob = await financeiroService.baixarDrePdf(queryParams);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `dre-gerencial-${visao === 'anual' ? ano : mes}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      toast.success('PDF da DRE Gerencial gerado.');
    } catch (e) {
      toast.error(apiErrorMessage(e, { fallback: 'Não foi possível gerar o PDF da DRE.' }));
    } finally {
      setExportingPdf(false);
    }
  };

  const drilldownAtivo = useMemo(() => {
    if (!data || !selectedDrilldown) return null;
    const grupo = data.drilldown[selectedDrilldown];
    const linha = data.linhas.find((l) => l.drilldown_key === selectedDrilldown);
    return {
      codigo: selectedDrilldown,
      titulo: linha?.label || selectedDrilldown,
      total: grupo?.total ?? 0,
      truncado: Boolean(grupo?.truncado),
      itens: grupo?.itens ?? [],
    };
  }, [data, selectedDrilldown]);

  const estiloLinha = (ln: DreLinha): string => {
    if (ln.tipo === 'resultado_final') return 'bg-primary/5 font-bold border-t-2 border-primary/30';
    if (ln.tipo === 'total') return 'bg-muted/30 font-semibold';
    if (ln.tipo === 'subtotal') return 'font-semibold';
    return 'text-muted-foreground';
  };

  return (
    <div>
      <PageHeader
        title="Gestão de Resultado — DRE Gerencial"
        description="Demonstrativo de Resultado Gerencial (competência e caixa) por Grupo DRE, Centro de Custo, tributos sobre vendas, CMV rastreável e resultado financeiro."
        actions={
          <div className="flex flex-wrap gap-2 items-center">
            <button
              type="button"
              onClick={() => void exportarPdf()}
              disabled={exportingPdf || loading}
              className="erp-btn-primary erp-btn-sm"
            >
              <Download className="h-3.5 w-3.5" /> {exportingPdf ? 'Gerando PDF…' : 'Exportar PDF'}
            </button>
            <button
              type="button"
              onClick={() => void carregar()}
              className="erp-btn-outline erp-btn-sm"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Atualizar
            </button>
          </div>
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 mb-5">
        <Link
          to="/gestao-resultado/margem"
          className="erp-card p-3.5 hover:border-primary/40 transition-colors flex items-center justify-between gap-2"
        >
          <div>
            <div className="text-sm font-semibold text-foreground">Margem &amp; Rentabilidade</div>
            <div className="text-xs text-muted-foreground">Realizada × Prevista e CT-e</div>
          </div>
          <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
        </Link>
        <Link
          to="/financeiro/fluxo-caixa"
          className="erp-card p-3.5 hover:border-primary/40 transition-colors flex items-center justify-between gap-2"
        >
          <div>
            <div className="text-sm font-semibold text-foreground">Fluxo de Caixa</div>
            <div className="text-xs text-muted-foreground">Previsto × Realizado e saldos</div>
          </div>
          <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
        </Link>
        <Link
          to="/financeiro/aging"
          className="erp-card p-3.5 hover:border-primary/40 transition-colors flex items-center justify-between gap-2"
        >
          <div>
            <div className="text-sm font-semibold text-foreground">Aging CR / CP</div>
            <div className="text-xs text-muted-foreground">Faixas de atraso, PMR e PMP</div>
          </div>
          <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
        </Link>
        <Link
          to="/financeiro/centros-custo"
          className="erp-card p-3.5 hover:border-primary/40 transition-colors flex items-center justify-between gap-2"
        >
          <div>
            <div className="text-sm font-semibold text-foreground">Centros de Custo</div>
            <div className="text-xs text-muted-foreground">Resultado por área e regime</div>
          </div>
          <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
        </Link>
        <Link
          to="/financeiro/cadastros"
          className="erp-card p-3.5 hover:border-primary/40 transition-colors flex items-center justify-between gap-2"
        >
          <div>
            <div className="text-sm font-semibold text-foreground">Classificação DRE</div>
            <div className="text-xs text-muted-foreground">Categorias e saldos de contas</div>
          </div>
          <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
        </Link>
      </div>

      <div className="erp-card p-4 mb-5">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 items-end">
          <div>
            <label htmlFor="dre-regime" className="erp-label">Regime</label>
            <select
              id="dre-regime"
              className="erp-select mt-1 w-full"
              value={regime}
              onChange={(e) => setRegime(e.target.value as 'competencia' | 'caixa')}
            >
              <option value="competencia">Competência</option>
              <option value="caixa">Caixa</option>
            </select>
          </div>
          <div>
            <label htmlFor="dre-visao" className="erp-label">Visão</label>
            <select
              id="dre-visao"
              className="erp-select mt-1 w-full"
              value={visao}
              onChange={(e) => setVisao(e.target.value as 'mensal' | 'anual')}
            >
              <option value="mensal">Mensal</option>
              <option value="anual">Anual</option>
            </select>
          </div>
          {visao === 'mensal' ? (
            <div>
              <label htmlFor="dre-mes" className="erp-label">Mês de referência</label>
              <input
                id="dre-mes"
                type="month"
                className="erp-input mt-1 w-full"
                value={mes}
                onChange={(e) => setMes(e.target.value)}
              />
            </div>
          ) : (
            <div>
              <label htmlFor="dre-ano" className="erp-label">Ano</label>
              <input
                id="dre-ano"
                type="number"
                className="erp-input mt-1 w-full"
                value={ano}
                onChange={(e) => setAno(e.target.value)}
              />
            </div>
          )}
          <div>
            <label htmlFor="dre-centro-custo" className="erp-label">Centro de custo</label>
            <select
              id="dre-centro-custo"
              className="erp-select mt-1 w-full"
              value={centroCusto}
              onChange={(e) => setCentroCusto(e.target.value)}
            >
              <option value="">Todos (consolidado)</option>
              <option value="SEM_CENTRO">Sem centro de custo</option>
              {centros.map((cc) => (
                <option key={cc.id} value={String(cc.id)}>
                  {cc.nome}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {loading ? <TableSkeleton rows={8} /> : null}
      {!loading && error ? <ErrorState message={error} onRetry={() => void carregar()} /> : null}

      {!loading && !error && data ? (
        <div className="space-y-6">
          <div className="rounded-lg border border-border bg-muted/20 px-4 py-3 text-xs text-muted-foreground">
            {data.nota_metodologica}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Receita Bruta</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {formatMoneyBRL(data.cards.receita_bruta)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5">
                Período: {data.periodo.label}
              </div>
            </div>
            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Receita Líquida</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {formatMoneyBRL(data.cards.receita_liquida)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5 tabular-nums">
                Deduções: {formatMoneyBRL(data.cards.deducoes)}
              </div>
            </div>
            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Lucro Bruto</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {formatMoneyBRL(data.cards.lucro_bruto)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5">
                Margem bruta: {data.cards.margem_bruta_pct !== null ? `${data.cards.margem_bruta_pct}%` : '—'}
              </div>
            </div>
            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Resultado Operacional</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {formatMoneyBRL(data.cards.resultado_operacional)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5">
                Margem op.: {data.cards.margem_operacional_pct !== null ? `${data.cards.margem_operacional_pct}%` : '—'}
              </div>
            </div>
            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Resultado Líquido</div>
              <div
                className={`text-lg font-semibold tabular-nums mt-1 ${
                  Number(data.cards.resultado_liquido) >= 0
                    ? 'text-emerald-700 dark:text-emerald-400'
                    : 'text-destructive'
                }`}
              >
                {formatMoneyBRL(data.cards.resultado_liquido)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5">
                Margem líq.: {data.cards.margem_liquida_pct !== null ? `${data.cards.margem_liquida_pct}%` : '—'}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            <div className="erp-card p-3.5">
              <div className="font-medium text-foreground">Reconciliação de Vendas</div>
              <div className="text-muted-foreground mt-1">
                Vendas à vista NF-e: <strong className="tabular-nums">{formatMoneyBRL(data.reconciliacao.vendas_nfe_a_vista)}</strong>
                {' · '}
                {data.reconciliacao.titulos_nfe_reconciliados_sem_duplicidade} título(s) CR deduplicados com NF-e.
              </div>
            </div>
            <div className="erp-card p-3.5">
              <div className="font-medium text-foreground">Cobertura de CMV Rastreável</div>
              <div className="text-muted-foreground mt-1">
                {data.reconciliacao.cmv_rastreabilidade.itens_com_custo} item(ns) com custo ·{' '}
                {data.reconciliacao.cmv_rastreabilidade.itens_sem_custo} sem custo
                {data.reconciliacao.cmv_rastreabilidade.cobertura_pct !== null
                  ? ` (${data.reconciliacao.cmv_rastreabilidade.cobertura_pct}%)`
                  : ''}
              </div>
            </div>
            <div className="erp-card p-3.5">
              <div className="font-medium text-foreground">Pendências de Classificação DRE</div>
              <div className="text-muted-foreground mt-1">
                {data.reconciliacao.pendencias_classificacao_dre.quantidade} lançamento(s) sem Grupo DRE (
                <span className="tabular-nums">
                  {formatMoneyBRL(data.reconciliacao.pendencias_classificacao_dre.valor)}
                </span>
                ).{' '}
                <Link to="/financeiro/cadastros" className="text-primary underline">
                  Classificar categorias
                </Link>
              </div>
            </div>
          </div>

          <div className="erp-card overflow-x-auto">
            <div className="p-4 border-b border-border flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-semibold text-foreground">
                  Demonstrativo de Resultado ({data.regime === 'competencia' ? 'Competência' : 'Caixa'})
                </h2>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Clique em qualquer linha detalhada para abrir o drill-down dos documentos que compõem o valor.
                </p>
              </div>
            </div>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="p-3 font-medium">Descrição</th>
                  <th className="p-3 font-medium text-right">Valor (R$)</th>
                  <th className="p-3 font-medium text-right">AV %</th>
                  <th className="p-3 font-medium text-right w-28">Detalhe</th>
                </tr>
              </thead>
              <tbody>
                {data.linhas.map((ln) => {
                  const temDrill = Boolean(ln.drilldown_key);
                  const qtdDrill = ln.drilldown_key ? data.drilldown[ln.drilldown_key]?.total ?? 0 : 0;
                  const ativo = Boolean(ln.drilldown_key && selectedDrilldown === ln.drilldown_key);
                  return (
                    <tr
                      key={ln.codigo}
                      className={`border-b border-border/50 ${estiloLinha(ln)} ${
                        ativo ? 'ring-1 ring-inset ring-primary/40 bg-primary/5' : ''
                      }`}
                    >
                      <td className={`p-3 ${ln.nivel === 1 ? 'pl-8' : ''}`}>{ln.label}</td>
                      <td className="p-3 text-right tabular-nums">{formatMoneyBRL(ln.valor)}</td>
                      <td className="p-3 text-right tabular-nums text-xs">{ln.av_pct}%</td>
                      <td className="p-3 text-right">
                        {temDrill && ln.drilldown_key ? (
                          <button
                            type="button"
                            className="text-xs text-primary hover:underline"
                            onClick={() =>
                              setSelectedDrilldown((prev) =>
                                prev === ln.drilldown_key ? null : ln.drilldown_key,
                              )
                            }
                          >
                            {ativo ? 'Ocultar' : `Ver (${qtdDrill})`}
                          </button>
                        ) : (
                          <span className="text-xs text-muted-foreground">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {drilldownAtivo ? (
            <div className="erp-card overflow-x-auto" data-testid="dre-drilldown-panel">
              <div className="p-4 border-b border-border flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="font-semibold text-foreground">
                    Drill-down — {drilldownAtivo.titulo}
                  </h3>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    {drilldownAtivo.total} registro(s) na composição desta linha.
                  </p>
                </div>
                <button
                  type="button"
                  className="erp-btn-outline erp-btn-sm"
                  onClick={() => setSelectedDrilldown(null)}
                >
                  Fechar detalhe
                </button>
              </div>
              {drilldownAtivo.itens.length === 0 ? (
                <div className="p-6">
                  <EmptyState message="Nenhum documento compõe esta linha no período." />
                </div>
              ) : (
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b text-left text-muted-foreground">
                      <th className="p-3 font-medium">Data</th>
                      <th className="p-3 font-medium">Origem</th>
                      <th className="p-3 font-medium">Documento</th>
                      <th className="p-3 font-medium">Contraparte</th>
                      <th className="p-3 font-medium">Descrição</th>
                      <th className="p-3 font-medium text-right">Valor</th>
                    </tr>
                  </thead>
                  <tbody>
                    {drilldownAtivo.itens.map((it) => (
                      <tr key={`${it.origem}-${it.id}-${it.documento}`} className="border-b border-border/50">
                        <td className="p-3 tabular-nums">{it.data}</td>
                        <td className="p-3 text-xs text-muted-foreground">{it.origem}</td>
                        <td className="p-3 font-mono text-xs">{it.documento}</td>
                        <td className="p-3">{it.contraparte}</td>
                        <td className="p-3 text-xs text-muted-foreground">{it.descricao}</td>
                        <td className="p-3 text-right tabular-nums font-medium">
                          {formatMoneyBRL(it.valor)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          ) : null}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="erp-card p-4">
              <h3 className="font-semibold text-foreground mb-3">
                Tributos sobre Vendas (NF-e Produção — incluindo IBS/CBS quando destacados)
              </h3>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div>
                  <div className="text-muted-foreground">ICMS / FCP / ST</div>
                  <div className="font-semibold tabular-nums mt-0.5">
                    {formatMoneyBRL(data.tributos_sobre_vendas.icms)}
                  </div>
                </div>
                <div>
                  <div className="text-muted-foreground">DIFAL</div>
                  <div className="font-semibold tabular-nums mt-0.5">
                    {formatMoneyBRL(data.tributos_sobre_vendas.difal)}
                  </div>
                </div>
                <div>
                  <div className="text-muted-foreground">IPI</div>
                  <div className="font-semibold tabular-nums mt-0.5">
                    {formatMoneyBRL(data.tributos_sobre_vendas.ipi)}
                  </div>
                </div>
                <div>
                  <div className="text-muted-foreground">PIS + COFINS</div>
                  <div className="font-semibold tabular-nums mt-0.5">
                    {formatMoneyBRL(
                      Number(data.tributos_sobre_vendas.pis) + Number(data.tributos_sobre_vendas.cofins),
                    )}
                  </div>
                </div>
                <div>
                  <div className="text-muted-foreground">IBS Estadual</div>
                  <div className="font-semibold tabular-nums mt-0.5">
                    {formatMoneyBRL(data.tributos_sobre_vendas.ibs_estadual)}
                  </div>
                </div>
                <div>
                  <div className="text-muted-foreground">IBS Municipal</div>
                  <div className="font-semibold tabular-nums mt-0.5">
                    {formatMoneyBRL(data.tributos_sobre_vendas.ibs_municipal)}
                  </div>
                </div>
                <div>
                  <div className="text-muted-foreground">CBS</div>
                  <div className="font-semibold tabular-nums mt-0.5">
                    {formatMoneyBRL(data.tributos_sobre_vendas.cbs)}
                  </div>
                </div>
                <div>
                  <div className="text-muted-foreground">Total Tributos</div>
                  <div className="font-semibold tabular-nums mt-0.5 text-destructive">
                    {formatMoneyBRL(data.tributos_sobre_vendas.total)}
                  </div>
                </div>
              </div>
            </div>

            <div className="erp-card p-4">
              <h3 className="font-semibold text-foreground mb-3">
                Detalhamento do Resultado Financeiro (Baixas)
              </h3>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div>
                  <div className="text-muted-foreground">Juros recebidos</div>
                  <div className="font-semibold tabular-nums text-emerald-700 dark:text-emerald-400 mt-0.5">
                    {formatMoneyBRL(data.resultado_financeiro_detalhe.juros_recebidos)}
                  </div>
                </div>
                <div>
                  <div className="text-muted-foreground">Multas recebidas</div>
                  <div className="font-semibold tabular-nums text-emerald-700 dark:text-emerald-400 mt-0.5">
                    {formatMoneyBRL(data.resultado_financeiro_detalhe.multas_recebidas)}
                  </div>
                </div>
                <div>
                  <div className="text-muted-foreground">Descontos obtidos</div>
                  <div className="font-semibold tabular-nums text-emerald-700 dark:text-emerald-400 mt-0.5">
                    {formatMoneyBRL(data.resultado_financeiro_detalhe.descontos_obtidos)}
                  </div>
                </div>
                <div>
                  <div className="text-muted-foreground">Tarifas bancárias</div>
                  <div className="font-semibold tabular-nums text-destructive mt-0.5">
                    {formatMoneyBRL(data.resultado_financeiro_detalhe.tarifas_bancarias)}
                  </div>
                </div>
                <div>
                  <div className="text-muted-foreground">Juros pagos</div>
                  <div className="font-semibold tabular-nums text-destructive mt-0.5">
                    {formatMoneyBRL(data.resultado_financeiro_detalhe.juros_pagos)}
                  </div>
                </div>
                <div>
                  <div className="text-muted-foreground">Multas pagas</div>
                  <div className="font-semibold tabular-nums text-destructive mt-0.5">
                    {formatMoneyBRL(data.resultado_financeiro_detalhe.multas_pagas)}
                  </div>
                </div>
                <div>
                  <div className="text-muted-foreground">Descontos concedidos</div>
                  <div className="font-semibold tabular-nums text-destructive mt-0.5">
                    {formatMoneyBRL(data.resultado_financeiro_detalhe.descontos_concedidos)}
                  </div>
                </div>
              </div>
            </div>
          </div>

          {data.despesas_por_centro_custo.length > 0 ? (
            <div className="erp-card overflow-x-auto">
              <div className="p-4 border-b border-border">
                <h3 className="font-semibold text-foreground">Despesas Operacionais por Centro de Custo</h3>
              </div>
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="p-3 font-medium">Centro de custo</th>
                    <th className="p-3 font-medium text-right">Qtd.</th>
                    <th className="p-3 font-medium text-right">Valor</th>
                    <th className="p-3 font-medium text-right">% Desp. Op.</th>
                  </tr>
                </thead>
                <tbody>
                  {data.despesas_por_centro_custo.map((cc) => (
                    <tr key={cc.centro_custo_id ?? 'sem-cc'} className="border-b border-border/50">
                      <td className="p-3 font-medium">{cc.centro_custo_nome}</td>
                      <td className="p-3 text-right tabular-nums">{cc.quantidade}</td>
                      <td className="p-3 text-right tabular-nums">{formatMoneyBRL(cc.valor)}</td>
                      <td className="p-3 text-right tabular-nums">{cc.participacao_pct}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}

          {data.evolucao_mensal.length > 1 ? (
            <div className="erp-card overflow-x-auto">
              <div className="p-4 border-b border-border">
                <h3 className="font-semibold text-foreground">Evolução Mensal da DRE</h3>
              </div>
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="p-3 font-medium">Mês</th>
                    <th className="p-3 font-medium text-right">Rec. Bruta</th>
                    <th className="p-3 font-medium text-right">Rec. Líquida</th>
                    <th className="p-3 font-medium text-right">Custos/CMV</th>
                    <th className="p-3 font-medium text-right">Desp. Op.</th>
                    <th className="p-3 font-medium text-right">Res. Fin.</th>
                    <th className="p-3 font-medium text-right">Res. Líquido</th>
                  </tr>
                </thead>
                <tbody>
                  {data.evolucao_mensal.map((m) => (
                    <tr key={m.mes} className="border-b border-border/50">
                      <td className="p-3 tabular-nums font-medium">{m.mes}</td>
                      <td className="p-3 text-right tabular-nums">{formatMoneyBRL(m.receita_bruta)}</td>
                      <td className="p-3 text-right tabular-nums">{formatMoneyBRL(m.receita_liquida)}</td>
                      <td className="p-3 text-right tabular-nums">{formatMoneyBRL(m.custos)}</td>
                      <td className="p-3 text-right tabular-nums">{formatMoneyBRL(m.despesas_operacionais)}</td>
                      <td className="p-3 text-right tabular-nums">{formatMoneyBRL(m.resultado_financeiro)}</td>
                      <td
                        className={`p-3 text-right tabular-nums font-semibold ${
                          Number(m.resultado_liquido) >= 0
                            ? 'text-emerald-700 dark:text-emerald-400'
                            : 'text-destructive'
                        }`}
                      >
                        {formatMoneyBRL(m.resultado_liquido)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
