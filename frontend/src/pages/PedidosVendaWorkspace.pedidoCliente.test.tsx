import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import PedidosVendaWorkspace from '@/pages/PedidosVendaWorkspace';
import type { PedidoVenda } from '@/types';

const mockUpdate = vi.fn();
const mockCreate = vi.fn();
const mockGetById = vi.fn();
const mockResumoFaturamento = vi.fn();

vi.mock('@/services/api/comercial', () => ({
  pedidosVendaService: {
    update: (...args: unknown[]) => mockUpdate(...args),
    create: (...args: unknown[]) => mockCreate(...args),
    getById: (...args: unknown[]) => mockGetById(...args),
    resumoFaturamento: (...args: unknown[]) => mockResumoFaturamento(...args),
    referenciaComercialFrete: vi.fn().mockResolvedValue(null),
    referenciaComercialCustoCompra: vi.fn().mockResolvedValue(null),
    baixarPdf: vi.fn(),
    visualizarPdf: vi.fn(),
  },
}));

vi.mock('@/services/api/empresas', () => ({
  empresasService: {
    getAll: vi.fn().mockResolvedValue([{ id: 1, razao_social: 'Nexus Emitente', uf: 'SP' }]),
  },
}));

vi.mock('@/services/api/clientes', () => ({
  clientesService: {
    getById: vi.fn().mockResolvedValue({ id: 10, razao_social: 'Cliente Teste' }),
  },
}));

vi.mock('@/services/api/vendedores', () => ({
  vendedoresService: {
    getById: vi.fn().mockResolvedValue(null),
  },
}));

vi.mock('@/services/api/colaboradores', () => ({
  colaboradoresService: {
    getAll: vi.fn().mockResolvedValue([]),
  },
}));

vi.mock('@/services/api/produtos', () => ({
  produtosService: {
    getById: vi.fn().mockResolvedValue({ id: 55, descricao: 'Valvula Gaveta 2"', unidade: 'PC' }),
    converterUnidade: vi.fn().mockResolvedValue({}),
  },
}));

vi.mock('@/components/PedidoFaturamentoPanel', () => ({
  PedidoFaturamentoPanel: () => <div data-testid="mock-faturamento-panel">Painel Faturamento</div>,
}));

vi.mock('@/components/comercial/AlocacaoAtendimentoGerenciarPanel', () => ({
  AlocacaoAtendimentoGerenciarPanel: () => <div />,
}));

vi.mock('@/components/comercial/AtendimentoOperacionalResumo', () => ({
  AtendimentoOperacionalResumo: () => <div />,
}));

vi.mock('@/components/comercial/ClienteComercialField', () => ({
  ClienteComercialField: () => <div data-testid="mock-cliente-field" />,
}));

vi.mock('@/components/comercial/VendedorComercialField', () => ({
  VendedorComercialField: () => <div data-testid="mock-vendedor-field" />,
}));

vi.mock('@/components/comercial/ProdutoComercialField', () => ({
  ProdutoComercialField: () => <div data-testid="mock-produto-field" />,
}));

vi.mock('sonner', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
    info: vi.fn(),
  },
}));

function pedidoBase(): PedidoVenda {
  return {
    id: 42,
    numero: 'PV-20261207-0001',
    empresa_emitente_id: 1,
    cliente_id: 10,
    cliente_nome: 'Cliente Teste',
    data: '2026-12-07',
    status: 'ABERTO',
    condicao_pagamento_texto: '30',
    dias_parcelas: [30],
    quantidade_parcelas: 1,
    vencimentos_previstos: ['2027-01-06'],
    valor_total: 200,
    pedido_cliente_numero: '',
    pedido_cliente_observacao: '',
    itens: [
      {
        id: 101,
        produto_id: 55,
        produto_nome: 'Valvula Gaveta 2"',
        quantidade: 2,
        quantidade_negociada: 2,
        unidade_negociada: 'PC',
        valor_unitario: 100,
        preco_por_unidade_negociada: 100,
        desconto_valor: 0,
        status_item: 'PENDENTE',
        pedido_cliente_numero: '',
        pedido_cliente_item: '',
      },
    ],
  };
}

