import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { NFeEntradaItemPage, NFeSaidaItemPage } from './NFeItemPages';
import {
  NFeSaidaDescartarRascunhoPage,
  NFeSaidaGerarEntradaDevolucaoPage,
} from '@/pages/confirmacao/NFeConfirmacoes';
import { nfeSaidasService } from '@/services/api/fiscal';
import { nfeEntradaConferenciaService } from '@/services/api/nfeEntradaConferencia';

vi.mock('@/services/api/fiscal', () => ({
  nfeSaidasService: {
    getById: vi.fn(),
    gerarEntradaDevolucao: vi.fn(),
    descartarRascunho: vi.fn(),
    aplicarEfeitosAutorizacaoInterna: vi.fn(),
    emitirHomologacao: vi.fn(),
    delete: vi.fn(),
  },
}));

vi.mock('@/services/api/nfeEntradaConferencia', () => ({
  nfeEntradaConferenciaService: {
    get: vi.fn(),
    previewReabertura: vi.fn(),
    reabrir: vi.fn(),
    desvincularAlocacoesVenda: vi.fn(),
  },
}));

function LocationProbe() {
  const location = useLocation();
  return <p data-testid="location">{location.pathname}</p>;
}

const nfeSaida = {
  id: 9,
  numero: '472',
  cliente_nome: 'Cliente Teste',
  status: 'RASCUNHO',
  itens: [
    {
      id: 31,
      produto_id: 5,
      produto_nome: 'Válvula esfera',
      quantidade: 2,
      valor: 150,
      numero_item: 1,
      ncm: '8481.80.97',
      cfop: '5102',
      unidade: 'UN',
    },
  ],
};

describe('NF-e: item e confirmações em páginas dedicadas', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(nfeSaidasService.getById).mockResolvedValue(nfeSaida as never);
  });

  it('item da saída abre em página própria com dados e volta para a conferência', async () => {
    render(
      <MemoryRouter initialEntries={['/nfe-saida/9/itens/31']}>
        <Routes>
          <Route path="/nfe-saida/:id/itens/:itemId" element={<NFeSaidaItemPage />} />
          <Route path="*" element={<LocationProbe />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByRole('heading', { name: 'Item 1 da NF-e 472' })).toBeInTheDocument();
    expect(screen.getAllByText('Válvula esfera').length).toBeGreaterThan(0);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    fireEvent.click(screen.getByTestId('form-shell-voltar'));
    expect(await screen.findByTestId('location')).toHaveTextContent('/nfe-saida/9/conferencia');
  });

  it('item da entrada abre em página própria com divergências', async () => {
    vi.mocked(nfeEntradaConferenciaService.get).mockResolvedValue({
      id: 20,
      numero: '123',
      serie: '1',
      fornecedor_nome: 'Fornecedor Teste',
      itens: [
        {
          id: 7,
          status: 'PENDENTE_PRODUTO',
          unidade_nf: 'UN',
          quantidade_nf: 3,
          valor_unitario_nf: 10,
          valor_total_nf: 30,
          dados_nf: {
            codigo_fornecedor: 'ABC',
            descricao_fornecedor: 'Conexão forjada',
            ncm: '7307.99.00',
            cfop: '5102',
            unidade_nf: 'UN',
          },
          divergencias: ['Produto ainda não vinculado'],
        },
      ],
    } as never);

    render(
      <MemoryRouter initialEntries={['/nfe-entrada/10/itens/7']}>
        <Routes>
          <Route path="/nfe-entrada/:id/itens/:itemId" element={<NFeEntradaItemPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByRole('heading', { name: 'Item 1 da NF-e 123' })).toBeInTheDocument();
    expect(screen.getAllByText('Conexão forjada').length).toBeGreaterThan(0);
    expect(screen.getByText('Produto ainda não vinculado')).toBeInTheDocument();
  });

  it('gerar entrada de devolução confirma na página e navega para a entrada criada', async () => {
    vi.mocked(nfeSaidasService.gerarEntradaDevolucao).mockResolvedValue({
      ok: true,
      nf_entrada_id: 55,
      mensagem: 'Rascunho criado.',
    } as never);

    render(
      <MemoryRouter
        initialEntries={[
          { pathname: '/nfe-saida/9/gerar-entrada-devolucao', state: { voltar: '/nfe-saida/9' } },
        ]}
      >
        <Routes>
          <Route
            path="/nfe-saida/:id/gerar-entrada-devolucao"
            element={<NFeSaidaGerarEntradaDevolucaoPage />}
          />
          <Route path="*" element={<LocationProbe />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(
      await screen.findByRole('heading', { name: 'Gerar entrada de devolução' }),
    ).toBeInTheDocument();
    expect(nfeSaidasService.gerarEntradaDevolucao).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Gerar entrada de devolução' }));
    await waitFor(() => expect(nfeSaidasService.gerarEntradaDevolucao).toHaveBeenCalledWith(9));
    expect(await screen.findByTestId('location')).toHaveTextContent('/nfe-entrada');
  });

  it('descartar rascunho exige motivo na página de confirmação', async () => {
    vi.mocked(nfeSaidasService.descartarRascunho).mockResolvedValue({
      mensagem: 'Descartada.',
    } as never);

    render(
      <MemoryRouter initialEntries={['/nfe-saida/9/descartar-rascunho']}>
        <Routes>
          <Route
            path="/nfe-saida/:id/descartar-rascunho"
            element={<NFeSaidaDescartarRascunhoPage />}
          />
          <Route path="*" element={<LocationProbe />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByRole('heading', { name: 'Descartar NF-e rascunho' })).toBeInTheDocument();
    const confirmar = screen.getByRole('button', { name: 'Descartar rascunho' });
    expect(confirmar).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/Motivo do descarte/), {
      target: { value: 'Rascunho duplicado' },
    });
    expect(confirmar).toBeEnabled();
    fireEvent.click(confirmar);
    await waitFor(() =>
      expect(nfeSaidasService.descartarRascunho).toHaveBeenCalledWith(9, {
        motivo: 'Rascunho duplicado',
      }),
    );
    expect(await screen.findByTestId('location')).toHaveTextContent('/nfe-saida');
  });
});
