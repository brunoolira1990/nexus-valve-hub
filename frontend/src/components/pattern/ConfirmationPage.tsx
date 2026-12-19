import { useEffect, useRef, type ReactNode } from 'react';
import { AlertTriangle, Check, Trash2 } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { NexusButton } from '@/components/nexus';
import { FormField } from '@/components/nexus/FormField';
import { TextareaInput } from '@/components/nexus/inputs';
import { cn } from '@/lib/utils';

export interface ConfirmationPageProps {
  title: string;
  description?: string;
  recordTitle?: ReactNode;
  recordDescription?: ReactNode;
  consequences?: ReactNode[];
  details?: ReactNode;
  justification?: {
    label?: string;
    value: string;
    onChange: (value: string) => void;
    required?: boolean;
    minLength?: number;
    placeholder?: string;
    error?: string;
  };
  confirmLabel: string;
  cancelLabel?: string;
  destructive?: boolean;
  loading?: boolean;
  error?: string | null;
  onConfirm: () => void | Promise<void>;
  onCancel: () => void;
  className?: string;
}

/**
 * Confirmação em página dedicada, nas duas anatomias do protótipo:
 * - simples (excluir, sair, baixa): caixa central de 560px, ícone grande em
 *   círculo, texto centrado e botões centrados;
 * - com justificativa/detalhes (cancelar NF-e, CC-e): cartão de formulário
 *   de 760px com aviso laranja, resumo do registro e justificativa.
 * Em ação destrutiva o foco inicial fica em Voltar, nunca em confirmar.
 */
export function ConfirmationPage({
  title,
  description,
  recordTitle,
  recordDescription,
  consequences = [],
  details,
  justification,
  confirmLabel,
  cancelLabel = 'Voltar',
  destructive = false,
  loading = false,
  error,
  onConfirm,
  onCancel,
  className,
}: ConfirmationPageProps) {
  const cancelRef = useRef<HTMLButtonElement>(null);
  const justificationError =
    justification?.error ??
    (justification?.required && justification.value.trim().length < (justification.minLength ?? 1)
      ? `Informe a justificativa${justification.minLength ? ` com pelo menos ${justification.minLength} caracteres` : ''}.`
      : undefined);
  const confirmDisabled = loading || Boolean(justification?.required && justificationError);
  const formVariant = Boolean(justification || details);

  useEffect(() => {
    if (destructive) cancelRef.current?.focus();
  }, [destructive]);

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (!confirmDisabled) void onConfirm();
  };

  const actions = (
    <div className={cn('nexus-form-actions', formVariant ? '' : 'justify-center border-0 pt-2')}>
      <NexusButton
        type="submit"
        variant={destructive ? 'destructive' : 'primary'}
        loading={loading}
        disabled={confirmDisabled}
      >
        {confirmLabel}
      </NexusButton>
      <NexusButton ref={cancelRef} type="button" variant="outline" onClick={onCancel} disabled={loading}>
        {cancelLabel}
      </NexusButton>
    </div>
  );

  const errorBox = error ? (
    <p role="alert" className="rounded-[10px] border border-destructive/30 bg-destructive-soft px-3.5 py-2.5 text-left text-sm text-destructive-soft-foreground">
      {error}
    </p>
  ) : null;

  if (!formVariant) {
    return (
      <form className={cn('nexus-center-box', className)} onSubmit={submit}>
        <div
          className={cn(
            'big-ic',
            destructive ? 'bg-destructive-soft text-destructive' : 'bg-success-soft text-success',
          )}
        >
          {destructive ? <Trash2 className="h-[30px] w-[30px]" aria-hidden /> : <Check className="h-[30px] w-[30px]" strokeWidth={2.2} aria-hidden />}
        </div>
        <h1>{title}</h1>
        {description ? <p className="mt-2.5 text-[15px] leading-[1.6] text-muted-foreground">{description}</p> : null}
        {(recordTitle || recordDescription) && (
          <div className="nexus-summary-box mt-[18px]">
            {recordTitle ? <p className="font-display text-[15.5px] font-semibold text-nexus-petrol">{recordTitle}</p> : null}
            {recordDescription ? <div className="mt-1 text-sm text-muted-foreground">{recordDescription}</div> : null}
          </div>
        )}
        {consequences.length > 0 ? (
          <ul className="mx-auto mt-3 max-w-md list-disc space-y-1 pl-5 text-left text-sm text-muted-foreground">
            {consequences.map((consequence, index) => (
              <li key={index}>{consequence}</li>
            ))}
          </ul>
        ) : null}
        {errorBox}
        {actions}
      </form>
    );
  }

  return (
    <div className={className}>
      <PageHeader title={title} description={description} onBack={onCancel} backLabel={cancelLabel} />
      <form className="nexus-form-card space-y-5" onSubmit={submit}>
        {consequences.length > 0 ? (
          <section aria-label="O que vai acontecer" className="nexus-warn-box !mb-0">
            <AlertTriangle className="mt-px h-[22px] w-[22px] shrink-0 text-nexus-orange-strong" aria-hidden />
            <div>
              <b>O que vai acontecer</b>
              <ul className="list-disc space-y-1 pl-5">
                {consequences.map((consequence, index) => (
                  <li key={index}>{consequence}</li>
                ))}
              </ul>
            </div>
          </section>
        ) : null}

        {(recordTitle || recordDescription) && (
          <section aria-label="Registro afetado" className="nexus-summary-box !mb-0">
            {recordTitle ? <p className="font-display text-[15.5px] font-semibold text-nexus-petrol">{recordTitle}</p> : null}
            {recordDescription ? <div className="mt-1 text-sm text-muted-foreground">{recordDescription}</div> : null}
          </section>
        )}

        {details}

        {justification ? (
          <FormField
            label={justification.label ?? 'Justificativa'}
            htmlFor="confirmation-justification"
            required={justification.required}
            helperText={
              justification.minLength
                ? `Mínimo de ${justification.minLength} caracteres.`
                : undefined
            }
            error={justification.value ? justificationError : undefined}
          >
            <TextareaInput
              id="confirmation-justification"
              value={justification.value}
              onChange={(event) => justification.onChange(event.target.value)}
              placeholder={justification.placeholder}
              required={justification.required}
              minLength={justification.minLength}
            />
            {justification.minLength ? (
              <p
                className={cn(
                  'mt-1.5 text-right text-[12.5px] tabular-nums text-muted-foreground',
                  justification.value.trim().length >= justification.minLength && 'font-semibold text-success',
                )}
              >
                {justification.value.trim().length} / {justification.minLength} caracteres mínimos
              </p>
            ) : null}
          </FormField>
        ) : null}

        {errorBox}
        {actions}
      </form>
    </div>
  );
}
