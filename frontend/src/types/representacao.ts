export type ContatoRepresentadaTipo =
  | 'COMERCIAL'
  | 'FINANCEIRO'
  | 'FISCAL'
  | 'FATURAMENTO'
  | 'OUTRO';

export interface FilialRepresentadaAutorizada {
  id: number;
  representada: number;
  identificacao: string;
  razao_social: string;
  cnpj: string;
  ie: string;
  cidade: string;
  uf: string;
  ativo: boolean;
  observacoes: string;
  criado_em?: string;
  atualizado_em?: string;
}

export interface ContatoRepresentada {
  id: number;
  representada: number;
  tipo: ContatoRepresentadaTipo;
  tipo_label?: string;
  nome: string;
  cargo: string;
  telefone: string;
  celular: string;
  email: string;
  principal: boolean;
  recebe_fechamento: boolean;
  recebe_nfse: boolean;
  ativo: boolean;
  criado_em?: string;
  atualizado_em?: string;
}

export interface EmpresaRepresentada {
  id: number;
  razao_social: string;
  nome_fantasia: string;
  cnpj: string;
  ie: string;
  inscricao_municipal: string;
  cnae: string;
  regime_tributario: string;
  logradouro: string;
  numero: string;
  complemento: string;
  bairro: string;
  cidade: string;
  codigo_municipio_ibge: string;
  uf: string;
  cep: string;
  telefone: string;
  telefone_alternativo: string;
  email_comercial: string;
  email_financeiro: string;
  email_fiscal: string;
  contato_responsavel: string;
  fornecedor_vinculado: number | null;
  fornecedor_vinculado_nome?: string;
  cliente_faturamento: number | null;
  cliente_faturamento_nome?: string;
  ativo: boolean;
  observacoes: string;
  total_filiais_autorizadas?: number;
  total_contratos?: number;
  filiais_autorizadas?: FilialRepresentadaAutorizada[];
  contatos?: ContatoRepresentada[];
  criado_em?: string;
  atualizado_em?: string;
}

export type ContratoRepresentacaoStatus = 'RASCUNHO' | 'ATIVO' | 'SUSPENSO' | 'ENCERRADO';
export type ContratoVersaoStatus = 'RASCUNHO' | 'VIGENTE' | 'SUBSTITUIDA' | 'ENCERRADA' | 'CANCELADA';
export type TomadorNfseModo = 'REPRESENTADA' | 'TOMADOR_CONTRATUAL_CUSTOMIZADO';
export type TipoFatoGerador = 'FATURAMENTO' | 'LIQUIDACAO_CLIENTE' | 'MISTO' | '';
export type ReferenciaVigencia = 'DATA_PEDIDO' | 'DATA_FATURAMENTO';
export type BaseCalculoComissao =
  | 'VALOR_PRODUTOS'
  | 'VALOR_TOTAL_NF'
  | 'VALOR_LIQUIDO_SEM_IPI'
  | 'VALOR_LIQUIDO_SEM_IMPOSTOS'
  | 'FORMULA_CUSTOMIZADA'
  | '';
export type PeriodicidadeFechamento = 'MENSAL' | 'QUINZENAL' | 'SEMANAL' | 'PERSONALIZADA' | '';
export type TipoRegraVencimento =
  | 'DIAS_APOS_FECHAMENTO'
  | 'DIAS_APOS_NFSE'
  | 'DIA_FIXO_MES_SEGUINTE'
  | 'DIA_FIXO_MES_ATUAL'
  | 'PERSONALIZADO'
  | '';
export type RegraEstornoDevolucao = 'INTEGRAL' | 'PROPORCIONAL' | 'MANUAL_REVISAO' | '';
export type RegraCancelamentoPosFechamento =
  | 'COMPENSAR_PROXIMO_FECHAMENTO'
  | 'GERAR_DEBITO_AVULSO'
  | 'MANUAL'
  | '';

export interface TomadorNfseResolvido {
  modo: TomadorNfseModo;
  origem: string;
  representada_id?: number;
  razao_social: string;
  nome_fantasia?: string;
  cnpj: string;
  inscricao_municipal?: string;
  email_fiscal?: string;
  endereco?: Record<string, string>;
  cliente_faturamento_erp_id?: number | null;
}

export interface RegraComissaoFaixa {
  id: number;
  contrato_versao: number;
  prioridade: number;
  descricao: string;
  desconto_min_percentual: string | null;
  desconto_max_percentual: string | null;
  valor_minimo: string | null;
  valor_maximo: string | null;
  familia_produto: number | null;
  familia_produto_nome?: string;
  ncm_prefixo: string;
  uf_destino: string;
  cliente_especifico: number | null;
  cliente_especifico_nome?: string;
  aliquota_comissao: string;
  ativo: boolean;
  criado_em?: string;
  atualizado_em?: string;
}

