import { useEffect, useRef, type ReactNode } from 'react';
import { AlertTriangle, ArrowLeft } from 'lucide-react';
import { NexusButton } from '@/components/nexus';

export interface InlineConfirmation {
  title: string;
  message: ReactNode;
  confirmLabel: string;
  destructive?: boolean;
  loading?: boolean;
  onConfirm: () => void;
}

/**
 * Confirmação em seção dedicada dentro da própria página (Lote 3).
 * Usada quando a ação depende do estado ainda não salvo do formulário
 * (ex.: aplicar dados técnicos, trocar NF-e, emitir CQ): navegar para outra
 * rota perderia o preenchimento. Sem overlay; foco inicial em Voltar.
 */
export function InlineConfirmationSection({
  confirmation,
  onCancel,
}: {
  confirmation: InlineConfirmation | null;
  onCancel: () => void;
}) {
  const cancelRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (confirmation) cancelRef.current?.focus();
  }, [confirmation]);

  if (!confirmation) return null;

  return (
    <section
      aria-label={confirmation.title}
      className="nexus-card space-y-3 border-warning/50 p-6"
    >
      <div className="flex gap-3">
        <AlertTriangle
          className={`mt-0.5 h-5 w-5 shrink-0 ${confirmation.destructive ? 'text-destructive' : 'text-warning'}`}
          aria-hidden
        />
        <div>
          <h2 className="font-display text-[15px] font-semibold text-nexus-petrol">{confirmation.title}</h2>
          <div className="mt-1 text-sm text-muted-foreground">{confirmation.message}</div>
        </div>
      </div>
      <div className="flex flex-col-reverse gap-2 border-t border-border pt-3 sm:flex-row sm:justify-between">
        <NexusButton ref={cancelRef} type="button" variant="outline" disabled={confirmation.loading} onClick={onCancel}>
          <ArrowLeft className="h-4 w-4" aria-hidden />
          Voltar
        </NexusButton>
        <NexusButton
          type="button"
          variant={confirmation.destructive ? 'destructive' : 'primary'}
          disabled={confirmation.loading}
          onClick={confirmation.onConfirm}
        >
          {confirmation.confirmLabel}
        </NexusButton>
      </div>
    </section>
  );
}
