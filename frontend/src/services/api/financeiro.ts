import api from './config';
import type { GrupoDREOpcao } from '@/lib/financeiroGruposDre';
import {
  buildListParams,
  isPaginatedResponse,
  type ListQueryParams,
  type PaginatedResponse,
  unwrapListResults,
} from '@/lib/apiList';

export type FinanceiroResumoMetrica = {
  valor: string;
  quantidade: number;
};

export type FinanceiroResumoBloco = {
  hoje: FinanceiroResumoMetrica;
  vencido: FinanceiroResumoMetrica;
  proximos_7_dias: FinanceiroResumoMetrica;
  em_aberto: FinanceiroResumoMetrica;
  recebido_periodo: FinanceiroResumoMetrica;
  pago_periodo: FinanceiroResumoMetrica;
};

export type FinanceiroResumoAlerta = {
  codigo: string;
  mensagem: string;
  quantidade: number;
  acao: string;
};

export type FinanceiroResumoConta = {
  conta_id: number;
  conta_nome: string;
  a_receber_em_aberto: string;
  a_pagar_em_aberto: string;
  saldo_previsto: string;
};

export type FinanceiroResumoCategoriaItem = {
  categoria_id: number | null;
  categoria_nome: string;
  valor: string;
};

export type FinanceiroResumo = {
  periodo?: string;
  data_inicio?: string;
  data_fim?: string;
  referencia_data: string;
  receber: FinanceiroResumoBloco;
  pagar: FinanceiroResumoBloco;
  saldo_previsto: { em_aberto: string; proximos_7_dias: string };
  alertas: FinanceiroResumoAlerta[];
  por_conta: FinanceiroResumoConta[];
  por_categoria: { receitas: FinanceiroResumoCategoriaItem[]; despesas: FinanceiroResumoCategoriaItem[] };
  creditos: {
    clientes: { quantidade: number; valor_disponivel: string };
    fornecedores: { quantidade: number; valor_disponivel: string };
    total_disponivel: string;
  };
  a_receber_hoje?: string;
  a_receber_vencido?: string;
  a_pagar_hoje?: string;
  a_pagar_vencido?: string;
  recebido_mes?: string;
  pago_mes?: string;
};

export type RelatorioPeriodo = {
  periodo: string;
  data_inicio: string;
  data_fim: string;
};

export type RelatorioMetrica = {
  valor: string;
  quantidade: number;
  data?: string | null;
};

export type RelatorioLinhaTitulo = {
  id: number;
  vencimento: string;
  vencimento_exibicao?: string | null;
  vencimento_label?: string | null;
  vencimento_ausente?: string | null;
  emissao: string;
  cliente_nome?: string | null;
  fornecedor_nome?: string | null;
  descricao?: string | null;
  tipo_lancamento?: string | null;
  tipo_lancamento_label?: string | null;
  documento: string;
  origem: string;
  origem_tipo: string;
  valor_original: string;
  valor_baixado: string;
  saldo: string;
  status: string;
  status_label: string;
  categoria_nome?: string | null;
  centro_custo_nome?: string | null;
  conta_prevista_nome?: string | null;
  origem_fiscal_cancelada: boolean;
  pode_baixar: boolean;
  cliente_id?: number | null;
  fornecedor_id?: number | null;
};

export type RelatorioAgrupamento = {
  chave: string;
  titulo: string;
  quantidade: number;
  valor_original: string;
  saldo: string;
};

export type RelatorioContasReceberPagar = {
  tipo: 'contas_receber' | 'contas_pagar';
  periodo: RelatorioPeriodo;
  aviso_historico?: string | null;
  cards: {
    total_aberto: RelatorioMetrica;
    total_vencido: RelatorioMetrica;
    recebido_periodo?: RelatorioMetrica;
    pago_periodo?: RelatorioMetrica;
    total_parcial: RelatorioMetrica;
    total_tributos?: RelatorioMetrica;
    quantidade_titulos: number;
  };
  linhas: RelatorioLinhaTitulo[];
  agrupamentos: RelatorioAgrupamento[];
};

export type RelatorioFluxoPrevisto = {
  tipo: 'fluxo_previsto';
  nota: string;
  periodo: RelatorioPeriodo;
  cards: {
    total_receber: RelatorioMetrica;
    total_pagar: RelatorioMetrica;
    saldo_previsto: RelatorioMetrica;
    maior_entrada: RelatorioMetrica;
    maior_saida: RelatorioMetrica;
  };
  linhas: {
    data: string;
    a_receber: string;
    a_pagar: string;
    saldo_dia: string;
    saldo_acumulado: string;
  }[];
};

export type RelatorioCategoriaLinha = {
  categoria_id: number | null;
  categoria_nome: string;
  tipo: string;
  quantidade: number;
  valor_original: string;
  em_aberto: string;
  baixado_periodo: string;
  total_considerado: string;
  baixado?: string;
  total?: string;
};

export type RelatorioCategorias = {
  tipo: 'categorias';
  periodo: RelatorioPeriodo;
  aviso_historico?: string | null;
  cards: {
    total_receitas: RelatorioMetrica;
    total_despesas: RelatorioMetrica;
    diferenca_prevista: RelatorioMetrica;
    sem_classificacao: { receitas: number; despesas: number };
  };
  receitas: RelatorioCategoriaLinha[];
  despesas: RelatorioCategoriaLinha[];
  linhas: RelatorioCategoriaLinha[];
};

export type RelatorioContraparteResumo = {
  cliente_id?: number | null;
  fornecedor_id?: number | null;
  cliente_nome?: string;
  fornecedor_nome?: string;
  total_aberto: string;
  total_vencido: string;
  recebido_periodo?: string;
  pago_periodo?: string;
  quantidade_titulos: number;
  ultimo_recebimento?: string | null;
  ultimo_pagamento?: string | null;
};

export type RelatorioClientes = {
  tipo: 'clientes';
  periodo: RelatorioPeriodo;
  aviso_historico?: string | null;
  detalhe_cliente_id?: number;
  resumo: RelatorioContraparteResumo[];
  linhas: RelatorioLinhaTitulo[];
};

export type RelatorioFornecedores = {
  tipo: 'fornecedores';
  periodo: RelatorioPeriodo;
  aviso_historico?: string | null;
  detalhe_fornecedor_id?: number;
  resumo: RelatorioContraparteResumo[];
  linhas: RelatorioLinhaTitulo[];
};

export type RelatorioQueryParams = Record<string, string | number | undefined>;

export type ContaFinanceira = {
  id: number;
  nome: string;
  tipo: string;
  tipo_label?: string;
  banco?: string;
  agencia?: string;
  conta?: string;
  saldo_inicial?: string | null;
  data_saldo_inicial?: string | null;
  possui_saldo_inicial?: boolean;
  entradas_realizadas?: string;
  saidas_realizadas?: string;
  saldo_calculado?: string;
  ativo: boolean;
  observacoes?: string;
};

