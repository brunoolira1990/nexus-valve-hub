import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { resolveRegrasFiscaisBreadcrumbs } from '@/lib/regrasFiscaisBreadcrumbs';
import { isSidebarPathActive, resolveActiveSidebarSection } from '@/lib/sidebarNav';
import { SIDEBAR_MENU_ITEMS } from '@/config/sidebarMenuConfig';
import RegrasFiscais from '@/pages/RegrasFiscais';
import RegrasFiscaisSaidaPage from '@/pages/regrasFiscais/RegrasFiscaisSaidaPage';
import CenarioSaidaDetalhePage from '@/pages/regrasFiscais/CenarioSaidaDetalhePage';
import EscopoSaidaMatrizPage from '@/pages/regrasFiscais/EscopoSaidaMatrizPage';
import RegraFiscalSaidaFormPage from '@/pages/regrasFiscais/RegraFiscalSaidaFormPage';
import { cenariosFiscaisSaidaService } from '@/services/api/cenarios-fiscais-saida';
import { regrasFiscaisSaidaService } from '@/services/api/regras-fiscais-saida';
import { regrasFiscaisService } from '@/services/api/regras-fiscais';

vi.mock('@/components/RegrasFiscaisSaidaTab', () => ({
  RegrasFiscaisSaidaTab: () => <div data-testid="mock-saida-tab">Saída tab</div>,
}));
vi.mock('@/components/RegrasFiscaisLegadoTab', () => ({
  RegrasFiscaisLegadoTab: () => <div data-testid="mock-legado-tab">Legado tab</div>,
}));
vi.mock('@/components/RegrasFiscaisEntradaTab', () => ({
  RegrasFiscaisEntradaTab: ({ autoOpenNew, prefill }: { autoOpenNew?: boolean; prefill?: { cfop?: string } }) => (
    <div data-testid="mock-entrada-tab">
      Entrada tab {autoOpenNew ? 'AUTO_OPEN' : ''} {prefill?.cfop ?? ''}
    </div>
  ),
}));
vi.mock('@/components/HomologacaoCenarioSaidaPanel', () => ({
  HomologacaoCenarioSaidaPanel: () => <div>Homologação Saída</div>,
}));
vi.mock('@/components/ChecklistAtivacaoCenarioSaidaPanel', () => ({
  ChecklistAtivacaoCenarioSaidaPanel: () => <div>Checklist Ativação</div>,
}));

