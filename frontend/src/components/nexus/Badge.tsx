import { cn } from '@/lib/utils';
import type { StatusTone } from '@/design-system/tokens';

type BadgeVariant = 'default' | 'success' | 'warning' | 'danger' | 'info' | 'neutral';

const toneMap: Record<BadgeVariant, string> = {
  default: 'bg-nexus-blue-bg text-nexus-petrol',
  success: 'bg-success-soft text-success-soft-foreground',
  warning: 'bg-warning-soft text-warning-soft-foreground',
  danger: 'bg-destructive-soft text-destructive-soft-foreground',
  info: 'bg-nexus-blue-bg text-nexus-petrol',
  neutral: 'bg-muted text-muted-foreground',
};

interface BadgeProps {
  children: React.ReactNode;
  variant?: BadgeVariant;
  className?: string;
}

export function Badge({ children, variant = 'default', className }: BadgeProps) {
  return (
    <span className={cn('inline-flex items-center rounded-full px-2.5 py-1 text-xs font-bold', toneMap[variant], className)}>
      {children}
    </span>
  );
}

export function toneToBadgeVariant(tone: StatusTone): BadgeVariant {
  if (tone === 'primary') return 'default';
  if (tone === 'preparation') return 'info';
  return tone;
}
