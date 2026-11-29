import { useRef } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, ClipboardCheck, FileText, Save } from 'lucide-react';
import { FormShell } from '@/components/layout/FormShell';
import {
  NFeSaidaConferenciaPanel,
  type NFeSaidaConferenciaActions,
} from '@/components/fiscal/NFeSaidaConferenciaPanel';

const NFeSaidaConferenciaPage = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const actionsRef = useRef<NFeSaidaConferenciaActions | null>(null);
  const nfeId = Number(id);

  if (!Number.isInteger(nfeId) || nfeId <= 0) {
    return (
      <FormShell
        titulo="NF-e Saída"
        subtitulo="Identificador inválido"
        onVoltar={() => navigate('/nfe-saida')}
      >
        <div className="rounded-lg border border-border bg-card p-6 text-sm text-muted-foreground">
          NF-e de saída não encontrada.
        </div>
      </FormShell>
    );
  }

  return (
    <FormShell
      titulo={`NF-e Saída #${nfeId}`}
      subtitulo="Conferência, validação fiscal e emissão SEFAZ"
      onVoltar={() => navigate('/nfe-saida')}
      mostrarRail={false}
    >
      <div
        className="flex flex-col rounded-lg border border-border bg-background overflow-hidden min-h-[calc(100vh-14rem)]"
        data-testid="nfe-saida-cockpit-layout"
      >
        {/* Zona 1 — Header Executivo (sticky top, 80px) */}
        <header
          data-testid="nfe-saida-cockpit-header"
          className="sticky top-0 z-30 min-h-[80px] lg:h-[80px] bg-background/95 backdrop-blur-sm border-b border-border px-4 py-3 flex flex-wrap items-center justify-between gap-3"
        >
          <div className="flex items-center gap-3 min-w-0">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-primary/10 text-primary">
              <FileText className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <h2 className="text-base font-semibold leading-tight text-foreground truncate">
                NF-e Saída #{nfeId}
              </h2>
              <p className="text-xs text-muted-foreground truncate">
                Cockpit de conferência e emissão
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              className="erp-btn-outline erp-btn-sm"
              onClick={() => navigate('/nfe-saida')}
            >
              <ArrowLeft className="h-3.5 w-3.5 mr-1 inline" />
              Voltar
            </button>
            <button
              type="button"
              className="erp-btn-outline erp-btn-sm"
              onClick={() => actionsRef.current?.validar()}
            >
              <ClipboardCheck className="h-3.5 w-3.5 mr-1 inline" />
              Validar
            </button>
            <button
              type="button"
              className="erp-btn-primary erp-btn-sm"
              onClick={() => actionsRef.current?.salvar()}
            >
              <Save className="h-3.5 w-3.5 mr-1 inline" />
              Salvar
            </button>
          </div>
        </header>

        {/* Zonas 2 e 3 — Sidebar (280px) + Main (flex-1) */}
        <div className="flex flex-1 flex-col lg:flex-row min-h-0">
          {/* Zona 2 — Sidebar Contextual (280px, overflow-y-auto) */}
          <aside
            data-testid="nfe-saida-cockpit-sidebar"
            className="w-full lg:w-[280px] shrink-0 overflow-y-auto border-b lg:border-b-0 lg:border-r border-border bg-muted/20 p-4"
          >
            <div className="rounded-lg border border-dashed border-border bg-card/60 p-4 space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Contexto da NF-e
              </p>
              <p className="text-xs text-muted-foreground leading-relaxed">
                Painel contextual reservado para resumo do destinatário, origem comercial,
                indicadores fiscais e atalhos rápidos nas próximas fases.
              </p>
            </div>
          </aside>

          {/* Zona 3 — Área de Trabalho Principal (flex-1, overflow-y-auto) */}
          <section
            data-testid="nfe-saida-cockpit-main"
            className="flex-1 min-w-0 overflow-y-auto p-4"
          >
            <NFeSaidaConferenciaPanel
              key={nfeId}
              nfeId={nfeId}
              actionsRef={actionsRef}
              onClose={() => navigate('/nfe-saida')}
            />
          </section>
        </div>
      </div>
    </FormShell>
  );
};

export default NFeSaidaConferenciaPage;
