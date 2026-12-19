import {
  EmptyState as PatternEmptyState,
  ErrorState as PatternErrorState,
  LoadingState as PatternLoadingState,
} from '@/components/pattern/PageStates';

export function LoadingState({ message = 'Carregando…' }: { message?: string }) {
  return <PatternLoadingState message={message} />;
}

export function EmptyState({
  message = 'Nenhum registro encontrado.',
  title,
  actionLabel,
  onAction,
  description,
}: {
  message?: string;
  description?: string;
  title?: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  const texto = description ?? message;
  return (
    <PatternEmptyState
      title={title ?? texto}
      message={title ? texto : undefined}
      actionLabel={actionLabel}
      onAction={onAction}
    />
  );
}

export function ErrorState({
  message = 'Não foi possível carregar os dados. Tente novamente.',
  onRetry,
}: {
  message?: string;
  onRetry?: () => void;
}) {
  return <PatternErrorState message={message} onRetry={onRetry} />;
}
