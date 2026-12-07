import { useState, type ReactNode } from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';
import { cn } from '@/lib/utils';

export interface SecaoRecolhivelProps {
  title: string;
  summary?: string;
  defaultOpen?: boolean;
  className?: string;
  children: ReactNode;
}

/**
 * Seção recolhível limpa para campos complementares em formulários de Representação Comercial,
 * reduzindo ruído visual sem impedir edição completa quando necessário.
 */
export function SecaoRecolhivel({
  title,
  summary,
  defaultOpen = false,
  className,
  children,
}: SecaoRecolhivelProps) {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <div className={cn('rounded-xl border border-border bg-card', className)}>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((prev) => !prev)}
        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-muted/30"
      >
        <div className="min-w-0">
          <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
            {open ? (
              <ChevronDown className="h-4 w-4 shrink-0 text-muted-foreground" />
            ) : (
              <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground" />
            )}
            <span>{title}</span>
          </div>
          {!open && summary ? (
            <p className="mt-0.5 pl-6 text-xs text-muted-foreground truncate">{summary}</p>
          ) : null}
        </div>
        <span className="shrink-0 text-xs font-medium text-primary">
          {open ? 'Ocultar' : 'Expandir'}
        </span>
      </button>
      {open ? <div className="border-t border-border/70 px-4 py-4">{children}</div> : null}
    </div>
  );
}
