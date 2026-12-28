import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import CRM from './CRM';
import { crmService, type CrmDashboardResponse } from '@/services/api/crm';
import { colaboradoresService } from '@/services/api/colaboradores';
import type { Colaborador } from '@/types';

vi.mock('@/services/api/crm', () => ({
  crmService: {
    dashboard: {
      get: vi.fn(),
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

const dashboardFixture: CrmDashboardResponse = {
  filtro: {
    responsavel_id: null,
    dias_estagnacao: 14,
  },
  kpis: {
    leads_total: 10,
    leads_novos: 3,
    leads_qualificando: 2,
    leads_convertidos: 4,
    leads_descartados: 1,
    oportunidades_total: 6,
    oportunidades_abertas: 3,
    oportunidades_ganhas: 2,
    oportunidades_perdidas: 1,
    valor_pipeline_aberto: 90000,
    receita_ponderada: 52000,
    valor_ganho: 60000,
    taxa_conversao_ganho: 66.67,
    propostas_vinculadas: 4,
    valor_propostas_vinculadas: 110000,
    pedidos_derivados: 2,
    valor_pedidos_derivados: 60000,
    atividades_pendentes: 3,
    atividades_vencidas: 1,
    atividades_hoje: 1,
    oportunidades_estagnadas: 1,
    oportunidades_sem_proxima_acao: 1,
  },
  funil_conversao: [
    { etapa: 'LEADS', label: 'Leads', quantidade: 10, valor_total: null },
    { etapa: 'OPORTUNIDADES', label: 'Oportunidades', quantidade: 6, valor_total: 150000 },
    { etapa: 'PROPOSTAS', label: 'Propostas', quantidade: 4, valor_total: 110000 },
    { etapa: 'PEDIDOS', label: 'Pedidos de Venda', quantidade: 2, valor_total: 60000 },
  ],
  pipeline_por_etapa: [],
  carteira_responsaveis: [
    {
      responsavel_id: 2,
      responsavel_nome: 'Maria Comercial',
      oportunidades_abertas: 3,
      oportunidades_ganhas: 2,
      oportunidades_perdidas: 1,
      valor_pipeline_aberto: 90000,
      receita_ponderada: 52000,
      valor_ganho: 60000,
      estagnadas: 1,
      atividades_pendentes: 2,
    },
  ],
  motivos_perda: [
    { motivo: 'Prazo de entrega', quantidade: 1, valor_total: 18000 },
  ],
  fila_prioritaria: {
    atividades: [
      {
        id: 55,
        titulo: 'Retornar cotação urgente',
        tipo: 'LIGACAO',
        status: 'PENDENTE',
        agendada_para: '2026-12-06T14:00:00Z',
        urgencia: 'VENCIDA',
        oportunidade_id: 77,
        oportunidade_titulo: 'Projeto Válvulas Refinaria',
        lead_id: 12,
        lead_nome: 'Lead Refinaria',
        responsavel_nome: 'Maria Comercial',
      },
    ],
    oportunidades: [
      {
        id: 77,
        titulo: 'Projeto Válvulas Refinaria',
        etapa: 'PROPOSTA',
        cliente_id: 10,
        cliente_nome: 'Refinaria Sul S/A',
        lead_id: null,
        lead_nome: '',
        responsavel_nome: 'Maria Comercial',
        valor_estimado: 45000,
        probabilidade: 75,
        receita_ponderada: 33750,
        proxima_acao: null,
        previsao_fechamento: '2026-12-20',
        dias_sem_movimentacao: 20,
        alertas: ['ESTAGNADA', 'SEM_PROXIMA_ACAO'],
      },
    ],
  },
};

function renderHub() {
  return render(
    <MemoryRouter initialEntries={['/crm']}>
      <Routes>
        <Route path="/crm" element={<CRM />} />
        <Route path="/crm/leads/novo" element={<LocationProbe prefix="NovoLead" />} />
        <Route path="/crm/oportunidades/nova" element={<LocationProbe prefix="NovaOpp" />} />
        <Route path="/crm/atividades/nova" element={<LocationProbe prefix="NovaAtv" />} />
        <Route path="/crm/atividades/:id" element={<LocationProbe prefix="DetalheAtv" />} />
        <Route path="/crm/oportunidades/:id" element={<LocationProbe prefix="DetalheOpp" />} />
        <Route path="/crm/contas/:clienteId" element={<LocationProbe prefix="Conta360" />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('CRM hub gerencial e cadencia comercial', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(colaboradoresService.getAll).mockResolvedValue([
      { id: 2, nome: 'Maria Comercial', ativo: true } as Colaborador,
    ]);
    vi.mocked(crmService.dashboard.get).mockResolvedValue(dashboardFixture);
  });

  afterEach(cleanup);

  it('exibe KPIs, funil de conversao, Meu Dia, carteira, motivos de perda e filtro por responsavel', async () => {
    renderHub();

    expect(await screen.findByText('Funil de Conversão (Interessados → Oportunidades → Propostas → Pedidos)')).toBeInTheDocument();
    expect(screen.getByText('Meu Dia · Pendências de Agenda')).toBeInTheDocument();
    expect(screen.getByText('Oportunidades Prioritárias')).toBeInTheDocument();
    expect(screen.getByText('Prazo de entrega')).toBeInTheDocument();
    expect(screen.getByText('Estagnada (20d)')).toBeInTheDocument();
    expect(screen.getByText('Sem próx. ação')).toBeInTheDocument();

    expect(screen.getByRole('link', { name: /Retornar cotação urgente/i })).toHaveAttribute('href', '/crm/atividades/55');
    expect(screen.getByRole('link', { name: /Refinaria Sul S\/A/i })).toHaveAttribute('href', '/crm/contas/10');
    expect(screen.getByRole('link', { name: /Atividades/i })).toHaveAttribute('href', '/crm/atividades');

    fireEvent.change(screen.getByLabelText('Filtrar painel por responsável'), { target: { value: '2' } });
    await waitFor(() => {
      expect(crmService.dashboard.get).toHaveBeenLastCalledWith({ responsavel_id: '2' });
    });
  });

  it('atalhos rapidos no cabecalho navegam para paginas dedicadas de criacao', async () => {
    renderHub();
    await screen.findByText('Painel Executivo e Cadência Comercial');

    fireEvent.click(screen.getByRole('button', { name: /Novo interessado/i }));
    expect(await screen.findByText('NovoLead /crm/leads/novo')).toBeInTheDocument();
  });
});
