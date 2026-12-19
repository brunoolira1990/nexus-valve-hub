import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { FinanceiroHistoricoAuditoria } from './FinanceiroHistoricoAuditoria';
import { auditoriaService } from '@/services/api/auditoria';

vi.mock('@/services/api/auditoria', () => ({
  auditoriaService: { historicoObjeto: vi.fn() },
}));

const mockHistorico = vi.mocked(auditoriaService.historicoObjeto);

describe('FinanceiroHistoricoAuditoria', () => {
  it('mostra ação, quem, quando e valores antes/depois, respeitando mascaramento', async () => {
    mockHistorico.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 1,
          operacao: 'UPDATE',
          ator: { id: 2, nome: 'Bruno' },
          criado_em: '2026-12-11T10:00:00',
          alteracoes: {
            valor_original: { antes: '100.00', depois: '120.00' },
            observacoes: { sensivel: true, alterado: true },
          },
        },
      ],
    });
    render(<FinanceiroHistoricoAuditoria modelo="titulofinanceiro" objetoId={7} />);
    expect(await screen.findByText(/Alteração/)).toBeInTheDocument();
    expect(screen.getByText(/Bruno/)).toBeInTheDocument();
    expect(screen.getByText(/100\.00 → 120\.00/)).toBeInTheDocument();
    expect(screen.getByText(/valor protegido alterado/)).toBeInTheDocument();
    expect(mockHistorico).toHaveBeenCalledWith('financeiro', 'titulofinanceiro', 7, {
      page_size: 50,
    });
  });

  it('estado vazio oficial', async () => {
    mockHistorico.mockResolvedValue({ count: 0, next: null, previous: null, results: [] });
    render(<FinanceiroHistoricoAuditoria modelo="creditofinanceiro" objetoId={3} />);
    expect(await screen.findByText('Sem registros de auditoria')).toBeInTheDocument();
  });
});