export type ContaFinanceiraSaldosResumo = {
  data_referencia: string;
  totais: {
    quantidade_contas: number;
    saldo_inicial_total: string;
    entradas_realizadas: string;
    saidas_realizadas: string;
    saldo_calculado_total: string;
  };
  contas: ContaFinanceira[];
};

export type FluxoCaixaLinha = {
  chave: string;
  label: string;
  ajuste_saldo_inicial: string;
  entradas_realizadas: string;
  saidas_realizadas: string;
  saldo_realizado_periodo: string;
  saldo_acumulado_realizado: string;
  entradas_previstas: string;
  saidas_previstas: string;
  saldo_previsto_periodo: string;
  entradas_projetadas: string;
  saidas_projetadas: string;
  saldo_projetado_periodo: string;
  saldo_acumulado_projetado: string;
  diferenca_realizado_vs_projetado: string;
};

export type FluxoCaixaPorConta = {
  conta_id: number;
  conta_nome: string;
  tipo: string;
  tipo_label: string;
  saldo_inicial_cadastrado: string | null;
  data_saldo_inicial: string | null;
  saldo_inicial_periodo: string;
  ajuste_saldo_inicial_periodo: string;
  entradas_realizadas: string;
  saidas_realizadas: string;
  saldo_final_realizado: string;
  entradas_previstas: string;
  saidas_previstas: string;
  saldo_final_projetado: string;
};

export type FluxoCaixaMovimentoRealizado = {
  id: number;
  data_baixa: string;
  direcao: 'ENTRADA' | 'SAIDA';
  tipo_movimento: string;
  tipo_movimento_label: string;
  forma_pagamento_codigo: string;
  forma_pagamento_label: string;
  conta_financeira_id: number | null;
  conta_financeira_nome?: string | null;
  titulo_id?: number | null;
  numero_documento: string;
  contraparte_nome: string;
  valor: string;
};

export type FluxoCaixaTituloPrevisto = {
  id: number;
  tipo: 'RECEBER' | 'PAGAR';
  numero: string;
  contraparte_nome: string;
  data_vencimento: string;
  data_projetada: string;
  vencido_anterior: boolean;
  valor_original: string;
  valor_baixado: string;
  valor_aberto: string;
  conta_financeira_prevista_id?: number | null;
  conta_financeira_prevista_nome?: string | null;
  categoria_nome?: string | null;
  centro_custo_nome?: string | null;
};

export type DreLinha = {
  codigo: string;
  label: string;
  nivel: 0 | 1;
  tipo: 'subtotal' | 'detalhe' | 'total' | 'resultado_final';
  valor: string;
  av_pct: string;
  drilldown_key: string | null;
};

export type DreDrilldownItem = {
  origem: string;
  id: number;
  data: string;
  documento: string;
  contraparte: string;
  categoria?: string;
  centro_custo?: string;
  descricao: string;
  valor: string;
};

export type DreDespesaCentroCusto = {
  centro_custo_id: number | null;
  centro_custo_nome: string;
  valor: string;
  quantidade: number;
  participacao_pct: string;
};

export type DreEvolucaoMensal = {
  mes: string;
  receita_bruta: string;
  deducoes: string;
  receita_liquida: string;
  custos: string;
  lucro_bruto: string;
  despesas_operacionais: string;
  resultado_operacional: string;
  resultado_financeiro: string;
  resultado_liquido: string;
};

export type MargemFonteResumo = {
  fonte: string;
  label: string;
  disponivel: boolean;
  quantidade_itens: number;
  custo_total: string | null;
  frete_cte_total: string | null;
};

export type MargemAgrupamentoLinha = {
  id: number | null;
  nome: string;
  quantidade_itens: number;
  itens_com_custo: number;
  itens_sem_custo: number;
  receita_bruta: string;
  tributos: string;
  receita_liquida: string;
  custo_realizado: string | null;
  frete_cte_rateado: string;
  lucro_realizado: string | null;
  margem_realizada_pct: string | null;
  margem_prevista_pct: string | null;
  desvio_margem_pp: string | null;
};

export type MargemItemLinha = {
  item_nfe_id: number;
  nfe_id: number;
  nfe_numero: string;
  data_emissao: string;
  proposta_id: number | null;
  proposta_numero: string | null;
  pedido_venda_id: number | null;
  pedido_venda_numero: string | null;
  cliente_id: number | null;
  cliente_nome: string;
  vendedor_nome: string;
  produto_id: number | null;
  produto_codigo: string | null;
  produto_descricao: string;
  corrida_id: number | null;
  corrida_numero: string | null;
  quantidade: string;
  receita_bruta: string;
  tributos_vendas: string;
  receita_liquida: string;
  previsto: {
    disponivel: boolean;
    fonte: string;
    receita: string | null;
    custo: string | null;
    lucro: string | null;
    margem_pct: string | null;
    margem_proposta_cadastrada_pct: string | null;
  };
  custo_realizado: {
    disponivel: boolean;
    fonte: string;
    fonte_label: string;
    nfe_entrada_ref: string | null;
    custo_unitario_mercadoria: string | null;
    frete_cte_rateado_unitario: string | null;
    custo_unitario_total: string | null;
    custo_mercadoria_total: string | null;
    frete_cte_rateado_total: string | null;
    custo_total: string | null;
  };
  realizado: {
    disponivel: boolean;
    lucro: string | null;
    margem_pct: string | null;
  };
  desvio_margem_pp: string | null;
};

export type RelatorioMargemRealizadaPrevista = {
  tipo: 'margem_realizada_prevista';
  periodo: {
    periodo: string;
    data_inicio: string | null;
    data_fim: string | null;
  };
  filtros: {
    cliente_id: number | null;
    produto_id: number | null;
    vendedor_id: number | null;
    proposta_id: number | null;
    pedido_venda_id: number | null;
    nfe_id: number | null;
    apenas_com_custo_indisponivel: boolean;
  };
  nota_metodologica: string;
  cards: {
    receita_bruta_realizada: string;
    tributos_vendas: string;
    receita_liquida_realizada: string;
    receita_liquida_com_custo: string;
    custo_realizado_total: string | null;
    frete_cte_rateado_total: string;
    lucro_realizado_total: string | null;
    margem_realizada_pct: string | null;
    receita_prevista_comparavel: string;
    custo_previsto_comparavel: string | null;
    lucro_previsto_comparavel: string | null;
    margem_prevista_pct: string | null;
    desvio_margem_pp: string | null;
    cobertura: {
      total_itens: number;
      itens_com_custo_realizado: number;
      itens_sem_custo_realizado: number;
      itens_com_previsto: number;
      itens_com_frete_cte: number;
      cobertura_custo_pct: string | null;
    };
  };
  por_fonte_custo: MargemFonteResumo[];
  por_cliente: MargemAgrupamentoLinha[];
  por_produto: MargemAgrupamentoLinha[];
  por_vendedor: MargemAgrupamentoLinha[];
  total_itens: number;
  itens_truncados: boolean;
  itens: MargemItemLinha[];
};

