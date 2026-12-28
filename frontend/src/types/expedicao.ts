export const TIPOS_OPERACAO_EXPEDICAO = [
  'ESTOQUE_PROPRIO',
  'RETIRADA_FORNECEDOR',
  'ENTREGA_DIRETA_FORNECEDOR_CLIENTE',
  'RETIRADA_FORNECEDOR_TRANSPORTADORA',
  'MISTO',
  'OUTROS',
] as const;

export type TipoOperacaoExpedicao = (typeof TIPOS_OPERACAO_EXPEDICAO)[number];

export const STATUS_EXPEDICAO = [
  'RASCUNHO',
  'AGUARDANDO_SEPARACAO',
  'AGUARDANDO_RETIRADA_FORNECEDOR',
  'MOTORISTA_ENVIADO',
  'CHEGOU_LOCAL',
  'RETIRADO_FORNECEDOR',
  'EM_TRANSITO',
  'ENTREGUE_TRANSPORTADORA',
  'ENTREGUE_CLIENTE',
  'OCORRENCIA',
  'CANCELADO',
] as const;

export type StatusExpedicao = (typeof STATUS_EXPEDICAO)[number];

export type ExpedicaoItem = {
  id: number;
  codigo: string;
  tipo_operacao: TipoOperacaoExpedicao;
  tipo_operacao_label: string;
  status: StatusExpedicao;
  status_label: string;
  transicoes_permitidas?: StatusExpedicao[];
  cliente: number | null;
  cliente_nome: string;
  fornecedor: number | null;
  fornecedor_nome: string;
  transportadora: number | null;
  transportadora_nome: string;
  motorista_nome: string;
  motorista_documento: string;
  telefone_motorista: string;
  placa_veiculo: string;
  motorista_usuario?: number | null;
  motorista_usuario_nome?: string;
  destino_tipo?: DestinoExpedicao | '';
  destino_tipo_label?: string;
  rota_data?: string | null;
  rota_ordem?: number;
  saiu_em?: string | null;
  chegou_em?: string | null;
  nfe_entregue_em?: string | null;
  volumes: number;
  peso_bruto: string | null;
  peso_liquido: string | null;
  data_prevista_retirada: string | null;
  data_prevista_entrega: string | null;
  data_hora_retirada_real: string | null;
  data_hora_entrega_real: string | null;
  observacoes: string;
  ocorrencia_descricao: string;
  pedido_venda: number | null;
  pedido_venda_numero: string;
  pedido_compra: number | null;
  pedido_compra_numero: string;
  faturamento: number | null;
  faturamento_numero: string;
  nfe_saida: number | null;
  nfe_saida_numero: string;
  nfe_saida_chave_acesso?: string;
  nfe_saida_status?: string;
  nfe_saida_autorizada?: boolean;
  nfe_saida_numeracao_volumes?: string;
  nfe_saida_modalidade_frete?: string;
  alocacao_atendimento: number | null;
  nfe_entrada: number | null;
  nfe_entrada_numero?: string;
  cte_entrada: number | null;
  cte_entrada_numero?: string;
  pedido_cliente_numero?: string;
  itens_total?: number;
  itens_conferidos?: number;
  itens_pendentes?: number;
  recebedor_nome?: string;
  recebedor_documento?: string;
  canhoto_observacao?: string;
  canhoto_registrado_em?: string | null;
  canhoto_registrado_por?: number | null;
  canhoto_registrado_por_nome?: string;
  canhoto_arquivo_nome?: string;
  canhoto_arquivo_url?: string;
  possui_canhoto?: boolean;
  em_atraso?: boolean;
  criado_em: string;
  atualizado_em: string;
};

export type ExpedicaoResumo = {
  total: number;
  aguardando_separacao: number;
  aguardando_retirada_fornecedor: number;
  motorista_enviado: number;
  em_transito: number;
  entregue_cliente: number;
  ocorrencia: number;
  cancelado: number;
  atrasadas?: number;
  rota_hoje?: number;
  coletas_hoje?: number;
  entregues_hoje?: number;
  canhotos_pendentes?: number;
  sem_motorista?: number;
  chegou_local?: number;
  entregue_transportadora?: number;
  por_status?: Record<string, number>;
};

