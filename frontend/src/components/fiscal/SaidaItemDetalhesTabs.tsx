import { useEffect, useState } from 'react';
import { AlertTriangle, ArrowRight, CheckCircle2, Lock, RefreshCw } from 'lucide-react';
import { formatMoneyBRL } from '@/lib/numberFields';
import { cn } from '@/lib/utils';
import type { SaidaItemView } from '@/components/fiscal/SaidaItemCompacto';
import type { CenarioFiscalResumoItem } from '@/components/fiscal/SaidaSidebarWidgets';

export type SaidaItemAbaId = 'resumo' | 'tributos' | 'reforma' | 'complementos' | 'tecnicos';

export type SaidaItemDetalhesTabsProps = {
  item: SaidaItemView;
  cenarioItem?: CenarioFiscalResumoItem;
  modoTecnico: boolean;
  origemComercialTravada: boolean;
  complementosEditaveis: boolean;
  podeAtualizarImpostos: boolean;
  autorizada: boolean;
  initialTab?: SaidaItemAbaId;
  pedidoClienteCabecalho?: string;
  onPatchComplemento: (
    itemId: number,
    key:
      | 'pedido_cliente_numero_editavel'
      | 'pedido_cliente_item_editavel'
      | 'observacao_item'
      | 'informacao_adicional_item',
    value: string,
  ) => void;
  onAplicarRegraVigente: () => void;
};

function num(v: unknown): number {
  if (v == null || v === '') return 0;
  const parsed = Number(String(v).replace(',', '.'));
  return Number.isFinite(parsed) ? parsed : 0;
}

function fmtPct(v: unknown): string {
  if (v == null || v === '') return '—';
  const n = num(v);
  return `${n.toFixed(2).replace('.', ',')}%`;
}

function calcularAliquotaEfetiva(aliqRaw: unknown, reducaoRaw: unknown, efetivaExpl?: unknown): string | null {
  if (efetivaExpl != null && String(efetivaExpl).trim() !== '') {
    return fmtPct(efetivaExpl);
  }
  const red = num(reducaoRaw);
  const aliq = num(aliqRaw);
  if (red > 0 && aliq > 0) {
    const efetiva = aliq * (1 - red / 100);
    return `${efetiva.toFixed(2).replace('.', ',')}%`;
  }
  return null;
}

function buildXmlDetPreview(item: SaidaItemView, pedidoClienteCabecalho?: string): string {
  const icms = item.fiscal_atual?.icms || {};
  const cst = String(icms.cst_icms || icms.csosn || '');
  const infAdProdPartes = [
    item.complemento_descricao,
    item.observacao_item,
    item.informacao_adicional_item,
  ]
    .map((p) => String(p ?? '').trim())
    .filter((p, idx, arr) => Boolean(p) && arr.indexOf(p) === idx);
  const infAdProdLinha = infAdProdPartes.length
    ? [`  <infAdProd>${infAdProdPartes.join(' | ').slice(0, 500)}</infAdProd>`]
    : [];
  const descontoNum = num(item.desconto);
  const vDescLinha = descontoNum > 0 ? [`    <vDesc>${descontoNum.toFixed(2)}</vDesc>`] : [];
  const rawXPed =
    pedidoClienteCabecalho !== undefined
      ? String(item.pedido_cliente_numero_editavel ?? '').trim() || pedidoClienteCabecalho.trim()
      : String(item.pedido_cliente_numero_editavel ?? '').trim() ||
        String(item.pedido_cliente_numero ?? '').trim();
  const xPed = rawXPed.slice(0, 15);
  const rawNItemPed = String(item.pedido_cliente_item_editavel ?? item.pedido_cliente_item ?? '')
    .trim()
    .replace(/\D/g, '')
    .slice(0, 6);
  const xPedLinha = xPed ? [`    <xPed>${xPed}</xPed>`] : [];
  const nItemPedLinha = rawNItemPed ? [`    <nItemPed>${rawNItemPed}</nItemPed>`] : [];
  return [
    `<det nItem="${item.n_item ?? 1}">`,
    `  <prod>`,
    `    <cProd>${item.produto_codigo || item.produto_id || ''}</cProd>`,
    `    <xProd>${item.descricao || ''}</xProd>`,
    `    <NCM>${item.ncm || ''}</NCM>`,
    `    <CFOP>${item.cfop || ''}</CFOP>`,
    `    <uCom>${item.unidade || 'UN'}</uCom>`,
    `    <qCom>${item.quantidade ?? '0'}</qCom>`,
    `    <vUnCom>${item.valor_unitario ?? '0'}</vUnCom>`,
    `    <vProd>${item.valor_total ?? '0'}</vProd>`,
    ...vDescLinha,
    ...xPedLinha,
    ...nItemPedLinha,
    `  </prod>`,
    `  <imposto>`,
    `    <ICMS><CST>${cst}</CST><vBC>${icms.base_icms ?? '0.00'}</vBC><pICMS>${icms.aliquota ?? '0.00'}</pICMS><vICMS>${icms.valor ?? '0.00'}</vICMS></ICMS>`,
    `  </imposto>`,
    ...infAdProdLinha,
    `</det>`,
  ].join('\n');
}

