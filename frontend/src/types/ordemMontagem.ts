/** Ordem de Montagem (Onda 2, Modulo 9). */

export type StatusOrdemMontagem = 'ABERTA' | 'EM_MONTAGEM' | 'CONCLUIDA' | 'CANCELADA';
export type OrigemOrdemMontagem = 'PEDIDO_VENDA' | 'AVULSA';

export interface ItemOrdemMontagem {
  id: number;
  ordem: number;
  componente_produto: number;
  componente_codigo: string;
  componente_descricao: string;
  quantidade_por_unidade: string;
  perda_percentual: string | null;
  quantidade_necessaria: string;
  quantidade_reservada: string;
  quantidade_baixada: string;
  quantidade_faltante_baixar: string;
  custo_unitario_snapshot: string;
  custo_estimado: string;
  custo_baixado: string;
  obrigatorio: boolean;
  reserva: number | null;
  reserva_status: string;
}

export interface ApontamentoMontagem {
  id: number;
  ordem: number;
  tipo: string;
  tipo_label: string;
  responsavel: string;
  quantidade_produzida: string | null;
  observacao: string;
  registrado_por_nome: string;
  registrado_em: string;
}

export interface OrdemMontagem {
  id: number;
  numero: string;
  empresa: number | null;
  empresa_nome: string;
  produto_final: number;
  produto_final_codigo: string;
  produto_final_descricao: string;
  produto_final_preco_custo: string;
  composicao: number | null;
  composicao_nome: string;
  origem: OrigemOrdemMontagem;
  origem_label: string;
  pedido_venda: number | null;
  pedido_venda_numero: string;
  item_pedido_venda: number | null;
  cliente: number | null;
  cliente_nome: string;
  cliente_cnpj_mascarado: string;
  deposito: number | null;
  deposito_nome: string;
  localizacao: number | null;
  localizacao_codigo: string;
  quantidade_planejada: string;
  quantidade_produzida: string;
  quantidade_restante: string;
  percentual_produzido: string;
  status: StatusOrdemMontagem;
  status_label: string;
  responsavel: string;
  data_prevista: string | null;
  atrasada: boolean;
  iniciada_em: string | null;
  concluida_em: string | null;
  cancelada_em: string | null;
  motivo_cancelamento: string;
  custo_componentes: string;
  custo_mao_obra: string;
  custo_outros: string;
  custo_total: string;
  custo_unitario_montado: string;
  custo_estimado_componentes: string;
  corrida_produto_montado: number | null;
  corrida_montado_numero: string;
  componentes_total: number;
  componentes_reservados: number;
  observacao: string;
  criado_por_nome: string;
  criado_em: string;
  componentes: ItemOrdemMontagem[];
  apontamentos: ApontamentoMontagem[];
}

export interface AnaliseComponenteMontagem {
  item_id: number;
  componente_produto_id: number;
  codigo: string;
  descricao: string;
  quantidade_necessaria: string;
  quantidade_baixada: string;
  quantidade_reservada: string;
  saldo_fisico: string;
  reservado_outros: string;
  comprometido_atendimento: string;
  disponivel: string;
  faltante: string;
  atende: boolean;
}

export interface RastreabilidadeOrdemMontagem {
  ordem_id: number;
  numero: string;
  status: StatusOrdemMontagem;
  status_label: string;
  produto_final: {
    id: number;
    codigo: string;
    descricao: string;
    corrida_montado: string;
  };
  pedido_venda: {
    id: number;
    numero: string;
    cliente: string;
    cliente_cnpj: string;
  } | null;
  componentes: AnaliseComponenteMontagem[];
  movimentacoes: Array<{
    id: number;
    tipo: string;
    tipo_label: string;
    produto_codigo: string;
    produto_descricao: string;
    corrida_numero: string;
    quantidade_assinada: string;
    motivo: string;
    criado_em: string;
  }>;
  nfes_pedido: Array<{
    id: number;
    numero: string;
    status: string;
    data: string | null;
  }>;
}

export interface PainelMontagem {
  empresa_id: number | null;
  gerado_em: string;
  kpis: {
    abertas: number;
    em_montagem: number;
    concluidas_mes: number;
    canceladas: number;
    atrasadas: number;
    ordens_com_falta_componente: number;
    valor_em_montagem: string;
    produzido_mes: string;
    custo_montagem_mes: string;
    custo_unitario_medio_mes: string | null;
    tempo_medio_montagem_horas: string | null;
  };
  por_status: Array<{ status: StatusOrdemMontagem; status_label: string; total: number }>;
  top_produtos_montados: Array<{
    codigo: string;
    descricao: string;
    ordens: number;
    produzido: string;
    custo_total: string;
  }>;
  proximas_entregas: Array<{
    id: number;
    numero: string;
    produto_codigo: string;
    produto_descricao: string;
    cliente_nome: string;
    pedido_numero: string;
    status: StatusOrdemMontagem;
    status_label: string;
    quantidade_restante: string;
    data_prevista: string | null;
    atrasada: boolean;
  }>;
}