export type ExpedicaoListResponse = {
  count: number;
  page: number;
  page_size: number;
  total_pages: number;
  next: string | null;
  previous: string | null;
  results: ExpedicaoItem[];
  resumo?: ExpedicaoResumo;
};

export type ExpedicaoEvento = {
  id: number;
  expedicao_id: number;
  tipo: string;
  tipo_label: string;
  status_anterior: string;
  status_novo: string;
  descricao: string;
  dados: Record<string, unknown>;
  usuario_id: number | null;
  usuario_nome: string;
  criado_em: string;
};

export type ExpedicaoVinculoOpcao = {
  id: number;
  titulo: string;
  subtitulo: string;
};

export type ItemExpedicao = {
  id: number;
  expedicao_id: number;
  produto: number | null;
  item_nf_saida: number | null;
  item_pedido_venda: number | null;
  item_pedido_compra?: number | null;
  alocacao_atendimento: number | null;
  codigo_produto: string;
  descricao: string;
  unidade: string;
  lote_corrida: string;
  pedido_cliente_numero: string;
  pedido_cliente_item: string;
  quantidade_prevista: string;
  quantidade_separada: string;
  conferido: boolean;
  conferido_em: string | null;
  conferido_por_id: number | null;
  conferido_por_nome: string;
  divergencia_separacao_motivo?: string;
  quantidade_motorista?: string;
  motorista_conferido?: boolean;
  motorista_conferido_em?: string | null;
  motorista_conferido_por_id?: number | null;
  motorista_conferido_por_nome?: string;
  divergencia_motorista_motivo?: string;
  observacao: string;
  criado_em: string;
  atualizado_em: string;
};

export type ItemExpedicaoResumo = {
  total: number;
  conferidos: number;
  pendentes: number;
  pronto_para_transito: boolean;
  motorista_conferidos?: number;
  motorista_pendentes?: number;
  divergencias?: number;
};

export type ItemExpedicaoListResponse = {
  results: ItemExpedicao[];
  resumo: ItemExpedicaoResumo;
};

export type ItemExpedicaoPayload = {
  produto?: number | null;
  codigo_produto?: string;
  descricao?: string;
  unidade?: string;
  lote_corrida?: string;
  quantidade_prevista?: string | number;
  quantidade_separada?: string | number;
  conferido?: boolean;
  divergencia_separacao_motivo?: string;
  observacao?: string;
};

export type CarregarItensOrigemResponse = ItemExpedicaoListResponse & {
  origem: 'nfe_saida' | 'pedido_venda' | 'alocacao_atendimento';
  criados: number;
  ignorados: number;
  total_itens: number;
};

export type ConferirTodosItensResponse = ItemExpedicaoListResponse & {
  conferidos_lote: number;
  total_itens: number;
};

export type ExpedicaoCanhotoPayload = {
  recebedor_nome: string;
  recebedor_documento?: string;
  canhoto_observacao?: string;
  data_hora_entrega_real?: string | null;
  marcar_entregue?: boolean;
  canhoto_arquivo?: File | null;
};

export type TipoVinculoExpedicao =
  | 'pedido_venda'
  | 'pedido_compra'
  | 'faturamento'
  | 'alocacao_atendimento'
  | 'nfe_saida'
  | 'nfe_entrada'
  | 'cte_entrada';

