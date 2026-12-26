import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import FinanceiroCadastros from '@/pages/financeiro/FinanceiroCadastros';

vi.mock('@/services/api/auditoria', () => ({
  auditoriaService: {
    historicoObjeto: vi.fn().mockResolvedValue({ count: 0, next: null, previous: null, results: [] }),
  },
}));
import { ModuleTabs } from '@/components/pattern/ModuleTabs';
import { getNavigationModule, resolveNavigation } from '@/config/navigation';
import {
  contaFinanceiraTipoBanco,
  labelBancoContaListagem,
  validarContaFinanceiraForm,
} from '@/lib/financeiroUi';

vi.mock('@/hooks/useDashboardPermissoes', () => ({
  useDashboardPermissoes: () => ({ permissoes: [] }),
}));

const listContas = vi.fn();
const createConta = vi.fn();
const listCategorias = vi.fn();
const listCentrosCusto = vi.fn();

vi.mock('@/services/api/financeiro', () => ({
  financeiroService: {
    listContas: (...args: unknown[]) => listContas(...args),
    createConta: (...args: unknown[]) => createConta(...args),
    updateConta: vi.fn(),
    deleteConta: vi.fn(),
    listCategorias: (...args: unknown[]) => listCategorias(...args),
    listCentrosCusto: (...args: unknown[]) => listCentrosCusto(...args),
  },
}));

describe('financeiroUi 4.0.14.1.1 — conta tipo Banco', () => {
  it('listagem exibe banco quando tipo Banco tem banco preenchido', () => {
    expect(labelBancoContaListagem({ tipo: 'BANCO', banco: 'Itaú' })).toBe('Itaú');
  });

  it('listagem exibe Não informado para Banco sem banco', () => {
    expect(labelBancoContaListagem({ tipo: 'BANCO', banco: '' })).toBe('Não informado');
  });

  it('listagem exibe — para Caixa/Carteira sem banco', () => {
    expect(labelBancoContaListagem({ tipo: 'CAIXA' })).toBe('—');
    expect(labelBancoContaListagem({ tipo: 'CARTEIRA', banco: 'X' })).toBe('—');
  });

  it('validação exige banco para tipo Banco', () => {
    expect(
      validarContaFinanceiraForm({
        nome: 'Conta',
        tipo: 'BANCO',
        banco: '',
        agencia: '',
        conta: '',
        ativo: true,
        observacoes: '',
      }),
    ).toMatch(/banco/i);
    expect(contaFinanceiraTipoBanco('BANCO')).toBe(true);
    expect(contaFinanceiraTipoBanco('CAIXA')).toBe(false);
  });

  it('validação não exige banco para Caixa', () => {
    expect(
      validarContaFinanceiraForm({
        nome: 'Caixa loja',
        tipo: 'CAIXA',
        banco: '',
        agencia: '',
        conta: '',
        ativo: true,
        observacoes: '',
      }),
    ).toBeNull();
  });
});

