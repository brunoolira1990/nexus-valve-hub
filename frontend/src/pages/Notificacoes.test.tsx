import { describe, it, expect, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import Notificacoes from './Notificacoes';
import { notificacoesService } from '@/services/api/notificacoes';

vi.mock('@/services/api/notificacoes', () => ({
  notificacoesService: {
    listPaginated: vi.fn(),
    resumo: vi.fn(),
    marcarLida: vi.fn(),
    marcarTodasLidas: vi.fn(),
    limparAntigas: vi.fn(),
    arquivar: vi.fn(),
    countNaoLidas: vi.fn(),
  },
}));

const item = {
  id: 1,
  modulo: 'FISCAL',
  modulo_label: 'Fiscal',
  tipo: 'DOCUMENTO_FISCAL',
  tipo_label: 'Documento fiscal',
  prioridade: 'CRITICA',
  prioridade_label: 'Crítica',
  empresa: 2,
  empresa_nome: 'Nexus Teste',
  titulo: 'NF-e aguardando análise',
  mensagem: 'Documento pendente na Central DF-e.',
  url_destino: '/central-dfe',
  objeto_tipo: 'fiscal.nfe',
  objeto_id: null,
  lida: false,
  arquivada: false,
  criado_em: '2026-12-25T10:00:00Z',
  lida_em: null,
  arquivada_em: null,
};

describe('Notificacoes (item 8 Onda 2)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(notificacoesService.listPaginated).mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
      next: null,
      previous: null,
      results: [item],
    });
    vi.mocked(notificacoesService.resumo).mockResolvedValue({
      total: 5,
      nao_lidas: 3,
      alta_prioridade: 1,
      hoje: 2,
      por_modulo: [{ valor: 'FISCAL', rotulo: 'Fiscal', total: 5, nao_lidas: 3 }],
      por_tipo: [{ valor: 'DOCUMENTO_FISCAL', rotulo: 'Documento fiscal', total: 5, nao_lidas: 3 }],
      por_empresa: [
        { empresa_id: 2, empresa_nome: 'Nexus Teste', total: 4, nao_lidas: 3 },
        { empresa_id: null, empresa_nome: 'Sem empresa vinculada', total: 1, nao_lidas: 0 },
      ],
    });
    vi.mocked(notificacoesService.limparAntigas).mockResolvedValue({ arquivadas: 2, dias: 30 });
    vi.mocked(notificacoesService.marcarTodasLidas).mockResolvedValue({ atualizadas: 3, count: 0 });
  });

  it('exibe KPIs, agrupamento por tipo/empresa e subtítulo do negócio', async () => {
    render(
      <MemoryRouter>
        <Notificacoes />
      </MemoryRouter>,
    );
    await waitFor(() => expect(screen.getByText('NF-e aguardando análise')).toBeTruthy());
    expect(screen.getByText(/comece pelas não lidas de alta prioridade/i)).toBeTruthy();
    expect(screen.queryByText(/sem painel deslizando/i)).toBeNull();
    expect(screen.getAllByText('Não lidas').length).toBeGreaterThan(0); // KPI + opção do filtro
    expect(screen.getByText('Alta prioridade')).toBeTruthy();
    expect(screen.getByText('Hoje')).toBeTruthy();
    // chips de agrupamento/filtro por tipo e empresa
    expect(screen.getByRole('group', { name: 'Filtrar por tipo' })).toBeTruthy();
    expect(screen.getByRole('group', { name: 'Filtrar por empresa' })).toBeTruthy();
    expect(screen.getByText(/Sem empresa vinculada/)).toBeTruthy();
    // cabeçalho de grupo por tipo na lista
    expect(screen.getByText(/Documento fiscal · 1/)).toBeTruthy();
  });

  it('limpar antigas pede confirmação em dois passos e arquiva lidas +30 dias', async () => {
    render(
      <MemoryRouter>
        <Notificacoes />
      </MemoryRouter>,
    );
    await waitFor(() => expect(screen.getByText('NF-e aguardando análise')).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: /Limpar antigas/i }));
    expect(notificacoesService.limparAntigas).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: /Confirmar: arquivar lidas/i }));
    await waitFor(() => expect(notificacoesService.limparAntigas).toHaveBeenCalledWith(30));
    await waitFor(() =>
      expect(screen.getByText(/2 notificação\(ões\) lida\(s\) com mais de 30 dias/i)).toBeTruthy(),
    );
  });

  it('marcar todas como lidas chama o serviço', async () => {
    render(
      <MemoryRouter>
      <Notificacoes />
      </MemoryRouter>,
    );
    await waitFor(() => expect(screen.getByText('NF-e aguardando análise')).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: /Marcar todas como lidas/i }));
    await waitFor(() => expect(notificacoesService.marcarTodasLidas).toHaveBeenCalled());
  });
});