export interface ContratoRepresentacaoVersao {
  id: number;
  contrato: number;
  versao: number;
  vigencia_inicio: string;
  vigencia_fim: string | null;
  status: ContratoVersaoStatus;
  status_label?: string;
  eh_editavel: boolean;
  tomador_nfse_modo: TomadorNfseModo;
  tomador_nfse_modo_label?: string;
  tomador_custom_razao_social: string;
  tomador_custom_cnpj: string;
  tomador_custom_im: string;
  tomador_custom_email_fiscal: string;
  tomador_custom_endereco_json: Record<string, string>;
  tomador_custom_cliente_erp: number | null;
  tomador_nfse_resolvido?: TomadorNfseResolvido;
  tipo_fato_gerador: TipoFatoGerador;
  referencia_vigencia_regra: ReferenciaVigencia;
  base_calculo_comissao: BaseCalculoComissao;
  incluir_ipi: boolean;
  incluir_icms_st: boolean;
  incluir_frete: boolean;
  incluir_seguro: boolean;
  incluir_outras_despesas: boolean;
  abater_desconto: boolean;
  abater_icms: boolean;
  abater_pis_cofins: boolean;
  abater_ibs_cbs: boolean;
  aliquota_comissao_padrao: string | null;
  periodicidade_fechamento: PeriodicidadeFechamento;
  dia_corte_fechamento: number | null;
  dia_fechamento: number | null;
  tipo_regra_vencimento: TipoRegraVencimento;
  prazo_vencimento_dias: number | null;
  dia_fixo_pagamento: number | null;
  ajustar_dia_util: boolean;
  regra_calendario_json: Record<string, unknown>;
  regra_estorno_devolucao: RegraEstornoDevolucao;
  regra_cancelamento_pos_fechamento: RegraCancelamentoPosFechamento;
  exige_nfse_para_pagamento: boolean;
  regras_extras_json: Record<string, unknown>;
  observacoes: string;
  faixas_comissao?: RegraComissaoFaixa[];
  ativado_em?: string | null;
  ativado_por?: number | null;
  encerrado_em?: string | null;
  encerrado_por?: number | null;
  criado_em?: string;
  atualizado_em?: string;
}

export interface PaisCadastro {
  id: number;
  nome: string;
  codigo_iso: string;
  codigo_ibge: string;
  ativo: boolean;
  total_estados: number;
}

export interface EstadoCadastro {
  id: number;
  pais: number;
  pais_nome: string;
  nome: string;
  sigla: string;
  regiao?: string;
  codigo_ibge: string;
  ativo: boolean;
}

export interface ContratoVersaoVigenteResumo {
  id: number;
  versao: number;
  vigencia_inicio: string | null;
  vigencia_fim: string | null;
  aliquota_comissao_padrao: string | null;
  base_calculo_comissao: string;
  periodicidade_fechamento: string;
  tipo_regra_vencimento: string;
  dia_fixo_pagamento: number | null;
  exige_nfse_para_pagamento: boolean;
}

export interface AnexoContratoRepresentacao {
  id: number;
  contrato: number;
  tipo: 'CONTRATO_ASSINADO' | 'ADITIVO' | 'OUTRO';
  tipo_label?: string;
  descricao: string;
  arquivo_url: string;
  nome_original: string;
  tamanho_bytes: number;
  content_type: string;
  enviado_por_nome?: string;
  criado_em: string;
}

export interface ContratoRepresentacao {
  id: number;
  numero: string;
  empresa: number;
  empresa_nome?: string;
  representada: number;
  representada_nome?: string;
  representada_cnpj?: string;
  titulo: string;
  objeto?: string;
  territorio?: string;
  ufs_atendidas?: string[];
  exclusividade?: boolean;
  data_assinatura?: string | null;
  renovacao_automatica?: boolean;
  renovacao_prazo_meses?: number | null;
  aviso_previo_rescisao_dias?: number | null;
  condicoes_rescisao?: string;
  pais?: number | null;
  pais_nome?: string;
  estados?: number[];
  estados_detalhe?: Array<{ id: number; sigla: string; nome: string; pais: number }>;
  territorio_automatico?: string;
  territorio_nacional?: boolean;
  foro?: string;
  status: ContratoRepresentacaoStatus;
  status_label?: string;
  observacoes: string;
  versao_vigente_numero?: number | null;
  versao_vigente?: ContratoVersaoVigenteResumo | null;
  total_versoes?: number;
  total_anexos?: number;
  versoes?: ContratoRepresentacaoVersao[];
  anexos?: AnexoContratoRepresentacao[];
  criado_em?: string;
  atualizado_em?: string;
}

export interface ContratoTermosJuridicos {
  contrato: number;
  numero: string;
  titulo: string;
  aviso: string;
  clausulas: Array<{ titulo: string; texto: string }>;
  assinatura: string;
  texto: string;
}

export interface ContratosResumoRepresentacao {
  contratos_total: number;
  por_status: Record<string, number>;
  contratos_vigentes: number;
  versoes_vigentes: number;
  vencendo_90_dias: number;
  exclusivos: number;
  competencia_mes: string;
  comissao_mes: string;
  a_receber: string;
  vencido: string;
  proximo_pagamento: string | null;
  dias_pagamento: number[];
}

export interface ContratoVinculosRepresentacao {
  contrato: number;
  numero: string;
  fechamentos: Array<{
    id: number;
    numero: string;
    competencia_inicio: string;
    competencia_fim: string;
    valor_liquido_comissao: string;
    status: string;
  }>;
  nfses: Array<{
    id: number;
    numero_nfse: string;
    numero_rps: string;
    competencia: string;
    valor_servicos: string;
    valor_liquido_nfse: string;
    status: string;
    fechamento: number;
    fechamento_numero: string;
  }>;
  contas_receber: Array<{
    id: number;
    numero: string;
    data_vencimento: string;
    valor_aberto: string;
    status: string;
  }>;
}

export type PedidoRepresentacaoStatus =
  | 'RASCUNHO'
  | 'ENVIADO_REPRESENTADA'
  | 'CONFIRMADO'
  | 'PARCIALMENTE_FATURADO'
  | 'FATURADO'
  | 'CANCELADO'
  | 'ENCERRADO';

