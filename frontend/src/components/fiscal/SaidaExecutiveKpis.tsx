import { AlertTriangle, CheckCircle2, ShieldAlert } from 'lucide-react';
import { formatMoneyBRL } from '@/lib/numberFields';
import {
  derivarEstadoEtapasSaidaDeParams,
  type SaidaEstadoEtapasDerivado,
} from '@/lib/nfeSaidaEstadoEtapas';

export type SaidaExecutiveKpisProps = {
  estadoEtapas?: SaidaEstadoEtapasDerivado;
  statusConferencia?: string;
  pendenciasConferencia?: number;
  divergenciasFiscais?: number;
  itensSemCobertura?: number;
  statusEmissaoSefaz?: string;
  protocoloAutorizacao?: string;
  autorizada?: boolean;
  cancelada?: boolean;
  valorTotalNf: number | string;
  totalItens: number;
};

export function SaidaExecutiveKpis({
  estadoEtapas,
  statusConferencia,
  pendenciasConferencia = 0,
  divergenciasFiscais = 0,
  itensSemCobertura = 0,
  statusEmissaoSefaz,
  protocoloAutorizacao,
  autorizada,
  cancelada,
  valorTotalNf,
  totalItens,
}: SaidaExecutiveKpisProps) {
  const derivado =
    estadoEtapas ??
    derivarEstadoEtapasSaidaDeParams({
      statusConferencia,
      pendenciasConferencia,
      divergenciasFiscais,
      itensSemCobertura,
      statusEmissaoSefaz,
      protocoloAutorizacao,
      autorizadaOverride: autorizada,
      canceladaOverride: cancelada,
    });

  const { prontidao, divergenciasTotal, sefazResumo } = derivado;
  const etapaFiscal = derivado.etapas.fiscal;
  const isAutorizada = derivado.autorizada;
  const isCancelada = derivado.cancelada;

  return (
    <div
      data-testid="saida-executive-kpis"
      className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3.5 w-full min-w-0"
    >
      {/* KPI 1: Prontidão (fonte única) */}
      <div
        data-testid="saida-kpi-prontidao"
        className="rounded-lg border border-border/60 bg-muted/50 hover:bg-muted/70 transition-colors duration-200 px-3.5 py-2.5 flex flex-col justify-between min-w-0"
      >
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground leading-tight">
            Prontidão
          </span>
          <span className="text-xs font-bold text-foreground tabular-nums shrink-0">
            {prontidao.pct}%
          </span>
        </div>
        <span className="text-sm font-bold text-foreground truncate mt-0.5">{prontidao.label}</span>
        <div className="mt-1.5 h-2 w-full rounded-full bg-background/80 overflow-hidden border border-border/40">
          <div
            data-testid="saida-kpi-prontidao-bar"
            className={`h-full rounded-full transition-all duration-300 ${prontidao.corBarra}`}
            style={{ width: `${prontidao.pct}%` }}
          />
        </div>
      </div>

      {/* KPI 2: Divergência Fiscal vs Cenário Vigente (mesma derivação do stepper Fiscal) */}
      <div
        data-testid="saida-kpi-divergencias"
        title={etapaFiscal.tooltip}
        className={`rounded-lg border transition-colors duration-200 px-3.5 py-2.5 flex items-center justify-between gap-2.5 min-w-0 ${
          divergenciasTotal > 0
            ? 'border-red-300/90 bg-red-50/80 hover:bg-red-100/70 dark:border-red-900 dark:bg-red-950/40'
            : 'border-border/60 bg-muted/50 hover:bg-muted/70'
        }`}
      >
        <div className="min-w-0">
          <span className="block text-xs font-medium uppercase tracking-wide text-muted-foreground leading-tight">
            Divergência Fiscal
          </span>
          <span className="text-[11px] text-muted-foreground truncate block mt-0.5">
            {divergenciasTotal > 0 ? 'vs cenário vigente' : etapaFiscal.detalhe}
          </span>
        </div>
        <span
          data-testid="saida-kpi-divergencias-count"
          aria-label={`${divergenciasTotal} divergências fiscais`}
          className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xl font-bold tabular-nums shrink-0 ${
            divergenciasTotal > 0
              ? 'bg-red-600 text-white animate-pulse [animation-duration:2.5s]'
              : 'bg-background/80 text-foreground border border-border/60'
          }`}
        >
          {divergenciasTotal > 0 ? <AlertTriangle className="h-4 w-4" aria-hidden="true" /> : null}
          {divergenciasTotal}
        </span>
      </div>

      {/* KPI 3: Status SEFAZ (fonte única de status macro) */}
      <div
        data-testid="saida-kpi-sefaz"
        title={derivado.etapas.sefaz.tooltip}
        className="rounded-lg border border-border/60 bg-muted/50 hover:bg-muted/70 transition-colors duration-200 px-3.5 py-2.5 flex flex-col justify-between min-w-0"
      >
        <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground leading-tight">
          SEFAZ
        </span>
        <span
          className={`inline-flex items-center gap-1.5 text-sm font-bold truncate mt-1 ${
            isCancelada
              ? 'text-red-700 dark:text-red-300'
              : isAutorizada
                ? 'text-emerald-700 dark:text-emerald-300'
                : 'text-foreground'
          }`}
        >
          {isAutorizada && !isCancelada ? (
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          ) : isCancelada ? (
            <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
          ) : null}
          <span className="truncate font-mono tabular-nums">{sefazResumo}</span>
        </span>
      </div>

      {/* KPI 4: Valor Total + Qtde Itens */}
      <div
        data-testid="saida-kpi-valor"
        className="rounded-lg border border-border/60 bg-muted/50 hover:bg-muted/70 transition-colors duration-200 px-3.5 py-2.5 flex flex-col justify-between min-w-0"
      >
        <div className="flex items-center justify-between gap-1.5">
          <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground leading-tight">
            Valor NF
          </span>
          <span className="text-[11px] font-mono text-muted-foreground tabular-nums shrink-0">
            {totalItens} {totalItens === 1 ? 'item' : 'itens'}
          </span>
        </div>
        <span className="text-xl font-bold tabular-nums text-foreground truncate leading-tight mt-0.5">
          {formatMoneyBRL(valorTotalNf || 0)}
        </span>
      </div>
    </div>
  );
}
