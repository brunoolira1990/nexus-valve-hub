import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import NfseComissoesPage from './NfseComissoesPage';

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

const mockNfse = {
  id: 33,
  empresa: 1,
  empresa_nome: 'Nexus LTDA',
  representada: 2,
  representada_nome: 'Fabricante Contratante LTDA',
  fechamento: 7,
  fechamento_numero: 'FC-20260831-0001',
  parametro_tributario: 1,
  nfse_substituida: null,
  provedor_utilizado: 'MANUAL_EXTERNO',
  ambiente: 'HOMOLOGACAO',
  numero_rps: '',
  serie_rps: '',
  numero_nfse: '',
  codigo_verificacao: '',
  chave_nfse_nacional: '',
  competencia: '2026-08-31',
  data_emissao_rps: null,
  data_emissao_nfse: null,
  tomador_modo: 'REPRESENTADA',
  tomador_razao_social: 'Fabricante Contratante LTDA',
  tomador_cnpj: '04252011000110',
  discriminacao_servicos: 'Serviços de representação comercial fechamento FC-20260831-0001.',
  valor_servicos: '1000.00',
  aliquota_iss: '2.0000',
  valor_iss: '20.00',
  iss_retido: false,
  total_retencoes: '15.00',
  valor_ibs_estimado: '1.00',
  valor_cbs_estimado: '9.00',
  valor_liquido_nfse: '985.00',
  status: 'RASCUNHO',
  status_label: 'Rascunho',
  eh_editavel: true,
  possui_xml_rps: false,
  possui_xml_autorizado: false,
  eventos: [],
};

const { mockList, mockGetById, mockGerarRps, mockRegistrarExterna, mockResumo } =
  vi.hoisted(() => ({
    mockList: vi.fn(),
    mockGetById: vi.fn(),
    mockGerarRps: vi.fn(),
    mockRegistrarExterna: vi.fn(),
    mockResumo: vi.fn(),
  }));

vi.mock('@/services/api/representacao', () => ({
  fechamentosComissaoService: {
    listPaginated: vi.fn().mockResolvedValue({ count: 0, results: [] }),
  },
  nfseComissaoService: {
    resumo: mockResumo,
    listPaginated: mockList,
    getById: mockGetById,
    preparar: vi.fn(),
    editarRascunho: vi.fn(),
    gerarRps: mockGerarRps,
    registrarExterna: mockRegistrarExterna,
    cancelar: vi.fn(),
    substituir: vi.fn(),
    downloadXml: vi.fn(),
  },
}));

describe('NfseComissoesPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockList.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [mockNfse],
    });
    mockGetById.mockResolvedValue(mockNfse);
    mockResumo.mockResolvedValue({
      competencia: '2026-08',
      totais: {
        total: 1,
        valor_servicos: '1000.00',
        base_calculo_iss: '1000.00',
        valor_iss: '20.00',
        total_retencoes: '15.00',
        valor_liquido_nfse: '985.00',
      },
      por_status: { RASCUNHO: 1 },
      pendentes_emissao: 1,
      autorizadas: 0,
      canceladas: 0,
      por_empresa_competencia: [
        {
          competencia: '2026-08',
          empresa: 1,
          empresa_nome: 'Nexus LTDA',
          total: 1,
          valor_servicos: '1000.00',
          base_calculo_iss: '1000.00',
          valor_iss: '20.00',
          total_retencoes: '15.00',
          valor_liquido_nfse: '985.00',
        },
      ],
    });
    mockGerarRps.mockResolvedValue({
      ...mockNfse,
      numero_rps: '10',
      status: 'AGUARDANDO_EMISSAO_EXTERNA',
      status_label: 'Aguardando emissão externa',
      possui_xml_rps: true,
    });
    mockRegistrarExterna.mockResolvedValue({
      ...mockNfse,
      numero_rps: '10',
      numero_nfse: '202600088',
      status: 'AUTORIZADA',
      status_label: 'Autorizada',
      eh_editavel: false,
    });
  });

  it('exibe tomador contratual, gera RPS/DPS e registra NFS-e emitida externamente', async () => {
    render(
      <MemoryRouter>
        <NfseComissoesPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText('Fabricante Contratante LTDA')).toBeInTheDocument();
    // Resumo por competência/empresa (Módulo 6)
    expect(await screen.findByText('Resumo por Competência e Empresa')).toBeInTheDocument();
    expect((await screen.findAllByText(/Nexus LTDA/)).length).toBeGreaterThan(0);
    expect(mockResumo).toHaveBeenCalled();
    expect(screen.getByText(/04252011000110 \(REPRESENTADA\)/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Gerenciar/i }));
    expect(await screen.findByText(/Registrar NFS-e Emitida Externamente/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Gerar RPS\/DPS Estruturado/i }));
    await waitFor(() => {
      expect(mockGerarRps).toHaveBeenCalledWith(33);
    });

    fireEvent.change(screen.getByLabelText(/Número oficial NFS-e/i), {
      target: { value: '202600088' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Confirmar Registro da NFS-e Autorizada/i }));

    await waitFor(() => {
      expect(mockRegistrarExterna).toHaveBeenCalledWith(
        33,
        expect.objectContaining({ numero_nfse: '202600088' }),
      );
    });
  });
});