export interface ItemPedidoRepresentacao {
  id?: number;
  ordem: number;
  produto?: number | null;
  produto_codigo?: string;
  produto_nome?: string;
  codigo_item_representada: string;
  descricao: string;
  ncm: string;
  unidade: string;
  quantidade: string;
  quantidade_faturada?: string;
  quantidade_devolvida?: string;
  valor_unitario: string;
  desconto_percentual: string;
  valor_total?: string;
  aliquota_comissao_override: string | null;
  justificativa_override_comissao: string;
  observacoes: string;
}

export interface PedidoRepresentacaoHistorico {
  id: number;
  tipo_evento: string;
  tipo_evento_label: string;
  status_anterior: string;
  status_novo: string;
  descricao: string;
  motivo: string;
  dados_json: Record<string, unknown>;
  ator: number | null;
  ator_nome: string;
  criado_em: string;
}

export interface PedidoRepresentacao {
  id: number;
  numero: string;
  empresa: number;
  empresa_nome?: string;
  representada: number;
  representada_nome?: string;
  representada_cnpj?: string;
  contrato_versao: number | null;
  contrato_numero?: string;
  contrato_versao_numero?: number | null;
  cliente: number;
  cliente_nome?: string;
  cliente_cnpj?: string;
  vendedor: number | null;
  vendedor_nome?: string;
  colaborador_responsavel: number | null;
  numero_pedido_cliente: string;
  numero_pedido_representada: string;
  data_emissao: string;
  previsao_faturamento: string | null;
  condicao_pagamento_texto: string;
  valor_total_estimado: string;
  valor_faturado_acumulado: string;
  valor_cancelado_devolvido: string;
  status: PedidoRepresentacaoStatus;
  status_label?: string;
  pode_editar: boolean;
  total_itens?: number;
  motivo_cancelamento: string;
  enviado_em?: string | null;
  confirmado_em?: string | null;
  cancelado_em?: string | null;
  encerrado_em?: string | null;
  observacoes: string;
  itens?: ItemPedidoRepresentacao[];
  tomador_nfse_contrato?: TomadorNfseResolvido | null;
  criado_em?: string;
  atualizado_em?: string;
}

export type TipoDocumentoTerceiro =
  | 'NFE_FATURAMENTO'
  | 'NFE_DEVOLUCAO'
  | 'NFE_COMPLEMENTAR'
  | 'NFE_AJUSTE';

export type StatusFiscalTerceiro =
  | 'AUTORIZADA'
  | 'CANCELADA'
  | 'DEVOLVIDA_PARCIAL'
  | 'DEVOLVIDA_TOTAL'
  | 'DENEGADA'
  | 'INVALIDADA';

export type StatusValidacaoOperacionalXml =
  | 'VALIDO'
  | 'PENDENTE_AUTORIZACAO_EXCECAO'
  | 'EXCECAO_AUTORIZADA'
  | 'REJEITADO_OPERACIONAL';

export type StatusVinculacaoDocumento =
  | 'PENDENTE'
  | 'PARCIAL'
  | 'VINCULADA'
  | 'DIVERGENTE'
  | 'IGNORADA';

export interface ArquivoXmlRepresentacaoMeta {
  id: number;
  tipo_xml: string;
  nome_arquivo_original: string;
  mime_type: string;
  encoding_detectado: string;
  sha256: string;
  tamanho_bytes: number;
  chave_documento: string;
  enviado_por: number | null;
  enviado_por_nome: string;
  armazenado_em: string;
}

export interface ItemDocumentoFiscalTerceiro {
  id: number;
  n_item: number;
  c_prod: string;
  x_prod: string;
  ncm: string;
  cfop: string;
  u_com: string;
  q_com: string;
  v_un_com: string;
  v_prod: string;
  v_desc: string;
  v_frete: string;
  v_seg: string;
  v_outro: string;
  v_ipi: string;
  v_icms: string;
  v_icms_st: string;
  v_pis: string;
  v_cofins: string;
  v_ibs: string;
  v_cbs: string;
  x_ped: string;
  n_item_ped: string;
}

export interface VinculoFaturamentoRepresentacao {
  id: number;
  documento: number;
  item_documento: number | null;
  item_documento_n_item?: number | null;
  item_documento_descricao?: string;
  pedido: number;
  pedido_numero: string;
  pedido_status: PedidoRepresentacaoStatus;
  pedido_cliente_nome: string;
  item_pedido: number | null;
  item_pedido_descricao?: string;
  quantidade_vinculada: string;
  valor_vinculado: string;
  modo_vinculo: 'AUTOMATICO' | 'MANUAL';
  ativo: boolean;
  observacoes: string;
  vinculado_por: number | null;
  vinculado_por_nome: string;
  vinculado_em: string;
  atualizado_em: string;
}

export interface VinculoFaturamentoHistorico {
  id: number;
  vinculo: number | null;
  documento: number;
  pedido: number | null;
  pedido_numero: string;
  acao: 'CRIACAO' | 'ALTERACAO' | 'CORRECAO' | 'DESVINCULACAO';
  estado_anterior_json: Record<string, unknown>;
  estado_posterior_json: Record<string, unknown>;
  motivo: string;
  usuario: number | null;
  usuario_nome: string;
  criado_em: string;
}

export interface ValidacaoDivergenciaXml {
  codigo: string;
  severidade?: string;
  mensagem: string;
}

