import type { ReactNode } from 'react';
import { cn } from '@/lib/utils';

interface PageContainerProps {
  children: ReactNode;
  className?: string;
  /** Largura do protótipo: 1180px; narrow = formulário 760px. */
  narrow?: boolean;
}

export function PageContainer({ children, className, narrow }: PageContainerProps) {
  return (
    <div
      className={cn(
        'nexus-workspace w-full mx-auto space-y-[var(--section-gap)]',
        narrow ? 'max-w-[760px]' : 'max-w-[1180px]',
        className,
      )}
    >
      {children}
    </div>
  );
}
