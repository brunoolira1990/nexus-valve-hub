import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import Expedicao from './Expedicao';
import { expedicaoService } from '@/services/api/expedicao';
import type { ExpedicaoItem } from '@/types/expedicao';

vi.mock('@/services/api/expedicao', () => ({
  expedicaoService: {
    listPaginated: vi.fn(),
    alterarStatus: vi.fn(),
    cancelar: vi.fn(),
    delete: vi.fn(),
    etiquetasPdf: vi.fn(),
  },
}));

const expRascunho: ExpedicaoItem = {
  id: 41,
  codigo: 'EXP-20261207-0001',
  tipo_operacao: 'ESTOQUE_PROPRIO',
  tipo_operacao_label: 'Estoque próprio',
  status: 'RASCUNHO',
  status_label: 'Rascunho',
  transicoes_permitidas: ['AGUARDANDO_SEPARACAO', 'MOTORISTA_ENVIADO', 'EM_TRANSITO', 'OCORRENCIA', 'CANCELADO'],
  cliente: 10,
  cliente_nome: 'Refinaria Sul S/A',
  fornecedor: null,
  fornecedor_nome: '',
  transportadora: null,
  transportadora_nome: '',
  motorista_nome: 'João',
  motorista_documento: '',
  telefone_motorista: '',
  placa_veiculo: 'ABC1D23',
  volumes: 2,
  peso_bruto: '100.000',
  peso_liquido: '95.000',
  data_prevista_retirada: '2026-12-08',
  data_prevista_entrega: '2026-12-10',
  data_hora_retirada_real: null,
  data_hora_entrega_real: null,
  observacoes: '',
  ocorrencia_descricao: '',
  pedido_venda: 1,
  pedido_venda_numero: 'PV-20261207-0001',
  pedido_cliente_numero: 'OC-99001',
  pedido_compra: null,
  pedido_compra_numero: '',
  faturamento: null,
  faturamento_numero: '',
  nfe_saida: null,
  nfe_saida_numero: '',
  alocacao_atendimento: null,
  nfe_entrada: null,
  nfe_entrada_numero: '1234',
  cte_entrada: null,
  cte_entrada_numero: '998',
  criado_em: '2026-12-07T10:00:00Z',
  atualizado_em: '2026-12-07T10:00:00Z',
  em_atraso: true,
};

const expEntregue: ExpedicaoItem = {
  ...expRascunho,
  id: 42,
  codigo: 'EXP-20261207-0002',
  status: 'ENTREGUE_CLIENTE',
  status_label: 'Entregue cliente',
  transicoes_permitidas: [],
  pedido_cliente_numero: '',
  em_atraso: false,
};

function LocationProbe() {
  const loc = useLocation();
  return <div data-testid="location-probe">{`${loc.pathname}${loc.search}`}</div>;
}