export interface DocumentoFiscalTerceiro {
  id: number;
  empresa: number;
  empresa_nome: string;
  representada: number | null;
  representada_nome: string;
  cliente: number | null;
  cliente_nome: string;
  tipo_documento: TipoDocumentoTerceiro;
  chave_acesso: string;
  numero: string;
  serie: string;
  modelo: string;
  data_emissao: string | null;
  natureza_operacao: string;
  finalidade_nfe: string;
  chave_referenciada: string;
  documento_referenciado: number | null;
  cnpj_emitente: string;
  razao_emitente: string;
  cnpj_destinatario: string;
  razao_destinatario: string;
  numero_pedido_xml: string;
  v_prod: string;
  v_nf: string;
  v_ipi: string;
  v_icms: string;
  v_icms_st: string;
  v_frete: string;
  v_desc: string;
  v_seg?: string;
  v_outro?: string;
  v_pis?: string;
  v_cofins?: string;
  v_ibs?: string;
  v_cbs?: string;
  status_fiscal: StatusFiscalTerceiro;
  status_validacao_operacional: StatusValidacaoOperacionalXml;
  status_vinculacao: StatusVinculacaoDocumento;
  valor_vinculado_total: string;
  apto_para_vinculacao: boolean;
  qtd_vinculos_ativos: number;
  sha256: string;
  nome_arquivo_original: string;
  importado_em: string;
  duplicatas_json?: Array<{ nDup: string; dVenc: string; vDup: string }>;
  validacoes_json?: {
    origem_match_representada?: string;
    divergencias?: ValidacaoDivergenciaXml[];
    alertas?: ValidacaoDivergenciaXml[];
  };
  excecao_categoria?: string;
  excecao_justificativa?: string;
  excecao_autorizada_por?: number | null;
  excecao_autorizada_por_nome?: string;
  excecao_autorizada_em?: string | null;
  observacoes?: string;
  arquivo_xml_meta?: ArquivoXmlRepresentacaoMeta;
  itens?: ItemDocumentoFiscalTerceiro[];
  vinculos_ativos?: VinculoFaturamentoRepresentacao[];
  qtd_eventos_fiscais?: number;
  qtd_eventos_comerciais?: number;
  qtd_eventos_financeiros?: number;
}

export interface LogImportacaoXmlRepresentacao {
  id: number;
  lote: number;
  arquivo_xml: number | null;
  nome_arquivo: string;
  sha256: string;
  chave_identificada: string;
  resultado:
    | 'IMPORTADO'
    | 'DUPLICADO_IGNORADO'
    | 'PENDENTE_EXCECAO'
    | 'EVENTO_PROCESSADO'
    | 'ERRO_VALIDACAO';
  mensagem: string;
  diagnostico_json: Record<string, unknown>;
  usuario: number | null;
  usuario_nome: string;
  criado_em: string;
}

export interface LoteImportacaoXmlRepresentacao {
  id: number;
  empresa: number;
  empresa_nome: string;
  representada: number | null;
  representada_nome: string;
  origem: string;
  total_arquivos: number;
  importados: number;
  duplicados: number;
  pendentes_excecao: number;
  erros: number;
  observacoes: string;
  importado_por: number | null;
  importado_por_nome: string;
  iniciado_em: string;
  finalizado_em: string | null;
  logs?: LogImportacaoXmlRepresentacao[];
}

export interface ResultadoImportacaoXmlItem {
  nome_arquivo: string;
  resultado: string;
  mensagem: string;
  chave_acesso?: string;
  documento_id?: number;
  evento_fiscal_id?: number;
  status_validacao_operacional?: StatusValidacaoOperacionalXml;
  divergencias?: ValidacaoDivergenciaXml[];
}

export interface RespostaImportacaoXmlLote {
  lote: LoteImportacaoXmlRepresentacao;
  resultados: ResultadoImportacaoXmlItem[];
}

export type TipoEventoFiscalTerceiro =
  | 'CANCELAMENTO_SEFAZ_110111'
  | 'CARTA_CORRECAO_110110'
  | 'NFE_DEVOLUCAO_VINCULADA'
  | 'NFE_COMPLEMENTAR_VINCULADA'
  | 'DENEGACAO_SEFAZ'
  | 'OUTRO_EVENTO_SEFAZ';

export interface EventoFiscalDocumentoTerceiro {
  id: number;
  documento: number;
  documento_numero: string;
  documento_chave: string;
  documento_correlato: number | null;
  documento_correlato_numero: string;
  documento_correlato_chave: string;
  representada_nome: string;
  arquivo_xml: number | null;
  tipo_evento_fiscal: TipoEventoFiscalTerceiro;
  codigo_tp_evento: string;
  protocolo_evento: string;
  id_evento: string;
  sequencial_evento: number;
  data_evento: string | null;
  descricao_oficial: string;
  justificativa_sefaz: string;
  valor_impacto_fiscal: string;
  processado_comissao: boolean;
  registrado_por: number | null;
  registrado_por_nome: string;
  criado_em: string;
}

export type TipoEventoComercialRepresentacao =
  | 'GLOSA_COMERCIAL'
  | 'AJUSTE_COMISSAO_CREDITO'
  | 'AJUSTE_COMISSAO_DEBITO'
  | 'DIVERGENCIA_OPERACIONAL'
  | 'CORRECAO_VINCULO'
  | 'AUTORIZACAO_EXCECAO_XML'
  | 'CONTESTACAO_REPRESENTADA'
  | 'RESOLUCAO_DIVERGENCIA';

export type StatusEventoComercial =
  | 'REGISTRADO'
  | 'PENDENTE_APROVACAO'
  | 'APROVADO'
  | 'REJEITADO'
  | 'ESTORNADO';

