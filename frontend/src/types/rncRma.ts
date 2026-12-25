/** RNC/RMA — Qualidade (Onda 2, Modulo 10). */

export type OrigemRnc = 'CLIENTE' | 'FORNECEDOR' | 'INTERNO';
export type StatusRnc =
  | 'ABERTA'
  | 'EM_ANALISE'
  | 'AGUARDANDO_CLIENTE'
  | 'AGUARDANDO_FORNECEDOR'
  | 'EM_CORRECAO'
  | 'CONCLUIDA'
  | 'CANCELADA';
export type StatusRma =
  | 'AUTORIZADA'
  | 'AGUARDANDO_RECEBIMENTO'
  | 'RECEBIDA_PARCIAL'
  | 'RECEBIDA'
  | 'EM_INSPECAO'
  | 'CONCLUIDA'
  | 'CANCELADA';

export interface EventoQualidade {
  id: number;
  tipo: string;
  descricao: string;
  status_anterior: string;
  status_novo: string;
  registrado_por_nome: string;
  registrado_em: string;
}

export interface AcaoCorretiva {
  id: number;
  rnc: number;
  rnc_numero: string;
  tipo: string;
  tipo_label: string;
  descricao: string;
  responsavel: string;
  prazo: string | null;
  status: string;
  status_label: string;
  concluida_em: string | null;
  eficacia: string;
  eficacia_label: string;
  verificada_em: string | null;
  verificada_por_nome: string;
  observacao_verificacao: string;
  vencida: boolean;
  criado_em: string;
  atualizado_em: string;
}

export interface RegistroNaoConformidade {
  id: number;
  numero: string;
  empresa: number | null;
  empresa_nome: string;
  origem: OrigemRnc;
  origem_label: string;
  produto: number;
  produto_codigo: string;
  produto_descricao: string;
  quantidade_afetada: string;
  cliente: number | null;
  cliente_nome: string;
  cliente_cnpj_mascarado: string;
  fornecedor: number | null;
  fornecedor_nome: string;
  fornecedor_cnpj_mascarado: string;
  pedido_venda: number | null;
  pedido_venda_numero: string;
  item_pedido_venda: number | null;
  nfe_saida: number | null;
  nfe_saida_numero: string;
  nfe_entrada: number | null;
  nfe_entrada_numero: string;
  expedicao: number | null;
  expedicao_codigo: string;
  canhoto: number | null;
  certificado_qualidade: number | null;
  certificado_numero: string;
  corrida: number | null;
  corrida_numero: string;
  titulo: string;
  descricao: string;
  motivo: string;
  motivo_label: string;
  severidade: string;
  severidade_label: string;
  disposicao: string;
  disposicao_label: string;
  status: StatusRnc;
  status_label: string;
  responsavel: string;
  prazo_resolucao: string | null;
  atrasado: boolean;
  causa_raiz: string;
  concluida_em: string | null;
  cancelada_em: string | null;
  motivo_cancelamento: string;
  acoes_total: number;
  acoes_abertas: number;
  rmas_total: number;
  criado_por_nome: string;
  criado_em: string;
  atualizado_em: string;
  acoes: AcaoCorretiva[];
  eventos: EventoQualidade[];
}

export interface ItemRma {
  id: number;
  rma: number;
  produto: number;
  produto_codigo: string;
  produto_descricao: string;
  corrida_origem: number | null;
  corrida_origem_numero: string;
  quantidade_autorizada: string;
  quantidade_recebida: string;
  quantidade_pendente_recebimento: string;
  quantidade_em_quarentena: string;
  quantidade_estoque_bom: string;
  quantidade_retrabalho: string;
  quantidade_descartada: string;
  quantidade_devolvida_fornecedor: string;
  valor_unitario: string;
  valor_autorizado: string;
  valor_em_quarentena: string;
  corrida_quarentena: number | null;
  corrida_quarentena_numero: string;
  inspecionado_em: string | null;
  inspecionado_por_nome: string;
  observacao_inspecao: string;
}

export interface AutorizacaoDevolucao {
  id: number;
  numero: string;
  empresa: number | null;
  empresa_nome: string;
  rnc: number | null;
  rnc_numero: string;
  tipo: string;
  tipo_label: string;
  cliente: number | null;
  cliente_nome: string;
  cliente_cnpj_mascarado: string;
  fornecedor: number | null;
  fornecedor_nome: string;
  fornecedor_cnpj_mascarado: string;
  pedido_venda: number | null;
  pedido_venda_numero: string;
  nfe_saida: number | null;
  nfe_saida_numero: string;
  nfe_entrada: number | null;
  expedicao: number | null;
  status: StatusRma;
  status_label: string;
  validade_autorizacao: string | null;
  deposito_quarentena: number | null;
  deposito_quarentena_nome: string;
  localizacao_quarentena: number | null;
  localizacao_quarentena_codigo: string;
  compensacao_tipo: string;
  compensacao_label: string;
  valor_credito: string;
  compensacao_observacao: string;
  compensacao_registrada_em: string | null;
  ressarcimento_status: string;
  ressarcimento_label: string;
  valor_ressarcimento: string;
  responsavel: string;
  observacao: string;
  concluida_em: string | null;
  cancelada_em: string | null;
  motivo_cancelamento: string;
  itens_total: number;
  quantidade_autorizada_total: string;
  quantidade_recebida_total: string;
  quantidade_em_quarentena_total: string;
  valor_em_quarentena_total: string;
  criado_por_nome: string;
  criado_em: string;
  atualizado_em: string;
  itens: ItemRma[];
  eventos: EventoQualidade[];
}

export interface GrupoPainelQualidade {
  chave: string;
  rotulo: string;
  total: number;
  abertos: number;
}

export interface PainelRncRma {
  empresa_id: number | null;
  gerado_em: string;
  kpis: {
    rnc_abertos: number;
    rnc_criticos: number;
    rnc_atrasados: number;
    rnc_concluidos_mes: number;
    tempo_medio_resolucao_dias: string;
    rma_abertos: number;
    quantidade_em_quarentena: string;
    valor_em_quarentena: string;
    valor_credito_aberto: string;
    ressarcimento_pendente: string;
    acoes_abertas: number;
    acoes_vencidas: number;
    acoes_eficacia_pendente: number;
  };
  por_fornecedor: GrupoPainelQualidade[];
  por_cliente: GrupoPainelQualidade[];
  por_produto: GrupoPainelQualidade[];
  por_motivo: GrupoPainelQualidade[];
  por_origem: GrupoPainelQualidade[];
  por_severidade_abertos: GrupoPainelQualidade[];
  proximos_prazos: Array<{
    id: number;
    numero: string;
    titulo: string;
    produto_descricao: string;
    origem: string;
    origem_label: string;
    severidade: string;
    severidade_label: string;
    status: string;
    status_label: string;
    prazo_resolucao: string | null;
    atrasado: boolean;
  }>;
  acoes_proximas: Array<{
    id: number;
    rnc_id: number;
    rnc_numero: string;
    tipo: string;
    tipo_label: string;
    descricao: string;
    responsavel: string;
    prazo: string | null;
    status: string;
    status_label: string;
    vencida: boolean;
  }>;
  rmas_recentes: Array<{
    id: number;
    numero: string;
    tipo: string;
    tipo_label: string;
    cliente_nome: string;
    fornecedor_nome: string;
    status: string;
    status_label: string;
    valor_credito: string;
    criado_em: string | null;
  }>;
}
