import { PageHeader } from '@/components/PageHeader';
import { cn } from '@/lib/utils';

type Props = {
  title: string;
  description?: string;
  children: React.ReactNode;
  className?: string;
};

/**
 * Compatibilidade para cadastros antigos. O cabeçalho já é o PageHeader
 * oficial; novos formulários devem usar FormShell diretamente.
 */
export function CadastroFormShell({ title, description, children, className }: Props) {
  return (
    <div className={cn(className)}>
      <PageHeader title={title} description={description} />
      <div className="nexus-card p-6">{children}</div>
    </div>
  );
}
