import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import VendedoresExternosPage from './VendedoresExternosPage';
import { vendedoresService } from '@/services/api/vendedores';

vi.mock('@/services/api/vendedores', () => ({
  vendedoresService: {
    list: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    getCarteira: vi.fn(),
    addCarteira: vi.fn(),
    removeCarteira: vi.fn(),
    getComissoes: vi.fn(),
  },
}));

vi.mock('@/services/api/clientes', () => ({
  clientesService: { search: vi.fn() },
}));

describe('Vendedores externos (Onda 2, M4)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(vendedoresService.list).mockResolvedValue([
      {
        id: 1, nome: 'Rep Externo', codigo: '', tipo: 'EXTERNO',
        tipo_display: 'Externo', comissao_percentual: '5.00',
        clientes_carteira: 2, ativo: true, usuario_id: 9,
      },
    ]);
    vi.mocked(vendedoresService.getComissoes).mockResolvedValue({
      inicio: null,
      fim: null,
      total_base_faturada: '9500.00',
      total_comissao: '475.00',
      vendedores: [
        {
          vendedor_id: 1, vendedor_nome: 'Rep Externo', tipo: 'EXTERNO',
          comissao_percentual: '5.00', pedidos_faturados: 1,
          base_faturada: '9500.00', comissao_total: '475.00', detalhe: [],
        },
      ],
    });
    vi.mocked(vendedoresService.getCarteira).mockResolvedValue([
      {
        id: 7, vendedor: 1, cliente: 3, cliente_nome: 'Cliente Carteira',
        cliente_cnpj: '00.000.000/0001-00', cliente_cidade: 'São Paulo',
        cliente_uf: 'SP', ativo: true, desde: '2026-12-23', observacoes: '',
      },
    ]);
  });

  it('lista vendedor externo, comissão e carteira sem modal', async () => {
    render(<VendedoresExternosPage />);
    expect(await screen.findByText('Rep Externo')).toBeTruthy();
    expect(screen.getByText(/Total de comissões/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Carteira' }));
    expect(await screen.findByText(/Cliente Carteira/)).toBeTruthy();
    await waitFor(() =>
      expect(vendedoresService.getCarteira).toHaveBeenCalledWith(1),
    );
  });

  it('cadastra vendedor externo pelo formulário inline', async () => {
    vi.mocked(vendedoresService.create).mockResolvedValue({
      id: 2, nome: 'Novo Rep', codigo: '', ativo: true,
    });
    render(<VendedoresExternosPage />);
    await screen.findByText('Rep Externo');
    fireEvent.click(screen.getByRole('button', { name: 'Novo vendedor' }));
    fireEvent.change(screen.getByLabelText('Nome'), {
      target: { value: 'Novo Rep' },
    });
    fireEvent.change(screen.getByLabelText('Comissão (%)'), {
      target: { value: '3,5' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Salvar vendedor' }));
    await waitFor(() =>
      expect(vendedoresService.create).toHaveBeenCalledWith(
        expect.objectContaining({
          nome: 'Novo Rep', tipo: 'EXTERNO', comissao_percentual: '3.5',
        }),
      ),
    );
  });
});
