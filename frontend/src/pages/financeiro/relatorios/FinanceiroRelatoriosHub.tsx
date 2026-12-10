import { Link } from 'react-router-dom';
import { BarChart3, ChevronRight } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { RELATORIOS_HUB } from '@/lib/relatorioFinanceiro';

export default function FinanceiroRelatoriosHub() {
  return (
    <div>
      <PageHeader
        title="Relatórios"
        description="Relatórios para acompanhar recebimentos, pagamentos, vencimentos e resultados financeiros previstos."
      />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {RELATORIOS_HUB.map((rel) => (
          <Link
            key={rel.id}
            to={rel.path}
            className="erp-card p-5 hover:border-primary/40 transition-colors flex items-start gap-4 group"
          >
            <BarChart3 className="h-8 w-8 text-primary/70 shrink-0 mt-0.5" />
            <div className="flex-1 min-w-0">
              <h2 className="font-semibold text-foreground group-hover:text-primary transition-colors">
                {rel.titulo}
              </h2>
              <p className="text-sm text-muted-foreground mt-1 leading-relaxed">{rel.descricao}</p>
              <span className="text-xs text-primary mt-3 inline-flex items-center gap-1">
                Abrir relatório
                <ChevronRight className="h-3 w-3" />
              </span>
            </div>
          </Link>
        ))}
      </div>

      <div className="mt-8">
        <h2 className="text-sm font-semibold text-foreground mb-3">
          Gestão de Resultado — Análises Gerenciais
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Link
            to="/financeiro/aging"
            className="erp-card p-5 hover:border-primary/40 transition-colors flex items-start gap-4 group"
          >
            <BarChart3 className="h-8 w-8 text-primary/70 shrink-0 mt-0.5" />
            <div className="flex-1 min-w-0">
              <h3 className="font-semibold text-foreground group-hover:text-primary transition-colors">
                Aging CR / CP &amp; PMR/PMP
              </h3>
              <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
                Faixas de atraso, saldos vencidos e a vencer, PMR/PMP e segregação entre venda própria e comissões de representação.
              </p>
              <span className="text-xs text-primary mt-3 inline-flex items-center gap-1">
                Abrir visão gerencial
                <ChevronRight className="h-3 w-3" />
              </span>
            </div>
          </Link>

          <Link
            to="/financeiro/centros-custo"
            className="erp-card p-5 hover:border-primary/40 transition-colors flex items-start gap-4 group"
          >
            <BarChart3 className="h-8 w-8 text-primary/70 shrink-0 mt-0.5" />
            <div className="flex-1 min-w-0">
              <h3 className="font-semibold text-foreground group-hover:text-primary transition-colors">
                Análise por Centro de Custo
              </h3>
              <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
                Receitas, despesas, resultado líquido e títulos/baixas vinculados por centro de custo (competência, vencimento ou caixa).
              </p>
              <span className="text-xs text-primary mt-3 inline-flex items-center gap-1">
                Abrir visão gerencial
                <ChevronRight className="h-3 w-3" />
              </span>
            </div>
          </Link>

          <Link
            to="/financeiro/fluxo-caixa"
            className="erp-card p-5 hover:border-primary/40 transition-colors flex items-start gap-4 group"
          >
            <BarChart3 className="h-8 w-8 text-primary/70 shrink-0 mt-0.5" />
            <div className="flex-1 min-w-0">
              <h3 className="font-semibold text-foreground group-hover:text-primary transition-colors">
                Fluxo de Caixa Previsto × Realizado
              </h3>
              <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
                Reconciliação de baixas efetivadas com saldo em aberto previsto, partindo do saldo inicial das contas financeiras.
              </p>
              <span className="text-xs text-primary mt-3 inline-flex items-center gap-1">
                Abrir visão gerencial
                <ChevronRight className="h-3 w-3" />
              </span>
            </div>
          </Link>

          <Link
            to="/gestao-resultado"
            className="erp-card p-5 hover:border-primary/40 transition-colors flex items-start gap-4 group"
          >
            <BarChart3 className="h-8 w-8 text-primary/70 shrink-0 mt-0.5" />
            <div className="flex-1 min-w-0">
              <h3 className="font-semibold text-foreground group-hover:text-primary transition-colors">
                DRE Gerencial — Gestão de Resultado
              </h3>
              <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
                Demonstrativo gerencial mensal e anual (competência e caixa) com tributos, CMV rastreável, despesas por Grupo DRE/Centro de Custo, drill-down e PDF.
              </p>
              <span className="text-xs text-primary mt-3 inline-flex items-center gap-1">
                Abrir Gestão de Resultado
                <ChevronRight className="h-3 w-3" />
              </span>
            </div>
          </Link>

          <Link
            to="/gestao-resultado/margem"
            className="erp-card p-5 hover:border-primary/40 transition-colors flex items-start gap-4 group"
          >
            <BarChart3 className="h-8 w-8 text-primary/70 shrink-0 mt-0.5" />
            <div className="flex-1 min-w-0">
              <h3 className="font-semibold text-foreground group-hover:text-primary transition-colors">
                Margem &amp; Rentabilidade (Realizada × Prevista)
              </h3>
              <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
                Cruzamento Proposta → Pedido → NF-e de Saída com custo de entrada conferida da corrida e frete rateado de CT-e.
              </p>
              <span className="text-xs text-primary mt-3 inline-flex items-center gap-1">
                Abrir Margem &amp; Rentabilidade
                <ChevronRight className="h-3 w-3" />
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
