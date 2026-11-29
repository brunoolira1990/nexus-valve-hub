import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ClipboardList,
  FileText,
  Layers,
  Lock,
  ShieldCheck,
  ShoppingBag,
  Warehouse,
} from 'lucide-react';

import { FornecedorEntradaAcoes } from '@/components/fiscal/FornecedorEntradaAcoes';
import { NFeEntradaFinanceiroAcoes } from '@/components/fiscal/NFeEntradaFinanceiroAcoes';
import { PedidoCompraCombobox } from '@/components/fiscal/PedidoCompraCombobox';
import type { DivergenciaContexto } from '@/components/fiscal/ResolverDivergenciaModal';
import type { ResumoStatusDerivado } from '@/components/fiscal/StatusDerivadoBadge';
import { labelStatusConferenciaCabecalho } from '@/lib/conferenciaNfeLabels';
import { formatMoneyBRL } from '@/lib/numberFields';
import type {
  CandidatosPedidoConferencia,
  NFeEntradaConferencia,
  PedidoCompra,
} from '@/types';

type AgrupamentoResumo = {
  id?: number | string;
  status?: string;
  produto_interno_codigo?: string;
  quantidade_equivalente?: string | number;
  itens?: Array<{ item_nfe_conferencia_id?: number }>;
};

export type SidebarWidgetsProps = {
  nfId: number;
  dados: NFeEntradaConferencia;
  finalidadeLabel?: string;
  busy: boolean;
  estoqueJaAplicado: boolean;
  estoquePronto: boolean;
  motivoEstoque: string;
  estoquePendenciasDetalhamento?: number;
  resumoStatusDerivado?: ResumoStatusDerivado;
  temPendenciaFiscal: boolean;
  itensRevisados: number;
  totalAtivos: number;
  candidatosPedido: CandidatosPedidoConferencia | null;
  erroCandidatos: string;
  pedidoSelecionado?: PedidoCompra;
  autoPreselecionado: boolean;
  onChangeDataEntrada: (val: string | null) => void;
  onSelectPedido: (pedidoId: number | null) => void;
  onDesvincularPedido: () => void;
  onVincularFornecedor: (fornecedorId: number) => Promise<void>;
  onCadastrarFornecedor: (payload: Record<string, unknown>) => Promise<void>;
  onIrParaPendentes: () => void;
  onGerarFinanceiro: () => void;
  onResolverDivergencia?: (ctx: DivergenciaContexto) => void;
};

