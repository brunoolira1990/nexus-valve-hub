import { Link } from 'react-router-dom';
import { useAppContexto } from '@/hooks/useAppContexto';
import type { BreadcrumbItem } from '@/config/navigation';
import { EmpresaAtualBadge } from './header/EmpresaAtualBadge';
import { AmbienteBadge } from './header/AmbienteBadge';

interface HeaderProps {
  mostraSelos?: boolean;
  breadcrumbs?: BreadcrumbItem[];
}

/**
 * Breadcrumb do protótipo: dentro da página (max 1180px), separador ›,
 * links em petrol semibold e página atual em tinta. Empresa/ambiente são
 * informação real do sistema e ficam à direita na mesma linha.
 */
export const Header = ({ mostraSelos = true, breadcrumbs = [] }: HeaderProps) => {
  const { contexto, loading } = useAppContexto();

  return (
    <div className="flex flex-wrap items-start justify-between gap-2">
      <nav aria-label="Breadcrumb" className="nexus-crumbs min-w-0">
        {breadcrumbs.map((bc, index) => {
          const current = index === breadcrumbs.length - 1;
          return (
            <span key={`${bc.label}-${index}`} className="flex shrink-0 items-center gap-2">
              {index > 0 ? <span className="sep" aria-hidden>›</span> : null}
              {bc.path && !current ? (
                <Link to={bc.path} className="rounded-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                  {bc.label}
                </Link>
              ) : (
                <span className="here" aria-current={current ? 'page' : undefined}>
                  {bc.label}
                </span>
              )}
            </span>
          );
        })}
      </nav>

      {mostraSelos ? (
        <div className="flex shrink-0 items-center justify-end gap-1.5 pt-1 sm:gap-3">
          <div className="min-w-0">
            <EmpresaAtualBadge empresa={contexto.empresa} loading={loading} />
          </div>
          {loading ? (
            <span aria-hidden className="hidden h-4 w-20 animate-pulse rounded bg-muted sm:inline-block" />
          ) : (
            <AmbienteBadge label={contexto.ambiente_label} />
          )}
        </div>
      ) : null}
    </div>
  );
};
