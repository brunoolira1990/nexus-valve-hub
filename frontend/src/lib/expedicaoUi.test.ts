import { describe, expect, it } from 'vitest';
import {
  badgeStatusExpedicao,
  fmtDataBr,
  isStatusTerminalExpedicao,
  transicoesPermitidasExpedicao,
  vinculosResumo,
} from '@/lib/expedicaoUi';

describe('expedicaoUi helpers (Fase 1B.1)', () => {
  it('monta resumo completo de vinculos incluindo NF-e de entrada e CT-e', () => {
    expect(
      vinculosResumo({
        pedido_venda_numero: 'PV-20261207-0001',
        nfe_saida_numero: '410',
        nfe_entrada_numero: '1200',
        cte_entrada_numero: '887',
      }),
    ).toBe('PV PV-20261207-0001 · NF-e 410 · NF-e Ent. 1200 · CT-e 887');
    expect(vinculosResumo({})).toBe('—');
  });

  it('identifica estados terminais e transicoes validas', () => {
    expect(isStatusTerminalExpedicao('ENTREGUE_CLIENTE')).toBe(true);
    expect(isStatusTerminalExpedicao('CANCELADO')).toBe(true);
    expect(isStatusTerminalExpedicao('EM_TRANSITO')).toBe(false);

    expect(transicoesPermitidasExpedicao('ENTREGUE_CLIENTE')).toEqual([]);
    expect(transicoesPermitidasExpedicao('CANCELADO')).toEqual([]);
    expect(transicoesPermitidasExpedicao('RASCUNHO')).not.toContain('ENTREGUE_CLIENTE');
    expect(transicoesPermitidasExpedicao('EM_TRANSITO')).toContain('ENTREGUE_CLIENTE');
  });

  it('formata data e classifica badge de status', () => {
    expect(fmtDataBr('2026-12-07')).toBe('07/12/2026');
    expect(fmtDataBr(null)).toBe('—');
    expect(badgeStatusExpedicao('ENTREGUE_CLIENTE')).toBe('success');
    expect(badgeStatusExpedicao('OCORRENCIA')).toBe('warning');
    expect(badgeStatusExpedicao('CANCELADO')).toBe('muted');
  });
});
