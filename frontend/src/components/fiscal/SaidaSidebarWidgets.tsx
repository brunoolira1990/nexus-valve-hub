import {
  AlertTriangle,
  ArrowRight,
  Building2,
  Calculator,
  CheckCircle2,
  ExternalLink,
  FileText,
  Lock,
  PackageOpen,
  ShoppingBag,
  User,
} from 'lucide-react';
import { formatMoneyBRL } from '@/lib/numberFields';
import type { NFeSaidaConferenciaPayload } from '@/services/api/fiscal';

export type CenarioFiscalResumoItem = {
  item_id: number;
  descricao?: string;
  ncm?: string;
  regra_encontrada?: boolean;
  divergente?: boolean;
  origem_regra?: string;
  regra_nome?: string;
  cenario_nome?: string;
  cfop_atual?: string;
  cfop_vigente?: string;
  cst_vigente?: string;
};

export type CenarioFiscalPayload = {
  resumo?: {
    itens_verificados?: number;
    itens_com_regra_vigente?: number;
    itens_sem_cobertura?: number;
    itens_divergentes?: number;
  };
  por_item?: CenarioFiscalResumoItem[];
};

export type SaidaSidebarWidgetsProps = {
  nfeId: number;
  conf: NFeSaidaConferenciaPayload;
};

function labelFinalidade(finNfe?: string, finalidade?: string): string {
  switch (String(finNfe || '').trim()) {
    case '1':
      return 'Normal';
    case '2':
      return 'Complementar';
    case '3':
      return 'Ajuste';
    case '4':
      return 'Devolução';
    default:
      return finalidade || 'Normal';
  }
}

