import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import CRMLeadDetalhe from './CRMLeadDetalhe';
import { crmService, type CrmHistoricoLead, type CrmLead } from '@/services/api/crm';
import { clientesService } from '@/services/api/clientes';
import { colaboradoresService } from '@/services/api/colaboradores';
import type { Cliente, Colaborador } from '@/types';

vi.mock('@/services/api/crm', () => ({
  crmService: {
    leads: {
      getById: vi.fn(),
      create: vi.fn(),
      update: vi.fn(),
      delete: vi.fn(),
    },
    historicoLeads: {
      listPaginated: vi.fn(),
    },
  },
}));

vi.mock('@/services/api/clientes', () => ({
  clientesService: { getAll: vi.fn() },
}));

vi.mock('@/services/api/colaboradores', () => ({
  colaboradoresService: { getAll: vi.fn() },
}));

function LocationProbe({ prefix }: { prefix: string }) {
  const location = useLocation();
  return <div>{prefix} {location.pathname}{location.search}</div>;
}

const leadFixture: CrmLead = {
  id: 33,
  nome: 'Metalúrgica Horizonte Ltda',
  cnpj: '11222333000181',
  nome_contato: 'João Compras',
  email: 'joao@horizonte.com.br',
  telefone: '(11) 99999-0000',
  cidade: 'Campinas',
  uf: 'SP',
  produto_interesse: 'Válvula Esfera 2"',
  origem: 'SITE',
  status: 'QUALIFICANDO',
  responsavel_id: 2,
  responsavel_nome: 'Maria Comercial',
  cliente_id: 10,
  cliente_nome: 'Cliente Horizonte S/A',
  observacoes: 'Interesse inicial',
  criado_em: '2026-12-07T10:00:00Z',
  atualizado_em: '2026-12-07T10:00:00Z',
};

const historicoFixture: CrmHistoricoLead = {
  id: 501,
  lead_id: 33,
  lead_nome: 'Metalúrgica Horizonte Ltda',
  evento: 'CONVERSAO',
  titulo: 'Pedido de venda PV-20261207-0001 gerado da proposta PROP-20261207-0001',
  descricao: 'Conversão total concluída.',
  atividade_id: null,
  realizado_por_id: 2,
  realizado_por_nome: 'Maria Comercial',
  dados: {
    oportunidade_id: 77,
    proposta_id: 301,
    proposta_numero: 'PROP-20261207-0001',
    pedido_venda_id: 901,
    pedido_venda_numero: 'PV-20261207-0001',
  },
  criado_em: '2026-12-07T12:00:00Z',
};

