import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ConferenceStepper } from '@/components/fiscal/ConferenceStepper';
import { ExecutiveKpis } from '@/components/fiscal/ExecutiveKpis';
import { ResolverDivergenciaModal } from '@/components/fiscal/ResolverDivergenciaModal';
import { SidebarWidgets } from '@/components/fiscal/SidebarWidgets';
import { VirtualConferenciaItemList } from '@/components/fiscal/VirtualConferenciaItemList';
import type { NFeEntradaConferencia } from '@/types';

vi.mock('@/components/fiscal/FornecedorEntradaAcoes', () => ({
  FornecedorEntradaAcoes: () => <div data-testid="mock-fornecedor-acoes" />,
}));

vi.mock('@/components/fiscal/NFeEntradaFinanceiroAcoes', () => ({
  NFeEntradaFinanceiroAcoes: ({ onGerar }: { onGerar: () => void }) => (
    <button type="button" data-testid="mock-gerar-cp" onClick={onGerar}>
      Gerar CP
    </button>
  ),
}));

vi.mock('@/components/fiscal/PedidoCompraCombobox', () => ({
  PedidoCompraCombobox: () => <div data-testid="mock-pedido-combobox" />,
}));

const confMock = (patch: Partial<NFeEntradaConferencia> = {}): NFeEntradaConferencia =>
  ({
    id: 80,
    nf_entrada_historica: 162,
    numero: '65352',
    serie: '1',
    data_emissao: '2026-10-30',
    data_entrada: '2026-11-01',
    valor_total: 489,
    fornecedor_nome: 'Fornecedor Cockpit',
    fornecedor_cnpj: '12345678000190',
    fornecedor_id: 10,
    status: 'PENDENTE',
    divergencias_aceitas: false,
    estoque_aplicado_em: null,
    pedido_compra_id: null,
    resumo_fiscal: {
      total_itens: 2,
      ok: 1,
      alerta: 0,
      sem_regra: 0,
      bloqueado: 1,
      movimenta_estoque: 1,
      exige_certificado_fornecedor: 0,
      ignorados: 0,
      uf_origem: 'SP',
      uf_destino: 'RJ',
    },
    itens: [],
    ...patch,
  }) as unknown as NFeEntradaConferencia;

afterEach(() => {
  cleanup();
});

describe('ConferenceStepper (Cockpit Spec E)', () => {
  it('exibe as 4 etapas com status semântico, contador de pendências e navega ao clicar', () => {
    const onSelect = vi.fn();
    render(
      <ConferenceStepper
        recepcaoConcluida={true}
        recepcaoPendencias={0}
        fiscalConcluido={false}
        fiscalPendencias={2}
        estoqueAplicado={false}
        financeiroGerado={false}
        onSelectEtapa={onSelect}
      />,
    );

    expect(screen.getByTestId('cockpit-step-recepcao')).toHaveAttribute('data-status', 'concluido');
    expect(screen.getByTestId('cockpit-step-fiscal')).toHaveAttribute('data-status', 'atual');
    expect(screen.getByTestId('cockpit-step-fiscal')).toHaveTextContent('Fiscal • 2');
    expect(screen.getByTestId('cockpit-step-estoque')).toHaveAttribute('data-status', 'bloqueado');
    expect(screen.getByTestId('cockpit-step-financeiro')).toHaveAttribute('data-status', 'bloqueado');

    fireEvent.click(screen.getByTestId('cockpit-step-fiscal'));
    expect(onSelect).toHaveBeenCalledWith('fiscal');
  });
});

describe('ExecutiveKpis (Cockpit Spec E)', () => {
  it('renderiza os 4 KPIs compactos com barra âmbar pulsante e badge vermelho de alertas', () => {
    render(
      <ExecutiveKpis
        itensRevisados={1}
        totalAtivos={3}
        temPendenteDecisao={true}
        alertasFiscais={['Item 2: Sem cenário fiscal ativo']}
        estoqueAplicado={false}
        estoquePronto={false}
        motivoEstoque="Decisão fiscal pendente"
        valorTotalNf={489}
      />,
    );

    expect(screen.getByTestId('exec-kpi-revisados')).toHaveTextContent('1/3');
    expect(screen.getByTestId('exec-kpi-progress-bar').className).toContain('bg-amber-500');
    expect(screen.getByTestId('exec-kpi-alertas')).toHaveTextContent('1');
    expect(screen.getByTestId('exec-kpi-estoque')).toHaveTextContent('Bloqueado');
    expect(screen.getByTestId('exec-kpi-valor')).toHaveTextContent('489,00');
  });
});

