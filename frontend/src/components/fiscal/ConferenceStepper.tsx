import {
  Calculator,
  CheckCircle2,
  DollarSign,
  Lock,
  Truck,
  Warehouse,
} from 'lucide-react';

export type CockpitEtapaId = 'recepcao' | 'fiscal' | 'estoque' | 'financeiro';
export type CockpitEtapaStatus = 'concluido' | 'atual' | 'bloqueado';

export type ConferenceStepperProps = {
  recepcaoConcluida: boolean;
  recepcaoPendencias: number;
  fiscalConcluido: boolean;
  fiscalPendencias: number;
  estoqueAplicado: boolean;
  estoquePendencias?: number;
  financeiroGerado: boolean;
  onSelectEtapa: (etapa: CockpitEtapaId) => void;
};

type EtapaConfig = {
  id: CockpitEtapaId;
  label: string;
  curto: string;
  status: CockpitEtapaStatus;
  pendencias: number;
  tooltip: string;
};

function getIcon(id: CockpitEtapaId) {
  switch (id) {
    case 'recepcao':
      return Truck;
    case 'fiscal':
      return Calculator;
    case 'estoque':
      return Warehouse;
    case 'financeiro':
      return DollarSign;
  }
}

function getButtonClasses(status: CockpitEtapaStatus): string {
  switch (status) {
    case 'concluido':
      return 'border-success/90 bg-success-soft text-success-soft-foreground hover:bg-success-soft   ';
    case 'atual':
      return 'border-warning/60 bg-warning-soft text-warning-soft-foreground hover:bg-warning-soft ring-1 ring-warning   ';
    case 'bloqueado':
      return 'border-border/70 bg-muted/40 text-muted-foreground hover:bg-muted/60';
  }
}

export function ConferenceStepper({
  recepcaoConcluida,
  recepcaoPendencias,
  fiscalConcluido,
  fiscalPendencias,
  estoqueAplicado,
  estoquePendencias = 0,
  financeiroGerado,
  onSelectEtapa,
}: ConferenceStepperProps) {
  const statusRecepcao: CockpitEtapaStatus = recepcaoConcluida ? 'concluido' : 'atual';
  const statusFiscal: CockpitEtapaStatus = fiscalConcluido ? 'concluido' : 'atual';
  const estoquePendenciasAtivas = estoqueAplicado ? 0 : estoquePendencias;
  const statusEstoque: CockpitEtapaStatus = estoqueAplicado
    ? 'concluido'
    : fiscalConcluido || estoquePendenciasAtivas > 0
      ? 'atual'
      : 'bloqueado';
  const statusFinanceiro: CockpitEtapaStatus = financeiroGerado
    ? 'concluido'
    : estoqueAplicado
      ? 'atual'
      : 'bloqueado';

  const etapas: EtapaConfig[] = [
    {
      id: 'recepcao',
      label: 'Recepção',
      curto: 'Recepção',
      status: statusRecepcao,
      pendencias: recepcaoPendencias,
      tooltip: recepcaoConcluida
        ? 'Recepção concluída (fornecedor e data de entrada ok)'
        : `Recepção pendente (${recepcaoPendencias} pendência${recepcaoPendencias === 1 ? '' : 's'})`,
    },
    {
      id: 'fiscal',
      label: 'Vinculação/Fiscal',
      curto: 'Fiscal',
      status: statusFiscal,
      pendencias: fiscalPendencias,
      tooltip: fiscalConcluido
        ? 'Vinculação e decisão fiscal concluídas'
        : `Fiscal • ${fiscalPendencias} pendente${fiscalPendencias === 1 ? '' : 's'}`,
    },
    {
      id: 'estoque',
      label: 'Estoque',
      curto: 'Estoque',
      status: statusEstoque,
      pendencias: estoquePendenciasAtivas,
      tooltip: estoqueAplicado
        ? 'Estoque físico aplicado'
        : estoquePendenciasAtivas > 0
          ? `Estoque • ${estoquePendenciasAtivas} ${estoquePendenciasAtivas === 1 ? 'pendência' : 'pendências'} (corrida/equivalência)`
          : statusEstoque === 'bloqueado'
            ? 'Bloqueado até Vinculação/Fiscal estar concluído'
            : 'Pronto para aplicar estoque',
    },
    {
      id: 'financeiro',
      label: 'Financeiro',
      curto: 'Financeiro',
      status: statusFinanceiro,
      pendencias: 0,
      tooltip: financeiroGerado
        ? 'Financeiro gerado'
        : statusFinanceiro === 'bloqueado'
          ? 'Bloqueado até o estoque ser aplicado'
          : 'Liberado para gerar financeiro',
    },
  ];

  return (
    <nav
      aria-label="Etapas da conferência"
      data-testid="conference-stepper"
      className="min-w-0"
    >
      <ol className="flex items-center gap-1.5">
        {etapas.map((etapa, idx) => {
          const Icone = getIcon(etapa.id);
          return (
            <li key={etapa.id} className="flex items-center gap-1.5 min-w-0">
              <button
                type="button"
                onClick={() => onSelectEtapa(etapa.id)}
                title={etapa.tooltip}
                aria-label={etapa.tooltip}
                data-testid={`cockpit-step-${etapa.id}`}
                data-status={etapa.status}
                className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-1.5 text-[11px] font-medium transition-colors whitespace-nowrap ${getButtonClasses(etapa.status)}`}
              >
                <span className="relative inline-flex items-center justify-center shrink-0">
                  <Icone className="h-3.5 w-3.5" />
                  {etapa.status === 'atual' ? (
                    <span
                      className="absolute -right-1 -top-1 h-1.5 w-1.5 rounded-full bg-warning animate-pulse"
                      aria-hidden="true"
                    />
                  ) : null}
                </span>
                {/* Em <lg encolhe para ícone + tooltip; em >=lg exibe rótulo e contador */}
                <span className="hidden lg:inline">
                  {etapa.pendencias > 0
                    ? etapa.id === 'estoque'
                      ? `${etapa.curto} • ${etapa.pendencias} ${etapa.pendencias === 1 ? 'pendência' : 'pendências'}`
                      : `${etapa.curto} • ${etapa.pendencias}`
                    : etapa.label}
                </span>
                {etapa.pendencias > 0 ? (
                  <span className="lg:hidden rounded-full bg-warning-soft px-1 text-[9px] font-bold text-warning-soft-foreground ">
                    {etapa.pendencias}
                  </span>
                ) : null}
                {etapa.status === 'concluido' ? (
                  <CheckCircle2 className="hidden xl:inline h-3 w-3 text-success-soft-foreground shrink-0" />
                ) : etapa.status === 'bloqueado' ? (
                  <Lock className="hidden xl:inline h-3 w-3 opacity-70 shrink-0" />
                ) : null}
              </button>
              {idx < etapas.length - 1 ? (
                <span className="hidden xl:inline text-muted-foreground/50 text-[10px]" aria-hidden="true">
                  →
                </span>
              ) : null}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
