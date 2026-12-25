/**
 * Contábil + SPED (Onda 2, Módulo 11).
 *
 * Contrato de API combinado com o backend (base relativa, ver
 * services/api/contabilOnda2.ts). Valores monetários podem vir como
 * string (Decimal serializado) ou number — sempre exibir com fmtMoeda.
 */

export type ValorMonetario = string | number;

export type StatusLancamento = 'RASCUNHO' | 'POSTADO' | 'ESTORNADO';

export type TipoPartida = 'D' | 'C';

export type EventoMapeamentoContabil =
  | 'VENDA_NFE'
  | 'COMPRA_NFE'
  | 'RECEBIMENTO'
  | 'PAGAMENTO'
  | 'IMPOSTO_APURADO';

export const EVENTOS_MAPEAMENTO: Array<{
  value: EventoMapeamentoContabil;
  label: string;
}> = [
  { value: 'VENDA_NFE', label: 'Venda (NF-e de saída)' },
  { value: 'COMPRA_NFE', label: 'Compra (NF-e de entrada)' },
  { value: 'RECEBIMENTO', label: 'Recebimento de cliente' },
  { value: 'PAGAMENTO', label: 'Pagamento a fornecedor' },
  { value: 'IMPOSTO_APURADO', label: 'Imposto apurado' },
];

/**
 * Tipos de obrigação SPED oferecidos na criação. O contrato não enumera os
 * valores de `tipo`; se o backend usar outros códigos, ajustar só aqui.
 */
export const TIPOS_OBRIGACAO_SPED: Array<{ value: string; label: string }> = [
  { value: 'EFD_ICMS_IPI', label: 'EFD ICMS/IPI' },
  { value: 'EFD_CONTRIBUICOES', label: 'EFD Contribuições (PIS/COFINS)' },
  { value: 'ECD', label: 'ECD (contábil)' },
  { value: 'ECF', label: 'ECF (fiscal)' },
  { value: 'EFD_REINF', label: 'EFD-Reinf' },
];

/** Conta do plano de contas (GET contas/, existente) para selects. */
export interface ContaPlano {
  id: number;
  codigo: string;
  nome: string;
  tipo: string;
  pai_id: number | null;
  /** Presente quando o serializer expõe o campo (Módulo 11); filhos podem não trazer. */
  analitica?: boolean;
  filhos?: ContaPlano[];
}

export interface PartidaLancamento {
  id: number;
  conta: number;
  conta_codigo: string;
  conta_nome: string;
  tipo: TipoPartida;
  valor: ValorMonetario;
}

export interface LancamentoContabil {
  id: number;
  numero: string;
  empresa: number | null;
  data: string;
  historico: string;
  origem: string;
  origem_label: string;
  referencia: string;
  status: StatusLancamento;
  status_label: string;
  valor_total: ValorMonetario;
  partidas: PartidaLancamento[];
  criado_em: string;
}

export interface PartidaLancamentoPayload {
  conta: number;
  tipo: TipoPartida;
  /** Decimal como string (ex.: "1500.00"), como nos demais módulos. */
  valor: string;
}

export interface LancamentoContabilPayload {
  data: string;
  historico: string;
  partidas: PartidaLancamentoPayload[];
}

export interface GerarAutomaticosResultado {
  criados: number;
  existentes: number;
  ignorados: number;
  mensagens: string[];
}

export interface SeedPlanoResultado {
  criadas: number;
  existentes: number;
}

export interface PendenciaContabil {
  tipo: string;
  titulo: string;
  detalhe: string;
}

export interface PainelContabil {
  competencia: string;
  kpis: {
    lancamentos_mes: number;
    postados: number;
    rascunhos: number;
    valor_postado: ValorMonetario;
    resultado_mes: ValorMonetario;
    obrigacoes_pendentes: number;
    obrigacoes_vencidas: number;
    mapeamentos_faltantes: number;
  };
  pendencias: PendenciaContabil[];
  ultimos_lancamentos: LancamentoContabil[];
  obrigacoes: ObrigacaoSped[];
}

export interface LinhaBalanceteOnda2 {
  conta_id: number;
  codigo: string;
  nome: string;
  natureza: string;
  saldo_anterior: ValorMonetario;
  debitos: ValorMonetario;
  creditos: ValorMonetario;
  saldo_atual: ValorMonetario;
}

export interface BalanceteOnda2 {
  linhas: LinhaBalanceteOnda2[];
  totais: {
    debitos: ValorMonetario;
    creditos: ValorMonetario;
  };
}

export interface LinhaResultado {
  codigo: string;
  nome: string;
  valor: ValorMonetario;
}

export interface DreContabil {
  receitas: LinhaResultado[];
  custos_despesas: LinhaResultado[];
  total_receitas: ValorMonetario;
  total_custos_despesas: ValorMonetario;
  resultado: ValorMonetario;
}

export interface BalancoContabil {
  ativo: LinhaResultado[];
  passivo: LinhaResultado[];
  patrimonio: LinhaResultado[];
  total_ativo: ValorMonetario;
  total_passivo_pl: ValorMonetario;
  resultado_acumulado: ValorMonetario;
  diferenca: ValorMonetario;
  confere: boolean;
}

export interface MapeamentoContabil {
  id: number;
  empresa: number | null;
  evento: EventoMapeamentoContabil;
  evento_label: string;
  conta_debito: number;
  conta_debito_codigo: string;
  conta_debito_nome: string;
  conta_credito: number;
  conta_credito_codigo: string;
  conta_credito_nome: string;
  ativo: boolean;
}

export interface MapeamentoContabilPayload {
  evento: EventoMapeamentoContabil;
  conta_debito: number;
  conta_credito: number;
}

export interface ValidacaoSped {
  ok: boolean;
  erros: string[];
  avisos: string[];
}

export interface ObrigacaoSped {
  id: number;
  empresa: number | null;
  empresa_nome: string;
  /** Pode vir mascarado ou completo; a tela sempre mascara ao exibir. */
  empresa_cnpj: string;
  tipo: string;
  tipo_label: string;
  ano: number;
  mes: number;
  competencia: string;
  status: string;
  status_label: string;
  prazo: string | null;
  arquivo_nome: string | null;
  hash_arquivo: string | null;
  linhas: number;
  gerado_em: string | null;
  validacao: ValidacaoSped | null;
  observacao: string;
}

export interface ObrigacaoSpedPayload {
  tipo: string;
  ano: number;
  mes: number;
}
