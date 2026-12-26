import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import ComissoesMetasPage from './ComissoesMetasPage';
import { vendedoresService } from '@/services/api/vendedores';

vi.mock('@/services/api/vendedores', () => ({
  vendedoresService: {
    list: vi.fn(),
    getPainelComissoes: vi.fn(),
    getFaixas: vi.fn(),
    salvarMeta: vi.fn(),
    criarFaixa: vi.fn(),
    removerFaixa: vi.fn(),
    registrarAjuste: vi.fn(),
    fecharComissao: vi.fn(),
  },
}));

describe('Comissões e metas (Onda 2)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(vendedoresService.list).mockResolvedValue([
      {
        id: 1, nome: 'Vendedor Interno', codigo: '', tipo: 'INTERNO',
        comissao_percentual: '2.00', ativo: true,
      },
    ]);
    vi.mocked(vendedoresService.getFaixas).mockResolvedValue([
      {
        id: 5, vendedor_id: 1, vendedor_nome: 'Vendedor Interno',
        empresa_id: null, atingimento_minimo_percentual: '100.00',
        comissao_percentual: '3.00',
      },
    ]);
    vi.mocked(vendedoresService.getPainelComissoes).mockResolvedValue({
      competencia: '2026-12',
      total_base_faturada: '10000.00',
      total_comissao_liquida: '300.00',
      vendedores_com_meta: 1,
      vendedores_bateram_meta: 1,
      metas_equipe: [
        {
          empresa_id: 1, empresa_nome: 'Nexus', meta_valor: '30000.00',
          base_faturada: '10000.00', atingimento_percentual: '33.33',
        },
      ],
      linhas: [
        {
          posicao: 1, vendedor_id: 1, vendedor_nome: 'Vendedor Interno',
          tipo: 'INTERNO', empresa_id: 1, empresa_nome: 'Nexus',
          pedidos_faturados: 1, base_faturada: '10000.00',
          meta_valor: '10000.00', atingimento_percentual: '100.00',
          falta_para_meta: '0.00', comissao_percentual_base: '2.00',
          comissao_percentual_aplicado: '3.00', comissao_bruta: '300.00',
          total_estornos: '0.00', comissao_liquida: '300.00',
          fechamento_id: null, fechamento_status: null,
          titulo_financeiro_id: null,
          detalhe: [
            {
              faturamento_id: 9, pedido_id: 3, pedido_numero: 'PED-1',
              cliente_nome: 'Cliente X', empresa_id: 1,
              data: '2026-12-10', base: '10000.00',
            },
          ],
          ajustes: [],
        },
      ],
    });
    vi.mocked(vendedoresService.fecharComissao).mockResolvedValue({
      id: 1, vendedor_id: 1, empresa_id: 1, competencia: '2026-12',
      base_faturada: '10000.00', meta_valor: '10000.00',
      atingimento_percentual: '100.00', comissao_percentual_aplicado: '3.00',
      comissao_bruta: '300.00', total_estornos: '0.00',
      comissao_liquida: '300.00', status: 'FECHADO',
      titulo_financeiro_id: 42,
    });
  });

  it('mostra ranking com meta batida, faixa e extrato sem modal', async () => {
    render(<MemoryRouter><ComissoesMetasPage /></MemoryRouter>);
    expect(await screen.findByText(/1º · Vendedor Interno/)).toBeTruthy();
    expect(screen.getByText(/meta batida/)).toBeTruthy();
    expect(screen.getByText(/Bateram a meta/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Extrato' }));
    expect(await screen.findByRole('link', { name: 'PED-1' })).toBeTruthy();
    expect(screen.getByText(/Cliente X/)).toBeTruthy();
  });

  it('fecha o mês e avisa o título a pagar gerado', async () => {
    render(<MemoryRouter><ComissoesMetasPage /></MemoryRouter>);
    expect(await screen.findByText(/1º · Vendedor Interno/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Fechar mês' }));
    expect(await screen.findByText(/título a pagar #42/)).toBeTruthy();
    expect(vendedoresService.fecharComissao).toHaveBeenCalled();
  });
});
