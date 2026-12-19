import type { ReactNode } from 'react';
import { Inbox, LockKeyhole } from 'lucide-react';
import { Button as NexusButton } from '@/components/ui/button';
import { ErrorState as NexusErrorState } from '@/components/nexus/ErrorState';
import { LoadingSpinner } from '@/components/nexus/LoadingSpinner';
import { PageSkeleton, TableSkeleton } from '@/components/nexus/Skeleton';
import { cn } from '@/lib/utils';

export function LoadingState({
  message = 'Carregando…',
  variant = 'inline',
  className,
}: {
  message?: string;
  variant?: 'inline' | 'table' | 'page';
  className?: string;
}) {
  if (variant === 'table') {
    return (
      <div role="status" aria-label={message} className={className}>
        <TableSkeleton />
        <span className="sr-only">{message}</span>
      </div>
    );
  }
  if (variant === 'page') {
    return (
      <div role="status" aria-label={message} className={className}>
        <PageSkeleton />
        <span className="sr-only">{message}</span>
      </div>
    );
  }
  return (
    <div className={cn('flex items-center justify-center px-4 py-12', className)}>
      <LoadingSpinner label={message} />
    </div>
  );
}

export function EmptyState({
  title = 'Nenhum registro encontrado',
  message,
  description,
  actionLabel,
  onAction,
  icon,
  children,
  className,
}: {
  title?: string;
  message?: ReactNode;
  description?: ReactNode;
  actionLabel?: string;
  onAction?: () => void;
  icon?: ReactNode;
  children?: ReactNode;
  className?: string;
}) {
  const texto = description ?? message;
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center px-5 py-9 text-center',
        className,
      )}
    >
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-[12px] bg-nexus-blue-bg text-nexus-petrol">
        {icon ?? <Inbox className="h-5 w-5" aria-hidden />}
      </div>
      <p className="font-display text-[15.5px] font-semibold text-nexus-petrol">{title}</p>
      {texto ? <p className="mt-1 max-w-md text-sm text-muted-foreground">{texto}</p> : null}
      {actionLabel && onAction ? (
        <NexusButton type="button" className="mt-4" onClick={onAction}>
          {actionLabel}
        </NexusButton>
      ) : null}
      {children}
    </div>
  );
}

export function ErrorState(props: {
  title?: string;
  message?: string;
  onRetry?: () => void;
  className?: string;
}) {
  return <NexusErrorState {...props} />;
}

export function PermissionState({
  title = 'Sem permissão para esta tela',
  message = 'Seu perfil não tem acesso a esta função. Fale com o administrador se precisar liberar.',
  className,
}: {
  title?: string;
  message?: string;
  className?: string;
}) {
  return (
    <EmptyState
      title={title}
      message={message}
      icon={<LockKeyhole className="h-5 w-5" aria-hidden />}
      className={className}
    />
  );
}