export function SaidaSidebarWidgets({ conf }: SaidaSidebarWidgetsProps) {
  const nfe = conf.nfe as Record<string, unknown>;
  const transporte = conf.transporte as Record<string, unknown>;
  const permissoes = conf.permissoes;
  const apresentacao = conf.apresentacao;
  const emissao = conf.emissao_sefaz;
  const difal = conf.difal;
  const cenarioFiscal = (conf as { cenario_fiscal?: CenarioFiscalPayload }).cenario_fiscal;

  const numeroExibicao =
    apresentacao?.numero_fiscal ||
    emissao?.numero_nfe ||
    conf.emissao_producao?.numero_nfe ||
    String(nfe.numero || '—');
  const serieExibicao =
    apresentacao?.serie_fiscal ||
    emissao?.serie_nfe ||
    conf.emissao_producao?.serie_nfe ||
    String(nfe.serie || '—');

  const empresaLogoUrl = String(nfe.empresa_logo_url || '');
  const clienteCnpj = String(nfe.cliente_cnpj || nfe.cliente_cpf || '');

  const protocolo =
    emissao?.nfe?.protocolo ||
    emissao?.protocolo_autorizacao ||
    conf.emissao_producao?.protocolo_autorizacao ||
    apresentacao?.protocolo_autorizacao ||
    '';

  const difalAplicavel = Boolean(
    difal?.aplicavel ||
      (difal?.uf_origem && difal?.uf_destinatario && difal.uf_origem !== difal.uf_destinatario),
  );
  const difalEntregaDivergente = Boolean(
    difal?.uf_entrega && difal?.uf_destinatario && difal.uf_entrega !== difal.uf_destinatario,
  );

  const pedidoVendaId = Number(nfe.pedido_venda_id || 0);
  const pedidoVendaNumero = String(nfe.pedido_venda_numero || apresentacao?.numero_pedido_venda || '');
  const pedidoClienteNumero = String(
    nfe.pedido_cliente_numero !== undefined
      ? (nfe.pedido_cliente_numero ?? '')
      : (apresentacao?.numero_pedido_cliente ?? ''),
  ).trim();

  const itensProblematicos = (cenarioFiscal?.por_item || []).filter(
    (item) => item.divergente || !item.regra_encontrada,
  );
  const totaisFiscais = conf.fiscal_atual?.totais || {};
  const resumoReforma = (conf.reforma_tributaria?.resumo || {}) as Record<string, unknown>;
  const itensComReforma = Number(resumoReforma.itens_com_reforma || 0);
  const statusReformaGeral = String(resumoReforma.status || '');

  const emitenteNome = String(nfe.empresa_emitente_nome || conf.emissao_producao?.emitente?.nome || '—');
  const localEntregaResumo = transporte.entrega_xLgr
    ? `${String(transporte.entrega_xLgr)}${transporte.entrega_nro ? `, ${String(transporte.entrega_nro)}` : ''}${
        transporte.entrega_xMun
          ? ` — ${String(transporte.entrega_xMun)}/${String(transporte.entrega_UF || '')}`
          : ''
      }`
    : '';

  return (
    <div className="space-y-3 text-xs" data-testid="saida-sidebar-widgets">
      {/* Widget A: DOCUMENTO — somente identidade (sem ambiente e sem Situação SEFAZ) */}
      <section
        data-testid="saida-widget-documento"
        className="rounded-lg bg-card border border-border/80 shadow-xs px-3.5 py-3"
      >
        <div className="flex items-center justify-between gap-2 pb-2 mb-2 border-b border-border/60">
          <div className="flex items-center gap-1.5 min-w-0">
            <FileText className="h-3.5 w-3.5 text-primary shrink-0" aria-hidden="true" />
            <h3 className="text-[11px] font-semibold uppercase tracking-wide text-foreground truncate">
              Documento
            </h3>
          </div>
          <span className="rounded-full bg-sky-100 text-sky-800 dark:bg-sky-950/60 dark:text-sky-200 px-2 py-0.5 text-[10px] font-semibold shrink-0">
            Saída
          </span>
        </div>

        <div className="flex items-center gap-2.5 mb-2">
          {empresaLogoUrl ? (
            <img
              src={empresaLogoUrl}
              alt="Logo do emitente"
              className="h-7 w-7 rounded border border-border object-contain bg-background p-0.5 shrink-0"
            />
          ) : (
            <div className="h-7 w-7 rounded border border-border bg-muted/60 flex items-center justify-center shrink-0">
              <Building2 className="h-3.5 w-3.5 text-muted-foreground" aria-hidden="true" />
            </div>
          )}
          <div className="min-w-0 flex-1 flex items-baseline justify-between gap-2">
            <p className="text-xs font-mono font-bold tabular-nums leading-tight text-foreground truncate" title={numeroExibicao}>
              {numeroExibicao}
            </p>
            <span className="text-[11px] font-mono text-muted-foreground shrink-0">
              Série {serieExibicao}
            </span>
          </div>
        </div>

        <dl className="space-y-1.5 text-xs">
          <div className="flex items-start justify-between gap-2.5">
            <dt className="text-muted-foreground shrink-0">Emitente</dt>
            <dd
              data-testid="sidebar-emitente-valor"
              title={emitenteNome}
              className="font-semibold text-foreground text-right leading-snug break-words line-clamp-2 min-w-0"
            >
              {emitenteNome}
            </dd>
          </div>
          <div className="flex items-baseline justify-between gap-2.5">
            <dt className="text-muted-foreground shrink-0">Emissão</dt>
            <dd className="text-right tabular-nums text-foreground">
              <span className="font-mono font-semibold">{String(nfe.data || '—')}</span>
              <span className="text-muted-foreground mx-1">·</span>
              <span className="font-medium">
                {labelFinalidade(String(nfe.fin_nfe || '1'), String(nfe.finalidade_emissao || ''))}
              </span>
            </dd>
          </div>
          <div className="flex items-start justify-between gap-2.5">
            <dt className="text-muted-foreground shrink-0">Natureza</dt>
            <dd className="font-medium text-foreground text-right leading-snug break-words line-clamp-2 min-w-0" title={String(nfe.natureza_operacao || '')}>
              {String(nfe.natureza_operacao || 'Venda de mercadoria')}
            </dd>
          </div>
          {protocolo ? (
            <div
              data-testid="sidebar-sefaz-protocolo"
              className="rounded-md border border-emerald-300/80 bg-emerald-50/90 dark:border-emerald-800 dark:bg-emerald-950/40 px-2 py-0.5 text-[10px]"
            >
              <p className="font-mono font-bold tabular-nums text-emerald-900 dark:text-emerald-200 truncate">
                nProt: {protocolo}
              </p>
            </div>
          ) : null}
          <div className="flex items-baseline justify-between gap-2">
            <dt className="text-muted-foreground shrink-0">Origem</dt>
            <dd className="text-right truncate min-w-0">
              {pedidoVendaId ? (
                <a
                  href={`/pedidos-venda/${pedidoVendaId}`}
                  target="_blank"
                  rel="noreferrer"
                  className="font-medium text-foreground underline decoration-dashed underline-offset-4 hover:text-primary transition-colors"
                >
                  Pedido {pedidoVendaNumero || `PV #${pedidoVendaId}`}
                </a>
              ) : (
                <span className="text-muted-foreground">Manual (rascunho)</span>
              )}
            </dd>
          </div>
          {pedidoClienteNumero ? (
            <div className="flex items-baseline justify-between gap-2">
              <dt className="text-muted-foreground shrink-0">Pedido cliente</dt>
              <dd
                data-testid="sidebar-pedido-cliente-valor"
                title={pedidoClienteNumero}
                className="font-mono font-semibold text-foreground truncate text-right min-w-0"
              >
                {pedidoClienteNumero}
              </dd>
            </div>
          ) : null}
        </dl>

        {permissoes.origem_comercial_travada ? (
          <div className="mt-1.5">
            <span
              data-testid="badge-origem-travada"
              aria-label="Campos comerciais bloqueados pela origem comercial"
              className="inline-flex items-center gap-1 rounded-full bg-red-100 text-red-800 dark:bg-red-950/60 dark:text-red-200 px-2 py-0.5 text-[10px] font-medium"
            >
              <Lock className="h-2.5 w-2.5 shrink-0" aria-hidden="true" />
              Campos comerciais bloqueados
            </span>
          </div>
        ) : null}
      </section>

      {/* Widget B: CLIENTE / DESTINATÁRIO (read-only) */}
      <section
        data-testid="saida-widget-destinatario"
        className="rounded-lg bg-card border border-border/80 shadow-xs px-3.5 py-3"
      >
        <div className="flex flex-wrap items-center justify-between gap-1.5 pb-2 mb-2 border-b border-border/60">
          <div className="flex items-center gap-1.5 min-w-0">
            <User className="h-3.5 w-3.5 text-primary shrink-0" aria-hidden="true" />
            <h3 className="text-[11px] font-semibold uppercase tracking-wide text-foreground leading-tight break-words">
              Destinatário
            </h3>
          </div>
          {difalAplicavel ? (
            <span
              data-testid="badge-difal-aplicavel"
              className="rounded-full bg-amber-100 text-amber-900 dark:bg-amber-950/60 dark:text-amber-200 border border-amber-300/70 px-2 py-0.5 text-[10px] font-semibold shrink-0"
            >
              DIFAL Aplicável
            </span>
          ) : null}
        </div>

        <div className="space-y-2">
          <div className="flex items-start justify-between gap-2.5">
            <div className="min-w-0">
              <p className="text-xs font-bold text-foreground leading-snug break-words line-clamp-2" title={String(nfe.cliente_nome || nfe.fornecedor_nome || '—')}>
                {String(nfe.cliente_nome || nfe.fornecedor_nome || '—')}
              </p>
              {clienteCnpj ? (
                <p className="mt-0.5 text-[11px] font-mono text-muted-foreground tabular-nums">
                  {clienteCnpj}
                </p>
              ) : null}
            </div>
            <span className="inline-flex items-center gap-1 rounded bg-muted/60 px-2 py-0.5 text-[11px] font-mono font-bold text-foreground shrink-0" title="Rota fiscal">
              <span>{difal?.uf_origem || '—'}</span>
              <ArrowRight className="h-3 w-3 text-muted-foreground" aria-hidden="true" />
              <span>{difal?.uf_destinatario || '—'}</span>
            </span>
          </div>

          {localEntregaResumo ? (
            <div className="text-[11px] leading-relaxed min-w-0">
              <span className="text-muted-foreground">Entrega: </span>
              <span className="text-foreground break-words" title={localEntregaResumo}>
                {localEntregaResumo}
              </span>
            </div>
          ) : null}

          {difal && difalEntregaDivergente ? (
            <p className="text-[10px] text-muted-foreground leading-tight">
              Entrega UF {difal.uf_entrega}:{' '}
              <span className="font-semibold text-foreground">
                {difal.endereco_entrada_fisica_confirmado ? 'Entrada física confirmada' : 'Pendente confirmação'}
              </span>
            </p>
          ) : null}
        </div>
      </section>

      {/* Widget C: PEDIDO DE VENDA (read-only) */}
      <section
        data-testid="saida-widget-pedido"
        className="rounded-lg bg-card border border-border/80 shadow-xs px-3.5 py-3"
      >
        <div className="flex items-center justify-between gap-1.5 pb-2 mb-2 border-b border-border/60">
          <div className="flex items-center gap-1.5 min-w-0">
            <ShoppingBag className="h-3.5 w-3.5 text-primary shrink-0" aria-hidden="true" />
            <h3 className="text-[11px] font-semibold uppercase tracking-wide text-foreground truncate">
              Pedido de Venda
            </h3>
          </div>
          {pedidoVendaId ? (
            <a
              href={`/pedidos-venda/${pedidoVendaId}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-[11px] font-medium text-primary hover:underline shrink-0"
              title="Ver Pedido Original"
            >
              <span className="font-mono font-semibold">{pedidoVendaNumero || `PV #${pedidoVendaId}`}</span>
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </a>
          ) : null}
        </div>

        {pedidoVendaId ? (
          <div>
            {conf.itens.length > 0 ? (
              <div className="overflow-x-auto rounded border border-border/60">
                <table className="w-full text-[11px]">
                  <thead className="bg-muted/50 text-muted-foreground">
                    <tr>
                      <th className="text-left px-2 py-0.5 font-medium">SKU</th>
                      <th className="text-right px-2 py-0.5 font-medium">Qtd</th>
                      <th className="text-right px-2 py-0.5 font-medium">Total</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/50 font-mono tabular-nums">
                    {conf.itens.slice(0, 3).map((raw, idx) => (
                      <tr key={Number(raw.item_id ?? idx)}>
                        <td className="px-2 py-0.5 truncate max-w-[90px]">
                          {String(raw.produto_codigo || `#${raw.item_id ?? idx + 1}`)}
                        </td>
                        <td className="px-2 py-0.5 text-right">{String(raw.quantidade ?? '0')}</td>
                        <td className="px-2 py-0.5 text-right">
                          {formatMoneyBRL((raw.valor_total as number | string) || 0)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="text-[11px] text-muted-foreground tabular-nums">
                {conf.itens.length} itens vinculados
              </p>
            )}
          </div>
        ) : (
          <div className="flex items-center gap-2 py-0.5 text-muted-foreground">
            <PackageOpen className="h-4 w-4 text-muted-foreground/60 shrink-0" aria-hidden="true" />
            <span className="text-[11px]">Emissão avulsa · Sem pedido associado</span>
          </div>
        )}
      </section>

      {/* Widget D: SITUAÇÃO FISCAL AGREGADA (resumo read-only, sem botões) */}
      <section
        data-testid="saida-widget-fiscal"
        className="rounded-lg bg-card border border-border/80 shadow-xs px-3.5 py-3"
      >
        <div className="flex items-center justify-between gap-2 pb-2 mb-2 border-b border-border/60">
          <div className="flex items-center gap-1.5 min-w-0">
            <Calculator className="h-3.5 w-3.5 text-primary shrink-0" aria-hidden="true" />
            <h3 className="text-[11px] font-semibold uppercase tracking-wide text-foreground truncate">
              Situação Fiscal
            </h3>
          </div>
          <span
            className={`rounded-full px-2 py-0.5 text-[10px] font-semibold shrink-0 ${
              itensComReforma > 0
                ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200'
                : 'bg-muted text-muted-foreground'
            }`}
          >
            {itensComReforma > 0
              ? 'IBS/CBS OK'
              : statusReformaGeral === 'NAO_CONFIGURADA'
                ? 'Reforma off'
                : 'Reforma pend.'}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-1.5">
          <div className="rounded border border-border/60 bg-muted/40 px-2 py-1 text-center leading-none">
            <span className="block text-[11px] font-bold font-mono tabular-nums text-foreground">
              {formatMoneyBRL(totaisFiscais.valor_icms || 0)}
            </span>
            <span className="text-[9px] uppercase tracking-wide text-muted-foreground">ICMS</span>
          </div>
          <div className="rounded border border-border/60 bg-muted/40 px-2 py-1 text-center leading-none">
            <span className="block text-[11px] font-bold font-mono tabular-nums text-foreground">
              {formatMoneyBRL(totaisFiscais.valor_ipi || 0)}
            </span>
            <span className="text-[9px] uppercase tracking-wide text-muted-foreground">IPI</span>
          </div>
          <div className="rounded border border-border/60 bg-muted/40 px-2 py-1 text-center leading-none">
            <span className="block text-[11px] font-bold font-mono tabular-nums text-foreground">
              {formatMoneyBRL(
                Number(totaisFiscais.valor_pis || 0) + Number(totaisFiscais.valor_cofins || 0),
              )}
            </span>
            <span className="text-[9px] uppercase tracking-wide text-muted-foreground">PIS / COFINS</span>
          </div>
          <div className="rounded border border-border/60 bg-muted/40 px-2 py-1 text-center leading-none">
            <span className="block text-[11px] font-bold font-mono tabular-nums text-foreground">
              {formatMoneyBRL(conf.reforma_tributaria?.totais?.total_ibs_cbs || 0)}
            </span>
            <span className="text-[9px] uppercase tracking-wide text-muted-foreground">IBS / CBS</span>
          </div>
        </div>

        {itensProblematicos.length > 0 ? (
          <p className="mt-1.5 text-[10px] font-semibold text-amber-800 dark:text-amber-300 flex items-center gap-1">
            <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
            {itensProblematicos.length} item(ns) divergente(s) ou sem regra
          </p>
        ) : (
          <p className="mt-1.5 text-[10px] text-emerald-700 dark:text-emerald-300 flex items-center gap-1">
            <CheckCircle2 className="h-3 w-3 shrink-0" aria-hidden="true" />
            Alinhado à RegraFiscalSaida vigente
          </p>
        )}
      </section>
    </div>
  );
}
