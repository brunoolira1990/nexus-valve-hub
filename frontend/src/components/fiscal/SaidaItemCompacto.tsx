import { AlertTriangle, CheckCircle2, ChevronRight, Lock } from 'lucide-react';
import { formatMoneyBRL } from '@/lib/numberFields';
import { cn } from '@/lib/utils';
import type { CenarioFiscalResumoItem } from '@/components/fiscal/SaidaSidebarWidgets';

export type SaidaItemView = {
  id: number;
  item_id: number;
  n_item?: number;
  produto_id?: number;
  produto_codigo?: string;
  descricao?: string;
  complemento_descricao?: string;
  ncm?: string;
  cfop?: string;
  unidade?: string;
  quantidade?: string | number;
  valor_unitario?: string | number;
  desconto?: string | number;
  valor_total?: string | number;
  corrida_numero?: string;
  pedido_cliente_numero?: string;
  pedido_cliente_numero_editavel?: string;
  pedido_cliente_item?: string;
  pedido_cliente_item_editavel?: string;
  observacao_item?: string;
  informacao_adicional_item?: string;
  status_fiscal?: string;
  status_reforma?: string;
  reforma_configurada?: boolean;
  reforma_diagnostico?: string;
  reforma_tributaria?: Record<string, unknown>;
  cenario_vigente?: {
    regra_id?: number | null;
    regra_nome?: string;
    cenario_nome?: string;
    cfop_vigente?: string;
    cst_vigente?: string;
    encontrada?: boolean;
  };
  fiscal_atual?: {
    ncm?: string;
    icms?: Record<string, unknown>;
    ipi?: Record<string, unknown>;
    pis?: Record<string, unknown>;
    cofins?: Record<string, unknown>;
    origem_regra?: string;
    snapshot_fiscal?: Record<string, unknown>;
  };
  fiscal_alertas?: string[];
};

export type SaidaItemCompactoProps = {
  item: SaidaItemView;
  cenarioItem?: CenarioFiscalResumoItem;
  expanded: boolean;
  origemComercialTravada: boolean;
  zebraIndex?: number;
  onToggleExpand: () => void;
  children?: React.ReactNode;
};