export interface EventoComercialRepresentacao {
  id: number;
  empresa: number;
  empresa_nome: string;
  representada: number | null;
  representada_nome: string;
  pedido: number | null;
  pedido_numero: string;
  documento: number | null;
  documento_numero: string;
  vinculo_faturamento: number | null;
  tipo_evento_comercial: TipoEventoComercialRepresentacao;
  categoria_motivo: string;
  justificativa: string;
  valor_base_impacto: string;
  valor_comissao_impacto: string;
  dados_antes_json: Record<string, unknown>;
  dados_depois_json: Record<string, unknown>;
  status: StatusEventoComercial;
  motivo_decisao: string;
  registrado_por: number | null;
  registrado_por_nome: string;
  aprovado_por: number | null;
  aprovado_por_nome: string;
  aprovado_em: string | null;
  criado_em: string;
  atualizado_em: string;
}

export type TipoEventoFinanceiroOperacao =
  | 'LIQUIDACAO_PARCELA_TOTAL'
  | 'LIQUIDACAO_PARCELA_PARCIAL'
  | 'ESTORNO_LIQUIDACAO'
  | 'INADIMPLENCIA_REGISTRADA'
  | 'RECUPERACAO_INADIMPLENCIA'
  | 'PRORROGACAO_VENCIMENTO';

export interface EventoFinanceiroOperacaoRepresentacao {
  id: number;
  empresa: number;
  empresa_nome: string;
  representada: number | null;
  representada_nome: string;
  documento: number;
  documento_numero: string;
  documento_chave: string;
  numero_parcela_duplicata: string;
  vencimento_duplicata: string | null;
  tipo_evento_financeiro: TipoEventoFinanceiroOperacao;
  data_evento_financeiro: string;
  valor_parcela_original: string;
  valor_liquidado: string;
  referencia_comprovante: string;
  observacoes: string;
  processado_comissao: boolean;
  chave_idempotencia: string;
  estornado: boolean;
  motivo_estorno: string;
  evento_origem: number | null;
  registrado_por: number | null;
  registrado_por_nome: string;
  criado_em: string;
}

export type TipoLancamentoComissao =
  | 'CREDITO_FATURAMENTO'
  | 'CREDITO_LIQUIDACAO'
  | 'ESTORNO_CANCELAMENTO'
  | 'ESTORNO_DEVOLUCAO'
  | 'ESTORNO_LIQUIDACAO'
  | 'AJUSTE_COMERCIAL_CREDITO'
  | 'AJUSTE_COMERCIAL_DEBITO'
  | 'GLOSA_COMERCIAL';

export type StatusLancamentoComissao =
  | 'APURADO'
  | 'AGUARDANDO_REVISAO'
  | 'EM_FECHAMENTO'
  | 'FECHADO'
  | 'ESTORNADO'
  | 'CANCELADO';

export interface LancamentoComissao {
  id: number;
  empresa: number;
  empresa_nome: string;
  representada: number;
  representada_nome: string;
  contrato_versao: number | null;
  contrato_numero: string;
  contrato_versao_numero: number | null;
  pedido: number | null;
  pedido_numero: string;
  documento: number | null;
  documento_numero: string;
  documento_chave: string;
  cliente_comprador_nome: string;
  vinculo_faturamento: number | null;
  evento_fiscal: number | null;
  evento_comercial: number | null;
  evento_financeiro: number | null;
  tipo_lancamento: TipoLancamentoComissao;
  tipo_lancamento_label: string;
  competencia_referencia: string;
  valor_base_calculo: string;
  aliquota_aplicada: string;
  valor_comissao: string;
  sinal: number;
  chave_idempotencia: string;
  memoria_calculo_json: Record<string, unknown>;
  status: StatusLancamentoComissao;
  status_label: string;
  observacoes: string;
  fechamento_ativo_id: number | null;
  fechamento_ativo_numero: string;
  criado_em: string;
  atualizado_em: string;
}

export interface ResultadoApuracaoPeriodo {
  dry_run: boolean;
  criados_count: number;
  existentes_count: number;
  criados: LancamentoComissao[];
  existentes: LancamentoComissao[];
  alertas: Array<{ codigo: string; mensagem: string; documento_id?: number }>;
}

export type StatusFechamentoComissao =
  | 'PREVIA'
  | 'EM_CONFERENCIA'
  | 'APROVADO_INTERNO'
  | 'ENVIADO_REPRESENTADA'
  | 'CONTESTADO'
  | 'FECHADO'
  | 'REABERTO'
  | 'CANCELADO';

export interface FechamentoComissaoItem {
  id: number;
  fechamento: number;
  lancamento: number;
  ativo: boolean;
  tipo_lancamento: TipoLancamentoComissao;
  tipo_lancamento_label: string;
  competencia_referencia: string;
  documento_id: number | null;
  documento_numero: string;
  documento_chave: string;
  cliente_comprador_nome: string;
  pedido_id: number | null;
  pedido_numero: string;
  sinal: number;
  valor_base_snapshot: string;
  aliquota_snapshot: string;
  valor_comissao_snapshot: string;
  memoria_snapshot_json: Record<string, unknown>;
  chave_idempotencia: string;
  incluido_em: string;
}

export interface FechamentoComissaoEvento {
  id: number;
  fechamento: number;
  tipo_evento: string;
  tipo_evento_label: string;
  status_anterior: string;
  status_novo: string;
  descricao: string;
  motivo: string;
  dados_json: Record<string, unknown>;
  ator: number | null;
  ator_nome: string;
  criado_em: string;
}

