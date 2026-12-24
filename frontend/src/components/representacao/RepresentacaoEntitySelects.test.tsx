import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import {
  RepresentadaSearchSelect,
  mesclarRepresentadasEFornecedores,
} from '@/components/representacao/RepresentacaoEntitySelects';
import type { Fornecedor } from '@/types';
import type { EmpresaRepresentada } from '@/types/representacao';

const searchRepresentadasMock = vi.fn();
const vincularFornecedorMock = vi.fn();
const searchFornecedoresMock = vi.fn();

vi.mock('@/services/api/representacao', () => ({
  representadasService: {
    search: (...args: unknown[]) => searchRepresentadasMock(...args),
    vincularFornecedor: (...args: unknown[]) => vincularFornecedorMock(...args),
  },
}));

vi.mock('@/services/api/fornecedores', () => ({
  fornecedoresService: {
    search: (...args: unknown[]) => searchFornecedoresMock(...args),
  },
}));

vi.mock('@/services/api/clientes', () => ({ clientesService: { search: vi.fn() } }));
vi.mock('@/services/api/empresas', () => ({ empresasService: { getAll: vi.fn() } }));
vi.mock('@/services/api/config', () => ({
  apiErrorMessage: () => 'Erro ao vincular fornecedor.',
}));
vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

function representada(parcial: Partial<EmpresaRepresentada>): EmpresaRepresentada {
  return {
    id: 1,
    razao_social: 'Representada LTDA',
    nome_fantasia: '',
    cnpj: '04252011000110',
    cidade: 'São Paulo',
    uf: 'SP',
    fornecedor_vinculado: null,
    ativo: true,
    ...parcial,
  } as EmpresaRepresentada;
}

function fornecedor(parcial: Partial<Fornecedor>): Fornecedor {
  return {
    id: 7,
    razao_social: 'FV Sistemas Hidraulicos LTDA',
    nome_fantasia: 'FV Sistemas',
    cnpj: '60701190000104',
    cidade: 'São Paulo',
    uf: 'SP',
    ativo: true,
    ...parcial,
  } as Fornecedor;
}

describe('mesclarRepresentadasEFornecedores', () => {
  it('inclui fornecedor ainda não vinculado e deduplica quem já é representada', () => {
    const rep = representada({ id: 3, fornecedor_vinculado: 7 });
    const jaRepresentada = fornecedor({ id: 7 });
    const mesmoCnpj = fornecedor({ id: 8, cnpj: '04.252.011/0001-10' });
    const novo = fornecedor({ id: 9, razao_social: 'Outra Fornecedora LTDA', cnpj: '11222333000181' });
    const inativo = fornecedor({ id: 10, cnpj: '11444777000161', ativo: false });

    const opcoes = mesclarRepresentadasEFornecedores(
      [rep],
      [jaRepresentada, mesmoCnpj, novo, inativo],
    );

    expect(opcoes.map((o) => o.chave)).toEqual(['representada-3', 'fornecedor-9']);
    expect(opcoes[1].fornecedor?.razao_social).toBe('Outra Fornecedora LTDA');
  });
});

describe('RepresentadaSearchSelect — busca mesclada com fornecedores', () => {
  beforeEach(() => {
    searchRepresentadasMock.mockReset();
    vincularFornecedorMock.mockReset();
    searchFornecedoresMock.mockReset();
  });

  it('mostra fornecedor cadastrado e, ao selecionar, vincula e entrega a representada', async () => {
    searchRepresentadasMock.mockResolvedValue([]);
    searchFornecedoresMock.mockResolvedValue([fornecedor({})]);
    const vinculada = representada({
      id: 42,
      razao_social: 'FV Sistemas Hidraulicos LTDA',
      cnpj: '60701190000104',
      fornecedor_vinculado: 7,
    });
    vincularFornecedorMock.mockResolvedValue(vinculada);
    const onSelect = vi.fn();

    render(
      <MemoryRouter>
        <RepresentadaSearchSelect
          valueId={null}
          selectedRepresentada={null}
          onSelect={onSelect}
          onClear={vi.fn()}
        />
      </MemoryRouter>,
    );

    const input = screen.getByPlaceholderText(/Buscar empresa representada por razão social/);
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: 'fv' } });

    expect(await screen.findByText('Fornecedor cadastrado', {}, { timeout: 3000 })).toBeTruthy();
    fireEvent.click(screen.getByText('FV Sistemas Hidraulicos LTDA'));

    await waitFor(() => expect(vincularFornecedorMock).toHaveBeenCalledWith(7));
    await waitFor(() => expect(onSelect).toHaveBeenCalledWith(vinculada));
  });

  it('representada já cadastrada é selecionada direto, sem vincular fornecedor', async () => {
    const rep = representada({ id: 3, razao_social: 'Representada Pronta LTDA' });
    searchRepresentadasMock.mockResolvedValue([rep]);
    searchFornecedoresMock.mockResolvedValue([]);
    const onSelect = vi.fn();

    render(
      <MemoryRouter>
        <RepresentadaSearchSelect
          valueId={null}
          selectedRepresentada={null}
          onSelect={onSelect}
          onClear={vi.fn()}
        />
      </MemoryRouter>,
    );

    const input = screen.getByPlaceholderText(/Buscar empresa representada por razão social/);
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: 'representada' } });

    fireEvent.click(await screen.findByText('Representada Pronta LTDA', {}, { timeout: 3000 }));

    await waitFor(() => expect(onSelect).toHaveBeenCalledWith(rep));
    expect(vincularFornecedorMock).not.toHaveBeenCalled();
  });
});
