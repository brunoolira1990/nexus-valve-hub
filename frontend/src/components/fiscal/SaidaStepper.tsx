import * as TooltipPrimitive from '@radix-ui/react-tooltip';
import {
  AlertCircle,
  Calculator,
  CheckCircle2,
  ClipboardCheck,
  DollarSign,
  Send,
} from 'lucide-react';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import {
  SAIDA_ETAPA_TO_TAB,
  SAIDA_TAB_TO_ETAPA,
  derivarEstadoEtapasSaida,
  derivarEstadoEtapasSaidaDeParams,
  type SaidaDocumentoTabId,
  type SaidaEtapaConfig,
  type SaidaEtapaId,
  type SaidaEtapaStatus,
  type SaidaEstadoEtapasDerivado,
  type SaidaEstadoEtapasParams,
} from '@/lib/nfeSaidaEstadoEtapas';

export {
  SAIDA_ETAPA_TO_TAB,
  SAIDA_TAB_TO_ETAPA,
  derivarEstadoEtapasSaida,
  type SaidaDocumentoTabId,
  type SaidaEtapaConfig,
  type SaidaEtapaId,
  type SaidaEtapaStatus,
  type SaidaEstadoEtapasDerivado,
};

export type SaidaStepperProps = SaidaEstadoEtapasParams & {
  estadoEtapas?: SaidaEstadoEtapasDerivado;
  activeEtapa?: SaidaEtapaId | null;
  onSelectEtapa: (etapa: SaidaEtapaId) => void;
};

export function derivarEstadosSaidaStepper(params: SaidaEstadoEtapasParams): SaidaEtapaConfig[] {
  return derivarEstadoEtapasSaidaDeParams(params).lista;
}

function getIcon(id: SaidaEtapaId) {
  switch (id) {
    case 'conferencia':
      return ClipboardCheck;
    case 'fiscal':
      return Calculator;
    case 'sefaz':
      return Send;
    case 'financeiro':
      return DollarSign;
  }
}

function getButtonClasses(status: SaidaEtapaStatus): string {
  switch (status) {
    case 'concluido':
      return 'border-success/90 bg-success-soft text-success-soft-foreground hover:bg-success-soft opacity-95 hover:opacity-100   ';
    case 'atual':
      return 'border-warning/60 bg-warning-soft text-warning-soft-foreground hover:bg-warning-soft ring-2 ring-warning scale-[1.02] opacity-100 shadow-xs   ';
    case 'pendente':
      return 'border-border/80 bg-muted/40 text-muted-foreground hover:bg-muted/70 opacity-85 hover:opacity-100';
    case 'erro':
      return 'border-destructive/90 bg-destructive-soft text-destructive-soft-foreground hover:bg-destructive-soft opacity-95 hover:opacity-100   ';
  }
}

export function SaidaStepper({
  estadoEtapas,
  activeEtapa,
  onSelectEtapa,
  ...params
}: SaidaStepperProps) {
  const derivado = estadoEtapas ?? derivarEstadoEtapasSaidaDeParams(params);
  const etapas = derivado.lista;
  const etapaAtual = etapas.find((e) => e.status === 'atual') ?? etapas[0];
  const etapaSelecionada: SaidaEtapaId | null =
    activeEtapa !== undefined ? activeEtapa : etapaAtual.id;

  return (
    <nav aria-label="Etapas da NF-e de saída" data-testid="saida-stepper" className="min-w-0">
      {/* Mobile (<sm): seletor rápido de etapa */}
      <div className="sm:hidden flex items-center gap-2">
        <label className="sr-only" htmlFor="saida-stepper-mobile-select">
          Ir para etapa da NF-e
        </label>
        <select
          id="saida-stepper-mobile-select"
          data-testid="saida-stepper-mobile-select"
          value={etapaSelecionada ?? etapaAtual.id}
          onChange={(e) => onSelectEtapa(e.target.value as SaidaEtapaId)}
          className="erp-select text-[15px] font-semibold min-w-[180px]"
        >
          {etapas.map((etapa) => (
            <option key={etapa.id} value={etapa.id}>
              Etapa: {etapa.label} ({etapa.detalhe})
            </option>
          ))}
        </select>
      </div>

      {/* Tablet/Desktop (>=sm): linha completa com tooltips via Portal (z-[60], sem clipping) */}
      <TooltipProvider delayDuration={180}>
        <ol className="hidden sm:flex flex-wrap items-center gap-2.5">
          {etapas.map((etapa, idx) => {
            const Icone = getIcon(etapa.id);
            const isSelecionada = etapaSelecionada === etapa.id;
            return (
              <li key={etapa.id} className="flex items-center gap-2 min-w-0 shrink-0">
                <Tooltip>
                  <TooltipTrigger asChild>
                    <button
                      type="button"
                      onClick={() => onSelectEtapa(etapa.id)}
                      aria-label={etapa.tooltip}
                      aria-current={isSelecionada ? 'step' : undefined}
                      data-testid={`saida-step-${etapa.id}`}
                      data-status={etapa.status}
                      data-active={isSelecionada ? 'true' : 'false'}
                      data-tooltip={etapa.tooltip}
                      className={`inline-flex min-h-[46px] items-center gap-2.5 rounded-[10px] border px-4 py-2.5 text-[15px] font-semibold transition-all duration-200 whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 ${getButtonClasses(etapa.status)} ${
                        isSelecionada
                          ? 'ring-2 ring-primary ring-offset-1 opacity-100 shadow-sm'
                          : ''
                      }`}
                    >
                      <span className="relative inline-flex items-center justify-center shrink-0">
                        <Icone className="h-5 w-5 xl:h-6 xl:w-6" aria-hidden="true" />
                        {etapa.status === 'atual' ? (
                          <span
                            className="absolute -right-1 -top-1 h-2 w-2 rounded-full bg-warning animate-pulse"
                            aria-hidden="true"
                          />
                        ) : null}
                      </span>

                      <span className="hidden lg:inline leading-none">{etapa.label}</span>

                      {etapa.contador > 0 ? (
                        <span
                          aria-label={`${etapa.contador} pendências em ${etapa.label}`}
                          className="inline-flex items-center justify-center min-w-[22px] h-[22px] rounded-full bg-destructive px-1.5 text-[12.5px] font-bold text-white tabular-nums"
                        >
                          {etapa.contador}
                        </span>
                      ) : null}

                      {etapa.status === 'concluido' ? (
                        <CheckCircle2
                          className="hidden xl:inline h-4 w-4 text-success-soft-foreground shrink-0"
                          aria-hidden="true"
                        />
                      ) : etapa.status === 'erro' ? (
                        <AlertCircle
                          className="hidden xl:inline h-4 w-4 text-destructive-soft-foreground shrink-0"
                          aria-hidden="true"
                        />
                      ) : null}
                    </button>
                  </TooltipTrigger>
                  <TooltipPrimitive.Portal>
                    <TooltipContent
                      side="bottom"
                      align="center"
                      sideOffset={6}
                      collisionPadding={12}
                      className="z-[60] max-w-xs text-[13.5px] font-medium pointer-events-none"
                    >
                      {etapa.tooltip}
                    </TooltipContent>
                  </TooltipPrimitive.Portal>
                </Tooltip>

                {idx < etapas.length - 1 ? (
                  <span
                    className="hidden xl:inline text-muted-foreground/50 text-[15px] select-none"
                    aria-hidden="true"
                  >
                    →
                  </span>
                ) : null}
              </li>
            );
          })}
        </ol>
      </TooltipProvider>
    </nav>
  );
}
