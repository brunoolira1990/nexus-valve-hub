import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { RefreshCw } from 'lucide-react';
import { ReportShell } from '@/components/pattern/ReportShell';
import { EmptyState, ErrorState } from '@/components/list/ListStates';
import { TableSkeleton } from '@/components/nexus/Skeleton';
import { apiErrorMessage } from '@/services/api/config';
import {
  financeiroService,
  type AgingLado,
  type CentroCusto,
  type RelatorioAgingCrCp,
} from '@/services/api/financeiro';
import { GRUPOS_DRE_OPCOES } from '@/lib/financeiroGruposDre';
import { formatMoneyBRL } from '@/lib/money';

function formatDias(v: number | null | undefined): string {
  if (v === null || v === undefined) return '—';
  return `${v.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} d`;
}

function AgingTabelaFaixas({
  titulo,
  lado,
  tone,
}: {
  titulo: string;
  lado: AgingLado;
  tone: 'receber' | 'pagar';
}) {
  const accent = tone === 'receber' ? 'text-success' : 'text-destructive';

  return (
    <div className="erp-card overflow-x-auto">
      <div className="p-4 border-b border-border flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-semibold text-foreground">{titulo}</h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            {lado.quantidade_abertos} título(s) em aberto · {lado.quantidade_vencidos} vencido(s) ({lado.percentual_vencido}%)
            {lado.atraso_medio_vencidos_dias !== null
              ? ` · Atraso médio: ${formatDias(lado.atraso_medio_vencidos_dias)}`
              : ''}
          </p>
        </div>
        <div className="text-right">
          <div className="text-xs text-muted-foreground">Saldo em aberto</div>
          <div className={`text-lg font-semibold tabular-nums ${accent}`}>
            {formatMoneyBRL(lado.total_em_aberto)}
          </div>
        </div>
      </div>

      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-muted-foreground">
            <th className="p-3 font-medium">Faixa</th>
            <th className="p-3 font-medium text-right">Qtd.</th>
            <th className="p-3 font-medium text-right">Saldo em aberto</th>
            <th className="p-3 font-medium text-right">% do total</th>
          </tr>
        </thead>
        <tbody>
          {lado.faixas.map((f) => (
            <tr key={f.codigo} className="border-b border-border/50">
              <td className="p-3">
                <span
                  className={
                    f.tipo_faixa === 'vencido'
                      ? 'font-medium text-destructive'
                      : 'font-medium text-foreground'
                  }
                >
                  {f.label}
                </span>
              </td>
              <td className="p-3 text-right tabular-nums">{f.quantidade}</td>
              <td className="p-3 text-right tabular-nums">{formatMoneyBRL(f.valor)}</td>
              <td className="p-3 text-right tabular-nums">{f.percentual}%</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function RelatorioAgingPage() {
  const [tipo, setTipo] = useState<'AMBOS' | 'RECEBER' | 'PAGAR'>('AMBOS');
  const [segmento, setSegmento] = useState<'TODOS' | 'VENDA_PROPRIA' | 'REP_COMISSAO'>('TODOS');
  const [dataBase, setDataBase] = useState('');
  const [centroCusto, setCentroCusto] = useState('');
  const [grupoDre, setGrupoDre] = useState('');
  const [cortes, setCortes] = useState('');

  const [centros, setCentros] = useState<CentroCusto[]>([]);
  const [data, setData] = useState<RelatorioAgingCrCp | null>(null);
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
      const params: Record<string, string> = { tipo, segmento };
      if (dataBase) params.data_base = dataBase;
      if (centroCusto) params.centro_custo = centroCusto;
      if (grupoDre) params.grupo_dre = grupoDre;
      if (cortes.trim()) params.cortes = cortes.trim();
      const resp = await financeiroService.relatorioAging(params);
      setData(resp);
    } catch (e) {
      setError(apiErrorMessage(e, { fallback: 'Não foi possível carregar os vencimentos a receber e a pagar.' }));
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [tipo, segmento, dataBase, centroCusto, grupoDre, cortes]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  return (
      <ReportShell
        title="Vencimentos a receber e a pagar"
        description="Quanto está vencido e quanto ainda vai vencer, por faixa de atraso. Também mostra em quantos dias, em média, a empresa recebe e paga."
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

      >

      <div className="erp-card p-4 mb-5">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end">
          <div>
            <label htmlFor="aging-tipo" className="erp-label">Carteira</label>
            <select
              id="aging-tipo"
              className="erp-select mt-1 w-full"
              value={tipo}
              onChange={(e) => setTipo(e.target.value as 'AMBOS' | 'RECEBER' | 'PAGAR')}
            >
              <option value="AMBOS">A receber e a pagar (os dois)</option>
              <option value="RECEBER">Contas a Receber</option>
              <option value="PAGAR">Contas a Pagar</option>
            </select>
          </div>
          <div>
            <label htmlFor="aging-segmento" className="erp-label">Segmento</label>
            <select
              id="aging-segmento"
              className="erp-select mt-1 w-full"
              value={segmento}
              onChange={(e) =>
                setSegmento(e.target.value as 'TODOS' | 'VENDA_PROPRIA' | 'REP_COMISSAO')
              }
            >
              <option value="TODOS">Todos os segmentos</option>
              <option value="VENDA_PROPRIA">Venda própria / Geral</option>
              <option value="REP_COMISSAO">Comissão de Representação</option>
            </select>
          </div>
          <div>
            <label htmlFor="aging-data-base" className="erp-label">Data base</label>
            <input
              id="aging-data-base"
              type="date"
              className="erp-input mt-1 w-full"
              value={dataBase}
              onChange={(e) => setDataBase(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="aging-centro-custo" className="erp-label">Centro de custo</label>
            <select
              id="aging-centro-custo"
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
          <div>
            <label htmlFor="aging-grupo-dre" className="erp-label">Grupo DRE</label>
            <select
              id="aging-grupo-dre"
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
          <div>
            <label htmlFor="aging-cortes" className="erp-label">Cortes de dias</label>
            <input
              id="aging-cortes"
              className="erp-input mt-1 w-full"
              placeholder="Ex.: 30,60,90"
              value={cortes}
              onChange={(e) => setCortes(e.target.value)}
            />
          </div>
        </div>
      </div>

      {loading ? <TableSkeleton rows={6} /> : null}
      {!loading && error ? <ErrorState message={error} onRetry={() => void carregar()} /> : null}

      {!loading && !error && data ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">A receber em aberto / vencido</div>
              <div className="text-lg font-semibold tabular-nums text-success mt-1">
                {formatMoneyBRL(data.receber.total_em_aberto)}
              </div>
              <div className="text-xs text-destructive mt-0.5 tabular-nums">
                Vencido: {formatMoneyBRL(data.receber.total_vencido)} ({data.receber.percentual_vencido}%)
              </div>
            </div>

            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">A pagar em aberto / vencido</div>
              <div className="text-lg font-semibold tabular-nums text-destructive mt-1">
                {formatMoneyBRL(data.pagar.total_em_aberto)}
              </div>
              <div className="text-xs text-destructive mt-0.5 tabular-nums">
                Vencido: {formatMoneyBRL(data.pagar.total_vencido)} ({data.pagar.percentual_vencido}%)
              </div>
            </div>

            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Tempo médio para receber</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {formatDias(data.indicadores.pmr_dias)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5">
                Dias entre vender e receber, em média · {data.indicadores.base_baixas_pmr} baixa(s) · venda própria: {formatDias(data.indicadores.pmr_venda_propria_dias)} · comissão: {formatDias(data.indicadores.pmr_rep_comissao_dias)}
              </div>
            </div>

            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Tempo médio para pagar</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {formatDias(data.indicadores.pmp_dias)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5">
                Dias até pagar, em média · {data.indicadores.base_baixas_pmp} baixa(s) consideradas
              </div>
            </div>

            <div className="erp-card p-4">
              <div className="text-xs text-muted-foreground">Diferença entre receber e pagar</div>
              <div className="text-lg font-semibold tabular-nums mt-1">
                {formatDias(data.indicadores.ciclo_financeiro_dias)}
              </div>
              <div className="text-xs text-muted-foreground mt-0.5 tabular-nums">
                Tempo médio para receber menos o tempo médio para pagar · saldo líquido aberto: {formatMoneyBRL(data.indicadores.saldo_liquido_em_aberto)}
              </div>
            </div>
          </div>

          <h2 className="font-semibold text-foreground">Vencimentos por faixa de atraso</h2>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {tipo !== 'PAGAR' ? (
              <AgingTabelaFaixas titulo="A receber — por faixa de atraso" lado={data.receber} tone="receber" />
            ) : null}
            {tipo !== 'RECEBER' ? (
              <AgingTabelaFaixas titulo="A pagar — por faixa de atraso" lado={data.pagar} tone="pagar" />
            ) : null}
          </div>

          {tipo !== 'PAGAR' ? (
            <div className="erp-card overflow-x-auto">
              <div className="p-4 border-b border-border">
                <h2 className="font-semibold text-foreground">
                  A receber: venda própria x comissão de representação
                </h2>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Data base: {data.data_base} · A separação é automática, pela origem do título.
                </p>
              </div>
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="p-3 font-medium">Segmento</th>
                    <th className="p-3 font-medium text-right">Qtd. abertos</th>
                    <th className="p-3 font-medium text-right">A vencer</th>
                    <th className="p-3 font-medium text-right">Vencido</th>
                    <th className="p-3 font-medium text-right">Total em aberto</th>
                    <th className="p-3 font-medium text-right">% vencido</th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    data.receber.por_segmento.venda_propria,
                    data.receber.por_segmento.rep_comissao,
                  ].map((seg) => (
                    <tr key={seg.codigo} className="border-b border-border/50">
                      <td className="p-3 font-medium">{seg.label}</td>
                      <td className="p-3 text-right tabular-nums">{seg.quantidade_abertos}</td>
                      <td className="p-3 text-right tabular-nums">{formatMoneyBRL(seg.total_a_vencer)}</td>
                      <td className="p-3 text-right tabular-nums text-destructive">
                        {formatMoneyBRL(seg.total_vencido)}
                      </td>
                      <td className="p-3 text-right tabular-nums font-medium">
                        {formatMoneyBRL(seg.total_em_aberto)}
                      </td>
                      <td className="p-3 text-right tabular-nums">{seg.percentual_vencido}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}

          <div className="erp-card overflow-x-auto">
            <div className="p-4 border-b border-border flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-semibold text-foreground">Títulos em aberto por criticidade</h2>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Ordenados por maior atraso ({data.total_titulos_abertos} título(s) no filtro).
                </p>
              </div>
            </div>
            {data.titulos.length === 0 ? (
              <div className="p-6">
                <EmptyState message="Nenhum título em aberto para os filtros selecionados." />
              </div>
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="p-3 font-medium">Tipo</th>
                    <th className="p-3 font-medium">Documento</th>
                    <th className="p-3 font-medium">Contraparte</th>
                    <th className="p-3 font-medium">Segmento</th>
                    <th className="p-3 font-medium">Vencimento</th>
                    <th className="p-3 font-medium">Faixa</th>
                    <th className="p-3 font-medium text-right">Dias</th>
                    <th className="p-3 font-medium text-right">Saldo aberto</th>
                  </tr>
                </thead>
                <tbody>
                  {data.titulos.map((t) => (
                    <tr key={t.id} className="border-b border-border/50">
                      <td className="p-3">
                        <span className="text-xs font-medium">
                          {t.tipo === 'RECEBER' ? 'Receber' : 'Pagar'}
                        </span>
                      </td>
                      <td className="p-3 font-mono text-xs">{t.numero}</td>
                      <td className="p-3">{t.contraparte_nome}</td>
                      <td className="p-3 text-xs text-muted-foreground">{t.segmento_label}</td>
                      <td className="p-3 tabular-nums">{t.data_vencimento}</td>
                      <td className="p-3">
                        <span className={t.vencido ? 'text-destructive font-medium' : 'text-muted-foreground'}>
                          {t.faixa_label}
                        </span>
                      </td>
                      <td className="p-3 text-right tabular-nums">
                        {t.dias_atraso > 0 ? `+${t.dias_atraso}d` : `${t.dias_atraso}d`}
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
    </ReportShell>
  );
}
