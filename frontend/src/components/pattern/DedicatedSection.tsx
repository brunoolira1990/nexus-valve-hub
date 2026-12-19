import { useEffect, useRef, type ReactNode } from 'react';
import { ArrowLeft } from 'lucide-react';
import { cn } from '@/lib/utils';

export interface DedicatedSectionProps {
  title: string;
  description?: ReactNode;
  /** Voltar para a lista/origem sem executar a ação. */
  onClose: () => void;
  closeLabel?: string;
  children: ReactNode;
  className?: string;
  testId?: string;
}

/**
 * Página dedicada do protótipo: botão Voltar branco acima, título grande
 * petrol, subtítulo e o conteúdo num cartão. Substitui modal/drawer/sheet
 * quando a ação depende do estado da página — sem overlay, sem janela.
 */
export function DedicatedSection({
  title,
  description,
  onClose,
  closeLabel = 'Voltar',
  children,
  className,
  testId,
}: DedicatedSectionProps) {
  const ref = useRef<HTMLElement>(null);
  useEffect(() => {
    if (typeof ref.current?.scrollIntoView === 'function') {
      ref.current.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }, []);
  return (
    <section ref={ref} aria-label={title} data-testid={testId} className={className}>
      <button type="button" className="nexus-back-btn" onClick={onClose}>
        <ArrowLeft className="h-4 w-4" aria-hidden />
        {closeLabel}
      </button>
      <div className="mb-5">
        <h2 className="nexus-heading-lg">{title}</h2>
        {description ? (
          <div className="mt-[5px] max-w-3xl text-[15px] text-muted-foreground">{description}</div>
        ) : null}
      </div>
      <div className="nexus-card p-6">{children}</div>
    </section>
  );
}