export type ExpedicaoPrefillOrigem = {
  tipo_operacao_sugerido: TipoOperacaoExpedicao;
  cliente: number | null;
  cliente_nome: string;
  fornecedor: number | null;
  fornecedor_nome: string;
  transportadora: number | null;
  transportadora_nome: string;
  placa_veiculo: string;
  motorista_usuario?: number | null;
  motorista_usuario_nome?: string;
  destino_tipo?: DestinoExpedicao | '';
  destino_tipo_label?: string;
  rota_data?: string | null;
  rota_ordem?: number;
  saiu_em?: string | null;
  chegou_em?: string | null;
  nfe_entregue_em?: string | null;
  volumes: number;
  peso_bruto: string | null;
  peso_liquido: string | null;
  pedido_venda: number | null;
  pedido_venda_numero: string;
  pedido_compra: number | null;
  pedido_compra_numero: string;
  faturamento: number | null;
  faturamento_numero: string;
  nfe_saida: number | null;
  nfe_saida_numero: string;
  nfe_saida_chave_acesso?: string;
  nfe_saida_status?: string;
  nfe_saida_autorizada?: boolean;
  nfe_saida_numeracao_volumes?: string;
  nfe_saida_modalidade_frete?: string;
  alocacao_atendimento: number | null;
  nfe_entrada: number | null;
  nfe_entrada_numero: string;
  cte_entrada: number | null;
  cte_entrada_numero: string;
  pedido_cliente_numero: string;
  expedicoes_existentes: Array<{
    id: number;
    codigo: string;
    status: StatusExpedicao;
    status_label: string;
  }>;
};

export type ExpedicaoPayload = Partial<
  Omit<
    ExpedicaoItem,
    | 'id'
    | 'codigo'
    | 'tipo_operacao_label'
    | 'status_label'
    | 'transicoes_permitidas'
    | 'nfe_entrada_numero'
    | 'nfe_saida_chave_acesso'
    | 'nfe_saida_status'
    | 'nfe_saida_autorizada'
    | 'nfe_saida_numeracao_volumes'
    | 'nfe_saida_modalidade_frete'
    | 'cte_entrada_numero'
    | 'pedido_cliente_numero'
    | 'itens_total'
    | 'itens_conferidos'
    | 'itens_pendentes'
    | 'recebedor_nome'
    | 'recebedor_documento'
    | 'canhoto_observacao'
    | 'canhoto_registrado_em'
    | 'canhoto_registrado_por'
    | 'canhoto_registrado_por_nome'
    | 'canhoto_arquivo_nome'
    | 'canhoto_arquivo_url'
    | 'possui_canhoto'
    | 'em_atraso'
    | 'criado_em'
    | 'atualizado_em'
  >
> & {
  tipo_operacao: TipoOperacaoExpedicao;
  status: StatusExpedicao;
};


export type DestinoExpedicao = 'CLIENTE' | 'TRANSPORTADORA' | 'FORNECEDOR';

export type ParadaRota = {
  id: number;
  codigo: string;
  empresa_id: number;
  empresa_nome: string;
  status: StatusExpedicao;
  status_label: string;
  destino_tipo: DestinoExpedicao;
  eh_coleta: boolean;
  destino_nome: string;
  endereco: string;
  endereco_completo?: boolean;
  destino_latitude?: string;
  destino_longitude?: string;
  /** endereco = localizado; bairro/estimativa = ordem aproximada. */
  fonte_localizacao?: string;
  bairro?: string;
  cidade: string;
  uf: string;
  cep: string;
  telefone: string;
  contato: string;
  cliente_nome: string;
  fornecedor_nome: string;
  transportadora_nome: string;
  motorista_usuario: number | null;
  motorista_nome: string;
  placa_veiculo: string;
  volumes: number;
  peso_bruto: string | null;
  rota_data: string | null;
  rota_ordem: number;
  saiu_em: string | null;
  chegou_em: string | null;
  data_hora_entrega_real: string | null;
  pedido_compra_numero: string;
  pedido_venda_numero: string;
  nfe_saida_numero: string;
  nfe_entregue_em: string | null;
  observacoes: string;
  ocorrencia_descricao: string;
  itens_total: number;
  itens_conferidos: number;
  itens_motorista_conferidos?: number;
  divergencias?: number;
  conferencia_separacao?: ResumoConferencia;
  conferencia_motorista?: ResumoConferencia;
  itens: ItemParadaRota[];
};

