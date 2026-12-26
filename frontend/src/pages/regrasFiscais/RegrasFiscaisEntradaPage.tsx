import { useMemo } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Calculator, FileOutput, Info, Scale } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { RegrasFiscaisEntradaTab } from '@/components/RegrasFiscaisEntradaTab';

const RegrasFiscaisEntradaPage = () => {
  const [searchParams] = useSearchParams();

  const entradaPrefill = useMemo(
    () => ({
      cfop: searchParams.get('cfop') || searchParams.get('cfop_origem') || undefined,
      cfop_origem: searchParams.get('cfop_origem') || searchParams.get('cfop') || undefined,
      ncm: searchParams.get('ncm') || undefined,
      uf_origem: searchParams.get('uf_origem') || undefined,
      uf_destino: searchParams.get('uf_destino') || undefined,
      tipo_operacao_fiscal: searchParams.get('tipo_operacao_fiscal') || undefined,
      movimenta_estoque:
        searchParams.get('movimenta_estoque') === '0'
          ? false
          : searchParams.get('movimenta_estoque') === '1'
            ? true
            : undefined,
    }),
    [searchParams],
  );

  const autoOpenNew = searchParams.get('nova') === '1';

  const simuladorEntradaUrl = useMemo(() => {
    const qs = new URLSearchParams({ direcao: 'ENTRADA' });
    if (entradaPrefill.uf_origem) qs.set('uf_origem', entradaPrefill.uf_origem.toUpperCase());
    if (entradaPrefill.uf_destino) qs.set('uf_destino', entradaPrefill.uf_destino.toUpperCase());
    if (entradaPrefill.ncm) qs.set('ncm', entradaPrefill.ncm.replace(/\D/g, ''));
    return `/regras-fiscais/simulador?${qs.toString()}`;
  }, [entradaPrefill.ncm, entradaPrefill.uf_destino, entradaPrefill.uf_origem]);

  const temPrefill = Boolean(
    autoOpenNew || entradaPrefill.cfop || entradaPrefill.ncm || entradaPrefill.uf_origem,
  );

  return (
    <div className="space-y-4">
      <PageHeader
        title="Regras Fiscais de Entrada"
        description="Configure cenários, escopos e validações fiscais para classificação de XMLs recebidos (NF-e e CT-e) na conferência."
        badges={
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="erp-badge-info text-[10px]">Fluxo vigente 2026 · XML NF-e / CT-e</span>
            {temPrefill ? (
              <span className="erp-badge-secondary text-[10px]" data-testid="badge-prefill-entrada">
                Pré-preenchido via conferência
              </span>
            ) : null}
          </div>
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
              to={simuladorEntradaUrl}
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
              data-testid="link-simular-entrada"
            >
              <Calculator className="h-4 w-4" />
              Simular Entrada (2027+)
            </Link>
            <Link
              to="/regras-fiscais/reforma-2027?secao=regras"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <Scale className="h-4 w-4" />
              Reforma 2027+
            </Link>
          </div>
        }
      />

      <div
        className="flex items-start gap-2 rounded border border-border bg-muted/20 px-3 py-2 text-xs text-muted-foreground"
        data-testid="banner-contexto-entrada"
      >
        <Info className="h-4 w-4 text-primary shrink-0 mt-0.5" />
        <p>
          As regras de entrada validam o <strong>XML recebido de fornecedores e transportadoras</strong>{' '}
          (CFOP, ICMS/ST, IPI, PIS/COFINS e efeitos de estoque/financeiro). Para simular impactos de
          crédito IBS/CBS a partir de 2027 ou consultar vigências oficiais, utilize o{' '}
          <Link to={simuladorEntradaUrl} className="text-primary underline">
            Simulador da reforma (entrada)
          </Link>{' '}
          ou o{' '}
          <Link to="/regras-fiscais/reforma-2027" className="text-primary underline">
            Painel da reforma tributária (2027 em diante)
          </Link>
          .
        </p>
      </div>

      <RegrasFiscaisEntradaTab
        autoOpenNew={autoOpenNew}
        prefill={entradaPrefill}
        cenarioIdInicial={Number(searchParams.get('cenario')) || undefined}
        escopoIdInicial={Number(searchParams.get('escopo')) || undefined}
      />
    </div>
  );
};

export default RegrasFiscaisEntradaPage;
