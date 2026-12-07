import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import DocumentosTerceirosPage from './DocumentosTerceirosPage';

vi.mock('sonner', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

vi.mock('@/services/api/cadastros', () => ({
  empresasService: {
    getAll: vi.fn().mockResolvedValue([
      { id: 1, razao_social: 'Nexus Válvulas LTDA', cnpj: '11222333000181', uf: 'SP' },
    ]),
  },
}));

vi.mock('@/services/api/auditoria', () => ({
  auditoriaService: {
    historicoObjeto: vi.fn().mockResolvedValue({ count: 0, results: [] }),
  },
}));

const mockDocPendente = {
  id: 10,
  empresa: 1,
  empresa_nome: 'Nexus Válvulas LTDA',
  representada: null,
  representada_nome: '',
  cliente: 5,
  cliente_nome: 'Compradora Final LTDA',
  tipo_documento: 'NFE_FATURAMENTO',
  chave_acesso: '35260860701190000104550010000010031000010033',
  numero: '1003',
  serie: '1',
  modelo: '55',
  data_emissao: '2026-08-10T14:30:00Z',
  natureza_operacao: 'VENDA',
  finalidade_nfe: '1',
  chave_referenciada: '',
  documento_referenciado: null,
  cnpj_emitente: '60701190000104',
  razao_emitente: 'Parceiro Terceiro LTDA',
  cnpj_destinatario: '40688134000161',
  razao_destinatario: 'Compradora Final LTDA',
  numero_pedido_xml: '',
  v_prod: '1000.00',
  v_nf: '1050.00',
  v_ipi: '50.00',
  v_icms: '180.00',
  v_icms_st: '0.00',
  v_frete: '0.00',
  v_desc: '0.00',
  status_fiscal: 'AUTORIZADA',
  status_validacao_operacional: 'PENDENTE_AUTORIZACAO_EXCECAO',
  status_vinculacao: 'PENDENTE',
  valor_vinculado_total: '0.00',
  apto_para_vinculacao: false,
  qtd_vinculos_ativos: 0,
  sha256: 'abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890',
  nome_arquivo_original: 'nfe_1003.xml',
  importado_em: '2026-08-10T15:00:00Z',
  validacoes_json: {
    divergencias: [
      {
        codigo: 'EMITENTE_NAO_RECONHECIDO',
        mensagem: 'CNPJ emitente não pertence a nenhuma representada cadastrada.',
      },
    ],
    alertas: [],
  },
  itens: [
    {
      id: 1,
      n_item: 1,
      c_prod: 'VALV-001',
      x_prod: 'Valvula Esfera 2 Pol',
      ncm: '84818095',
      cfop: '5101',
      u_com: 'UN',
      q_com: '10.0000',
      v_un_com: '100.0000',
      v_prod: '1000.00',
      v_desc: '0.00',
      v_frete: '0.00',
      v_seg: '0.00',
      v_outro: '0.00',
      v_ipi: '50.00',
      v_icms: '180.00',
      v_icms_st: '0.00',
      v_pis: '16.50',
      v_cofins: '76.00',
      v_ibs: '0.00',
      v_cbs: '0.00',
      x_ped: '',
      n_item_ped: '',
    },
  ],
  vinculos_ativos: [],
  qtd_eventos_fiscais: 0,
  qtd_eventos_comerciais: 0,
  qtd_eventos_financeiros: 0,
};

const { mockListPaginated, mockGetById, mockHistorico, mockAutorizarExcecao } = vi.hoisted(() => ({
  mockListPaginated: vi.fn(),
  mockGetById: vi.fn(),
  mockHistorico: vi.fn(),
  mockAutorizarExcecao: vi.fn(),
}));

vi.mock('@/services/api/representacao', () => ({
  representadasService: {
    search: vi.fn().mockResolvedValue([]),
    getById: vi.fn().mockResolvedValue(null),
  },
  pedidosRepresentacaoService: {
    listPaginated: vi.fn().mockResolvedValue({ count: 0, results: [] }),
  },
  documentosTerceirosService: {
    listPaginated: mockListPaginated,
    getById: mockGetById,
    historicoVinculos: mockHistorico,
    autorizarExcecao: mockAutorizarExcecao,
    importarXmls: vi.fn(),
    vincularPedidos: vi.fn(),
    corrigirVinculos: vi.fn(),
    downloadXml: vi.fn(),
    verificarIntegridade: vi.fn(),
  },
}));

describe('DocumentosTerceirosPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockListPaginated.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [mockDocPendente],
    });
    mockGetById.mockResolvedValue(mockDocPendente);
    mockHistorico.mockResolvedValue([]);
    mockAutorizarExcecao.mockResolvedValue({
      ...mockDocPendente,
      status_validacao_operacional: 'EXCECAO_AUTORIZADA',
      apto_para_vinculacao: true,
    });
  });

  it('lista documentos custodiados, inspeciona divergência e autoriza exceção auditada', async () => {
    render(
      <MemoryRouter>
        <DocumentosTerceirosPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText('NF 1003/1')).toBeInTheDocument();
    expect(screen.getByText('Pendente exceção')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Inspecionar/i }));
    expect(await screen.findByText(/Divergências Contextuais Identificadas/i)).toBeInTheDocument();

    const textarea = screen.getByLabelText(/Justificativa obrigatória/i);
    fireEvent.change(textarea, {
      target: { value: 'Faturamento autorizado pela representada via unidade parceira.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Autorizar Exceção e Liberar Vínculo/i }));

    await waitFor(() => {
      expect(mockAutorizarExcecao).toHaveBeenCalledWith(
        10,
        expect.objectContaining({
          justificativa: 'Faturamento autorizado pela representada via unidade parceira.',
        }),
      );
    });
  });
});
