import { useEffect, useRef, useState, type ReactNode } from 'react';
import { AlertTriangle, ArrowRight } from 'lucide-react';

import {
  badgeClassSituacaoDecisaoFiscal,
  labelSituacaoDecisaoFiscal,
  tooltipSituacaoDecisaoFiscal,
} from '@/components/fiscal/FiscalDecisaoGrid';
import {
  StatusDerivadoBadge,
  type StatusDerivadoResultado,
} from '@/components/fiscal/StatusDerivadoBadge';
import type { SituacaoDecisaoFiscal } from '@/types';

export type AbaDetalhesItem = 'resumo' | 'fiscal' | 'erp' | 'tecnicos';

type AbaDef = {
  id: AbaDetalhesItem;
  label: string;
};

export type ItemConferenciaDetalhesTabsProps = {
  itemId: number;
  situacaoFiscal: SituacaoDecisaoFiscal;
  motivoRevisao?: string;
  pendenciaCriticaFiscal: boolean;
  pendenciaCriticaEstoque?: boolean;
  statusDerivado?: StatusDerivadoResultado;
  forcarAbaFiscalToken?: number;
  modoTecnico: boolean;
  resumoChave: {
    ncm: string;
    cfop: string;
    cstIcms: string;
  };
  origemResumo: ReactNode;
  conteudoFiscal: ReactNode;
  conteudoErp: ReactNode;
  conteudoTecnico: ReactNode;
};

