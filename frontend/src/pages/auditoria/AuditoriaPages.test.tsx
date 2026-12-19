import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import AuditoriaEventosPage from './AuditoriaEventosPage';
import AuditoriaEventoDetalhePage from './AuditoriaEventoDetalhePage';
import { auditoriaService, type EventoAuditoria } from '@/services/api/auditoria';

vi.mock('@/services/api/auditoria', () => ({
  auditoriaService: {
    capacidade: vi.fn(),
    historicoObjeto: vi.fn(),
    eventos: vi.fn(),
    evento: vi.fn(),
    filtros: vi.fn(),
  },
}));

const evento: EventoAuditoria = {
  id: 42,
  app_label: 'financeiro',
  model_name: 'titulofinanceiro',
  object_id: 77,
  operacao: 'UPDATE',
  acao: '',
  ator: { id: 1, nome: 'Bruno Lira' },
  criado_em: '2026-12-14T12:00:00Z',
  alteracoes: {
    valor: { antes: '100', depois: '120' },
    conta: { sensivel: true, alterado: true },
  },
};

describe('Módulo Auditoria', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(auditoriaService.filtros).mockResolvedValue({
      modulos: ['cadastros', 'financeiro'],
      entidades: [
        { app_label: 'cadastros', model_name: 'cliente' },
        { app_label: 'financeiro', model_name: 'titulofinanceiro' },
      ],
      acoes: ['baixar_titulo'],
      operacoes: ['CREATE', 'UPDATE'],
      usuarios: [{ id: 1, nome: 'Bruno Lira' }],
    });
    vi.mocked(auditoriaService.eventos).mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [evento],
    });
    vi.mocked(auditoriaService.evento).mockResolvedValue(evento);
  });

  it('lista eventos com filtros de módulo, entidade, ação, usuário e período', async () => {
    render(
      <MemoryRouter>
        <AuditoriaEventosPage />
      </MemoryRouter>,
    );

    expect(await screen.findByTestId('auditoria-lista-evento-42')).toHaveTextContent('Financeiro');
    expect(screen.getByTestId('auditoria-lista-evento-42')).toHaveTextContent('Título financeiro');
    expect(screen.getByRole('link', { name: 'Detalhe' })).toHaveAttribute(
      'href',
      '/auditoria/eventos/42',
    );

    fireEvent.change(screen.getByLabelText('Módulo'), { target: { value: 'financeiro' } });
    fireEvent.change(screen.getByLabelText('Entidade'), { target: { value: 'titulofinanceiro' } });
    fireEvent.change(screen.getByLabelText('Usuário'), { target: { value: '1' } });
    fireEvent.change(screen.getByLabelText('Data inicial'), { target: { value: '2026-12-01' } });
    fireEvent.change(screen.getByLabelText('Data final'), { target: { value: '2026-12-14' } });
    fireEvent.click(screen.getByRole('button', { name: 'Filtrar' }));

    await waitFor(() =>
      expect(auditoriaService.eventos).toHaveBeenLastCalledWith(
        expect.objectContaining({
          modulo: 'financeiro',
          entidade: 'titulofinanceiro',
          usuario: 1,
          inicio: '2026-12-01',
          fim: '2026-12-14',
          page: 1,
        }),
      ),
    );
  });

  it('detalhe mostra antes/depois e mantém campo sensível mascarado', async () => {
    render(
      <MemoryRouter initialEntries={['/auditoria/eventos/42']}>
        <Routes>
          <Route path="/auditoria/eventos/:id" element={<AuditoriaEventoDetalhePage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByRole('heading', { name: 'Evento de auditoria #42' })).toBeInTheDocument();
    expect(screen.getByTestId('auditoria-detalhe-campo-valor')).toHaveTextContent('100');
    expect(screen.getByTestId('auditoria-detalhe-campo-valor')).toHaveTextContent('120');
    expect(screen.getByTestId('auditoria-detalhe-campo-conta')).toHaveTextContent(
      'Valor protegido alterado',
    );
  });
});
