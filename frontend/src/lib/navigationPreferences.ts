export interface NavigationShortcut {
  id: string;
  label: string;
  path: string;
  moduleLabel: string;
  visitedAt?: number;
}

const FAVORITES_KEY = 'nexus:navigation:favorites:v1';
const RECENTS_KEY = 'nexus:navigation:recents:v1';
const CHANGE_EVENT = 'nexus:navigation-preferences-changed';
const MAX_RECENTS = 8;

function readList(key: string): NavigationShortcut[] {
  if (typeof window === 'undefined') return [];
  try {
    const parsed = JSON.parse(window.localStorage.getItem(key) ?? '[]') as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(
      (item): item is NavigationShortcut =>
        typeof item === 'object' &&
        item !== null &&
        typeof (item as NavigationShortcut).id === 'string' &&
        typeof (item as NavigationShortcut).label === 'string' &&
        typeof (item as NavigationShortcut).path === 'string' &&
        typeof (item as NavigationShortcut).moduleLabel === 'string',
    );
  } catch {
    return [];
  }
}

function writeList(key: string, items: NavigationShortcut[]) {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(key, JSON.stringify(items));
    window.dispatchEvent(new Event(CHANGE_EVENT));
  } catch {
    // Preferência local nunca pode bloquear a navegação.
  }
}

export function getFavoriteShortcuts(): NavigationShortcut[] {
  return readList(FAVORITES_KEY);
}

export function isFavoriteShortcut(id: string): boolean {
  return getFavoriteShortcuts().some((item) => item.id === id);
}

export function toggleFavoriteShortcut(shortcut: NavigationShortcut): boolean {
  const current = getFavoriteShortcuts();
  const exists = current.some((item) => item.id === shortcut.id);
  writeList(
    FAVORITES_KEY,
    exists ? current.filter((item) => item.id !== shortcut.id) : [shortcut, ...current],
  );
  return !exists;
}

export function getRecentShortcuts(): NavigationShortcut[] {
  return readList(RECENTS_KEY);
}

export function recordRecentShortcut(shortcut: Omit<NavigationShortcut, 'visitedAt'>) {
  const current = getRecentShortcuts().filter((item) => item.path !== shortcut.path);
  writeList(RECENTS_KEY, [{ ...shortcut, visitedAt: Date.now() }, ...current].slice(0, MAX_RECENTS));
}

export function subscribeNavigationPreferences(listener: () => void): () => void {
  if (typeof window === 'undefined') return () => undefined;
  const onStorage = (event: StorageEvent) => {
    if (event.key === FAVORITES_KEY || event.key === RECENTS_KEY) listener();
  };
  window.addEventListener(CHANGE_EVENT, listener);
  window.addEventListener('storage', onStorage);
  return () => {
    window.removeEventListener(CHANGE_EVENT, listener);
    window.removeEventListener('storage', onStorage);
  };
}
