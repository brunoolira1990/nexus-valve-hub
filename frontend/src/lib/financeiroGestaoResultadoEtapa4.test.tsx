import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import MargemRentabilidadePage from '@/pages/financeiro/MargemRentabilidadePage';
import { financeiroService } from '@/services/api/financeiro';
import { SIDEBAR_MENU_ITEMS } from '@/config/sidebarMenuConfig';
import { resolveActiveSidebarSection } from '@/lib/sidebarNav';

describe('Financeiro Gestão de Resultado — Etapa 4 (Margem Realizada × Prevista)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('resolve /gestao-resultado/margem na seção Gestão de Resultado do menu lateral', () => {
    expect(resolveActiveSidebarSection('/gestao-resultado/margem', SIDEBAR_MENU_ITEMS)).toBe(
      'Gestão de Resultado',
    );
  });

  it('MargemRentabilidadePage exibe rastreio Proposta→PV→NF-e, custo com CT-e e indisponível', async () => {
    const margemSpy = vi.spyOn(financeiroService, 'relatorioMargem').mockResolvedValue({
      tipo: 'margem_realizada_prevista',
      periodo: { periodo: 'mes', data_inicio: '2026-06-01', data_fim: '2026-06-30' },
      filtros: {
        cliente_id: null,
        produto_id: null,
        vendedor_id: null,
        proposta_id: null,
        pedido_venda_id: null,
        nfe_id: null,
        apenas_com_custo_indisponivel: false,
      },
      nota_metodologica: 'Cruza Proposta → Pedido → NF-e sem inventar custo zero.',
      cards: {
        receita_bruta_realizada: '1200.00',
        tributos_vendas: '100.00',
        receita_liquida_realizada: '1100.00',
        receita_liquida_com_custo: '900.00',
        custo_realizado_total: '640.00',
        frete_cte_rateado_total: '40.00',
        lucro_realizado_total: '260.00',
        margem_realizada_pct: '28.89',
        receita_prevista_comparavel: '1000.00',
        custo_previsto_comparavel: '600.00',
        lucro_previsto_comparavel: '400.00',
        margem_prevista_pct: '40.00',
        desvio_margem_pp: '-11.11',
        cobertura: {
          total_itens: 2,
          itens_com_custo_realizado: 1,
          itens_sem_custo_realizado: 1,
          itens_com_previsto: 1,
          itens_com_frete_cte: 1,
          cobertura_custo_pct: '50.00',
        },
      },
      por_fonte_custo: [
        {
          fonte: 'ENTRADA_CONFERIDA_COM_CTE',
          label: 'Entrada conferida (corrida) + frete CT-e rateado',
          disponivel: true,
          quantidade_itens: 1,
          custo_total: '640.00',
          frete_cte_total: '40.00',
        },
        {
          fonte: 'INDISPONIVEL',
          label: 'Custo indisponível (sem rastreio ou cadastro)',
          disponivel: false,
          quantidade_itens: 1,
          custo_total: null,
          frete_cte_total: null,
        },
      ],
      por_cliente: [
        {
          id: 1,
          nome: 'Indústria Alfa Ltda',
          quantidade_itens: 2,
          itens_com_custo: 1,
          itens_sem_custo: 1,
          receita_bruta: '1200.00',
          tributos: '100.00',
          receita_liquida: '1100.00',
          custo_realizado: '640.00',
          frete_cte_rateado: '40.00',
          lucro_realizado: '260.00',
          margem_realizada_pct: '28.89',
          margem_prevista_pct: '40.00',
          desvio_margem_pp: '-11.11',
        },
      ],
      por_produto: [],
      por_vendedor: [],
      total_itens: 2,
      itens_truncados: false,
      itens: [
        {
          item_nfe_id: 1,
          nfe_id: 10,
          nfe_numero: '88001',
          data_emissao: '2026-06-10',
          proposta_id: 2,
          proposta_numero: 'PROP-0001',
          pedido_venda_id: 3,
          pedido_venda_numero: 'PV-0001',
          cliente_id: 1,
          cliente_nome: 'Indústria Alfa Ltda',
          vendedor_nome: 'Carlos Vendas',
          produto_id: 5,
          produto_codigo: 'VG-300-150',
          produto_descricao: 'Válvula Globo 3"',
          corrida_id: 9,
          corrida_numero: 'CORR-2026-01',
          quantidade: '2.000',
          receita_bruta: '1000.00',
          tributos_vendas: '100.00',
          receita_liquida: '900.00',
          previsto: {
            disponivel: true,
            fonte: 'ITEM_PROPOSTA',
            receita: '1000.00',
            custo: '600.00',
            lucro: '400.00',
            margem_pct: '40.00',
            margem_proposta_cadastrada_pct: '40.00',
          },
          custo_realizado: {
            disponivel: true,
            fonte: 'ENTRADA_CONFERIDA_COM_CTE',
            fonte_label: 'Entrada conferida (corrida) + frete CT-e rateado',
            nfe_entrada_ref: 'NF-e Ent. 5501',
            custo_unitario_mercadoria: '300.0000',
            frete_cte_rateado_unitario: '20.0000',
            custo_unitario_total: '320.0000',
            custo_mercadoria_total: '600.00',
            frete_cte_rateado_total: '40.00',
            custo_total: '640.00',
          },
          realizado: {
            disponivel: true,
            lucro: '260.00',
            margem_pct: '28.89',
          },
          desvio_margem_pp: '-11.11',
        },
        {
          item_nfe_id: 2,
          nfe_id: 10,
          nfe_numero: '88001',
          data_emissao: '2026-06-10',
          proposta_id: null,
          proposta_numero: null,
          pedido_venda_id: 3,
          pedido_venda_numero: 'PV-0001',
          cliente_id: 1,
          cliente_nome: 'Indústria Alfa Ltda',
          vendedor_nome: 'Carlos Vendas',
          produto_id: 6,
          produto_codigo: 'PE-000-001',
          produto_descricao: 'Peça Especial Sem Custo',
          corrida_id: null,
          corrida_numero: null,
          quantidade: '1.000',
          receita_bruta: '200.00',
          tributos_vendas: '0.00',
          receita_liquida: '200.00',
          previsto: {
            disponivel: false,
            fonte: 'PEDIDO_SEM_PROPOSTA',
            receita: '200.00',
            custo: null,
            lucro: null,
            margem_pct: null,
            margem_proposta_cadastrada_pct: null,
          },
          custo_realizado: {
            disponivel: false,
            fonte: 'INDISPONIVEL',
            fonte_label: 'Custo indisponível (sem rastreio ou cadastro)',
            nfe_entrada_ref: null,
            custo_unitario_mercadoria: null,
            frete_cte_rateado_unitario: null,
            custo_unitario_total: null,
            custo_mercadoria_total: null,
            frete_cte_rateado_total: null,
            custo_total: null,
          },
          realizado: {
            disponivel: false,
            lucro: null,
            margem_pct: null,
          },
          desvio_margem_pp: null,
        },
      ],
    });

    render(
      <MemoryRouter>
        <MargemRentabilidadePage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Margem & Rentabilidade — Realizada × Prevista')).toBeInTheDocument();
      expect(screen.getByText(/PROP-0001/i)).toBeInTheDocument();
      expect(screen.getByText('Custo indisponível')).toBeInTheDocument();
      expect(screen.getAllByText('-11.11 p.p.').length).toBeGreaterThanOrEqual(1);
    });

    // Alterna para visão Por cliente
    fireEvent.click(screen.getByRole('button', { name: /Por cliente \(1\)/i }));
    expect(screen.getByText('Indústria Alfa Ltda')).toBeInTheDocument();

    // Ativa filtro apenas sem custo rastreável
    fireEvent.click(screen.getByLabelText(/Mostrar apenas itens sem custo rastreável/i));
    await waitFor(() => {
      expect(margemSpy).toHaveBeenLastCalledWith(
        expect.objectContaining({ apenas_com_custo_indisponivel: 'true' }),
      );
    });
  });
});
