import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';

import {
  StatusDerivadoBadge,
  derivarStatusItemConferencia,
  resumirStatusDerivados,
} from '@/components/fiscal/StatusDerivadoBadge';

afterEach(() => {
  cleanup();
});

describe('StatusDerivadoBadge (Spec E — Polimento V3)', () => {
  it('cenário 1: sem produto vinculado -> Badge Vermelho "Pendente: Falta Produto" (bloqueante)', () => {
    const status = derivarStatusItemConferencia({
      produtoId: null,
      situacaoFiscal: 'PENDENTE_DECISAO',
    });

    expect(status.codigo).toBe('PENDENTE_PRODUTO');
    expect(status.cor).toBe('red');
    expect(status.bloqueante).toBe(true);

    render(<StatusDerivadoBadge status={status} testId="badge-sem-produto" />);
    const el = screen.getByTestId('badge-sem-produto');
    expect(el).toHaveTextContent('Pendente: Falta Produto');
    expect(el).toHaveAttribute('title', 'Vincule o produto interno');
    expect(el).toHaveAttribute('data-bloqueante', 'true');
    expect(el.className).toContain('bg-destructive-soft');
  });

  it('cenário 2: produto vinculado + decisão fiscal pendente -> Badge Âmbar "Pendente: Decisão Fiscal" (bloqueante)', () => {
    const status = derivarStatusItemConferencia({
      produtoId: 10,
      situacaoFiscal: 'PENDENTE_DECISAO',
    });

    expect(status.codigo).toBe('PENDENTE_FISCAL');
    expect(status.cor).toBe('amber');
    expect(status.bloqueante).toBe(true);

    render(<StatusDerivadoBadge status={status} testId="badge-sem-fiscal" />);
    const el = screen.getByTestId('badge-sem-fiscal');
    expect(el).toHaveTextContent('Pendente: Decisão Fiscal');
    expect(el).toHaveAttribute('data-bloqueante', 'true');
    expect(el.className).toContain('bg-warning-soft');
  });

  it('cenário 3: pedido vinculado com qtd recebida < qtd pedido -> Badge Azul "Parcialmente Recebido"', () => {
    const status = derivarStatusItemConferencia({
      produtoId: 10,
      situacaoFiscal: 'CONFIRMADO',
      pedidoVinculado: true,
      qtdRecebida: 3,
      qtdPedido: 5,
    });

    expect(status.codigo).toBe('PARCIAL');
    expect(status.cor).toBe('blue');
    expect(status.bloqueante).toBe(false);

    render(<StatusDerivadoBadge status={status} testId="badge-parcial" />);
    const el = screen.getByTestId('badge-parcial');
    expect(el).toHaveTextContent('Parcialmente Recebido');
    expect(el).toHaveAttribute('data-bloqueante', 'false');
    expect(el.className).toContain('bg-info-soft');
  });

  it('cenário 4: tudo ok (produto vinculado + decisão confirmada) -> Badge Verde "Apto para Estoque"', () => {
    const status = derivarStatusItemConferencia({
      produtoId: 10,
      situacaoFiscal: 'CONFIRMADO',
      pedidoVinculado: true,
      qtdRecebida: 5,
      qtdPedido: 5,
    });

    expect(status.codigo).toBe('APTO_ESTOQUE');
    expect(status.cor).toBe('emerald');
    expect(status.bloqueante).toBe(false);

    render(<StatusDerivadoBadge status={status} testId="badge-apto" />);
    const el = screen.getByTestId('badge-apto');
    expect(el).toHaveTextContent('Apto para Estoque');
    expect(el).toHaveAttribute('data-bloqueante', 'false');
    expect(el.className).toContain('bg-success-soft');
  });

  it('resumirStatusDerivados consolida contagem e texto para Sidebar/Stepper', () => {
    const resumo = resumirStatusDerivados([
      derivarStatusItemConferencia({ produtoId: null, situacaoFiscal: 'CONFIRMADO' }),
      derivarStatusItemConferencia({ produtoId: 10, situacaoFiscal: 'CONFIRMADO' }),
    ]);

    expect(resumo.faltandoProduto).toBe(1);
    expect(resumo.faltandoFiscal).toBe(0);
    expect(resumo.aptos).toBe(1);
    expect(resumo.bloqueantes).toBe(1);
    expect(resumo.resumoTexto).toBe('1 Item Pendente (Produto)');
  });
});
