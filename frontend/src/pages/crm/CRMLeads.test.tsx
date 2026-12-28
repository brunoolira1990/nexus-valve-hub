import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import CRMLeads from './CRMLeads';
import { crmService, type CrmLead } from '@/services/api/crm';

vi.mock('@/services/api/crm', () => ({
  crmService: {
    leads: {
      listPaginated: vi.fn(),
      delete: vi.fn(),
    },
  },
}));

function LocationProbe({ prefix }: { prefix: string }) {
  const location = useLocation();
  return <div>{prefix} {location.pathname}{location.search}{location.hash}</div>;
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
  origem: 'SITE',
  status: 'QUALIFICANDO',
  responsavel_id: 2,
  responsavel_nome: 'Maria Comercial',
  cliente_id: null,
  cliente_nome: '',
  observacoes: 'Interesse em válvulas esfera',
  criado_em: '2026-12-07T10:00:00Z',
  atualizado_em: '2026-12-07T10:00:00Z',
};

describe('CRMLeads', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(crmService.leads.listPaginated).mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
      next: null,
      previous: null,
      results: [leadFixture],
    });
  });

  afterEach(cleanup);

  it('navega para pagina dedicada de edicao ao clicar no nome ou botao Editar', async () => {
    render(
      <MemoryRouter initialEntries={['/crm/leads']}>
        <Routes>
          <Route path="/crm/leads" element={<CRMLeads />} />
          <Route path="/crm/leads/novo" element={<LocationProbe prefix="NovoLead" />} />
          <Route path="/crm/leads/:id" element={<LocationProbe prefix="DetalheLead" />} />
        </Routes>
      </MemoryRouter>,
    );

    const nomeLink = await screen.findByRole('link', { name: 'Metalúrgica Horizonte Ltda' });
    expect(nomeLink).toHaveAttribute('href', '/crm/leads/33');

    fireEvent.click(screen.getByTitle('Editar'));
    expect(await screen.findByText('DetalheLead /crm/leads/33')).toBeInTheDocument();
  });

  it('navega para o historico do lead na pagina dedicada', async () => {
    render(
      <MemoryRouter initialEntries={['/crm/leads']}>
        <Routes>
          <Route path="/crm/leads" element={<CRMLeads />} />
          <Route path="/crm/leads/:id" element={<LocationProbe prefix="DetalheLead" />} />
        </Routes>
      </MemoryRouter>,
    );

    await screen.findByText('Metalúrgica Horizonte Ltda');
    fireEvent.click(screen.getByTitle('Ver histórico'));
    expect(await screen.findByText('DetalheLead /crm/leads/33#historico')).toBeInTheDocument();
  });

  it('botao Novo lead navega para /crm/leads/novo', async () => {
    render(
      <MemoryRouter initialEntries={['/crm/leads']}>
        <Routes>
          <Route path="/crm/leads" element={<CRMLeads />} />
          <Route path="/crm/leads/novo" element={<LocationProbe prefix="NovoLead" />} />
        </Routes>
      </MemoryRouter>,
    );

    await screen.findByText('Metalúrgica Horizonte Ltda');
    fireEvent.click(screen.getByRole('button', { name: /Novo interessado/i }));
    expect(await screen.findByText('NovoLead /crm/leads/novo')).toBeInTheDocument();
  });
});
