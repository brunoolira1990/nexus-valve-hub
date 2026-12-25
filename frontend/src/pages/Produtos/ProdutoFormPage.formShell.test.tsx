/**
 * Ficha de edição do Produto (Sprint 3.16): PageHeader → FormShell com rail de Chatter.
 * O "Salvar" já vivia nesta página, então o teste garante o shell e o rail.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { toast } from 'sonner';
import ProdutoFormPage from '@/pages/Produtos/ProdutoFormPage';
import { familiasProdutoService, produtosService } from '@/services/api/produtos';
import type { Produto } from '@/types';

vi.mock('sonner', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

const PRODUTO = vi.hoisted(() => ({
  id: 77,
  codigo_completo: 'VAL-ESF-INOX-2',
  descricao: 'VÁLVULA DE ESFERA INOX 316 2 POL',
  ativo: true,
  ncm: '',
  familia: null,
  familia_detalhes: null,
}));

vi.mock('@/services/api/produtos', () => ({
  produtosService: {
    getById: vi.fn().mockResolvedValue(PRODUTO as unknown as Produto),
    create: vi.fn(),
    update: vi.fn(),
    search: vi.fn().mockResolvedValue([]),
  },
  familiasProdutoService: {
    getAll: vi.fn().mockResolvedValue([]),
    getById: vi.fn().mockResolvedValue(null),
  },
  ncmApiService: { search: vi.fn().mockResolvedValue([]) },
  roscasConexaoService: { getAll: vi.fn().mockResolvedValue([]) },
  schedulesEspessuraService: { getAll: vi.fn().mockResolvedValue([]) },
  polegadasService: { getAll: vi.fn().mockResolvedValue([]) },
  familiaVariacoesService: {
    listRoscasPermitidas: vi.fn().mockResolvedValue([]),
    listSchedulesPermitidos: vi.fn().mockResolvedValue([]),
    listPolegadasPermitidas: vi.fn().mockResolvedValue([]),
  },
}));

vi.mock('@/services/api/materiais', () => ({
  materiaisService: { getAll: vi.fn().mockResolvedValue([]) },
}));

vi.mock('@/services/api/produtoComposicao', () => ({
  listProdutoComposicoes: vi.fn().mockResolvedValue([]),
  createProdutoComposicao: vi.fn(),
  updateProdutoComposicao: vi.fn(),
  deleteProdutoComposicao: vi.fn(),
}));

function renderComRota(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/produtos/novo" element={<ProdutoFormPage />} />
        <Route path="/produtos/:id/editar" element={<ProdutoFormPage />} />
        <Route path="/produtos" element={<div>Lista de produtos</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('ProdutoFormPage — FormShell sem rail, histórico recolhido', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('edição: shell com código no título, Salvar/Descartar e histórico recolhido', async () => {
    renderComRota('/produtos/77/editar');

    const header = await screen.findByTestId('form-shell-header');
    expect(header).toHaveTextContent('VAL-ESF-INOX-2');
    // 'Salvar' existe no cabeçalho e no rodapé mobile: a checagem é a do cabeçalho.
    expect(within(header).getByRole('button', { name: 'Salvar' })).toBeInTheDocument();
    expect(within(header).getByRole('button', { name: 'Descartar' })).toBeInTheDocument();
    expect(screen.queryByTestId('form-shell-rail')).not.toBeInTheDocument();
    const secao = await screen.findByTestId('historico-notas-section');
    expect(secao).not.toHaveAttribute('open');
    expect(await screen.findByTestId('chatter-tabs')).toBeInTheDocument();
    // Opções de composição não devem ser buscadas na montagem antes de abrir o Painel Avançado.
    expect(produtosService.search).not.toHaveBeenCalled();
  });

  it('carrega opções de composição sob demanda com limite <= 100 ao abrir o Painel Avançado', async () => {
    renderComRota('/produtos/77/editar');

    await screen.findByTestId('form-shell-header');
    expect(produtosService.search).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole('button', { name: /Painel Avançado/i }));

    await waitFor(() => {
      expect(produtosService.search).toHaveBeenCalledWith('', 100);
    });
  });

  it('exibe toast.error imediatamente na primeira falha de validação ao salvar', async () => {
    renderComRota('/produtos/novo');

    const header = await screen.findByTestId('form-shell-header');
    fireEvent.click(within(header).getByRole('button', { name: 'Salvar' }));

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith('Informe a descrição do produto.');
    });
  });

  it('recarrega famílias ao clicar em Atualizar e ao voltar o foco após + Nova família', async () => {
    const openSpy = vi.spyOn(window, 'open').mockImplementation(() => null);
    renderComRota('/produtos/novo');

    await waitFor(() => {
      expect(familiasProdutoService.getAll).toHaveBeenCalledTimes(1);
    });

    fireEvent.click(screen.getByRole('button', { name: /Atualizar/i }));
    await waitFor(() => {
      expect(familiasProdutoService.getAll).toHaveBeenCalledTimes(2);
    });

    fireEvent.click(screen.getByRole('button', { name: /\+ Nova família/i }));
    expect(openSpy).toHaveBeenCalledWith('/familias/nova', '_blank');

    fireEvent(window, new Event('focus'));
    await waitFor(() => {
      expect(familiasProdutoService.getAll).toHaveBeenCalledTimes(3);
    });
    openSpy.mockRestore();
  });

  it('novo produto: histórico vazio não ocupa espaço nem lateral', async () => {
    renderComRota('/produtos/novo');

    await screen.findByTestId('form-shell-header');
    expect(screen.queryByTestId('form-shell-rail')).not.toBeInTheDocument();
    expect(screen.queryByTestId('historico-notas-section')).not.toBeInTheDocument();
  });
});