describe('PedidosVendaWorkspace — Pedido de Compra do Cliente (Fase 2)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUpdate.mockResolvedValue({ ...pedidoBase() });
    mockResumoFaturamento.mockResolvedValue({
      pedido_id: 42,
      status: 'ABERTO',
      pode_faturar: true,
      motivo_bloqueio: '',
      total_itens: 1,
      itens_pendentes: 1,
      itens_parciais: 0,
      itens_faturados: 0,
      valor_total_pedido: '200.00',
      valor_faturado: '0.00',
      valor_pendente: '200.00',
      faturamentos_rascunho: [],
      faturamentos_nfe: [],
      historico_nfe_saida: [],
      itens: [],
    });
  });

  it('edita OC no cabecalho (>15 chars sem truncar) e por item, alerta na aba Faturamento antes de salvar e envia payload completo', async () => {
    const onClose = vi.fn();
    render(
      <MemoryRouter>
        <PedidosVendaWorkspace pedido={pedidoBase()} onClose={onClose} />
      </MemoryRouter>,
    );

    const inputOc = screen.getByTestId('pv-input-pedido-cliente-numero') as HTMLInputElement;
    fireEvent.change(inputOc, { target: { value: 'OC-CLIENTE-2026-0099' } });
    expect(inputOc.value).toBe('OC-CLIENTE-2026-0099');
    expect(screen.getByTestId('pv-aviso-xped-limite')).toBeInTheDocument();

    const inputObs = screen.getByTestId('pv-input-pedido-cliente-observacao') as HTMLInputElement;
    fireEvent.change(inputObs, { target: { value: 'Entregar com certificado EN10204' } });

    // Vai para aba Itens e preenche override opcional + nItemPed
    const tabItens = screen.getByRole('tab', { name: 'Itens' });
    fireEvent.mouseDown(tabItens);
    fireEvent.click(tabItens);
    const btnExpandir = await screen.findByRole('button', { name: 'Editar item' });
    fireEvent.click(btnExpandir);

    const inputItemOc = screen.getByTestId('pv-input-item-pedido-cliente-numero-0') as HTMLInputElement;
    const inputItemLinha = screen.getByTestId('pv-input-item-pedido-cliente-item-0') as HTMLInputElement;
    fireEvent.change(inputItemOc, { target: { value: 'OC-ITEM-77' } });
    fireEvent.change(inputItemLinha, { target: { value: '0010' } });

    // Vai para aba Faturamento sem salvar -> exibe alerta de alteração não salva
    const tabFat = screen.getByRole('tab', { name: 'Faturamento' });
    fireEvent.mouseDown(tabFat);
    fireEvent.click(tabFat);
    expect(await screen.findByTestId('pv-alerta-pedido-cliente-nao-salvo')).toBeInTheDocument();

    // Volta para Dados do pedido pelo botão do alerta e salva
    fireEvent.click(screen.getByRole('button', { name: 'Revisar e salvar' }));
    const btnSalvar = await screen.findByRole('button', { name: 'Salvar' });
    fireEvent.click(btnSalvar);

    await waitFor(() => {
      expect(mockUpdate).toHaveBeenCalledTimes(1);
    });
    const [idChamado, payload] = mockUpdate.mock.calls[0];
    expect(idChamado).toBe(42);
    expect(payload.pedido_cliente_numero).toBe('OC-CLIENTE-2026-0099');
    expect(payload.pedido_cliente_observacao).toBe('Entregar com certificado EN10204');
    expect(payload.itens[0]).toMatchObject({
      produto_id: 55,
      pedido_cliente_numero: 'OC-ITEM-77',
      pedido_cliente_item: '0010',
    });
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
