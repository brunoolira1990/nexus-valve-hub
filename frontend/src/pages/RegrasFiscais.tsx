import { useMemo } from 'react';
import { Link, Navigate, useSearchParams } from 'react-router-dom';
import {
  ArrowUpRight,
  Calculator,
  FileInput,
  FileOutput,
  Layers,
  Scale,
} from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { ChecklistFiscalMinimo } from '@/components/fiscal/ChecklistFiscalMinimo';
import { RegrasFiscaisEntradaTab } from '@/components/RegrasFiscaisEntradaTab';

type CardCentral = {
  id: 'saida' | 'entrada' | 'legado' | 'simulador' | 'reforma-2027';
  titulo: string;
  badge: string;
  descricao: string;
  to: string;
  icon: typeof FileOutput;
};

const CARDS_OPERACAO_2026: readonly CardCentral[] = [
  {
    id: 'saida',
    titulo: 'Regras de Saída',
    badge: 'NF-e Saída & Propostas',
    descricao:
      'Cenários, escopos por NCM/produto, matriz por UF/CFOP, vigências e vínculo com a Reforma 2027+.',
    to: '/regras-fiscais/saida',
    icon: FileOutput,
  },
  {
    id: 'entrada',
    titulo: 'Regras de Entrada',
    badge: 'XML NF-e / CT-e',
    descricao:
      'Classificação e validação de documentos recebidos na conferência de entrada e fretes.',
    to: '/regras-fiscais/entrada',
    icon: FileInput,
  },
  {
    id: 'legado',
    titulo: 'Regras Legadas',
    badge: 'Legado 2026',
    descricao:
      'Tabela legada de propostas e formação de preço preservada durante a transição para Saída.',
    to: '/regras-fiscais/legado',
    icon: Layers,
  },
];

const CARDS_REFORMA_2027: readonly CardCentral[] = [
  {
    id: 'simulador',
    titulo: 'Simulador da reforma tributária (2027 em diante)',
    badge: 'Multi-Ano 2026–2033+',
    descricao:
      'Comparativo lado a lado entre regime atual e IBS/CBS/IS com trilha de decisão e memória auditável.',
    to: '/regras-fiscais/simulador',
    icon: Calculator,
  },
  {
    id: 'reforma-2027',
    titulo: 'Painel da reforma tributária (2027 em diante)',
    badge: 'Vigências & Catálogos',
    descricao:
      'Calendário de transição, catálogos CST/cClassTrib, alíquotas versionadas e regras IBS/CBS/IS.',
    to: '/regras-fiscais/reforma-2027',
    icon: Scale,
  },
];

function HubCard({ item }: { item: CardCentral }) {
  const Icon = item.icon;
  return (
    <Link
      to={item.to}
      data-testid={`hub-link-${item.id}`}
      className="erp-card group flex flex-col justify-between gap-3 p-4 transition-colors hover:border-primary/50 hover:bg-primary/5"
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="inline-flex h-9 w-9 items-center justify-center rounded-md bg-primary/10 text-primary">
            <Icon className="h-4 w-4" />
          </span>
          <span className="erp-badge-secondary text-[10px]">{item.badge}</span>
        </div>
        <ArrowUpRight className="h-4 w-4 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-primary" />
      </div>
      <div>
        <h3 className="text-sm font-semibold leading-tight text-foreground">{item.titulo}</h3>
        <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{item.descricao}</p>
      </div>
    </Link>
  );
}

const RegrasFiscais = () => {
  const [searchParams] = useSearchParams();
  const abaParam = (searchParams.get('aba') || '').trim().toLowerCase();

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

  // Compatibilidade direta para deep-links antigos via ?aba=...
  if (abaParam === 'saida') {
    return <Navigate to="/regras-fiscais/saida" replace />;
  }
  if (abaParam === 'legado') {
    return <Navigate to="/regras-fiscais/legado" replace />;
  }
  if (abaParam === 'simulador') {
    return <Navigate to="/regras-fiscais/simulador" replace />;
  }
  if (abaParam === 'reforma2027') {
    return <Navigate to="/regras-fiscais/reforma-2027" replace />;
  }

  const entradaQuery = new URLSearchParams(searchParams);
  entradaQuery.delete('aba');
  const entradaDedicatedUrl = entradaQuery.toString()
    ? `/regras-fiscais/entrada?${entradaQuery.toString()}`
    : '/regras-fiscais/entrada';

  return (
    <div className="space-y-5">
      <PageHeader
        title="Regras Fiscais"
        actions={
          <Link to="/regras-fiscais/nova" className="erp-btn-primary erp-btn-sm">
            Nova regra fiscal
          </Link>
        }
        description="Central de navegação para as páginas dedicadas de Regras Fiscais (fluxos vigentes de 2026 e camada versionada da Reforma Tributária 2027+)."
      />

      <ChecklistFiscalMinimo />

      {abaParam === 'entrada' ? (
        <section className="space-y-3" data-testid="compat-entrada-container">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded border border-border bg-muted/20 px-3 py-2 text-xs">
            <span className="text-muted-foreground">
              Atalho de classificação de entrada aberto com compatibilidade retroativa.
            </span>
            <div className="flex flex-wrap items-center gap-2">
              <Link to={entradaDedicatedUrl} className="erp-btn-primary erp-btn-sm">
                Abrir na página dedicada de Entrada
              </Link>
              <Link to="/regras-fiscais" className="erp-btn-outline erp-btn-sm">
                Voltar para Central
              </Link>
            </div>
          </div>
          <RegrasFiscaisEntradaTab
            autoOpenNew={searchParams.get('nova') === '1'}
            prefill={entradaPrefill}
          />
        </section>
      ) : (
        <div className="space-y-6" data-testid="central-regras-fiscais-atalhos">
          <section aria-label="Regras fiscais da operação vigente (2026)" className="space-y-3">
            <div>
              <h2 className="text-sm font-semibold text-foreground">
                Operação Fiscal Vigente (2026)
              </h2>
              <p className="text-xs text-muted-foreground">
                Regras operacionais de emissão de NF-e saída, conferência de XMLs de entrada e
                tabela legada de propostas.
              </p>
            </div>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
              {CARDS_OPERACAO_2026.map((item) => (
                <HubCard key={item.id} item={item} />
              ))}
            </div>
          </section>

          <section aria-label="Reforma Tributária 2027+" className="space-y-3">
            <div>
              <h2 className="text-sm font-semibold text-foreground">
                Reforma Tributária (2027–2033+)
              </h2>
              <p className="text-xs text-muted-foreground">
                Simulação ano a ano da reforma, calendário de transição, catálogos oficiais e
                alíquotas versionadas sem impactar 2026.
              </p>
            </div>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {CARDS_REFORMA_2027.map((item) => (
                <HubCard key={item.id} item={item} />
              ))}
            </div>
          </section>
        </div>
      )}
    </div>
  );
};

export default RegrasFiscais;