describe('SidebarWidgets (Cockpit Spec E)', () => {
  it('agrupa os 4 widgets contextuais, exibe status derivado e histórico de divergências, e abre resolução pontual', () => {
    const onIrPendentes = vi.fn();
    const onResolverDivergencia = vi.fn();
    render(
      <SidebarWidgets
        nfId={162}
        dados={confMock({
          pedido_compra_id: 55,
          observacao_divergencias: '[Pedido vs NF · SKU-1] Divergência aceita por acordo comercial',
          divergencias_aceitas: true,
          resumo_pedido: {
            pedido_selecionado: { id: 55, numero: 'PC-55' },
            resumo_quantitativo: [
              {
                item_pedido_id: 1,
                produto_codigo: 'SKU-1',
                quantidade_pedido: 10,
                quantidade_nf_vinculada: 8,
                status_quantitativo: 'parcial',
              },
            ],
          } as unknown as NFeEntradaConferencia['resumo_pedido'],
        })}
        finalidadeLabel="Comprar para Revenda"
        busy={false}
        estoqueJaAplicado={false}
        estoquePronto={false}
        motivoEstoque="Decisão fiscal pendente"
        estoquePendenciasDetalhamento={1}
        resumoStatusDerivado={{
          faltandoProduto: 1,
          faltandoFiscal: 0,
          parciais: 0,
          aptos: 1,
          bloqueantes: 1,
          resumoTexto: '1 Item Pendente (Produto)',
        }}
        temPendenciaFiscal={true}
        itensRevisados={1}
        totalAtivos={2}
        candidatosPedido={null}
        erroCandidatos=""
        autoPreselecionado={false}
        onChangeDataEntrada={vi.fn()}
        onSelectPedido={vi.fn()}
        onDesvincularPedido={vi.fn()}
        onVincularFornecedor={vi.fn().mockResolvedValue(undefined)}
        onCadastrarFornecedor={vi.fn().mockResolvedValue(undefined)}
        onIrParaPendentes={onIrPendentes}
        onGerarFinanceiro={vi.fn()}
        onResolverDivergencia={onResolverDivergencia}
      />,
    );

    expect(screen.getByTestId('sidebar-widget-documento')).toHaveTextContent('Fornecedor Cockpit');
    expect(screen.getByTestId('sidebar-widget-fiscal')).toHaveTextContent('1/2 rev.');
    expect(screen.getByTestId('sidebar-status-derivado-resumo')).toHaveTextContent(
      '1 Item Pendente (Produto)',
    );
    expect(screen.getByTestId('sidebar-estoque-pendencias-detalhamento')).toHaveTextContent(
      '1 pendência de corrida/equivalência',
    );
    expect(screen.getByTestId('sidebar-historico-divergencias')).toHaveTextContent(
      'Divergência aceita por acordo comercial',
    );
    expect(screen.getByTestId('sidebar-financeiro-bloqueado-fiscal')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('btn-resolver-divergencia-sidebar-ped-1'));
    expect(onResolverDivergencia).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByTestId('btn-sidebar-ir-pendentes'));
    expect(onIrPendentes).toHaveBeenCalledTimes(1);
  });

  it('ResolverDivergenciaModal exige motivo curto e registra formato auditável', () => {
    const onConfirmar = vi.fn();
    render(
      <ResolverDivergenciaModal
        divergencia={{
          chave: 'ped-1',
          titulo: 'Pedido vs NF · SKU-1',
          descricao: 'Quantidade pedida 10.000 vs recebida 8.000 (-20.0%).',
        }}
        onClose={vi.fn()}
        onConfirmar={onConfirmar}
      />,
    );

    const btnConfirmar = screen.getByTestId('btn-confirmar-divergencia');
    expect(btnConfirmar).toBeDisabled();

    fireEvent.change(screen.getByTestId('input-motivo-divergencia'), {
      target: { value: 'entrega parcial autorizada' },
    });
    expect(btnConfirmar).not.toBeDisabled();

    fireEvent.click(btnConfirmar);
    expect(onConfirmar).toHaveBeenCalledWith(
      '[Pedido vs NF · SKU-1] Divergência aceita por entrega parcial autorizada',
    );
  });
});

describe('VirtualConferenciaItemList (Performance 50+ itens)', () => {
  it('ativa virtualização acima de 20 itens, renderiza apenas a janela visível e mantém itens fixados montados', () => {
    const itens = Array.from({ length: 60 }, (_, idx) => ({ id: idx + 1, nome: `Item ${idx + 1}` }));
    render(
      <div data-cockpit-scroll="true">
        <VirtualConferenciaItemList
          items={itens}
          pinnedItemIds={[55]}
          renderItem={(it) => (
            <div key={it.id} data-testid={`row-item-${it.id}`}>
              {it.nome}
            </div>
          )}
        />
      </div>,
    );

    const list = screen.getByTestId('virtual-item-list');
    expect(list).toHaveAttribute('data-virtualized', 'true');
    // Anti-regressão entrada (Spec E): default containerClassName preservado
    expect(list.className).toContain('erp-card');
    expect(list.className).toContain('overflow-x-auto');
    const renderedRows = screen.getAllByTestId(/^row-item-/);
    // Com 60 itens, renderiza janela enxuta (< 60 nós DOM) + item fixado #55
    expect(renderedRows.length).toBeLessThan(35);
    expect(screen.getByTestId('row-item-1')).toBeInTheDocument();
    expect(screen.getByTestId('row-item-55')).toBeInTheDocument();
  });
});
