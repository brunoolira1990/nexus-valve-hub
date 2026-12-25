import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import {
  NAVIGATION_MODULES,
  getNavigationModule,
  resolveNavigation,
} from '@/config/navigation';
import { ModuleHubShell } from '@/components/pattern/ModuleHubShell';
import { ModuleTabs } from '@/components/pattern/ModuleTabs';

describe('contrato de navegação — módulos e funções', () => {
  it('contém os módulos principais e as demais áreas sem órfãos', () => {
    expect(NAVIGATION_MODULES.filter((module) => module.primary === true).map((module) => module.label)).toEqual([
      'Painel de indicadores',
      'Catálogo',
      'Compras',
      'Comercial',
      'Representação Comercial',
      'Estoque & Logística',
      'Fiscal',
      'Qualidade',
      'Financeiro',
    ]);
    expect(NAVIGATION_MODULES.filter((module) => module.primary !== true).map((module) => module.label)).toEqual([
      'Cadastros',
      'Relacionamento com clientes',
      'Resultado da empresa',
      'Folha / RH',
      'Contábil',
      'Contador',
      'E-mails',
      'Auditoria',
      'Notificações',
    ]);
  });

  it('Corridas está em Catálogo e CT-e base está em Fiscal', () => {
    expect(resolveNavigation('/corridas').module?.label).toBe('Catálogo');
    expect(resolveNavigation('/cte-historico-importado').module?.label).toBe('Fiscal');
  });

  it('Fiscal agrupa operação, bases/histórico e gestão no hub', () => {
    const fiscal = getNavigationModule('fiscal');
    expect(new Set(fiscal?.functions.map((item) => item.group))).toEqual(
      new Set(['Operação', 'Bases e histórico', 'Gestão']),
    );
    expect(fiscal?.functions.find((item) => item.path === '/central-dfe')?.label).toBe('Notas recebidas');
  });

  it('Compras exibe Entrada Própria sem bases importadas', () => {
    const compras = getNavigationModule('compras');
    expect(compras?.functions.map((item) => item.label)).toContain('Entrada Própria');
    expect(compras?.functions.map((item) => item.path)).not.toContain('/nfe-entrada-historica-importada');
    expect(compras?.functions.map((item) => item.path)).not.toContain('/cte-historico-importado');
  });

  it('toda aba aponta para uma função declarada do módulo', () => {
    for (const module of NAVIGATION_MODULES) {
      const paths = new Set(module.functions.map((item) => item.path));
      for (const tab of module.tabs) {
        expect(paths.has(tab.path), `${module.label} > ${tab.label}`).toBe(true);
      }
    }
  });
});

describe('contrato de navegação — módulo e aba ativos', () => {
  it.each([
    ['/corridas', 'Catálogo', 'Corridas / Lotes'],
    ['/expedicao', 'Estoque & Logística', 'Expedição'],
    ['/nfe-entrada', 'Compras', 'Entrada Própria'],
    ['/central-dfe', 'Fiscal', 'Visão geral'],
    ['/nfe-entrada-historica-importada', 'Fiscal', 'Entrada'],
    ['/contador/pacote-fechamento', 'Contador', 'Pacote de fechamento'],
  ])('%s resolve %s > %s', (path, moduleLabel, tabLabel) => {
    const resolved = resolveNavigation(path);
    expect(resolved.module?.label).toBe(moduleLabel);
    expect(resolved.tab?.label).toBe(tabLabel);
  });

  it('conferência da base importada não ativa Entrada Própria de Compras', () => {
    const resolved = resolveNavigation('/nfe-entrada/9/conferencia');
    expect(resolved.module?.label).toBe('Fiscal');
    expect(resolved.function?.label).toBe('Notas de compra antigas (histórico)');
  });

  it('Dashboard não duplica abas do shell', () => {
    const dashboard = getNavigationModule('dashboard');
    expect(dashboard?.showTabs).toBe(false);
    render(
      <MemoryRouter>
        {dashboard ? <ModuleTabs module={dashboard} activeTabId="dashboard-geral" /> : null}
      </MemoryRouter>,
    );
    expect(screen.queryByRole('navigation', { name: /Funções de Dashboard/i })).not.toBeInTheDocument();
  });

  it('hub mostra só as funções do módulo, agrupadas', () => {
    const catalogo = getNavigationModule('catalogo');
    render(
      <MemoryRouter>
        {catalogo ? <ModuleHubShell module={catalogo} onToggleFavorite={vi.fn()} /> : null}
      </MemoryRouter>,
    );
    expect(screen.getByRole('heading', { level: 1, name: 'Catálogo' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Produtos/ })).toHaveAttribute('href', '/produtos');
    expect(screen.queryByRole('link', { name: /^Clientes/ })).not.toBeInTheDocument();
  });

  it('abas marcam a função atual com aria-current', () => {
    const fiscal = getNavigationModule('fiscal');
    const resolved = resolveNavigation('/central-dfe');
    render(
      <MemoryRouter>
        {fiscal ? <ModuleTabs module={fiscal} activeTabId={resolved.tab?.id} /> : null}
      </MemoryRouter>,
    );
    expect(screen.getByRole('link', { name: 'Visão geral' })).toHaveAttribute('aria-current', 'page');
    expect(screen.getByRole('link', { name: 'Saída' })).not.toHaveAttribute('aria-current');
  });
});
