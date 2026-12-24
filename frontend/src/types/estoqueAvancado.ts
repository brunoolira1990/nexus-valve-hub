/** Estoque avancado (Onda 2, Modulo 7). */

export interface PainelEstoqueAvancadoKpis {
  valor_estoque_custo: string;
  valor_estoque_venda: string;
  produtos_com_saldo: number;
  linhas_saldo_corrida: number;
  abaixo_ponto_pedido: number;
  acima_maximo: number;
  saldo_negativo: number;
  sem_giro_365_dias: number;
  reservas_ativas: number;
  valor_reservado_custo: string;
  inventarios_abertos: number;
  divergencias_pendentes: number;
  idade_media_ponderada_dias: number | null;
  produtos_classe_a: number;
}

export interface ProdutoEstoqueAvancado {
  produto_id: number;
  codigo: string;
  descricao: string;
  unidade: string;
  saldo_fisico: string;
  reservado: string;
  comprometido_atendimento: string;
  disponivel: string;
  estoque_minimo: string;
  estoque_maximo: string;
  ponto_pedido: string;
  lead_time_dias: number;
  valor_custo: string;
  classe_abc: string;
  participacao_pct: string;
  participacao_acumulada_pct: string;
  corridas: number;
  ultimo_recebimento: string | null;
  saidas_90_dias: string;
  giro_anual: string | null;
  cobertura_dias: number | null;
  situacao: 'normal' | 'reposicao' | 'acima_maximo' | 'saldo_negativo' | 'sem_giro';
  sugestao_compra: string;
  deposito_padrao: string;
  localizacao_padrao: string;
}

export interface PainelEstoqueAvancado {
  empresa_id: number | null;
  gerado_em: string;
  kpis: PainelEstoqueAvancadoKpis;
  curva_abc_resumo: Array<{
    classe: string;
    produtos: number;
    valor_custo: string;
    participacao_pct: string;
  }>;
  idade_estoque: Array<{
    faixa: string;
    rotulo: string;
    valor_custo: string;
    produtos: number;
  }>;
  saldos_por_deposito: Array<{
    deposito_id: number | null;
    deposito: string;
    empresa_id: number | null;
    empresa: string;
    linhas_saldo: number;
    produtos: number;
    localizacoes: string[];
    valor_custo: string;
  }>;
  alertas_reposicao: ProdutoEstoqueAvancado[];
  curva_abc: ProdutoEstoqueAvancado[];
  sem_giro: ProdutoEstoqueAvancado[];
}

export interface DepositoEstoque {
  id: number;
  empresa: number;
  empresa_nome: string;
  codigo: string;
  nome: string;
  endereco: string;
  ativo: boolean;
  localizacoes_count: number;
}

export interface LocalizacaoEstoque {
  id: number;
  deposito: number;
  deposito_codigo: string;
  deposito_nome: string;
  empresa: number;
  codigo: string;
  descricao: string;
  ativo: boolean;
}

export interface ParametroEstoqueProduto {
  id: number;
  empresa: number;
  produto: number;
  produto_codigo: string;
  produto_descricao: string;
  produto_estoque_minimo_legado: string;
  deposito_padrao: number | null;
  deposito_padrao_nome: string;
  localizacao_padrao: number | null;
  localizacao_padrao_codigo: string;
  estoque_minimo: string | null;
  estoque_maximo: string | null;
  ponto_pedido: string | null;
  lead_time_dias: number;
  lote_compra: string | null;
  ativo: boolean;
  disponivel: {
    saldo_fisico: string;
    reservado: string;
    comprometido_atendimento: string;
    disponivel: string;
  };
}

export type StatusReservaEstoque = 'ATIVA' | 'CONSUMIDA' | 'CANCELADA' | 'EXPIRADA';

export interface ReservaEstoque {
  id: number;
  empresa: number | null;
  produto: number;
  produto_codigo: string;
  produto_descricao: string;
  corrida: number | null;
  corrida_numero: string;
  deposito: number | null;
  deposito_nome: string;
  pedido_venda: number | null;
  pedido_venda_numero: string;
  item_pedido_venda: number | null;
  cliente: number | null;
  cliente_nome: string;
  quantidade: string;
  status: StatusReservaEstoque;
  status_label: string;
  validade: string | null;
  observacao: string;
  criado_por_nome: string;
  criado_em: string;
  encerrado_em: string | null;
}

export interface ResumoReservasEstoque {
  ativas: number;
  consumidas: number;
  canceladas: number;
  expiradas: number;
  total: number;
}

export type StatusInventarioEstoque = 'ABERTO' | 'EM_CONTAGEM' | 'CONCLUIDO' | 'CANCELADO';

export interface InventarioEstoque {
  id: number;
  empresa: number | null;
  deposito: number | null;
  deposito_nome: string;
  titulo: string;
  status: StatusInventarioEstoque;
  status_label: string;
  data_contagem: string | null;
  responsavel: string;
  observacao: string;
  itens_total: number;
  itens_contados: number;
  divergencias: number;
  ajustes_aplicados_em: string | null;
  criado_por_nome: string;
  criado_em: string;
  concluido_em: string | null;
}

export interface ItemInventarioEstoque {
  id: number;
  inventario: number;
  produto: number;
  produto_codigo: string;
  produto_descricao: string;
  corrida: number | null;
  corrida_numero: string;
  localizacao: number | null;
  localizacao_codigo: string;
  saldo_sistema: string;
  quantidade_contada: string | null;
  divergencia: string | null;
  observacao: string;
  contado_em: string | null;
  contado_por_nome: string;
}

export interface ResumoInventariosEstoque {
  abertos: number;
  em_contagem: number;
  concluidos: number;
  cancelados: number;
  total: number;
}

export interface MovimentacaoEstoqueManual {
  id: number;
  empresa: number | null;
  produto: number;
  produto_codigo: string;
  produto_descricao: string;
  corrida: number | null;
  corrida_numero: string;
  deposito: number | null;
  deposito_nome: string;
  localizacao: number | null;
  localizacao_codigo: string;
  inventario: number | null;
  tipo: string;
  tipo_label: string;
  quantidade_assinada: string;
  saldo_antes: string | null;
  saldo_depois: string | null;
  motivo: string;
  criado_por_nome: string;
  criado_em: string;
}
