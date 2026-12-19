import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { DataTable, DataTableShell } from '@/components/nexus/DataTable';
import { ReportShell } from '@/components/pattern/ReportShell';
import { RelatorioFiltrosPanel } from '@/components/financeiro/relatorios/RelatorioFiltrosPanel';
import { RelatorioMetricCards, type RelatorioCardItem } from '@/components/financeiro/relatorios/RelatorioMetricCards';
import { formatMoneyBRL } from '@/lib/money';
import { RelatorioAvisoHistorico } from '@/components/financeiro/relatorios/RelatorioAvisoHistorico';
import { RelatorioPdfActions } from '@/components/financeiro/relatorios/RelatorioPdfActions';
import { useRelatorioFinanceiro } from '@/hooks/useRelatorioFinanceiro';
import { EMPTY_STATE_RELATORIO } from '@/lib/relatorioFinanceiro';
import { financeiroService, type RelatorioCategorias } from '@/services/api/financeiro';

/** Relatório de referência do padrão: ReportShell + grade analítica declarada. */
export default function RelatorioCategoriasPage() {
  const fetcher = useCallback((q: Record<string, string>) => {
    const periodo = q.periodo || q.periodo_baixa || 'mes';
    return financeiroService.relatorioCategorias({ ...q, periodo });
  }, []);
  const { data, loading, error, filtros, aplicarFiltros, reload } =
    useRelatorioFinanceiro<RelatorioCategorias>(fetcher);

  const [categorias, setCategorias] = useState<{ id: number; nome: string }[]>([]);
  const [centros, setCentros] = useState<{ id: number; nome: string }[]>([]);
  const [contas, setContas] = useState<{ id: number; nome: string }[]>([]);

  useEffect(() => {
    void Promise.all([
      financeiroService.listCategorias({ limit: 200 }),
      financeiroService.listCentrosCusto({ limit: 200 }),
      financeiroService.listContasAtivas(),
    ]).then(([cat, cc, cts]) => {
      setCategorias((cat.results ?? []).filter((c) => c.ativo).map((c) => ({ id: c.id, nome: c.nome })));
      setCentros((cc.results ?? []).filter((c) => c.ativo).map((c) => ({ id: c.id, nome: c.nome })));
      setContas(cts.map((c) => ({ id: c.id, nome: c.nome })));
    });
  }, []);

  const cards: RelatorioCardItem[] = data
    ? [
        { titulo: 'Total de receitas', metrica: data.cards.total_receitas, tone: 'receber' },
        { titulo: 'Total de despesas', metrica: data.cards.total_despesas, tone: 'pagar' },
        { titulo: 'Diferença prevista', metrica: data.cards.diferenca_prevista, tone: 'neutro' },
        {
          titulo: 'Sem classificação',
          valor: `${data.cards.sem_classificacao.receitas} rec. / ${data.cards.sem_classificacao.despesas} desp.`,
        },
      ]
    : [];

  return (
    <ReportShell
      title="Receitas e despesas por categoria"
      description="Composição de receitas e despesas por classificação financeira (não é DRE contábil)."
      exportActions={
        <RelatorioPdfActions endpoint="categorias" filtros={filtros} className="flex gap-2" />
      }
      actions={
        <Link to="/financeiro/relatorios" className="erp-btn-outline erp-btn-sm">
          <ArrowLeft className="h-4 w-4" aria-hidden />
          Voltar aos relatórios
        </Link>
      }
      filters={
        <RelatorioFiltrosPanel
          modo="CATEGORIAS"
          filtros={filtros}
          onChange={aplicarFiltros}
          categorias={categorias}
          centros={centros}
          contas={contas}
        />
      }
      summary={
        <>
          {data?.aviso_historico ? (
            <RelatorioAvisoHistorico mensagem={data.aviso_historico} />
          ) : null}
          {data && data.linhas.length > 0 ? <RelatorioMetricCards cards={cards} /> : null}
        </>
      }
      loading={loading}
      error={error}
      empty={Boolean(data && data.linhas.length === 0)}
      emptyMessage={EMPTY_STATE_RELATORIO.categorias}
      onRetry={() => void reload()}
    >
      {data && data.linhas.length > 0 ? (
        <DataTableShell>
          <p className="px-4 pt-3 text-xs text-muted-foreground">
            Original: soma dos títulos filtrados. Em aberto: saldo pendente. Baixado:
            recebido/pago no período. Total: valor considerado no relatório conforme filtros.
          </p>
          <DataTable mobileMode="scroll">
            <thead>
              <tr>
                <th>Categoria</th>
                <th>Tipo</th>
                <th className="text-right">Qtd.</th>
                <th className="text-right" title="Soma dos valores originais dos títulos filtrados">
                  Original
                </th>
                <th className="text-right" title="Saldo ainda pendente (não quitado/cancelado)">
                  Em aberto
                </th>
                <th className="text-right" title="Valor recebido ou pago no período">
                  Baixado
                </th>
                <th className="text-right" title="Valor considerado no relatório conforme filtros">
                  Total
                </th>
              </tr>
            </thead>
            <tbody>
              {data.linhas.map((linha, index) => (
                <tr key={`${linha.categoria_nome}-${linha.tipo}-${index}`}>
                  <td>{linha.categoria_nome}</td>
                  <td>{linha.tipo}</td>
                  <td className="text-right tabular-nums">{linha.quantidade}</td>
                  <td className="text-right tabular-nums">
                    {formatMoneyBRL(linha.valor_original)}
                  </td>
                  <td className="text-right tabular-nums">{formatMoneyBRL(linha.em_aberto)}</td>
                  <td className="text-right tabular-nums">
                    {formatMoneyBRL(linha.baixado_periodo ?? linha.baixado)}
                  </td>
                  <td className="text-right font-medium tabular-nums">
                    {formatMoneyBRL(linha.total_considerado ?? linha.total)}
                  </td>
                </tr>
              ))}
            </tbody>
          </DataTable>
        </DataTableShell>
      ) : null}
    </ReportShell>
  );
}
