import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import EstoqueAvancadoPage from './EstoqueAvancadoPage';
import ReservasEstoquePage from './ReservasEstoquePage';
import InventarioEstoquePage from './InventarioEstoquePage';
import { estoqueAvancadoService } from '@/services/api/estoqueAvancado';

vi.mock('@/services/api/estoqueAvancado', () => ({
  estoqueAvancadoService: {
    painel: vi.fn(),
    listDepositos: vi.fn(),
    createDeposito: vi.fn(),
    listLocalizacoes: vi.fn(),
    createLocalizacao: vi.fn(),
    listParametros: vi.fn(),
    createParametro: vi.fn(),
    updateParametro: vi.fn(),
    listReservas: vi.fn(),
    resumoReservas: vi.fn(),
    createReserva: vi.fn(),
    cancelarReserva: vi.fn(),
    consumirReserva: vi.fn(),
    listInventarios: vi.fn(),
    resumoInventarios: vi.fn(),
    createInventario: vi.fn(),
    gerarItensInventario: vi.fn(),
    listItensInventario: vi.fn(),
    contarItemInventario: vi.fn(),
    concluirInventario: vi.fn(),
    aplicarAjustesInventario: vi.fn(),
    listMovimentacoes: vi.fn(),
    createMovimentacao: vi.fn(),
  },
}));

vi.mock('@/services/api/produtos', () => ({
  produtosService: { search: vi.fn().mockResolvedValue([]) },
}));

const produtoAlerta = {
  produto_id: 7, codigo: 'M7-001', descricao: 'Valvula esfera M7', unidade: 'UN',
  saldo_fisico: '8.000', reservado: '0.000', comprometido_atendimento: '0.000',
  disponivel: '8.000', estoque_minimo: '5.000', estoque_maximo: '40.000',
  ponto_pedido: '10.000', lead_time_dias: 7, valor_custo: '800.00', classe_abc: 'A',
  participacao_pct: '61.54', participacao_acumulada_pct: '61.54', corridas: 1,
  ultimo_recebimento: '2025-11-25', saidas_90_dias: '4.000', giro_anual: '2.00',
  cobertura_dias: 180, situacao: 'reposicao' as const, sugestao_compra: '36.000',
  deposito_padrao: 'MAT — Matriz', localizacao_padrao: 'R1-P2',
};

const painel = {
  empresa_id: 1, gerado_em: '2026-12-24T03:45:00-03:00',
  kpis: {
    valor_estoque_custo: '1300.00', valor_estoque_venda: '2600.00',
    produtos_com_saldo: 2, linhas_saldo_corrida: 2, abaixo_ponto_pedido: 1,
    acima_maximo: 0, saldo_negativo: 0, sem_giro_365_dias: 1, reservas_ativas: 1,
    valor_reservado_custo: '300.00', inventarios_abertos: 1,
    divergencias_pendentes: 1, idade_media_ponderada_dias: 400, produtos_classe_a: 1,
  },
  curva_abc_resumo: [
    { classe: 'A', produtos: 1, valor_custo: '800.00', participacao_pct: '61.54' },
    { classe: 'B', produtos: 0, valor_custo: '0.00', participacao_pct: '0.00' },
    { classe: 'C', produtos: 1, valor_custo: '500.00', participacao_pct: '38.46' },
  ],
  idade_estoque: [
    { faixa: 'acima_365', rotulo: 'Acima de 365 dias', valor_custo: '1300.00', produtos: 2 },
  ],
  saldos_por_deposito: [
    {
      deposito_id: 1, deposito: 'MAT — Matriz', empresa_id: 1, empresa: 'Nexus M7',
      linhas_saldo: 1, produtos: 1, localizacoes: ['R1-P2'], valor_custo: '800.00',
    },
  ],
  alertas_reposicao: [produtoAlerta],
  curva_abc: [produtoAlerta],
  sem_giro: [],
};

const reserva = {
  id: 3, empresa: 1, produto: 7, produto_codigo: 'M7-001',
  produto_descricao: 'Valvula esfera M7', corrida: 9, corrida_numero: 'COR-M7-1',
  deposito: 1, deposito_nome: 'MAT — Matriz', pedido_venda: 5,
  pedido_venda_numero: 'PED-M7-001', item_pedido_venda: 11, cliente: 2,
  cliente_nome: 'Cliente M7', quantidade: '3.000', status: 'ATIVA' as const,
  status_label: 'Ativa', validade: '2026-12-31', observacao: '',
  criado_por_nome: 'Bruno', criado_em: '2026-12-24T03:45:00-03:00', encerrado_em: null,
};

