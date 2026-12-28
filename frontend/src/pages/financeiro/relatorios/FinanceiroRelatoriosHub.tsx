import { Link } from 'react-router-dom';
import { ArrowRight, BarChart3 } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { RELATORIOS_HUB } from '@/lib/relatorioFinanceiro';

export default function FinanceiroRelatoriosHub() {
  return (
    <div>
      <PageHeader
        title="Relatórios"
        description="Relatórios para acompanhar recebimentos, pagamentos, vencimentos e resultados financeiros previstos."
      />

      <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
        {RELATORIOS_HUB.map((rel) => (
          <Link
            key={rel.id}
            to={rel.path}
            className="nexus-fn-card group flex h-full flex-col"
          >
            <span className="ic"><BarChart3 className="h-[22px] w-[22px]" aria-hidden /></span>
            <div>
              <h2 className="block text-[15.5px] text-nexus-petrol">
                {rel.titulo}
              </h2>
              <p className="mt-1 block text-[13px] leading-[1.5] text-muted-foreground">{rel.descricao}</p>
              <span className="mt-auto flex items-center gap-1 pt-3 text-[13px] font-semibold text-nexus-orange-strong">
                Abrir relatório
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden />
              </span>
            </div>
          </Link>
        ))}
      </div>

      <div className="nexus-section-title">
        <h2>Gestão de Resultado — Análises Gerenciais</h2>
      </div>
      <div>
        <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
          <Link
            to="/financeiro/aging"
            className="nexus-fn-card group flex h-full flex-col"
          >
            <span className="ic"><BarChart3 className="h-[22px] w-[22px]" aria-hidden /></span>
            <div>
              <h3 className="block text-[15.5px] text-nexus-petrol">
                Vencimentos a receber e a pagar
              </h3>
              <p className="mt-1 block text-[13px] leading-[1.5] text-muted-foreground">
                Faixas de atraso, saldos vencidos e a vencer, tempo médio para receber e pagar, e separação entre venda própria e comissões.
              </p>
              <span className="mt-auto flex items-center gap-1 pt-3 text-[13px] font-semibold text-nexus-orange-strong">
                Abrir visão gerencial
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden />
              </span>
            </div>
          </Link>

          <Link
            to="/financeiro/centros-custo"
            className="nexus-fn-card group flex h-full flex-col"
          >
            <span className="ic"><BarChart3 className="h-[22px] w-[22px]" aria-hidden /></span>
            <div>
              <h3 className="block text-[15.5px] text-nexus-petrol">
                Análise por Centro de Custo
              </h3>
              <p className="mt-1 block text-[13px] leading-[1.5] text-muted-foreground">
                Receitas, despesas, resultado líquido e títulos/baixas vinculados por centro de custo (competência, vencimento ou caixa).
              </p>
              <span className="mt-auto flex items-center gap-1 pt-3 text-[13px] font-semibold text-nexus-orange-strong">
                Abrir visão gerencial
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden />
              </span>
            </div>
          </Link>

          <Link
            to="/financeiro/fluxo-caixa"
            className="nexus-fn-card group flex h-full flex-col"
          >
            <span className="ic"><BarChart3 className="h-[22px] w-[22px]" aria-hidden /></span>
            <div>
              <h3 className="block text-[15.5px] text-nexus-petrol">
                Fluxo de Caixa Previsto × Realizado
              </h3>
              <p className="mt-1 block text-[13px] leading-[1.5] text-muted-foreground">
                Reconciliação de baixas efetivadas com saldo em aberto previsto, partindo do saldo inicial das contas financeiras.
              </p>
              <span className="mt-auto flex items-center gap-1 pt-3 text-[13px] font-semibold text-nexus-orange-strong">
                Abrir visão gerencial
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden />
              </span>
            </div>
          </Link>

          <Link
            to="/gestao-resultado"
            className="nexus-fn-card group flex h-full flex-col"
          >
            <span className="ic"><BarChart3 className="h-[22px] w-[22px]" aria-hidden /></span>
            <div>
              <h3 className="block text-[15.5px] text-nexus-petrol">
                DRE Gerencial — Gestão de Resultado
              </h3>
              <p className="mt-1 block text-[13px] leading-[1.5] text-muted-foreground">
                Demonstrativo gerencial mensal e anual (competência e caixa) com tributos, CMV rastreável, despesas por Grupo DRE/Centro de Custo, drill-down e PDF.
              </p>
              <span className="mt-auto flex items-center gap-1 pt-3 text-[13px] font-semibold text-nexus-orange-strong">
                Abrir Gestão de Resultado
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden />
              </span>
            </div>
          </Link>

          <Link
            to="/gestao-resultado/margem"
            className="nexus-fn-card group flex h-full flex-col"
          >
            <span className="ic"><BarChart3 className="h-[22px] w-[22px]" aria-hidden /></span>
            <div>
              <h3 className="block text-[15.5px] text-nexus-petrol">
                Margem &amp; Rentabilidade (Realizada × Prevista)
              </h3>
              <p className="mt-1 block text-[13px] leading-[1.5] text-muted-foreground">
                Cruzamento Proposta → Pedido → NF-e de Saída com custo de entrada conferida da corrida e frete rateado de CT-e.
              </p>
              <span className="mt-auto flex items-center gap-1 pt-3 text-[13px] font-semibold text-nexus-orange-strong">
                Abrir Margem &amp; Rentabilidade
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden />
              </span>
            </div>
          </Link>
        </div>
      </div>

      <p className="text-xs text-muted-foreground mt-8 max-w-2xl">
        Relatórios operacionais somente leitura. O fluxo previsto não utiliza saldo bancário real e não
        substitui conciliação. Não é demonstração de resultados (DRE) contábil.
      </p>
    </div>
  );
}
