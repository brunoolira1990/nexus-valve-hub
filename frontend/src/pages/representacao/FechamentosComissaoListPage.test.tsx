import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import FechamentosComissaoListPage from './FechamentosComissaoListPage';

vi.mock('sonner', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

vi.mock('@/services/api/empresas', () => ({
  empresasService: {
    getAll: vi.fn().mockResolvedValue([]),
  },
}));

const { mockFechList, mockLancList } = vi.hoisted(() => ({
  mockFechList: vi.fn(),
  mockLancList: vi.fn(),
}));

vi.mock('@/services/api/representacao', () => ({
  representadasService: {
    search: vi.fn().mockResolvedValue([]),
  },
  fechamentosComissaoService: {
    listPaginated: mockFechList,
    previa: vi.fn(),
    create: vi.fn(),
  },
  lancamentosComissaoService: {
    listPaginated: mockLancList,
    apurarPeriodo: vi.fn(),
    aprovarRevisao: vi.fn(),
  },
}));

describe('FechamentosComissaoListPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockFechList.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 7,
          numero: 'FC-20260831-0001',
          empresa: 1,
          empresa_nome: 'Nexus LTDA',
          representada: 2,
          representada_nome: 'Fabricante Alfa LTDA',
          representada_cnpj: '04252011000110',
          contrato_versao: 1,
          competencia_inicio: '2026-08-01',
          competencia_fim: '2026-08-31',
          data_corte: '2026-08-31',
          data_vencimento_prevista: '2026-09-15',
          total_base_calculo: '870.00',
          total_creditos: '69.60',
          total_estornos_fiscais: '0.00',
          total_ajustes_comerciais: '0.00',
          valor_liquido_comissao: '69.60',
          status: 'FECHADO',
          status_label: 'Fechado',
          versao_fechamento: 1,
          esta_congelado: true,
          quantidade_itens: 1,
          tomador_nfse_snapshot_json: { razao_social: 'Fabricante Alfa LTDA' },
        },
      ],
    });
    mockLancList.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 99,
          empresa: 1,
          empresa_nome: 'Nexus LTDA',
          representada: 2,
          representada_nome: 'Fabricante Alfa LTDA',
          contrato_versao: 1,
          contrato_numero: 'CTR-1',
          contrato_versao_numero: 1,
          pedido: 3,
          pedido_numero: 'PR-20260805-0001',
          documento: 4,
          documento_numero: '4001',
          documento_chave: '35260804252011000110550010000040011000040011',
          cliente_comprador_nome: 'Compradora Final LTDA',
          vinculo_faturamento: 1,
          evento_fiscal: null,
          evento_comercial: null,
          evento_financeiro: null,
          tipo_lancamento: 'CREDITO_FATURAMENTO',
          tipo_lancamento_label: 'Crédito por faturamento (NF-e)',
          competencia_referencia: '2026-08-10',
          valor_base_calculo: '870.00',
          aliquota_aplicada: '8.0000',
          valor_comissao: '69.60',
          sinal: 1,
          chave_idempotencia: 'FAT:vinc:1',
          memoria_calculo_json: { formula: '870.00 * 8.0000% = 69.60' },
          status: 'FECHADO',
          status_label: 'Fechado',
          observacoes: '',
          fechamento_ativo_id: 7,
          fechamento_ativo_numero: 'FC-20260831-0001',
          criado_em: '2026-08-10T10:00:00Z',
          atualizado_em: '2026-08-10T10:00:00Z',
        },
      ],
    });
  });

  it('lista fechamentos e permite inspecionar memória de cálculo na aba de lançamentos', async () => {
    render(
      <MemoryRouter>
        <FechamentosComissaoListPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText('FC-20260831-0001')).toBeInTheDocument();
    expect(screen.getByText('Fabricante Alfa LTDA')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Lançamentos de Comissão/i }));
    expect(await screen.findByText(/Crédito por faturamento/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Memória' }));
    expect(await screen.findByText(/870\.00 \* 8\.0000% = 69\.60/)).toBeInTheDocument();
  });
});
