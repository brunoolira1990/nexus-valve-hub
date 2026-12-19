import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { RefreshCw, Upload } from 'lucide-react';
import { toast } from 'sonner';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState, ErrorState } from '@/components/list/ListStates';
import { TableSkeleton } from '@/components/nexus/Skeleton';
import { apiErrorMessage } from '@/services/api/config';
import {
  financeiroService,
  type ConciliacaoResumo,
  type ContaFinanceira,
  type ExtratoBancario,
  type ImportarExtratoResumo,
  type LancamentoExtrato,
  type SugestaoVinculo,
} from '@/services/api/financeiro';
import { formatMoneyBRL } from '@/lib/money';

function formatData(iso: string): string {
  const [ano, mes, dia] = iso.split('-');
  if (!ano || !mes || !dia) return iso;
  return `${dia}/${mes}/${ano}`;
}

function dataLocalISO(data: Date): string {
  const ano = data.getFullYear();
  const mes = String(data.getMonth() + 1).padStart(2, '0');
  const dia = String(data.getDate()).padStart(2, '0');
  return `${ano}-${mes}-${dia}`;
}

function primeiroDiaMesISO(): string {
  const hoje = new Date();
  return dataLocalISO(new Date(hoje.getFullYear(), hoje.getMonth(), 1));
}

const STATUS_BADGE: Record<string, string> = {
  PENDENTE: 'bg-warning-soft text-warning-soft-foreground',
  CONCILIADO: 'bg-success-soft text-success-soft-foreground',
  IGNORADO: 'bg-muted text-foreground  ',
  PONTE: 'bg-info-soft text-info-soft-foreground  ',
};

const PONTUACAO_BADGE: Record<string, string> = {
  EXATA: 'bg-success-soft text-success-soft-foreground',
  PROVAVEL: 'bg-warning-soft text-warning-soft-foreground',
  POSSIVEL: 'bg-muted text-foreground  ',
};

function SugestaoTexto({ sugestao }: { sugestao: SugestaoVinculo }) {
  return (
    <span>
      {sugestao.pontuacao_label} · {formatData(sugestao.baixa_data)} ·{' '}
      {sugestao.baixa_tipo_movimento_label} · {formatMoneyBRL(sugestao.baixa_valor)}
      {sugestao.base_valor === 'valor_efetivo' ? ' (valor efetivo)' : ''}
      {sugestao.descricao_relacionada ? ' · descrição relacionada' : ''}
      {sugestao.baixa_titulo_descricao ? ` · ${sugestao.baixa_titulo_descricao}` : ''}
    </span>
  );
}

