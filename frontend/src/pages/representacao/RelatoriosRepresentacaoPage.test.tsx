import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import RelatoriosRepresentacaoPage from './RelatoriosRepresentacaoPage';
import {
  contratosRepresentacaoService,
  relatoriosRepresentacaoService,
} from '@/services/api/representacao';

vi.mock('@/services/api/representacao', () => ({
  relatoriosRepresentacaoService: {
    catalogo: vi.fn(),
    relatorioJson: vi.fn(),
    downloadPdf: vi.fn(),
    downloadXlsx: vi.fn(),
  },
  contratosRepresentacaoService: {
    listPaginated: vi.fn(),
  },
  representadasService: {
    listPaginated: vi.fn().mockResolvedValue({
      count: 0,
      page: 1,
      page_size: 20,
      total_pages: 1,
      next: null,
      previous: null,
      results: [],
    }),
  },
}));

vi.mock('@/services/api/clientes', () => ({
  clientesService: {
    search: vi.fn().mockResolvedValue([]),
  },
}));

describe('RelatoriosRepresentacaoPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(relatoriosRepresentacaoService.catalogo).mockResolvedValue({
      relatorios: [
        {
          tipo: 'comissoes',
          titulo: 'Comissões por Representada, Contrato e Situação',
          descricao: 'Lançamentos de comissão e agrupamentos.',
        },
        {
          tipo: 'recebimentos',
          titulo: 'Recebimentos de Comissões e Inadimplência',
          descricao: 'Contas a receber do pagador contratual e ponte ERP.',
        },
      ],
    });
    vi.mocked(contratosRepresentacaoService.listPaginated).mockResolvedValue({
      count: 0,
      page: 1,
      page_size: 100,
      total_pages: 1,
      next: null,
      previous: null,
      results: [],
    });
    vi.mocked(relatoriosRepresentacaoService.relatorioJson).mockResolvedValue({
      tipo: 'comissoes',
      titulo: 'Relatório de Comissões de Representação',
      subtitulo: 'Apuração consolidada por representada, contrato, período e situação.',
      gerado_em: '2026-09-01T12:00:00Z',
      filtros_aplicados: {},
      resumo: {
        quantidade_lancamentos: 1,
        total_base_calculo: '10000.00',
        total_comissao_liquida: '800.00',
      },
      colunas: [
        { key: 'representada', label: 'Representada' },
        { key: 'valor_comissao', label: 'Comissão (R$)' },
      ],
      linhas: [{ representada: 'Valvulas Beta Representada LTDA', valor_comissao: '800.00' }],
      grupos: [{ representada: 'Valvulas Beta Representada LTDA', situacao: 'Fechado', total_comissao: '800.00' }],
    });
    vi.mocked(relatoriosRepresentacaoService.downloadPdf).mockResolvedValue(
      new Blob(['%PDF-1.4'], { type: 'application/pdf' }),
    );
    vi.stubGlobal('URL', {
      ...URL,
      createObjectURL: vi.fn(() => 'blob:mock'),
      revokeObjectURL: vi.fn(),
    });
  });

  it('carrega relatório em JSON, troca tipo e exporta PDF', async () => {
    render(
      <MemoryRouter>
        <RelatoriosRepresentacaoPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Relatório de Comissões de Representação')).toBeTruthy();
    });
    expect(screen.getAllByText('Valvulas Beta Representada LTDA').length).toBeGreaterThanOrEqual(1);

    fireEvent.click(screen.getByRole('button', { name: /Exportar PDF/i }));
    await waitFor(() => {
      expect(relatoriosRepresentacaoService.downloadPdf).toHaveBeenCalledWith(
        'comissoes',
        expect.any(Object),
      );
    });

    fireEvent.click(screen.getByText('Recebimentos de Comissões e Inadimplência'));
    await waitFor(() => {
      expect(relatoriosRepresentacaoService.relatorioJson).toHaveBeenCalledWith(
        'recebimentos',
        expect.any(Object),
      );
    });
  });
});
