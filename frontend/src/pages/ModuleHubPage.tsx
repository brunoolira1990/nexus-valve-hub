import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { getNavigationModule, type NavigationFunction } from '@/config/navigation';
import { ModuleHubShell } from '@/components/pattern/ModuleHubShell';
import { EmptyState } from '@/components/pattern/PageStates';
import {
  getFavoriteShortcuts,
  subscribeNavigationPreferences,
  toggleFavoriteShortcut,
} from '@/lib/navigationPreferences';

export default function ModuleHubPage() {
  const { modulo } = useParams();
  const module = getNavigationModule(modulo);
  const [favoriteIds, setFavoriteIds] = useState(
    () => new Set(getFavoriteShortcuts().map((item) => item.id)),
  );

  useEffect(
    () =>
      subscribeNavigationPreferences(() =>
        setFavoriteIds(new Set(getFavoriteShortcuts().map((item) => item.id))),
      ),
    [],
  );

  const toggleFavorite = useMemo(
    () =>
      module
        ? (item: NavigationFunction) => {
            toggleFavoriteShortcut({
              id: `${module.id}:${item.id}`,
              label: item.label,
              path: item.path,
              moduleLabel: module.label,
            });
            setFavoriteIds(new Set(getFavoriteShortcuts().map((shortcut) => shortcut.id)));
          }
        : undefined,
    [module],
  );

  if (!module) {
    return (
      <div className="nexus-card">
        <EmptyState
          title="Módulo não encontrado"
          message="Este endereço não corresponde a um módulo do Nexus."
        >
          <Link
            to="/apps"
            className="mt-4 inline-flex items-center gap-2 text-sm font-medium text-primary hover:underline"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden />
            Voltar para os módulos
          </Link>
        </EmptyState>
      </div>
    );
  }

  return (
    <ModuleHubShell
      module={module}
      favoriteIds={favoriteIds}
      onToggleFavorite={toggleFavorite}
    />
  );
}
