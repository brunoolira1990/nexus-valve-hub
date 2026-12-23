import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Star } from 'lucide-react';
import { NAVIGATION_MODULES, type NavigationModule } from '@/config/navigation';
import { useAppContexto } from '@/hooks/useAppContexto';
import {
  getFavoriteShortcuts,
  getRecentShortcuts,
  subscribeNavigationPreferences,
  toggleFavoriteShortcut,
  type NavigationShortcut,
} from '@/lib/navigationPreferences';
import { cn } from '@/lib/utils';
import { filtrarModulosPermitidos, podeAcessarModulo } from '@/lib/rbac';

/** Ordem dos cartões na grade do protótipo aprovado. */
const ORDEM_PROTOTIPO = [
  'comercial', 'fiscal', 'financeiro', 'estoque-logistica', 'catalogo', 'compras',
  'representacao', 'qualidade', 'cadastros', 'crm', 'gestao-resultado', 'contabil',
  'contador', 'folha-rh', 'dashboard', 'notificacoes',
];

/** Favoritos iniciais do protótipo, enquanto o usuário não fixa os dele. */
const FAVORITOS_PADRAO: NavigationShortcut[] = [
  { id: 'financeiro:conciliacao-bancaria', label: 'Conciliação bancária', path: '/financeiro/conciliacao', moduleLabel: 'Financeiro' },
  { id: 'financeiro:contas-receber', label: 'Títulos', path: '/financeiro/contas-receber', moduleLabel: 'Financeiro' },
  { id: 'comercial:propostas', label: 'Propostas comerciais', path: '/propostas', moduleLabel: 'Comercial' },
  { id: 'fiscal:nfe-saida', label: 'NF-e de saída', path: '/nfe-saida', moduleLabel: 'Fiscal' },
];

function visualDoAtalho(item: NavigationShortcut) {
  const modulo = NAVIGATION_MODULES.find(
    (m) => m.label === item.moduleLabel || item.id.startsWith(`${m.id}:`),
  );
  const funcaoId = item.id.includes(':') ? item.id.split(':').slice(1).join(':') : '';
  const funcao =
    modulo?.functions.find((f) => f.id === funcaoId) ??
    modulo?.functions.find((f) => f.path === item.path);
  return {
    Icon: funcao?.icon ?? modulo?.icon,
    color: funcao?.color ?? modulo?.color ?? '#1F3552',
    moduloId: modulo?.id,
  };
}

function ModuleCard({ module }: { module: NavigationModule }) {
  return (
    <Link
      to={module.homePath}
      className="nexus-card group block p-[18px] transition hover:-translate-y-0.5 hover:border-nexus-orange focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <span
        className="mb-3 grid h-12 w-12 place-items-center rounded-[13px] text-white"
        style={{ backgroundColor: module.color }}
      >
        <module.icon className="h-6 w-6" aria-hidden />
      </span>
      <b className="block font-display text-base font-semibold text-nexus-petrol">{module.label}</b>
      <span className="mt-1 block text-[13px] leading-[1.45] text-muted-foreground">{module.description}</span>
      <span className="mt-3 flex items-center gap-1 text-[13px] font-semibold text-nexus-orange-strong">
        Entrar
        <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden />
      </span>
    </Link>
  );
}

/**
 * Tela inicial do protótipo: saudação, favoritos e recentes, grade de
 * módulos. Sem menu lateral e sem busca duplicada (a busca fica na barra
 * superior e abre a página de busca).
 */
