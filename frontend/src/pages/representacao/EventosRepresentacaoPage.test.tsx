import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import EventosRepresentacaoPage from './EventosRepresentacaoPage';

vi.mock('sonner', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

const {
  mockFiscaisList,
  mockComerciaisList,
  mockComerciaisCreate,
  mockFinanceirosList,
  mockRegistrarLiquidacao,
} = vi.hoisted(() => ({
  mockFiscaisList: vi.fn(),
  mockComerciaisList: vi.fn(),
  mockComerciaisCreate: vi.fn(),
  mockFinanceirosList: vi.fn(),
  mockRegistrarLiquidacao: vi.fn(),
}));

vi.mock('@/services/api/representacao', () => ({
  documentosTerceirosService: {
    getAll: vi.fn().mockResolvedValue([
      {
        id: 21,
        numero: '3001',
        serie: '1',
        representada_nome: 'Fabricante A',
        razao_emitente: 'Fabricante A',
        v_nf: '1000.00',
      },
    ]),
  },
  eventosFiscaisRepresentacaoService: {
    listPaginated: mockFiscaisList,
    importarXmlEvento: vi.fn(),
    vincularDevolucao: vi.fn(),
  },
  eventosComerciaisRepresentacaoService: {
    listPaginated: mockComerciaisList,
    create: mockComerciaisCreate,
    aprovar: vi.fn(),
    rejeitar: vi.fn(),
    estornar: vi.fn(),
  },
  eventosFinanceirosRepresentacaoService: {
    listPaginated: mockFinanceirosList,
    registrarLiquidacao: mockRegistrarLiquidacao,
    registrarInadimplencia: vi.fn(),
    estornar: vi.fn(),
  },
}));

describe('EventosRepresentacaoPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockFiscaisList.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 1,
          documento: 21,
          documento_numero: '3001',
          documento_chave: '35260804252011000110550010000030011000030011',
          documento_correlato: null,
          documento_correlato_numero: '',
          documento_correlato_chave: '',
          representada_nome: 'Fabricante A',
          arquivo_xml: 1,
          tipo_evento_fiscal: 'CARTA_CORRECAO_110110',
          codigo_tp_evento: '110110',
          protocolo_evento: '135260000999888',
          id_evento: '',
          sequencial_evento: 1,
          data_evento: '2026-08-11T10:15:00Z',
          descricao_oficial: 'Carta de Correcao',
          justificativa_sefaz: 'Ajuste de observacoes',
          valor_impacto_fiscal: '0.00',
          processado_comissao: false,
          registrado_por: 1,
          registrado_por_nome: 'Admin',
          criado_em: '2026-08-11T10:20:00Z',
        },
      ],
    });
    mockComerciaisList.mockResolvedValue({ count: 0, next: null, previous: null, results: [] });
    mockComerciaisCreate.mockResolvedValue({ id: 5, status: 'PENDENTE_APROVACAO' });
    mockFinanceirosList.mockResolvedValue({ count: 0, next: null, previous: null, results: [] });
    mockRegistrarLiquidacao.mockResolvedValue({
      criado: true,
      evento: { id: 8, tipo_evento_financeiro: 'LIQUIDACAO_PARCELA_PARCIAL' },
    });
  });

  it('separa explicitamente os 3 domínios de eventos (Fiscal, Comercial e Financeiro)', async () => {
    render(
      <MemoryRouter>
        <EventosRepresentacaoPage />
      </MemoryRouter>,
    );

    // Domínio 1: Fiscal
    expect(await screen.findByText('NF 3001')).toBeInTheDocument();
    expect(screen.getByText('CARTA CORRECAO 110110')).toBeInTheDocument();

    // Domínio 2: Comercial
    fireEvent.click(screen.getByRole('button', { name: /Eventos Comerciais/i }));
    fireEvent.change(screen.getByLabelText(/Justificativa obrigatória/i), {
      target: { value: 'Glosa parcial acordada com a representada.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Registrar Evento Comercial/i }));

    await waitFor(() => {
      expect(mockComerciaisCreate).toHaveBeenCalledWith(
        expect.objectContaining({
          tipo_evento_comercial: 'GLOSA_COMERCIAL',
          justificativa: 'Glosa parcial acordada com a representada.',
        }),
      );
    });

    // Domínio 3: Financeiro
    fireEvent.click(screen.getByRole('button', { name: /Eventos Financeiros/i }));
    fireEvent.change(screen.getByLabelText(/Documento Fiscal de Terceiro/i), {
      target: { value: '21' },
    });
    fireEvent.change(screen.getByLabelText(/Valor Liquidado/i), {
      target: { value: '500.00' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Registrar Liquidação/i }));

    await waitFor(() => {
      expect(mockRegistrarLiquidacao).toHaveBeenCalledWith(
        expect.objectContaining({
          documento: 21,
          valor_liquidado: '500.00',
        }),
      );
    });
  });
});
