import api from './config';

/** Guias DIFAL/FCP por UF (Etapa 4) — geração assistida a partir da NF-e. */

export type GuiaDifalTipo = 'DIFAL' | 'FCP';
export type GuiaDifalStatus = 'GERADA' | 'PAGA' | 'CANCELADA';
export type GuiaDifalRegime = 'OPERACAO' | 'APURACAO';

export interface GuiaDifalFcp {
  id: number;
  nfe_saida: number;
  nfe_numero: string;
  nfe_chave_acesso: string;
  cliente_nome: string;
  tipo: GuiaDifalTipo;
  tipo_label: string;
  uf_destino: string;
  canal: string;
  canal_label: string;
  portal_nome: string;
  portal_url: string;
  regime: GuiaDifalRegime;
  regime_label: string;
  receita_codigo: string;
  receita_confirmada: boolean;
  valor: string;
  vencimento: string;
  status: GuiaDifalStatus;
  status_label: string;
  vencida: boolean;
  numero_guia: string;
  linha_digitavel: string;
  codigo_barras: string;
  emitida_no_portal_em: string | null;
  tem_pdf_guia: boolean;
  tem_comprovante: boolean;
  paga_em: string | null;
  valor_pago: string | null;
  titulo_pagar: number | null;
  titulo_numero: string;
  snapshot_dados: GuiaDadosAssistidos & Record<string, unknown>;
  observacoes: string;
  cancelada_em: string | null;
  motivo_cancelamento: string;
  criado_em: string;
  atualizado_em: string;
  criada_agora?: boolean;
}

export interface GuiaDadosAssistidos {
  emitente?: { razao_social: string; cnpj: string; ie: string; uf: string; cidade: string };
  destinatario?: {
    razao_social: string; nome_fantasia: string; cnpj: string; ie: string;
    uf: string; cidade: string;
  };
  nfe?: {
    id: number; numero_interno: string; numero_nfe: string; serie_nfe: string;
    chave_acesso: string; data_emissao: string; valor_total: string;
    ind_final: string; ind_ie_dest: string; ambiente_emissao: string;
    status_emissao_sefaz: string;
  };
  valores?: { v_icms_uf_dest: string; v_fcp_uf_dest: string; fonte: string };
}

export interface ConfigGuiaUf {
  uf: string;
  canal: string;
  portal_nome: string;
  portal_url: string;
  receita_difal_operacao: string;
  receita_difal_apuracao: string;
  receita_fcp_operacao: string;
  receita_fcp_apuracao: string;
  fcp_guia_separada: boolean | null;
  receitas_confirmadas: boolean;
  observacoes: string;
  fonte: string;
}

export interface PropostaGuias {
  nfe_id: number;
  uf_destino: string;
  config: ConfigGuiaUf | null;
  regime: GuiaDifalRegime;
  valores: { v_icms_uf_dest: string; v_fcp_uf_dest: string; fonte: string };
  guias_propostas: Array<{
    tipo: GuiaDifalTipo;
    valor: string;
    receita_codigo: string;
    vencimento: string;
    ja_existe: boolean;
    guia_existente_id: number | null;
  }>;
  guias_existentes: GuiaDifalFcp[];
  dados_assistidos: GuiaDadosAssistidos;
  alertas: string[];
  bloqueios: string[];
  pode_gerar: boolean;
}

export interface FiltrosGuias {
  uf?: string;
  status?: string;
  tipo?: string;
  nfe_saida?: number;
  vencimento_de?: string;
  vencimento_ate?: string;
}

const BASE = '/fiscal/guias-difal-fcp';

function baixarArquivo(url: string, nome: string) {
  return api.get(url, { responseType: 'blob' }).then((res) => {
    const blobUrl = URL.createObjectURL(res.data as Blob);
    const a = document.createElement('a');
    a.href = blobUrl;
    a.download = nome;
    a.click();
    window.setTimeout(() => URL.revokeObjectURL(blobUrl), 60_000);
  });
}

export const guiasDifalService = {
  async listar(filtros: FiltrosGuias = {}): Promise<GuiaDifalFcp[]> {
    const params = Object.fromEntries(
      Object.entries(filtros).filter(([, v]) => v !== undefined && v !== ''),
    );
    const { data } = await api.get(BASE + '/', { params });
    return Array.isArray(data) ? data : (data.results ?? []);
  },
  async obter(id: number): Promise<GuiaDifalFcp> {
    const { data } = await api.get(`${BASE}/${id}/`);
    return data;
  },
  async proposta(nfeSaidaId: number, regime: GuiaDifalRegime = 'OPERACAO'): Promise<PropostaGuias> {
    const { data } = await api.get(`${BASE}/proposta/`, {
      params: { nfe_saida: nfeSaidaId, regime },
    });
    return data;
  },
  async gerar(payload: {
    nfe_saida: number;
    regime: GuiaDifalRegime;
    vencimento?: string;
    valores?: Partial<Record<GuiaDifalTipo, string>>;
    receitas?: Partial<Record<GuiaDifalTipo, string>>;
  }): Promise<{ guias: GuiaDifalFcp[]; alertas: string[] }> {
    const { data } = await api.post(`${BASE}/gerar/`, payload);
    return data;
  },
  async registrarDadosPortal(id: number, form: FormData): Promise<GuiaDifalFcp> {
    const { data } = await api.post(`${BASE}/${id}/dados-portal/`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },
  async marcarPaga(id: number, form: FormData): Promise<GuiaDifalFcp> {
    const { data } = await api.post(`${BASE}/${id}/marcar-paga/`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },
  async cancelar(id: number, motivo: string): Promise<GuiaDifalFcp> {
    const { data } = await api.post(`${BASE}/${id}/cancelar/`, { motivo });
    return data;
  },
  async configUfs(): Promise<ConfigGuiaUf[]> {
    const { data } = await api.get(`${BASE}/config-ufs/`);
    return data.results ?? [];
  },
  baixarPdf(id: number) {
    return baixarArquivo(`${BASE}/${id}/baixar-pdf/`, `guia-difal-fcp-${id}.pdf`);
  },
  baixarComprovante(id: number) {
    return baixarArquivo(
      `${BASE}/${id}/baixar-comprovante/`,
      `comprovante-guia-difal-fcp-${id}.pdf`,
    );
  },
};

export function formatBRL(valor: string | number | null | undefined): string {
  const numero = Number(valor ?? 0);
  return numero.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

export function formatDataBr(iso: string | null | undefined): string {
  if (!iso) return '—';
  const [ano, mes, dia] = iso.slice(0, 10).split('-');
  return ano && mes && dia ? `${dia}/${mes}/${ano}` : iso;
}
