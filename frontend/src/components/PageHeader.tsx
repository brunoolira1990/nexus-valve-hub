import type { ComponentType, ReactNode } from 'react';
import { ArrowLeft, Plus } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import { NexusButton } from '@/components/nexus';
import { SearchInput } from '@/components/nexus/inputs';
import { Badge } from '@/components/nexus/Badge';
import { ModuleTabs } from '@/components/pattern/ModuleTabs';
import { resolveNavigation } from '@/config/navigation';
import { cn } from '@/lib/utils';

export interface BreadcrumbItem {
  label: string;
  path?: string;
}

interface PageHeaderProps {
  title: string;
  subtitle?: string;
  icon?: ComponentType<{ className?: string }>;
  description?: string;
  breadcrumbs?: BreadcrumbItem[];
  actions?: ReactNode;
  badges?: ReactNode;
  meta?: ReactNode;
  children?: ReactNode;
  className?: string;
  onAdd?: () => void;
  addLabel?: string;
  searchValue?: string;
  onSearch?: (val: string) => void;
  searchPlaceholder?: string;
  /** Botão Voltar branco do protótipo (páginas dedicadas). */
  onBack?: () => void;
  backLabel?: string;
}

/**
 * Cabeçalho de página do protótipo aprovado:
 * Voltar (branco, acima) → título Archivo petrol + subtítulo, ação primária
 * à direita alinhada pela base → abas do módulo (só nas telas de módulo:
 * hub, visão geral e listas das abas) → filtros.
 * O breadcrumb vive no shell (MainLayout), não duplicado aqui.
 */
export const PageHeader = ({
  title,
  subtitle,
  description,
  actions,
  badges,
  meta,
  children,
  className,
  onAdd,
  addLabel = 'Novo',
  searchValue,
  onSearch,
  searchPlaceholder,
  onBack,
  backLabel = 'Voltar',
}: PageHeaderProps) => {
  let pathname = '';
  try {
    pathname = useLocation().pathname;
  } catch {
    pathname = '';
  }
  const navigation = pathname ? resolveNavigation(pathname) : null;
  const moduleLevel = Boolean(
    navigation?.module &&
      (pathname === navigation.module.hubPath ||
        pathname === navigation.module.homePath ||
        navigation.module.tabs.some((tab) => tab.path === pathname) ||
        pathname === navigation.function?.path),
  );

  const defaultActions = (
    <>
      {onSearch ? (
        <SearchInput
          value={searchValue}
          onChange={onSearch}
          placeholder={searchPlaceholder}
          className="w-full min-w-0 max-w-full grow basis-full sm:w-[22rem] sm:min-w-[20rem] sm:grow-0 sm:basis-auto md:w-96 md:max-w-md"
        />
      ) : null}
      {onAdd ? (
        <NexusButton type="button" variant="primary" onClick={onAdd} className="shrink-0">
          <Plus className="h-4 w-4" />
          {addLabel}
        </NexusButton>
      ) : null}
    </>
  );

  const hasToolbar = !!(actions ?? (onSearch || onAdd));

  return (
    <header className={cn(className)}>
      {onBack ? (
        <button type="button" className="nexus-back-btn" onClick={onBack}>
          <ArrowLeft className="h-4 w-4" aria-hidden />
          {backLabel}
        </button>
      ) : null}

      <div
        className={cn(
          'mb-5 flex flex-wrap items-end justify-between gap-4',
          hasToolbar ? '' : 'flex-col items-start',
        )}
      >
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="nexus-heading-lg">{title}</h1>
            {badges}
          </div>
          {subtitle ?? description ? (
            <p className="mt-[5px] max-w-3xl text-[15px] text-muted-foreground">{subtitle ?? description}</p>
          ) : null}
          {meta ? <div className="mt-1 text-xs text-muted-foreground">{meta}</div> : null}
        </div>

        {hasToolbar ? (
          <div className="flex w-full flex-wrap items-center gap-2.5 lg:w-auto lg:justify-end">
            {actions ? (
              <>
                {actions}
                {onSearch && (
                  <SearchInput
                    value={searchValue}
                    onChange={onSearch}
                    placeholder={searchPlaceholder}
                    className="w-full min-w-0 grow basis-full sm:w-[22rem] sm:grow-0 sm:basis-auto md:w-96 md:max-w-md"
                  />
                )}
              </>
            ) : defaultActions}
          </div>
        ) : null}
      </div>

      {moduleLevel && navigation?.module ? (
        <ModuleTabs module={navigation.module} activeTabId={navigation.tab?.id} />
      ) : null}

      {children}
    </header>
  );
};

export { Badge as PageHeaderBadge };
// Link mantido para compatibilidade de imports legados deste módulo.
export { Link as PageHeaderLink };
