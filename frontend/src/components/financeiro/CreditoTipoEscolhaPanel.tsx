import { FINANCEIRO_ACTION_LABELS } from '@/lib/financeiroUi';

type Props = {
  open: boolean;
  onClose: () => void;
  onEscolher: (tipo: 'CLIENTE' | 'FORNECEDOR') => void;
};

export function CreditoTipoEscolhaPanel({ open, onClose, onEscolher }: Props) {
  return open ? (<section aria-label={FINANCEIRO_ACTION_LABELS.novoCredito} className="nexus-card space-y-4 p-[var(--card-padding)]"><h2 className="text-base font-semibold text-foreground">{FINANCEIRO_ACTION_LABELS.novoCredito}</h2>
      <p className="text-sm text-muted-foreground mb-4">Tipo do crédito</p>
      <div className="flex flex-col gap-2">
        <button
          type="button"
          className="erp-btn-outline w-full justify-center"
          onClick={() => {
            onEscolher('CLIENTE');
            onClose();
          }}
        >
          Cliente
        </button>
        <button
          type="button"
          className="erp-btn-outline w-full justify-center"
          onClick={() => {
            onEscolher('FORNECEDOR');
            onClose();
          }}
        >
          Fornecedor
        </button>
      </div>
    </section>) : null;
}