export function ItemConferenciaDetalhesTabs({
  itemId,
  situacaoFiscal,
  motivoRevisao = '',
  pendenciaCriticaFiscal,
  pendenciaCriticaEstoque = false,
  statusDerivado,
  forcarAbaFiscalToken = 0,
  modoTecnico,
  resumoChave,
  origemResumo,
  conteudoFiscal,
  conteudoErp,
  conteudoTecnico,
}: ItemConferenciaDetalhesTabsProps) {
  const [abaAtiva, setAbaAtiva] = useState<AbaDetalhesItem>(() =>
    pendenciaCriticaFiscal ? 'fiscal' : 'resumo',
  );
  const usuarioEscolheuAbaRef = useRef(false);
  const painelFiscalRef = useRef<HTMLDivElement | null>(null);

  const abas: AbaDef[] = [
    { id: 'resumo', label: 'Resumo' },
    { id: 'fiscal', label: 'Dados Fiscais' },
    { id: 'erp', label: 'Vínculo ERP / Estoque' },
    ...(modoTecnico ? [{ id: 'tecnicos' as const, label: 'Técnicos' }] : []),
  ];

  // Se o modo técnico for desligado enquanto o usuário estava em "Técnicos", volta para Resumo.
  useEffect(() => {
    if (!modoTecnico && abaAtiva === 'tecnicos') {
      setAbaAtiva('resumo');
    }
  }, [modoTecnico, abaAtiva]);

  // Se houver pendência fiscal crítica (REVISAO_NECESSARIA ou AMBIGUIDADE), abre direto em "Dados Fiscais"
  // e rola suavemente até o alerta.
  useEffect(() => {
    if (!pendenciaCriticaFiscal) return;
    if (!usuarioEscolheuAbaRef.current) {
      setAbaAtiva('fiscal');
    }
    const timer = window.setTimeout(() => {
      const alvo =
        document.querySelector(`[data-testid="aviso-revisao-necessaria-${itemId}"]`) ??
        document.querySelector(`[data-testid="btn-resolver-conflito-${itemId}"]`) ??
        painelFiscalRef.current;
      if (alvo && typeof alvo.scrollIntoView === 'function') {
        alvo.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }, 60);
    return () => window.clearTimeout(timer);
  }, [pendenciaCriticaFiscal, itemId]);

  // Quando o botão global Salvar/Finalizar redireciona para a primeira pendência fiscal, abre na aba Fiscal.
  useEffect(() => {
    if (forcarAbaFiscalToken > 0) {
      setAbaAtiva('fiscal');
    }
  }, [forcarAbaFiscalToken]);

  const selecionarAba = (proxima: AbaDetalhesItem) => {
    usuarioEscolheuAbaRef.current = true;
    setAbaAtiva(proxima);
  };

  const temAlertaFiscal =
    pendenciaCriticaFiscal || situacaoFiscal === 'PENDENTE_DECISAO';

  return (
    <div
      className="px-4 pb-4 space-y-3"
      data-testid={`item-tabs-container-${itemId}`}
    >
      {/* Navegação responsiva: dropdown simples em telas <768px */}
      <div className="md:hidden space-y-2">
        {statusDerivado ? (
          <div className="flex items-center justify-between gap-2">
            <span className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
              Status do item
            </span>
            <StatusDerivadoBadge
              status={statusDerivado}
              testId={`tab-status-derivado-mobile-${itemId}`}
              compact
            />
          </div>
        ) : null}
        <label className="sr-only" htmlFor={`select-aba-item-${itemId}`}>
          Selecionar seção do item
        </label>
        <div className="flex items-center gap-2">
          <span className="text-xs text-muted-foreground shrink-0">Ver:</span>
          <select
            id={`select-aba-item-${itemId}`}
            data-testid={`select-aba-item-${itemId}`}
            className="erp-select h-8 text-xs flex-1"
            value={abaAtiva}
            onChange={(e) => selecionarAba(e.target.value as AbaDetalhesItem)}
          >
            {abas.map((aba) => (
              <option key={aba.id} value={aba.id}>
                {aba.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Navegação em abas horizontais com underline ativo (>=768px) + Badge Derivado no topo */}
      <div className="hidden md:flex items-center justify-between gap-3 border-b border-border">
        <div
          role="tablist"
          aria-label="Detalhes do item da conferência"
          className="flex items-center gap-5"
        >
          {abas.map((aba) => {
            const ativa = abaAtiva === aba.id;
            return (
              <button
                key={aba.id}
                type="button"
                role="tab"
                aria-selected={ativa}
                data-testid={`tab-${aba.id}-${itemId}`}
                onClick={() => selecionarAba(aba.id)}
                className={`relative -mb-px pb-2 pt-1 text-xs font-medium transition-colors duration-150 border-b-2 inline-flex items-center gap-1.5 ${
                  ativa
                    ? 'border-primary text-primary font-semibold'
                    : 'border-transparent text-muted-foreground hover:text-foreground hover:border-border'
                }`}
              >
                <span>{aba.label}</span>
                {aba.id === 'fiscal' && temAlertaFiscal ? (
                  <span
                    className={`inline-block h-1.5 w-1.5 rounded-full ${
                      pendenciaCriticaFiscal ? 'bg-red-500' : 'bg-amber-500'
                    }`}
                    title={
                      pendenciaCriticaFiscal
                        ? motivoRevisao || 'Pendência fiscal crítica'
                        : 'Decisão fiscal pendente'
                    }
                  />
                ) : null}
                {aba.id === 'erp' && pendenciaCriticaEstoque ? (
                  <span
                    data-testid={`tab-erp-alerta-${itemId}`}
                    className="inline-block h-1.5 w-1.5 rounded-full bg-amber-500"
                    title="Pendência de detalhamento de estoque (corrida/equivalência)"
                  />
                ) : null}
              </button>
            );
          })}
        </div>
        {statusDerivado ? (
          <div className="pb-1.5 shrink-0">
            <StatusDerivadoBadge
              status={statusDerivado}
              testId={`tab-status-derivado-${itemId}`}
              compact
            />
          </div>
        ) : null}
      </div>

      {/* Conteúdo da aba ativa */}
      <div className="min-w-0 transition-opacity duration-150">
        {abaAtiva === 'resumo' ? (
          <div
            role="tabpanel"
            data-testid={`tabpanel-resumo-${itemId}`}
            className="space-y-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-border/80 bg-card p-3">
              <div className="space-y-2 min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                    Situação Fiscal:
                  </span>
                  <span
                    className={badgeClassSituacaoDecisaoFiscal(situacaoFiscal)}
                    title={tooltipSituacaoDecisaoFiscal(situacaoFiscal, motivoRevisao)}
                    data-testid={`resumo-tab-situacao-${itemId}`}
                  >
                    {pendenciaCriticaFiscal ? <AlertTriangle className="h-3 w-3" /> : null}
                    {labelSituacaoDecisaoFiscal(situacaoFiscal)}
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2 max-w-md">
                  <div className="rounded border border-border/60 bg-muted/20 px-2.5 py-1.5">
                    <div className="text-[10px] uppercase text-muted-foreground">NCM</div>
                    <div className="font-mono text-xs font-semibold text-foreground" data-testid={`resumo-ncm-${itemId}`}>
                      {resumoChave.ncm}
                    </div>
                  </div>
                  <div className="rounded border border-border/60 bg-muted/20 px-2.5 py-1.5">
                    <div className="text-[10px] uppercase text-muted-foreground">CFOP Entrada</div>
                    <div className="font-mono text-xs font-semibold text-foreground" data-testid={`resumo-cfop-${itemId}`}>
                      {resumoChave.cfop}
                    </div>
                  </div>
                  <div className="rounded border border-border/60 bg-muted/20 px-2.5 py-1.5">
                    <div className="text-[10px] uppercase text-muted-foreground">CST ICMS</div>
                    <div className="font-mono text-xs font-semibold text-foreground" data-testid={`resumo-cst-${itemId}`}>
                      {resumoChave.cstIcms}
                    </div>
                  </div>
                </div>
              </div>
              <button
                type="button"
                className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5 shrink-0"
                onClick={() => selecionarAba('fiscal')}
                data-testid={`btn-ir-para-fiscal-${itemId}`}
              >
                <span>Ir para Fiscal</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
            <div className="rounded-md border border-border/60 p-3 space-y-2 text-xs">
              <h4 className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                Origem (NF-e XML)
              </h4>
              {origemResumo}
            </div>
          </div>
        ) : null}

        {abaAtiva === 'fiscal' ? (
          <div
            ref={painelFiscalRef}
            role="tabpanel"
            data-testid={`tabpanel-fiscal-${itemId}`}
            className="min-w-0 space-y-2"
          >
            {conteudoFiscal}
          </div>
        ) : null}

        {abaAtiva === 'erp' ? (
          <div
            role="tabpanel"
            data-testid={`tabpanel-erp-${itemId}`}
            className="min-w-0 space-y-3"
          >
            {conteudoErp}
          </div>
        ) : null}

        {abaAtiva === 'tecnicos' && modoTecnico ? (
          <div
            role="tabpanel"
            data-testid={`tabpanel-tecnicos-${itemId}`}
            className="min-w-0 space-y-3"
          >
            {conteudoTecnico}
          </div>
        ) : null}
      </div>
    </div>
  );
}
