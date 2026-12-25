import api from './config';

/** Módulo Contador (redesenho Onda 2): painel, pacote, checklist, histórico. */

export type ContadorEmpresa = {
  id: number;
  razao_social: string;
  nome_fantasia: string;
  cnpj_mascarado: string;
  sufixo_cnpj: string;
  eh_matriz: boolean;
  eh_filial: boolean;
  empresa_pai_id: number | null;
  uf: string;
  regime_tributario: string;
  certificado_validade: string | null;
};

export type ContadorPendencia = {
  empresa_id: number;
  empresa_nome: string;
  tipo: string;
  titulo: string;
  detalhe: string;
  severidade: 'erro' | 'alerta';
  rota: string | null;
};

export type ContadorRegistro = {
  id: number;
  tipo: string;
  tipo_label: string;
  canal: string;
  canal_label: string;
  empresa_id: number | null;
  empresa_nome: string;
  empresas_ids: number[];
  competencia: string;
  periodo_inicio: string | null;
  periodo_fim: string | null;
  nome_arquivo: string;
  tamanho_bytes: number;
  total_arquivos: number;
  sha256: string;
  destinatario: string;
  observacao: string;
  usuario_nome: string;
  criado_em: string | null;
};

export type PainelContador = {
  competencia: string;
  ano: number;
  mes: number;
  modo_escopo: string;
  empresas: (ContadorEmpresa & {
    documentos: {
      total_arquivos: number;
      sem_xml: number;
      valor_total: string;
      por_tipo: Record<string, { arquivos: number; sem_xml: number }>;
    };
    checklist: { total: number; concluidos: number };
    apuracao_status: string | null;
    periodo_contabil: string;
  })[];
  kpis: {
    empresas: number;
    documentos: number;
    sem_xml: number;
    pendencias: number;
    pendencias_criticas: number;
    checklist_total: number;
    checklist_concluidos: number;
    valor_documentos: string;
  };
  pendencias: ContadorPendencia[];
  ultimos_registros: ContadorRegistro[];
};

export type PacoteResumo = {
  competencia: string;
  ano: number;
  mes: number;
  modo_escopo: string;
  empresas: {
    empresa: ContadorEmpresa;
    total_arquivos: number;
    sem_xml: number;
    valor_total: string;
    por_tipo: Record<string, { arquivos: number; sem_xml: number }>;
  }[];
  total_arquivos_xml: number;
  sem_xml: number;
  faltantes: {
    empresa_id: number;
    empresa_nome: string;
    tipo: string;
    numero: string;
    motivo: string;
    data: string | null;
    valor: string | null;
  }[];
};

export type ChecklistItem = {
  id: number;
  empresa_id: number;
  empresa_nome: string;
  ano: number;
  mes: number;
  competencia: string;
  codigo: string;
  titulo: string;
  descricao: string;
  categoria: string;
  categoria_label: string;
  responsavel: string;
  responsavel_label: string;
  prazo: string | null;
  vencido: boolean;
  status: string;
  status_label: string;
  observacao: string;
  concluido_em: string | null;
  concluido_por_nome: string;
};

export type ObrigacaoSpedResumo = {
  id: number;
  empresa_id: number;
  empresa_nome: string;
  tipo: string;
  tipo_label: string;
  competencia: string;
  status: string;
  status_label: string;
  prazo: string | null;
  vencido: boolean;
  arquivo_nome: string;
  linhas: number;
  rota: string;
};

export type ChecklistContador = {
  competencia: string;
  ano: number;
  mes: number;
  modo_escopo: string;
  empresas: ContadorEmpresa[];
  itens: ChecklistItem[];
  obrigacoes_sped: ObrigacaoSpedResumo[];
};

export type ContadorExportarXmlsParams = {
  inicio: string;
  fim: string;
  tipo: 'nfe_saida' | 'nfe_entrada' | 'cte' | 'nfse' | 'todos';
};

async function baixarBlob(path: string, params: Record<string, unknown>): Promise<Blob> {
  try {
    const response = await api.get<Blob>(path, {
      params,
      responseType: 'blob',
      headers: { Accept: '*/*' },
    });
    return response.data;
  } catch (err: unknown) {
    const ax = err as { response?: { data?: Blob; status?: number } };
    const blob = ax.response?.data;
    if (blob instanceof Blob) {
      try {
        const j = JSON.parse(await blob.text()) as { detail?: string };
        if (j.detail) throw new Error(j.detail);
      } catch (e) {
        if (e instanceof Error && e.message && !e.message.startsWith('Unexpected')) throw e;
      }
    }
    throw err;
  }
}

export function salvarBlob(blob: Blob, nome: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = nome;
  a.click();
  URL.revokeObjectURL(url);
}

export const contadorService = {
  painel: async (ano: number, mes: number): Promise<PainelContador> => {
    const r = await api.get<PainelContador>('contador/painel/', { params: { ano, mes } });
    return r.data;
  },
  pacoteResumo: async (ano: number, mes: number): Promise<PacoteResumo> => {
    const r = await api.get<PacoteResumo>('contador/pacote-fechamento/resumo/', {
      params: { ano, mes },
    });
    return r.data;
  },
  baixarPacote: (ano: number, mes: number): Promise<Blob> =>
    baixarBlob('contador/pacote-fechamento/baixar/', { ano, mes }),
  exportarXmls: (params: ContadorExportarXmlsParams): Promise<Blob> =>
    baixarBlob('contador/exportar-xmls/', { ...params }),
  checklist: async (ano: number, mes: number): Promise<ChecklistContador> => {
    const r = await api.get<ChecklistContador>('contador/checklist/', {
      params: { ano, mes },
    });
    return r.data;
  },
  atualizarChecklistItem: async (
    id: number,
    dados: { status?: string; observacao?: string; prazo?: string | null },
  ): Promise<ChecklistItem> => {
    const r = await api.patch<ChecklistItem>(`contador/checklist/${id}/`, dados);
    return r.data;
  },
  historico: async (params?: {
    tipo?: string;
    search?: string;
  }): Promise<{ count: number; results: ContadorRegistro[] }> => {
    const r = await api.get('contador/historico/', { params });
    return r.data;
  },
  registrarEnvio: async (dados: {
    ano: number;
    mes: number;
    canal: string;
    destinatario?: string;
    observacao?: string;
    nome_arquivo?: string;
  }): Promise<ContadorRegistro> => {
    const r = await api.post<ContadorRegistro>('contador/historico/', dados);
    return r.data;
  },
};
