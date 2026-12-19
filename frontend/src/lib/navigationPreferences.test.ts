import { beforeEach, describe, expect, it } from 'vitest';
import {
  getFavoriteShortcuts,
  getRecentShortcuts,
  recordRecentShortcut,
  toggleFavoriteShortcut,
} from './navigationPreferences';

describe('preferências de navegação', () => {
  beforeEach(() => window.localStorage.clear());

  it('alterna favoritos sem duplicar', () => {
    const shortcut = {
      id: 'cadastros:clientes',
      label: 'Clientes',
      path: '/clientes',
      moduleLabel: 'Cadastros',
    };
    expect(toggleFavoriteShortcut(shortcut)).toBe(true);
    expect(getFavoriteShortcuts()).toEqual([shortcut]);
    expect(toggleFavoriteShortcut(shortcut)).toBe(false);
    expect(getFavoriteShortcuts()).toEqual([]);
  });

  it('recentes deduplicam por caminho e respeitam o limite', () => {
    for (let index = 0; index < 10; index += 1) {
      recordRecentShortcut({
        id: `item:${index}`,
        label: `Item ${index}`,
        path: `/item-${index}`,
        moduleLabel: 'Módulo',
      });
    }
    recordRecentShortcut({
      id: 'item:9',
      label: 'Item 9',
      path: '/item-9',
      moduleLabel: 'Módulo',
    });
    const recents = getRecentShortcuts();
    expect(recents).toHaveLength(8);
    expect(recents[0].path).toBe('/item-9');
    expect(new Set(recents.map((item) => item.path)).size).toBe(8);
  });
});
