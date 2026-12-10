import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import GestaoResultadoPage from '@/pages/financeiro/GestaoResultadoPage';
import { financeiroService } from '@/services/api/financeiro';
import { SIDEBAR_MENU_ITEMS } from '@/config/sidebarMenuConfig';
import { resolveActiveSidebarSection } from '@/lib/sidebarNav';

vi.mock('sonner', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

describe('Financeiro Gestão de Resultado — Etapa 3 (DRE Gerencial)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('resolve /gestao-resultado na seção Gestão de Resultado do menu lateral', () => {
    expect(resolveActiveSidebarSection('/gestao-resultado', SIDEBAR_MENU_ITEMS)).toBe(
      'Gestão de Resultado',
    );
  });

  it('GestaoResultadoPage renderiza DRE, abre drill-down, alterna regime e dispara PDF', async () => {
    vi.spyOn(financeiroService, 'listCentrosCusto').mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 200,
      total_pages: 1,
      next: null,
      previous: null,
      results: [{ id: 1, nome: 'Comercial', ativo: true }],
    });

    const dreSpy = vi.spyOn(financeiroService, 'relatorioDre').mockResolvedValue({
      tipo: 'dre_gerencial',
      regime: 'competencia',
      visao: 'mensal',
      periodo: { label: '06/2026', data_inicio: '2026-06-01', data_fim: '2026-06-30' },
      filtros: { centro_custo: null, empresa_id: null },
      nota_metodologica: 'DRE gerencial com tributos do snapshot fiscal.',
      cards: {
        receita_bruta: '1800.00',
        deducoes: '391.50',
        receita_liquida: '1408.50',
        custos_cmv: '900.00',
        lucro_bruto: '508.50',
        despesas_operacionais: '350.00',
        resultado_operacional: '158.50',
        resultado_financeiro: '55.00',
        resultado_liquido: '213.50',
        margem_bruta_pct: '36.10',
        margem_operacional_pct: '11.25',
        margem_liquida_pct: '15.16',
      },
      reconciliacao: {
        vendas_nfe_a_vista: '500.00',
        titulos_nfe_reconciliados_sem_duplicidade: 1,
        pendencias_classificacao_dre: { quantidade: 0, valor: '0.00' },
        cmv_rastreabilidade: { itens_com_custo: 2, itens_sem_custo: 0, cobertura_pct: '100.00' },
        nao_operacional: { receitas: '0.00', despesas: '0.00', liquido: '0.00' },
      },
      tributos_sobre_vendas: {
        icms: '180.00',
        difal: '0.00',
        ipi: '0.00',
        pis: '16.50',
        cofins: '76.00',
        ibs_estadual: '8.00',
        ibs_municipal: '2.00',
        cbs: '9.00',
        total: '291.50',
      },
      resultado_financeiro_detalhe: {
        juros_recebidos: '20.00',
        multas_recebidas: '0.00',
        descontos_obtidos: '0.00',
        juros_pagos: '0.00',
        multas_pagas: '10.00',
        descontos_concedidos: '0.00',
        tarifas_bancarias: '5.00',
      },
      linhas: [
        {
          codigo: 'RECEITA_BRUTA',
          label: '(+) Receita Bruta',
          nivel: 0,
          tipo: 'subtotal',
          valor: '1800.00',
          av_pct: '100.00',
          drilldown_key: null,
        },
        {
          codigo: 'RECEITA_BRUTA_VENDAS',
          label: 'Vendas de produtos (NF-e Produção)',
          nivel: 1,
          tipo: 'detalhe',
          valor: '1500.00',
          av_pct: '106.50',
          drilldown_key: 'RECEITA_BRUTA_VENDAS',
        },
        {
          codigo: 'RESULTADO_LIQUIDO',
          label: '(=) Resultado Líquido Gerencial',
          nivel: 0,
          tipo: 'resultado_final',
          valor: '213.50',
          av_pct: '15.16',
          drilldown_key: null,
        },
      ],
      despesas_por_centro_custo: [
        { centro_custo_id: 1, centro_custo_nome: 'Comercial', valor: '200.00', quantidade: 1, participacao_pct: '57.14' },
      ],
      evolucao_mensal: [
        {
          mes: '2026-06',
          receita_bruta: '1800.00',
          deducoes: '391.50',
          receita_liquida: '1408.50',
          custos: '900.00',
          lucro_bruto: '508.50',
          despesas_operacionais: '350.00',
          resultado_operacional: '158.50',
          resultado_financeiro: '55.00',
          resultado_liquido: '213.50',
        },
      ],
      drilldown: {
        RECEITA_BRUTA_VENDAS: {
          total: 1,
          truncado: false,
          itens: [
            {
              origem: 'NFE_SAIDA',
              id: 50,
              data: '2026-06-10',
              documento: 'NF-e 90001',
              contraparte: 'Cliente DRE Ltda',
              descricao: 'Venda NF-e Produção',
              valor: '1000.00',
            },
          ],
        },
      },
    });

    const pdfSpy = vi
      .spyOn(financeiroService, 'baixarDrePdf')
      .mockResolvedValue(new Blob(['%PDF-1.4'], { type: 'application/pdf' }));
    const origCreateObjectURL = URL.createObjectURL;
    const origRevokeObjectURL = URL.revokeObjectURL;
    URL.createObjectURL = vi.fn(() => 'blob:dre');
    URL.revokeObjectURL = vi.fn();

    render(
      <MemoryRouter>
        <GestaoResultadoPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Gestão de Resultado — DRE Gerencial')).toBeInTheDocument();
      expect(screen.getByText('Vendas de produtos (NF-e Produção)')).toBeInTheDocument();
      expect(screen.getByText(/Margem líq\.: 15\.16%/i)).toBeInTheDocument();
    });

    // Abre drill-down
    fireEvent.click(screen.getByRole('button', { name: 'Ver (1)' }));
    expect(screen.getByTestId('dre-drilldown-panel')).toBeInTheDocument();
    expect(screen.getByText('NF-e 90001')).toBeInTheDocument();
    expect(screen.getByText('Cliente DRE Ltda')).toBeInTheDocument();

    // Exportar PDF
    fireEvent.click(screen.getByRole('button', { name: /Exportar PDF/i }));
    await waitFor(() => {
      expect(pdfSpy).toHaveBeenCalledTimes(1);
    });
    URL.createObjectURL = origCreateObjectURL;
    URL.revokeObjectURL = origRevokeObjectURL;

    // Alterna regime para caixa
    fireEvent.change(screen.getByLabelText('Regime'), { target: { value: 'caixa' } });
    await waitFor(() => {
      expect(dreSpy).toHaveBeenLastCalledWith(expect.objectContaining({ regime: 'caixa' }));
    });
  });
});