function renderPage(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/expedicao" element={<Expedicao />} />
        <Route path="/expedicao/nova" element={<LocationProbe />} />
        <Route path="/expedicao/:id" element={<LocationProbe />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('Expedicao page (Fase 1B.1 + 1B.2)', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(expedicaoService.listPaginated).mockResolvedValue({
      count: 2,
      page: 1,
      page_size: 20,
      total_pages: 1,
      next: null,
      previous: null,
      results: [expRascunho, expEntregue],
      resumo: {
        total: 2,
        aguardando_separacao: 0,
        aguardando_retirada_fornecedor: 0,
        motorista_enviado: 0,
        em_transito: 0,
        entregue_cliente: 1,
        ocorrencia: 0,
        cancelado: 0,
        atrasadas: 1,
      },
    });
    vi.mocked(expedicaoService.alterarStatus).mockResolvedValue({
      ...expRascunho,
      status: 'AGUARDANDO_SEPARACAO',
    });
  });

  afterEach(cleanup);

  it('aplica deep link ?status=OCORRENCIA e ?pedido_venda_id=1 na chamada da API e no filtro de tela', async () => {
    renderPage('/expedicao?status=OCORRENCIA&pedido_venda_id=1');

    await waitFor(() => {
      expect(expedicaoService.listPaginated).toHaveBeenCalledWith(
        expect.objectContaining({ status: 'OCORRENCIA', pedido_venda_id: '1' }),
      );
    });
    expect(screen.getByLabelText('Filtrar por status')).toHaveValue('OCORRENCIA');
  });

  it('redireciona deep link legado ?expedicao=42 para pagina dedicada /expedicao/42', async () => {
    renderPage('/expedicao?expedicao=42');

    expect(await screen.findByTestId('location-probe')).toHaveTextContent('/expedicao/42');
  });

  it('navega para /expedicao/nova ao clicar em Nova expedicao e exibe OC somente leitura', async () => {
    renderPage('/expedicao?pedido_venda_id=1');

    expect(await screen.findByText('EXP-20261207-0001')).toBeInTheDocument();
    expect(screen.getByText('OC: OC-99001')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Nova expedição/i }));
    expect(await screen.findByTestId('location-probe')).toHaveTextContent('/expedicao/nova?pedido_venda_id=1');
  });

  it('oculta acoes de status/cancelamento em status terminal e limita transicoes no modal', async () => {
    renderPage('/expedicao');

    expect(await screen.findByText('EXP-20261207-0001')).toBeInTheDocument();
    expect(screen.getByText('EXP-20261207-0002')).toBeInTheDocument();
    expect(screen.getAllByText(/NF-e Ent\. 1234 · CT-e 998/).length).toBeGreaterThanOrEqual(1);

    // Expedição entregue (terminal) não exibe botões Alterar status nem Cancelar
    expect(screen.queryByLabelText('Alterar status da expedição EXP-20261207-0002')).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Cancelar expedição EXP-20261207-0002')).not.toBeInTheDocument();

    // Expedição em rascunho abre modal somente com transições permitidas (sem ENTREGUE_CLIENTE)
    fireEvent.click(screen.getByLabelText('Alterar status da expedição EXP-20261207-0001'));
    const select = (await screen.findByLabelText('Novo status da expedição')) as HTMLSelectElement;
    const opcoes = Array.from(select.options).map((o) => o.value);
    expect(opcoes).toEqual(['AGUARDANDO_SEPARACAO', 'MOTORISTA_ENVIADO', 'EM_TRANSITO', 'OCORRENCIA', 'CANCELADO']);
    expect(opcoes).not.toContain('ENTREGUE_CLIENTE');

    fireEvent.click(screen.getByRole('button', { name: 'Confirmar' }));
    await waitFor(() => {
      expect(expedicaoService.alterarStatus).toHaveBeenCalledWith(41, {
        status: 'AGUARDANDO_SEPARACAO',
        ocorrencia_descricao: undefined,
      });
    });
  });

  it('aplica filtros operacionais de motorista, periodo e atraso e exibe badge Em atraso (Fase 1B.5)', async () => {
    renderPage('/expedicao?motorista=Jo%C3%A3o&prev_entrega_de=2026-12-01&prev_entrega_ate=2026-12-31&atrasadas=1');

    await waitFor(() => {
      expect(expedicaoService.listPaginated).toHaveBeenCalledWith(
        expect.objectContaining({
          motorista: 'João',
          prev_entrega_de: '2026-12-01',
          prev_entrega_ate: '2026-12-31',
          atrasadas: '1',
        }),
      );
    });

    expect(screen.getByLabelText('Filtrar por motorista ou transportadora')).toHaveValue('João');
    expect(screen.getByLabelText('Previsão de entrega a partir de')).toHaveValue('2026-12-01');
    expect(screen.getByLabelText('Previsão de entrega até')).toHaveValue('2026-12-31');
    expect(screen.getByLabelText('Filtrar somente expedições em atraso')).toBeChecked();
    expect(await screen.findByText('Em atraso')).toBeInTheDocument();
  });
});
