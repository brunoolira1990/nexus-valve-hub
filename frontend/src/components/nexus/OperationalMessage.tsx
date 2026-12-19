import type { ReactNode } from 'react';
import { cn } from '@/lib/utils';
import { friendlyOperationalMessage } from '@/lib/operationalUi';

export type OperationalMessageVariant = 'info' | 'success' | 'warning' | 'error';

const VARIANT_CLASS: Record<OperationalMessageVariant, string> = {
  info: 'border-border bg-muted/30 text-foreground',
  success: 'border-success/30 bg-success-soft text-success-soft-foreground ',
  warning: 'border-warning/40 bg-warning-soft text-warning-soft-foreground ',
  error: 'border-destructive/40 bg-destructive/5 text-destructive',
};

export type OperationalMessageProps = {
  /** Texto bruto (será traduzido se técnico) ou mensagem já amigável. */
  message?: string | null;
  title?: string;
  variant?: OperationalMessageVariant;
  /** Quando true, exibe message literalmente (sem tradução). */
  raw?: boolean;
  children?: ReactNode;
  className?: string;
};

/** Mensagem operacional: o que aconteceu + orientação ao usuário. */
export function OperationalMessage({
  message,
  title,
  variant = 'info',
  raw = false,
  children,
  className,
}: OperationalMessageProps) {
  const body = message
    ? raw
      ? message
      : friendlyOperationalMessage(message)
    : null;

  if (!body && !children && !title) return null;

  return (
    <div className={cn('rounded-md border p-3 text-sm space-y-1', VARIANT_CLASS[variant], className)}>
      {title ? <p className="font-semibold text-[13px]">{title}</p> : null}
      {body ? <p className="text-xs leading-relaxed opacity-95">{body}</p> : null}
      {children}
    </div>
  );
}