export function SaidaItemDetalhesTabs({
  item,
  cenarioItem,
  modoTecnico,
  origemComercialTravada,
  complementosEditaveis,
  podeAtualizarImpostos,
  autorizada,
  initialTab,
  pedidoClienteCabecalho,
  onPatchComplemento,
  onAplicarRegraVigente,
}: SaidaItemDetalhesTabsProps) {
  const temDivergencia = Boolean(cenarioItem?.divergente || (cenarioItem && !cenarioItem.regra_encontrada));
  const [abaAtiva, setAbaAtiva] = useState<SaidaItemAbaId>(
    initialTab ?? (temDivergencia ? 'tributos' : 'resumo'),
  );

  useEffect(() => {
    if (!modoTecnico && abaAtiva === 'tecnicos') {
      setAbaAtiva('resumo');
    }
  }, [modoTecnico, abaAtiva]);

  const abas: Array<{ id: SaidaItemAbaId; label: string }> = [
    { id: 'resumo', label: 'Resumo' },
    { id: 'tributos', label: 'Tributos / Cenário' },
    { id: 'reforma', label: 'Reforma (IBS/CBS/IS)' },
    { id: 'complementos', label: 'Complementos' },
    ...(modoTecnico ? [{ id: 'tecnicos' as const, label: 'Técnicos' }] : []),
  ];

  const icms = item.fiscal_atual?.icms || {};
  const ipi = item.fiscal_atual?.ipi || {};
  const pis = item.fiscal_atual?.pis || {};
  const cofins = item.fiscal_atual?.cofins || {};
  const snap = item.fiscal_atual?.snapshot_fiscal || {};
  const reforma = (item.reforma_tributaria || {}) as Record<string, unknown>;

  const cstIcmsAtual = String(icms.cst_icms || icms.csosn || '');
  const cfopAtual = String(cenarioItem?.cfop_atual || item.cfop || '');
  const cfopVigente = String(cenarioItem?.cfop_vigente || item.cenario_vigente?.cfop_vigente || '');
  const cstVigente = String(cenarioItem?.cst_vigente || item.cenario_vigente?.cst_vigente || '');
  const regraEncontrada = cenarioItem
    ? Boolean(cenarioItem.regra_encontrada)
    : Boolean(item.cenario_vigente?.encontrada);
  const regraNome = cenarioItem?.regra_nome || item.cenario_vigente?.regra_nome || '—';

  const cfopDivergente = Boolean(
    (cenarioItem?.divergente && cfopVigente && cfopAtual !== cfopVigente) ||
      (cfopVigente && cfopAtual && cfopAtual !== cfopVigente),
  );
  const cstDivergente = Boolean(cstVigente && cstIcmsAtual && cstIcmsAtual !== cstVigente);

  const linhasComparativas = [
    {
      campo: 'CFOP',
      herdado: cfopAtual || '—',
      vigente: cfopVigente || '—',
      divergente: cfopDivergente || !regraEncontrada,
    },
    {
      campo: 'CST / CSOSN ICMS',
      herdado: cstIcmsAtual || '—',
      vigente: cstVigente || '—',
      divergente: cstDivergente,
    },
    {
      campo: 'Alíquota ICMS',
      herdado: fmtPct(icms.aliquota ?? snap.aliquota_icms),
      vigente: regraEncontrada ? 'Conforme regra' : 'Sem cobertura',
      divergente: !regraEncontrada,
    },
    {
      campo: 'PIS (CST / Aliq.)',
      herdado: `${String(pis.cst || snap.cst_pis || '—')} · ${fmtPct(pis.aliquota ?? snap.aliquota_pis)}`,
      vigente: regraEncontrada ? 'Conforme regra' : 'Sem cobertura',
      divergente: false,
    },
    {
      campo: 'COFINS (CST / Aliq.)',
      herdado: `${String(cofins.cst || snap.cst_cofins || '—')} · ${fmtPct(cofins.aliquota ?? snap.aliquota_cofins)}`,
      vigente: regraEncontrada ? 'Conforme regra' : 'Sem cobertura',
      divergente: false,
    },
    {
      campo: 'IPI (CST / Aliq.)',
      herdado: `${String(ipi.cst || snap.cst_ipi || '—')} · ${fmtPct(ipi.aliquota ?? snap.aliquota_ipi)}`,
      vigente: regraEncontrada ? 'Conforme regra' : 'Sem cobertura',
      divergente: false,
    },
  ];

  const gRed = (reforma.gRed || reforma.g_red || {}) as Record<string, unknown>;
  const pRedIbsUf = reforma.reducao_ibs_estadual ?? reforma.reducao_ibs ?? gRed.pRedAliq ?? reforma.p_red_aliq_ibs_uf;
  const pRedIbsMun = reforma.reducao_ibs_municipal ?? reforma.reducao_ibs ?? gRed.pRedAliq ?? reforma.p_red_aliq_ibs_mun;
  const pRedCbs = reforma.reducao_cbs ?? gRed.pRedAliq ?? reforma.p_red_aliq_cbs;

  const pAliqEfetIbsUf = calcularAliquotaEfetiva(
    reforma.aliquota_ibs_estadual ?? reforma.p_ibs_uf,
    pRedIbsUf,
    reforma.p_aliq_efet_ibs_uf ?? gRed.pAliqEfet,
  );
  const pAliqEfetIbsMun = calcularAliquotaEfetiva(
    reforma.aliquota_ibs_municipal ?? reforma.p_ibs_mun,
    pRedIbsMun,
    reforma.p_aliq_efet_ibs_mun,
  );
  const pAliqEfetCbs = calcularAliquotaEfetiva(
    reforma.aliquota_cbs ?? reforma.p_cbs,
    pRedCbs,
    reforma.p_aliq_efet_cbs ?? gRed.pAliqEfetCbs,
  );

  const temMonofasico = Boolean(reforma.gMono || reforma.monofasico || reforma.cst_ibs_cbs === '620');
  const temRetencao = Boolean(reforma.MonoReten || reforma.mono_reten || reforma.retencao_monofasica);

  return (
    <div data-testid={`saida-item-tabs-${item.item_id}`}>
      {/* Mobile (<md) styled select dropdown */}
      <div className="md:hidden flex items-center gap-2 mb-2">
        <span className="text-xs font-medium text-muted-foreground shrink-0">Ver:</span>
        <select
          aria-label="Selecionar seção do item"
          data-testid={`saida-select-aba-item-${item.item_id}`}
          className="h-9 flex-1 rounded-md border border-input bg-background px-3 text-xs font-medium shadow-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          value={abaAtiva}
          onChange={(e) => setAbaAtiva(e.target.value as SaidaItemAbaId)}
        >
          {abas.map((aba) => (
            <option key={aba.id} value={aba.id}>
              {aba.label}
            </option>
          ))}
        </select>
      </div>

      {/* Desktop (md+) sub-abas discretas nível item (pills muted, sem underline pesado) */}
      <div
        role="tablist"
        aria-label="Detalhes do item de saída"
        data-testid={`saida-item-subtabs-${item.item_id}`}
        className="hidden md:inline-flex items-center gap-0.5 rounded-md bg-muted/60 p-0.5 mb-2 border border-border/50"
      >
        {abas.map((aba) => {
          const ativa = abaAtiva === aba.id;
          return (
            <button
              key={aba.id}
              type="button"
              role="tab"
              aria-selected={ativa}
              data-testid={`saida-tab-${aba.id}-${item.item_id}`}
              onClick={() => setAbaAtiva(aba.id)}
              className={cn(
                'h-6 px-2.5 rounded text-[11px] leading-none transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                ativa
                  ? 'bg-background text-foreground font-medium shadow-2xs ring-1 ring-border/70'
                  : 'text-muted-foreground font-normal hover:text-foreground/85 hover:bg-background/50',
              )}
            >
              {aba.label}
              {aba.id === 'tributos' && temDivergencia ? (
                <span
                  className="ml-1.5 inline-block h-1.5 w-1.5 rounded-full bg-amber-500"
                  aria-label="Divergência fiscal"
                />
              ) : null}
            </button>
          );
        })}
      </div>

      {/* Conteúdo unificado com card limpo */}
      <div className="p-3.5 bg-card rounded-lg border border-border/80">
        {/* TAB 1: RESUMO */}
        {abaAtiva === 'resumo' ? (
          <div className="space-y-3 text-xs" data-testid={`saida-panel-resumo-${item.item_id}`}>
            <div className="rounded-md border border-border/70 bg-muted/20 p-3 space-y-1.5">
              <p className="text-sm font-semibold text-foreground">{item.descricao || '—'}</p>
              {item.complemento_descricao ? (
                <p
                  className="text-xs text-muted-foreground"
                  data-testid={`saida-resumo-complemento-produto-${item.item_id}`}
                >
                  <span className="font-medium text-foreground/80">Complemento técnico (infAdProd):</span>{' '}
                  {item.complemento_descricao}
                </p>
              ) : null}
              {(item.informacao_adicional_item || item.observacao_item) &&
              (item.informacao_adicional_item || item.observacao_item) !== item.complemento_descricao ? (
                <p className="text-muted-foreground">
                  {item.informacao_adicional_item || item.observacao_item}
                </p>
              ) : null}
              <div className="flex flex-wrap gap-1.5 pt-1 font-mono text-[11px]">
                <span className="rounded-md bg-secondary text-secondary-foreground px-2 py-0.5">
                  NCM {item.ncm || '—'}
                </span>
                <span className="rounded-md bg-secondary text-secondary-foreground px-2 py-0.5">
                  CFOP {item.cfop || '—'}
                </span>
                <span className="rounded-md bg-secondary text-secondary-foreground px-2 py-0.5">
                  CST/CSOSN {cstIcmsAtual || '—'}
                </span>
                <span className="rounded-md bg-secondary text-secondary-foreground px-2 py-0.5">
                  UB14 {String(reforma.classificacao_tributaria || '—')}
                </span>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
              <div className="rounded-md border border-border/70 bg-muted/30 p-2.5">
                <span className="text-[10px] uppercase tracking-wide text-muted-foreground block">
                  ICMS (BC · Aliq · Vlr)
                </span>
                <span className="font-mono font-semibold tabular-nums text-foreground block mt-0.5">
                  {formatMoneyBRL(icms.base_icms ?? snap.base_icms ?? 0)} · {fmtPct(icms.aliquota ?? snap.aliquota_icms)} ·{' '}
                  {formatMoneyBRL(icms.valor ?? snap.valor_icms ?? 0)}
                </span>
              </div>
              <div className="rounded-md border border-border/70 bg-muted/30 p-2.5">
                <span className="text-[10px] uppercase tracking-wide text-muted-foreground block">
                  ICMS ST
                </span>
                <span className="font-mono font-semibold tabular-nums text-foreground block mt-0.5">
                  {formatMoneyBRL(snap.base_icms_st ?? 0)} · {fmtPct(snap.aliquota_icms_st)} ·{' '}
                  {formatMoneyBRL(snap.valor_icms_st ?? 0)}
                </span>
              </div>
              <div className="rounded-md border border-border/70 bg-muted/30 p-2.5">
                <span className="text-[10px] uppercase tracking-wide text-muted-foreground block">
                  IPI
                </span>
                <span className="font-mono font-semibold tabular-nums text-foreground block mt-0.5">
                  {fmtPct(ipi.aliquota ?? snap.aliquota_ipi)} · {formatMoneyBRL(ipi.valor ?? snap.valor_ipi ?? 0)}
                </span>
              </div>
              <div className="rounded-md border border-border/70 bg-muted/30 p-2.5">
                <span className="text-[10px] uppercase tracking-wide text-muted-foreground block">
                  PIS / COFINS
                </span>
                <span className="font-mono font-semibold tabular-nums text-foreground block mt-0.5">
                  {formatMoneyBRL(pis.valor ?? snap.valor_pis ?? 0)} / {formatMoneyBRL(cofins.valor ?? snap.valor_cofins ?? 0)}
                </span>
              </div>
            </div>

            <div className="rounded-md border border-border/70 bg-muted/20 p-3 space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-foreground">
                  Mini-resumo Reforma (IBS / CBS / IS)
                </span>
                <button
                  type="button"
                  className="text-xs font-medium text-primary hover:underline inline-flex items-center gap-1"
                  onClick={() => setAbaAtiva('tributos')}
                >
                  Ir para Tributos
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
              <p className="font-mono text-[11px] tabular-nums text-muted-foreground">
                Base (vBC-UB16): {formatMoneyBRL(reforma.base_ibs ?? reforma.base_cbs ?? 0)}
              </p>
              <p className="font-mono text-[11px] tabular-nums text-muted-foreground">
                Alíquotas: IBS UF {fmtPct(reforma.aliquota_ibs_estadual)} · IBS Mun {fmtPct(reforma.aliquota_ibs_municipal)} · CBS {fmtPct(reforma.aliquota_cbs)}
              </p>
              <p className="font-mono text-[11px] tabular-nums font-semibold text-foreground">
                Valores: IBS UF {formatMoneyBRL(reforma.valor_ibs_estadual ?? 0)} · IBS Mun {formatMoneyBRL(reforma.valor_ibs_municipal ?? 0)} · CBS {formatMoneyBRL(reforma.valor_cbs ?? 0)}
              </p>
            </div>
          </div>
        ) : null}

        {/* TAB 2: TRIBUTOS / CENÁRIO */}
        {abaAtiva === 'tributos' ? (
          <div className="space-y-3 text-xs" data-testid={`saida-panel-tributos-${item.item_id}`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-xs text-muted-foreground">
                Regra vigente (RegraFiscalSaida):{' '}
                <strong className="text-foreground">{regraNome}</strong>
                {cenarioItem?.cenario_nome ? ` (${cenarioItem.cenario_nome})` : ''}
              </div>
              {temDivergencia ? (
                <span className="inline-flex items-center gap-1 rounded-full border border-amber-300 bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-900 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200">
                  <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                  Divergência detectada
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-300 bg-emerald-100 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200">
                  <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                  Alinhado à regra vigente
                </span>
              )}
            </div>

            <div className="overflow-x-auto rounded-md border border-border">
              <table className="w-full text-xs">
                <thead className="bg-muted/50 text-[11px] uppercase tracking-wide text-muted-foreground">
                  <tr>
                    <th className="text-left px-3 py-2 font-semibold w-[180px]">Campo</th>
                    <th className="text-left px-3 py-2 font-semibold w-[180px]">Snapshot Herdado</th>
                    <th className="text-left px-3 py-2 font-semibold w-[180px]">Regra Vigente</th>
                    <th className="text-left px-3 py-2 font-semibold">Divergência?</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {linhasComparativas.map((linha) => (
                    <tr
                      key={linha.campo}
                      data-testid={`tributos-row-${linha.campo.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`}
                      data-divergente={linha.divergente ? 'true' : 'false'}
                      className={cn(
                        'transition-colors',
                        linha.divergente && 'bg-amber-50 dark:bg-amber-950/20',
                      )}
                    >
                      <td className="px-3 py-2 font-medium w-[180px]">{linha.campo}</td>
                      <td className="px-3 py-2 font-mono tabular-nums w-[180px]">{linha.herdado}</td>
                      <td className="px-3 py-2 font-mono tabular-nums w-[180px]">{linha.vigente}</td>
                      <td className="px-3 py-2">
                        {linha.divergente ? (
                          <span className="inline-flex items-center gap-1 font-semibold text-amber-800 dark:text-amber-200">
                            <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                            Sim
                          </span>
                        ) : (
                          <span className="text-muted-foreground">Não</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {item.fiscal_alertas?.length ? (
              <ul className="rounded-md border border-amber-300/70 bg-amber-50 dark:border-amber-900 dark:bg-amber-950/30 p-2.5 text-xs text-amber-900 dark:text-amber-200 list-disc pl-5 space-y-0.5">
                {item.fiscal_alertas.map((a) => (
                  <li key={a}>{a}</li>
                ))}
              </ul>
            ) : null}

            <div className="flex justify-end pt-1">
              <button
                type="button"
                data-testid={`btn-aplicar-regra-vigente-${item.item_id}`}
                className="erp-btn-outline erp-btn-sm ml-auto inline-flex items-center gap-1.5"
                disabled={!podeAtualizarImpostos || autorizada}
                onClick={onAplicarRegraVigente}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Aplicar Regra Vigente
              </button>
            </div>
          </div>
        ) : null}

        {/* TAB 3: REFORMA (IBS/CBS/IS) — organizada em fieldsets UB */}
        {abaAtiva === 'reforma' ? (
          <div className="space-y-3 text-xs" data-testid={`saida-panel-reforma-${item.item_id}`}>
            <fieldset className="border border-border rounded-lg p-3 mb-3">
              <legend className="text-xs font-semibold px-1.5 text-foreground">
                Classificação & Enquadramento (Grupo UB12–UB16)
              </legend>
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-md bg-secondary text-secondary-foreground px-2 py-1 font-mono">
                  CST IBS/CBS: <strong>{String(reforma.cst_ibs_cbs || '—')}</strong>
                </span>
                <span className="rounded-md bg-secondary text-secondary-foreground px-2 py-1 font-mono">
                  cClassTrib (UB14): <strong>{String(reforma.classificacao_tributaria || reforma.c_class_trib || '—')}</strong>
                </span>
                <span className="rounded-md bg-muted px-2 py-1 font-mono tabular-nums">
                  vBC (UB16): <strong>{formatMoneyBRL(reforma.base_ibs ?? reforma.base_cbs ?? 0)}</strong>
                </span>
                {temMonofasico ? (
                  <span
                    data-testid={`badge-monofasico-${item.item_id}`}
                    className="rounded-full bg-purple-100 text-purple-900 dark:bg-purple-950/60 dark:text-purple-200 px-2.5 py-0.5 text-[11px] font-semibold"
                  >
                    Monofásico
                  </span>
                ) : null}
                {temRetencao ? (
                  <span
                    data-testid={`badge-retencao-${item.item_id}`}
                    className="rounded-full bg-sky-100 text-sky-900 dark:bg-sky-950/60 dark:text-sky-200 px-2.5 py-0.5 text-[11px] font-semibold"
                  >
                    Retenção
                  </span>
                ) : null}
              </div>
            </fieldset>

            <fieldset className="border border-border rounded-lg p-3 mb-3">
              <legend className="text-xs font-semibold px-1.5 text-foreground">
                IBS & CBS — Alíquotas, Redução (gRed) e Valores
              </legend>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                <div className="rounded-md border border-border/70 bg-muted/30 p-2.5">
                  <span className="text-[10px] uppercase tracking-wide text-muted-foreground block">
                    IBS Estadual (pIBSUF / vIBSUF)
                  </span>
                  <span className="font-mono font-bold tabular-nums text-foreground block mt-0.5">
                    {fmtPct(reforma.aliquota_ibs_estadual ?? reforma.p_ibs_uf)} ·{' '}
                    {formatMoneyBRL(reforma.valor_ibs_estadual ?? reforma.v_ibs_uf ?? 0)}
                  </span>
                  {pAliqEfetIbsUf ? (
                    <span
                      data-testid={`paliqefet-ibs-uf-${item.item_id}`}
                      className="block text-[11px] text-emerald-700 dark:text-emerald-300 font-mono mt-1"
                    >
                      gRed → pAliqEfet: {pAliqEfetIbsUf}
                    </span>
                  ) : null}
                </div>

                <div className="rounded-md border border-border/70 bg-muted/30 p-2.5">
                  <span className="text-[10px] uppercase tracking-wide text-muted-foreground block">
                    IBS Municipal (pIBSMun / vIBSMun)
                  </span>
                  <span className="font-mono font-bold tabular-nums text-foreground block mt-0.5">
                    {fmtPct(reforma.aliquota_ibs_municipal ?? reforma.p_ibs_mun)} ·{' '}
                    {formatMoneyBRL(reforma.valor_ibs_municipal ?? reforma.v_ibs_mun ?? 0)}
                  </span>
                  {pAliqEfetIbsMun ? (
                    <span
                      data-testid={`paliqefet-ibs-mun-${item.item_id}`}
                      className="block text-[11px] text-emerald-700 dark:text-emerald-300 font-mono mt-1"
                    >
                      gRed → pAliqEfet: {pAliqEfetIbsMun}
                    </span>
                  ) : null}
                </div>

                <div className="rounded-md border border-border/70 bg-muted/30 p-2.5">
                  <span className="text-[10px] uppercase tracking-wide text-muted-foreground block">
                    CBS (pCBS / vCBS)
                  </span>
                  <span className="font-mono font-bold tabular-nums text-foreground block mt-0.5">
                    {fmtPct(reforma.aliquota_cbs ?? reforma.p_cbs)} ·{' '}
                    {formatMoneyBRL(reforma.valor_cbs ?? reforma.v_cbs ?? 0)}
                  </span>
                  {pAliqEfetCbs ? (
                    <span
                      data-testid={`paliqefet-cbs-${item.item_id}`}
                      className="block text-[11px] text-emerald-700 dark:text-emerald-300 font-mono mt-1"
                    >
                      gRed → pAliqEfet: {pAliqEfetCbs}
                    </span>
                  ) : null}
                </div>
              </div>
            </fieldset>

            <fieldset className="border border-border rounded-lg p-3 mb-3">
              <legend className="text-xs font-semibold px-1.5 text-foreground">
                Imposto Seletivo (vBCIS-UB05 · pIS-UB06 · vIS-UB11)
              </legend>
              <div className="flex flex-wrap gap-4 font-mono tabular-nums text-xs">
                <span>
                  Base (vBCIS): <strong>{formatMoneyBRL(reforma.base_is ?? reforma.v_bc_is ?? 0)}</strong>
                </span>
                <span>
                  Alíquota (pIS): <strong>{fmtPct(reforma.aliquota_is ?? reforma.p_is)}</strong>
                </span>
                <span>
                  Valor (vIS): <strong>{formatMoneyBRL(reforma.valor_is ?? reforma.v_is ?? 0)}</strong>
                </span>
              </div>
            </fieldset>

            {item.reforma_diagnostico ? (
              <div className="rounded-md border border-sky-300/70 bg-sky-50/80 dark:border-sky-900 dark:bg-sky-950/40 p-2.5 text-xs text-sky-900 dark:text-sky-200">
                <strong>Diagnóstico:</strong> {item.reforma_diagnostico}
              </div>
            ) : null}
          </div>
        ) : null}

        {/* TAB 4: COMPLEMENTOS */}
        {abaAtiva === 'complementos' ? (
          <div className="space-y-3 text-xs" data-testid={`saida-panel-complementos-${item.item_id}`}>
            {origemComercialTravada ? (
              <div
                className="flex items-center gap-2 rounded-md border border-red-200 bg-red-50/80 dark:border-red-900 dark:bg-red-950/30 px-3 py-2 text-xs text-red-900 dark:text-red-200"
                title="Bloqueio de integridade comercial (nfe_saida_bloqueio.py)"
              >
                <Lock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>
                  Produto, quantidade, valor unitário e corrida são herdados do Pedido de Venda e não podem ser editados aqui.
                </span>
              </div>
            ) : null}

            {item.complemento_descricao ? (
              <div
                className="rounded-md border border-border/70 bg-muted/30 px-3 py-2 space-y-0.5"
                data-testid={`saida-complemento-produto-${item.item_id}`}
              >
                <span className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground block">
                  Complemento técnico do produto (herdado no infAdProd)
                </span>
                <p className="text-xs text-foreground">{item.complemento_descricao}</p>
              </div>
            ) : null}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <label className="space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-muted-foreground">
                    Pedido de Compra do Item (xPed — opcional)
                  </span>
                  <span className="text-[10px] font-mono text-muted-foreground tabular-nums">
                    {String(item.pedido_cliente_numero_editavel ?? '').trim().length}/15
                  </span>
                </div>
                <input
                  data-testid={`saida-input-pedido-cliente-numero-${item.item_id}`}
                  className="erp-input h-9 text-xs w-full font-mono"
                  disabled={!complementosEditaveis}
                  value={String(item.pedido_cliente_numero_editavel ?? '')}
                  placeholder={
                    pedidoClienteCabecalho?.trim()
                      ? `Vazio = herda do cabeçalho (${pedidoClienteCabecalho.trim()})`
                      : 'Vazio = herda o pedido do cabeçalho da NF-e'
                  }
                  onChange={(e) =>
                    onPatchComplemento(item.item_id, 'pedido_cliente_numero_editavel', e.target.value)
                  }
                />
                {String(item.pedido_cliente_numero_editavel ?? '').trim().length > 15 ? (
                  <span
                    role="alert"
                    data-testid={`saida-aviso-xped-item-${item.item_id}`}
                    className="flex items-center gap-1 text-[10px] text-amber-700 dark:text-amber-300"
                  >
                    <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
                    XML &lt;xPed&gt; usa até 15 caracteres (valor integral mantido na NF-e).
                  </span>
                ) : null}
              </label>
              <label className="space-y-1">
                <span className="text-xs font-medium text-muted-foreground">
                  Item no Pedido do Cliente (nItemPed)
                </span>
                <input
                  data-testid={`saida-input-pedido-cliente-item-${item.item_id}`}
                  className="erp-input h-9 text-xs w-full font-mono"
                  disabled={!complementosEditaveis}
                  value={String(item.pedido_cliente_item_editavel ?? item.pedido_cliente_item ?? '')}
                  placeholder="Ex.: 0010"
                  onChange={(e) =>
                    onPatchComplemento(item.item_id, 'pedido_cliente_item_editavel', e.target.value)
                  }
                />
              </label>
            </div>

            <label className="space-y-1 block">
              <span className="text-xs font-medium text-muted-foreground">
                Observação do item (infAdProd)
              </span>
              <input
                className="erp-input h-9 text-xs w-full"
                disabled={!complementosEditaveis}
                value={String(item.observacao_item ?? '')}
                placeholder="Observação complementar do item"
                onChange={(e) => onPatchComplemento(item.item_id, 'observacao_item', e.target.value)}
              />
            </label>

            <label className="space-y-1 block">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-muted-foreground">
                  Informação adicional do item (infAdProd)
                </span>
                <span className="text-[10px] font-mono text-muted-foreground tabular-nums">
                  {String(item.informacao_adicional_item ?? '').length}/500
                </span>
              </div>
              <textarea
                rows={2}
                maxLength={500}
                data-testid={`saida-input-inf-ad-item-${item.item_id}`}
                className="erp-input py-1.5 text-xs w-full resize-y"
                disabled={!complementosEditaveis}
                value={String(item.informacao_adicional_item ?? '')}
                placeholder="Informação adicional específica do item para compor <infAdProd> (máx. 500 chars)"
                onChange={(e) =>
                  onPatchComplemento(item.item_id, 'informacao_adicional_item', e.target.value)
                }
              />
            </label>

            {item.corrida_numero ? (
              <p className="text-xs text-muted-foreground">
                Corrida / Lote vinculado: <strong className="font-mono text-foreground">{item.corrida_numero}</strong>
              </p>
            ) : null}
          </div>
        ) : null}

        {/* TAB 5: TÉCNICOS (modo técnico ativo) */}
        {abaAtiva === 'tecnicos' && modoTecnico ? (
          <div className="space-y-3 text-xs" data-testid={`saida-panel-tecnicos-${item.item_id}`}>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
              <div className="rounded-md border border-border/70 bg-muted/30 p-2">
                <span className="text-[10px] uppercase text-muted-foreground block">Item ID</span>
                <span className="font-mono font-semibold">{item.item_id}</span>
              </div>
              <div className="rounded-md border border-border/70 bg-muted/30 p-2">
                <span className="text-[10px] uppercase text-muted-foreground block">Produto ID</span>
                <span className="font-mono font-semibold">{item.produto_id ?? '—'}</span>
              </div>
              <div className="rounded-md border border-border/70 bg-muted/30 p-2">
                <span className="text-[10px] uppercase text-muted-foreground block">Origem Regra</span>
                <span className="font-mono font-semibold">{item.fiscal_atual?.origem_regra || '—'}</span>
              </div>
              <div className="rounded-md border border-border/70 bg-muted/30 p-2">
                <span className="text-[10px] uppercase text-muted-foreground block">Regra Vigente ID</span>
                <span className="font-mono font-semibold">{item.cenario_vigente?.regra_id ?? '—'}</span>
              </div>
            </div>

            <div className="space-y-1">
              <p className="text-xs font-semibold text-muted-foreground">XML &lt;det&gt; (prévia)</p>
              <pre className="rounded-md border border-border bg-muted/40 p-2.5 text-[11px] font-mono overflow-x-auto max-h-40">
                {buildXmlDetPreview(item, pedidoClienteCabecalho)}
              </pre>
            </div>

            <div className="space-y-1">
              <p className="text-xs font-semibold text-muted-foreground">snapshot_fiscal (JSON bruto)</p>
              <pre className="rounded-md border border-border bg-muted/40 p-2.5 text-[11px] font-mono overflow-x-auto max-h-48">
                {JSON.stringify(snap, null, 2)}
              </pre>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}
