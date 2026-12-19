import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { ExpedicaoCancelarPage, ExpedicaoExcluirPage, ExpedicaoStatusPage } from './ExpedicaoAcoesPage';
import { expedicaoService } from '@/services/api/expedicao';
import type { ExpedicaoItem } from '@/types/expedicao';

vi.mock('@/services/api/expedicao', () => ({
  expedicaoService: {
    getById: vi.fn(),
    alterarStatus: vi.fn(),
    cancelar: vi.fn(),
    delete: vi.fn(),
  },
}));

const item = {
  id: 41,
  codigo: 'EXP-20261207-0001',
  tipo_operacao: 'ESTOQUE_PROPRIO',
  status: 'RASCUNHO',
  transicoes_permitidas: ['AGUARDANDO_SEPARACAO', 'OCORRENCIA', 'CANCELADO'],
  cliente_nome: 'Refinaria Sul S/A',
  ocorrencia_descricao: '',
  data_hora_entrega_real: null,
} as unknown as ExpedicaoItem;

function LocationProbe() {
  const loc = useLocation();
  return <div data-testid="location-probe">{loc.pathname}</div>;
}

function renderPage(path: string, element: React.ReactNode) {
  return render(
    <MemoryRouter initialEntries={[{ pathname: path, state: { voltar: '/expedicao' } }]}>
      <Routes>
        <Route path="/expedicao/:id/status" element={element} />
        <Route path="/expedicao/:id/cancelar" element={element} />
        <Route path="/expedicao/:id/excluir" element={element} />
        <Route path="/expedicao" element={<LocationProbe />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('ExpedicaoAcoesPage (Lote 3)', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(expedicaoService.getById).mockResolvedValue(item);
    vi.mocked(expedicaoService.alterarStatus).mockResolvedValue(item);
    vi.mocked(expedicaoService.cancelar).mockResolvedValue(item);
    vi.mocked(expedicaoService.delete).mockResolvedValue(undefined);
  });
  afterEach(cleanup);

  it('status: oferece só transições permitidas e confirma com verbo real', async () => {
    renderPage('/expedicao/41/status', <ExpedicaoStatusPage />);
    const select = (await screen.findByLabelText('Novo status da expedição')) as HTMLSelectElement;
    expect(Array.from(select.options).map((o) => o.value)).toEqual([
      'AGUARDANDO_SEPARACAO', 'OCORRENCIA', 'CANCELADO',
    ]);
    fireEvent.click(screen.getByRole('button', { name: 'Alterar status' }));
    await waitFor(() => {
      expect(expedicaoService.alterarStatus).toHaveBeenCalledWith(41, {
        status: 'AGUARDANDO_SEPARACAO',
        ocorrencia_descricao: undefined,
      });
    });
    expect(await screen.findByTestId('location-probe')).toHaveTextContent('/expedicao');
  });

  it('cancelar: exige confirmação dedicada e envia motivo', async () => {
    renderPage('/expedicao/41/cancelar', <ExpedicaoCancelarPage />);
    expect(await screen.findByText(/Expedição EXP-20261207-0001/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/Motivo do cancelamento/), { target: { value: 'Cliente desistiu' } });
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar expedição' }));
    await waitFor(() => {
      expect(expedicaoService.cancelar).toHaveBeenCalledWith(41, 'Cliente desistiu');
    });
  });

  it('excluir: confirmação dedicada com verbo real', async () => {
    renderPage('/expedicao/41/excluir', <ExpedicaoExcluirPage />);
    expect(await screen.findByText(/Somente rascunhos/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Excluir expedição' }));
    await waitFor(() => expect(expedicaoService.delete).toHaveBeenCalledWith(41));
  });
});