export type RelatorioDreGerencial = {
  tipo: 'dre_gerencial';
  regime: 'competencia' | 'caixa';
  visao: 'mensal' | 'anual';
  periodo: {
    label: string;
    data_inicio: string;
    data_fim: string;
  };
  filtros: {
    centro_custo: string | null;
    empresa_id: number | null;
  };
  nota_metodologica: string;
  cards: {
    receita_bruta: string;
    deducoes: string;
    receita_liquida: string;
    custos_cmv: string;
    lucro_bruto: string;
    despesas_operacionais: string;
    resultado_operacional: string;
    resultado_financeiro: string;
    resultado_liquido: string;
    margem_bruta_pct: string | null;
    margem_operacional_pct: string | null;
    margem_liquida_pct: string | null;
  };
  reconciliacao: {
    vendas_nfe_a_vista: string;
    titulos_nfe_reconciliados_sem_duplicidade: number;
    pendencias_classificacao_dre: {
      quantidade: number;
      valor: string;
    };
    cmv_rastreabilidade: {
      itens_com_custo: number;
      itens_sem_custo: number;
      cobertura_pct: string | null;
    };
    nao_operacional: {
      receitas: string;
      despesas: string;
      liquido: string;
    };
  };
  tributos_sobre_vendas: {
    icms: string;
    difal: string;
    ipi: string;
    pis: string;
    cofins: string;
    ibs_estadual: string;
    ibs_municipal: string;
    cbs: string;
    total: string;
  };
  resultado_financeiro_detalhe: {
    juros_recebidos: string;
    multas_recebidas: string;
    descontos_obtidos: string;
    juros_pagos: string;
    multas_pagas: string;
    descontos_concedidos: string;
    tarifas_bancarias: string;
  };
  linhas: DreLinha[];
  despesas_por_centro_custo: DreDespesaCentroCusto[];
  evolucao_mensal: DreEvolucaoMensal[];
  drilldown: Record<
    string,
    {
      total: number;
      truncado: boolean;
      itens: DreDrilldownItem[];
    }
  >;
};

export type RelatorioFluxoCaixaPrevistoRealizado = {
  tipo: 'fluxo_caixa_previsto_realizado';
  periodo: {
    periodo: string;
    data_inicio: string;
    data_fim: string;
    agrupamento: 'diario' | 'mensal';
  };
  filtros: {
    conta_financeira_id: number | null;
    categoria_id: number | null;
    centro_custo_id: number | null;
    grupo_dre: string | null;
    projetar_vencidos_no_inicio: boolean;
    saldo_inicial_aplicavel: boolean;
  };
  nota_reconciliacao: string;
  cards: {
    saldo_inicial_periodo: string;
    ajustes_saldo_inicial_periodo: string;
    entradas_realizadas: string;
    saidas_realizadas: string;
    saldo_realizado_periodo: string;
    saldo_final_realizado: string;
    entradas_previstas: string;
    saidas_previstas: string;
    saldo_previsto_periodo: string;
    entradas_projetadas: string;
    saidas_projetadas: string;
    saldo_final_projetado: string;
    vencidos_anteriores: {
      quantidade: number;
      entradas: string;
      saidas: string;
      liquido: string;
      projetado_no_inicio: boolean;
    };
  };
  por_conta: FluxoCaixaPorConta[];
  sem_conta_prevista: {
    quantidade: number;
    entradas_previstas: string;
    saidas_previstas: string;
  };
  linhas: FluxoCaixaLinha[];
  total_movimentos_realizados: number;
  movimentos_truncados: boolean;
  movimentos_realizados: FluxoCaixaMovimentoRealizado[];
  total_titulos_previstos: number;
  titulos_truncados: boolean;
  titulos_previstos: FluxoCaixaTituloPrevisto[];
};

export type FormaPagamentoFixa = {
  codigo: string;
  label: string;
};

export type CentroCusto = {
  id: number;
  nome: string;
  ativo: boolean;
  observacoes?: string;
};

export { GRUPOS_DRE_OPCOES, type GrupoDREOpcao } from '@/lib/financeiroGruposDre';

export type CategoriaFinanceira = {
  id: number;
  nome: string;
  tipo: string;
  tipo_label?: string;
  grupo_dre?: string | null;
  grupo_dre_label?: string | null;
  categoria_pai?: number | null;
  ativo: boolean;
  observacoes?: string;
};

// Conciliação bancária (Etapa 5, item 1)

export type ConciliacaoVinculo = {
  id: number;
  lancamento: number;
  baixa: number | null;
  tipo: 'BAIXA' | 'PONTE_TRANSITO' | 'PONTE_AJUSTE';
  tipo_label: string;
  baixa_tipo_movimento_label?: string;
  baixa_data?: string | null;
  baixa_valor?: string | null;
  baixa_titulo_id?: number | null;
  baixa_titulo_descricao?: string;
  categoria?: number | null;
  categoria_nome?: string;
  centro_custo?: number | null;
  centro_custo_nome?: string;
  observacoes?: string;
  criado_por?: number | null;
  criado_em: string;
};

export type LancamentoExtrato = {
  id: number;
  extrato: number;
  data: string;
  valor: string;
  descricao?: string;
  documento?: string;
  fitid?: string;
  tipo: 'CREDITO' | 'DEBITO';
  tipo_label: string;
  status: 'PENDENTE' | 'CONCILIADO' | 'IGNORADO' | 'PONTE';
  status_label: string;
  motivo_resolucao?: string;
  resolvido_por?: number | null;
  resolvido_em?: string | null;
  criado_em: string;
  vinculo?: ConciliacaoVinculo | null;
};

export type ExtratoBancario = {
  id: number;
  conta_financeira: number;
  conta_financeira_nome: string;
  arquivo_nome: string;
  formato: 'OFX' | 'CSV';
  status: 'EM_ANDAMENTO' | 'CONCILIADO';
  status_label: string;
  observacoes?: string;
  criado_por?: number | null;
  criado_em: string;
  total_lancamentos: number;
  pendentes: number;
  conciliados: number;
  ignorados: number;
  pontes: number;
  total_entradas: string;
  total_saidas: string;
};

