import type { ReactNode } from 'react';

type BISectionTitleProps = {
  title: string;
  caption?: string;
  action?: ReactNode;
};

/**
 * Título de seção dos relatórios BI (padrão Power BI): nome forte, legenda
 * curta opcional e ação à direita — o mesmo ritmo visual em todas as seções
 * da home executiva e dos painéis por área.
 */
export function BISectionTitle({ title, caption, action }: BISectionTitleProps) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
      <div className="min-w-0">
        <h2 className="text-base font-semibold tracking-tight text-foreground">{title}</h2>
        {caption ? <p className="mt-0.5 text-xs text-muted-foreground">{caption}</p> : null}
      </div>
      {action ?? null}
    </div>
  );
}