export function SidebarWidgets({
  nfId,
  dados,
  finalidadeLabel,
  busy,
  estoqueJaAplicado,
  estoquePronto,
  motivoEstoque,
  estoquePendenciasDetalhamento = 0,
  resumoStatusDerivado,
  temPendenciaFiscal,
  itensRevisados,
  totalAtivos,
  candidatosPedido,
  erroCandidatos,
  pedidoSelecionado,
  autoPreselecionado,
  onChangeDataEntrada,
  onSelectPedido,
  onDesvincularPedido,
  onVincularFornecedor,
  onCadastrarFornecedor,
  onIrParaPendentes,
  onGerarFinanceiro,
  onResolverDivergencia,
}: SidebarWidgetsProps) {
  const temPedido = Boolean(dados.pedido_compra_id || dados.resumo_pedido?.pedido_selecionado);
  const agrupamentos = (dados.equivalencias?.agrupamentos ?? []) as AgrupamentoResumo[];
  const itensComEquiv = new Set<number>();
  for (const it of dados.itens ?? []) {
    if ((it.equivalencias?.length ?? 0) > 0) itensComEquiv.add(it.id);
  }
  for (const agr of agrupamentos) {
    for (const row of agr.itens ?? []) {
      if (row.item_nfe_conferencia_id !== undefined) itensComEquiv.add(row.item_nfe_conferencia_id);
    }
  }

  const linhasPedido = (dados.resumo_pedido?.resumo_quantitativo ?? []).map((row) => {
    const ped = Number(row.quantidade_pedido || 0);
    const rec = Number(row.quantidade_nf_vinculada || 0);
    const diff = ped > 0 ? ((rec - ped) / ped) * 100 : null;
    return {
      key: `ped-${row.item_pedido_id}`,
      sku: row.produto_codigo || '—',
      pediu: ped,
      recebeu: rec,
      diffPct: diff,
      status: row.status_quantitativo,
    };
  });

  const rf = dados.resumo_fiscal;

  return (
    <div className="flex flex-col gap-4 text-xs" data-testid="sidebar-widgets">
      {/* Widget 1: Documento */}
      <section
        id="zona-recepcao"
        data-testid="sidebar-widget-documento"
        className="rounded-lg bg-muted/30 border border-border/70 p-3 space-y-2.5"
      >
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 font-semibold uppercase tracking-wide text-[11px] text-foreground">
            <FileText className="h-3.5 w-3.5 text-primary" />
            Documento
          </span>
          <span className="erp-badge-info text-[10px]">
            {labelStatusConferenciaCabecalho(dados.status)}
          </span>
        </div>

        <dl className="space-y-1.5 text-[11px]">
          <div>
            <dt className="text-[10px] text-muted-foreground">Fornecedor</dt>
            <dd className="font-medium text-foreground break-words">{dados.fornecedor_nome || '—'}</dd>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <dt className="text-[10px] text-muted-foreground">CNPJ</dt>
              <dd className="font-mono text-[10px]">{dados.fornecedor_cnpj || '—'}</dd>
            </div>
            <div>
              <dt className="text-[10px] text-muted-foreground">NF-e</dt>
              <dd className="font-mono">
                {dados.numero}/{dados.serie}
              </dd>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <dt className="text-[10px] text-muted-foreground">Emissão</dt>
              <dd className="font-mono">{dados.data_emissao?.slice(0, 10) || '—'}</dd>
            </div>
            <div>
              <dt className="text-[10px] text-muted-foreground">Valor total</dt>
              <dd className="font-mono font-semibold">{formatMoneyBRL(dados.valor_total || 0)}</dd>
            </div>
          </div>
          {finalidadeLabel ? (
            <div>
              <dt className="text-[10px] text-muted-foreground">Finalidade</dt>
              <dd className="text-foreground">{finalidadeLabel}</dd>
            </div>
          ) : null}
        </dl>

        <div className="pt-1 border-t border-border/50">
          <label className="block text-[10px] text-muted-foreground mb-1">
            Data de entrada *
          </label>
          <input
            type="date"
            aria-label="Data de entrada"
            className="erp-input h-8 w-full text-xs"
            value={dados.data_entrada?.slice(0, 10) || ''}
            disabled={estoqueJaAplicado}
            onChange={(e) => onChangeDataEntrada(e.target.value || null)}
          />
        </div>

        <div id="conferencia-fornecedor-acoes" className="pt-1 border-t border-border/50">
          <FornecedorEntradaAcoes
            status={dados.fornecedor}
            busy={busy}
            onVincular={onVincularFornecedor}
            onCadastrar={onCadastrarFornecedor}
          />
        </div>
      </section>

      {/* Widget 2: Pedido (Spec B Combobox + Tabela Densa) */}
      <section
        data-testid="sidebar-widget-pedido"
        className="rounded-lg bg-muted/30 border border-border/70 p-3 space-y-2.5"
      >
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 font-semibold uppercase tracking-wide text-[11px] text-foreground">
            <ShoppingBag className="h-3.5 w-3.5 text-primary" />
            Pedido de Compra
          </span>
          {itensComEquiv.size > 0 || agrupamentos.length > 0 ? (
            <span className="inline-flex items-center gap-1 rounded bg-indigo-100 px-1.5 py-0.5 text-[9px] font-semibold text-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-200">
              <Layers className="h-2.5 w-2.5" />
              Equiv.
            </span>
          ) : null}
        </div>

        <PedidoCompraCombobox
          candidatos={candidatosPedido}
          erroCandidatos={erroCandidatos}
          pedidoCompraId={dados.pedido_compra_id ?? null}
          pedidoCompraNumero={dados.pedido_compra_numero || pedidoSelecionado?.numero || ''}
          autoPreselecionado={autoPreselecionado}
          onSelect={onSelectPedido}
          onDesvincular={onDesvincularPedido}
        />

        {!temPedido ? (
          <div
            data-testid="sidebar-pedido-vazio"
            className="rounded border border-dashed border-border/80 bg-background/60 px-2.5 py-3 text-center text-[11px] text-muted-foreground"
          >
            Compra avulsa / Sem pedido associado
          </div>
        ) : !dados.resumo_pedido ? (
          <p className="text-[10px] text-muted-foreground">
            Salve para atualizar a comparação com o pedido.
          </p>
        ) : (
          <div className="overflow-x-auto max-h-44 overflow-y-auto rounded border border-border/60 bg-background/80">
            <table className="w-full border-collapse text-[10px]">
              <thead className="sticky top-0 bg-muted/95 text-muted-foreground border-b border-border">
                <tr>
                  <th className="py-1 px-1.5 text-left font-semibold">SKU</th>
                  <th className="py-1 px-1 text-right font-semibold">Ped.</th>
                  <th className="py-1 px-1 text-right font-semibold">Rec.</th>
                  <th className="py-1 px-1 text-right font-semibold">Dif%</th>
                  <th className="py-1 px-1.5 text-right font-semibold">Ação</th>
                </tr>
              </thead>
              <tbody>
                {linhasPedido.map((row) => {
                  const temDivergenciaLinha =
                    (row.diffPct !== null && Math.abs(row.diffPct) >= 0.01) ||
                    (row.status && row.status !== 'completo');
                  return (
                    <tr key={row.key} className="border-b border-border/40 last:border-b-0">
                      <td className="py-1 px-1.5 font-mono truncate max-w-[66px]" title={row.sku}>
                        {row.sku}
                      </td>
                      <td className="py-1 px-1 text-right font-mono tabular-nums">{row.pediu.toFixed(1)}</td>
                      <td className="py-1 px-1 text-right font-mono tabular-nums">{row.recebeu.toFixed(1)}</td>
                      <td
                        className={`py-1 px-1 text-right font-mono tabular-nums ${
                          row.diffPct === null
                            ? 'text-muted-foreground'
                            : Math.abs(row.diffPct) < 0.01
                              ? 'text-emerald-700 dark:text-emerald-300'
                              : row.diffPct > 0
                                ? 'text-destructive font-semibold'
                                : 'text-amber-700 dark:text-amber-300'
                        }`}
                      >
                        {row.diffPct !== null ? `${row.diffPct > 0 ? '+' : ''}${row.diffPct.toFixed(0)}%` : '—'}
                      </td>
                      <td className="py-1 px-1.5 text-right">
                        {temDivergenciaLinha && onResolverDivergencia && !estoqueJaAplicado ? (
                          <button
                            type="button"
                            data-testid={`btn-resolver-divergencia-sidebar-${row.key}`}
                            onClick={() =>
                              onResolverDivergencia({
                                chave: row.key,
                                titulo: `Pedido vs NF · ${row.sku}`,
                                descricao: `Quantidade pedida ${row.pediu.toFixed(3)} vs recebida ${row.recebeu.toFixed(3)}${
                                  row.diffPct !== null ? ` (${row.diffPct > 0 ? '+' : ''}${row.diffPct.toFixed(1)}%)` : ''
                                }.`,
                              })
                            }
                            className="rounded border border-amber-400 bg-amber-50 px-1.5 py-0.5 text-[9px] font-medium text-amber-900 hover:bg-amber-100 dark:border-amber-700 dark:bg-amber-950/50 dark:text-amber-200"
                          >
                            Resolver
                          </button>
                        ) : (
                          <span className="text-muted-foreground">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Widget 3: Situação Fiscal */}
      <section
        data-testid="sidebar-widget-fiscal"
        className="rounded-lg bg-muted/30 border border-border/70 p-3 space-y-2.5"
      >
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 font-semibold uppercase tracking-wide text-[11px] text-foreground">
            <ShieldCheck className="h-3.5 w-3.5 text-primary" />
            Situação Fiscal
          </span>
          <span className="font-mono text-[10px] text-muted-foreground">
            {itensRevisados}/{totalAtivos} rev.
          </span>
        </div>

        <div className="grid grid-cols-2 gap-1.5 text-[10px]">
          <div className="rounded bg-emerald-50/80 border border-emerald-200 px-2 py-1 flex justify-between dark:bg-emerald-950/30 dark:border-emerald-900">
            <span>OK</span>
            <strong className="font-mono">{rf?.ok ?? itensRevisados}</strong>
          </div>
          <div className="rounded bg-amber-50/80 border border-amber-200 px-2 py-1 flex justify-between dark:bg-amber-950/30 dark:border-amber-900">
            <span>Alerta</span>
            <strong className="font-mono">{rf?.alerta ?? 0}</strong>
          </div>
          <div className="rounded bg-slate-100/80 border border-slate-200 px-2 py-1 flex justify-between dark:bg-slate-900/50 dark:border-slate-700">
            <span>Sem regra</span>
            <strong className="font-mono">{rf?.sem_regra ?? 0}</strong>
          </div>
          <div className="rounded bg-red-50/80 border border-red-200 px-2 py-1 flex justify-between dark:bg-red-950/30 dark:border-red-900">
            <span>Bloqueado</span>
            <strong className="font-mono">{rf?.bloqueado ?? 0}</strong>
          </div>
        </div>

        {temPendenciaFiscal ? (
          <button
            type="button"
            onClick={onIrParaPendentes}
            data-testid="btn-sidebar-ir-pendentes"
            className="erp-btn-outline erp-btn-sm w-full justify-center inline-flex items-center gap-1 text-[11px]"
          >
            <span>Ir para itens pendentes</span>
            <ArrowRight className="h-3 w-3" />
          </button>
        ) : (
          <div className="flex items-center gap-1.5 text-[11px] text-emerald-700 dark:text-emerald-300">
            <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
            <span>Todos os itens confirmados</span>
          </div>
        )}
      </section>

      {/* Widget 4: Estoque / Financeiro */}
      <section
        id="zona-financeiro"
        data-testid="sidebar-widget-estoque-financeiro"
        className="rounded-lg bg-muted/30 border border-border/70 p-3 space-y-2.5"
      >
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 font-semibold uppercase tracking-wide text-[11px] text-foreground">
            <Warehouse className="h-3.5 w-3.5 text-primary" />
            Estoque & Financeiro
          </span>
          {estoqueJaAplicado ? (
            <span className="erp-badge-success text-[9px]">Aplicado</span>
          ) : estoquePronto ? (
            <span className="erp-badge-info text-[9px]">Pronto</span>
          ) : (
            <span className="erp-badge-warning text-[9px] inline-flex items-center gap-0.5">
              <Lock className="h-2.5 w-2.5" /> Bloq.
            </span>
          )}
        </div>

        <p className="text-[11px] text-muted-foreground">{motivoEstoque}</p>

        {resumoStatusDerivado ? (
          <div
            data-testid="sidebar-status-derivado-resumo"
            className={`rounded border px-2 py-1.5 text-[10px] font-medium ${
              resumoStatusDerivado.faltandoProduto > 0
                ? 'border-red-300/80 bg-red-50/80 text-red-900 dark:border-red-800 dark:bg-red-950/40 dark:text-red-200'
                : resumoStatusDerivado.faltandoFiscal > 0
                  ? 'border-amber-300/80 bg-amber-50/80 text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200'
                  : resumoStatusDerivado.parciais > 0
                    ? 'border-blue-300/80 bg-blue-50/80 text-blue-900 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-200'
                    : 'border-emerald-300/80 bg-emerald-50/80 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200'
            }`}
          >
            {resumoStatusDerivado.resumoTexto}
          </div>
        ) : null}

        {estoquePendenciasDetalhamento > 0 && !estoqueJaAplicado ? (
          <div
            data-testid="sidebar-estoque-pendencias-detalhamento"
            className="rounded border border-amber-300/80 bg-amber-50/80 px-2 py-1.5 text-[10px] text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200 flex items-start gap-1.5"
          >
            <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
            <span>
              {estoquePendenciasDetalhamento}{' '}
              {estoquePendenciasDetalhamento === 1
                ? 'pendência de corrida/equivalência'
                : 'pendências de corrida/equivalência'}
            </span>
          </div>
        ) : null}

        <div className="pt-2 border-t border-border/50 space-y-1.5">
          <div className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
            Contas a Pagar
          </div>
          {temPendenciaFiscal ? (
            <div
              data-testid="sidebar-financeiro-bloqueado-fiscal"
              className="rounded border border-amber-300/80 bg-amber-50/70 px-2 py-1.5 text-[10px] text-amber-900 dark:border-amber-800 dark:bg-amber-950/35 dark:text-amber-200 flex items-start gap-1.5"
            >
              <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
              <span>Confirme as decisões fiscais pendentes antes de gerar Contas a Pagar.</span>
            </div>
          ) : null}
          <div className={temPendenciaFiscal ? 'pointer-events-none opacity-50' : ''}>
            <NFeEntradaFinanceiroAcoes
              nfeEntradaId={nfId}
              conferenciaStatus={dados.status}
              financeiro={dados.financeiro ?? null}
              onGerar={temPendenciaFiscal ? () => undefined : onGerarFinanceiro}
            />
          </div>
        </div>
      </section>

      {/* Widget 5: Histórico de Ajustes / Divergências Aceitas (Read-only) */}
      <section
        data-testid="sidebar-historico-divergencias"
        className="rounded-lg bg-muted/30 border border-border/70 p-3 space-y-2"
      >
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 font-semibold uppercase tracking-wide text-[11px] text-foreground">
            <ClipboardList className="h-3.5 w-3.5 text-primary" />
            Divergências Aceitas
          </span>
          {dados.divergencias_aceitas ? (
            <span className="erp-badge-success text-[9px]">Aceitas ✓</span>
          ) : null}
        </div>
        {(() => {
          const entradas = (dados.observacao_divergencias || '')
            .split('\n')
            .map((l) => l.trim())
            .filter(Boolean);
          if (entradas.length === 0) {
            return (
              <p className="text-[10px] text-muted-foreground">
                Nenhuma divergência aceita registrada.
              </p>
            );
          }
          return (
            <ul className="space-y-1.5 max-h-36 overflow-y-auto text-[10px]">
              {entradas.map((linha, idx) => (
                <li
                  key={`hist-div-${idx}`}
                  className="rounded border border-border/60 bg-background/80 px-2 py-1 text-foreground break-words"
                >
                  {linha}
                </li>
              ))}
            </ul>
          );
        })()}
      </section>
    </div>
  );
}
