import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import FinanceiroCadastros from '@/pages/financeiro/FinanceiroCadastros';

vi.mock('@/services/api/auditoria', () => ({
  auditoriaService: {
    historicoObjeto: vi.fn().mockResolvedValue({ count: 0, next: null, previous: null, results: [] }),
  },
}));
import RelatorioAgingPage from '@/pages/financeiro/relatorios/RelatorioAgingPage';
import RelatorioCentrosCustoPage from '@/pages/financeiro/relatorios/RelatorioCentrosCustoPage';
import { financeiroService } from '@/services/api/financeiro';

vi.mock('sonner', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

describe('Financeiro Gestão de Resultado — Etapa 1', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('FinanceiroCadastros exibe coluna, filtro e campo opcional Grupo DRE em Categorias', async () => {
    vi.spyOn(financeiroService, 'listContas').mockResolvedValue({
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
    vi.spyOn(financeiroService, 'listCategorias').mockResolvedValue({
      count: 2,
      page: 1,
      page_size: 200,
      total_pages: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 1,
          nome: 'Venda Válvulas',
          tipo: 'RECEITA',
          tipo_label: 'Receita',
          grupo_dre: 'RECEITA_BRUTA',
          grupo_dre_label: 'Receita bruta',
          ativo: true,
        },
        {
          id: 2,
          nome: 'Despesa Avulsa',
          tipo: 'DESPESA',
          tipo_label: 'Despesa',
          grupo_dre: null,
          grupo_dre_label: null,
          ativo: true,
        },
      ],
    });
    const updateSpy = vi.spyOn(financeiroService, 'updateCategoria').mockResolvedValue({
      id: 2,
      nome: 'Despesa Avulsa',
      tipo: 'DESPESA',
      grupo_dre: 'DESPESA_ADMINISTRATIVA',
      grupo_dre_label: 'Despesas administrativas',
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
      expect(screen.getByRole('button', { name: 'Categorias' })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Categorias' }));

    expect(screen.getByText('Venda Válvulas')).toBeInTheDocument();
    expect(screen.getByText('Despesa Avulsa')).toBeInTheDocument();
    expect(screen.getAllByText('Receita bruta').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('Sem classificação')).toBeInTheDocument();

    // Filtra por sem classificação
    fireEvent.change(screen.getByLabelText('Grupo DRE'), {
      target: { value: 'SEM_CLASSIFICACAO' },
    });
    expect(screen.queryByText('Venda Válvulas')).not.toBeInTheDocument();
    expect(screen.getByText('Despesa Avulsa')).toBeInTheDocument();

    // Edita categoria para classificar em Grupo DRE
    fireEvent.click(screen.getByRole('button', { name: 'Editar categoria Despesa Avulsa' }));
    fireEvent.change(screen.getByLabelText('Grupo DRE (opcional)'), {
      target: { value: 'DESPESA_ADMINISTRATIVA' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }));

    await waitFor(() => {
      expect(updateSpy).toHaveBeenCalledWith(
        2,
        expect.objectContaining({
          nome: 'Despesa Avulsa',
          grupo_dre: 'DESPESA_ADMINISTRATIVA',
        }),
      );
    });
  });

  it('RelatorioAgingPage renderiza faixas, PMR/PMP e segregação REP_COMISSAO', async () => {
    vi.spyOn(financeiroService, 'listCentrosCusto').mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 200,
      total_pages: 1,
      next: null,
      previous: null,
      results: [{ id: 10, nome: 'Comercial', ativo: true }],
    });
    const agingSpy = vi.spyOn(financeiroService, 'relatorioAging').mockResolvedValue({
      tipo: 'aging_cr_cp',
      data_base: '2026-06-30',
      filtros: {
        tipo: 'AMBOS',
        segmento: 'TODOS',
        cortes_dias: [30, 60, 90],
        data_inicio_pm: null,
        data_fim_pm: null,
      },
      indicadores: {
        pmr_dias: 28.5,
        pmr_venda_propria_dias: 24.0,
        pmr_rep_comissao_dias: 41.0,
        pmp_dias: 15.0,
        ciclo_financeiro_dias: 13.5,
        base_baixas_pmr: 4,
        base_baixas_pmr_venda_propria: 3,
        base_baixas_pmr_rep_comissao: 1,
        valor_base_pmr: '4000.00',
        base_baixas_pmp: 2,
        valor_base_pmp: '1500.00',
        saldo_liquido_em_aberto: '1200.00',
      },
      receber: {
        total_em_aberto: '1800.00',
        total_vencido: '800.00',
        total_a_vencer: '1000.00',
        quantidade_abertos: 3,
        quantidade_vencidos: 2,
        quantidade_a_vencer: 1,
        percentual_vencido: '44.44',
        atraso_medio_vencidos_dias: 26.3,
        faixas: [
          { codigo: 'A_VENCER', label: 'A vencer', tipo_faixa: 'a_vencer', dias_min: null, dias_max: 0, quantidade: 1, valor: '1000.00', percentual: '55.56' },
          { codigo: 'VENCIDO_1_30', label: 'Vencido 1 a 30 dias', tipo_faixa: 'vencido', dias_min: 1, dias_max: 30, quantidade: 1, valor: '500.00', percentual: '27.78' },
          { codigo: 'VENCIDO_31_60', label: 'Vencido 31 a 60 dias', tipo_faixa: 'vencido', dias_min: 31, dias_max: 60, quantidade: 1, valor: '300.00', percentual: '16.67' },
        ],
        a_vencer_faixas: [],
        por_segmento: {
          venda_propria: {
            codigo: 'VENDA_PROPRIA',
            label: 'Venda própria / Operação geral',
            total_em_aberto: '1500.00',
            total_vencido: '500.00',
            total_a_vencer: '1000.00',
            quantidade_abertos: 2,
            quantidade_vencidos: 1,
            quantidade_a_vencer: 1,
            percentual_vencido: '33.33',
            atraso_medio_vencidos_dias: 15,
            faixas: [],
            a_vencer_faixas: [],
          },
          rep_comissao: {
            codigo: 'REP_COMISSAO',
            label: 'Comissão de Representação',
            total_em_aberto: '300.00',
            total_vencido: '300.00',
            total_a_vencer: '0.00',
            quantidade_abertos: 1,
            quantidade_vencidos: 1,
            quantidade_a_vencer: 0,
            percentual_vencido: '100.00',
            atraso_medio_vencidos_dias: 45,
            faixas: [],
            a_vencer_faixas: [],
          },
        },
        top_contrapartes: [],
      },
      pagar: {
        total_em_aberto: '600.00',
        total_vencido: '0.00',
        total_a_vencer: '600.00',
        quantidade_abertos: 1,
        quantidade_vencidos: 0,
        quantidade_a_vencer: 1,
        percentual_vencido: '0.00',
        atraso_medio_vencidos_dias: null,
        faixas: [
          { codigo: 'A_VENCER', label: 'A vencer', tipo_faixa: 'a_vencer', dias_min: null, dias_max: 0, quantidade: 1, valor: '600.00', percentual: '100.00' },
        ],
        a_vencer_faixas: [],
        por_segmento: {
          venda_propria: {
            codigo: 'VENDA_PROPRIA',
            label: 'Venda própria / Operação geral',
            total_em_aberto: '600.00',
            total_vencido: '0.00',
            total_a_vencer: '600.00',
            quantidade_abertos: 1,
            quantidade_vencidos: 0,
            quantidade_a_vencer: 1,
            percentual_vencido: '0.00',
            atraso_medio_vencidos_dias: null,
            faixas: [],
            a_vencer_faixas: [],
          },
          rep_comissao: {
            codigo: 'REP_COMISSAO',
            label: 'Comissão de Representação',
            total_em_aberto: '0.00',
            total_vencido: '0.00',
            total_a_vencer: '0.00',
            quantidade_abertos: 0,
            quantidade_vencidos: 0,
            quantidade_a_vencer: 0,
            percentual_vencido: '0.00',
            atraso_medio_vencidos_dias: null,
            faixas: [],
            a_vencer_faixas: [],
          },
        },
        top_contrapartes: [],
      },
      total_titulos_abertos: 1,
      titulos_truncados: false,
      titulos: [
        {
          id: 99,
          tipo: 'RECEBER',
          numero: 'COM-001',
          contraparte_id: 2,
          contraparte_nome: 'Representada Alpha',
          origem_tipo: 'REP_COMISSAO',
          segmento: 'REP_COMISSAO',
          segmento_label: 'Comissão de Representação',
          data_emissao: '2026-04-15',
          data_vencimento: '2026-05-16',
          dias_atraso: 45,
          vencido: true,
          faixa_codigo: 'VENCIDO_31_60',
          faixa_label: 'Vencido 31 a 60 dias',
          valor_original: '300.00',
          valor_aberto: '300.00',
        },
      ],
    });

    render(
      <MemoryRouter>
        <RelatorioAgingPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Aging de Contas a Receber e Pagar')).toBeInTheDocument();
      expect(screen.getByText('28,5 d')).toBeInTheDocument();
      expect(screen.getByText('15,0 d')).toBeInTheDocument();
      expect(screen.getByText('13,5 d')).toBeInTheDocument();
      expect(screen.getByText('Representada Alpha')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Segmento'), {
      target: { value: 'REP_COMISSAO' },
    });
    await waitFor(() => {
      expect(agingSpy).toHaveBeenLastCalledWith(
        expect.objectContaining({ segmento: 'REP_COMISSAO' }),
      );
    });
  });

  it('RelatorioCentrosCustoPage renderiza consolidado e alterna regime competência/caixa', async () => {
    vi.spyOn(financeiroService, 'listCentrosCusto').mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 200,
      total_pages: 1,
      next: null,
      previous: null,
      results: [{ id: 1, nome: 'Operações', ativo: true }],
    });
    const ccSpy = vi.spyOn(financeiroService, 'relatorioCentrosCusto').mockResolvedValue({
      tipo: 'centros_custo',
      regime: 'competencia',
      periodo: { periodo: 'mes', data_inicio: '2026-06-01', data_fim: '2026-06-30' },
      filtros: { tipo: 'AMBOS', incluir_sem_centro: true, grupo_dre: null, centro_custo: null },
      cards: {
        total_receitas: '2000.00',
        total_despesas: '500.00',
        resultado_liquido: '1500.00',
        centros_com_movimento: 1,
        sem_centro_custo: { quantidade: 1, valor_movimentado: '100.00' },
      },
      linhas: [
        {
          centro_custo_id: 1,
          centro_custo_nome: 'Operações',
          sem_centro_custo: false,
          receitas: '2000.00',
          despesas: '400.00',
          resultado: '1600.00',
          em_aberto_receber: '0.00',
          em_aberto_pagar: '0.00',
          realizado_receitas: '2000.00',
          realizado_despesas: '400.00',
          qtd_titulos: 2,
          qtd_baixas: 2,
          participacao_receitas_pct: '100.00',
          participacao_despesas_pct: '80.00',
          grupos_dre: [],
        },
        {
          centro_custo_id: null,
          centro_custo_nome: 'Sem centro de custo',
          sem_centro_custo: true,
          receitas: '0.00',
          despesas: '100.00',
          resultado: '-100.00',
          em_aberto_receber: '0.00',
          em_aberto_pagar: '100.00',
          realizado_receitas: '0.00',
          realizado_despesas: '0.00',
          qtd_titulos: 1,
          qtd_baixas: 0,
          participacao_receitas_pct: '0.00',
          participacao_despesas_pct: '20.00',
          grupos_dre: [],
        },
      ],
      total_itens_vinculados: 1,
      itens_truncados: false,
      titulos: [
        {
          id: 50,
          tipo: 'RECEBER',
          numero: 'NF-100',
          contraparte_nome: 'Cliente Industrial',
          origem_tipo: 'NFE_SAIDA',
          data_referencia: '2026-06-05',
          data_emissao: '2026-06-05',
          data_vencimento: '2026-07-05',
          competencia: '2026-06-01',
          valor_original: '2000.00',
          valor_aberto: '0.00',
          valor_baixado: '2000.00',
          status: 'RECEBIDO',
          categoria_nome: 'Venda Válvulas',
          grupo_dre: 'RECEITA_BRUTA',
          grupo_dre_label: 'Receita bruta',
          centro_custo_id: 1,
          centro_custo_nome: 'Operações',
        },
      ],
      baixas: [],
    });

    render(
      <MemoryRouter>
        <RelatorioCentrosCustoPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Análise por Centro de Custo')).toBeInTheDocument();
      expect(screen.getByText('Cliente Industrial')).toBeInTheDocument();
      expect(screen.getByText('(não classificado)')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Regime'), { target: { value: 'caixa' } });
    await waitFor(() => {
      expect(ccSpy).toHaveBeenLastCalledWith(expect.objectContaining({ regime: 'caixa' }));
    });
  });
});