export type SugestaoVinculo = {
  baixa_id: number;
  baixa_tipo_movimento: string;
  baixa_tipo_movimento_label: string;
  baixa_data: string;
  baixa_valor: string;
  baixa_valor_efetivo: string;
  baixa_titulo_id: number | null;
  baixa_titulo_descricao: string;
  pontuacao: 'EXATA' | 'PROVAVEL' | 'POSSIVEL';
  pontuacao_label: string;
  diferenca_dias: number;
  base_valor: 'valor' | 'valor_efetivo';
  descricao_relacionada: boolean;
};

export type LancamentoSugestoes = {
  lancamento_id: number;
  sugestoes: SugestaoVinculo[];
};

export type ImportarExtratoResumo = {
  extrato_id: number;
  formato: string;
  total_linhas: number;
  importados: number;
  duplicados: number;
  erros: { linha: number; motivo: string }[];
};

export type ConciliacaoResumo = {
  conta: {
    id: number;
    nome: string;
    banco?: string;
    agencia?: string;
    conta?: string;
    saldo_inicial?: string | null;
    data_saldo_inicial?: string | null;
  };
  periodo: { data_inicio: string; data_fim: string };
  saldo_erp: {
    possui_saldo_inicial: boolean;
    entradas_realizadas: string;
    saidas_realizadas: string;
    saldo_calculado: string;
  };
  extrato: { entradas: string; saidas: string; saldo_periodo: string; quantidade: number };
  por_status: Record<string, { quantidade: number; total: string }>;
  diferenca_pendente: string;
  extratos: number[];
};

export type PonteLancamentoPayload = {
  tipo: 'PONTE_TRANSITO' | 'PONTE_AJUSTE';
  motivo: string;
  categoria?: number | null;
  centro_custo?: number | null;
  observacoes?: string;
};

export type AgingFaixa = {
  codigo: string;
  label: string;
  tipo_faixa: 'a_vencer' | 'vencido';
  dias_min: number | null;
  dias_max: number | null;
  quantidade: number;
  valor: string;
  percentual: string;
};

export type AgingSegmentoResumo = {
  codigo: 'VENDA_PROPRIA' | 'REP_COMISSAO';
  label: string;
  total_em_aberto: string;
  total_vencido: string;
  total_a_vencer: string;
  quantidade_abertos: number;
  quantidade_vencidos: number;
  quantidade_a_vencer: number;
  percentual_vencido: string;
  atraso_medio_vencidos_dias: number | null;
  faixas: AgingFaixa[];
  a_vencer_faixas: AgingFaixa[];
};

export type AgingContraparteTop = {
  contraparte_id: number | null;
  contraparte_nome: string;
  total_em_aberto: string;
  total_vencido: string;
  total_a_vencer: string;
  quantidade_abertos: number;
  quantidade_vencidos: number;
  maior_atraso_dias: number;
};

export type AgingLado = {
  total_em_aberto: string;
  total_vencido: string;
  total_a_vencer: string;
  quantidade_abertos: number;
  quantidade_vencidos: number;
  quantidade_a_vencer: number;
  percentual_vencido: string;
  atraso_medio_vencidos_dias: number | null;
  faixas: AgingFaixa[];
  a_vencer_faixas: AgingFaixa[];
  por_segmento: {
    venda_propria: AgingSegmentoResumo;
    rep_comissao: AgingSegmentoResumo;
  };
  top_contrapartes: AgingContraparteTop[];
};

export type AgingTituloLinha = {
  id: number;
  tipo: 'RECEBER' | 'PAGAR';
  numero: string;
  contraparte_id: number | null;
  contraparte_nome: string;
  origem_tipo: string;
  segmento: 'VENDA_PROPRIA' | 'REP_COMISSAO';
  segmento_label: string;
  data_emissao: string;
  data_vencimento: string;
  dias_atraso: number;
  vencido: boolean;
  faixa_codigo: string;
  faixa_label: string;
  valor_original: string;
  valor_aberto: string;
  categoria_nome?: string | null;
  grupo_dre?: string | null;
  grupo_dre_label?: string | null;
  centro_custo_id?: number | null;
  centro_custo_nome?: string | null;
};

export type RelatorioAgingCrCp = {
  tipo: 'aging_cr_cp';
  data_base: string;
  filtros: {
    tipo: 'RECEBER' | 'PAGAR' | 'AMBOS';
    segmento: 'TODOS' | 'VENDA_PROPRIA' | 'REP_COMISSAO';
    cortes_dias: number[];
    data_inicio_pm: string | null;
    data_fim_pm: string | null;
  };
  indicadores: {
    pmr_dias: number | null;
    pmr_venda_propria_dias: number | null;
    pmr_rep_comissao_dias: number | null;
    pmp_dias: number | null;
    ciclo_financeiro_dias: number | null;
    base_baixas_pmr: number;
    base_baixas_pmr_venda_propria: number;
    base_baixas_pmr_rep_comissao: number;
    valor_base_pmr: string;
    base_baixas_pmp: number;
    valor_base_pmp: string;
    saldo_liquido_em_aberto: string;
  };
  receber: AgingLado;
  pagar: AgingLado;
  total_titulos_abertos: number;
  titulos_truncados: boolean;
  titulos: AgingTituloLinha[];
};

export type CentroCustoGrupoDreLinha = {
  grupo_dre: string | null;
  grupo_dre_label: string;
  receitas: string;
  despesas: string;
  resultado: string;
  quantidade: number;
};

export type CentroCustoConsolidadoLinha = {
  centro_custo_id: number | null;
  centro_custo_nome: string;
  sem_centro_custo: boolean;
  receitas: string;
  despesas: string;
  resultado: string;
  em_aberto_receber: string;
  em_aberto_pagar: string;
  realizado_receitas: string;
  realizado_despesas: string;
  qtd_titulos: number;
  qtd_baixas: number;
  participacao_receitas_pct: string;
  participacao_despesas_pct: string;
  grupos_dre: CentroCustoGrupoDreLinha[];
};

export type CentroCustoTituloVinculado = {
  id: number;
  tipo: 'RECEBER' | 'PAGAR';
  numero: string;
  contraparte_nome: string;
  origem_tipo: string;
  data_referencia: string | null;
  data_emissao: string;
  data_vencimento: string;
  competencia: string | null;
  valor_original: string;
  valor_aberto: string;
  valor_baixado: string;
  status: string;
  categoria_nome?: string | null;
  grupo_dre?: string | null;
  grupo_dre_label?: string | null;
  centro_custo_id: number | null;
  centro_custo_nome: string;
};

export type CentroCustoBaixaVinculada = {
  id: number;
  titulo_id: number;
  tipo: 'RECEBER' | 'PAGAR';
  numero_titulo: string;
  contraparte_nome: string;
  data_baixa: string;
  valor: string;
  forma_pagamento_codigo: string;
  conta_financeira_nome?: string | null;
  categoria_nome?: string | null;
  grupo_dre?: string | null;
  grupo_dre_label?: string | null;
  centro_custo_id: number | null;
  centro_custo_nome: string;
};

