import { Link } from 'react-router-dom';
import { AlertTriangle, ArrowLeft, ArrowRight, Calculator, Scale } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { RegrasFiscaisLegadoTab } from '@/components/RegrasFiscaisLegadoTab';

const RegrasFiscaisLegadoPage = () => {
  return (
    <div className="space-y-4">
      <PageHeader
        title="Regras Fiscais Legadas"
        description="Tabela legada (`RegraFiscal`) consumida por propostas e formação de preço de 2026 até a migração completa para Cenários de Saída."
        badges={
          <span className="erp-badge-warning text-[10px]" data-testid="badge-fluxo-legado">
            Legado 2026 · Propostas / Pricing
          </span>
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/regras-fiscais"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <ArrowLeft className="h-4 w-4" />
              Central de Regras
            </Link>
            <Link
              to="/regras-fiscais/simulador"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <Calculator className="h-4 w-4" />
              Simulador da reforma tributária
            </Link>
            <Link
              to="/regras-fiscais/reforma-2027"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <Scale className="h-4 w-4" />
              Reforma tributária 2027 em diante
            </Link>
            <Link
              to="/regras-fiscais/saida"
              className="erp-btn-primary erp-btn-sm inline-flex items-center gap-1.5"
            >
              Ir para Regras de Saída
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        }
      />

      <div
        className="flex items-start gap-2 rounded border border-warning/30 bg-warning-soft px-3 py-2 text-xs text-warning-soft-foreground "
        data-testid="banner-transicao-legado"
      >
        <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
        <p>
          <strong>Fluxo legado preservado:</strong> mantenha estas regras apenas para sustentar a
          precificação de propostas de 2026. Novas regras versionadas por vigência devem ser
          estruturadas em{' '}
          <Link to="/regras-fiscais/saida" className="underline font-medium">
            Regras de Saída
          </Link>{' '}
          e os parâmetros de IBS/CBS/IS no{' '}
          <Link to="/regras-fiscais/reforma-2027" className="underline font-medium">
            Painel da reforma tributária (2027 em diante)
          </Link>
          .
        </p>
      </div>

      <RegrasFiscaisLegadoTab />
    </div>
  );
};

export default RegrasFiscaisLegadoPage;
