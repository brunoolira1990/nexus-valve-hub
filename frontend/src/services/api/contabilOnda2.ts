import api from './config';
import type {
  BalanceteOnda2,
  BalancoContabil,
  ContaPlano,
  DreContabil,
  GerarAutomaticosResultado,
  LancamentoContabil,
  LancamentoContabilPayload,
  MapeamentoContabil,
  MapeamentoContabilPayload,
  ObrigacaoSped,
  ObrigacaoSpedPayload,
  PainelContabil,
  SeedPlanoResultado,
} from '@/types/contabilOnda2';

type ListResponse<T> = T[] | { results?: T[] };

function unwrapList<T>(payload: ListResponse<T>): T[] {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.results)) return payload.results;
  throw new Error('Resposta inesperada da API contábil (Módulo 11).');
}

/** GET contas/ pode vir aninhado (filhos); achata e ordena por código. */
function flattenContas(rows: ContaPlano[]): ContaPlano[] {
  const map = new Map<number, ContaPlano>();
  const visit = (conta: ContaPlano) => {
    if (!conta?.id || map.has(conta.id)) return;
    const { filhos, ...rest } = conta;
    map.set(conta.id, { ...rest, filhos: undefined });
    (filhos ?? []).forEach(visit);
  };
  rows.forEach(visit);
  return Array.from(map.values()).sort((a, b) =>
    a.codigo.localeCompare(b.codigo, 'pt-BR'),
  );
}

/**
 * O backend pode mandar validacao como {} (ainda não validado) e
 * arquivo_nome/hash_arquivo como string vazia; normaliza para null.
 */
function normalizeObrigacao(obrigacao: ObrigacaoSped): ObrigacaoSped {
  const validacao = obrigacao.validacao;
  return {
    ...obrigacao,
    arquivo_nome: obrigacao.arquivo_nome || null,
    hash_arquivo: obrigacao.hash_arquivo || null,
    validacao:
      validacao &&
      Array.isArray(validacao.erros) &&
      Array.isArray(validacao.avisos)
        ? { ok: Boolean(validacao.ok), erros: validacao.erros, avisos: validacao.avisos }
        : null,
  };
}

export const contabilOnda2Service = {
  painel: async (ano: number, mes: number) => {
    const painel = (
      await api.get<PainelContabil>('contabil/lancamentos-contabeis/painel/', {
        params: { ano, mes },
      })
    ).data;
    return {
      ...painel,
      obrigacoes: (painel.obrigacoes ?? []).map(normalizeObrigacao),
    };
  },

  listLancamentos: async (params?: {
    search?: string;
    status?: string;
    ano?: number;
    mes?: number;
  }) =>
    unwrapList(
      (
        await api.get<ListResponse<LancamentoContabil>>(
          'contabil/lancamentos-contabeis/',
          {
            params: {
              search: params?.search || undefined,
              status: params?.status || undefined,
              ano: params?.ano,
              mes: params?.mes,
            },
          },
        )
      ).data,
    ),

  getLancamento: async (id: number) =>
    (await api.get<LancamentoContabil>(`contabil/lancamentos-contabeis/${id}/`))
      .data,

  createLancamento: async (dados: LancamentoContabilPayload) =>
    (
      await api.post<LancamentoContabil>('contabil/lancamentos-contabeis/', dados)
    ).data,

  postarLancamento: async (id: number) =>
    (
      await api.post<LancamentoContabil>(
        `contabil/lancamentos-contabeis/${id}/postar/`,
        {},
      )
    ).data,

  estornarLancamento: async (id: number, motivo: string) =>
    (
      await api.post<LancamentoContabil>(
        `contabil/lancamentos-contabeis/${id}/estornar/`,
        { motivo },
      )
    ).data,

  gerarAutomaticos: async (ano: number, mes: number) =>
    (
      await api.post<GerarAutomaticosResultado>(
        'contabil/lancamentos-contabeis/gerar-automaticos/',
        { ano, mes },
      )
    ).data,

  balancete: async (ano: number, mes: number) =>
    (
      await api.get<BalanceteOnda2>('contabil/relatorios/balancete/', {
        params: { ano, mes },
      })
    ).data,

  dre: async (ano: number, mes: number) =>
    (
      await api.get<DreContabil>('contabil/relatorios/dre/', {
        params: { ano, mes },
      })
    ).data,

  balanco: async (ano: number, mes: number) =>
    (
      await api.get<BalancoContabil>('contabil/relatorios/balanco/', {
        params: { ano, mes },
      })
    ).data,

  listMapeamentos: async () =>
    unwrapList(
      (await api.get<ListResponse<MapeamentoContabil>>('contabil/mapeamentos/'))
        .data,
    ),

  createMapeamento: async (dados: MapeamentoContabilPayload) =>
    (await api.post<MapeamentoContabil>('contabil/mapeamentos/', dados)).data,

  seedPlano: async () =>
    (await api.post<SeedPlanoResultado>('contabil/plano/seed/', {})).data,

  listObrigacoes: async (empresaId?: string) =>
    unwrapList(
      (
        await api.get<ListResponse<ObrigacaoSped>>('contabil/obrigacoes-sped/', {
          params: empresaId ? { empresa: empresaId } : undefined,
          headers: empresaId ? { 'X-Empresa-Id': empresaId } : undefined,
        })
      ).data,
    ).map(normalizeObrigacao),

  createObrigacao: async (dados: ObrigacaoSpedPayload) =>
    normalizeObrigacao(
      (await api.post<ObrigacaoSped>('contabil/obrigacoes-sped/', dados)).data,
    ),

  gerarObrigacao: async (id: number) =>
    normalizeObrigacao(
      (await api.post<ObrigacaoSped>(`contabil/obrigacoes-sped/${id}/gerar/`, {}))
        .data,
    ),

  validarObrigacao: async (id: number) =>
    normalizeObrigacao(
      (
        await api.post<ObrigacaoSped>(`contabil/obrigacoes-sped/${id}/validar/`, {})
      ).data,
    ),

  marcarEntregue: async (id: number, observacao: string) =>
    normalizeObrigacao(
      (
        await api.post<ObrigacaoSped>(
          `contabil/obrigacoes-sped/${id}/marcar-entregue/`,
          { observacao },
        )
      ).data,
    ),

  /** Baixa o arquivo texto da obrigação (blob) e dispara o download. */
  baixarObrigacao: async (id: number, nomeArquivo?: string) => {
    const resposta = await api.get<Blob>(`contabil/obrigacoes-sped/${id}/baixar/`, {
      responseType: 'blob',
    });
    const url = URL.createObjectURL(resposta.data);
    try {
      const link = document.createElement('a');
      link.href = url;
      link.download = nomeArquivo || `sped-obrigacao-${id}.txt`;
      document.body.appendChild(link);
      link.click();
      link.remove();
    } finally {
      URL.revokeObjectURL(url);
    }
  },

  /** Plano de contas existente (GET contas/) para os selects de conta. */
  listContas: async () =>
    flattenContas(unwrapList((await api.get<ListResponse<ContaPlano>>('contas/')).data)),
};