export function SaidaItemCompacto({
  item,
  cenarioItem,
  expanded,
  origemComercialTravada,
  zebraIndex = 0,
  onToggleExpand,
  children,
}: SaidaItemCompactoProps) {
  const icms = item.fiscal_atual?.icms || {};
  const cstIcms = String(icms.cst_icms || icms.csosn || '—');
  const reforma = item.reforma_tributaria || {};
  const cClassTrib = String(reforma.classificacao_tributaria || reforma.c_class_trib || '');

  const divergente = Boolean(cenarioItem?.divergente);
  const semRegra = cenarioItem ? !cenarioItem.regra_encontrada : false;

  const situacaoBadge = semRegra
    ? {
        label: 'Sem regra',
        className: 'bg-red-100 text-red-800 border-red-300/80 dark:bg-red-950/60 dark:text-red-200 dark:border-red-900',
        alerta: true,
      }
    : divergente
      ? {
          label: 'Divergente',
          className:
            'bg-amber-100 text-amber-900 border-amber-300/80 dark:bg-amber-950/60 dark:text-amber-200 dark:border-amber-800',
          alerta: true,
        }
      : {
          label: 'Alinhado',
          className:
            'bg-emerald-100 text-emerald-800 border-emerald-300/80 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-900',
          alerta: false,
        };

  return (
    <div
      data-testid={`saida-item-row-${item.item_id}`}
      className={cn(
        'border-b border-border last:border-b-0 transition-colors duration-150',
        zebraIndex % 2 === 1 ? 'bg-muted/30' : 'bg-transparent',
        (divergente || semRegra) && 'bg-amber-50/40 dark:bg-amber-950/15',
      )}
    >
      <div
        role="button"
        tabIndex={0}
        aria-expanded={expanded}
        onClick={onToggleExpand}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            onToggleExpand();
          }
        }}
        className={cn(
          'relative w-full py-2.5 pr-4 flex flex-col md:flex-row md:items-center gap-2 md:gap-3 hover:bg-accent/50 transition-colors duration-150 cursor-pointer text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring',
          origemComercialTravada ? 'pl-8' : 'pl-3',
        )}
      >
        {origemComercialTravada ? (
          <span
            title="Item herdado do Pedido de Venda — campos comerciais bloqueados"
            aria-label="Item com campos comerciais bloqueados"
            className="absolute left-2.5 top-1/2 -translate-y-1/2 opacity-60 text-red-700 dark:text-red-300"
            data-testid={`saida-item-lock-${item.item_id}`}
          >
            <Lock className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
        ) : null}

        {/* Código + Descrição */}
        <div className="flex items-center gap-2 min-w-0 flex-1">
          <span className="text-muted-foreground shrink-0">
            <ChevronRight
              className={cn(
                'h-4 w-4 transition-transform duration-200',
                expanded && 'rotate-90 text-primary',
              )}
              aria-hidden="true"
            />
          </span>

          <div className="flex items-center gap-2 min-w-0 flex-1">
            {item.produto_codigo ? (
              <span className="font-mono text-xs font-semibold text-primary shrink-0">
                {item.produto_codigo}
              </span>
            ) : null}
            <span
              className="font-medium text-xs sm:text-sm text-foreground line-clamp-1"
              title={item.descricao}
            >
              {item.descricao || `Item #${item.item_id}`}
            </span>
          </div>
        </div>

        {/* Badges de tributação encostados às colunas numéricas (sem vão morto) */}
        <div
          data-testid={`saida-item-badges-${item.item_id}`}
          className="flex flex-wrap items-center md:justify-end gap-1.5 pl-6 md:pl-0 shrink-0 md:w-[240px] lg:w-[270px]"
        >
          <span className="rounded-md px-1.5 py-0.5 text-[10px] font-mono bg-secondary text-secondary-foreground">
            CFOP {item.cfop || '—'}
          </span>
          <span className="rounded-md px-1.5 py-0.5 text-[10px] font-mono bg-secondary text-secondary-foreground">
            CST {cstIcms}
          </span>
          {cClassTrib ? (
            <span className="rounded-md px-1.5 py-0.5 text-[10px] font-mono bg-sky-100 text-sky-900 dark:bg-sky-950/60 dark:text-sky-200">
              UB14 {cClassTrib}
            </span>
          ) : null}
          <span
            className={cn(
              'inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[10px] font-semibold',
              situacaoBadge.className,
            )}
          >
            {situacaoBadge.alerta ? (
              <AlertTriangle className="h-2.5 w-2.5" aria-hidden="true" />
            ) : (
              <CheckCircle2 className="h-2.5 w-2.5" aria-hidden="true" />
            )}
            {situacaoBadge.label}
          </span>
        </div>

        {/* Colunas numéricas compactas (cards empilhados no mobile, alinhadas à direita no desktop) */}
        <div className="grid grid-cols-3 md:flex md:items-center gap-2 md:gap-3 pl-6 md:pl-0 text-left md:text-right shrink-0">
          <div className="md:w-20">
            <span className="block text-[10px] uppercase tracking-wide text-muted-foreground md:hidden">
              Qtd
            </span>
            <span className="text-xs font-mono tabular-nums font-medium text-foreground">
              {String(item.quantidade ?? '0')} {item.unidade || 'UN'}
            </span>
          </div>
          <div className="md:w-24">
            <span className="block text-[10px] uppercase tracking-wide text-muted-foreground md:hidden">
              Vlr Unit
            </span>
            <span className="text-xs font-mono tabular-nums font-medium text-muted-foreground">
              {formatMoneyBRL(item.valor_unitario || 0)}
            </span>
          </div>
          <div className="md:w-24 text-right">
            <span className="block text-[10px] uppercase tracking-wide text-muted-foreground md:hidden">
              Total
            </span>
            <span className="text-sm font-mono tabular-nums font-bold text-foreground">
              {formatMoneyBRL(item.valor_total || 0)}
            </span>
          </div>
        </div>
      </div>

      {expanded && children ? (
        <div className="border-t border-border/70 bg-muted/15 px-3 sm:px-4 pb-3.5 pt-2.5">{children}</div>
      ) : null}
    </div>
  );
}
