import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import OrdensMontagemPage from './OrdensMontagemPage';
import OrdemMontagemDetalhePage from './OrdemMontagemDetalhePage';
import { ordemMontagemService } from '@/services/api/ordemMontagem';
import { estoqueAvancadoService } from '@/services/api/estoqueAvancado';

vi.mock('@/services/api/ordemMontagem', () => ({
  ordemMontagemService: {
    painel: vi.fn(),
    list: vi.fn(),
    get: vi.fn(),
    create: vi.fn(),
    criarDePedido: vi.fn(),
    analiseComponentes: vi.fn(),
    rastreabilidade: vi.fn(),
    reservar: vi.fn(),
    iniciar: vi.fn(),
    apontar: vi.fn(),
    concluir: vi.fn(),
    cancelar: vi.fn(),
  },
}));

vi.mock('@/services/api/estoqueAvancado', () => ({
  estoqueAvancadoService: { listDepositos: vi.fn() },
}));

vi.mock('@/services/api/produtos', () => ({
  produtosService: { search: vi.fn().mockResolvedValue([]) },
}));

const ordem = {
  id: 9,
  numero: 'OM-2026-0001',
  empresa: 1,
  empresa_nome: 'Nexus M9',
  produto_final: 1,
  produto_final_codigo: 'M9-CONJ',
  produto_final_descricao: 'Conjunto valvula flangeada M9',
  produto_final_preco_custo: '500.00',
  composicao: 1,
  composicao_nome: 'Montagem padrao M9',
  origem: 'PEDIDO_VENDA' as const,
  origem_label: 'Pedido de venda',
  pedido_venda: 5,
  pedido_venda_numero: 'PED-M9-001',
  item_pedido_venda: 11,
  cliente: 2,
  cliente_nome: 'Cliente M9',
  cliente_cnpj_mascarado: '12.***.***/****-34',
  deposito: null,
  deposito_nome: '',
  localizacao: null,
  localizacao_codigo: '',
  quantidade_planejada: '4.000',
  quantidade_produzida: '0.000',
  quantidade_restante: '4.000',
  percentual_produzido: '0.00',
  status: 'ABERTA' as const,
  status_label: 'Aberta',
  responsavel: 'Montador M9',
  data_prevista: '2026-12-31',
  atrasada: false,
  iniciada_em: null,
  concluida_em: null,
  cancelada_em: null,
  motivo_cancelamento: '',
  custo_componentes: '0.00',
  custo_mao_obra: '0.00',
  custo_outros: '0.00',
  custo_total: '0.00',
  custo_unitario_montado: '0.0000',
  custo_estimado_componentes: '1680.00',
  corrida_produto_montado: null,
  corrida_montado_numero: '',
  componentes_total: 3,
  componentes_reservados: 0,
  observacao: '',
  criado_por_nome: 'Bruno',
  criado_em: '2026-12-24T05:30:00-03:00',
  componentes: [
    {
      id: 21, ordem: 9, componente_produto: 2, componente_codigo: 'M9-VAL',
      componente_descricao: 'Valvula esfera M9', quantidade_por_unidade: '1.0000',
      perda_percentual: null, quantidade_necessaria: '4.000',
      quantidade_reservada: '0.000', quantidade_baixada: '0.000',
      quantidade_faltante_baixar: '4.000', custo_unitario_snapshot: '300.0000',
      custo_estimado: '1200.00', custo_baixado: '0.00', obrigatorio: true,
      reserva: null, reserva_status: '',
    },
  ],
  apontamentos: [],
};

const painel = {
  empresa_id: 1,
  gerado_em: '2026-12-24T05:30:00-03:00',
  kpis: {
    abertas: 1, em_montagem: 0, concluidas_mes: 2, canceladas: 0, atrasadas: 0,
    ordens_com_falta_componente: 0, valor_em_montagem: '1680.00',
    produzido_mes: '8.000', custo_montagem_mes: '3800.00',
    custo_unitario_medio_mes: '475.0000', tempo_medio_montagem_horas: '5.50',
  },
  por_status: [{ status: 'ABERTA' as const, status_label: 'Aberta', total: 1 }],
  top_produtos_montados: [],
  proximas_entregas: [
    {
      id: 9, numero: 'OM-2026-0001', produto_codigo: 'M9-CONJ',
      produto_descricao: 'Conjunto valvula flangeada M9',
      cliente_nome: 'Cliente M9', pedido_numero: 'PED-M9-001',
      status: 'ABERTA' as const, status_label: 'Aberta',
      quantidade_restante: '4.000', data_prevista: '2026-12-31', atrasada: false,
    },
  ],
};