export const AppsHome = () => {
  const { contexto, loading } = useAppContexto();
  const [favorites, setFavorites] = useState<NavigationShortcut[]>(() => getFavoriteShortcuts());
  const [recents, setRecents] = useState<NavigationShortcut[]>(() => getRecentShortcuts());

  useEffect(
    () =>
      subscribeNavigationPreferences(() => {
        setFavorites(getFavoriteShortcuts());
        setRecents(getRecentShortcuts());
      }),
    [],
  );

  const nome = contexto.usuario.nome_exibicao || contexto.usuario.nome;
  const primeiroNome = nome?.split(/\s+/)[0];
  const favoriteIds = useMemo(() => new Set(favorites.map((item) => item.id)), [favorites]);

  const atalhos = useMemo(() => {
    const vistos = new Set<string>();
    const lista: NavigationShortcut[] = [];
    for (const item of [...favorites, ...recents]) {
      if (vistos.has(item.path)) continue;
      // RBAC: atalho de modulo sem permissao nao aparece.
      if (!podeAcessarModulo(contexto.rbac, visualDoAtalho(item).moduloId)) continue;
      vistos.add(item.path);
      lista.push(item);
    }
    const base = lista.length > 0 ? lista : FAVORITOS_PADRAO;
    return base
      .filter((item) => podeAcessarModulo(contexto.rbac, visualDoAtalho(item).moduloId))
      .slice(0, 8);
  }, [favorites, recents, contexto.rbac]);

  const toggle = (shortcut: NavigationShortcut) => {
    toggleFavoriteShortcut(shortcut);
    setFavorites(getFavoriteShortcuts());
  };

  const modulos = useMemo(
    () =>
      filtrarModulosPermitidos(contexto.rbac, [...NAVIGATION_MODULES]).sort((a, b) => {
        const ia = ORDEM_PROTOTIPO.indexOf(a.id);
        const ib = ORDEM_PROTOTIPO.indexOf(b.id);
        return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib);
      }),
    [contexto.rbac],
  );

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">
        {loading ? (
          <span data-testid="home-saudacao-loading" aria-hidden className="block h-9 w-56 animate-pulse rounded-lg bg-muted" />
        ) : primeiroNome ? (
          `Olá, ${primeiroNome}`
        ) : (
          'Olá'
        )}
      </h1>
      <p className="mt-1.5 max-w-[640px] text-[15.5px] text-muted-foreground">
        Escolha um módulo para começar — ou vá direto por um favorito. Sem menu lateral: tudo fica a
        um clique daqui.
      </p>

      <div className="nexus-section-title">
        <h2>Favoritos e recentes</h2>
        <span className="hint">as telas que você mais usa, fixadas aqui</span>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {atalhos.map((item) => {
          const { Icon, color } = visualDoAtalho(item);
          const favorite = favoriteIds.has(item.id);
          return (
            <article
              key={`${item.id}-${item.path}`}
              className="relative flex min-h-[72px] items-center gap-3 rounded-[14px] border border-border bg-card p-3.5 shadow-card transition-colors hover:border-nexus-orange"
            >
              <span
                className="grid h-[42px] w-[42px] shrink-0 place-items-center rounded-[11px] text-white"
                style={{ backgroundColor: color }}
              >
                {Icon ? <Icon className="h-5 w-5" aria-hidden /> : null}
              </span>
              <span className="min-w-0 flex-1">
                <Link
                  to={item.path}
                  className="block truncate text-[14.5px] font-semibold text-nexus-ink outline-none after:absolute after:inset-0 focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {item.label}
                </Link>
                <span className="block truncate text-[12.5px] text-muted-foreground">{item.moduleLabel}</span>
              </span>
              <button
                type="button"
                className="relative z-10 shrink-0 rounded-md p-1 text-nexus-orange focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                aria-label={favorite ? `Remover ${item.label} dos favoritos` : `Favoritar ${item.label}`}
                aria-pressed={favorite}
                onClick={() => toggle(item)}
              >
                <Star className={cn('h-[17px] w-[17px]', favorite && 'fill-nexus-orange')} aria-hidden />
              </button>
            </article>
          );
        })}
      </div>

      <div className="nexus-section-title">
        <h2>Módulos</h2>
        <span className="hint">toque num cartão para entrar</span>
      </div>
      <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {modulos.map((module) => (
          <ModuleCard key={module.id} module={module} />
        ))}
      </div>
    </div>
  );
};

export default AppsHome;
