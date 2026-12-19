import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import FinanceiroCadastros from '@/pages/financeiro/FinanceiroCadastros';

vi.mock('@/services/api/auditoria', () => ({
  auditoriaService: {
    historicoObjeto: vi.fn().mockResolvedValue({ count: 0, next: null, previous: null, results: [] }),
  },
}));
import RelatorioFluxoCaixaPage from '@/pages/financeiro/relatorios/RelatorioFluxoCaixaPage';
import { financeiroService } from '@/services/api/financeiro';

vi.mock('sonner', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

describe('Financeiro Gestão de Resultado — Etapa 2', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('FinanceiroCadastros exibe saldo inicial/calculado e salva saldo inicial na conta', async () => {
    vi.spyOn(financeiroService, 'listContas').mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 200,
      total_pages: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 1,
          nome: 'Conta Principal',
          tipo: 'BANCO',
          tipo_label: 'Banco',
          banco: 'Itaú',
          saldo_inicial: '10000.00',
          data_saldo_inicial: '2026-06-01',
          possui_saldo_inicial: true,
          entradas_realizadas: '2500.00',
          saidas_realizadas: '500.00',
          saldo_calculado: '12000.00',
          ativo: true,
        },
      ],
    });
    vi.spyOn(financeiroService, 'listCategorias').mockResolvedValue({
      count: 0,
      page: 1,
      page_size: 200,
      total_pages: 0,
      next: null,
      previous: null,
      results: [],
    });
    vi.spyOn(financeiroService, 'listCentrosCusto').mockResolvedValue({
      count: 0,
      page: 1,
      page_size: 200,
      total_pages: 0,
      next: null,
      previous: null,
      results: [],
    });
    const updateSpy = vi.spyOn(financeiroService, 'updateConta').mockResolvedValue({
      id: 1,
      nome: 'Conta Principal',
      tipo: 'BANCO',
      banco: 'Itaú',
      saldo_inicial: '15000.00',
      data_saldo_inicial: '2026-06-01',
      ativo: true,
    });

    render(
      <MemoryRouter initialEntries={['/financeiro/cadastros']}>
        <Routes>
          <Route path="/financeiro/cadastros" element={<FinanceiroCadastros />} />
          <Route path="/financeiro/cadastros/contas/nova" element={<FinanceiroCadastros cadastro="contas" acao="nova" />} />
          <Route path="/financeiro/cadastros/contas/:id/editar" element={<FinanceiroCadastros cadastro="contas" acao="editar" />} />
          <Route path="/financeiro/cadastros/contas/:id/excluir" element={<FinanceiroCadastros cadastro="contas" acao="excluir" />} />
          <Route path="/financeiro/cadastros/categorias/nova" element={<FinanceiroCadastros cadastro="categorias" acao="nova" />} />
          <Route path="/financeiro/cadastros/categorias/:id/editar" element={<FinanceiroCadastros cadastro="categorias" acao="editar" />} />
          <Route path="/financeiro/cadastros/categorias/:id/excluir" element={<FinanceiroCadastros cadastro="categorias" acao="excluir" />} />
          <Route path="/financeiro/cadastros/centros/nova" element={<FinanceiroCadastros cadastro="centros" acao="nova" />} />
          <Route path="/financeiro/cadastros/centros/:id/editar" element={<FinanceiroCadastros cadastro="centros" acao="editar" />} />
          <Route path="/financeiro/cadastros/centros/:id/excluir" element={<FinanceiroCadastros cadastro="centros" acao="excluir" />} />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Conta Principal')).toBeInTheDocument();
      expect(screen.getByText(/ref\. 2026-06-01/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Editar conta Conta Principal' }));
    fireEvent.change(screen.getByLabelText('Saldo inicial (opcional)'), {
      target: { value: '15000.00' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }));

    await waitFor(() => {
      expect(updateSpy).toHaveBeenCalledWith(
        1,
        expect.objectContaining({
          saldo_inicial: '15000.00',
          data_saldo_inicial: '2026-06-01',
        }),
      );
    });
  });

  it('RelatorioFluxoCaixaPage renderiza reconciliação Previsto × Realizado e alterna abas/agrupamento', async () => {
    vi.spyOn(financeiroService, 'listContas').mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 200,
      total_pages: 1,
      next: null,
      previous: null,
      results: [{ id: 1, nome: 'Banco Principal', tipo: 'BANCO', banco: 'Itaú', ativo: true }],
    });
    vi.spyOn(financeiroService, 'listCentrosCusto').mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 200,
      total_pages: 1,
      next: null,
      previous: null,
      results: [{ id: 10, nome: 'Operações', ativo: true }],
    });
    const fluxoSpy = vi.spyOn(financeiroService, 'relatorioFluxoCaixa').mockResolvedValue({
      tipo: 'fluxo_caixa_previsto_realizado',
      periodo: {
        periodo: 'mes',
        data_inicio: '2026-06-01',
        data_fim: '2026-06-30',
        agrupamento: 'diario',
      },
      filtros: {
        conta_financeira_id: null,
        categoria_id: null,
        centro_custo_id: null,
        grupo_dre: null,
        projetar_vencidos_no_inicio: true,
        saldo_inicial_aplicavel: true,
      },
      nota_reconciliacao: 'Realizado sem duplicação com valor_aberto.',
      cards: {
        saldo_inicial_periodo: '5000.00',
        ajustes_saldo_inicial_periodo: '0.00',
        entradas_realizadas: '600.00',
        saidas_realizadas: '100.00',
        saldo_realizado_periodo: '500.00',
        saldo_final_realizado: '5500.00',
        entradas_previstas: '400.00',
        saidas_previstas: '200.00',
        saldo_previsto_periodo: '200.00',
        entradas_projetadas: '1000.00',
        saidas_projetadas: '300.00',
        saldo_final_projetado: '5700.00',
        vencidos_anteriores: {
          quantidade: 0,
          entradas: '0.00',
          saidas: '0.00',
          liquido: '0.00',
          projetado_no_inicio: true,
        },
      },
      por_conta: [
        {
          conta_id: 1,
          conta_nome: 'Banco Principal',
          tipo: 'BANCO',
          tipo_label: 'Banco',
          saldo_inicial_cadastrado: '5000.00',
          data_saldo_inicial: '2026-06-01',
          saldo_inicial_periodo: '5000.00',
          ajuste_saldo_inicial_periodo: '0.00',
          entradas_realizadas: '600.00',
          saidas_realizadas: '100.00',
          saldo_final_realizado: '5500.00',
          entradas_previstas: '400.00',
          saidas_previstas: '200.00',
          saldo_final_projetado: '5700.00',
        },
      ],
      sem_conta_prevista: {
        quantidade: 0,
        entradas_previstas: '0.00',
        saidas_previstas: '0.00',
      },
      linhas: [
        {
          chave: '2026-06-12',
          label: '2026-06-12',
          ajuste_saldo_inicial: '0.00',
          entradas_realizadas: '600.00',
          saidas_realizadas: '100.00',
          saldo_realizado_periodo: '500.00',
          saldo_acumulado_realizado: '5500.00',
          entradas_previstas: '400.00',
          saidas_previstas: '200.00',
          saldo_previsto_periodo: '200.00',
          entradas_projetadas: '1000.00',
          saidas_projetadas: '300.00',
          saldo_projetado_periodo: '700.00',
          saldo_acumulado_projetado: '5700.00',
          diferenca_realizado_vs_projetado: '-200.00',
        },
      ],
      total_movimentos_realizados: 1,
      movimentos_truncados: false,
      movimentos_realizados: [
        {
          id: 10,
          data_baixa: '2026-06-12',
          direcao: 'ENTRADA',
          tipo_movimento: 'RECEBIMENTO_PARCIAL',
          tipo_movimento_label: 'Recebimento parcial',
          forma_pagamento_codigo: 'PIX',
          forma_pagamento_label: 'Pix',
          conta_financeira_id: 1,
          conta_financeira_nome: 'Banco Principal',
          titulo_id: 77,
          numero_documento: 'NF-077',
          contraparte_nome: 'Cliente Industrial',
          valor: '600.00',
        },
      ],
      total_titulos_previstos: 1,
      titulos_truncados: false,
      titulos_previstos: [
        {
          id: 77,
          tipo: 'RECEBER',
          numero: 'NF-077',
          contraparte_nome: 'Cliente Industrial',
          data_vencimento: '2026-06-15',
          data_projetada: '2026-06-15',
          vencido_anterior: false,
          valor_original: '1000.00',
          valor_baixado: '600.00',
          valor_aberto: '400.00',
          conta_financeira_prevista_id: 1,
          conta_financeira_prevista_nome: 'Banco Principal',
        },
      ],
    });

    render(
      <MemoryRouter>
        <RelatorioFluxoCaixaPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Fluxo de Caixa Previsto × Realizado')).toBeInTheDocument();
      expect(screen.getByText('Realizado sem duplicação com valor_aberto.')).toBeInTheDocument();
      expect(screen.getByText('Cliente Industrial')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Títulos em aberto \(1\)/i }));
    expect(screen.getByText('2026-06-15')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Agrupamento'), { target: { value: 'mensal' } });
    await waitFor(() => {
      expect(fluxoSpy).toHaveBeenLastCalledWith(
        expect.objectContaining({ agrupamento: 'mensal' }),
      );
    });
  });
});
