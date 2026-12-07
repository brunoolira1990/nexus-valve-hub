import type { CrmOportunidade, CrmOportunidadeItemEscopo } from '@/services/api/crm';

export interface PropostaItemPrefillOportunidade {
  item_avulso: boolean;
  produto_id: number | null;
  produto_nome: string;
  descricao_avulsa: string;
  ncm_avulso: string;
  unidade_negociada: string;
  quantidade: number;
  quantidade_negociada: number;
  valor_unitario: number;
  preco_por_unidade_negociada: number;
  preco_final: number;
  modo_preco: 'manual' | 'sugerido';
}

export interface PropostaPrefillOportunidade {
  oportunidade_id: number;
  clienteAvulso: boolean;
  cliente_id: number | null;
  clienteNomeFallback: string;
  cliente_avulso_nome: string;
  uf_destino_avulso: string;
  vendedor_id: number | null;
  vendedorNomeFallback: string;
  observacoes_proposta: string;
  itens_iniciais: PropostaItemPrefillOportunidade[];
}

export function mapItemEscopoParaProposta(
  item: CrmOportunidadeItemEscopo,
): PropostaItemPrefillOportunidade {
  const temProduto = Boolean(item.produto_id);
  const qtdRaw = Number(item.quantidade);
  const quantidade = Number.isFinite(qtdRaw) && qtdRaw > 0 ? qtdRaw : 1;
  const valorUnitRaw = Number(item.valor_unitario_estimado);
  const valorUnitario = Number.isFinite(valorUnitRaw) && valorUnitRaw > 0 ? valorUnitRaw : 0;

  return {
    item_avulso: !temProduto,
    produto_id: temProduto ? item.produto_id : null,
    produto_nome: temProduto ? (item.produto_descricao || item.descricao_tecnica || '').trim() : '',
    descricao_avulsa: temProduto ? '' : (item.descricao_tecnica || '').trim(),
    ncm_avulso: temProduto ? (item.produto_ncm || '').trim() : '',
    unidade_negociada: temProduto ? (item.produto_unidade || '').trim() : '',
    quantidade,
    quantidade_negociada: quantidade,
    valor_unitario: valorUnitario,
    preco_por_unidade_negociada: valorUnitario,
    preco_final: valorUnitario,
    modo_preco: valorUnitario > 0 ? 'manual' : 'sugerido',
  };
}

/**
 * Converte os dados de uma Oportunidade de CRM em valores iniciais de Proposta,
 * respeitando a coerência de cliente com o PropostaSerializer e sem alterar
 * regras fiscais, precificação ou pedido de compra do cliente.
 */
export function buildPrefillFromOportunidade(
  oportunidade: CrmOportunidade,
): PropostaPrefillOportunidade {
  const clienteId = oportunidade.cliente_id ?? oportunidade.lead_cliente_id ?? null;
  const clienteNomeFallback = oportunidade.cliente_id
    ? oportunidade.cliente_nome || ''
    : oportunidade.lead_cliente_id
      ? oportunidade.lead_cliente_nome || oportunidade.lead_nome || ''
      : '';
  const usarAvulso = !clienteId;
  const leadUf = (oportunidade.lead_uf || '').trim().toUpperCase().slice(0, 2);
  const itensEscopo = Array.isArray(oportunidade.itens_escopo) ? oportunidade.itens_escopo : [];

  return {
    oportunidade_id: oportunidade.id,
    clienteAvulso: usarAvulso,
    cliente_id: clienteId,
    clienteNomeFallback,
    cliente_avulso_nome: usarAvulso ? (oportunidade.lead_nome || '').trim() : '',
    uf_destino_avulso: usarAvulso ? leadUf : '',
    vendedor_id: oportunidade.vendedor_sugerido_id ?? null,
    vendedorNomeFallback: oportunidade.vendedor_sugerido_nome || oportunidade.responsavel_nome || '',
    observacoes_proposta: (oportunidade.observacoes || '').trim(),
    itens_iniciais: itensEscopo.map(mapItemEscopoParaProposta),
  };
}