export type ResumoConferencia = {
  conferidos: number;
  total: number;
  por_nome: string;
  em: string | null;
};

export type ItemParadaRota = {
  id: number;
  descricao: string;
  quantidade_prevista: string;
  quantidade_separada: string;
  quantidade_motorista: string;
  unidade: string;
  lote_corrida: string;
  conferido: boolean;
  conferido_por_nome: string;
  conferido_em: string | null;
  divergencia_separacao_motivo: string;
  motorista_conferido: boolean;
  motorista_conferido_por_nome: string;
  motorista_conferido_em: string | null;
  divergencia_motorista_motivo: string;
};

export type DocumentoDisponivelNota = {
  id: number;
  numero: string;
  cliente_nome: string;
  transportadora_nome: string;
  data: string | null;
  ja_na_rota: boolean;
  motorista_nome: string;
};

export type DocumentoDisponivelColeta = {
  id: number;
  numero: string;
  fornecedor_nome: string;
  data: string | null;
  ja_na_rota: boolean;
  motorista_nome: string;
};

export type DocumentosDisponiveis = {
  notas: DocumentoDisponivelNota[];
  pedidos_compra: DocumentoDisponivelColeta[];
};

export type EmpresaSaidaRota = {
  id: number;
  nome: string;
  endereco: string;
  endereco_completo: boolean;
  bairro: string;
  cidade: string;
  uf: string;
  cep: string;
  latitude: string;
  longitude: string;
  fonte: string;
};

export type RotaMotorista = {
  data: string;
  eh_motorista?: boolean;
  usuario_id?: number;
  motorista: string;
  total_paradas: number;
  concluidas: number;
  pendentes: number;
  coletas: number;
  entregas: number;
  paradas: ParadaRota[];
  /** Empresa de onde a rota sai e para onde volta (null = paradas de empresas diferentes). */
  empresa_saida?: EmpresaSaidaRota | null;
};

export type OpcaoMotorista = { id: number; nome: string; username: string; perfil_motorista?: boolean };


export type ItemDespesaRota = {
  id: number;
  tipo: 'pedagio' | 'abastecimento' | 'quilometragem';
  motorista_id: number;
  motorista_nome: string;
  empresa_id: number | null;
  placa: string;
  rota_data: string;
  ocorrido_em: string;
  feito_sem_internet: boolean;
  observacao: string;
  expedicao_id: number | null;
  parada_destino: string;
  tem_comprovante: boolean;
  valor?: string;
  praca_local?: string;
  forma_pagamento?: string;
  forma_pagamento_label?: string;
  litros?: string;
  preco_litro?: string | null;
  tipo_combustivel?: string;
  tipo_combustivel_label?: string;
  posto?: string;
  odometro_km?: string | null;
  momento?: 'INICIO' | 'FIM';
  momento_label?: string;
  km?: string;
  confirmado_diferente?: boolean;
  /** Registro ainda guardado no aparelho, aguardando internet. */
  aguardando_internet?: boolean;
};

export type KmRodadosDia = {
  rota_data: string;
  motorista_id: number;
  motorista_nome: string;
  placa: string;
  km_inicio: string | null;
  km_fim: string | null;
  km_rodados: string | null;
  conferir: boolean;
};

export type DespesasRota = {
  eh_motorista: boolean;
  pedagios: ItemDespesaRota[];
  abastecimentos: ItemDespesaRota[];
  quilometragens: ItemDespesaRota[];
  km_rodados: KmRodadosDia[];
  totais: {
    pedagios_valor: string;
    pedagios_qtd: number;
    abastecimentos_valor: string;
    abastecimentos_qtd: number;
    litros: string;
    km_rodados_total: string;
  };
};

export type MelhorRotaPreparada = {
  ok: boolean;
  empresa_saida: EmpresaSaidaRota;
  paradas: ParadaRota[];
  ids_antes: number[];
  ids_sugeridos: number[];
  ids_ordem_completa: number[];
  km_antes: number;
  km_depois: number;
  sem_localizacao: number[];
  avisos: string[];
};
