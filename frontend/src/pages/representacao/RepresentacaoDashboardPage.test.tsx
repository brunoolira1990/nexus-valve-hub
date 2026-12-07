import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import RepresentacaoDashboardPage from './RepresentacaoDashboardPage';
import { relatoriosRepresentacaoService } from '@/services/api/representacao';

vi.mock('@/services/api/representacao', () => ({
  relatoriosRepresentacaoService: {
    dashboard: vi.fn(),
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

describe('RepresentacaoDashboardPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(relatoriosRepresentacaoService.dashboard).mockResolvedValue({
      gerado_em: '2026-09-01T12:00:00Z',
      filtros_aplicados: {},
      kpis: {
        pedidos: { quantidade: 4, pendentes_faturamento: 1, valor_estimado: '45000.00' },
        faturamento_terceiros: {
          quantidade_documentos: 3,
          valor_produtos: '30000.00',
          valor_total_nf: '32000.00',
          pendentes_excecao: 1,
          nao_vinculados: 0,
        },
        eventos_3_dominios: {
          fiscais: { total: 1, cancelamentos_sefaz: 0, devolucoes_fiscais: 1 },
          comerciais: { total: 2, pendentes_aprovacao: 1, impacto_aprovado: '-120.00' },
          financeiros_operacao: { total: 3, inadimplencias: 0, valor_liquidado: '20000.00' },
        },
        comissoes: {
          total_liquido: '2880.00',
          apurado_disponivel: '400.00',
          aguardando_revisao: '0.00',
          fechado: '2480.00',
          fechamentos_fechados: 2,
          fechamentos_contestados: 0,
        },
        nfse_tributos: {
          quantidade_ativas: 2,
          autorizadas: 2,
          pendentes_emissao: 0,
          valor_servicos: '2480.00',
          valor_iss: '124.00',
          total_retencoes: '37.20',
          valor_ibs_estimado: '0.00',
          valor_cbs_estimado: '0.00',
          valor_liquido_nfse: '2442.80',
        },
        recebimentos_comissao: {
          quantidade_ativas: 2,
          quantidade_sincronizadas_erp: 1,
          total_bruto: '2480.00',
          total_retencoes: '37.20',
          total_liquido: '2442.80',
          total_recebido: '1500.00',
          total_aberto: '942.80',
          total_vencido: '0.00',
          quantidade_vencidas: 0,
        },
        contratos: {
          representadas_ativas: 2,
          contratos_vigentes: 2,
          versoes_proximas_vencimento: 1,
          janela_dias_vencimento: 30,
        },
      },
      por_representada: [
        {
          representada_id: 10,
          representada_nome: 'Valvulas Beta Representada LTDA',
          faturamento_nf: '32000.00',
          comissao_liquida: '2880.00',
          recebido: '1500.00',
          em_aberto: '942.80',
          vencido: '0.00',
        },
      ],
      alertas_operacionais: [
        {
          codigo: 'EVENTO_COMERCIAL_PENDENTE',
          severidade: 'warning',
          quantidade: 1,
          mensagem: '1 evento(s) comercial(is) aguardando aprovação.',
          rota: '/representacao/eventos',
        },
      ],
    });
  });

  it('exibe KPIs consolidados, os 3 domínios de eventos separados, alertas e tabela por representada', async () => {
    render(
      <MemoryRouter>
        <RepresentacaoDashboardPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Valvulas Beta Representada LTDA')).toBeTruthy();
    });
    expect(screen.getByText(/Domínio 1 — Eventos Fiscais/i)).toBeTruthy();
    expect(screen.getByText(/Domínio 2 — Eventos Comerciais/i)).toBeTruthy();
    expect(screen.getByText(/Domínio 3 — Eventos Financeiros/i)).toBeTruthy();
    expect(screen.getByText(/1 evento\(s\) comercial\(is\) aguardando aprovação/i)).toBeTruthy();
  });
});
