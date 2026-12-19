import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import FechamentoComissaoDetalhePage from './FechamentoComissaoDetalhePage';

vi.mock('sonner', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

vi.mock('@/services/api/auditoria', () => ({
  auditoriaService: {
    historicoObjeto: vi.fn().mockResolvedValue({ count: 0, results: [] }),
  },
}));

const mockFechamento = {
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
  status: 'APROVADO_INTERNO',
  status_label: 'Aprovado internamente',
  versao_fechamento: 1,
  esta_congelado: false,
  quantidade_itens: 1,
  tomador_nfse_snapshot_json: {
    modo: 'REPRESENTADA',
    razao_social: 'Fabricante Alfa LTDA',
    cnpj: '04252011000110',
  },
  snapshot_fechamento_json: {},
  itens: [
    {
      id: 1,
      fechamento: 7,
      lancamento: 99,
      ativo: true,
      tipo_lancamento: 'CREDITO_FATURAMENTO',
      tipo_lancamento_label: 'Crédito por faturamento (NF-e)',
      competencia_referencia: '2026-08-10',
      documento_id: 4,
      documento_numero: '4001',
      documento_chave: '35260804252011000110550010000040011000040011',
      cliente_comprador_nome: 'Compradora Final LTDA',
      pedido_id: 3,
      pedido_numero: 'PR-20260805-0001',
      sinal: 1,
      valor_base_snapshot: '870.00',
      aliquota_snapshot: '8.0000',
      valor_comissao_snapshot: '69.60',
      memoria_snapshot_json: { formula: '870.00 * 8.0000% = 69.60' },
      chave_idempotencia: 'FAT:vinc:1',
      incluido_em: '2026-08-31T10:00:00Z',
    },
  ],
  eventos: [],
};

const { mockGetById, mockFechar } = vi.hoisted(() => ({
  mockGetById: vi.fn(),
  mockFechar: vi.fn(),
}));

vi.mock('@/services/api/representacao', () => ({
  fechamentosComissaoService: {
    getById: mockGetById,
    fechar: mockFechar,
    reabrir: vi.fn(),
    conferir: vi.fn(),
    aprovar: vi.fn(),
    enviarRepresentada: vi.fn(),
    contestar: vi.fn(),
    cancelar: vi.fn(),
    atualizarItens: vi.fn(),
    downloadPdf: vi.fn(),
    downloadXlsx: vi.fn(),
  },
}));

describe('FechamentoComissaoDetalhePage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockGetById.mockResolvedValue(mockFechamento);
    mockFechar.mockResolvedValue({
      ...mockFechamento,
      status: 'FECHADO',
      status_label: 'Fechado',
      esta_congelado: true,
      snapshot_fechamento_json: { totais: { valor_liquido_comissao: '69.60' } },
    });
  });

  it('exibe tomador NFS-e separado do cliente comprador, memória de cálculo e permite congelar fechamento', async () => {
    render(
      <MemoryRouter initialEntries={['/representacao/fechamentos/7']}>
        <Routes>
          <Route path="/representacao/fechamentos/:id" element={<FechamentoComissaoDetalhePage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/Fechamento FC-20260831-0001/i)).toBeInTheDocument();
    expect(screen.getByText('Fabricante Alfa LTDA')).toBeInTheDocument();
    expect(screen.getByText('Compradora Final LTDA')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Ver Memória/i }));
    expect(await screen.findByText(/870\.00 \* 8\.0000% = 69\.60/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Fechar \(Congelar Snapshot\)/i }));
    // Confirmação em seção dedicada (Lote 4).
    fireEvent.click(await screen.findByRole('button', { name: 'Fechar fechamento' }));
    await waitFor(() => {
      expect(mockFechar).toHaveBeenCalledWith(7, '');
    });
  });
});
