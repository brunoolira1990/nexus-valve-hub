import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import FaltaComprarPage from './FaltaComprarPage';

vi.mock('@/services/api/config', () => ({
  default: {
    get: vi.fn(async () => ({
      data: {
        linhas: [
          {
            empresa_id: 1, empresa_nome: 'Nexus', produto_id: 5,
            produto_codigo: 'VLV-1', produto_descricao: 'Válvula esfera',
            unidade: 'PC', pedidos_abertos: '15.000', estoque_minimo: '5.000',
            saldo_disponivel: '2.000', compras_a_caminho: '3.000',
            quantidade_sugerida: '15.000',
            pedidos_venda: [{ id: 9, numero: 'PV-9', quantidade: '15.000' }],
            pedidos_compra: [],
          },
        ],
        resumo: { produtos_faltando: 1, pedidos_abertos: 1, compras_a_caminho: 0 },
      },
    })),
  },
  apiErrorMessage: () => 'erro',
}));

describe('FaltaComprarPage', () => {
  it('mostra sugerida e atalhos pré-preenchidos', async () => {
    render(
      <MemoryRouter>
        <FaltaComprarPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText(/Válvula esfera/)).toBeInTheDocument();
    expect(screen.getAllByText(/15 PC/).length).toBeGreaterThan(0);
    expect(screen.getByRole('link', { name: 'Cotar com fornecedores' })).toHaveAttribute(
      'href',
      expect.stringContaining('produto_id=5'),
    );
    expect(screen.getByRole('link', { name: 'pedido PV-9' })).toHaveAttribute(
      'href',
      '/pedidos-venda/9',
    );
  });
});
