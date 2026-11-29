import { useEffect, useState, type ReactNode } from 'react';

type ItemConferenciaCompactoProps = {
  id?: string;
  className?: string;
  defaultOpen?: boolean;
  forceOpenToken?: number;
  resumo: ReactNode;
  children: ReactNode;
};

export function ItemConferenciaCompacto({
  id,
  className,
  defaultOpen = false,
  forceOpenToken,
  resumo,
  children,
}: ItemConferenciaCompactoProps) {
  const [aberto, setAberto] = useState(defaultOpen);

  useEffect(() => {
    if (forceOpenToken && forceOpenToken > 0) {
      setAberto(true);
    }
  }, [forceOpenToken]);

  return (
    <details
      id={id}
      className={className}
      open={aberto}
      onToggle={(e) => setAberto(e.currentTarget.open)}
    >
      <summary className="flex cursor-pointer flex-wrap items-center gap-3 p-4">
        {resumo}
        <span className="ml-auto text-xs text-muted-foreground">
          {aberto ? 'Recolher detalhes' : 'Detalhes'}
        </span>
      </summary>
      {children}
    </details>
  );
}