describe('FinanceiroCadastros 4.0.14.1.1 — página dedicada conta', () => {
  beforeEach(() => {
    listContas.mockResolvedValue({ results: [] });
    listCategorias.mockResolvedValue({ results: [] });
    listCentrosCusto.mockResolvedValue({ results: [] });
    createConta.mockResolvedValue({ id: 1 });
  });

  it('página mostra campos bancários quando Tipo = Banco', async () => {
    render(
      <MemoryRouter initialEntries={['/financeiro/cadastros']}>
        <Routes>
          <Route path="/financeiro/cadastros" element={<FinanceiroCadastros />} />
          <Route path="/financeiro/cadastros/contas/nova" element={<FinanceiroCadastros cadastro="contas" acao="nova" />} />
          <Route path="/financeiro/cadastros/contas/:id/editar" element={<FinanceiroCadastros cadastro="contas" acao="editar" />} />
          <Route path="/financeiro/cadastros/contas/:id/excluir" element={<FinanceiroCadastros cadastro="contas" acao="excluir" />} />
          <Route path="/financeiro/cadastros/categorias/nova" element={<FinanceiroCadastros cadastro="categorias" acao="nova" />} />
          <Route path="/financeiro/cadastros/categorias/:id/editar" element={<FinanceiroCadastros cadastro="categorias" acao="editar" />} />
          <Route path="/financeiro/cadastros/categorias/:id/excluir" element={<FinanceiroCadastros cadastro="categorias" acao="excluir" />} />
          <Route path="/financeiro/cadastros/centros/nova" element={<FinanceiroCadastros cadastro="centros" acao="nova" />} />
          <Route path="/financeiro/cadastros/centros/:id/editar" element={<FinanceiroCadastros cadastro="centros" acao="editar" />} />
          <Route path="/financeiro/cadastros/centros/:id/excluir" element={<FinanceiroCadastros cadastro="centros" acao="excluir" />} />
        </Routes>
      </MemoryRouter>,
    );
    await waitFor(() => expect(listContas).toHaveBeenCalled());
    fireEvent.click(screen.getByRole('button', { name: /nova conta/i }));
    fireEvent.change(screen.getByLabelText(/^tipo$/i), { target: { value: 'BANCO' } });
    expect(document.getElementById('conta-banco')).toBeInTheDocument();
    expect(document.getElementById('conta-agencia')).toBeInTheDocument();
    expect(document.getElementById('conta-conta')).toBeInTheDocument();
  });

  it('página esconde campos bancários quando Tipo = Caixa', async () => {
    render(
      <MemoryRouter initialEntries={['/financeiro/cadastros']}>
        <Routes>
          <Route path="/financeiro/cadastros" element={<FinanceiroCadastros />} />
          <Route path="/financeiro/cadastros/contas/nova" element={<FinanceiroCadastros cadastro="contas" acao="nova" />} />
          <Route path="/financeiro/cadastros/contas/:id/editar" element={<FinanceiroCadastros cadastro="contas" acao="editar" />} />
          <Route path="/financeiro/cadastros/contas/:id/excluir" element={<FinanceiroCadastros cadastro="contas" acao="excluir" />} />
          <Route path="/financeiro/cadastros/categorias/nova" element={<FinanceiroCadastros cadastro="categorias" acao="nova" />} />
          <Route path="/financeiro/cadastros/categorias/:id/editar" element={<FinanceiroCadastros cadastro="categorias" acao="editar" />} />
          <Route path="/financeiro/cadastros/categorias/:id/excluir" element={<FinanceiroCadastros cadastro="categorias" acao="excluir" />} />
          <Route path="/financeiro/cadastros/centros/nova" element={<FinanceiroCadastros cadastro="centros" acao="nova" />} />
          <Route path="/financeiro/cadastros/centros/:id/editar" element={<FinanceiroCadastros cadastro="centros" acao="editar" />} />
          <Route path="/financeiro/cadastros/centros/:id/excluir" element={<FinanceiroCadastros cadastro="centros" acao="excluir" />} />
        </Routes>
      </MemoryRouter>,
    );
    await waitFor(() => expect(listContas).toHaveBeenCalled());
    fireEvent.click(screen.getByRole('button', { name: /nova conta/i }));
    fireEvent.change(screen.getByLabelText(/^tipo$/i), { target: { value: 'BANCO' } });
    fireEvent.change(screen.getByLabelText(/^tipo$/i), { target: { value: 'CAIXA' } });
    expect(document.getElementById('conta-banco')).not.toBeInTheDocument();
  });

  it('listagem exibe banco cadastrado para conta tipo Banco', async () => {
    listContas.mockResolvedValue({
      results: [{ id: 1, nome: 'Conta Itaú', tipo: 'BANCO', tipo_label: 'Banco', banco: 'Itaú', ativo: true }],
    });
    render(
      <MemoryRouter initialEntries={['/financeiro/cadastros']}>
        <Routes>
          <Route path="/financeiro/cadastros" element={<FinanceiroCadastros />} />
          <Route path="/financeiro/cadastros/contas/nova" element={<FinanceiroCadastros cadastro="contas" acao="nova" />} />
          <Route path="/financeiro/cadastros/contas/:id/editar" element={<FinanceiroCadastros cadastro="contas" acao="editar" />} />
          <Route path="/financeiro/cadastros/contas/:id/excluir" element={<FinanceiroCadastros cadastro="contas" acao="excluir" />} />
          <Route path="/financeiro/cadastros/categorias/nova" element={<FinanceiroCadastros cadastro="categorias" acao="nova" />} />
          <Route path="/financeiro/cadastros/categorias/:id/editar" element={<FinanceiroCadastros cadastro="categorias" acao="editar" />} />
          <Route path="/financeiro/cadastros/categorias/:id/excluir" element={<FinanceiroCadastros cadastro="categorias" acao="excluir" />} />
          <Route path="/financeiro/cadastros/centros/nova" element={<FinanceiroCadastros cadastro="centros" acao="nova" />} />
          <Route path="/financeiro/cadastros/centros/:id/editar" element={<FinanceiroCadastros cadastro="centros" acao="editar" />} />
          <Route path="/financeiro/cadastros/centros/:id/excluir" element={<FinanceiroCadastros cadastro="centros" acao="excluir" />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByText('Itaú')).toBeInTheDocument();
  });
});

describe('navegação Financeiro — aba ativa', () => {
  it('rota /financeiro/cadastros não é aba do protótipo', () => {
    const resolved = resolveNavigation('/financeiro/cadastros');
    expect(resolved.module?.label).toBe('Financeiro');
    expect(resolved.tab).toBeNull();
  });

  it('rota /financeiro ativa apenas Visão geral', () => {
    const resolved = resolveNavigation('/financeiro');
    expect(resolved.module?.label).toBe('Financeiro');
    expect(resolved.tab?.label).toBe('Visão geral');
  });

  it('abas do protótipo não destacam nada em /financeiro/cadastros', () => {
    const module = getNavigationModule('financeiro');
    const resolved = resolveNavigation('/financeiro/cadastros');
    render(
      <MemoryRouter initialEntries={['/financeiro/cadastros']}>
        {module ? <ModuleTabs module={module} activeTabId={resolved.tab?.id} /> : null}
      </MemoryRouter>,
    );
    expect(screen.queryByRole('link', { name: 'Cadastros' })).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Resultado da empresa' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Visão geral' })).not.toHaveAttribute('aria-current');
  });

  it('abas destacam só Visão geral em /financeiro', () => {
    const module = getNavigationModule('financeiro');
    const resolved = resolveNavigation('/financeiro');
    render(
      <MemoryRouter initialEntries={['/financeiro']}>
        {module ? <ModuleTabs module={module} activeTabId={resolved.tab?.id} /> : null}
      </MemoryRouter>,
    );
    expect(screen.getByRole('link', { name: 'Visão geral' })).toHaveAttribute('aria-current', 'page');
    expect(screen.queryByRole('link', { name: 'Cadastros' })).not.toBeInTheDocument();
  });
});
