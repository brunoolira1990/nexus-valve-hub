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
import { EmpresaAtualBadge } from '@/components/header/EmpresaAtualBadge';
import { SaidaExecutiveKpis } from '@/components/fiscal/SaidaExecutiveKpis';
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs';

vi.mock('@/hooks/useAppContexto', () => ({
  useAppContexto: () => ({
    contexto: {
      empresa: null,
      usuario: { id: 0, nome: '', nome_exibicao: '', perfil_label: '' },
      ambiente_label: 'Homologação',
    },
    loading: true,
  }),
}));

describe('fidelidade ao protótipo — hub, ícones e sessão (2026-12-11)', () => {
  it('hub Fiscal ativa Visão geral com sublinhado laranja 3px, 15px, 46px', () => {
    const fiscal = getNavigationModule('fiscal');
    const resolved = resolveNavigation('/modulos/fiscal');
    expect(resolved.tab?.id).toBe('visao-geral');
    render(
      <MemoryRouter initialEntries={['/modulos/fiscal']}>
        {fiscal ? <ModuleTabs module={fiscal} activeTabId={resolved.tab?.id} /> : null}
      </MemoryRouter>,
    );
    const ativa = screen.getByRole('link', { name: 'Visão geral' });
    expect(ativa).toHaveAttribute('aria-current', 'page');
    expect(ativa.className).toMatch(/border-b-\[3px\]/);
    expect(ativa.className).toMatch(/border-nexus-orange/);
    expect(ativa.className).toMatch(/text-\[15px\]/);
    expect(ativa.className).toMatch(/min-h-\[46px\]/);
    expect(ativa.className).toMatch(/text-nexus-petrol/);
    expect(screen.getByRole('link', { name: 'Saída' }).className).toMatch(/border-transparent/);
  });

  it('toda função tem ícone e cor próprios na config de navegação', () => {
    for (const module of NAVIGATION_MODULES) {
      for (const item of module.functions) {
        expect(item.icon, `${module.label} > ${item.label}`).toBeTruthy();
        expect(item.color, `${module.label} > ${item.label}`).toMatch(/^#[0-9A-Fa-f]{6}$/);
      }
    }
    const fiscal = getNavigationModule('fiscal');
    const visiveis = fiscal?.functions.filter((item) => item.showInHub !== false) ?? [];
    // No Fiscal nenhum cartão repete o mesmo par ícone+cor.
    const pares = visiveis.map((item) => `${item.icon.displayName ?? item.icon.name}:${item.color}`);
    expect(new Set(pares).size).toBe(pares.length);
  });

  it('cartões do hub usam a cor da função e contagem só existe no Fiscal', () => {
    const fiscal = getNavigationModule('fiscal');
    const catalogo = getNavigationModule('catalogo');
    const { unmount } = render(
      <MemoryRouter>
        {fiscal ? <ModuleHubShell module={fiscal} /> : null}
      </MemoryRouter>,
    );
    expect(screen.getAllByText(/funções?$/).length).toBeGreaterThan(0);
    expect(screen.getByText(/Como os “subs” funcionam aqui/)).toBeInTheDocument();
    unmount();
    render(
      <MemoryRouter>
        {catalogo ? <ModuleHubShell module={catalogo} /> : null}
      </MemoryRouter>,
    );
    expect(screen.queryByText(/^\d+ funções?$/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Como os “subs” funcionam aqui/)).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Voltar para o início/ })).toBeInTheDocument();
  });

  it('KPI da conferência de saída: branco, padding 18, rótulo 13px, valor 28px', () => {
    render(<SaidaExecutiveKpis valorTotalNf={1234.5} totalItens={3} divergenciasFiscais={2} />);
    const valor = screen.getByTestId('saida-kpi-valor');
    expect(valor.className).toMatch(/nexus-card/);
    expect(valor.className).toMatch(/px-\[18px\]/);
    expect(screen.getByText('Valor NF').className).toMatch(/text-\[13px\]/);
    expect(screen.getByText(/1\.234,50/).className).toMatch(/text-\[28px\]/);
    const divergencias = screen.getByTestId('saida-kpi-divergencias');
    expect(divergencias.className).toMatch(/bg-card/);
    expect(divergencias.className).not.toMatch(/bg-red-50/);
    expect(screen.getByTestId('saida-kpi-divergencias-count').className).toMatch(/text-\[28px\]/);
  });

  it('abas do módulo e TabsList não quebram linha: rolagem horizontal', () => {
    const financeiro = getNavigationModule('financeiro');
    const { container } = render(
      <MemoryRouter initialEntries={['/financeiro/relatorios']}>
        {financeiro ? <ModuleTabs module={financeiro} activeTabId="relatorios" /> : null}
        <Tabs defaultValue="historico">
          <TabsList aria-label="Seções">
            <TabsTrigger value="historico">Histórico</TabsTrigger>
          </TabsList>
        </Tabs>
      </MemoryRouter>,
    );
    const nav = container.querySelector('nav[aria-label="Funções de Financeiro"]');
    expect(nav?.className).toContain('flex-nowrap');
    expect(nav?.className).toContain('overflow-x-auto');
    expect(nav?.className).toContain('overflow-y-hidden');
    expect(screen.getByRole('link', { name: 'Relatórios' })).toHaveAttribute('aria-current', 'page');
    const tablist = screen.getByRole('tablist', { name: 'Seções' });
    expect(tablist.className).toContain('flex-nowrap');
    expect(tablist.className).toContain('overflow-x-auto');
    expect(screen.getByRole('tab', { name: 'Histórico' }).className).toContain('whitespace-nowrap');
  });

  it('sessão carregando mostra esqueleto, nunca "Empresa não configurada"', () => {
    render(<EmpresaAtualBadge empresa={null} loading />);
    expect(screen.getByTestId('empresa-badge-loading')).toBeInTheDocument();
    expect(screen.queryByText(/Empresa não configurada/)).not.toBeInTheDocument();
  });
});
