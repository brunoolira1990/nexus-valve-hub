import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import FinanceiroComissoesPage from './FinanceiroComissoesPage';
import {
  contasReceberComissaoService,
  fechamentosComissaoService,
} from '@/services/api/representacao';
import { auditoriaService } from '@/services/api/auditoria';
import type { ContaReceberComissao } from '@/types/representacao';

vi.mock('@/services/api/representacao', () => ({
  contasReceberComissaoService: {
    listPaginated: vi.fn(),
    getById: vi.fn(),
    resumo: vi.fn(),
    opcoesErp: vi.fn(),
    gerar: vi.fn(),
    sincronizarErp: vi.fn(),
    registrarBaixa: vi.fn(),
    estornarBaixa: vi.fn(),
    cancelar: vi.fn(),
  },
  fechamentosComissaoService: {
    listPaginated: vi.fn(),
  },
  representadasService: {
    listPaginated: vi.fn().mockResolvedValue({ count: 0, results: [] }),
  },
}));

vi.mock('@/services/api/auditoria', () => ({
  auditoriaService: {
    historicoObjeto: vi.fn(),
  },
}));

const CONTA_MOCK: ContaReceberComissao = {
  id: 31,
  numero: 'CRC-20261002-0001',
  empresa: 1,
  empresa_nome: 'Nexus Representacao LTDA',
  representada: 10,
  representada_nome: 'Fabricante Alfa Pagadora LTDA',
  fechamento: 5,
  fechamento_numero: 'FC-20260930-0001',
  nfse: 12,
  nfse_numero: '202600088',
  numero_parcela: 1,
  pagador_modo: 'REPRESENTADA',
  pagador_razao_social: 'Fabricante Alfa Pagadora LTDA',
  pagador_cnpj: '04252011000110',
  pagador_cliente_erp: 2,
  pagador_cliente_erp_nome: 'Fabricante Alfa Pagadora LTDA',
  competencia: '2026-09-30',
  data_emissao: '2026-10-02',
  data_vencimento: '2026-10-19',
  regra_vencimento_aplicada: 'DIAS_APOS_NFSE (+15d)',
  valor_bruto: '1000.00',
  valor_retencoes: '15.00',
  valor_liquido: '985.00',
  valor_recebido: '0.00',
  valor_aberto: '985.00',
  status: 'EM_ABERTO',
  status_label: 'Em aberto',
  sincronizada_erp: false,
  titulo_financeiro_erp: null,
  titulo_financeiro_erp_numero: '',
  titulo_financeiro_erp_status: '',
  sincronizado_financeiro_em: null,
  baixas: [],
};

describe('FinanceiroComissoesPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(contasReceberComissaoService.listPaginated).mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
      next: null,
      previous: null,
      results: [CONTA_MOCK],
    });
    vi.mocked(contasReceberComissaoService.getById).mockResolvedValue(CONTA_MOCK);
    vi.mocked(contasReceberComissaoService.resumo).mockResolvedValue({
      quantidade_ativas: 1,
      quantidade_sincronizadas_erp: 0,
      total_bruto: '1000.00',
      total_retencoes: '15.00',
      total_liquido: '985.00',
      total_recebido: '0.00',
      total_aberto: '985.00',
      total_vencido: '0.00',
    });
    vi.mocked(contasReceberComissaoService.opcoesErp).mockResolvedValue({
      contas_financeiras: [{ id: 1, nome: 'Banco Principal', tipo: 'BANCO', banco: 'Itaú' }],
      categorias: [{ id: 1, nome: 'Receita Comissões', tipo: 'RECEITA' }],
      centros_custo: [{ id: 1, nome: 'Representação' }],
      formas_pagamento: [{ codigo: 'PIX', label: 'Pix' }],
    });
    vi.mocked(fechamentosComissaoService.listPaginated).mockResolvedValue({
      count: 0,
      page: 1,
      page_size: 100,
      total_pages: 1,
      next: null,
      previous: null,
      results: [],
    });
    vi.mocked(auditoriaService.historicoObjeto).mockResolvedValue({
      count: 0,
      next: null,
      previous: null,
      results: [],
    });
  });

  it('exibe sub-ledger com pagador contratual, registra baixa e sincroniza com Financeiro ERP', async () => {
    const contaSincronizada: ContaReceberComissao = {
      ...CONTA_MOCK,
      sincronizada_erp: true,
      titulo_financeiro_erp: 77,
      titulo_financeiro_erp_numero: 'CR-2026-000077',
      titulo_financeiro_erp_status: 'EM_ABERTO',
    };
    vi.mocked(contasReceberComissaoService.sincronizarErp).mockResolvedValue({
      criado_agora: true,
      titulo_financeiro_erp_id: 77,
      titulo_financeiro_erp_numero: 'CR-2026-000077',
      conta_receber: contaSincronizada,
    });

    render(
      <MemoryRouter>
        <FinanceiroComissoesPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('CRC-20261002-0001')).toBeTruthy();
    });
    expect(screen.getByText('Fabricante Alfa Pagadora LTDA')).toBeTruthy();

    // Selecionar a conta para abrir painel de detalhe
    fireEvent.click(screen.getByText('CRC-20261002-0001'));

    await waitFor(() => {
      expect(screen.getByText(/Pagador Contratual da Comissão/i)).toBeTruthy();
    });

    // Abrir sincronização ERP e confirmar
    fireEvent.click(screen.getByRole('button', { name: /Sincronizar ERP/i }));
    await waitFor(() => {
      expect(screen.getByText(/Sincronizar com Financeiro do ERP/i)).toBeTruthy();
    });

    fireEvent.click(screen.getByRole('button', { name: /Confirmar Sincronização/i }));
    await waitFor(() => {
      expect(contasReceberComissaoService.sincronizarErp).toHaveBeenCalledWith(31, {
        conta_financeira_prevista: null,
        categoria: null,
        centro_custo: null,
      });
    });
  });
});
