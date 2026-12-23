import { useState } from 'react';
import { Link } from 'react-router-dom';
import { X } from 'lucide-react';
import {
  dashboardService,
  type DashboardModuloBI,
} from '@/services/api/dashboard';
import { useDashboardBI, type DashboardBIFetcher, type DashboardBIModulo } from '@/hooks/useDashboardBI';
import { useDashboardPermissoes } from '@/hooks/useDashboardPermissoes';
import { BIPageLayout } from '@/components/bi/BIPageLayout';
import { BIFilterBar } from '@/components/bi/BIFilterBar';
import { BIKpiCard } from '@/components/bi/BIKpiCard';
import { BIKpiHeroCard } from '@/components/bi/BIKpiHeroCard';
import { BIChartCard } from '@/components/bi/BIChartCard';
import { BIRankingList } from '@/components/bi/BIRankingList';
import { BIAlertList } from '@/components/bi/BIAlertList';
import { BILastDocuments } from '@/components/bi/BILastDocuments';
import { BIAccessDenied } from '@/components/bi/BIAccessDenied';
import { BISkeletonPainel } from '@/components/bi/BISkeleton';
import { BIErrorState } from '@/components/bi/BIErrorState';
import { BIPreparationState } from '@/components/bi/BIPreparationState';
import { BIModuleNav } from '@/components/bi/BIModuleNav';
import { BISectionTitle } from '@/components/bi/BISectionTitle';
import {
  KPI_SPARK_CHART,
  MODULO_HERO_KPI,
  serieDoGrafico,
} from '@/components/bi/dashboardBiConfig';

const FETCHERS: Record<DashboardBIModulo, DashboardBIFetcher> = {
  comercial: dashboardService.getComercial,
  fiscal: dashboardService.getFiscal,
  estoque: dashboardService.getEstoque,
  expedicao: dashboardService.getExpedicao,
  compras: dashboardService.getCompras,
  qualidade: dashboardService.getQualidade,
  financeiro: dashboardService.getFinanceiro,
};

const MODULO_LABELS: Record<DashboardBIModulo, string> = {
  comercial: 'Comercial',
  fiscal: 'Fiscal',
  estoque: 'Estoque',
  expedicao: 'Expedição',
  compras: 'Compras',
  qualidade: 'Qualidade',
  financeiro: 'Financeiro',
};

const MODULO_SUBTITLES: Record<DashboardBIModulo, string> = {
  comercial: 'Pedidos, propostas e valor a faturar',
  fiscal: 'NF-e produção/homologação, DF-e recebidos, SEFAZ e certificados',
  estoque: 'Saldos, rastreabilidade, alertas e atendimentos',
  expedicao: 'Separação, retirada, trânsito e entregas',
  compras: 'Pedidos de compra, NF-e de entrada e CT-e',
  qualidade: 'Certificados, rastreabilidade, CF fornecedor e corridas',
  financeiro: 'Recebimentos, pagamentos, vencimentos e alertas operacionais',
};

type DashboardModuloViewProps = {
  modulo: DashboardBIModulo;
};

function splitKpis(modulo: DashboardBIModulo, data: DashboardModuloBI) {
  const heroId = data.hero_kpi_id ?? MODULO_HERO_KPI[modulo];
  const hero = heroId ? data.kpis.find((k) => k.id === heroId) : null;
  const secondary = data.kpis.filter((k) => k.id !== heroId);
  return { hero, secondary };
}

