import { Link } from 'react-router-dom';
import type { NavigationModule } from '@/config/navigation';
import { cn } from '@/lib/utils';

/** Abas do módulo no topo do conteúdo, abaixo do título — como no protótipo. */
export function ModuleTabs({
  module,
  activeTabId,
}: {
  module: NavigationModule;
  activeTabId?: string | null;
}) {
  if (module.showTabs === false || module.tabs.length < 2) return null;

  return (
    <nav aria-label={`Funções de ${module.label}`} className="mb-[22px] flex flex-nowrap gap-1 overflow-x-auto overflow-y-hidden border-b-2 border-border">
      {module.tabs.map((tab) => {
        const active = tab.id === activeTabId;
        return (
          <Link
            key={tab.id}
            to={tab.path}
            aria-current={active ? 'page' : undefined}
            className={cn(
              '-mb-[2px] flex min-h-[46px] shrink-0 items-center whitespace-nowrap border-b-[3px] px-4 text-[15px] font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
              active
                ? 'border-nexus-orange text-nexus-petrol'
                : 'border-transparent text-muted-foreground hover:text-nexus-petrol',
            )}
          >
            {tab.label}
          </Link>
        );
      })}
    </nav>
  );
}
