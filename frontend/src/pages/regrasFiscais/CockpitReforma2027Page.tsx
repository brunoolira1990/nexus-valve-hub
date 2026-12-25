import { useCallback, useMemo } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Calculator, FileInput, FileOutput, Info } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import {
  CockpitReforma2027Panel,
  type CockpitSimularParams,
  type SubAbaCockpit,
} from '@/components/fiscal/reforma2027/CockpitReforma2027Panel';

const SECOES_VALIDAS: readonly SubAbaCockpit[] = [
  'calendario',
  'catalogos',
  'aliquotas',
  'regras',
];

const CockpitReforma2027Page = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const secaoInicial = useMemo<SubAbaCockpit>(() => {
    const raw = (searchParams.get('secao') || '').trim().toLowerCase() as SubAbaCockpit;
    return SECOES_VALIDAS.includes(raw) ? raw : 'calendario';
  }, [searchParams]);

  const handleSubAbaChange = useCallback(
    (aba: SubAbaCockpit) => {
      setSearchParams({ secao: aba }, { replace: true });
    },
    [setSearchParams],
  );

  const handleSimularContexto = useCallback(
    (params: CockpitSimularParams) => {
      const qs = new URLSearchParams();
      if (params.direcao) qs.set('direcao', params.direcao);
      if (params.data_operacao) qs.set('data_operacao', params.data_operacao);
      if (params.uf_origem) qs.set('uf_origem', params.uf_origem);
      if (params.uf_destino) qs.set('uf_destino', params.uf_destino);
      if (params.ncm) qs.set('ncm', params.ncm.replace(/\D/g, ''));
      const query = qs.toString();
      navigate(query ? `/regras-fiscais/simulador?${query}` : '/regras-fiscais/simulador');
    },
    [navigate],
  );

  return (
    <div className="space-y-4">
      <PageHeader
        title="Painel da reforma tributária (2027 em diante)"
        description="Gerencie calendários de transição, catálogos oficiais CST/cClassTrib, alíquotas versionadas (CBS/IBS/IS/ICMS UF) e regras estruturadas com auditoria."
        badges={
          <span className="erp-badge-info text-[10px]">
            Camada 2027+ · 100% versionada em banco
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
              to="/regras-fiscais/simulador"
              className="erp-btn-primary erp-btn-sm inline-flex items-center gap-1.5"
            >
              <Calculator className="h-4 w-4" />
              Simulador da reforma tributária
            </Link>
          </div>
        }
      />

      <div
        className="flex items-start gap-2 rounded border border-border bg-muted/20 px-3 py-2 text-xs text-muted-foreground"
        data-testid="banner-contexto-cockpit"
      >
        <Info className="h-4 w-4 text-primary shrink-0 mt-0.5" />
        <p>
          Esta camada controla exclusivamente parâmetros versionados da{' '}
          <strong>Reforma Tributária (2027–2033+)</strong> sem alterar as emissões e conferências de
          2026. Em qualquer vigência ou regra estruturada, use <strong>Simular</strong> para testar o
          efeito no cálculo da reforma ou <strong>Auditoria</strong> para inspecionar o histórico de
          alterações.
        </p>
      </div>

      <CockpitReforma2027Panel
        initialSubAba={secaoInicial}
        onSubAbaChange={handleSubAbaChange}
        onSimularContexto={handleSimularContexto}
        onAbrirRegraSaida={(regraId) => navigate(`/regras-fiscais/saida/regras/${regraId}`)}
      />
    </div>
  );
};

export default CockpitReforma2027Page;