export interface FechamentoComissao {
  id: number;
  numero: string;
  empresa: number;
  empresa_nome: string;
  representada: number;
  representada_nome: string;
  representada_cnpj: string;
  contrato_versao: number | null;
  competencia_inicio: string;
  competencia_fim: string;
  data_corte: string | null;
  data_vencimento_prevista: string | null;
  total_base_calculo: string;
  total_creditos: string;
  total_estornos_fiscais: string;
  total_ajustes_comerciais: string;
  valor_liquido_comissao: string;
  status: StatusFechamentoComissao;
  status_label: string;
  versao_fechamento: number;
  esta_congelado: boolean;
  quantidade_itens: number;
  tomador_nfse_snapshot_json: Record<string, unknown>;
  snapshot_fechamento_json?: Record<string, unknown>;
  motivo_contestacao?: string;
  motivo_reabertura?: string;
  observacoes?: string;
  aprovado_em?: string | null;
  aprovado_por_nome?: string;
  enviado_em?: string | null;
  fechado_em?: string | null;
  fechado_por_nome?: string;
  reaberto_em?: string | null;
  reaberto_por_nome?: string;
  itens?: FechamentoComissaoItem[];
  eventos?: FechamentoComissaoEvento[];
  criado_em?: string;
  atualizado_em?: string;
}

export interface PreviaFechamentoComissao {
  empresa_id: number;
  representada_id: number;
  representada_nome: string;
  competencia_inicio: string;
  competencia_fim: string;
  contrato_versao_id: number | null;
  data_vencimento_prevista: string | null;
  tomador_nfse: Record<string, unknown>;
  totais: {
    total_base_calculo: string;
    total_creditos: string;
    total_estornos_fiscais: string;
    total_ajustes_comerciais: string;
    valor_liquido_comissao: string;
    quantidade_itens: number;
  };
  itens: Array<{
    origem: string;
    lancamento_id: number | null;
    tipo_lancamento: TipoLancamentoComissao;
    competencia_referencia: string;
    documento_numero: string;
    pedido_numero: string;
    valor_base_calculo: string;
    aliquota_aplicada: string;
    valor_comissao: string;
    chave_idempotencia: string;
    memoria_calculo_json: Record<string, unknown>;
  }>;
  alertas: Array<{ codigo: string; mensagem: string }>;
}

export type RegimeTributarioRep =
  | 'LUCRO_PRESUMIDO'
  | 'LUCRO_REAL'
  | 'SIMPLES_NACIONAL'
  | 'OUTRO';

export type CriterioMinimoRetencao = 'VALOR_RETIDO' | 'VALOR_SERVICO';

export interface ParametroTributarioRepresentacao {
  id: number;
  empresa: number;
  empresa_nome: string;
  representada: number | null;
  representada_nome: string;
  descricao: string;
  regime_tributario: RegimeTributarioRep;
  regime_tributario_label: string;
  vigencia_inicio: string;
  vigencia_fim: string | null;
  ativo: boolean;
  codigo_servico_lc116: string;
  codigo_tributacao_municipio: string;
  codigo_cnae: string;
  codigo_nbs: string;
  aliquota_iss: string | null;
  iss_retido_padrao: boolean;
  municipio_incidencia_ibge: string;
  exigibilidade_iss: string;
  aliquota_pis: string | null;
  aliquota_cofins: string | null;
  base_presuncao_irpj_percentual: string | null;
  aliquota_irpj: string | null;
  base_presuncao_csll_percentual: string | null;
  aliquota_csll: string | null;
  reter_irrf: boolean;
  aliquota_irrf: string | null;
  valor_minimo_retencao_irrf: string | null;
  criterio_minimo_irrf: CriterioMinimoRetencao;
  reter_pcc: boolean;
  aliquota_pis_retido: string | null;
  aliquota_cofins_retido: string | null;
  aliquota_csll_retido: string | null;
  valor_minimo_retencao_pcc: string | null;
  criterio_minimo_pcc: CriterioMinimoRetencao;
  reter_inss: boolean;
  aliquota_inss_retido: string | null;
  valor_minimo_retencao_inss: string | null;
  criterio_minimo_inss: CriterioMinimoRetencao;
  habilitar_ibs_cbs_servicos: boolean;
  cst_ibs_cbs_servico: string;
  classificacao_tributaria_ibs_cbs: string;
  aliquota_ibs_estadual: string | null;
  aliquota_ibs_municipal: string | null;
  aliquota_cbs: string | null;
  reducao_base_ibs_cbs_percentual: string | null;
  regras_ibs_cbs_json: Record<string, unknown>;
  observacoes: string;
  criado_em?: string;
  atualizado_em?: string;
}

export interface ResultadoSimulacaoTributaria {
  parametro_tributario_id: number;
  parametro_descricao: string;
  regime_tributario: RegimeTributarioRep;
  valor_servicos: string;
  valor_deducoes: string;
  base_calculo_iss: string;
  aliquota_iss: string;
  valor_iss: string;
  iss_retido: boolean;
  valor_irrf_retido: string;
  valor_pis_retido: string;
  valor_cofins_retido: string;
  valor_csll_retido: string;
  valor_inss_retido: string;
  total_retencoes: string;
  valor_ibs_estimado: string;
  valor_cbs_estimado: string;
  valor_liquido_nfse: string;
  memoria_tributaria: Record<string, unknown>;
}

export type ProvedorNfse =
  | 'MANUAL_EXTERNO'
  | 'PADRAO_NACIONAL_DPS'
  | 'ABRASF_MUNICIPAL'
  | 'PLUGAVEL_FUTURO';

