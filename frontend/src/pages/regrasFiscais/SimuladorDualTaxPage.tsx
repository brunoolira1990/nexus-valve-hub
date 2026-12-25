import { useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft, FileInput, FileOutput, Scale, X } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import {
  AuditoriaReformaSecao,
  type AuditoriaReformaAlvo,
} from '@/components/fiscal/reforma2027/AuditoriaReformaSecao';
import {
  SimuladorDualTaxPanel,
  type SimuladorDualTaxPrefill,
} from '@/components/fiscal/reforma2027/SimuladorDualTaxPanel';

const SimuladorDualTaxPage = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const [auditoriaAlvo, setAuditoriaAlvo] = useState<AuditoriaReformaAlvo | null>(null);

  const initialPrefill = useMemo<SimuladorDualTaxPrefill>(() => {
    const dir = (searchParams.get('direcao') || '').toUpperCase();
    return {
      direcao: dir === 'ENTRADA' ? 'ENTRADA' : dir === 'SAIDA' ? 'SAIDA' : undefined,
      data_operacao: searchParams.get('data_operacao')?.trim() || undefined,
      uf_origem: searchParams.get('uf_origem')?.trim().toUpperCase() || undefined,
      uf_destino: searchParams.get('uf_destino')?.trim().toUpperCase() || undefined,
      ncm: searchParams.get('ncm')?.replace(/\D/g, '') || undefined,
    };
  }, [searchParams]);

  const temContextoUrl = Boolean(
    initialPrefill.direcao ||
      initialPrefill.data_operacao ||
      initialPrefill.uf_origem ||
      initialPrefill.uf_destino ||
      initialPrefill.ncm,
  );

  const prefillKey = [
    initialPrefill.direcao || '',
    initialPrefill.data_operacao || '',
    initialPrefill.uf_origem || '',
    initialPrefill.uf_destino || '',
    initialPrefill.ncm || '',
  ].join('|');

  return (
    <div className="space-y-4">
      <PageHeader
        title="Simulador da reforma tributária (2027 em diante)"
        description="Simule cenários tributários lado a lado (2026–2033+) com trilha de decisão, vigências e memória de cálculo auditável."
        badges={
          <span className="erp-badge-info text-[10px]">
            Somente leitura · Transição 2026 → 2033+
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
              to="/regras-fiscais/saida"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <FileOutput className="h-4 w-4" />
              Regras de Saída
            </Link>
            <Link
              to="/regras-fiscais/entrada"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <FileInput className="h-4 w-4" />
              Regras de Entrada
            </Link>
            <Link
              to="/regras-fiscais/reforma-2027"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <Scale className="h-4 w-4" />
              Painel da reforma tributária (2027 em diante)
            </Link>
          </div>
        }
      />

      {temContextoUrl ? (
        <div
          className="flex flex-wrap items-center justify-between gap-2 rounded border border-primary/30 bg-primary/5 px-3 py-2 text-xs"
          data-testid="banner-contexto-simulador"
        >
          <span className="text-muted-foreground">
            Contexto carregado via navegação:{' '}
            <strong className="font-mono text-foreground">
              {[
                initialPrefill.direcao ? `Direção ${initialPrefill.direcao}` : null,
                initialPrefill.data_operacao ? `Data ${initialPrefill.data_operacao}` : null,
                initialPrefill.uf_origem || initialPrefill.uf_destino
                  ? `UF ${initialPrefill.uf_origem || '*'}→${initialPrefill.uf_destino || '*'}`
                  : null,
                initialPrefill.ncm ? `NCM ${initialPrefill.ncm}` : null,
              ]
                .filter(Boolean)
                .join(' · ')}
            </strong>
          </span>
          <button
            type="button"
            className="erp-btn-ghost erp-btn-sm inline-flex items-center gap-1 text-[11px]"
            onClick={() => setSearchParams({})}
          >
            <X className="h-3 w-3" />
            Limpar filtros da URL
          </button>
        </div>
      ) : null}

      <SimuladorDualTaxPanel
        key={prefillKey}
        initialPrefill={initialPrefill}
        onAbrirRegraSaida={(regraId) => navigate(`/regras-fiscais/saida/regras/${regraId}`)}
        onAbrirCockpit={(secao) =>
          navigate(
            secao ? `/regras-fiscais/reforma-2027?secao=${secao}` : '/regras-fiscais/reforma-2027',
          )
        }
        onAbrirAuditoria={(alvo) => setAuditoriaAlvo(alvo)}
      />

      <AuditoriaReformaSecao alvo={auditoriaAlvo} onClose={() => setAuditoriaAlvo(null)} />
    </div>
  );
};

export default SimuladorDualTaxPage;
