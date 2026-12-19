import { useEffect, useMemo } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { Header } from './Header';
import { TopBar } from '@/components/layout/TopBar';
import { MobileTableEnhancer } from '@/components/nexus/MobileTableEnhancer';
import { PageContainer } from '@/components/nexus/PageContainer';
import { resolveNavigation } from '@/config/navigation';
import { recordRecentShortcut } from '@/lib/navigationPreferences';

/**
 * Shell único do protótipo: barra superior petrol e conteúdo em 1180px com
 * breadcrumb no topo da página. As abas do módulo ficam abaixo do título
 * (PageHeader), como no protótipo — nunca acima dele. Sem submenu lateral,
 * sem drawer e sem painel sobreposto.
 */
export const MainLayout = () => {
  const location = useLocation();
  const navigation = useMemo(
    () => resolveNavigation(location.pathname),
    [location.pathname],
  );
  const selosNoConteudo =
    location.pathname === '/dashboard' || location.pathname.startsWith('/dashboard/');
  const naHome = location.pathname === '/apps';

  useEffect(() => {
    if (!navigation.module || !navigation.function) return;
    recordRecentShortcut({
      id: `${navigation.module.id}:${navigation.function.id}`,
      label: navigation.function.label,
      path: navigation.function.path,
      moduleLabel: navigation.module.label,
    });
  }, [navigation]);

  return (
    <div className="flex h-screen w-full flex-col overflow-hidden bg-background">
      <TopBar />
      <main className="min-w-0 flex-1 overflow-auto bg-surface-muted px-[18px] pb-[70px] pt-[26px]">
        <MobileTableEnhancer />
        <PageContainer>
          {!naHome ? (
            <Header breadcrumbs={navigation.breadcrumbs} mostraSelos={!selosNoConteudo} />
          ) : null}
          <Outlet />
        </PageContainer>
      </main>
    </div>
  );
};