export interface ConfiguracaoNfseEmpresa {
  id: number;
  empresa: number;
  empresa_nome: string;
  provedor_nfse: ProvedorNfse;
  provedor_nfse_label: string;
  ambiente: 'HOMOLOGACAO' | 'PRODUCAO';
  ambiente_label: string;
  padrao_layout: string;
  codigo_municipio_ibge: string;
  inscricao_municipal_prestador: string;
  usa_controle_rps_dps: boolean;
  serie_rps: string;
  proximo_numero_rps: number;
  template_discriminacao_padrao: string;
  parametros_provedor_json: Record<string, unknown>;
  ativo: boolean;
}

export type StatusNfseComissao =
  | 'RASCUNHO'
  | 'RPS_GERADO'
  | 'AGUARDANDO_EMISSAO_EXTERNA'
  | 'AUTORIZADA'
  | 'SUBSTITUIDA'
  | 'CANCELADA'
  | 'REJEITADA';

export interface NfseComissaoEvento {
  id: number;
  nfse: number;
  tipo_evento: string;
  tipo_evento_label: string;
  status_anterior: string;
  status_novo: string;
  descricao: string;
  motivo: string;
  dados_json: Record<string, unknown>;
  ator: number | null;
  ator_nome: string;
  criado_em: string;
}

export interface NfseComissao {
  id: number;
  empresa: number;
  empresa_nome: string;
  representada: number;
  representada_nome: string;
  fechamento: number;
  fechamento_numero: string;
  vendedor?: number | null;
  vendedor_nome?: string;
  contrato?: number | null;
  contrato_numero?: string;
  parametro_tributario: number | null;
  nfse_substituida: number | null;
  provedor_utilizado: ProvedorNfse;
  ambiente: 'HOMOLOGACAO' | 'PRODUCAO';
  numero_rps: string;
  serie_rps: string;
  numero_nfse: string;
  codigo_verificacao: string;
  chave_nfse_nacional: string;
  link_consulta_externa?: string;
  competencia: string;
  data_emissao_rps: string | null;
  data_emissao_nfse: string | null;
  tomador_modo: string;
  tomador_razao_social: string;
  tomador_cnpj: string;
  tomador_im?: string;
  tomador_email?: string;
  tomador_endereco_json?: Record<string, unknown>;
  codigo_servico_lc116?: string;
  codigo_tributacao_municipio?: string;
  codigo_cnae?: string;
  codigo_nbs?: string;
  municipio_incidencia_ibge?: string;
  discriminacao_servicos?: string;
  valor_servicos: string;
  valor_deducoes?: string;
  base_calculo_iss?: string;
  aliquota_iss?: string;
  valor_iss: string;
  iss_retido: boolean;
  valor_irrf_retido?: string;
  valor_pis_retido?: string;
  valor_cofins_retido?: string;
  valor_csll_retido?: string;
  valor_inss_retido?: string;
  total_retencoes: string;
  valor_ibs_estimado: string;
  valor_cbs_estimado: string;
  valor_liquido_nfse: string;
  calculo_tributario_json?: Record<string, unknown>;
  payload_rps_json?: Record<string, unknown>;
  status: StatusNfseComissao;
  status_label: string;
  eh_editavel: boolean;
  possui_xml_rps?: boolean;
  possui_xml_autorizado?: boolean;
  tem_xml_rps?: boolean;
  tem_xml_autorizado?: boolean;
  motivo_cancelamento?: string;
  cancelada_em?: string | null;
  observacoes?: string;
  arquivo_xml_rps_meta?: ArquivoXmlRepresentacaoMeta | null;
  arquivo_xml_autorizado_meta?: ArquivoXmlRepresentacaoMeta | null;
  arquivo_xml_cancelamento_meta?: ArquivoXmlRepresentacaoMeta | null;
  eventos?: NfseComissaoEvento[];
  criado_em?: string;
  atualizado_em?: string;
}

export interface NfseResumoEmpresaCompetencia {
  competencia: string;
  empresa: number;
  empresa_nome: string;
  total: number;
  valor_servicos: string;
  base_calculo_iss: string;
  valor_iss: string;
  total_retencoes: string;
  valor_liquido_nfse: string;
}

export interface NfseResumoRepresentacao {
  competencia: string | null;
  totais: {
    total: number;
    valor_servicos: string;
    base_calculo_iss: string;
    valor_iss: string;
    total_retencoes: string;
    valor_liquido_nfse: string;
  };
  por_status: Record<string, number>;
  pendentes_emissao: number;
  autorizadas: number;
  canceladas: number;
  por_empresa_competencia: NfseResumoEmpresaCompetencia[];
}

export type StatusContaReceberComissao =
  | 'EM_ABERTO'
  | 'VENCIDA'
  | 'PARCIALMENTE_RECEBIDA'
  | 'RECEBIDA'
  | 'CANCELADA';

export interface BaixaComissaoRepresentacao {
  id: number;
  conta_receber: number;
  data_recebimento: string;
  valor_recebido: string;
  juros: string;
  multa: string;
  desconto: string;
  tarifa: string;
  forma_pagamento_codigo: string;
  forma_pagamento_label: string;
  conta_financeira: number | null;
  conta_financeira_nome: string;
  referencia_bancaria: string;
  chave_idempotencia: string | null;
  baixa_financeira_erp: number | null;
  estornada: boolean;
  motivo_estorno: string;
  estornada_em: string | null;
  estornada_por: number | null;
  estornada_por_nome: string;
  observacoes: string;
  registrada_por: number | null;
  registrada_por_nome: string;
  criado_em: string;
}

