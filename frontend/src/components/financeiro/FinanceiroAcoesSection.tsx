
export type FinanceiroAcao = {
  id: string;
  label: string;
  variant?: 'primary' | 'outline' | 'destructive';
  onClick: () => void;
};

type Props = {
  principal: FinanceiroAcao[];
  secundarias: FinanceiroAcao[];
  perigosas: FinanceiroAcao[];
  onVoltar?: () => void;
  /** Lateral do detalhe (protótipo): botões empilhados em largura total. */
  variant?: 'bar' | 'side';
};

function btnClass(variant?: FinanceiroAcao['variant']) {
  if (variant === 'primary') return 'erp-btn-primary';
  if (variant === 'destructive') return 'erp-btn-outline text-destructive';
  return 'erp-btn-outline';
}

export function FinanceiroAcoesSection({ principal, secundarias, perigosas, onVoltar, variant = 'bar' }: Props) {
  if (variant === 'side') {
    const todas = [...principal, ...secundarias, ...perigosas];
    return (
      <div>
        {todas.map((acao, index) => (
          <button
            key={acao.id}
            type="button"
            className={`${index === 0 && acao.variant !== 'destructive' ? 'erp-btn-secondary' : btnClass(acao.variant)} mb-[9px] w-full justify-center`}
            onClick={acao.onClick}
          >
            {acao.label}
          </button>
        ))}
        <p className="mt-2 text-[12.5px] leading-[1.55] text-muted-foreground">
          Cada ação abre uma página própria — nada de janela por cima da tela.
        </p>
      </div>
    );
  }
  const renderGrupo = (acoes: FinanceiroAcao[], titulo?: string) => {
    if (!acoes.length) return null;
    return (
      <div className="flex flex-col gap-1.5 w-full sm:w-auto">
        {titulo ? <span className="text-[10px] uppercase tracking-wide text-muted-foreground px-0.5">{titulo}</span> : null}
        <div className="flex flex-wrap gap-2">
          {acoes.map((acao) => (
            <button
              key={acao.id}
              type="button"
              className={btnClass(acao.variant)}
              onClick={acao.onClick}
            >
              {acao.label}
            </button>
          ))}
        </div>
      </div>
    );
  };

  return (
    <div className="border-t border-border px-4 py-3 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between w-full">
      <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-end">
        {renderGrupo(principal, principal.length ? 'Principal' : undefined)}
        {renderGrupo(secundarias, secundarias.length ? 'Outras ações' : undefined)}
        {renderGrupo(perigosas, perigosas.length ? 'Ações sensíveis' : undefined)}
      </div>
      {onVoltar ? (
        <button type="button" className="erp-btn-outline sm:ml-auto" onClick={onVoltar}>
          Voltar
        </button>
      ) : null}
    </div>
  );
}
