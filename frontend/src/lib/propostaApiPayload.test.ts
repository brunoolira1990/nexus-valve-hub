import { describe, expect, it } from 'vitest';
import { percentualSaidaTotal } from '@/lib/propostaPricing';
import { sanitizeItemPropostaForApi, sanitizePropostaRestForApi } from '@/lib/propostaApiPayload';
import type { ItemProposta } from '@/types';

describe('sanitizeItemPropostaForApi', () => {
  it('remove campos somente leitura e UI (regra_fiscal_origem, produto_nome)', () => {
    const item = {
      id: 999,
      produto_id: 1,
      produto_nome: 'Parafuso',
      quantidade: '2.00',
      icms_saida_percentual: '18.00',
      pis_saida_percentual: '1.65',
      cofins_saida_percentual: '7.60',
      regra_fiscal_origem: 'CENARIO_SAIDA',
      origem_regra_fiscal_saida: 'CENARIO_SAIDA',
      ipi_entrada_valor: 10,
      custo_carregado: 100,
      item_avulso: false,
    } as unknown as ItemProposta;

    const payload = sanitizeItemPropostaForApi(item);
    expect(payload).not.toHaveProperty('regra_fiscal_origem');
    expect(payload).not.toHaveProperty('produto_nome');
    expect(payload).not.toHaveProperty('id');
    expect(payload.icms_saida_percentual).toBe(18);
    expect(payload.pis_saida_percentual).toBe(1.65);
  });
});

describe('sanitizePropostaRestForApi', () => {
  it('mantem oportunidade_id gravavel e remove campos read-only da oportunidade', () => {
    const payload = sanitizePropostaRestForApi({
      cliente_id: 10,
      cliente_nome: 'Cliente Teste',
      oportunidade_id: 42,
      oportunidade_titulo: 'Projeto Válvulas',
      oportunidade_status: 'ABERTA',
      oportunidade_etapa: 'PROPOSTA',
      observacoes_proposta: 'Origem CRM',
      itens: [],
    });

    expect(payload.oportunidade_id).toBe(42);
    expect(payload.observacoes_proposta).toBe('Origem CRM');
    expect(payload).not.toHaveProperty('oportunidade_titulo');
    expect(payload).not.toHaveProperty('oportunidade_status');
    expect(payload).not.toHaveProperty('oportunidade_etapa');
    expect(payload).not.toHaveProperty('cliente_nome');
    expect(payload).not.toHaveProperty('itens');
  });
});

describe('percentualSaidaTotal', () => {
  it('soma alíquotas quando API devolve strings decimais', () => {
    const pct = percentualSaidaTotal({
      icms_saida_percentual: '18.00',
      pis_saida_percentual: '1.65',
      cofins_saida_percentual: '7.60',
    } as unknown as ItemProposta);
    expect(Number.isFinite(pct)).toBe(true);
    expect(pct).toBeGreaterThan(0);
  });
});
