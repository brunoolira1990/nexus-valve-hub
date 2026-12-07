import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import CRM from './CRM';
import CRMOportunidades from './CRMOportunidades';
import { crmService, type CrmOportunidade } from '@/services/api/crm';
import { colaboradoresService } from '@/services/api/colaboradores';

vi.mock('@/services/api/crm', () => ({
  crmService: {
    oportunidades: {
      listPaginated: vi.fn(),
      getAll: vi.fn(),
      resumoFunil: vi.fn(),
      update: vi.fn(),
      delete: vi.fn(),
    },
  },
}));

vi.mock('@/services/api/colaboradores', () => ({
  colaboradoresService: {
    getAll: vi.fn(),
  },
}));

function LocationProbe({ prefix }: { prefix: string }) {
  const location = useLocation();
  return <div>{prefix} {location.pathname}{location.search}</div>;
}

const oportunidadeFixture: CrmOportunidade = {
  id: 77,
  titulo: 'Projeto Válvulas Refinaria',
  status: 'ABERTA',
  etapa: 'PROPOSTA',
  lead_id: null,
  lead_nome: '',
  cliente_id: 10,
  cliente_nome: 'Refinaria Sul S/A',
  responsavel_id: 2,
  responsavel_nome: 'Maria Comercial',
  valor_estimado: '45000.00',
  probabilidade: 75,
  previsao_fechamento: '2026-12-20',
  proxima_acao: null,
  motivo_perda: '',
  observacoes: 'Urgente',
  propostas_count: 1,
  propostas_resumo: [
    {
      id: 301,
      numero: 'PROP-20261207-0001',
      status: 'CONVERTIDA',
      data: '2026-12-07',
      valor_total: 45000,
      pedidos_gerados_resumo: [
        { id: 901, numero: 'PV-20261207-0001', status: 'ABERTO', valor_total: 45000 },
      ],
    },
  ],
  pedidos_venda_resumo: [
    {
      id: 901,
      numero: 'PV-20261207-0001',
      status: 'ABERTO',
      data: '2026-12-07',
      valor_total: 45000,
      proposta_id: 301,
      proposta_numero: 'PROP-20261207-0001',
    },
  ],
  criado_em: '2026-12-07T10:00:00Z',
  atualizado_em: '2026-12-07T10:00:00Z',
};