export interface ContaReceberComissao {
  id: number;
  numero: string;
  empresa: number;
  empresa_nome: string;
  representada: number;
  representada_nome: string;
  fechamento: number;
  fechamento_numero: string;
  nfse: number | null;
  nfse_numero: string;
  numero_parcela: number;
  pagador_modo: string;
  pagador_razao_social: string;
  pagador_cnpj: string;
  pagador_cliente_erp: number | null;
  pagador_cliente_erp_nome: string;
  competencia: string;
  data_emissao: string;
  data_vencimento: string;
  regra_vencimento_aplicada: string;
  valor_bruto: string;
  valor_retencoes: string;
  valor_liquido: string;
  valor_recebido: string;
  valor_aberto: string;
  status: StatusContaReceberComissao;
  status_label: string;
  sincronizada_erp: boolean;
  titulo_financeiro_erp: number | null;
  titulo_financeiro_erp_numero: string;
  titulo_financeiro_erp_status: string;
  sincronizado_financeiro_em: string | null;
  memoria_financeira_json?: Record<string, unknown>;
  motivo_cancelamento?: string;
  cancelada_em?: string | null;
  observacoes?: string;
  baixas?: BaixaComissaoRepresentacao[];
  criado_em?: string;
  atualizado_em?: string;
}

export interface ResumoContasReceberComissao {
  quantidade_ativas: number;
  quantidade_sincronizadas_erp: number;
  total_bruto: string;
  total_retencoes: string;
  total_liquido: string;
  total_recebido: string;
  total_aberto: string;
  total_vencido: string;
}

export interface OpcoesFinanceiroErpComissao {
  contas_financeiras: Array<{ id: number; nome: string; tipo: string; banco: string }>;
  categorias: Array<{ id: number; nome: string; tipo: string }>;
  centros_custo: Array<{ id: number; nome: string }>;
  formas_pagamento: Array<{ codigo: string; label: string }>;
}

export type TipoRelatorioRepresentacao =
  | 'faturamento-pedidos'
  | 'comissoes'
  | 'xmls-eventos'
  | 'contratos'
  | 'recebimentos'
  | 'nfse-tributos';

export interface FiltrosGerenciaisRepresentacao {
  empresa?: number | null;
  representada?: number | null;
  contrato?: number | null;
  cliente?: number | null;
  situacao?: string;
  data_inicio?: string;
  data_fim?: string;
  dias_vencimento_contrato?: number;
}

export interface DashboardRepresentacaoData {
  gerado_em: string;
  filtros_aplicados: Record<string, unknown>;
  kpis: {
    pedidos: {
      quantidade: number;
      pendentes_faturamento: number;
      valor_estimado: string;
    };
    faturamento_terceiros: {
      quantidade_documentos: number;
      valor_produtos: string;
      valor_total_nf: string;
      pendentes_excecao: number;
      nao_vinculados: number;
    };
    eventos_3_dominios: {
      fiscais: {
        total: number;
        cancelamentos_sefaz: number;
        devolucoes_fiscais: number;
      };
      comerciais: {
        total: number;
        pendentes_aprovacao: number;
        impacto_aprovado: string;
      };
      financeiros_operacao: {
        total: number;
        inadimplencias: number;
        valor_liquidado: string;
      };
    };
    comissoes: {
      total_liquido: string;
      apurado_disponivel: string;
      aguardando_revisao: string;
      fechado: string;
      fechamentos_fechados: number;
      fechamentos_contestados: number;
    };
    comissoes_mes?: {
      competencia_inicio: string;
      competencia_fim: string;
      quantidade_lancamentos: number;
      total: string;
      fechado: string;
      apurado_disponivel: string;
    };
    nfse_tributos: {
      quantidade_ativas: number;
      autorizadas: number;
      pendentes_emissao: number;
      valor_servicos: string;
      valor_iss: string;
      total_retencoes: string;
      valor_ibs_estimado: string;
      valor_cbs_estimado: string;
      valor_liquido_nfse: string;
    };
    recebimentos_comissao: {
      quantidade_ativas: number;
      quantidade_sincronizadas_erp: number;
      total_bruto: string;
      total_retencoes: string;
      total_liquido: string;
      total_recebido: string;
      total_aberto: string;
      total_vencido: string;
      quantidade_vencidas: number;
    };
    contratos: {
      representadas_ativas: number;
      contratos_vigentes: number;
      versoes_proximas_vencimento: number;
      janela_dias_vencimento: number;
    };
  };
  por_representada: Array<{
    representada_id: number;
    representada_nome: string;
    faturamento_nf: string;
    comissao_liquida: string;
    recebido: string;
    em_aberto: string;
    vencido: string;
  }>;
  alertas_operacionais: Array<{
    codigo: string;
    severidade: 'info' | 'warning' | 'danger';
    quantidade: number;
    mensagem: string;
    rota: string;
  }>;
}

export interface CatalogoRelatorioRepresentacao {
  tipo: TipoRelatorioRepresentacao;
  titulo: string;
  descricao: string;
}

export interface RelatorioRepresentacaoDados {
  tipo: TipoRelatorioRepresentacao;
  titulo: string;
  subtitulo: string;
  gerado_em: string;
  filtros_aplicados: Record<string, unknown>;
  resumo: Record<string, string | number>;
  colunas: Array<{ key: string; label: string }>;
  linhas: Array<Record<string, string | number>>;
  grupos: Array<Record<string, string | number>>;
}
