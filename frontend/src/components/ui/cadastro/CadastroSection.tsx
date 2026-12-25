import { cn } from '@/lib/utils';

type Props = {
  title: string;
  description?: string;
  children: React.ReactNode;
  className?: string;
  contentClassName?: string;
};

/** Seção espaçosa de cadastro (Bruno 25/12: nada espremido/poluído): título claro, respiro generoso entre campos, 2 colunas largas no desktop. */
export function CadastroSection({ title, description, children, className, contentClassName }: Props) {
  return (
    <section className={cn('rounded-xl border border-border bg-card shadow-sm', className)}>
      <div className="border-b border-border px-6 py-5 md:px-8">
        <h2 className="text-base font-semibold text-foreground">{title}</h2>
        {description ? <p className="mt-1 text-sm text-muted-foreground">{description}</p> : null}
      </div>
      <div className={cn('grid grid-cols-1 gap-x-8 gap-y-6 p-6 md:grid-cols-2 md:p-8', contentClassName)}>{children}</div>
    </section>
  );
}
