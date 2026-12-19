/** Lote 2 (Cadastros): confirmação e formulário em página dedicada, sem overlay. */
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { FornecedorExcluirPage } from '@/pages/CadastrosConfirmacoes';
import EmpresaFormPage from '@/pages/EmpresaFormPage';

const fornecedorGetById = vi.fn();
const fornecedorDelete = vi.fn();
const empresasGetAll = vi.fn();

vi.mock('@/services/api/fornecedores', () => ({
  fornecedoresService: {
    getById: (...args: unknown[]) => fornecedorGetById(...args),
    delete: (...args: unknown[]) => fornecedorDelete(...args),
  },
}));

vi.mock('@/services/api/empresas', () => ({
  empresasService: {
    getAll: (...args: unknown[]) => empresasGetAll(...args),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    delete: vi.fn(),
  },
}));

vi.mock('@/services/api/transportadoras', () => ({
  transportadorasService: { getById: vi.fn(), delete: vi.fn() },
}));

vi.mock('@/services/api/colaboradores', () => ({
  colaboradoresService: { getById: vi.fn(), delete: vi.fn() },
}));

vi.mock('@/services/api/fiscal', () => ({
  nfeNumeracoesService: { listByEmpresa: vi.fn().mockResolvedValue([]), update: vi.fn() },
}));

vi.mock('@/services/api/consulta', () => ({
  consultaCep: vi.fn(),
  consultaCnpj: vi.fn(),
}));

describe('Cadastros Lote 2', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    empresasGetAll.mockResolvedValue([]);
  });

  it('excluir fornecedor é página de confirmação com verbo real e Voltar', async () => {
    fornecedorGetById.mockResolvedValue({
      id: 7,
      razao_social: 'Fornecedor Teste LTDA',
      cnpj: '04252011000110',
      cidade: 'São Paulo',
      uf: 'SP',
      ativo: true,
    });
    fornecedorDelete.mockResolvedValue(undefined);
    render(
      <MemoryRouter initialEntries={['/fornecedores/7/excluir']}>
        <Routes>
          <Route path="/fornecedores/:id/excluir" element={<FornecedorExcluirPage />} />
          <Route path="/fornecedores" element={<div>Lista de fornecedores</div>} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText('Fornecedor Teste LTDA')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Excluir fornecedor' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Voltar' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Excluir fornecedor' }));
    await waitFor(() => expect(fornecedorDelete).toHaveBeenCalledWith(7));
    expect(await screen.findByText('Lista de fornecedores')).toBeInTheDocument();
  });

  it('nova empresa é formulário dedicado com Voltar e Salvar empresa', async () => {
    render(
      <MemoryRouter initialEntries={['/empresas/nova']}>
        <Routes>
          <Route path="/empresas/nova" element={<EmpresaFormPage />} />
          <Route path="/empresas" element={<div>Lista de empresas</div>} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByLabelText(/Razão Social/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Voltar/i })).toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: /Salvar empresa/i }).length).toBeGreaterThan(0);
    expect(screen.getByText(/Salve a empresa para configurar a numeração NF-e/i)).toBeInTheDocument();
  });
});
