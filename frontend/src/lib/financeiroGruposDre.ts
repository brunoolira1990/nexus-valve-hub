export type GrupoDREOpcao = {
  codigo: string;
  label: string;
};

export const GRUPOS_DRE_OPCOES: GrupoDREOpcao[] = [
  { codigo: 'RECEITA_BRUTA', label: 'Receita bruta' },
  { codigo: 'DEDUCOES_RECEITA', label: 'Deduções e tributos sobre vendas' },
  { codigo: 'CUSTO_PRODUTOS_SERVICOS', label: 'Custos de mercadorias e serviços (CMV/CSP)' },
  { codigo: 'DESPESA_COMERCIAL', label: 'Despesas comerciais' },
  { codigo: 'DESPESA_ADMINISTRATIVA', label: 'Despesas administrativas' },
  { codigo: 'DESPESA_OPERACIONAL_LOGISTICA', label: 'Despesas operacionais e logísticas' },
  { codigo: 'RECEITA_FINANCEIRA', label: 'Receitas financeiras' },
  { codigo: 'DESPESA_FINANCEIRA', label: 'Despesas financeiras' },
  { codigo: 'OUTRAS_RECEITAS', label: 'Outras receitas operacionais' },
  { codigo: 'OUTRAS_DESPESAS', label: 'Outras despesas operacionais' },
  { codigo: 'NAO_OPERACIONAL', label: 'Não operacional / movimentação patrimonial' },
];

export const GRUPO_DRE_LABEL_MAP: Record<string, string> = Object.fromEntries(
  GRUPOS_DRE_OPCOES.map((g) => [g.codigo, g.label]),
);
