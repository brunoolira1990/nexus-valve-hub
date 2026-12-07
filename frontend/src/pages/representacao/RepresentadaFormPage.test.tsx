import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import RepresentadaFormPage from '@/pages/representacao/RepresentadaFormPage';

const createMock = vi.fn();
const getByIdMock = vi.fn();
const fornecedorSearchMock = vi.fn();
const fornecedorGetByIdMock = vi.fn();

vi.mock('@/services/api/representacao', () => ({
  representadasService: {
    create: (...args: unknown[]) => createMock(...args),
    update: vi.fn(),
    getById: (...args: unknown[]) => getByIdMock(...args),
  },
  filiaisRepresentadaService: { create: vi.fn(), delete: vi.fn() },
  contatosRepresentadaService: { create: vi.fn(), delete: vi.fn() },
}));

vi.mock('@/services/api/fornecedores', () => ({
  fornecedoresService: {
    search: (...args: unknown[]) => fornecedorSearchMock(...args),
    getById: (...args: unknown[]) => fornecedorGetByIdMock(...args),
  },
}));

vi.mock('@/services/api/clientes', () => ({
  clientesService: {
    search: vi.fn().mockResolvedValue([]),
    getById: vi.fn(),
  },
}));

vi.mock('@/services/api/auditoria', () => ({
  auditoriaService: {
    historicoObjeto: vi.fn().mockResolvedValue({ count: 0, next: null, previous: null, results: [] }),
  },
}));

function renderRota(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/representacao/representadas/nova" element={<RepresentadaFormPage />} />
        <Route path="/representacao/representadas/:id" element={<RepresentadaFormPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('RepresentadaFormPage', () => {
  beforeEach(() => {
    createMock.mockReset();
    getByIdMock.mockReset();
    fornecedorSearchMock.mockReset();
    fornecedorGetByIdMock.mockReset();
  });

  it('seleciona fornecedor no topo via AsyncAutocomplete, autopreenche dados e salva vinculado', async () => {
    const fornecedorExemplo = {
      id: 77,
      razao_social: 'Fabricante Origem ERP LTDA',
      nome_fantasia: 'Origem ERP',
      cnpj: '04252011000110',
      ie: '123456789',
      inscricao_municipal: '654321',
      cnae: '2813500',
      regime_tributario: 'Lucro Real',
      logradouro: 'Av. Industrial',
      numero: '500',
      complemento: 'Galpão 2',
      bairro: 'Distrito Industrial',
      cidade: 'Campinas',
      uf: 'SP',
      cep: '13000-000',
      telefone: '(19) 3333-4444',
      telefone_alternativo: '',
      email: 'comercial@origem.example',
      email_nf: 'fiscal@origem.example',
      contato_responsavel: 'Maria Gestora',
    };
    fornecedorSearchMock.mockResolvedValue([fornecedorExemplo]);
    fornecedorGetByIdMock.mockResolvedValue(fornecedorExemplo);
    createMock.mockResolvedValue({ id: 42, ...fornecedorExemplo, fornecedor_vinculado: 77, ativo: true });
    getByIdMock.mockResolvedValue({
      id: 42,
      ...fornecedorExemplo,
      fornecedor_vinculado: 77,
      ativo: true,
      filiais_autorizadas: [],
      contatos: [],
    });

    renderRota('/representacao/representadas/nova');

    expect(await screen.findByText('Selecionar Fornecedor já cadastrado no ERP')).toBeInTheDocument();
    // Atalho visível para /fornecedores/novo
    const atalhoFornecedor = screen.getByRole('link', { name: /Cadastrar novo fornecedor/i });
    expect(atalhoFornecedor).toHaveAttribute('href', '/fornecedores/novo');

    const inputBusca = screen.getByPlaceholderText(/Buscar fornecedor por razão social/i);
    fireEvent.focus(inputBusca);
    fireEvent.change(inputBusca, { target: { value: 'Origem' } });

    const opcao = await screen.findByRole('button', { name: /Fabricante Origem ERP LTDA/i });
    fireEvent.click(opcao);

    await waitFor(() => {
      expect((screen.getByLabelText(/Razão Social/i) as HTMLInputElement).value).toBe(
        'Fabricante Origem ERP LTDA',
      );
    });
    expect((screen.getByLabelText(/^CNPJ/i) as HTMLInputElement).value).toBe('04252011000110');
    expect((screen.getByLabelText(/Cidade/i) as HTMLInputElement).value).toBe('Campinas');
    expect((screen.getByLabelText(/E-mail Fiscal/i) as HTMLInputElement).value).toBe(
      'fiscal@origem.example',
    );

    // Campos secundários começam recolhidos para manter o formulário principal enxuto
    expect(screen.queryByLabelText(/Código IBGE Município/i)).not.toBeInTheDocument();
    fireEvent.click(
      screen.getByRole('button', {
        name: /Dados fiscais, endereço completo e vínculo financeiro/i,
      }),
    );

    // Usuário continua livre para ajustar campo específico de representação ao expandir
    fireEvent.change(await screen.findByLabelText(/Código IBGE Município/i), {
      target: { value: '3509502' },
    });

    const btnSalvar = within(screen.getByTestId('form-shell-header')).getByRole('button', {
      name: 'Salvar',
    });
    fireEvent.click(btnSalvar);

    await waitFor(() => expect(createMock).toHaveBeenCalledTimes(1));
    expect(createMock).toHaveBeenCalledWith(
      expect.objectContaining({
        fornecedor_vinculado: 77,
        razao_social: 'Fabricante Origem ERP LTDA',
        cnpj: '04252011000110',
        codigo_municipio_ibge: '3509502',
      }),
    );
  });

  it('mostra atalho de cadastro no rodapé do autocomplete quando busca não encontra fornecedor', async () => {
    fornecedorSearchMock.mockResolvedValue([]);
    renderRota('/representacao/representadas/nova');

    const inputBusca = await screen.findByPlaceholderText(/Buscar fornecedor por razão social/i);
    fireEvent.focus(inputBusca);
    fireEvent.change(inputBusca, { target: { value: 'Inexistente' } });

    expect(await screen.findByText('Nenhum fornecedor encontrado.')).toBeInTheDocument();
    const linkRodape = screen.getByRole('link', { name: /Não encontrou\? Cadastrar novo fornecedor/i });
    expect(linkRodape).toHaveAttribute('href', '/fornecedores/novo');
  });
});