describe('Etapa A — Breadcrumbs e Sidebar para rotas dedicadas de Regras Fiscais', () => {
  it('resolve breadcrumbs corretos para todas as rotas dedicadas', () => {
    expect(resolveRegrasFiscaisBreadcrumbs('/regras-fiscais')).toEqual([
      { label: 'Fiscal' },
      { label: 'Regras Fiscais' },
    ]);
    expect(resolveRegrasFiscaisBreadcrumbs('/regras-fiscais/saida')).toEqual([
      { label: 'Fiscal' },
      { label: 'Regras Fiscais', path: '/regras-fiscais' },
      { label: 'Saída' },
    ]);
    expect(resolveRegrasFiscaisBreadcrumbs('/regras-fiscais/saida/cenarios/12')).toEqual([
      { label: 'Fiscal' },
      { label: 'Regras Fiscais', path: '/regras-fiscais' },
      { label: 'Saída', path: '/regras-fiscais/saida' },
      { label: 'Cenário #12' },
    ]);
    expect(
      resolveRegrasFiscaisBreadcrumbs('/regras-fiscais/saida/cenarios/12/escopos/34'),
    ).toEqual([
      { label: 'Fiscal' },
      { label: 'Regras Fiscais', path: '/regras-fiscais' },
      { label: 'Saída', path: '/regras-fiscais/saida' },
      { label: 'Cenário #12', path: '/regras-fiscais/saida/cenarios/12' },
      { label: 'Escopo #34' },
    ]);
    expect(
      resolveRegrasFiscaisBreadcrumbs('/regras-fiscais/saida/cenarios/12/escopos/34/regras/nova'),
    ).toEqual([
      { label: 'Fiscal' },
      { label: 'Regras Fiscais', path: '/regras-fiscais' },
      { label: 'Saída', path: '/regras-fiscais/saida' },
      { label: 'Cenário #12', path: '/regras-fiscais/saida/cenarios/12' },
      { label: 'Escopo #34', path: '/regras-fiscais/saida/cenarios/12/escopos/34' },
      { label: 'Nova Regra' },
    ]);
    expect(resolveRegrasFiscaisBreadcrumbs('/regras-fiscais/saida/regras/99')).toEqual([
      { label: 'Fiscal' },
      { label: 'Regras Fiscais', path: '/regras-fiscais' },
      { label: 'Saída', path: '/regras-fiscais/saida' },
      { label: 'Regra #99' },
    ]);
    expect(resolveRegrasFiscaisBreadcrumbs('/regras-fiscais/simulador')).toEqual([
      { label: 'Fiscal' },
      { label: 'Regras Fiscais', path: '/regras-fiscais' },
      { label: 'Simulador Dual-Tax (2027+)' },
    ]);
    expect(resolveRegrasFiscaisBreadcrumbs('/regras-fiscais/reforma-2027')).toEqual([
      { label: 'Fiscal' },
      { label: 'Regras Fiscais', path: '/regras-fiscais' },
      { label: 'Cockpit Reforma 2027+' },
    ]);
    expect(resolveRegrasFiscaisBreadcrumbs('/clientes')).toBeNull();
  });

  it('mantém a seção Fiscal ativa na sidebar para qualquer sub-rota de /regras-fiscais', () => {
    const rotas = [
      '/regras-fiscais/saida',
      '/regras-fiscais/saida/cenarios/1',
      '/regras-fiscais/saida/cenarios/1/escopos/2',
      '/regras-fiscais/saida/regras/9',
      '/regras-fiscais/entrada',
      '/regras-fiscais/legado',
      '/regras-fiscais/simulador',
      '/regras-fiscais/reforma-2027',
    ];
    for (const r of rotas) {
      expect(isSidebarPathActive(r, '/regras-fiscais')).toBe(true);
      expect(resolveActiveSidebarSection(r, SIDEBAR_MENU_ITEMS)).toBe('Fiscal');
    }
  });
});