const inventario = {
  id: 4, empresa: 1, deposito: 1, deposito_nome: 'MAT — Matriz',
  titulo: 'Rotativo valvulas M7', status: 'EM_CONTAGEM' as const,
  status_label: 'Em contagem', data_contagem: '2026-12-24', responsavel: 'Almoxarifado',
  observacao: '', itens_total: 1, itens_contados: 1, divergencias: 1,
  ajustes_aplicados_em: null, criado_por_nome: 'Bruno',
  criado_em: '2026-12-24T03:45:00-03:00', concluido_em: null,
};

const itemInventario = {
  id: 21, inventario: 4, produto: 7, produto_codigo: 'M7-001',
  produto_descricao: 'Valvula esfera M7', corrida: 9, corrida_numero: 'COR-M7-1',
  localizacao: 2, localizacao_codigo: 'R1-P2', saldo_sistema: '8.000',
  quantidade_contada: '6.000', divergencia: '-2.000', observacao: '',
  contado_em: '2026-12-24T04:00:00-03:00', contado_por_nome: 'Bruno',
};

describe('Estoque avancado (Onda 2, M7)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(estoqueAvancadoService.painel).mockResolvedValue(painel);
    vi.mocked(estoqueAvancadoService.listDepositos).mockResolvedValue([
      {
        id: 1, empresa: 1, empresa_nome: 'Nexus M7', codigo: 'MAT', nome: 'Matriz',
        endereco: '', ativo: true, localizacoes_count: 1,
      },
    ]);
    vi.mocked(estoqueAvancadoService.listLocalizacoes).mockResolvedValue([
      {
        id: 2, deposito: 1, deposito_codigo: 'MAT', deposito_nome: 'Matriz',
        empresa: 1, codigo: 'R1-P2', descricao: '', ativo: true,
      },
    ]);
    vi.mocked(estoqueAvancadoService.listParametros).mockResolvedValue([]);
    vi.mocked(estoqueAvancadoService.listMovimentacoes).mockResolvedValue([]);
    vi.mocked(estoqueAvancadoService.listReservas).mockResolvedValue([reserva]);
    vi.mocked(estoqueAvancadoService.resumoReservas).mockResolvedValue({
      ativas: 1, consumidas: 0, canceladas: 0, expiradas: 0, total: 1,
    });
    vi.mocked(estoqueAvancadoService.listInventarios).mockResolvedValue([inventario]);
    vi.mocked(estoqueAvancadoService.resumoInventarios).mockResolvedValue({
      abertos: 0, em_contagem: 1, concluidos: 0, cancelados: 0, total: 1,
    });
    vi.mocked(estoqueAvancadoService.listItensInventario).mockResolvedValue([itemInventario]);
  });

  it('painel mostra KPIs, alerta de reposicao, ABC e deposito', async () => {
    render(
      <MemoryRouter>
        <EstoqueAvancadoPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Valor em estoque (custo)')).toBeTruthy();
    expect(screen.getByText('Abaixo do ponto de pedido')).toBeTruthy();
    expect(screen.getAllByText(/Valvula esfera M7/).length).toBeGreaterThan(0);
    expect(screen.getByText(/36,000 UN/)).toBeTruthy();
    expect(screen.getByText(/Classe A:/)).toBeTruthy();
    expect(screen.getAllByText(/MAT — Matriz/).length).toBeGreaterThan(0);
    expect(screen.getByText('Repor')).toBeTruthy();
  });

  it('reservas lista pedido/cliente e consome reserva ativa', async () => {
    vi.mocked(estoqueAvancadoService.consumirReserva).mockResolvedValue({
      ...reserva, status: 'CONSUMIDA', status_label: 'Consumida',
    });
    render(
      <MemoryRouter>
        <ReservasEstoquePage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Cliente M7')).toBeTruthy();
    expect(screen.getByText(/Pedido PED-M7-001/)).toBeTruthy();
    fireEvent.click(screen.getByText('Consumir'));
    await waitFor(() =>
      expect(estoqueAvancadoService.consumirReserva).toHaveBeenCalledWith(3),
    );
  });

  it('inventario abre contagem e mostra divergencia', async () => {
    render(
      <MemoryRouter>
        <InventarioEstoquePage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Rotativo valvulas M7')).toBeTruthy();
    fireEvent.click(screen.getByText('Contar'));
    expect(await screen.findByText(/Contagem — Rotativo valvulas M7/)).toBeTruthy();
    expect(screen.getByText('-2,000')).toBeTruthy();
    expect(screen.getByLabelText('Quantidade contada de M7-001')).toBeTruthy();
  });
});
