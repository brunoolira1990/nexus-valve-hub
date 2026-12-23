import { useEffect, useMemo } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { Header } from './Header';
import { TopBar } from '@/components/layout/TopBar';
import { PwaBanners } from '@/components/pwa/PwaBanners';
import { MobileTableEnhancer } from '@/components/nexus/MobileTableEnhancer';
import { PageContainer } from '@/components/nexus/PageContainer';
import { resolveNavigation } from '@/config/navigation';
import { recordRecentShortcut } from '@/lib/navigationPreferences';
import { useAppContexto } from '@/hooks/useAppContexto';
import { podeAcessarModulo } from '@/lib/rbac';
import { AcessoNegado } from '@/pages/AcessoNegado';

/**
 * Shell único do protótipo: barra superior petrol e conteúdo em 1180px com
 * breadcrumb no topo da página. As abas do módulo ficam abaixo do título
 * (PageHeader), como no protótipo — nunca acima dele. Sem submenu lateral,
 * sem drawer e sem painel sobreposto.
 */
export const MainLayout = () => {
  const location = useLocation();
  const { contexto, loading: contextoLoading } = useAppContexto();
  const navigation = useMemo(
    () => resolveNavigation(location.pathname),
    [location.pathname],
  );
  const selosNoConteudo =
    location.pathname === '/dashboard' || location.pathname.startsWith('/dashboard/');
  const naHome = location.pathname === '/apps';

  // RBAC: rota direta para modulo sem permissao mostra acesso negado
  // (pagina dedicada, sem modal). Home/busca/minha-conta nao tem modulo
  // de navegacao e nunca sao barradas; enquanto o contexto carrega,
  // nada e barrado (evita piscar negado para quem tem acesso).
  const moduloNegado =
    !contextoLoading &&
    navigation.module &&
    !podeAcessarModulo(contexto.rbac, navigation.module.id)
      ? navigation.module
      : null;

  useEffect(() => {
    if (moduloNegado) return;
    if (!navigation.module || !navigation.function) return;
    recordRecentShortcut({
      id: `${navigation.module.id}:${navigation.function.id}`,
      label: navigation.function.label,
      path: navigation.function.path,
      moduleLabel: navigation.module.label,
    });
  }, [navigation, moduloNegado]);

  return (
    <div className="flex h-screen w-full flex-col overflow-hidden bg-background">
      <TopBar />
      <PwaBanners />
      <main className="min-w-0 flex-1 overflow-auto bg-surface-muted px-[18px] pb-[70px] pt-[26px]">
        <MobileTableEnhancer />
        <PageContainer>
          {!naHome ? (
            <Header breadcrumbs={navigation.breadcrumbs} mostraSelos={!selosNoConteudo} />
          ) : null}
          {moduloNegado ? (
            <AcessoNegado moduloLabel={moduloNegado.label} />
          ) : (
            <Outlet />
          )}
        </PageContainer>
      </main>
    </div>
  );
};
