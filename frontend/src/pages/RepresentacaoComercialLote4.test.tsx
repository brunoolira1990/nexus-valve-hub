/** Lote 4 (Representação + Comercial): confirmações em página dedicada, sem overlay. */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { RepresentadaExcluirPage } from '@/pages/representacao/RepresentacaoConfirmacoes';
import { PedidoVendaExcluirPage, PropostaExcluirPage } from '@/pages/ComercialConfirmacoes';

const repGetById = vi.fn();
const repDelete = vi.fn();
const propostaGetById = vi.fn();
const propostaDelete = vi.fn();
const pedidoGetById = vi.fn();
const pedidoDelete = vi.fn();

vi.mock('@/services/api/representacao', () => ({
  representadasService: {
    getById: (...args: unknown[]) => repGetById(...args),
    delete: (...args: unknown[]) => repDelete(...args),
  },
  contratosRepresentacaoService: { getById: vi.fn(), delete: vi.fn() },
  pedidosRepresentacaoService: { getById: vi.fn(), delete: vi.fn() },
}));

vi.mock('@/services/api/comercial', () => ({
  propostasService: {
    getById: (...args: unknown[]) => propostaGetById(...args),
    delete: (...args: unknown[]) => propostaDelete(...args),
    convertToPedido: vi.fn(),
  },
  pedidosVendaService: {
    getById: (...args: unknown[]) => pedidoGetById(...args),
    delete: (...args: unknown[]) => pedidoDelete(...args),
  },
}));

describe('Representação + Comercial Lote 4', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('excluir representada é página de confirmação com verbo real e Voltar', async () => {
    repGetById.mockResolvedValue({
      id: 3,
      razao_social: 'Fabricante Alfa LTDA',
      cnpj: '04252011000110',
      cidade: 'São Paulo',
      uf: 'SP',
      ativo: true,
    });
    repDelete.mockResolvedValue(undefined);
    render(
      <MemoryRouter initialEntries={['/representacao/representadas/3/excluir']}>
        <Routes>
          <Route
            path="/representacao/representadas/:id/excluir"
            element={<RepresentadaExcluirPage />}
          />
          <Route path="/representacao/representadas" element={<div>Lista de representadas</div>} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText('Fabricante Alfa LTDA')).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: 'Excluir empresa representada' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Voltar' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Excluir empresa representada' }));
    await waitFor(() => expect(repDelete).toHaveBeenCalledWith(3));
    expect(await screen.findByText('Lista de representadas')).toBeInTheDocument();
  });

  it('excluir proposta é página de confirmação com verbo real', async () => {
    propostaGetById.mockResolvedValue({
      id: 7,
      numero: 'PROP-7',
      cliente_nome: 'Cliente Teste',
      status: 'PENDENTE',
      valor_total: 1000,
    });
    propostaDelete.mockResolvedValue(undefined);
    render(
      <MemoryRouter initialEntries={['/propostas/7/excluir']}>
        <Routes>
          <Route path="/propostas/:id/excluir" element={<PropostaExcluirPage />} />
          <Route path="/propostas" element={<div>Lista de propostas</div>} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText('Proposta PROP-7')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Excluir proposta' }));
    await waitFor(() => expect(propostaDelete).toHaveBeenCalledWith(7));
    expect(await screen.findByText('Lista de propostas')).toBeInTheDocument();
  });

  it('excluir pedido de venda mostra consequência na proposta de origem', async () => {
    pedidoGetById.mockResolvedValue({
      id: 9,
      numero: 'PV-9',
      cliente_nome: 'Cliente Teste',
      status: 'ABERTO',
      valor_total: 2000,
    });
    pedidoDelete.mockResolvedValue(undefined);
    render(
      <MemoryRouter initialEntries={['/pedidos-venda/9/excluir']}>
        <Routes>
          <Route path="/pedidos-venda/:id/excluir" element={<PedidoVendaExcluirPage />} />
          <Route path="/pedidos-venda" element={<div>Lista de pedidos</div>} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText('Pedido de venda PV-9')).toBeInTheDocument();
    expect(screen.getByText(/voltam para pendente/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Excluir pedido de venda' }));
    await waitFor(() => expect(pedidoDelete).toHaveBeenCalledWith(9));
    expect(await screen.findByText('Lista de pedidos')).toBeInTheDocument();
  });
});