export type RelatorioCentrosCusto = {
  tipo: 'centros_custo';
  regime: 'competencia' | 'vencimento' | 'caixa';
  periodo: {
    periodo: string;
    data_inicio: string | null;
    data_fim: string | null;
  };
  filtros: {
    tipo: 'RECEBER' | 'PAGAR' | 'AMBOS';
    incluir_sem_centro: boolean;
    grupo_dre: string | null;
    centro_custo: string | null;
  };
  cards: {
    total_receitas: string;
    total_despesas: string;
    resultado_liquido: string;
    centros_com_movimento: number;
    sem_centro_custo: {
      quantidade: number;
      valor_movimentado: string;
    };
  };
  linhas: CentroCustoConsolidadoLinha[];
  total_itens_vinculados: number;
  itens_truncados: boolean;
  titulos: CentroCustoTituloVinculado[];
  baixas: CentroCustoBaixaVinculada[];
};

export type ParcelaFinanceira = {
  id: number;
  numero_parcela: number;
  data_vencimento: string;
  valor_original: string;
  valor_aberto: string;
  valor_baixado: string;
  status: string;
  status_label?: string;
  observacoes?: string;
};

export type BaixaFinanceira = {
  id: number;
  titulo: number;
  parcela?: number | null;
  data_baixa: string;
  valor: string;
  conta_financeira: number;
  conta_financeira_nome?: string;
  forma_pagamento_codigo: string;
  forma_pagamento_label?: string;
  forma_pagamento_nome?: string;
  tipo_movimento?: string;
  tipo_movimento_label?: string;
  juros?: string;
  multa?: string;
  desconto?: string;
  tarifa?: string;
  observacoes?: string;
  estornada: boolean;
  motivo_estorno?: string;
  estornada_em?: string | null;
  pode_estornar?: boolean;
  criado_em?: string;
};

export type FinanceiroEvento = {
  id: number;
  acao: string;
  acao_label?: string;
  descricao: string;
  dados_anteriores?: Record<string, unknown> | null;
  dados_novos?: Record<string, unknown> | null;
  usuario_nome?: string;
  criado_em: string;
};

export type ParcelaDefinidaPayload = {
  numero_parcela?: number;
  data_vencimento: string;
  valor: string | number;
  observacoes?: string;
};

export type RateioFinanceiro = {
  id: number;
  titulo: number;
  categoria?: number | null;
  categoria_nome?: string;
  centro_custo?: number | null;
  centro_custo_nome?: string;
  percentual: string;
  valor: string;
  ordem: number;
};

export type RateioFinanceiroInput = {
  categoria?: number | null;
  centro_custo?: number | null;
  percentual?: string | number | null;
  valor?: string | number | null;
  ordem?: number;
};

export type TituloFinanceiro = {
  id: number;
  tipo: 'RECEBER' | 'PAGAR';
  numero: string;
  cliente?: number | null;
  cliente_nome?: string;
  cliente_cnpj?: string;
  fornecedor?: number | null;
  fornecedor_nome?: string;
  fornecedor_cnpj?: string;
  tipo_lancamento?: string;
  tipo_lancamento_label?: string;
  descricao?: string;
  competencia?: string | null;
  tipo_tributo?: string;
  tipo_tributo_label?: string;
  periodo_apuracao?: string;
  numero_guia?: string;
  codigo_receita?: string;
  titulo_resumo?: string;
  categoria_nome?: string;
  centro_custo_nome?: string;
  documento_origem?: string;
  origem_tipo: string;
  origem_id?: number | null;
  origem_descricao?: string;
  origem_numero?: string;
  origem_data?: string | null;
  origem_exibicao?: string;
  origem_nfe_detalhe?: {
    nfe_id: number;
    numero_nfe: string;
    serie_nfe: string;
    chave_acesso: string;
    data_autorizacao: string | null;
    pedido_venda_numero: string;
    faturamento_numero: string;
    origem_cancelada: boolean;
    alerta_origem_cancelada: string;
  } | null;
  origem_nfe_entrada_detalhe?: {
    nfe_entrada_id: number;
    numero_nfe: string;
    serie_nfe: string;
    chave_acesso: string;
    data_emissao: string | null;
    data_importacao: string | null;
    fornecedor_nome: string;
    pedido_compra_numero: string;
    origem_cancelada: boolean;
    alerta_origem_cancelada: string;
  } | null;
  alerta_origem_cancelada?: string;
  data_emissao: string;
  data_vencimento: string;
  valor_original: string;
  valor_aberto: string;
  valor_baixado: string;
  status: string;
  status_label?: string;
  forma_pagamento_prevista_codigo?: string;
  conta_financeira_prevista?: number | null;
  categoria?: number | null;
  centro_custo?: number | null;
  observacoes?: string;
  cancelado?: boolean;
  motivo_cancelamento?: string;
  cancelado_em?: string | null;
  parcelas?: ParcelaFinanceira[];
  rateios?: RateioFinanceiro[];
  baixas?: BaixaFinanceira[];
  eventos?: FinanceiroEvento[];
  pode_editar?: boolean;
  pode_baixar?: boolean;
  pode_cancelar?: boolean;
  possui_baixa_ativa?: boolean;
  pode_estornar_baixa?: boolean;
  pode_abater?: boolean;
  pode_aplicar_credito?: boolean;
  possui_credito_aplicado?: boolean;
  possui_abatimento?: boolean;
  pode_excluir?: boolean;
  origem_manual?: boolean;
  possui_movimento_financeiro?: boolean;
  possui_movimento_financeiro_ativo?: boolean;
  possui_apenas_movimentos_estornados?: boolean;
  possui_vinculo_origem?: boolean;
  motivo_bloqueio_exclusao?: string;
  saldo_integral_reaberto?: boolean;
  valor_movimentado_ativo_zero?: boolean;
  criado_em?: string;
  atualizado_em?: string;
};

export type TituloCreatePayload = {
  cliente?: number | null;
  fornecedor?: number | null;
  tipo_lancamento?: string;
  descricao?: string;
  competencia?: string | null;
  tipo_tributo?: string;
  periodo_apuracao?: string;
  numero_guia?: string;
  codigo_receita?: string;
  numero?: string;
  documento_origem?: string;
  data_emissao: string;
  data_vencimento: string;
  valor_original: string | number;
  forma_pagamento_prevista_codigo?: string;
  conta_financeira_prevista?: number | null;
  categoria?: number | null;
  centro_custo?: number | null;
  observacoes?: string;
  gerar_parcelas?: boolean;
  quantidade_parcelas?: number;
  intervalo_dias?: number;
  primeiro_vencimento_dias?: number;
  parcelas?: ParcelaDefinidaPayload[];
  rateios?: RateioFinanceiroInput[];
};