describe('Ordens de Montagem (Onda 2, M9)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(ordemMontagemService.painel).mockResolvedValue(painel);
    vi.mocked(ordemMontagemService.list).mockResolvedValue([ordem]);
    vi.mocked(ordemMontagemService.get).mockResolvedValue(ordem);
    vi.mocked(ordemMontagemService.analiseComponentes).mockResolvedValue([
      {
        item_id: 21, componente_produto_id: 2, codigo: 'M9-VAL',
        descricao: 'Valvula esfera M9', quantidade_necessaria: '4.000',
        quantidade_baixada: '0.000', quantidade_reservada: '0.000',
        saldo_fisico: '13.000', reservado_outros: '0.000',
        comprometido_atendimento: '0.000', disponivel: '13.000',
        faltante: '0.000', atende: true,
      },
    ]);
    vi.mocked(ordemMontagemService.rastreabilidade).mockResolvedValue({
      ordem_id: 9,
      numero: 'OM-2026-0001',
      status: 'ABERTA',
      status_label: 'Aberta',
      produto_final: {
        id: 1, codigo: 'M9-CONJ', descricao: 'Conjunto valvula flangeada M9',
        corrida_montado: '',
      },
      pedido_venda: {
        id: 5, numero: 'PED-M9-001', cliente: 'Cliente M9', cliente_cnpj: '',
      },
      componentes: [],
      movimentacoes: [],
      nfes_pedido: [],
    });
    vi.mocked(estoqueAvancadoService.listDepositos).mockResolvedValue([]);
  });

  it('lista ordens com KPIs, proximas entregas e CNPJ mascarado', async () => {
    render(
      <MemoryRouter>
        <OrdensMontagemPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Ordens de Montagem')).toBeTruthy();
    expect(await screen.findByText('Próximas entregas')).toBeTruthy();
    expect(screen.getAllByText('OM-2026-0001').length).toBeGreaterThan(0);
    expect(screen.getByText(/CNPJ 12\.\*\*\*/)).toBeTruthy();
    expect(screen.getByText('Concluídas no mês')).toBeTruthy();
    expect(screen.getByText('Nova ordem de montagem')).toBeTruthy();
  });

  it('cria ordem do item do pedido', async () => {
    vi.mocked(ordemMontagemService.criarDePedido).mockResolvedValue(ordem);
    render(
      <MemoryRouter>
        <OrdensMontagemPage />
      </MemoryRouter>,
    );
    await screen.findByText('Nova ordem de montagem');
    fireEvent.change(screen.getByLabelText('Item do pedido de venda'), {
      target: { value: '11' },
    });
    fireEvent.click(screen.getByText('Criar do item do pedido'));
    await waitFor(() => {
      expect(ordemMontagemService.criarDePedido).toHaveBeenCalledWith(
        expect.objectContaining({ item_pedido_venda: 11 }),
      );
    });
  });

  it('detalhe mostra componentes, disponivel e acoes de montagem', async () => {
    vi.mocked(ordemMontagemService.reservar).mockResolvedValue(ordem);
    vi.mocked(ordemMontagemService.iniciar).mockResolvedValue({
      ...ordem, status: 'EM_MONTAGEM', status_label: 'Em montagem',
    });
    render(
      <MemoryRouter initialEntries={['/estoque/montagem/9']}>
        <Routes>
          <Route path="/estoque/montagem/:id" element={<OrdemMontagemDetalhePage />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByText('OM-2026-0001')).toBeTruthy();
    expect(await screen.findByText('Valvula esfera M9')).toBeTruthy();
    expect(screen.getByText('13,000')).toBeTruthy();
    expect(screen.getByText(/Rastreabilidade/)).toBeTruthy();
    fireEvent.click(screen.getByText('Reservar componentes'));
    await waitFor(() => {
      expect(ordemMontagemService.reservar).toHaveBeenCalledWith(9);
    });
    fireEvent.click(screen.getByText('Iniciar montagem'));
    await waitFor(() => {
      expect(ordemMontagemService.iniciar).toHaveBeenCalledWith(
        9, expect.objectContaining({ responsavel: 'Montador M9' }),
      );
    });
  });
});