function renderPage(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/crm/leads" element={<div>Listagem Leads</div>} />
        <Route path="/crm/leads/novo" element={<CRMLeadDetalhe />} />
        <Route path="/crm/leads/:id" element={<CRMLeadDetalhe />} />
        <Route path="/crm/oportunidades/nova" element={<LocationProbe prefix="NovaOpp" />} />
        <Route path="/crm/oportunidades/:id" element={<LocationProbe prefix="DetalheOpp" />} />
        <Route path="/propostas/:id" element={<LocationProbe prefix="DetalheProposta" />} />
        <Route path="/pedidos-venda" element={<LocationProbe prefix="DetalhePedido" />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('CRMLeadDetalhe', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(clientesService.getAll).mockResolvedValue([
      { id: 10, razao_social: 'Cliente Horizonte S/A' } as Cliente,
    ]);
    vi.mocked(colaboradoresService.getAll).mockResolvedValue([
      { id: 2, nome: 'Maria Comercial', ativo: true } as Colaborador,
    ]);
    vi.mocked(crmService.historicoLeads.listPaginated).mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 100,
      total_pages: 1,
      next: null,
      previous: null,
      results: [historicoFixture],
    });
  });

  afterEach(cleanup);

  it('cria novo lead e redireciona para o detalhe com historico', async () => {
    vi.mocked(crmService.leads.create).mockResolvedValue({ ...leadFixture, id: 44, nome: 'Novo Prospect' });
    vi.mocked(crmService.leads.getById).mockResolvedValue({ ...leadFixture, id: 44, nome: 'Novo Prospect' });

    renderPage('/crm/leads/novo');

    expect(await screen.findByRole('heading', { name: 'Novo interessado' })).toBeInTheDocument();
    expect(crmService.leads.getById).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/Nome da empresa/i), { target: { value: 'Novo Prospect' } });
    fireEvent.change(screen.getByLabelText(/^UF$/i), { target: { value: 'mg' } });
    fireEvent.change(screen.getByLabelText(/Responsável/i), { target: { value: '2' } });
    fireEvent.click(screen.getByRole('button', { name: /Salvar/i }));

    await waitFor(() => {
      expect(crmService.leads.create).toHaveBeenCalledWith(
        expect.objectContaining({
          nome: 'Novo Prospect',
          uf: 'MG',
          responsavel_id: 2,
        }),
      );
    });
    expect(await screen.findByText('Histórico do Interessado')).toBeInTheDocument();
  });

  it('carrega detalhe do lead com timeline embutida e navega para nova oportunidade com lead_id', async () => {
    vi.mocked(crmService.leads.getById).mockResolvedValue(leadFixture);

    renderPage('/crm/leads/33');

    expect(screen.getByRole('status')).toHaveTextContent('Carregando interessado...');
    expect(await screen.findByRole('heading', { name: 'Metalúrgica Horizonte Ltda' })).toBeInTheDocument();
    expect(crmService.leads.getById).toHaveBeenCalledWith(33);
    expect(crmService.historicoLeads.listPaginated).toHaveBeenCalledWith({ lead_id: 33, limit: 100 });

    expect(await screen.findByText(/Pedido de venda PV-20261207-0001 gerado/i)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Oportunidade #77' })).toHaveAttribute('href', '/crm/oportunidades/77');
    expect(screen.getByRole('link', { name: 'Proposta PROP-20261207-0001' })).toHaveAttribute('href', '/propostas/301');
    expect(screen.getByRole('link', { name: 'Pedido PV-20261207-0001' })).toHaveAttribute('href', '/pedidos-venda?pedido=901');

    fireEvent.click(screen.getByRole('button', { name: 'Nova oportunidade' }));
    expect(await screen.findByText('NovaOpp /crm/oportunidades/nova?lead_id=33')).toBeInTheDocument();
  });

  it('bloqueia ID invalido sem consultar API', () => {
    renderPage('/crm/leads/invalido');
    expect(screen.getByRole('alert')).toHaveTextContent('Identificador de interessado inválido.');
    expect(crmService.leads.getById).not.toHaveBeenCalled();
  });

  it('exibe erro e permite tentar novamente ao falhar carregamento', async () => {
    vi.mocked(crmService.leads.getById)
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce(leadFixture);

    renderPage('/crm/leads/33');
    expect(await screen.findByRole('alert')).toHaveTextContent('Não foi possível carregar o interessado.');
    fireEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
    expect(await screen.findByRole('heading', { name: 'Metalúrgica Horizonte Ltda' })).toBeInTheDocument();
  });

  it('executa fluxo guiado de qualificacao, descarte e conversao em oportunidade com cliente_id', async () => {
    const leadNovo: CrmLead = {
      ...leadFixture,
      status: 'NOVO',
      oportunidades_count: 1,
      oportunidades_resumo: [
        {
          id: 77,
          titulo: 'Projeto Válvulas Refinaria',
          status: 'ABERTA',
          etapa: 'PROPOSTA',
          valor_estimado: '45000.00',
          probabilidade: 75,
        },
      ],
    };
    vi.mocked(crmService.leads.getById).mockResolvedValue(leadNovo);
    vi.mocked(crmService.leads.update).mockResolvedValue({ ...leadNovo, status: 'QUALIFICANDO' });

    renderPage('/crm/leads/33');
    expect(await screen.findByText('Qualificação e conversão do Interessado')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Projeto Válvulas Refinaria' })).toHaveAttribute('href', '/crm/oportunidades/77');

    fireEvent.click(screen.getByRole('button', { name: 'Iniciar qualificação' }));
    await waitFor(() => {
      expect(crmService.leads.update).toHaveBeenCalledWith(33, {
        status: 'QUALIFICANDO',
        cliente_id: 10,
        responsavel_id: 2,
      });
    });

    fireEvent.click(screen.getByRole('button', { name: 'Converter em oportunidade' }));
    expect(
      await screen.findByText('NovaOpp /crm/oportunidades/nova?lead_id=33&cliente_id=10&responsavel_id=2'),
    ).toBeInTheDocument();
  });
});
