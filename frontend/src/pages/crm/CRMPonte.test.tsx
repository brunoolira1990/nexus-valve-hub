import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import CRMPonte from './CRMPonte';
import { crmService, type CrmDashboardResponse } from '@/services/api/crm';

vi.mock('@/services/api/crm', () => ({
  crmService: {
    dashboard: {
      get: vi.fn(),
    },
    conversoes: {
      listPaginated: vi.fn(),
    },
  },
}));

function LocationProbe({ prefix }: { prefix: string }) {
  const location = useLocation();
  return (
    <div>
      {prefix} {location.pathname}
      {location.search}
    </div>
  );
}

const dashboardFixture: CrmDashboardResponse = {
  filtro: { responsavel_id: null, dias_estagnacao: 14 },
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
  taxas_conversao: {
    lead_oportunidade: 60,
    oportunidade_proposta: 66.67,
    proposta_pedido: 50,
    oportunidade_pedido: 33.33,
    leads_com_oportunidade: 6,
    oportunidades_com_proposta: 4,
    propostas_com_pedido: 2,
  },
  por_origem: [
    {
      origem: 'SITE',
      label: 'Site',
      leads: 6,
      oportunidades: 4,
      propostas: 3,
      pedidos: 2,
      valor_propostas: 80000,
      valor_pedidos: 60000,
      taxa_lead_pedido: 33.33,
    },
    {
      origem: 'INDICACAO',
      label: 'Indicação',
      leads: 4,
      oportunidades: 2,
      propostas: 1,
      pedidos: 0,
      valor_propostas: 30000,
      valor_pedidos: 0,
      taxa_lead_pedido: 0,
    },
  ],
  followups_proposta: {
    pendentes: 2,
    vencidos: 1,
    hoje: 1,
    proximos: [
      {
        id: 91,
        titulo: 'Cobrar retorno da proposta',
        tipo: 'WHATSAPP',
        agendada_para: '2026-12-23T14:00:00Z',
        proposta_id: 31,
        proposta_numero: 'PROP-20261223-0001',
        responsavel_nome: 'Maria Comercial',
        vencida: true,
      },
    ],
  },
  carteira_responsaveis: [],
  motivos_perda: [],
  fila_prioritaria: { atividades: [], oportunidades: [] },
};

const conversoesFixture = [
    {
      id: 7,
      tipo: 'PROPOSTA_PEDIDO',
      tipo_label: 'Proposta → Pedido de venda',
      empresa_id: 1,
      lead_id: 12,
      lead_nome: 'Lead Refinaria',
      oportunidade_id: 77,
      oportunidade_titulo: 'Projeto Válvulas Refinaria',
      proposta_id: 31,
      proposta_numero: 'PROP-20261223-0001',
      pedido_venda_id: 41,
      pedido_venda_numero: 'PV-20261223-0001',
      origem_lead: 'SITE',
      origem_lead_label: 'Site',
      usuario_id: 2,
      usuario_nome: 'Maria Comercial',
      valor: 45000,
      criado_em: '2026-12-23T15:00:00Z',
    },
  ];

function renderPonte() {
  return render(
    <MemoryRouter initialEntries={['/crm/ponte']}>
      <Routes>
        <Route path="/crm/ponte" element={<CRMPonte />} />
        <Route path="/crm/leads" element={<LocationProbe prefix="Leads" />} />
        <Route path="/crm/atividades/:id" element={<LocationProbe prefix="Atividade" />} />
        <Route path="/pedidos-venda/:id" element={<LocationProbe prefix="Pedido" />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('Ponte CRM ↔ Comercial (Módulo 8)', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(crmService.dashboard.get).mockResolvedValue(dashboardFixture);
    vi.mocked(crmService.conversoes.listPaginated).mockResolvedValue({
      count: conversoesFixture.length,
      next: null,
      previous: null,
      page: 1,
      page_size: 15,
      total_pages: 1,
      results: conversoesFixture,
    });
  });

  afterEach(cleanup);

  it('exibe taxas de conversão, funil, origem, follow-up de proposta e conversões', async () => {
    renderPonte();

    expect(await screen.findByText('Funil de conversão')).toBeInTheDocument();
    expect(screen.getByText('Origem do interessado')).toBeInTheDocument();
    expect(screen.getByText('Retornos de proposta')).toBeInTheDocument();
    expect(screen.getByText('Conversões recentes')).toBeInTheDocument();
    expect(screen.getAllByText(/60,0%/).length).toBeGreaterThan(0);
    expect(screen.getByText('Site')).toBeInTheDocument();
    expect(screen.getByText('Cobrar retorno da proposta')).toBeInTheDocument();
    expect(
      screen.getByRole('link', { name: /Proposta → Pedido de venda/i }),
    ).toHaveAttribute('href', '/pedidos-venda/41');
  });

  it('linha de origem navega para leads filtrados e follow-up abre a atividade', async () => {
    renderPonte();
    await screen.findByText('Origem do interessado');

    fireEvent.click(screen.getByText('Cobrar retorno da proposta'));
    expect(await screen.findByText('Atividade /crm/atividades/91')).toBeInTheDocument();
  });

  it('clique na origem abre leads com filtro de origem', async () => {
    renderPonte();
    await screen.findByText('Origem do interessado');

    fireEvent.click(screen.getByText('Indicação'));
    expect(await screen.findByText('Leads /crm/leads?origem=INDICACAO')).toBeInTheDocument();
  });
});
