import { BarChart3 } from 'lucide-react';
import { EmptyState } from '@/components/pattern/PageStates';

export function BIEmptyState({ message = 'Nenhum dado disponível para o período selecionado.' }: { message?: string }) {
  return (
    <EmptyState
      title={message}
      icon={<BarChart3 className="h-5 w-5" aria-hidden />}
      className="py-10"
    />
  );
}
