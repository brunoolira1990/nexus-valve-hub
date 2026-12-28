import { useState } from 'react';
import {
  AlertTriangle,
  Calculator,
  CheckCircle2,
  ExternalLink,
  GitCompare,
  History,
  Plus,
  SearchCheck,
  Trash2,
} from 'lucide-react';
import {
  reforma2027Service,
  type ItemDualTaxResultado,
  type SimulacaoDualTaxItemInput,
  type SimulacaoDualTaxRequest,
  type SimulacaoDualTaxResponse,
} from '@/services/api/reforma2027';

const UFS = [
  'AC', 'AL', 'AM', 'AP', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MG', 'MS', 'MT',
  'PA', 'PB', 'PE', 'PI', 'PR', 'RJ', 'RN', 'RO', 'RR', 'RS', 'SC', 'SE', 'SP', 'TO',
];

const REGIMES = [
  { value: 'lucro_real', label: 'Lucro Real' },
  { value: 'lucro_presumido', label: 'Lucro Presumido' },
  { value: 'simples_nacional', label: 'Simples Nacional' },
  { value: 'nao_contribuinte', label: 'Não Contribuinte / Consumidor Final' },
];

const ANOS_PRESET = [2026, 2027, 2029, 2033];

function fmtMoeda(val: string | number | null | undefined): string {
  const n = Number(val ?? 0);
  if (!Number.isFinite(n)) return 'R$ 0,00';
  return n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

function fmtPct(val: string | number | null | undefined): string {
  const n = Number(val ?? 0);
  if (!Number.isFinite(n)) return '0,00%';
  return `${n.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 4 })}%`;
}

function formatarVigencia(inicio?: string | null, fim?: string | null): string {
  if (!inicio && !fim) return 'Base (sem data)';
  return `${inicio || '∞'} → ${fim || 'aberto'}`;
}

type ItemForm = {
  referencia: string;
  ncm: string;
  quantidade: string;
  valor_produtos: string;
  valor_frete: string;
  valor_desconto: string;
};

export interface SimuladorDualTaxPrefill {
  direcao?: 'SAIDA' | 'ENTRADA';
  data_operacao?: string;
  uf_origem?: string;
  uf_destino?: string;
  ncm?: string;
}

export interface SimuladorAuditoriaAlvo {
  modelName: string;
  objectId: number;
  titulo: string;
}

export interface SimuladorDualTaxPanelProps {
  initialPrefill?: SimuladorDualTaxPrefill;
  onAbrirRegraSaida?: (regraId: number) => void;
  onAbrirCockpit?: (secao?: 'calendario' | 'catalogos' | 'aliquotas' | 'regras') => void;
  onAbrirAuditoria?: (alvo: SimuladorAuditoriaAlvo) => void;
}

export function SimuladorDualTaxPanel({
  initialPrefill,
  onAbrirRegraSaida,
  onAbrirCockpit,
  onAbrirAuditoria,
}: SimuladorDualTaxPanelProps = {}) {
  const [modo, setModo] = useState<'DATA_UNICA' | 'COMPARATIVO_MULTI_ANO'>('COMPARATIVO_MULTI_ANO');
  const [dataOperacao, setDataOperacao] = useState(initialPrefill?.data_operacao || '2027-06-15');
  const [anosSelecionados, setAnosSelecionados] = useState<number[]>([2026, 2027, 2029, 2033]);
  const [direcao, setDirecao] = useState<'SAIDA' | 'ENTRADA'>(initialPrefill?.direcao || 'SAIDA');
  const [regimeEmitente, setRegimeEmitente] = useState('lucro_real');
  const [regimeDestinatario, setRegimeDestinatario] = useState('lucro_real');
  const [ufOrigem, setUfOrigem] = useState(initialPrefill?.uf_origem || 'SP');
  const [ufDestino, setUfDestino] = useState(initialPrefill?.uf_destino || 'MG');
  const [municipioIbge, setMunicipioIbge] = useState('3106200');
  const [destContribuinte, setDestContribuinte] = useState('CONTRIBUINTE');
  const [consumidorFinal, setConsumidorFinal] = useState(false);
  const [tipoOperacao, setTipoOperacao] = useState('VENDA');
  const [cfopOrigem, setCfopOrigem] = useState('');
  const [itens, setItens] = useState<ItemForm[]>([
    {
      referencia: 'ITEM-1',
      ncm: initialPrefill?.ncm || '84818099',
      quantidade: '1',
      valor_produtos: '1000.00',
      valor_frete: '0.00',
      valor_desconto: '0.00',
    },
  ]);

  const [simulando, setSimulando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [resultado, setResultado] = useState<SimulacaoDualTaxResponse | null>(null);
  const [dataAtivaIdx, setDataAtivaIdx] = useState(0);
  const [mostrarDescartadas, setMostrarDescartadas] = useState(true);

  const toggleAno = (ano: number) => {
    setAnosSelecionados((prev) => {
      if (prev.includes(ano)) {
        return prev.length > 1 ? prev.filter((a) => a !== ano) : prev;
      }
      return [...prev, ano].sort((a, b) => a - b);
    });
  };

  const atualizarItem = (idx: number, campo: keyof ItemForm, valor: string) => {
    setItens((prev) => prev.map((it, i) => (i === idx ? { ...it, [campo]: valor } : it)));
  };

  const adicionarItem = () => {
    setItens((prev) => [
      ...prev,
      {
        referencia: `ITEM-${prev.length + 1}`,
        ncm: '',
        quantidade: '1',
        valor_produtos: '1000.00',
        valor_frete: '0.00',
        valor_desconto: '0.00',
      },
    ]);
  };

  const removerItem = (idx: number) => {
    setItens((prev) => (prev.length > 1 ? prev.filter((_, i) => i !== idx) : prev));
  };

  const executarSimulacao = async () => {
    setSimulando(true);
    setErro(null);
    try {
      const itensPayload: SimulacaoDualTaxItemInput[] = itens.map((it) => ({
        referencia: it.referencia.trim() || undefined,
        ncm: it.ncm.replace(/\D/g, ''),
        quantidade: it.quantidade || '1',
        valor_produtos: it.valor_produtos || '0',
        valor_frete: it.valor_frete || '0',
        valor_desconto: it.valor_desconto || '0',
      }));

      const payload: SimulacaoDualTaxRequest = {
        data_operacao: dataOperacao,
        direcao,
        regime_emitente: regimeEmitente,
        regime_destinatario: regimeDestinatario,
        uf_origem: ufOrigem,
        uf_destino: ufDestino,
        municipio_destino_ibge: municipioIbge.replace(/\D/g, ''),
        destinatario_contribuinte: destContribuinte,
        consumidor_final: consumidorFinal,
        tipo_operacao: tipoOperacao,
        cfop_origem: direcao === 'ENTRADA' ? cfopOrigem.trim() : '',
        itens: itensPayload,
      };
      if (modo === 'COMPARATIVO_MULTI_ANO') {
        payload.anos_comparacao = anosSelecionados;
      }

      const data = await reforma2027Service.simular(payload);
      setResultado(data);
      setDataAtivaIdx(0);
    } catch (e: unknown) {
      const detail =
        (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Falha ao executar simulação da reforma. Verifique os parâmetros informados.';
      setErro(typeof detail === 'string' ? detail : 'Falha ao executar simulação da reforma. Verifique os parâmetros informados.');
    } finally {
      setSimulando(false);
    }
  };

  const resultadoAtivo = resultado?.resultados_por_data?.[dataAtivaIdx] ?? null;

  return (
    <div className="space-y-5" data-testid="simulador-dual-tax-panel">
      {/* Cabeçalho e formulário de entrada */}
      <div className="rounded-lg border border-border bg-card p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
          <div className="flex items-center gap-2">
            <Calculator className="h-4 w-4 text-primary" />
            <div>
              <h2 className="text-sm font-semibold">Simulador da reforma tributária ano a ano</h2>
              <p className="text-xs text-muted-foreground">
                Executa 100% em modo read-only sobre as vigências, catálogos e calendário cadastrados no banco.
              </p>
            </div>
          </div>
          <div className="inline-flex rounded-md border border-border bg-muted/40 p-0.5 text-xs">
            <button
              type="button"
              className={`rounded px-3 py-1 font-medium ${
                modo === 'COMPARATIVO_MULTI_ANO' ? 'bg-background text-primary shadow-sm' : 'text-muted-foreground'
              }`}
              onClick={() => setModo('COMPARATIVO_MULTI_ANO')}
            >
              Comparativo Multi-Ano
            </button>
            <button
              type="button"
              className={`rounded px-3 py-1 font-medium ${
                modo === 'DATA_UNICA' ? 'bg-background text-primary shadow-sm' : 'text-muted-foreground'
              }`}
              onClick={() => setModo('DATA_UNICA')}
            >
              Data Única
            </button>
          </div>
        </div>

        {/* Parâmetros de data / anos */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <div>
            <label className="erp-label" htmlFor="sim-data-operacao">
              Data base da operação
            </label>
            <input
              id="sim-data-operacao"
              type="date"
              className="erp-input mt-1 w-full"
              value={dataOperacao}
              onChange={(e) => setDataOperacao(e.target.value)}
            />
          </div>

          {modo === 'COMPARATIVO_MULTI_ANO' ? (
            <div className="md:col-span-3">
              <span className="erp-label block">Anos de comparação (calendário vigente)</span>
              <div className="mt-1.5 flex flex-wrap gap-2">
                {ANOS_PRESET.map((ano) => {
                  const ativo = anosSelecionados.includes(ano);
                  return (
                    <button
                      key={ano}
                      type="button"
                      data-testid={`chip-ano-${ano}`}
                      onClick={() => toggleAno(ano)}
                      className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                        ativo
                          ? 'border-primary bg-primary/10 text-primary'
                          : 'border-border bg-background text-muted-foreground hover:text-foreground'
                      }`}
                    >
                      {ano}
                    </button>
                  );
                })}
              </div>
            </div>
          ) : null}
        </div>

        {/* Parâmetros operacionais */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div>
            <label className="erp-label" htmlFor="sim-direcao">
              Direção
            </label>
            <select
              id="sim-direcao"
              className="erp-select mt-1 w-full"
              value={direcao}
              onChange={(e) => setDirecao(e.target.value as 'SAIDA' | 'ENTRADA')}
            >
              <option value="SAIDA">Saída</option>
              <option value="ENTRADA">Entrada</option>
            </select>
          </div>

          <div>
            <label className="erp-label" htmlFor="sim-regime-emitente">
              Regime Emitente
            </label>
            <select
              id="sim-regime-emitente"
              className="erp-select mt-1 w-full"
              value={regimeEmitente}
              onChange={(e) => setRegimeEmitente(e.target.value)}
            >
              {REGIMES.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="erp-label" htmlFor="sim-regime-dest">
              Regime Destinatário
            </label>
            <select
              id="sim-regime-dest"
              className="erp-select mt-1 w-full"
              value={regimeDestinatario}
              onChange={(e) => setRegimeDestinatario(e.target.value)}
            >
              {REGIMES.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="erp-label" htmlFor="sim-tipo-operacao">
              Tipo Operação
            </label>
            <input
              id="sim-tipo-operacao"
              type="text"
              className="erp-input mt-1 w-full"
              value={tipoOperacao}
              onChange={(e) => setTipoOperacao(e.target.value.toUpperCase())}
              placeholder="VENDA / COMPRA / DEVOLUCAO"
            />
          </div>

          <div>
            <label className="erp-label" htmlFor="sim-uf-origem">
              UF Origem
            </label>
            <select
              id="sim-uf-origem"
              className="erp-select mt-1 w-full"
              value={ufOrigem}
              onChange={(e) => setUfOrigem(e.target.value)}
            >
              {UFS.map((uf) => (
                <option key={uf} value={uf}>
                  {uf}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="erp-label" htmlFor="sim-uf-destino">
              UF Destino
            </label>
            <select
              id="sim-uf-destino"
              className="erp-select mt-1 w-full"
              value={ufDestino}
              onChange={(e) => setUfDestino(e.target.value)}
            >
              {UFS.map((uf) => (
                <option key={uf} value={uf}>
                  {uf}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="erp-label" htmlFor="sim-municipio-ibge">
              Município Destino (IBGE 7 díg.)
            </label>
            <input
              id="sim-municipio-ibge"
              type="text"
              maxLength={7}
              className="erp-input mt-1 w-full font-mono"
              value={municipioIbge}
              onChange={(e) => setMunicipioIbge(e.target.value.replace(/\D/g, ''))}
              placeholder="3106200"
            />
          </div>

          <div>
            <label className="erp-label" htmlFor="sim-dest-contrib">
              Perfil Destinatário
            </label>
            <select
              id="sim-dest-contrib"
              className="erp-select mt-1 w-full"
              value={destContribuinte}
              onChange={(e) => setDestContribuinte(e.target.value)}
            >
              <option value="CONTRIBUINTE">Contribuinte ICMS</option>
              <option value="NAO_CONTRIBUINTE">Não Contribuinte</option>
              <option value="ISENTO">Isento</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs">
          <label className="inline-flex items-center gap-2">
            <input
              type="checkbox"
              checked={consumidorFinal}
              onChange={(e) => setConsumidorFinal(e.target.checked)}
            />
            Consumidor final
          </label>
          {direcao === 'ENTRADA' ? (
            <div className="flex items-center gap-2">
              <label className="erp-label" htmlFor="sim-cfop-origem">
                CFOP Origem NF:
              </label>
              <input
                id="sim-cfop-origem"
                type="text"
                maxLength={4}
                className="erp-input w-24 font-mono"
                value={cfopOrigem}
                onChange={(e) => setCfopOrigem(e.target.value.replace(/\D/g, ''))}
                placeholder="5102"
              />
            </div>
          ) : null}
        </div>

        {/* Itens da simulação */}
        <div className="space-y-2 border-t border-border pt-3">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Itens da Operação
            </h3>
            <button type="button" className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1" onClick={adicionarItem}>
              <Plus className="h-3.5 w-3.5" />
              Adicionar item
            </button>
          </div>
          <div className="space-y-2">
            {itens.map((it, idx) => (
              <div
                key={idx}
                className="grid grid-cols-2 md:grid-cols-7 gap-2 rounded-md border border-border/70 bg-muted/20 p-2 items-end"
              >
                <div>
                  <label className="text-[11px] text-muted-foreground">Referência</label>
                  <input
                    type="text"
                    className="erp-input mt-0.5 w-full text-xs"
                    value={it.referencia}
                    onChange={(e) => atualizarItem(idx, 'referencia', e.target.value)}
                  />
                </div>
                <div>
                  <label className="text-[11px] text-muted-foreground">NCM (8 díg.)</label>
                  <input
                    type="text"
                    className="erp-input mt-0.5 w-full text-xs font-mono"
                    value={it.ncm}
                    onChange={(e) => atualizarItem(idx, 'ncm', e.target.value)}
                  />
                </div>
                <div>
                  <label className="text-[11px] text-muted-foreground">Qtd.</label>
                  <input
                    type="number"
                    step="0.01"
                    className="erp-input mt-0.5 w-full text-xs"
                    value={it.quantidade}
                    onChange={(e) => atualizarItem(idx, 'quantidade', e.target.value)}
                  />
                </div>
                <div>
                  <label className="text-[11px] text-muted-foreground">Valor Produtos (R$)</label>
                  <input
                    type="number"
                    step="0.01"
                    className="erp-input mt-0.5 w-full text-xs"
                    value={it.valor_produtos}
                    onChange={(e) => atualizarItem(idx, 'valor_produtos', e.target.value)}
                  />
                </div>
                <div>
                  <label className="text-[11px] text-muted-foreground">Frete (R$)</label>
                  <input
                    type="number"
                    step="0.01"
                    className="erp-input mt-0.5 w-full text-xs"
                    value={it.valor_frete}
                    onChange={(e) => atualizarItem(idx, 'valor_frete', e.target.value)}
                  />
                </div>
                <div>
                  <label className="text-[11px] text-muted-foreground">Desconto (R$)</label>
                  <input
                    type="number"
                    step="0.01"
                    className="erp-input mt-0.5 w-full text-xs"
                    value={it.valor_desconto}
                    onChange={(e) => atualizarItem(idx, 'valor_desconto', e.target.value)}
                  />
                </div>
                <div className="flex justify-end">
                  <button
                    type="button"
                    className="erp-btn-outline erp-btn-sm text-destructive"
                    onClick={() => removerItem(idx)}
                    disabled={itens.length <= 1}
                    aria-label={`Remover item ${idx + 1}`}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
          <div className="text-xs text-muted-foreground">
            Nenhuma alíquota ou fator é fixo no frontend; o cálculo usa exclusivamente as tabelas versionadas do ERP.
          </div>
          <button
            type="button"
            data-testid="btn-executar-simulacao"
            className="erp-btn-primary inline-flex items-center gap-2"
            disabled={simulando}
            onClick={executarSimulacao}
          >
            <GitCompare className="h-4 w-4" />
            {simulando ? 'Simulando...' : 'Simular operação'}
          </button>
        </div>

        {erro ? (
          <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-xs text-destructive">
            {erro}
          </div>
        ) : null}
      </div>

      {/* Resultado comparativo multi-ano */}
      {resultado ? (
        <div className="space-y-4" data-testid="resultado-simulacao-dual-tax">
          <div className="rounded-lg border border-border bg-card p-4 space-y-3">
            <h3 className="text-sm font-semibold">
              {resultado.modo === 'COMPARATIVO_MULTI_ANO'
                ? 'Comparativo Multi-Ano de Carga Tributária'
                : 'Resumo da Simulação na Data Selecionada'}
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="border-b border-border text-left text-muted-foreground">
                    <th className="py-2 pr-3">Data / Ano</th>
                    <th className="py-2 pr-3">Fase do Calendário</th>
                    <th className="py-2 pr-3 text-right">Tributos Atuais</th>
                    <th className="py-2 pr-3 text-right">Reforma Efetiva</th>
                    <th className="py-2 pr-3 text-right">Compensável</th>
                    <th className="py-2 pr-3 text-right">Carga Efetiva</th>
                    <th className="py-2 pr-3 text-right">% Carga</th>
                    <th className="py-2 pr-3 text-right">Delta vs Base</th>
                    <th className="py-2 text-right">Créd. Destinatário</th>
                  </tr>
                </thead>
                <tbody>
                  {resultado.comparativo_resumo.map((row, idx) => {
                    const selecionada = idx === dataAtivaIdx;
                    const deltaNum = Number(row.delta_carga_vs_primeira_data);
                    return (
                      <tr
                        key={row.data_operacao}
                        onClick={() => setDataAtivaIdx(idx)}
                        className={`border-b border-border/60 cursor-pointer transition-colors ${
                          selecionada ? 'bg-primary/5 font-medium' : 'hover:bg-muted/30'
                        }`}
                        data-testid={`comparativo-row-${row.ano}`}
                      >
                        <td className="py-2 pr-3 font-mono">
                          {row.data_operacao}{' '}
                          {selecionada ? (
                            <span className="ml-1 rounded bg-primary/15 px-1.5 py-0.5 text-[10px] text-primary">
                              detalhe
                            </span>
                          ) : null}
                        </td>
                        <td className="py-2 pr-3">{row.calendario_fase || 'Sem calendário'}</td>
                        <td className="py-2 pr-3 text-right font-mono">{fmtMoeda(row.total_tributos_atuais)}</td>
                        <td className="py-2 pr-3 text-right font-mono">
                          {fmtMoeda(row.total_tributos_reforma_efetivo)}
                        </td>
                        <td className="py-2 pr-3 text-right font-mono text-muted-foreground">
                          {fmtMoeda(row.total_reforma_compensavel)}
                        </td>
                        <td className="py-2 pr-3 text-right font-mono font-semibold">
                          {fmtMoeda(row.carga_tributaria_efetiva)}
                        </td>
                        <td className="py-2 pr-3 text-right font-mono">{fmtPct(row.carga_percentual)}</td>
                        <td
                          className={`py-2 pr-3 text-right font-mono ${
                            deltaNum > 0
                              ? 'text-destructive-soft-foreground '
                              : deltaNum < 0
                                ? 'text-success-soft-foreground '
                                : 'text-muted-foreground'
                          }`}
                        >
                          {deltaNum > 0 ? '+' : ''}
                          {fmtMoeda(row.delta_carga_vs_primeira_data)}
                        </td>
                        <td className="py-2 text-right font-mono">
                          {fmtMoeda(row.total_credito_destinatario_estimado)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Detalhe da data selecionada: Trace + Memória de Cálculo */}
          {resultadoAtivo ? (
            <div className="space-y-4">
              {resultadoAtivo.alertas.length > 0 ? (
                <div className="rounded-md border border-warning/40 bg-warning-soft p-3 text-xs text-warning-soft-foreground space-y-1">
                  {resultadoAtivo.alertas.map((a, i) => (
                    <p key={i} className="flex items-start gap-2">
                      <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                      <span>{a}</span>
                    </p>
                  ))}
                </div>
              ) : null}

              {/* Trace Global */}
              <div className="rounded-lg border border-border bg-card p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold flex items-center gap-2">
                    <SearchCheck className="h-4 w-4 text-primary" />
                    Trace de Seleção — {resultadoAtivo.data_operacao}
                  </h3>
                  <label className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
                    <input
                      type="checkbox"
                      checked={mostrarDescartadas}
                      onChange={(e) => setMostrarDescartadas(e.target.checked)}
                    />
                    Exibir regras descartadas com motivo
                  </label>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                  <div className="rounded-md border border-border/70 p-3 space-y-1">
                    <div className="text-[11px] uppercase text-muted-foreground font-semibold">
                      Calendário de Transição
                    </div>
                    {resultadoAtivo.trace_global.calendario_transicao.vencedor ? (
                      <>
                        <div className="font-medium text-foreground">
                          {String(resultadoAtivo.trace_global.calendario_transicao.vencedor.nome ?? '—')}
                        </div>
                        <div className="text-muted-foreground">
                          Fase: {String(resultadoAtivo.trace_global.calendario_transicao.vencedor.fase ?? '—')}
                        </div>
                        <div className="font-mono text-[11px] text-muted-foreground">
                          {formatarVigencia(
                            resultadoAtivo.trace_global.calendario_transicao.vencedor.vigencia_inicio as string | null,
                            resultadoAtivo.trace_global.calendario_transicao.vencedor.vigencia_fim as string | null,
                          )}
                        </div>
                        {onAbrirAuditoria || onAbrirCockpit ? (
                          <div className="flex flex-wrap gap-1.5 pt-1.5">
                            {onAbrirAuditoria &&
                            typeof resultadoAtivo.trace_global.calendario_transicao.vencedor.id === 'number' ? (
                              <button
                                type="button"
                                className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1 text-[11px]"
                                data-testid="btn-auditoria-trace-calendario"
                                onClick={() =>
                                  onAbrirAuditoria({
                                    modelName: 'calendariotransicaoreforma',
                                    objectId: Number(
                                      resultadoAtivo.trace_global.calendario_transicao.vencedor?.id,
                                    ),
                                    titulo: String(
                                      resultadoAtivo.trace_global.calendario_transicao.vencedor?.nome ??
                                        'Calendário',
                                    ),
                                  })
                                }
                              >
                                <History className="h-3 w-3" />
                                Auditoria
                              </button>
                            ) : null}
                            {onAbrirCockpit ? (
                              <button
                                type="button"
                                className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1 text-[11px]"
                                data-testid="btn-cockpit-trace-calendario"
                                onClick={() => onAbrirCockpit('calendario')}
                              >
                                <ExternalLink className="h-3 w-3" />
                                Calendário
                              </button>
                            ) : null}
                          </div>
                        ) : null}
                      </>
                    ) : (
                      <div className="text-muted-foreground">Nenhum calendário vigente cadastrado.</div>
                    )}
                  </div>

                  <div className="rounded-md border border-border/70 p-3 space-y-1">
                    <div className="text-[11px] uppercase text-muted-foreground font-semibold">
                      Cenário Tradicional
                    </div>
                    {resultadoAtivo.trace_global.cenario_tradicional.vencedor ? (
                      <>
                        <div className="font-medium text-foreground">
                          {String(resultadoAtivo.trace_global.cenario_tradicional.vencedor.nome ?? '—')}
                        </div>
                        <div className="text-muted-foreground">
                          Regime: {String(resultadoAtivo.trace_global.cenario_tradicional.vencedor.regime_tributario || 'Qualquer')}
                        </div>
                        <div className="font-mono text-[11px] text-muted-foreground">
                          {formatarVigencia(
                            resultadoAtivo.trace_global.cenario_tradicional.vencedor.vigencia_inicio as string | null,
                            resultadoAtivo.trace_global.cenario_tradicional.vencedor.vigencia_fim as string | null,
                          )}
                        </div>
                      </>
                    ) : (
                      <div className="text-muted-foreground">Sem cenário tradicional (fallback legado se houver).</div>
                    )}
                  </div>

                  <div className="rounded-md border border-border/70 p-3 space-y-1">
                    <div className="text-[11px] uppercase text-muted-foreground font-semibold">
                      Alíquota ICMS UF Destino
                    </div>
                    {resultadoAtivo.trace_global.aliquota_icms_uf_destino ? (
                      <>
                        <div className="font-medium text-foreground">
                          {resultadoAtivo.trace_global.aliquota_icms_uf_destino.uf} · Interna{' '}
                          {fmtPct(resultadoAtivo.trace_global.aliquota_icms_uf_destino.aliquota_interna)} · Inter{' '}
                          {fmtPct(resultadoAtivo.trace_global.aliquota_icms_uf_destino.aliquota_interestadual)}
                        </div>
                        <div className="font-mono text-[11px] text-muted-foreground">
                          {formatarVigencia(
                            resultadoAtivo.trace_global.aliquota_icms_uf_destino.vigencia_inicio,
                            resultadoAtivo.trace_global.aliquota_icms_uf_destino.vigencia_fim,
                          )}
                        </div>
                      </>
                    ) : (
                      <div className="text-muted-foreground">Nenhuma linha vigente para UF destino.</div>
                    )}
                  </div>
                </div>
              </div>

              {/* Detalhe por item */}
              {resultadoAtivo.itens.map((itemRes: ItemDualTaxResultado) => {
                const vencTrad = itemRes.trace_decisao.regra_tradicional.vencedora;
                const vencRef = itemRes.trace_decisao.regra_reforma.vencedora;
                const descTrad = itemRes.trace_decisao.regra_tradicional.descartadas ?? [];
                const descRef = itemRes.trace_decisao.regra_reforma.descartadas ?? [];

                return (
                  <div
                    key={itemRes.indice}
                    className="rounded-lg border border-border bg-card p-4 space-y-4"
                    data-testid={`memoria-item-${itemRes.indice}`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-2">
                      <div>
                        <h4 className="text-sm font-semibold">
                          {itemRes.referencia} · NCM {itemRes.ncm || '—'} · Base Operação{' '}
                          {fmtMoeda(itemRes.base_operacao)}
                        </h4>
                        <p className="text-xs text-muted-foreground">
                          Origem Reforma: <span className="font-mono">{itemRes.origem_reforma}</span> · Carga
                          efetiva: <strong>{fmtMoeda(itemRes.totais_item.carga_tributaria_efetiva)}</strong> (
                          {fmtPct(itemRes.totais_item.carga_percentual)})
                        </p>
                      </div>
                    </div>

                    {/* Vencedoras + descartadas do item */}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                      <div className="rounded-md border border-border/70 p-3 space-y-1.5">
                        <div className="flex items-center gap-1.5 font-semibold text-foreground">
                          <CheckCircle2 className="h-3.5 w-3.5 text-success-soft-foreground" />
                          Regra Tradicional Vencedora
                        </div>
                        {vencTrad ? (
                          <div className="space-y-0.5 text-muted-foreground">
                            <p className="text-foreground font-medium">
                              {vencTrad.nome} ({vencTrad.origem})
                            </p>
                            <p className="font-mono text-[11px]">
                              Score {vencTrad.score ?? 0} · Prioridade {vencTrad.prioridade ?? 0} · Vigência:{' '}
                              {formatarVigencia(vencTrad.vigencia_inicio, vencTrad.vigencia_fim)}
                            </p>
                            {vencTrad.motivos_match?.length ? (
                              <p className="text-[11px]">Match: {vencTrad.motivos_match.join(', ')}</p>
                            ) : null}
                            {vencTrad.origem === 'CENARIO_SAIDA' &&
                            vencTrad.id &&
                            (onAbrirRegraSaida || onAbrirAuditoria) ? (
                              <div className="flex flex-wrap gap-1.5 pt-1.5">
                                {onAbrirRegraSaida ? (
                                  <button
                                    type="button"
                                    className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1 text-[11px]"
                                    data-testid={`btn-trace-abrir-regra-saida-${vencTrad.id}`}
                                    onClick={() => onAbrirRegraSaida(vencTrad.id)}
                                  >
                                    <ExternalLink className="h-3 w-3" />
                                    Abrir regra de saída
                                  </button>
                                ) : null}
                                {onAbrirAuditoria ? (
                                  <button
                                    type="button"
                                    className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1 text-[11px]"
                                    data-testid={`btn-trace-auditoria-regra-saida-${vencTrad.id}`}
                                    onClick={() =>
                                      onAbrirAuditoria({
                                        modelName: 'regrafiscalsaida',
                                        objectId: vencTrad.id,
                                        titulo: vencTrad.nome || `Regra Saída #${vencTrad.id}`,
                                      })
                                    }
                                  >
                                    <History className="h-3 w-3" />
                                    Auditoria
                                  </button>
                                ) : null}
                              </div>
                            ) : null}
                          </div>
                        ) : (
                          <p className="text-muted-foreground">Nenhuma regra tradicional aplicável.</p>
                        )}
                        {mostrarDescartadas && descTrad.length > 0 ? (
                          <div className="border-t border-border/50 pt-1.5 space-y-1">
                            <p className="text-[11px] font-medium text-muted-foreground">
                              Descartadas ({descTrad.length}):
                            </p>
                            <ul className="space-y-0.5 max-h-28 overflow-y-auto text-[11px]">
                              {descTrad.map((d, di) => (
                                <li key={`${d.id}-${di}`} className="text-muted-foreground">
                                  • {d.nome || `#${d.id}`} — <span className="font-mono text-warning-soft-foreground ">{d.motivo}</span>
                                </li>
                              ))}
                            </ul>
                          </div>
                        ) : null}
                      </div>

                      <div className="rounded-md border border-border/70 p-3 space-y-1.5">
                        <div className="flex items-center gap-1.5 font-semibold text-foreground">
                          <CheckCircle2 className="h-3.5 w-3.5 text-primary" />
                          Regra da Reforma Vencedora
                        </div>
                        {vencRef ? (
                          <div className="space-y-0.5 text-muted-foreground">
                            <p className="text-foreground font-medium">
                              {vencRef.nome} ({vencRef.origem})
                            </p>
                            <p className="font-mono text-[11px]">
                              CST {vencRef.cst || '—'} · cClassTrib {vencRef.classificacao_tributaria || '—'} ·
                              Vigência: {formatarVigencia(vencRef.vigencia_inicio, vencRef.vigencia_fim)}
                            </p>
                            {vencRef.fundamento_legal ? (
                              <p className="text-[11px]">Fundamento: {vencRef.fundamento_legal}</p>
                            ) : null}
                            {vencRef.origem === 'ESTRUTURADA' &&
                            vencRef.id &&
                            (onAbrirAuditoria || onAbrirCockpit) ? (
                              <div className="flex flex-wrap gap-1.5 pt-1.5">
                                {onAbrirAuditoria ? (
                                  <button
                                    type="button"
                                    className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1 text-[11px]"
                                    data-testid={`btn-trace-auditoria-reforma-${vencRef.id}`}
                                    onClick={() =>
                                      onAbrirAuditoria({
                                        modelName: 'regrareformatributaria',
                                        objectId: vencRef.id,
                                        titulo: vencRef.nome || `Regra Reforma #${vencRef.id}`,
                                      })
                                    }
                                  >
                                    <History className="h-3 w-3" />
                                    Auditoria
                                  </button>
                                ) : null}
                                {onAbrirCockpit ? (
                                  <button
                                    type="button"
                                    className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1 text-[11px]"
                                    data-testid={`btn-trace-cockpit-reforma-${vencRef.id}`}
                                    onClick={() => onAbrirCockpit('regras')}
                                  >
                                    <ExternalLink className="h-3 w-3" />
                                    Abrir no Reforma tributária 2027 em diante
                                  </button>
                                ) : null}
                              </div>
                            ) : null}
                          </div>
                        ) : (
                          <p className="text-muted-foreground">
                            Sem regra estruturada; aplicadas tabelas de alíquotas vigentes quando disponíveis.
                          </p>
                        )}
                        {mostrarDescartadas && descRef.length > 0 ? (
                          <div className="border-t border-border/50 pt-1.5 space-y-1">
                            <p className="text-[11px] font-medium text-muted-foreground">
                              Descartadas ({descRef.length}):
                            </p>
                            <ul className="space-y-0.5 max-h-28 overflow-y-auto text-[11px]">
                              {descRef.map((d, di) => (
                                <li key={`${d.id}-${di}`} className="text-muted-foreground">
                                  • {d.nome || `#${d.id}`} — <span className="font-mono text-warning-soft-foreground ">{d.motivo}</span>
                                </li>
                              ))}
                            </ul>
                          </div>
                        ) : null}
                      </div>
                    </div>

                    {/* Memória de cálculo estruturada por tributo */}
                    <div className="overflow-x-auto">
                      <table className="w-full text-xs border-collapse">
                        <thead>
                          <tr className="border-b border-border text-left text-muted-foreground">
                            <th className="py-2 pr-2">Tributo</th>
                            <th className="py-2 pr-2">Bloco</th>
                            <th className="py-2 pr-2">CST / cClass</th>
                            <th className="py-2 pr-2 text-right">Base Bruta</th>
                            <th className="py-2 pr-2 text-right">Deduções</th>
                            <th className="py-2 pr-2 text-right">Base Cálc.</th>
                            <th className="py-2 pr-2 text-right">Alíq. Nom.</th>
                            <th className="py-2 pr-2 text-right">Fator Trans.</th>
                            <th className="py-2 pr-2 text-right">Redução</th>
                            <th className="py-2 pr-2 text-right">Alíq. Efet.</th>
                            <th className="py-2 pr-2 text-right">Dif. / Créd. Pres.</th>
                            <th className="py-2 pr-2 text-right">Valor</th>
                            <th className="py-2">Referência / Status</th>
                          </tr>
                        </thead>
                        <tbody>
                          {itemRes.memoria_calculo.map((m) => (
                            <tr
                              key={m.tributo}
                              className={`border-b border-border/50 ${
                                m.aplicavel ? '' : 'text-muted-foreground/80'
                              }`}
                            >
                              <td className="py-1.5 pr-2 font-mono font-semibold">{m.tributo}</td>
                              <td className="py-1.5 pr-2">
                                <span
                                  className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                                    m.bloco === 'REFORMA'
                                      ? 'bg-primary/10 text-primary'
                                      : 'bg-muted text-muted-foreground'
                                  }`}
                                >
                                  {m.bloco}
                                </span>
                              </td>
                              <td className="py-1.5 pr-2 font-mono text-[11px]">
                                {m.cst || '—'}
                                {m.classificacao_tributaria ? ` / ${m.classificacao_tributaria}` : ''}
                              </td>
                              <td className="py-1.5 pr-2 text-right font-mono">{fmtMoeda(m.base_bruta)}</td>
                              <td
                                className="py-1.5 pr-2 text-right font-mono"
                                title={
                                  m.deducoes_exclusoes.length
                                    ? m.deducoes_exclusoes
                                        .map((d) => `${d.tributo_ou_item}: ${d.valor}`)
                                        .join(' | ')
                                    : undefined
                                }
                              >
                                {fmtMoeda(m.total_deducoes)}
                              </td>
                              <td className="py-1.5 pr-2 text-right font-mono">{fmtMoeda(m.base_calculo)}</td>
                              <td className="py-1.5 pr-2 text-right font-mono">{fmtPct(m.aliquota_nominal)}</td>
                              <td className="py-1.5 pr-2 text-right font-mono">
                                {fmtPct(m.fator_transicao_percentual)}
                              </td>
                              <td className="py-1.5 pr-2 text-right font-mono">{fmtPct(m.reducao_percentual)}</td>
                              <td className="py-1.5 pr-2 text-right font-mono">{fmtPct(m.aliquota_efetiva)}</td>
                              <td className="py-1.5 pr-2 text-right font-mono text-[11px]">
                                {Number(m.valor_diferido) > 0 || Number(m.valor_credito_presumido) > 0
                                  ? `${fmtMoeda(m.valor_diferido)} / ${fmtMoeda(m.valor_credito_presumido)}`
                                  : '—'}
                              </td>
                              <td className="py-1.5 pr-2 text-right font-mono font-semibold">
                                {fmtMoeda(m.valor_tributo)}
                              </td>
                              <td className="py-1.5 text-[11px] max-w-[220px]">
                                <div className="truncate" title={m.referencia_origem || m.motivo_nao_aplicacao}>
                                  {m.aplicavel
                                    ? m.referencia_origem || '—'
                                    : m.motivo_nao_aplicacao || 'Não aplicável'}
                                </div>
                                {m.compensavel_com_tributos_atuais ? (
                                  <span className="text-[10px] text-warning-soft-foreground ">
                                    Compensável com tributos atuais
                                  </span>
                                ) : null}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