describe('Etapa A — Central de Regras Fiscais e Páginas Dedicadas', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(regrasFiscaisService, 'checklistProducao').mockResolvedValue({
      checklist_fiscal: [],
      criticos: [],
    });
  });

  it('exibe Central enxuta com os 5 atalhos dedicados (sem bloco empilhado) e preserva ?aba=entrada&nova=1', async () => {
    const { unmount } = render(
      <MemoryRouter initialEntries={['/regras-fiscais']}>
        <RegrasFiscais />
      </MemoryRouter>,
    );

    expect(screen.getByTestId('hub-link-saida')).toHaveAttribute('href', '/regras-fiscais/saida');
    expect(screen.getByTestId('hub-link-entrada')).toHaveAttribute('href', '/regras-fiscais/entrada');
    expect(screen.getByTestId('hub-link-simulador')).toHaveAttribute('href', '/regras-fiscais/simulador');
    expect(screen.getByTestId('hub-link-reforma-2027')).toHaveAttribute(
      'href',
      '/regras-fiscais/reforma-2027',
    );
    expect(screen.getByTestId('hub-link-legado')).toHaveAttribute('href', '/regras-fiscais/legado');
    expect(screen.queryByTestId('mock-saida-tab')).not.toBeInTheDocument();
    expect(screen.queryByTestId('mock-legado-tab')).not.toBeInTheDocument();
    unmount();

    const { unmount: unmountEntrada } = render(
      <MemoryRouter initialEntries={['/regras-fiscais?aba=entrada&nova=1&cfop=1102']}>
        <RegrasFiscais />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('mock-entrada-tab')).toHaveTextContent('AUTO_OPEN');
      expect(screen.getByTestId('mock-entrada-tab')).toHaveTextContent('1102');
    });
    unmountEntrada();

    render(
      <MemoryRouter initialEntries={['/regras-fiscais?aba=simulador']}>
        <Routes>
          <Route path="/regras-fiscais" element={<RegrasFiscais />} />
          <Route path="/regras-fiscais/simulador" element={<div>Destino Simulador</div>} />
        </Routes>
      </MemoryRouter>,
    );
    expect(screen.getByText('Destino Simulador')).toBeInTheDocument();
  });

  it('renderiza RegrasFiscaisSaidaPage com link direto para a rota do cenário', async () => {
    vi.spyOn(cenariosFiscaisSaidaService, 'getAll').mockResolvedValue([
      {
        id: 7,
        nome: 'Cenário Padrão SP',
        ativo: true,
        padrao: true,
        total_escopos: 3,
        total_configuracoes: 12,
      } as never,
    ]);

    render(
      <MemoryRouter initialEntries={['/regras-fiscais/saida']}>
        <RegrasFiscaisSaidaPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Cenário Padrão SP')).toBeInTheDocument();
    });
    expect(screen.getByRole('link', { name: 'Abrir cenário' })).toHaveAttribute(
      'href',
      '/regras-fiscais/saida/cenarios/7',
    );
  });

  it('renderiza CenarioSaidaDetalhePage, EscopoSaidaMatrizPage e RegraFiscalSaidaFormPage por rota', async () => {
    vi.spyOn(cenariosFiscaisSaidaService, 'getById').mockResolvedValue({
      id: 7,
      nome: 'Cenário Padrão SP',
      ativo: true,
      padrao: true,
    } as never);
    vi.spyOn(cenariosFiscaisSaidaService, 'getEscopos').mockResolvedValue([
      {
        id: 21,
        cenario_id: 7,
        tipo_escopo: 'NCM',
        ncm: '84818099',
        ativo: true,
        configuracoes_count: 1,
      } as never,
    ]);
    vi.spyOn(cenariosFiscaisSaidaService, 'getMatrizEscopo').mockResolvedValue({
      escopo: { id: 21, tipo_escopo: 'NCM', ncm: '84818099', ativo: true },
      ufs_sem_configuracao: ['RJ'],
      configuracoes: [
        {
          id: 55,
          uf_origem: 'SP',
          uf_destino: 'SP',
          destinatario_contribuinte: 'CONTRIBUINTE',
          cfop_venda: '5102',
          cfop_venda_st: '',
          resumo_impostos: { icms: 'CST 00', ipi: '', pis: '', cofins: '' },
          efeitos: { movimenta_estoque: true, gera_financeiro: true },
          status_configuracao: 'CONFIGURADO',
        },
      ],
    } as never);
    vi.spyOn(regrasFiscaisSaidaService, 'getById').mockResolvedValue({
      id: 55,
      cenario_id: 7,
      escopo_id: 21,
      nome: 'Venda SP',
      codigo: 'V-SP',
      ativo: true,
      prioridade: 10,
      uf_origem: 'SP',
      uf_destino: 'SP',
      destinatario_contribuinte: 'CONTRIBUINTE',
      cfop_venda: '5102',
      movimenta_estoque: true,
      gera_financeiro: true,
    } as never);

    const { unmount } = render(
      <MemoryRouter initialEntries={['/regras-fiscais/saida/cenarios/7']}>
        <Routes>
          <Route path="/regras-fiscais/saida/cenarios/:cenarioId" element={<CenarioSaidaDetalhePage />} />
        </Routes>
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(screen.getByRole('link', { name: 'Abrir matriz' })).toHaveAttribute(
        'href',
        '/regras-fiscais/saida/cenarios/7/escopos/21',
      );
    });
    unmount();

    const { unmount: unmountMatriz } = render(
      <MemoryRouter initialEntries={['/regras-fiscais/saida/cenarios/7/escopos/21']}>
        <Routes>
          <Route
            path="/regras-fiscais/saida/cenarios/:cenarioId/escopos/:escopoId"
            element={<EscopoSaidaMatrizPage />}
          />
        </Routes>
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(screen.getByRole('link', { name: 'Nova regra de saída' })).toHaveAttribute(
        'href',
        '/regras-fiscais/saida/cenarios/7/escopos/21/regras/nova',
      );
    });
    unmountMatriz();

    render(
      <MemoryRouter initialEntries={['/regras-fiscais/saida/regras/55']}>
        <Routes>
          <Route path="/regras-fiscais/saida/regras/:regraId" element={<RegraFiscalSaidaFormPage />} />
        </Routes>
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(screen.getByText('Regra Fiscal de Saída #55')).toBeInTheDocument();
      expect(screen.getByText('Ver Trilha de Auditoria')).toBeInTheDocument();
    });
  });
});