export type BaixaPayload = {
  data_baixa: string;
  valor: string | number;
  conta_financeira?: number;
  forma_pagamento_codigo: string;
  parcela?: number | null;
  juros?: string | number;
  multa?: string | number;
  desconto?: string | number;
  tarifa?: string | number;
  observacoes?: string;
};

export type CreditoFinanceiroEvento = {
  id: number;
  acao: string;
  acao_label?: string;
  descricao: string;
  valor?: string | null;
  titulo_numero?: string;
  baixa_id?: number | null;
  usuario_nome?: string;
  criado_em: string;
};

export type CreditoFinanceiro = {
  id: number;
  tipo: 'CLIENTE' | 'FORNECEDOR';
  tipo_label?: string;
  cliente?: number | null;
  cliente_nome?: string;
  cliente_cnpj?: string;
  fornecedor?: number | null;
  fornecedor_nome?: string;
  fornecedor_cnpj?: string;
  contraparte_nome?: string;
  valor_original: string;
  valor_utilizado: string;
  saldo: string;
  status: string;
  status_label?: string;
  origem_tipo: string;
  origem_tipo_label?: string;
  origem_descricao?: string;
  origem_numero?: string;
  data_credito: string;
  motivo: string;
  observacoes?: string;
  cancelado?: boolean;
  motivo_cancelamento?: string;
  cancelado_em?: string | null;
  pode_aplicar?: boolean;
  pode_cancelar?: boolean;
  pode_editar?: boolean;
  pode_editar_completo?: boolean;
  pode_excluir?: boolean;
  possui_movimento?: boolean;
  possui_movimento_ativo?: boolean;
  possui_apenas_movimentos_estornados?: boolean;
  possui_aplicacao?: boolean;
  possui_aplicacao_ativa?: boolean;
  possui_estorno?: boolean;
  possui_vinculo_origem?: boolean;
  motivo_bloqueio_exclusao?: string;
  saldo_integral_reaberto?: boolean;
  movimentos?: BaixaFinanceira[];
  eventos?: CreditoFinanceiroEvento[];
  criado_em?: string;
  atualizado_em?: string;
};

export type CreditoUpdatePayload = {
  cliente?: number | null;
  fornecedor?: number | null;
  valor_original?: string | number;
  origem_tipo?: string;
  origem_numero?: string;
  origem_descricao?: string;
  data_credito?: string;
  motivo?: string;
  observacoes?: string;
};

export type CreditoCreatePayload = {
  tipo: 'CLIENTE' | 'FORNECEDOR';
  cliente?: number | null;
  fornecedor?: number | null;
  valor_original: string | number;
  data_credito: string;
  motivo: string;
  origem_tipo?: string;
  origem_descricao?: string;
  origem_numero?: string;
  observacoes?: string;
};

export type AplicarCreditoPayload = {
  titulo: number;
  valor: string | number;
  data: string;
  parcela?: number | null;
  motivo?: string;
  observacoes?: string;
};

export type AbatimentoPayload = {
  data: string;
  valor: string | number;
  motivo: string;
  parcela?: number | null;
  observacoes?: string;
  documento_referencia?: string;
};

const creditosPath = 'financeiro/creditos/';
const contasPath = 'financeiro/contas/';
const categoriasPath = 'financeiro/categorias/';
const centrosPath = 'financeiro/centros-custo/';
const receberPath = 'financeiro/contas-receber/';
const pagarPath = 'financeiro/contas-pagar/';
const baixasPath = 'financeiro/baixas/';
const conciliacaoExtratosPath = 'financeiro/conciliacao/extratos/';
const conciliacaoLancamentosPath = 'financeiro/conciliacao/lancamentos/';

async function listAll<T>(path: string, params?: ListQueryParams): Promise<PaginatedResponse<T>> {
  const response = await api.get<PaginatedResponse<T> | T[]>(path, { params: buildListParams(params) });
  const data = response.data;
  if (isPaginatedResponse<T>(data)) {
    return data;
  }
  const results = unwrapListResults(data);
  return {
    count: results.length,
    page: 1,
    page_size: results.length || 20,
    total_pages: results.length ? 1 : 0,
    next: null,
    previous: null,
    results,
  };
}

export type FinanceiroPainel = {
  referencia_data: string;
  saldo_bancos: string;
  contas: { id: number; nome: string; banco: string; tipo: string; empresa_id: number; saldo: string }[];
  receber: Record<'hoje' | 'proximos_7' | 'proximos_30' | 'vencido' | 'em_aberto', FinanceiroResumoMetrica>;
  pagar: Record<'hoje' | 'proximos_7' | 'proximos_30' | 'vencido' | 'em_aberto', FinanceiroResumoMetrica>;
  inadimplencia_percentual: string;
  fluxo_30_dias: { data: string; entradas: string; saidas: string; saldo_projetado: string }[];
  aprovacoes_pendentes: number;
  aplicacoes_saldo: string;
  emprestimos_saldo: string;
};

export type FinanceiroInadimplencia = {
  referencia_data: string;
  total_vencido: string;
  total_encargos: string;
  total_atualizado: string;
  quantidade: number;
  faixas: Record<'1_30' | '31_60' | '61_90' | 'acima_90', string>;
  top_devedores: { cliente: string; valor: string; titulos: number; maior_atraso_dias: number }[];
  itens: {
    titulo_id: number; numero: string; cliente: string; empresa_id: number;
    vencimento: string; dias_atraso: number; valor_aberto: string; multa: string;
    juros: string; valor_atualizado: string; etapa_regua: string;
    ultima_acao: { tipo: string; canal: string; data: string; proxima_acao_em: string | null } | null;
  }[];
};

export type AprovacaoPagamento = {
  id: number; titulo: number; titulo_numero: string; titulo_descricao: string;
  fornecedor_nome: string; valor: string; status: string; status_label: string;
  solicitado_por_nome: string; decidido_por_nome: string; motivo: string;
};

export type ContratoFinanceiro = {
  id: number; tipo: string; tipo_label: string; instituicao: string; descricao: string;
  valor_principal: string; saldo_atual: string; taxa_juros_mes_percentual: string;
  data_inicio: string; data_vencimento: string | null; status: string; status_label: string;
};

