import { cn } from '@/lib/utils';
import type { ReactNode } from 'react';
import { resolveStatusToken, statusToneClasses, type StatusBadgeVariant, type StatusTone } from '@/design-system/tokens';

interface StatusBadgeProps {
  status: string;
  label?: string;
  children?: ReactNode;
  tone?: StatusTone;
  variant?: StatusBadgeVariant;
  className?: string;
  tooltip?: string;
}

export function StatusBadge({ status, label, children, tone, variant = 'soft', className, tooltip }: StatusBadgeProps) {
  const token = resolveStatusToken(status);
  const toneClass = statusToneClasses[tone ?? token.tone][variant];
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium',
        toneClass,
        token.homologacao && 'ring-2 ring-dashed ring-current/30',
        className,
      )}
      title={tooltip ?? (token.homologacao ? 'Ambiente de homologação' : undefined)}
    >
      {children ?? label ?? token.label}
    </span>
  );
}
