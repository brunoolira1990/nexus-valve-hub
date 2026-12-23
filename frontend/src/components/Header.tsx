import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAppContexto } from '@/hooks/useAppContexto';
import type { BreadcrumbItem } from '@/config/navigation';
import { EmpresaAtualBadge } from './header/EmpresaAtualBadge';
import { AmbienteBadge } from './header/AmbienteBadge';
import {
  getEmpresaAtivaAtual,
  getEmpresaAtivaDoUsuario,
  setEmpresaAtiva,
} from '@/lib/empresaAtiva';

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
  const empresas = contexto.empresas ?? [];
  const usuarioId = contexto.usuario?.id || null;
  const [empresaAtivaValor, setEmpresaAtivaValor] = useState<string | null>(null);

  // Multiempresa: restaura a escolha persistida do usuário (ou a empresa
  // ativa do contexto) e espelha na chave que o interceptor da API lê.
  useEffect(() => {
    if (loading || !contexto.empresa) return;
    const salva = (usuarioId ? getEmpresaAtivaDoUsuario(usuarioId) : null) ?? getEmpresaAtivaAtual();
    const valida =
      salva &&
      (salva === 'todas' || empresas.some((item) => String(item.id) === salva))
        ? salva
        : String(contexto.empresa.id);
    setEmpresaAtivaValor(valida);
    if (getEmpresaAtivaAtual() !== valida) setEmpresaAtiva(usuarioId, valida);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loading, contexto.empresa?.id, usuarioId]);

  const trocarEmpresa = (valor: string) => {
    setEmpresaAtiva(usuarioId, valor);
    setEmpresaAtivaValor(valor);
    // Recarrega para todas as telas relerem já no escopo da nova empresa.
    window.location.reload();
  };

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
            <EmpresaAtualBadge
              empresa={contexto.empresa}
              loading={loading}
              empresas={empresas}
              empresaAtivaValor={empresaAtivaValor ?? undefined}
              onTrocarEmpresa={trocarEmpresa}
            />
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