function ModuloContent({ modulo, data }: { modulo: DashboardBIModulo; data: DashboardModuloBI }) {
  const graficos = data.graficos ?? [];
  const rankings = data.rankings ?? [];
  const alertas = data.alertas ?? [];
  const ultimos = data.ultimos ?? [];
  const links = data.links ?? [];
  const kpis = data.kpis ?? [];

  if (data.em_preparacao) {
    return (
      <BIPreparationState
        title="Financeiro em preparação"
        message={
          data.mensagem ??
          'Contas a receber serão geradas pela NF-e de saída autorizada em produção. Contas a pagar serão geradas pela NF-e de entrada do fornecedor.'
        }
      />
    );
  }

  const { hero, secondary } = splitKpis(modulo, { ...data, kpis });
  const sparkPorKpi = KPI_SPARK_CHART[modulo] ?? {};

  // Destaque cruzado (cross-filter estilo Power BI): clicar num ponto de um
  // gráfico categórico destaca o mesmo rótulo em todos os gráficos da página
  // (os demais pontos esmaecem). É destaque visual sobre o payload já
  // carregado — a API de BI não recebe filtro por segmento (o parâmetro
  // `status` existe nos filtros, mas nenhum builder o aplica), então KPIs,
  // rankings e listas não são recalculados pelo clique.
  const [cross, setCross] = useState<{ chartId: string; chartTitulo: string; label: string } | null>(null);
  const todosRotulos = new Set(graficos.flatMap((g) => (g.dados ?? []).map((d) => d.label)));
  const crossAtivo = cross && todosRotulos.has(cross.label) ? cross : null;
  const aoSelecionarPonto = (chart: (typeof graficos)[number], label: string) => {
    setCross((atual) =>
      atual && atual.chartId === chart.id && atual.label === label
        ? null
        : { chartId: chart.id, chartTitulo: chart.titulo, label },
    );
  };

  return (
    <>
      <BISectionTitle
        title="Indicadores"
        caption={
          data.periodo_anterior
            ? `Variação comparada com ${data.periodo_anterior.label} (janela anterior de mesma duração)`
            : undefined
        }
      />
      {links.length > 0 ? (
        <section className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
          {links.map((lnk) => (
            <Link
              key={lnk.id}
              to={lnk.link}
              className="erp-card p-4 hover:border-primary/40 transition-colors block border-l-4 border-l-primary/40"
            >
              <p className="text-sm font-semibold text-foreground">{lnk.titulo}</p>
              <p className="text-xs text-muted-foreground mt-1 leading-relaxed">{lnk.descricao}</p>
            </Link>
          ))}
        </section>
      ) : null}

      <section className="mb-8 flex flex-col gap-4 min-w-0">
        {hero ? (
          <div className="min-w-0 w-full">
            <BIKpiHeroCard kpi={hero} />
          </div>
        ) : null}
        {secondary.length > 0 ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4 gap-4 min-w-0">
            {secondary.map((kpi) => (
              <BIKpiCard
                key={kpi.id}
                kpi={kpi}
                spark={serieDoGrafico(data, sparkPorKpi[kpi.id])}
              />
            ))}
          </div>
        ) : null}
      </section>

      {graficos.length > 0 ? (
        <section className="mb-8 min-w-0">
          <BISectionTitle
            title="Análises do período"
            caption="Clique numa barra ou fatia para destacar o valor nos demais gráficos — o link do card abre a lista"
          />
          {crossAtivo ? (
            <div className="mb-4 flex items-center gap-2">
              <span className="inline-flex flex-wrap items-center gap-x-2 gap-y-1 rounded-full border border-nexus-blue/25 bg-nexus-blue/5 py-1 pl-3 pr-1.5 text-xs font-medium text-nexus-blue">
                <span>
                  Destaque cruzado: <strong>{crossAtivo.chartTitulo}</strong> = {crossAtivo.label}
                </span>
                <button
                  type="button"
                  onClick={() => setCross(null)}
                  aria-label="Limpar destaque cruzado"
                  className="rounded-full p-0.5 transition-colors hover:bg-nexus-blue/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <X className="h-3.5 w-3.5" aria-hidden />
                </button>
              </span>
            </div>
          ) : null}
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-4 min-w-0">
            {graficos.map((chart) => (
              <div key={chart.id} className={chart.tipo === 'line' ? 'min-w-0 xl:col-span-2' : 'min-w-0'}>
                <BIChartCard
                  chart={chart}
                  highlightLabel={crossAtivo?.label ?? null}
                  onPointSelect={
                    chart.tipo === 'line'
                      ? undefined
                      : (ponto) => aoSelecionarPonto(chart, ponto.label)
                  }
                />
              </div>
            ))}
          </div>
        </section>
      ) : null}

      {rankings.length > 0 ? (
        <section className="mb-8">
          <BISectionTitle title="Rankings" />
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {rankings.map((ranking) => (
              <BIRankingList
                key={ranking.id}
                ranking={ranking}
                highlightLabel={crossAtivo?.label ?? null}
                valorFormato={
                  ['top_clientes', 'maiores_pedidos_abertos', 'maior_valor_estoque'].includes(
                    ranking.id,
                  )
                    ? 'moeda'
                    : undefined
                }
              />
            ))}
          </div>
        </section>
      ) : null}

      <section className="grid grid-cols-1 lg:grid-cols-2 gap-4 min-w-0">
        <BIAlertList alertas={alertas} compact />
        <BILastDocuments itens={ultimos} />
      </section>
    </>
  );
}

export default function DashboardModuloView({ modulo }: DashboardModuloViewProps) {
  const { permissoes } = useDashboardPermissoes();
  const {
    data,
    loading,
    error,
    forbidden,
    unauthorized,
    appliedFilters,
    applyFilters,
    clearFilters,
    reload,
  } = useDashboardBI(modulo, FETCHERS[modulo]);

  const showEmpresaFilter = modulo === 'comercial' || modulo === 'fiscal';

  if (forbidden) {
    return <BIAccessDenied modulo={MODULO_LABELS[modulo]} />;
  }

  if (unauthorized && !loading) {
    return (
      <BIPageLayout
        title={`BI ${MODULO_LABELS[modulo]}`}
        titleVisible={false}
        subtitle={MODULO_SUBTITLES[modulo]}
        nav={<BIModuleNav permissoes={permissoes} />}
      >
        <BIErrorState message={error ?? undefined} />
      </BIPageLayout>
    );
  }

  return (
    <BIPageLayout
      title={`BI ${MODULO_LABELS[modulo]}`}
      titleVisible={false}
      subtitle={MODULO_SUBTITLES[modulo]}
      periodo={data?.periodo}
      nav={<BIModuleNav permissoes={permissoes} />}
      filters={
        <BIFilterBar
          filters={appliedFilters}
          onApply={applyFilters}
          onClear={clearFilters}
          showEmpresa={showEmpresaFilter}
        />
      }
    >
      {loading && !data ? <BISkeletonPainel /> : null}
      {!loading && error && !data ? (
        <BIErrorState message={error} onRetry={() => void reload()} />
      ) : null}
      {data ? (
        <div
          className={
            loading
              ? 'opacity-50 transition-opacity duration-300'
              : 'transition-opacity duration-300'
          }
          aria-busy={loading}
        >
          <ModuloContent modulo={modulo} data={data} />
        </div>
      ) : null}
    </BIPageLayout>
  );
}
