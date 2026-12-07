import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import CRMAtividades from './CRMAtividades';
import { crmService, type CrmAtividade } from '@/services/api/crm';

vi.mock('@/services/api/crm', () => ({
  crmService: {
    atividades: {
      listPaginated: vi.fn(),
      update: vi.fn(),
      delete: vi.fn(),
    },
  },
}));

function LocationProbe({ prefix }: { prefix: string }) {
  const location = useLocation();
  return <div>{prefix} {location.pathname}{location.search}</div>;
}

const atividadeFixture: CrmAtividade = {
  id: 55,
  titulo: 'Ligar para comprador',
  tipo: 'LIGACAO',
  status: 'PENDENTE',
  lead_id: 33,
  lead_nome: 'Metalúrgica Horizonte Ltda',
  oportunidade_id: 77,
  oportunidade_titulo: 'Projeto Válvulas Refinaria',
  responsavel_id: 2,
  responsavel_nome: 'Maria Comercial',
  descricao: 'Confirmar especificação técnica',
  agendada_para: '2026-12-10T14:00:00Z',
  concluida_em: null,
  criado_em: '2026-12-07T10:00:00Z',
  atualizado_em: '2026-12-07T10:00:00Z',
};

describe('CRMAtividades', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(crmService.atividades.listPaginated).mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
      next: null,
      previous: null,
      results: [atividadeFixture],
    });
  });

  afterEach(cleanup);

  it('exibe links de vinculo e navega para pagina dedicada ao editar', async () => {
    render(
      <MemoryRouter initialEntries={['/crm/atividades']}>
        <Routes>
          <Route path="/crm/atividades" element={<CRMAtividades />} />
          <Route path="/crm/atividades/:id" element={<LocationProbe prefix="DetalheAtividade" />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByRole('link', { name: 'Ligar para comprador' })).toHaveAttribute('href', '/crm/atividades/55');
    expect(screen.getByRole('link', { name: 'Metalúrgica Horizonte Ltda' })).toHaveAttribute('href', '/crm/leads/33');
    expect(screen.getByRole('link', { name: 'Projeto Válvulas Refinaria' })).toHaveAttribute('href', '/crm/oportunidades/77');

    fireEvent.click(screen.getByTitle('Editar'));
    expect(await screen.findByText('DetalheAtividade /crm/atividades/55')).toBeInTheDocument();
  });

  it('permite concluir atividade pendente diretamente na listagem', async () => {
    vi.mocked(crmService.atividades.update).mockResolvedValue({
      ...atividadeFixture,
      status: 'CONCLUIDA',
      concluida_em: '2026-12-07T17:10:00Z',
    });

    render(
      <MemoryRouter initialEntries={['/crm/atividades']}>
        <Routes>
          <Route path="/crm/atividades" element={<CRMAtividades />} />
        </Routes>
      </MemoryRouter>,
    );

    await screen.findByText('Ligar para comprador');
    fireEvent.click(screen.getByTitle('Concluir atividade'));

    await waitFor(() => {
      expect(crmService.atividades.update).toHaveBeenCalledWith(55, { status: 'CONCLUIDA' });
    });
  });

  it('botao Nova atividade navega para /crm/atividades/nova', async () => {
    render(
      <MemoryRouter initialEntries={['/crm/atividades']}>
        <Routes>
          <Route path="/crm/atividades" element={<CRMAtividades />} />
          <Route path="/crm/atividades/nova" element={<LocationProbe prefix="NovaAtividade" />} />
        </Routes>
      </MemoryRouter>,
    );

    await screen.findByText('Ligar para comprador');
    fireEvent.click(screen.getByRole('button', { name: /Nova atividade/i }));
    expect(await screen.findByText('NovaAtividade /crm/atividades/nova')).toBeInTheDocument();
  });
});
