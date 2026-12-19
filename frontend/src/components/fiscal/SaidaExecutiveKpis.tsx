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
      className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5 w-full min-w-0"
    >
      {/* KPI 1: Prontidão (fonte única) */}
      <div
        data-testid="saida-kpi-prontidao"
        className="nexus-card px-[18px] py-[18px] transition-colors duration-200 flex flex-col justify-between min-w-0"
      >
        <div className="flex items-center justify-between gap-2">
          <span className="text-[13px] font-semibold text-muted-foreground leading-tight">
            Prontidão
          </span>
          <span className="font-display text-[28px] font-bold text-nexus-petrol tabular-nums shrink-0">
            {prontidao.pct}%
          </span>
        </div>
        <span className="font-display text-[28px] font-bold text-nexus-petrol truncate mt-1">{prontidao.label}</span>
        <div className="mt-2.5 h-2.5 w-full rounded-full bg-muted overflow-hidden border border-border/40">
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
        className={`rounded-2xl border shadow-[var(--shadow-card)] transition-colors duration-200 px-[18px] py-[18px] flex items-center justify-between gap-2.5 min-w-0 ${
          divergenciasTotal > 0
            ? 'border-destructive/90 bg-card '
            : 'border-border bg-card'
        }`}
      >
        <div className="min-w-0">
          <span className="block text-[13px] font-semibold text-muted-foreground leading-tight">
            Divergência Fiscal
          </span>
          <span className="text-[13px] text-muted-foreground truncate block mt-1">
            {divergenciasTotal > 0 ? 'vs cenário vigente' : etapaFiscal.detalhe}
          </span>
        </div>
        <span
          data-testid="saida-kpi-divergencias-count"
          aria-label={`${divergenciasTotal} divergências fiscais`}
          className={`inline-flex items-center gap-1 rounded-[10px] px-2.5 py-1 font-display text-[28px] font-bold tabular-nums shrink-0 ${
            divergenciasTotal > 0
              ? 'bg-destructive text-white animate-pulse [animation-duration:2.5s]'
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
        className="nexus-card px-[18px] py-[18px] transition-colors duration-200 flex flex-col justify-between min-w-0"
      >
        <span className="text-[13px] font-semibold text-muted-foreground leading-tight">
          SEFAZ
        </span>
        <span
          className={`inline-flex items-center gap-1.5 font-display text-[28px] font-bold truncate mt-1.5 ${
            isCancelada
              ? 'text-destructive-soft-foreground '
              : isAutorizada
                ? 'text-success-soft-foreground '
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
        className="nexus-card px-[18px] py-[18px] transition-colors duration-200 flex flex-col justify-between min-w-0"
      >
        <div className="flex items-center justify-between gap-1.5">
          <span className="text-[13px] font-semibold text-muted-foreground leading-tight">
            Valor NF
          </span>
          <span className="text-[13px] font-medium text-muted-foreground tabular-nums shrink-0">
            {totalItens} {totalItens === 1 ? 'item' : 'itens'}
          </span>
        </div>
        <span className="font-display text-[28px] font-bold tabular-nums text-nexus-petrol truncate leading-tight mt-1">
          {formatMoneyBRL(valorTotalNf || 0)}
        </span>
      </div>
    </div>
  );
}