describe('CRM hub e CRMOportunidades', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(colaboradoresService.getAll).mockResolvedValue([
      { id: 2, nome: 'Maria Comercial', ativo: true } as never,
      { id: 3, nome: 'João Vendas', ativo: true } as never,
    ]);
    vi.mocked(crmService.oportunidades.listPaginated).mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
      next: null,
      previous: null,
      results: [oportunidadeFixture],
    });
    vi.mocked(crmService.oportunidades.getAll).mockResolvedValue([oportunidadeFixture]);
    vi.mocked(crmService.oportunidades.resumoFunil).mockResolvedValue({
      total_abertas: 1,
      total_ganhas: 0,
      total_perdidas: 0,
      valor_total_aberto: 45000,
      receita_ponderada: 33750,
      proximas_acoes_atrasadas: 0,
      proximas_acoes_hoje: 0,
      previsoes_vencidas: 0,
      dias_estagnacao: 14,
      estagnadas_total: 0,
      por_etapa: [
        { etapa: 'QUALIFICACAO', label: 'Qualificação', quantidade: 0, valor_total: 0, receita_ponderada: 0, estagnadas: 0 },
        { etapa: 'ESPECIFICACAO', label: 'Especificação técnica', quantidade: 0, valor_total: 0, receita_ponderada: 0, estagnadas: 0 },
        { etapa: 'PROPOSTA', label: 'Proposta', quantidade: 1, valor_total: 45000, receita_ponderada: 33750, estagnadas: 0 },
        { etapa: 'NEGOCIACAO', label: 'Negociação', quantidade: 0, valor_total: 0, receita_ponderada: 0, estagnadas: 0 },
        { etapa: 'FECHAMENTO', label: 'Fechamento', quantidade: 0, valor_total: 0, receita_ponderada: 0, estagnadas: 0 },
      ],
      por_responsavel: [
        { responsavel_id: 2, responsavel_nome: 'Maria Comercial', quantidade: 1, valor_total: 45000, receita_ponderada: 33750, estagnadas: 0 },
      ],
      forecast_mensal: [
        { competencia: '2026-12', label: '12/2026', quantidade: 1, valor_total: 45000, receita_ponderada: 33750 },
      ],
    });
    vi.mocked(crmService.oportunidades.update).mockResolvedValue({
      ...oportunidadeFixture,
      etapa: 'NEGOCIACAO',
    });
  });

  afterEach(cleanup);

  it('CRM hub aponta o card de Atividades para /crm/atividades', () => {
    render(
      <MemoryRouter initialEntries={['/crm']}>
        <Routes>
          <Route path="/crm" element={<CRM />} />
          <Route path="/crm/atividades" element={<div>Tela Atividades</div>} />
        </Routes>
      </MemoryRouter>,
    );

    const link = screen.getByRole('link', { name: /Atividades/i });
    expect(link).toHaveAttribute('href', '/crm/atividades');
    fireEvent.click(link);
    expect(screen.getByText('Tela Atividades')).toBeInTheDocument();
  });

  it('CRMOportunidades exibe vinculos e navega para pagina dedicada de edicao sem modal', async () => {
    render(
      <MemoryRouter initialEntries={['/crm/oportunidades']}>
        <Routes>
          <Route path="/crm/oportunidades" element={<CRMOportunidades />} />
          <Route path="/crm/oportunidades/nova" element={<LocationProbe prefix="NovaOpp" />} />
          <Route path="/crm/oportunidades/:id" element={<LocationProbe prefix="DetalheOpp" />} />
          <Route path="/propostas/nova" element={<LocationProbe prefix="NovaProposta" />} />
        </Routes>
      </MemoryRouter>,
    );

    const tituloLink = await screen.findByRole('link', { name: 'Projeto Válvulas Refinaria' });
    expect(tituloLink).toHaveAttribute('href', '/crm/oportunidades/77');

    const linkProp = screen.getByRole('link', { name: /PROP-20261207-0001/i });
    expect(linkProp).toHaveAttribute('href', '/propostas/301');
    const linkPedido = screen.getByRole('link', { name: /Pedido PV-20261207-0001/i });
    expect(linkPedido).toHaveAttribute('href', '/pedidos-venda?pedido=901');

    fireEvent.click(screen.getByTitle('Editar'));
    expect(await screen.findByText('DetalheOpp /crm/oportunidades/77')).toBeInTheDocument();
  });

  it('CRMOportunidades navega para /crm/oportunidades/nova e atalho de gerar proposta', async () => {
    render(
      <MemoryRouter initialEntries={['/crm/oportunidades']}>
        <Routes>
          <Route path="/crm/oportunidades" element={<CRMOportunidades />} />
          <Route path="/crm/oportunidades/nova" element={<LocationProbe prefix="NovaOpp" />} />
          <Route path="/propostas/nova" element={<LocationProbe prefix="NovaProposta" />} />
        </Routes>
      </MemoryRouter>,
    );

    await screen.findByText('Projeto Válvulas Refinaria');
    fireEvent.click(screen.getByTitle('Gerar proposta'));
    expect(await screen.findByText('NovaProposta /propostas/nova?oportunidade_id=77')).toBeInTheDocument();
  });

  it('botao Nova oportunidade navega para /crm/oportunidades/nova', async () => {
    render(
      <MemoryRouter initialEntries={['/crm/oportunidades']}>
        <Routes>
          <Route path="/crm/oportunidades" element={<CRMOportunidades />} />
          <Route path="/crm/oportunidades/nova" element={<LocationProbe prefix="NovaOpp" />} />
        </Routes>
      </MemoryRouter>,
    );

    await screen.findByText('Projeto Válvulas Refinaria');
    expect(screen.getByText('Pipeline aberto')).toBeInTheDocument();
    expect(screen.getByText('Receita ponderada')).toBeInTheDocument();
    expect(screen.getByText('Funil por etapa (oportunidades abertas)')).toBeInTheDocument();
    expect(screen.getByText(/75% · R\$ 33\.750,00/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Nova oportunidade/i }));
    expect(await screen.findByText('NovaOpp /crm/oportunidades/nova')).toBeInTheDocument();
  });

  it('alterna para Pipeline Kanban, exibe estagnacao e avanca etapa de forma controlada', async () => {
    const oppEstagnada: CrmOportunidade = {
      ...oportunidadeFixture,
      id: 88,
      titulo: 'Projeto Caldeira Estagnado',
      etapa: 'PROPOSTA',
      estagnada: true,
      dias_sem_movimentacao: 20,
    };
    vi.mocked(crmService.oportunidades.listPaginated).mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
      next: null,
      previous: null,
      results: [oppEstagnada],
    });
    vi.mocked(crmService.oportunidades.getAll).mockResolvedValue([oppEstagnada]);
    vi.mocked(crmService.oportunidades.update).mockResolvedValue({
      ...oppEstagnada,
      etapa: 'NEGOCIACAO',
    });

    render(
      <MemoryRouter initialEntries={['/crm/oportunidades']}>
        <Routes>
          <Route path="/crm/oportunidades" element={<CRMOportunidades />} />
          <Route path="/crm/oportunidades/:id" element={<LocationProbe prefix="DetalheOpp" />} />
          <Route path="/propostas/nova" element={<LocationProbe prefix="NovaProposta" />} />
        </Routes>
      </MemoryRouter>,
    );

    await screen.findByText('Projeto Caldeira Estagnado');
    expect(screen.getByText('Estagnada (20d)')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Pipeline \(Kanban\)/i }));

    const board = await screen.findByTestId('crm-pipeline-kanban');
    expect(board).toBeInTheDocument();
    expect(screen.getByTestId('kanban-col-QUALIFICACAO')).toBeInTheDocument();
    expect(screen.getByTestId('kanban-col-ESPECIFICACAO')).toBeInTheDocument();
    expect(screen.getByTestId('kanban-col-PROPOSTA')).toBeInTheDocument();
    expect(screen.getByTestId('kanban-col-NEGOCIACAO')).toBeInTheDocument();
    expect(screen.getByTestId('kanban-col-FECHAMENTO')).toBeInTheDocument();

    // Select de movimentação controlada no card oferece apenas estágios válidos (nunca PERDIDA)
    const selectEtapa = screen.getByLabelText('Mover etapa de Projeto Caldeira Estagnado') as HTMLSelectElement;
    const opcoes = Array.from(selectEtapa.options).map((o) => o.value);
    expect(opcoes).toEqual(['QUALIFICACAO', 'ESPECIFICACAO', 'PROPOSTA', 'NEGOCIACAO', 'FECHAMENTO']);

    fireEvent.click(screen.getByLabelText('Avançar etapa de Projeto Caldeira Estagnado'));
    await waitFor(() => {
      expect(crmService.oportunidades.update).toHaveBeenCalledWith(88, { etapa: 'NEGOCIACAO' });
    });

    // Atalho de gerar proposta no card Kanban
    fireEvent.click(screen.getByLabelText('Gerar proposta para Projeto Caldeira Estagnado'));
    expect(await screen.findByText('NovaProposta /propostas/nova?oportunidade_id=88')).toBeInTheDocument();
  });

  it('propaga filtros de responsavel, previsao mensal e somente estagnadas para API e resumo-funil', async () => {
    render(
      <MemoryRouter initialEntries={['/crm/oportunidades']}>
        <Routes>
          <Route path="/crm/oportunidades" element={<CRMOportunidades />} />
        </Routes>
      </MemoryRouter>,
    );

    await screen.findByText('Projeto Válvulas Refinaria');

    fireEvent.change(screen.getByLabelText('Filtrar por responsável'), { target: { value: '2' } });
    fireEvent.change(screen.getByLabelText('Mês de previsão de fechamento'), { target: { value: '2026-12' } });
    fireEvent.click(screen.getByLabelText('Somente estagnadas'));

    await waitFor(() => {
      expect(crmService.oportunidades.listPaginated).toHaveBeenLastCalledWith(
        expect.objectContaining({
          responsavel_id: '2',
          previsao_mes: '2026-12',
          estagnadas: '1',
        }),
      );
      expect(crmService.oportunidades.resumoFunil).toHaveBeenLastCalledWith(
        expect.objectContaining({
          responsavel_id: '2',
          previsao_mes: '2026-12',
          estagnadas: '1',
        }),
      );
    });
  });
});
