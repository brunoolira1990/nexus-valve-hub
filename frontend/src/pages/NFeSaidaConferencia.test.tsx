import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import NFeSaida from '@/pages/NFeSaida';
import NFeSaidaConferenciaPage from '@/pages/NFeSaidaConferencia';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import type { NFeSaidaListItem } from '@/types';

const mockSalvar = vi.fn();
const mockValidar = vi.fn();

vi.mock('@/components/fiscal/NFeSaidaConferenciaPanel', () => ({
  NFeSaidaConferenciaPanel: ({
    nfeId,
    actionsRef,
  }: {
    nfeId: number;
    actionsRef?: { current: { salvar: () => void; validar: () => void } | null };
  }) => {
    if (actionsRef) {
      actionsRef.current = { salvar: mockSalvar, validar: mockValidar };
    }
    return <div data-testid="mock-nfe-saida-panel">Painel NF-e Saída #{nfeId}</div>;
  },
}));

vi.mock('@/hooks/usePaginatedList', () => ({
  usePaginatedList: vi.fn(),
}));

vi.mock('@/services/api/transportadoras', () => ({
  transportadorasService: {
    getAll: vi.fn().mockResolvedValue([]),
  },
}));

vi.mock('@/services/api/cadastros', () => ({
  clientesService: {
    getAll: vi.fn().mockResolvedValue([]),
  },
}));

vi.mock('@/services/api/produtos', () => ({
  produtosService: {
    getAll: vi.fn().mockResolvedValue([]),
  },
}));

const LocationSpy = () => {
  const loc = useLocation();
  return <div data-testid="location-spy">{`${loc.pathname}${loc.search}`}</div>;
};

const sampleRow: NFeSaidaListItem = {
  id: 42,
  numero: 'RASCUNHO-42',
  cliente_id: 1,
  cliente_nome: 'Cliente Teste LTDA',
  data: '2026-11-28',
  valor_total: 1500,
  status: 'RASCUNHO',
};

describe('NF-e Saída — página dedicada e redirect de deep-links (SPEC G Fase 1)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(usePaginatedList).mockReturnValue({
      items: [sampleRow],
      count: 1,
      page: 1,
      pageSize: 25,
      totalPages: 1,
      search: '',
      debouncedSearch: '',
      setSearch: vi.fn(),
      setPage: vi.fn(),
      setPageSize: vi.fn(),
      ordering: '',
      setOrdering: vi.fn(),
      filters: {},
      setFilter: vi.fn(),
      setFilters: vi.fn(),
      clearFilters: vi.fn(),
      loading: false,
      error: null,
      reload: vi.fn(),
    } as unknown as ReturnType<typeof usePaginatedList>);
  });

  it('redireciona deep-link /nfe-saida?nfe=123 para /nfe-saida/123/conferencia', async () => {
    render(
      <MemoryRouter initialEntries={['/nfe-saida?nfe=123']}>
        <LocationSpy />
        <Routes>
          <Route path="/nfe-saida" element={<NFeSaida />} />
          <Route path="/nfe-saida/:id/conferencia" element={<NFeSaidaConferenciaPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('location-spy')).toHaveTextContent('/nfe-saida/123/conferencia');
    });
    expect(screen.getByTestId('nfe-saida-cockpit-layout')).toBeInTheDocument();
    expect(screen.getByTestId('mock-nfe-saida-panel')).toHaveTextContent('Painel NF-e Saída #123');
  });

  it('navega para /nfe-saida/42/conferencia ao clicar em Abrir Conferência na listagem', async () => {
    render(
      <MemoryRouter initialEntries={['/nfe-saida']}>
        <LocationSpy />
        <Routes>
          <Route path="/nfe-saida" element={<NFeSaida />} />
          <Route path="/nfe-saida/:id/conferencia" element={<NFeSaidaConferenciaPage />} />
        </Routes>
      </MemoryRouter>,
    );

    const btn = screen.getByRole('button', { name: 'Abrir Conferência' });
    fireEvent.click(btn);

    await waitFor(() => {
      expect(screen.getByTestId('location-spy')).toHaveTextContent('/nfe-saida/42/conferencia');
    });
    expect(screen.getByTestId('mock-nfe-saida-panel')).toHaveTextContent('Painel NF-e Saída #42');
  });

  it('renderiza layout 3 zonas na página dedicada e aciona salvar/validar do header executivo', () => {
    render(
      <MemoryRouter initialEntries={['/nfe-saida/123/conferencia']}>
        <Routes>
          <Route path="/nfe-saida/:id/conferencia" element={<NFeSaidaConferenciaPage />} />
          <Route path="/nfe-saida" element={<div>Lista NF-e Saída</div>} />
        </Routes>
      </MemoryRouter>,
    );

    expect(screen.getByTestId('nfe-saida-cockpit-header')).toHaveTextContent('NF-e Saída #123');
    expect(screen.getByTestId('nfe-saida-cockpit-sidebar')).toHaveTextContent('Contexto da NF-e');
    expect(screen.getByTestId('nfe-saida-cockpit-main')).toContainElement(
      screen.getByTestId('mock-nfe-saida-panel'),
    );

    fireEvent.click(screen.getByRole('button', { name: /Validar/i }));
    expect(mockValidar).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: /Salvar/i }));
    expect(mockSalvar).toHaveBeenCalledTimes(1);
  });

  it('mantém o modal isolado de Nova NF-e Saída funcionando na listagem', async () => {
    render(
      <MemoryRouter initialEntries={['/nfe-saida']}>
        <Routes>
          <Route path="/nfe-saida" element={<NFeSaida />} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole('button', { name: /Nova NF-e/i }));
    await waitFor(() => {
      expect(screen.getByText('Nova NF-e Saída')).toBeInTheDocument();
    });
  });
});
