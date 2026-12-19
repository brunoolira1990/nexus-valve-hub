import { useRef, type ReactNode } from 'react';
import { ArrowLeft, PanelRight } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { NexusButton } from '@/components/nexus';
import { StatusPipeline, type StatusStep } from '@/components/layout/StatusPipeline';
import { cn } from '@/lib/utils';

export interface FormShellAction {
  label: string;
  onClick: () => void;
  variant?: 'primary' | 'default' | 'outline';
  loading?: boolean;
  icon?: ReactNode;
}

export interface FormShellProps {
  titulo: string;
  subtitulo?: string;
  /**
   * Aceito por compatibilidade com a spec da sprint, mas ignorado de propósito:
   * o breadcrumb da página é responsabilidade do MainLayout (breadcrumbMap + Header),
   * e renderizá-lo aqui duplicava a trilha sob a barra de breadcrumb do shell.
   */
  breadcrumbs?: Array<{ label: string; path?: string }>;
  pipeline?: {
    steps: StatusStep[];
    currentKey: string;
    onChange?: (key: string) => void;
    /**
     * Leitura do pipeline separada da leitura da tela. Em documento (Sprint 3.18) o
     * rail de status é exibição — as transições reais continuam pelos endpoints —
     * mas as ações do cabeçalho têm de continuar visíveis. Campo omitido herda o
     * `somenteLeitura` do shell, que é o comportamento de todas as telas da 3.13-3.16.
     */
    somenteLeitura?: boolean;
  };
  acoesPrincipais?: FormShellAction[];
  acoesSecundarias?: FormShellAction[];
  onVoltar?: () => void;
  somenteLeitura?: boolean;
  /** Formulário (coluna esquerda, ~70%). */
  children: ReactNode;
  /** Chatter/painel (coluna direita em lg+; no mobile, seção no fluxo abaixo do formulário). */
  rail?: ReactNode;
  /** Default: true quando `rail` é fornecido. */
  mostrarRail?: boolean;
  /** Badges de contexto (status, empresa, ambiente fiscal). */
  meta?: ReactNode;
}

/**
 * Shell universal de telas de edição no padrão Odoo:
 * cabeçalho (título + ações + banda de pipeline opcional) fluindo no topo do
 * conteúdo, formulário à esquerda e rail de chatter/painel à direita.
 * Nada aqui reescreve PageHeader ou StatusPipeline; o shell apenas os embrulha
 * no layout de duas colunas que nenhuma tela tinha até a Sprint 3.13.
 */
export function FormShell({
  titulo,
  subtitulo,
  pipeline,
  acoesPrincipais = [],
  acoesSecundarias = [],
  onVoltar,
  somenteLeitura = false,
  children,
  rail,
  mostrarRail = rail != null,
  meta,
}: FormShellProps) {
  const railRef = useRef<HTMLElement>(null);

  const acaoPrincipal = acoesPrincipais[0];
  /** No mobile o cabeçalho rola para fora da tela: a ação principal vira um rodapé fixo. */
  const temRodapeMobile = !somenteLeitura && acaoPrincipal != null;

  const acoes = (
    <div className="flex flex-wrap items-center gap-2">
      {onVoltar && (
        <NexusButton
          type="button"
          variant="outline"
          onClick={onVoltar}
          data-testid="form-shell-voltar"
        >
          <ArrowLeft className="h-4 w-4 mr-2" />
          Voltar
        </NexusButton>
      )}
      {!somenteLeitura &&
        acoesSecundarias.map((acao) => (
          <NexusButton
            key={acao.label}
            type="button"
            variant="outline"
            onClick={acao.onClick}
          >
            {acao.icon}
            {acao.label}
          </NexusButton>
        ))}
      {!somenteLeitura &&
        acoesPrincipais.map((acao) => (
          <NexusButton
            key={acao.label}
            type="button"
            // 'primary' no contrato do FormShell; a variante do shadcn chama-se 'default'.
            variant={acao.variant === 'primary' || !acao.variant ? 'default' : acao.variant}
            loading={acao.loading}
            onClick={acao.onClick}
          >
            {acao.icon}
            {acao.label}
          </NexusButton>
        ))}
    </div>
  );

  return (
    <div data-testid="form-shell" className="w-full">
      {/*
        O shell NÃO usa sticky: quem rola é o <main> do MainLayout e a barra de
        breadcrumb (Header) já fica pinada fora dele. O segundo sticky embrulhando o
        PageHeader colidia com o space-y do PageContainer e jogava o título para baixo.
        O breadcrumb do registro pertence ao MainLayout (breadcrumbMap), não ao PageHeader.
      */}
      <div data-testid="form-shell-header">
        <PageHeader title={titulo} description={subtitulo} badges={meta} actions={acoes} />
        {pipeline && (
          <div
            data-testid="form-shell-pipeline"
            className="-mt-2 border-t border-border/60 pt-3"
          >
            <StatusPipeline
              steps={pipeline.steps}
              currentKey={pipeline.currentKey}
              onChange={pipeline.onChange}
              somenteLeitura={pipeline.somenteLeitura ?? somenteLeitura}
            />
          </div>
        )}
      </div>

      {mostrarRail && rail && (
        <button
          type="button"
          data-testid="form-shell-rail-toggle"
          onClick={() => {
            if (typeof railRef.current?.scrollIntoView === 'function') {
              railRef.current.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }
          }}
          className="lg:hidden mb-4 inline-flex items-center gap-2 rounded-full bg-nexus-blue px-4 py-2.5 text-sm font-semibold text-white shadow-lg"
        >
          <PanelRight className="h-4 w-4" />
          Painel
        </button>
      )}

      <div
        className={cn(
          'flex flex-col items-stretch gap-6 lg:flex-row lg:items-start',
          temRodapeMobile ? 'pb-24 lg:pb-6' : 'pb-6',
        )}
      >
        <div data-testid="form-shell-content" className="min-w-0 flex-1">
          {children}
        </div>

        {mostrarRail && rail && (
          <aside
            ref={railRef}
            data-testid="form-shell-rail"
            aria-label="Painel"
            className="w-full shrink-0 scroll-mt-24 border-t border-border pt-4 lg:sticky lg:top-4 lg:max-h-[calc(100vh-6rem)] lg:w-80 lg:self-start lg:overflow-y-auto lg:border-l lg:border-t-0 lg:pl-4 lg:pt-0"
          >
            {rail}
          </aside>
        )}
      </div>

      {/*
        Rodapé mobile: em <lg o cabeçalho (e com ele a ação principal) rola para fora da
        tela, então a ação principal fica numa barra inferior do fluxo da página.
      */}
      {temRodapeMobile && (
        <div
          data-testid="form-shell-rodape-mobile"
          className="lg:hidden fixed bottom-0 left-0 right-0 z-50 border-t bg-background px-4 py-3 shadow-lg"
        >
          <NexusButton
            type="button"
            variant={
              acaoPrincipal.variant === 'primary' || !acaoPrincipal.variant ? 'default' : acaoPrincipal.variant
            }
            loading={acaoPrincipal.loading}
            onClick={acaoPrincipal.onClick}
            className="w-full"
            data-testid="form-shell-acao-principal-mobile"
          >
            {acaoPrincipal.icon}
            {acaoPrincipal.label}
          </NexusButton>
        </div>
      )}
    </div>
  );
}