export const financeiroService = {
  getPainel: async () => (await api.get<FinanceiroPainel>('financeiro/painel/')).data,
  getInadimplencia: async () => (await api.get<FinanceiroInadimplencia>('financeiro/inadimplencia/')).data,
  createAcaoCobranca: async (data: Record<string, unknown>) =>
    (await api.post('financeiro/acoes-cobranca/', data)).data,
  listAprovacoes: async () => {
    const r = await api.get('financeiro/aprovacoes/', { params: { page_size: 100 } });
    return unwrapListResults<AprovacaoPagamento>(r.data);
  },
  aprovarPagamento: async (id: number) => (await api.post(`financeiro/aprovacoes/${id}/aprovar/`, {})).data,
  rejeitarPagamento: async (id: number) => (await api.post(`financeiro/aprovacoes/${id}/rejeitar/`, {})).data,
  listContratos: async () => {
    const r = await api.get('financeiro/contratos/', { params: { page_size: 100 } });
    return unwrapListResults<ContratoFinanceiro>(r.data);
  },
  createContrato: async (data: Record<string, unknown>) =>
    (await api.post<ContratoFinanceiro>('financeiro/contratos/', data)).data,
  getResumo: async (params?: { periodo?: string; data_inicio?: string; data_fim?: string }) =>
    (await api.get<FinanceiroResumo>('financeiro/resumo/', { params })).data,

  listContas: (params?: ListQueryParams) => listAll<ContaFinanceira>(contasPath, params),
  listContasSaldos: async (params?: RelatorioQueryParams) =>
    (await api.get<ContaFinanceiraSaldosResumo>(`${contasPath}saldos/`, { params })).data,
  createConta: async (data: Partial<ContaFinanceira>) =>
    (await api.post<ContaFinanceira>(contasPath, data)).data,
  updateConta: async (id: number, data: Partial<ContaFinanceira>) =>
    (await api.patch<ContaFinanceira>(`${contasPath}${id}/`, data)).data,
  deleteConta: async (id: number) => {
    await api.delete(`${contasPath}${id}/`);
  },

  listCategorias: (params?: ListQueryParams) => listAll<CategoriaFinanceira>(categoriasPath, params),
  listGruposDre: async () =>
    (await api.get<{ grupos_dre: GrupoDREOpcao[] }>(`${categoriasPath}grupos-dre/`)).data,
  createCategoria: async (data: Partial<CategoriaFinanceira>) =>
    (await api.post<CategoriaFinanceira>(categoriasPath, data)).data,
  updateCategoria: async (id: number, data: Partial<CategoriaFinanceira>) =>
    (await api.patch<CategoriaFinanceira>(`${categoriasPath}${id}/`, data)).data,
  deleteCategoria: async (id: number) => {
    await api.delete(`${categoriasPath}${id}/`);
  },

  listCentrosCusto: (params?: ListQueryParams) => listAll<CentroCusto>(centrosPath, params),
  createCentroCusto: async (data: Partial<CentroCusto>) =>
    (await api.post<CentroCusto>(centrosPath, data)).data,
  updateCentroCusto: async (id: number, data: Partial<CentroCusto>) =>
    (await api.patch<CentroCusto>(`${centrosPath}${id}/`, data)).data,
  deleteCentroCusto: async (id: number) => {
    await api.delete(`${centrosPath}${id}/`);
  },

  listContasReceber: (params?: ListQueryParams) => listAll<TituloFinanceiro>(receberPath, params),
  getContaReceber: async (id: number) => (await api.get<TituloFinanceiro>(`${receberPath}${id}/`)).data,
  createContaReceber: async (data: TituloCreatePayload) =>
    (await api.post<TituloFinanceiro>(receberPath, data)).data,
  patchContaReceber: async (id: number, data: Partial<TituloFinanceiro>) =>
    (await api.patch<TituloFinanceiro>(`${receberPath}${id}/`, data)).data,
  baixarReceber: async (id: number, data: BaixaPayload) =>
    (
      await api.post<{ titulo: TituloFinanceiro; baixa: BaixaFinanceira }>(
        `${receberPath}${id}/baixar/`,
        data,
      )
    ).data,

  listContasPagar: (params?: ListQueryParams) => listAll<TituloFinanceiro>(pagarPath, params),
  getContaPagar: async (id: number) => (await api.get<TituloFinanceiro>(`${pagarPath}${id}/`)).data,
  createContaPagar: async (data: TituloCreatePayload) =>
    (await api.post<TituloFinanceiro>(pagarPath, data)).data,
  patchContaPagar: async (id: number, data: Partial<TituloFinanceiro>) =>
    (await api.patch<TituloFinanceiro>(`${pagarPath}${id}/`, data)).data,
  getRateiosTitulo: async (tipo: 'RECEBER' | 'PAGAR', id: number) =>
    (
      await api.get<{ titulo_id: number; valor_original: string; rateios: RateioFinanceiro[] }>(
        `${tipo === 'RECEBER' ? receberPath : pagarPath}${id}/rateios/`,
      )
    ).data,
  updateRateiosTitulo: async (
    tipo: 'RECEBER' | 'PAGAR',
    id: number,
    rateios: RateioFinanceiroInput[],
  ) =>
    (
      await api.put<{ titulo: TituloFinanceiro; rateios: RateioFinanceiro[] }>(
        `${tipo === 'RECEBER' ? receberPath : pagarPath}${id}/rateios/`,
        { rateios },
      )
    ).data,
  baixarPagar: async (id: number, data: BaixaPayload) =>
    (
      await api.post<{ titulo: TituloFinanceiro; baixa: BaixaFinanceira }>(
        `${pagarPath}${id}/baixar/`,
        data,
      )
    ).data,

  cancelarTitulo: async (tipo: 'RECEBER' | 'PAGAR', id: number, motivo: string) => {
    const base = tipo === 'RECEBER' ? receberPath : pagarPath;
    return (
      await api.post<{ mensagem: string; titulo: TituloFinanceiro }>(`${base}${id}/cancelar/`, {
        motivo,
      })
    ).data;
  },

  excluirTitulo: async (tipo: 'RECEBER' | 'PAGAR', id: number, motivo: string) => {
    const base = tipo === 'RECEBER' ? receberPath : pagarPath;
    return (await api.post<{ mensagem: string }>(`${base}${id}/excluir/`, { motivo })).data;
  },

  estornarBaixa: async (baixaId: number, motivo: string) =>
    (
      await api.post<{ titulo?: TituloFinanceiro; baixa: BaixaFinanceira; credito?: CreditoFinanceiro }>(
        `${baixasPath}${baixaId}/estornar/`,
        { motivo },
      )
    ).data,

  listCreditos: (params?: ListQueryParams) => listAll<CreditoFinanceiro>(creditosPath, params),
  getCredito: async (id: number) => (await api.get<CreditoFinanceiro>(`${creditosPath}${id}/`)).data,
  createCredito: async (data: CreditoCreatePayload) =>
    (await api.post<CreditoFinanceiro>(creditosPath, data)).data,
  cancelarCredito: async (id: number, motivo: string) =>
    (await api.post<CreditoFinanceiro>(`${creditosPath}${id}/cancelar/`, { motivo })).data,
  patchCredito: async (id: number, data: CreditoUpdatePayload) =>
    (await api.patch<CreditoFinanceiro>(`${creditosPath}${id}/`, data)).data,
  excluirCredito: async (id: number, motivo: string) =>
    (await api.post<{ mensagem: string }>(`${creditosPath}${id}/excluir/`, { motivo })).data,
  aplicarCredito: async (creditoId: number, data: AplicarCreditoPayload) =>
    (
      await api.post<{ titulo: TituloFinanceiro; baixa: BaixaFinanceira; credito: CreditoFinanceiro }>(
        `${creditosPath}${creditoId}/aplicar/`,
        data,
      )
    ).data,
  abaterDevolucaoReceber: async (tituloId: number, data: AbatimentoPayload) =>
    (
      await api.post<{ titulo: TituloFinanceiro; baixa: BaixaFinanceira }>(
        `${receberPath}${tituloId}/abater-devolucao/`,
        data,
      )
    ).data,
  abaterDevolucaoPagar: async (tituloId: number, data: AbatimentoPayload) =>
    (
      await api.post<{ titulo: TituloFinanceiro; baixa: BaixaFinanceira }>(
        `${pagarPath}${tituloId}/abater-devolucao/`,
        data,
      )
    ).data,

  listContasAtivas: async () => {
    const data = await listAll<ContaFinanceira>(contasPath, { ativo: 'true', limit: 200 });
    return unwrapListResults(data);
  },

  listFormasFixas: async () =>
    (await api.get<{ formas_pagamento: FormaPagamentoFixa[]; tipos_movimento: FormaPagamentoFixa[] }>(
      'financeiro/formas-fixas/',
    )).data,

  /** Compatível com telas legadas — retorna apenas formas com movimentação real (exclui sem movimentação). */
  listFormasAtivas: async () => {
    const data = await api.get<{ formas_pagamento: FormaPagamentoFixa[] }>('financeiro/formas-fixas/');
    return data.data.formas_pagamento.filter((f) => f.codigo !== 'SEM_MOVIMENTACAO_FINANCEIRA');
  },

  relatorioContasReceber: async (params?: RelatorioQueryParams) =>
    (await api.get<RelatorioContasReceberPagar>('financeiro/relatorios/contas-receber/', { params })).data,

  relatorioContasPagar: async (params?: RelatorioQueryParams) =>
    (await api.get<RelatorioContasReceberPagar>('financeiro/relatorios/contas-pagar/', { params })).data,

  relatorioFluxoPrevisto: async (params?: RelatorioQueryParams) =>
    (await api.get<RelatorioFluxoPrevisto>('financeiro/relatorios/fluxo-previsto/', { params })).data,

  relatorioCategorias: async (params?: RelatorioQueryParams) =>
    (await api.get<RelatorioCategorias>('financeiro/relatorios/categorias/', { params })).data,

  relatorioClientes: async (params?: RelatorioQueryParams) =>
    (await api.get<RelatorioClientes>('financeiro/relatorios/clientes/', { params })).data,

  relatorioFornecedores: async (params?: RelatorioQueryParams) =>
    (await api.get<RelatorioFornecedores>('financeiro/relatorios/fornecedores/', { params })).data,

  relatorioAging: async (params?: RelatorioQueryParams) =>
    (await api.get<RelatorioAgingCrCp>('financeiro/relatorios/aging/', { params })).data,

  relatorioCentrosCusto: async (params?: RelatorioQueryParams) =>
    (await api.get<RelatorioCentrosCusto>('financeiro/relatorios/centros-custo/', { params })).data,

  relatorioFluxoCaixa: async (params?: RelatorioQueryParams) =>
    (
      await api.get<RelatorioFluxoCaixaPrevistoRealizado>('financeiro/relatorios/fluxo-caixa/', {
        params,
      })
    ).data,

  relatorioDre: async (params?: RelatorioQueryParams) =>
    (await api.get<RelatorioDreGerencial>('financeiro/relatorios/dre/', { params })).data,

  relatorioMargem: async (params?: RelatorioQueryParams) =>
    (await api.get<RelatorioMargemRealizadaPrevista>('financeiro/relatorios/margem/', { params }))
      .data,

  baixarDrePdf: async (params?: RelatorioQueryParams) => {
    const resp = await api.get<Blob>('financeiro/relatorios/dre/pdf/', {
      params,
      responseType: 'blob',
      headers: { Accept: 'application/pdf' },
    });
    return resp.data;
  },

  // Conciliação bancária (Etapa 5, item 1)
  listExtratos: (params?: ListQueryParams) =>
    listAll<ExtratoBancario>(conciliacaoExtratosPath, params),
  getExtrato: async (id: number) =>
    (await api.get<ExtratoBancario>(`${conciliacaoExtratosPath}${id}/`)).data,
  listLancamentosExtrato: (extratoId: number, params?: ListQueryParams) =>
    listAll<LancamentoExtrato>(`${conciliacaoExtratosPath}${extratoId}/lancamentos/`, params),
  listSugestoesExtrato: async (extratoId: number, lancamentoId?: number) =>
    (
      await api.get<LancamentoSugestoes[]>(`${conciliacaoExtratosPath}${extratoId}/sugestoes/`, {
        params: lancamentoId ? { lancamento_id: lancamentoId } : undefined,
      })
    ).data,
  importarExtrato: async (contaFinanceira: number, arquivo: File) => {
    const form = new FormData();
    form.append('conta_financeira', String(contaFinanceira));
    form.append('arquivo', arquivo);
    return (
      await api.post<{ extrato: ExtratoBancario; resumo: ImportarExtratoResumo }>(
        'financeiro/conciliacao/importar/',
        form,
        { headers: { 'Content-Type': 'multipart/form-data' } },
      )
    ).data;
  },
  vincularLancamento: async (lancamentoId: number, baixaId: number) =>
    (
      await api.post<LancamentoExtrato>(`${conciliacaoLancamentosPath}${lancamentoId}/vincular/`, {
        baixa_id: baixaId,
      })
    ).data,
  desvincularLancamento: async (lancamentoId: number) =>
    (
      await api.post<LancamentoExtrato>(`${conciliacaoLancamentosPath}${lancamentoId}/desvincular/`, {})
    ).data,
  ignorarLancamento: async (lancamentoId: number, motivo: string) =>
    (
      await api.post<LancamentoExtrato>(`${conciliacaoLancamentosPath}${lancamentoId}/ignorar/`, {
        motivo,
      })
    ).data,
  ponteLancamento: async (lancamentoId: number, data: PonteLancamentoPayload) =>
    (
      await api.post<LancamentoExtrato>(`${conciliacaoLancamentosPath}${lancamentoId}/ponte/`, data)
    ).data,
  resumoConciliacao: async (params: RelatorioQueryParams) =>
    (await api.get<ConciliacaoResumo>('financeiro/conciliacao/resumo/', { params })).data,
};