export default function ConciliacaoBancariaPage() {
  const [contas, setContas] = useState<ContaFinanceira[]>([]);
  const [contaId, setContaId] = useState('');
  const [dataInicio, setDataInicio] = useState(primeiroDiaMesISO());
  const [dataFim, setDataFim] = useState(dataLocalISO(new Date()));

  const [resumo, setResumo] = useState<ConciliacaoResumo | null>(null);
  const [resumoLoading, setResumoLoading] = useState(false);
  const [resumoError, setResumoError] = useState<string | null>(null);

  const [extratos, setExtratos] = useState<ExtratoBancario[]>([]);
  const [extratosLoading, setExtratosLoading] = useState(false);
  const [extratoId, setExtratoId] = useState<number | null>(null);

  const [lancamentos, setLancamentos] = useState<LancamentoExtrato[]>([]);
  const [lancamentosTotal, setLancamentosTotal] = useState(0);
  const [lancamentosLoading, setLancamentosLoading] = useState(false);
  const [filtroStatus, setFiltroStatus] = useState('');
  const [sugestoes, setSugestoes] = useState<Record<number, SugestaoVinculo[]>>({});

  const [categorias, setCategorias] = useState<{ id: number; nome: string }[]>([]);
  const [centros, setCentros] = useState<{ id: number; nome: string }[]>([]);

  const arquivoRef = useRef<HTMLInputElement | null>(null);
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [importando, setImportando] = useState(false);
  const [ultimoImport, setUltimoImport] = useState<ImportarExtratoResumo | null>(null);

  const [acaoAberta, setAcaoAberta] = useState<{
    lancamentoId: number;
    tipo: 'ignorar' | 'ponte';
  } | null>(null);
  const [motivoIgnorar, setMotivoIgnorar] = useState('');
  const [ponteTipo, setPonteTipo] = useState<'PONTE_TRANSITO' | 'PONTE_AJUSTE'>('PONTE_TRANSITO');
  const [ponteMotivo, setPonteMotivo] = useState('');
  const [ponteCategoria, setPonteCategoria] = useState('');
  const [ponteCentro, setPonteCentro] = useState('');
  const [ponteObs, setPonteObs] = useState('');
  const [vincularSelecao, setVincularSelecao] = useState<Record<number, number>>({});
  const [agindo, setAgindo] = useState<Record<number, boolean>>({});

  const extratoSelecionado = extratos.find((e) => e.id === extratoId) ?? null;

  const carregarContas = useCallback(async () => {
    try {
      const lista = await financeiroService.listContasAtivas();
      setContas(lista);
      if (lista.length > 0 && !contaId) {
        setContaId(String(lista[0].id));
      }
    } catch {
      setContas([]);
    }
  }, [contaId]);

  useEffect(() => {
    void carregarContas();
  }, [carregarContas]);

  useEffect(() => {
    void financeiroService
      .listCategorias({ limit: 200 })
      .then((res) => setCategorias(res.results ?? []))
      .catch(() => setCategorias([]));
    void financeiroService
      .listCentrosCusto({ limit: 200 })
      .then((res) => setCentros(res.results ?? []))
      .catch(() => setCentros([]));
  }, []);

  const carregarResumo = useCallback(async () => {
    if (!contaId) return;
    setResumoLoading(true);
    setResumoError(null);
    try {
      const resp = await financeiroService.resumoConciliacao({
        conta_financeira: Number(contaId),
        periodo: 'personalizado',
        data_inicio: dataInicio,
        data_fim: dataFim,
      });
      setResumo(resp);
    } catch (e) {
      setResumoError(apiErrorMessage(e, { fallback: 'Não foi possível carregar o resumo de conciliação.' }));
      setResumo(null);
    } finally {
      setResumoLoading(false);
    }
  }, [contaId, dataInicio, dataFim]);

  const carregarExtratos = useCallback(async () => {
    if (!contaId) return;
    setExtratosLoading(true);
    try {
      const resp = await financeiroService.listExtratos({ conta_financeira: Number(contaId), limit: 50 });
      setExtratos(resp.results ?? []);
    } catch {
      setExtratos([]);
    } finally {
      setExtratosLoading(false);
    }
  }, [contaId]);

  const carregarLancamentos = useCallback(async () => {
    if (!extratoId) {
      setLancamentos([]);
      setSugestoes({});
      return;
    }
    setLancamentosLoading(true);
    try {
      const params: Record<string, string | number> = { limit: 100 };
      if (filtroStatus) params.status = filtroStatus;
      const resp = await financeiroService.listLancamentosExtrato(extratoId, params);
      setLancamentos(resp.results ?? []);
      setLancamentosTotal(resp.count ?? 0);
      const sug = await financeiroService.listSugestoesExtrato(extratoId);
      const mapa: Record<number, SugestaoVinculo[]> = {};
      sug.forEach((item) => {
        mapa[item.lancamento_id] = item.sugestoes;
      });
      setSugestoes(mapa);
    } catch (e) {
      toast.error(apiErrorMessage(e, { fallback: 'Não foi possível carregar os lançamentos do extrato.' }));
      setLancamentos([]);
      setSugestoes({});
    } finally {
      setLancamentosLoading(false);
    }
  }, [extratoId, filtroStatus]);

  useEffect(() => {
    void carregarResumo();
    void carregarExtratos();
  }, [carregarResumo, carregarExtratos]);

  useEffect(() => {
    void carregarLancamentos();
  }, [carregarLancamentos]);

  const recarregarTudo = useCallback(() => {
    void carregarResumo();
    void carregarExtratos();
    void carregarLancamentos();
  }, [carregarResumo, carregarExtratos, carregarLancamentos]);

  const importar = async () => {
    if (!contaId || !arquivo) {
      toast.error('Selecione a conta e o arquivo OFX/CSV.');
      return;
    }
    setImportando(true);
    try {
      const { extrato, resumo: resumoImport } = await financeiroService.importarExtrato(
        Number(contaId),
        arquivo,
      );
      setUltimoImport(resumoImport);
      toast.success(
        `Extrato importado: ${resumoImport.importados} lançamento(s)` +
          (resumoImport.duplicados > 0 ? ` · ${resumoImport.duplicados} duplicado(s) ignorado(s)` : '') +
          (resumoImport.erros.length > 0 ? ` · ${resumoImport.erros.length} linha(s) com erro` : ''),
      );
      setArquivo(null);
      if (arquivoRef.current) arquivoRef.current.value = '';
      setExtratoId(extrato.id);
      void carregarExtratos();
      void carregarResumo();
    } catch (e) {
      toast.error(apiErrorMessage(e, { fallback: 'Não foi possível importar o extrato.' }));
    } finally {
      setImportando(false);
    }
  };

  const executarAcao = async (lancamentoId: number, fn: () => Promise<unknown>, sucesso: string) => {
    setAgindo((atual) => ({ ...atual, [lancamentoId]: true }));
    try {
      await fn();
      toast.success(sucesso);
      setAcaoAberta(null);
      recarregarTudo();
    } catch (e) {
      toast.error(apiErrorMessage(e, { fallback: 'Não foi possível concluir a ação.' }));
    } finally {
      setAgindo((atual) => ({ ...atual, [lancamentoId]: false }));
    }
  };

  const vincular = (lancamento: LancamentoExtrato) => {
    const lista = sugestoes[lancamento.id] ?? [];
    const baixaId = vincularSelecao[lancamento.id] ?? lista[0]?.baixa_id;
    if (!baixaId) {
      toast.error('Nenhuma baixa sugerida para este lançamento.');
      return;
    }
    void executarAcao(lancamento.id, () => financeiroService.vincularLancamento(lancamento.id, baixaId), 'Lançamento conciliado com a baixa.');
  };

  const desvincular = (lancamento: LancamentoExtrato) => {
    void executarAcao(lancamento.id, () => financeiroService.desvincularLancamento(lancamento.id), 'Lançamento reaberto (voltou a pendente).');
  };

  const ignorar = (lancamento: LancamentoExtrato) => {
    if (!motivoIgnorar.trim()) {
      toast.error('Informe o motivo para ignorar o lançamento.');
      return;
    }
    void executarAcao(
      lancamento.id,
      () => financeiroService.ignorarLancamento(lancamento.id, motivoIgnorar.trim()),
      'Lançamento ignorado.',
    );
  };

  const criarPonte = (lancamento: LancamentoExtrato) => {
    if (!ponteMotivo.trim()) {
      toast.error('Informe o motivo da ponte.');
      return;
    }
    void executarAcao(
      lancamento.id,
      () =>
        financeiroService.ponteLancamento(lancamento.id, {
          tipo: ponteTipo,
          motivo: ponteMotivo.trim(),
          categoria: ponteCategoria ? Number(ponteCategoria) : null,
          centro_custo: ponteCentro ? Number(ponteCentro) : null,
          observacoes: ponteObs.trim(),
        }),
      'Ponte criada para o lançamento.',
    );
  };

  const abrirAcao = (lancamentoId: number, tipo: 'ignorar' | 'ponte') => {
    setAcaoAberta({ lancamentoId, tipo });
    setMotivoIgnorar('');
    setPonteTipo('PONTE_TRANSITO');
    setPonteMotivo('');
    setPonteCategoria('');
    setPonteCentro('');
    setPonteObs('');
  };

  return (
    <div>
      <PageHeader
        title="Conciliação bancária"
        description="Importe o extrato OFX/CSV da conta, confira cada lançamento contra as baixas do ERP e resolva as pendências (vincular, ignorar ou ponte). A conciliação só vincula — nenhuma baixa é criada aqui."
        actions={
          <div className="flex flex-wrap gap-2 items-center">
            <button type="button" onClick={() => void carregarResumo()} className="erp-btn-outline erp-btn-sm">
              <RefreshCw className="h-3.5 w-3.5" /> Atualizar
            </button>
            <Link to="/financeiro/relatorios" className="erp-btn-outline erp-btn-sm">
              Voltar aos relatórios
            </Link>
          </div>
        }
      />

      <div className="erp-card p-4 mb-5">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 items-end">
          <div>
            <label htmlFor="conc-conta" className="erp-label">Conta financeira</label>
            <select
              id="conc-conta"
              className="erp-select mt-1 w-full"
              value={contaId}
              onChange={(e) => {
                setContaId(e.target.value);
                setExtratoId(null);
              }}
            >
              {contas.length === 0 ? <option value="">Nenhuma conta ativa</option> : null}
              {contas.map((c) => (
                <option key={c.id} value={String(c.id)}>
                  {c.nome}
                  {c.banco ? ` — ${c.banco}` : ''}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="conc-inicio" className="erp-label">Data início</label>
            <input
              id="conc-inicio"
              type="date"
              className="erp-input mt-1 w-full"
              value={dataInicio}
              onChange={(e) => setDataInicio(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="conc-fim" className="erp-label">Data fim</label>
            <input
              id="conc-fim"
              type="date"
              className="erp-input mt-1 w-full"
              value={dataFim}
              onChange={(e) => setDataFim(e.target.value)}
            />
          </div>
          <div>
            <button type="button" onClick={() => void carregarResumo()} className="erp-btn-primary w-full">
              Aplicar período
            </button>
          </div>
        </div>
      </div>

      {resumoLoading ? <TableSkeleton rows={2} /> : null}
      {!resumoLoading && resumoError ? <ErrorState message={resumoError} onRetry={() => void carregarResumo()} /> : null}

      {!resumoLoading && !resumoError && resumo ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 mb-5">
          <div className="erp-card p-4">
            <div className="text-xs text-muted-foreground">Saldo ERP ({formatData(resumo.periodo.data_fim)})</div>
            <div className="text-lg font-semibold tabular-nums mt-1">
              {formatMoneyBRL(resumo.saldo_erp.saldo_calculado)}
            </div>
            <div className="text-xs text-muted-foreground mt-0.5 tabular-nums">
              Entradas: {formatMoneyBRL(resumo.saldo_erp.entradas_realizadas)} · Saídas:{' '}
              {formatMoneyBRL(resumo.saldo_erp.saidas_realizadas)}
            </div>
          </div>
          <div className="erp-card p-4">
            <div className="text-xs text-muted-foreground">Entradas no extrato</div>
            <div className="text-lg font-semibold tabular-nums mt-1 text-success">
              {formatMoneyBRL(resumo.extrato.entradas)}
            </div>
            <div className="text-xs text-muted-foreground mt-0.5">
              {resumo.extrato.quantidade} lançamento(s) no período
            </div>
          </div>
          <div className="erp-card p-4">
            <div className="text-xs text-muted-foreground">Saídas no extrato</div>
            <div className="text-lg font-semibold tabular-nums mt-1 text-destructive">
              {formatMoneyBRL(resumo.extrato.saidas)}
            </div>
            <div className="text-xs text-muted-foreground mt-0.5">Valores do extrato no período</div>
          </div>
          <div className="erp-card p-4">
            <div className="text-xs text-muted-foreground">Saldo do período (extrato)</div>
            <div className="text-lg font-semibold tabular-nums mt-1">
              {formatMoneyBRL(resumo.extrato.saldo_periodo)}
            </div>
            <div className="text-xs text-muted-foreground mt-0.5">Entradas − saídas do extrato</div>
          </div>
          <div className="erp-card p-4">
            <div className="text-xs text-muted-foreground">Pendente a conciliar</div>
            <div className="text-lg font-semibold tabular-nums mt-1 text-warning">
              {formatMoneyBRL(resumo.diferenca_pendente)}
            </div>
            <div className="text-xs text-muted-foreground mt-0.5 tabular-nums">
              {resumo.por_status.PENDENTE?.quantidade ?? 0} pendente(s) ·{' '}
              {resumo.por_status.CONCILIADO?.quantidade ?? 0} conciliado(s) ·{' '}
              {resumo.por_status.PONTE?.quantidade ?? 0} ponte(s) ·{' '}
              {resumo.por_status.IGNORADO?.quantidade ?? 0} ignorado(s)
            </div>
          </div>
        </div>
      ) : null}

      <div className="erp-card p-4 mb-5">
        <h2 className="font-semibold text-foreground">Importar extrato</h2>
        <p className="text-xs text-muted-foreground mt-0.5">
          Arquivo OFX ou CSV da conta selecionada. Lançamentos já importados são ignorados
          automaticamente (por FITID no OFX ou por data/valor/descrição no CSV).
        </p>
        <div className="flex flex-wrap gap-2 items-end mt-3">
          <div className="flex-1 min-w-52">
            <label htmlFor="conc-arquivo" className="erp-label">Arquivo (.ofx ou .csv)</label>
            <input
              ref={arquivoRef}
              id="conc-arquivo"
              type="file"
              accept=".ofx,.csv"
              className="erp-input mt-1 w-full"
              onChange={(e) => setArquivo(e.target.files?.[0] ?? null)}
            />
          </div>
          <button
            type="button"
            onClick={() => void importar()}
            disabled={importando || !contaId || !arquivo}
            className="erp-btn-primary"
          >
            <Upload className="h-3.5 w-3.5" /> {importando ? 'Importando…' : 'Importar extrato'}
          </button>
        </div>
        {ultimoImport ? (
          <div className="mt-3 text-sm">
            <div className="text-muted-foreground">
              Última importação: {ultimoImport.importados} importado(s) · {ultimoImport.duplicados}{' '}
              duplicado(s) ignorado(s) · {ultimoImport.total_linhas} linha(s) no arquivo.
            </div>
            {ultimoImport.erros.length > 0 ? (
              <ul className="mt-1 text-xs text-destructive list-disc pl-5">
                {ultimoImport.erros.slice(0, 5).map((erro, idx) => (
                  <li key={idx}>
                    Linha {erro.linha}: {erro.motivo}
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}
      </div>

      <div className="erp-card overflow-x-auto mb-5">
        <div className="p-4 border-b border-border">
          <h2 className="font-semibold text-foreground">Extratos importados</h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            Clique em um extrato para ver e resolver os lançamentos.
          </p>
        </div>
        {extratosLoading ? (
          <div className="p-4">
            <TableSkeleton rows={3} />
          </div>
        ) : extratos.length === 0 ? (
          <div className="p-6">
            <EmptyState message="Nenhum extrato importado para esta conta." />
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-muted-foreground">
                <th className="p-3 font-medium">Arquivo</th>
                <th className="p-3 font-medium">Formato</th>
                <th className="p-3 font-medium">Status</th>
                <th className="p-3 font-medium text-right">Lançamentos</th>
                <th className="p-3 font-medium text-right">Pendentes</th>
                <th className="p-3 font-medium text-right">Entradas</th>
                <th className="p-3 font-medium text-right">Saídas</th>
                <th className="p-3 font-medium">Importado em</th>
              </tr>
            </thead>
            <tbody>
              {extratos.map((e) => (
                <tr
                  key={e.id}
                  onClick={() => setExtratoId(e.id)}
                  className={`border-b border-border/50 cursor-pointer hover:bg-accent/50 ${
                    e.id === extratoId ? 'bg-accent/60' : ''
                  }`}
                >
                  <td className="p-3 font-medium">{e.arquivo_nome}</td>
                  <td className="p-3">{e.formato}</td>
                  <td className="p-3">
                    <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${STATUS_BADGE[e.status] ?? ''}`}>
                      {e.status_label}
                    </span>
                  </td>
                  <td className="p-3 text-right tabular-nums">{e.total_lancamentos}</td>
                  <td className="p-3 text-right tabular-nums">{e.pendentes}</td>
                  <td className="p-3 text-right tabular-nums text-success">
                    {formatMoneyBRL(e.total_entradas)}
                  </td>
                  <td className="p-3 text-right tabular-nums text-destructive">
                    {formatMoneyBRL(e.total_saidas)}
                  </td>
                  <td className="p-3 tabular-nums text-xs text-muted-foreground">
                    {formatData(e.criado_em.slice(0, 10))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {extratoSelecionado ? (
        <div className="erp-card overflow-x-auto">
          <div className="p-4 border-b border-border flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-semibold text-foreground">
                Lançamentos — {extratoSelecionado.arquivo_nome}
              </h2>
              <p className="text-xs text-muted-foreground mt-0.5">
                {extratoSelecionado.total_lancamentos} lançamento(s) · {extratoSelecionado.pendentes}{' '}
                pendente(s) · {extratoSelecionado.conciliados} conciliado(s) ·{' '}
                {extratoSelecionado.pontes} ponte(s) · {extratoSelecionado.ignorados} ignorado(s)
                {lancamentosTotal > lancamentos.length
                  ? ` · exibindo ${lancamentos.length} de ${lancamentosTotal}`
                  : ''}
              </p>
            </div>
            <div>
              <label htmlFor="conc-filtro-status" className="erp-label">Status</label>
              <select
                id="conc-filtro-status"
                className="erp-select mt-1"
                value={filtroStatus}
                onChange={(e) => setFiltroStatus(e.target.value)}
              >
                <option value="">Todos</option>
                <option value="PENDENTE">Pendentes</option>
                <option value="CONCILIADO">Conciliados</option>
                <option value="PONTE">Pontes</option>
                <option value="IGNORADO">Ignorados</option>
              </select>
            </div>
          </div>

          {lancamentosLoading ? (
            <div className="p-4">
              <TableSkeleton rows={5} />
            </div>
          ) : lancamentos.length === 0 ? (
            <div className="p-6">
              <EmptyState message="Nenhum lançamento neste extrato para o filtro selecionado." />
            </div>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="p-3 font-medium">Data</th>
                  <th className="p-3 font-medium">Descrição</th>
                  <th className="p-3 font-medium">Documento</th>
                  <th className="p-3 font-medium text-right">Valor</th>
                  <th className="p-3 font-medium">Status</th>
                  <th className="p-3 font-medium">Conciliação</th>
                </tr>
              </thead>
              <tbody>
                {lancamentos.map((lanc) => {
                  const lista = sugestoes[lanc.id] ?? [];
                  const ocupada = agindo[lanc.id] ?? false;
                  return (
                    <tr key={lanc.id} className="border-b border-border/50 align-top">
                      <td className="p-3 tabular-nums whitespace-nowrap">{formatData(lanc.data)}</td>
                      <td className="p-3">
                        <div className="font-medium">{lanc.descricao || '—'}</div>
                        {lanc.vinculo ? (
                          <div className="text-xs text-muted-foreground mt-1">
                            {lanc.vinculo.tipo_label}
                            {lanc.vinculo.baixa_tipo_movimento_label
                              ? ` · ${lanc.vinculo.baixa_tipo_movimento_label}`
                              : ''}
                            {lanc.vinculo.baixa_data ? ` · ${formatData(lanc.vinculo.baixa_data)}` : ''}
                            {lanc.vinculo.baixa_valor ? ` · ${formatMoneyBRL(lanc.vinculo.baixa_valor)}` : ''}
                            {lanc.vinculo.categoria_nome ? ` · ${lanc.vinculo.categoria_nome}` : ''}
                            {lanc.vinculo.centro_custo_nome ? ` · ${lanc.vinculo.centro_custo_nome}` : ''}
                            {lanc.motivo_resolucao ? ` · ${lanc.motivo_resolucao}` : ''}
                          </div>
                        ) : null}
                      </td>
                      <td className="p-3 font-mono text-xs">{lanc.documento || lanc.fitid || '—'}</td>
                      <td
                        className={`p-3 text-right tabular-nums font-medium ${
                          Number(lanc.valor) >= 0
                            ? 'text-success'
                            : 'text-destructive'
                        }`}
                      >
                        {formatMoneyBRL(lanc.valor)}
                      </td>
                      <td className="p-3">
                        <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${STATUS_BADGE[lanc.status] ?? ''}`}>
                          {lanc.status_label}
                        </span>
                      </td>
                      <td className="p-3">
                        {lanc.status === 'PENDENTE' ? (
                          <div className="space-y-2 min-w-64">
                            {lista.length > 0 ? (
                              <div className="flex flex-wrap gap-2 items-center">
                                <select
                                  className="erp-select flex-1 min-w-44"
                                  value={String(vincularSelecao[lanc.id] ?? lista[0].baixa_id)}
                                  onChange={(e) =>
                                    setVincularSelecao((atual) => ({
                                      ...atual,
                                      [lanc.id]: Number(e.target.value),
                                    }))
                                  }
                                >
                                  {lista.map((s) => (
                                    <option key={s.baixa_id} value={String(s.baixa_id)}>
                                      {s.pontuacao_label} · {formatData(s.baixa_data)} ·{' '}
                                      {s.baixa_tipo_movimento_label} · {formatMoneyBRL(s.baixa_valor)}
                                    </option>
                                  ))}
                                </select>
                                <button
                                  type="button"
                                  disabled={ocupada}
                                  onClick={() => vincular(lanc)}
                                  className="erp-btn-primary erp-btn-sm"
                                >
                                  Vincular
                                </button>
                              </div>
                            ) : (
                              <div className="text-xs text-muted-foreground">
                                Nenhuma baixa correspondente (valor/data/sentido).
                              </div>
                            )}
                            {lista.length > 0 && lista[0] ? (
                              <div className="text-xs text-muted-foreground">
                                <span className={`font-medium px-1.5 py-0.5 rounded-full ${PONTUACAO_BADGE[lista[0].pontuacao] ?? ''}`}>
                                  {lista[0].pontuacao_label}
                                </span>{' '}
                                <SugestaoTexto sugestao={lista[0]} />
                              </div>
                            ) : null}
                            <div className="flex gap-2">
                              <button
                                type="button"
                                disabled={ocupada}
                                onClick={() => abrirAcao(lanc.id, 'ignorar')}
                                className="erp-btn-outline erp-btn-sm"
                              >
                                Ignorar
                              </button>
                              <button
                                type="button"
                                disabled={ocupada}
                                onClick={() => abrirAcao(lanc.id, 'ponte')}
                                className="erp-btn-outline erp-btn-sm"
                              >
                                Ponte
                              </button>
                            </div>
                            {acaoAberta?.lancamentoId === lanc.id && acaoAberta.tipo === 'ignorar' ? (
                              <div className="space-y-2 border border-border rounded-md p-3">
                                <label htmlFor={`ignorar-${lanc.id}`} className="erp-label">
                                  Motivo (obrigatório)
                                </label>
                                <input
                                  id={`ignorar-${lanc.id}`}
                                  className="erp-input w-full"
                                  value={motivoIgnorar}
                                  onChange={(e) => setMotivoIgnorar(e.target.value)}
                                  placeholder="Ex.: tarifa já lançada manualmente"
                                />
                                <div className="flex gap-2">
                                  <button
                                    type="button"
                                    disabled={ocupada}
                                    onClick={() => ignorar(lanc)}
                                    className="erp-btn-primary erp-btn-sm"
                                  >
                                    Confirmar ignorar
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => setAcaoAberta(null)}
                                    className="erp-btn-outline erp-btn-sm"
                                  >
                                    Cancelar
                                  </button>
                                </div>
                              </div>
                            ) : null}
                            {acaoAberta?.lancamentoId === lanc.id && acaoAberta.tipo === 'ponte' ? (
                              <div className="space-y-2 border border-border rounded-md p-3">
                                <div>
                                  <label htmlFor={`ponte-tipo-${lanc.id}`} className="erp-label">
                                    Tipo de ponte
                                  </label>
                                  <select
                                    id={`ponte-tipo-${lanc.id}`}
                                    className="erp-select mt-1 w-full"
                                    value={ponteTipo}
                                    onChange={(e) =>
                                      setPonteTipo(e.target.value as 'PONTE_TRANSITO' | 'PONTE_AJUSTE')
                                    }
                                  >
                                    <option value="PONTE_TRANSITO">Valor em trânsito</option>
                                    <option value="PONTE_AJUSTE">Ajuste</option>
                                  </select>
                                </div>
                                <div>
                                  <label htmlFor={`ponte-motivo-${lanc.id}`} className="erp-label">
                                    Motivo (obrigatório)
                                  </label>
                                  <input
                                    id={`ponte-motivo-${lanc.id}`}
                                    className="erp-input mt-1 w-full"
                                    value={ponteMotivo}
                                    onChange={(e) => setPonteMotivo(e.target.value)}
                                    placeholder="Ex.: depósito em trânsito para o fornecedor"
                                  />
                                </div>
                                <div className="grid grid-cols-2 gap-2">
                                  <div>
                                    <label htmlFor={`ponte-cat-${lanc.id}`} className="erp-label">
                                      Categoria
                                    </label>
                                    <select
                                      id={`ponte-cat-${lanc.id}`}
                                      className="erp-select mt-1 w-full"
                                      value={ponteCategoria}
                                      onChange={(e) => setPonteCategoria(e.target.value)}
                                    >
                                      <option value="">Sem categoria</option>
                                      {categorias.map((c) => (
                                        <option key={c.id} value={String(c.id)}>
                                          {c.nome}
                                        </option>
                                      ))}
                                    </select>
                                  </div>
                                  <div>
                                    <label htmlFor={`ponte-cc-${lanc.id}`} className="erp-label">
                                      Centro de custo
                                    </label>
                                    <select
                                      id={`ponte-cc-${lanc.id}`}
                                      className="erp-select mt-1 w-full"
                                      value={ponteCentro}
                                      onChange={(e) => setPonteCentro(e.target.value)}
                                    >
                                      <option value="">Sem centro</option>
                                      {centros.map((c) => (
                                        <option key={c.id} value={String(c.id)}>
                                          {c.nome}
                                        </option>
                                      ))}
                                    </select>
                                  </div>
                                </div>
                                <div>
                                  <label htmlFor={`ponte-obs-${lanc.id}`} className="erp-label">
                                    Observações
                                  </label>
                                  <input
                                    id={`ponte-obs-${lanc.id}`}
                                    className="erp-input mt-1 w-full"
                                    value={ponteObs}
                                    onChange={(e) => setPonteObs(e.target.value)}
                                  />
                                </div>
                                <div className="flex gap-2">
                                  <button
                                    type="button"
                                    disabled={ocupada}
                                    onClick={() => criarPonte(lanc)}
                                    className="erp-btn-primary erp-btn-sm"
                                  >
                                    Criar ponte
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => setAcaoAberta(null)}
                                    className="erp-btn-outline erp-btn-sm"
                                  >
                                    Cancelar
                                  </button>
                                </div>
                              </div>
                            ) : null}
                          </div>
                        ) : (
                          <button
                            type="button"
                            disabled={ocupada}
                            onClick={() => desvincular(lanc)}
                            className="erp-btn-outline erp-btn-sm"
                          >
                            Reabrir
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      ) : null}
    </div>
  );
}
