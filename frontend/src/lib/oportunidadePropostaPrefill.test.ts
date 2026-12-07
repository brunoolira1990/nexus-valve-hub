import { describe, expect, it } from 'vitest';
import { buildPrefillFromOportunidade } from '@/lib/oportunidadePropostaPrefill';
import type { CrmOportunidade } from '@/services/api/crm';

function makeOportunidade(overrides: Partial<CrmOportunidade> = {}): CrmOportunidade {
  return {
    id: 15,
    titulo: 'Fornecimento Válvulas Esfera',
    status: 'ABERTA',
    etapa: 'PROPOSTA',
    lead_id: null,
    lead_nome: '',
    lead_uf: '',
    lead_cliente_id: null,
    lead_cliente_nome: '',
    cliente_id: null,
    cliente_nome: '',
    responsavel_id: null,
    responsavel_nome: '',
    vendedor_sugerido_id: null,
    vendedor_sugerido_nome: '',
    valor_estimado: '15000.00',
    probabilidade: 60,
    previsao_fechamento: null,
    proxima_acao: null,
    motivo_perda: '',
    observacoes: '',
    criado_em: '2026-12-01T10:00:00Z',
    atualizado_em: '2026-12-01T10:00:00Z',
    ...overrides,
  };
}

describe('buildPrefillFromOportunidade', () => {
  it('preenche cliente cadastrado, vendedor sugerido e observacoes', () => {
    const prefill = buildPrefillFromOportunidade(
      makeOportunidade({
        id: 21,
        cliente_id: 7,
        cliente_nome: 'Indústria Alfa Ltda',
        vendedor_sugerido_id: 3,
        vendedor_sugerido_nome: 'Carlos Vendas',
        observacoes: '  Prazo crítico planta SP  ',
      }),
    );

    expect(prefill).toEqual({
      oportunidade_id: 21,
      clienteAvulso: false,
      cliente_id: 7,
      clienteNomeFallback: 'Indústria Alfa Ltda',
      cliente_avulso_nome: '',
      uf_destino_avulso: '',
      vendedor_id: 3,
      vendedorNomeFallback: 'Carlos Vendas',
      observacoes_proposta: 'Prazo crítico planta SP',
      itens_iniciais: [],
    });
  });

  it('usa cliente avulso e UF do lead quando nao ha cliente cadastrado', () => {
    const prefill = buildPrefillFromOportunidade(
      makeOportunidade({
        id: 22,
        lead_id: 9,
        lead_nome: 'Prospect Metalúrgica',
        lead_uf: 'mg',
      }),
    );

    expect(prefill.oportunidade_id).toBe(22);
    expect(prefill.clienteAvulso).toBe(true);
    expect(prefill.cliente_id).toBeNull();
    expect(prefill.cliente_avulso_nome).toBe('Prospect Metalúrgica');
    expect(prefill.uf_destino_avulso).toBe('MG');
  });

  it('usa cliente vinculado ao lead quando oportunidade nao tem cliente direto', () => {
    const prefill = buildPrefillFromOportunidade(
      makeOportunidade({
        id: 23,
        lead_id: 11,
        lead_nome: 'Prospect Já Convertido',
        lead_uf: 'SP',
        lead_cliente_id: 55,
        lead_cliente_nome: 'Cliente Convertido S/A',
      }),
    );

    expect(prefill.clienteAvulso).toBe(false);
    expect(prefill.cliente_id).toBe(55);
    expect(prefill.clienteNomeFallback).toBe('Cliente Convertido S/A');
    expect(prefill.cliente_avulso_nome).toBe('');
    expect(prefill.uf_destino_avulso).toBe('');
    expect(prefill.itens_iniciais).toEqual([]);
  });

  it('mapeia itens do escopo tecnico (catalogo e avulso) para itens iniciais da proposta', () => {
    const prefill = buildPrefillFromOportunidade(
      makeOportunidade({
        id: 24,
        cliente_id: 10,
        cliente_nome: 'Planta Química S/A',
        itens_escopo: [
          {
            id: 1,
            oportunidade_id: 24,
            produto_id: 501,
            produto_codigo: 'VE-2-300',
            produto_descricao: 'Válvula Esfera 2" 300# WCB',
            produto_unidade: 'PC',
            produto_ncm: '84818200',
            descricao_tecnica: 'Válvula Esfera 2" 300# WCB',
            quantidade: '4.000',
            valor_unitario_estimado: '1250.00',
            valor_total_estimado: 5000,
            observacao_tecnica: 'PTFE',
            ordem: 1,
            criado_em: '2026-12-07T10:00:00Z',
            atualizado_em: '2026-12-07T10:00:00Z',
          },
          {
            id: 2,
            oportunidade_id: 24,
            produto_id: null,
            produto_codigo: '',
            produto_descricao: '',
            produto_unidade: '',
            produto_ncm: '',
            descricao_tecnica: 'Serviço de pintura especial epóxi',
            quantidade: '1.000',
            valor_unitario_estimado: '0.00',
            valor_total_estimado: 0,
            observacao_tecnica: '',
            ordem: 2,
            criado_em: '2026-12-07T10:01:00Z',
            atualizado_em: '2026-12-07T10:01:00Z',
          },
        ],
      }),
    );

    expect(prefill.itens_iniciais).toEqual([
      {
        item_avulso: false,
        produto_id: 501,
        produto_nome: 'Válvula Esfera 2" 300# WCB',
        descricao_avulsa: '',
        ncm_avulso: '84818200',
        unidade_negociada: 'PC',
        quantidade: 4,
        quantidade_negociada: 4,
        valor_unitario: 1250,
        preco_por_unidade_negociada: 1250,
        preco_final: 1250,
        modo_preco: 'manual',
      },
      {
        item_avulso: true,
        produto_id: null,
        produto_nome: '',
        descricao_avulsa: 'Serviço de pintura especial epóxi',
        ncm_avulso: '',
        unidade_negociada: '',
        quantidade: 1,
        quantidade_negociada: 1,
        valor_unitario: 0,
        preco_por_unidade_negociada: 0,
        preco_final: 0,
        modo_preco: 'sugerido',
      },
    ]);
  });
});
