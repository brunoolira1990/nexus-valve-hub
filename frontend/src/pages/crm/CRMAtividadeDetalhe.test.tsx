import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import CRMAtividadeDetalhe from './CRMAtividadeDetalhe';
import { crmService, type CrmAtividade, type CrmLead, type CrmOportunidade } from '@/services/api/crm';
import { colaboradoresService } from '@/services/api/colaboradores';
import type { Colaborador } from '@/types';

vi.mock('@/services/api/crm', () => ({
  crmService: {
    leads: { getAll: vi.fn() },
    oportunidades: { getAll: vi.fn() },
    atividades: {
      getById: vi.fn(),
      create: vi.fn(),
      update: vi.fn(),
      delete: vi.fn(),
    },
  },
}));

vi.mock('@/services/api/colaboradores', () => ({
  colaboradoresService: { getAll: vi.fn() },
}));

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

function renderPage(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/crm/atividades" element={<div>Listagem Atividades</div>} />
        <Route path="/crm/atividades/nova" element={<CRMAtividadeDetalhe />} />
        <Route path="/crm/atividades/:id" element={<CRMAtividadeDetalhe />} />
        <Route path="/crm/leads/:id" element={<div>Detalhe Lead</div>} />
        <Route path="/crm/oportunidades/:id" element={<div>Detalhe Oportunidade</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('CRMAtividadeDetalhe', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(crmService.leads.getAll).mockResolvedValue([
      { id: 33, nome: 'Metalúrgica Horizonte Ltda' } as CrmLead,
    ]);
    vi.mocked(crmService.oportunidades.getAll).mockResolvedValue([
      { id: 77, titulo: 'Projeto Válvulas Refinaria', lead_id: 33 } as CrmOportunidade,
    ]);
    vi.mocked(colaboradoresService.getAll).mockResolvedValue([
      { id: 2, nome: 'Maria Comercial', ativo: true } as Colaborador,
    ]);
  });

  afterEach(cleanup);

  it('cria nova atividade com responsavel_id e redireciona para o detalhe', async () => {
    vi.mocked(crmService.atividades.create).mockResolvedValue({ ...atividadeFixture, id: 66, titulo: 'Enviar catálogo' });
    vi.mocked(crmService.atividades.getById).mockResolvedValue({ ...atividadeFixture, id: 66, titulo: 'Enviar catálogo' });

    renderPage('/crm/atividades/nova');

    expect(await screen.findByRole('heading', { name: 'Nova atividade' })).toBeInTheDocument();
    expect(crmService.atividades.getById).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/Título/i), { target: { value: 'Enviar catálogo' } });
    fireEvent.change(screen.getByLabelText(/^Interessado$/i), { target: { value: '33' } });
    fireEvent.change(screen.getByLabelText(/^Oportunidade$/i), { target: { value: '77' } });
    fireEvent.change(screen.getByLabelText(/Responsável/i), { target: { value: '2' } });
    fireEvent.change(screen.getByLabelText(/Descrição/i), { target: { value: 'Linha inox 316' } });
    fireEvent.click(screen.getByRole('button', { name: /Salvar/i }));

    await waitFor(() => {
      expect(crmService.atividades.create).toHaveBeenCalledWith(
        expect.objectContaining({
          titulo: 'Enviar catálogo',
          lead_id: 33,
          oportunidade_id: 77,
          responsavel_id: 2,
          descricao: 'Linha inox 316',
        }),
      );
    });
    expect(await screen.findByRole('heading', { name: 'Enviar catálogo' })).toBeInTheDocument();
  });

  it('carrega detalhe da atividade com links de vinculo e permite concluir', async () => {
    vi.mocked(crmService.atividades.getById).mockResolvedValue(atividadeFixture);
    vi.mocked(crmService.atividades.update).mockResolvedValue({
      ...atividadeFixture,
      status: 'CONCLUIDA',
      concluida_em: '2026-12-07T17:15:00Z',
    });

    renderPage('/crm/atividades/55');

    expect(screen.getByRole('status')).toHaveTextContent('Carregando atividade...');
    expect(await screen.findByRole('heading', { name: 'Ligar para comprador' })).toBeInTheDocument();
    expect(crmService.atividades.getById).toHaveBeenCalledWith(55);

    expect(screen.getByRole('link', { name: 'Metalúrgica Horizonte Ltda' })).toHaveAttribute('href', '/crm/leads/33');
    expect(screen.getByRole('link', { name: 'Projeto Válvulas Refinaria' })).toHaveAttribute('href', '/crm/oportunidades/77');

    fireEvent.click(screen.getByRole('button', { name: 'Concluir atividade' }));
    await waitFor(() => {
      expect(crmService.atividades.update).toHaveBeenCalledWith(55, { status: 'CONCLUIDA' });
    });
  });

  it('pre-seleciona lead e oportunidade via query params', async () => {
    renderPage('/crm/atividades/nova?lead_id=33&oportunidade_id=77');
    const leadSelect = (await screen.findByLabelText(/^Interessado$/i)) as HTMLSelectElement;
    const oppSelect = screen.getByLabelText(/^Oportunidade$/i) as HTMLSelectElement;
    await waitFor(() => {
      expect(leadSelect.value).toBe('33');
      expect(oppSelect.value).toBe('77');
    });
  });

  it('bloqueia ID invalido sem consultar API', () => {
    renderPage('/crm/atividades/invalido');
    expect(screen.getByRole('alert')).toHaveTextContent('Identificador de atividade inválido.');
    expect(crmService.atividades.getById).not.toHaveBeenCalled();
  });

  it('exibe erro e permite tentar novamente ao falhar carregamento', async () => {
    vi.mocked(crmService.atividades.getById)
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce(atividadeFixture);

    renderPage('/crm/atividades/55');
    expect(await screen.findByRole('alert')).toHaveTextContent('Não foi possível carregar a atividade.');
    fireEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
    expect(await screen.findByRole('heading', { name: 'Ligar para comprador' })).toBeInTheDocument();
  });
});
