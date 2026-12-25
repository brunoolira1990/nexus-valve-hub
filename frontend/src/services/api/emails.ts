import api from './config';
import { unwrapListResults, type PaginatedResponse } from '@/lib/apiList';

/** Módulo de E-mails (Onda 2, tipo Outlook): caixas próprias, leitura,
 * envio com assinatura por caixa e admin do servidor via helper. */

export type CaixaEmail = {
  id: number;
  empresa: number;
  empresa_nome: string;
  endereco: string;
  nome_exibicao: string;
  login: string;
  tem_senha: boolean;
  imap_host: string;
  imap_porta: number;
  imap_ssl: boolean;
  smtp_host: string;
  smtp_porta: number;
  smtp_starttls: boolean;
  smtp_ssl: boolean;
  assinatura_texto: string;
  assinatura_html: string;
  cor: string;
  padrao: boolean;
  ativa: boolean;
  dominio: string;
  ultimo_teste_em: string | null;
  ultimo_teste_ok: boolean | null;
  ultimo_teste_mensagem: string;
};

export type CaixaEmailPayload = Partial<Omit<CaixaEmail, 'id' | 'tem_senha' | 'empresa_nome' | 'dominio'>> & {
  senha?: string;
};

export type PastaEmail = {
  nome: string;
  rotulo: string;
  nao_lidas: number | null;
  total?: number;
};

export type EnderecoEmail = { nome: string; endereco: string };

export type MensagemResumo = {
  caixa_id: number;
  caixa_endereco: string;
  caixa_cor: string;
  empresa_id: number;
  pasta: string;
  uid: string;
  assunto: string;
  remetente: EnderecoEmail;
  destinatarios: EnderecoEmail[];
  data: string | null;
  trecho: string;
  lida: boolean;
  estrela: boolean;
  respondida: boolean;
  anexos: number;
  message_id: string;
};

export type MensagemDetalhe = MensagemResumo & {
  cc: EnderecoEmail[];
  responder_para: EnderecoEmail[];
  texto: string;
  html: string;
  anexos_lista: { indice: number; nome: string; tipo: string; tamanho: number }[];
  referencias: string;
};

export type ListaMensagens = {
  total: number;
  mensagens: MensagemResumo[];
  erros: { caixa_id: number; endereco: string; erro: string }[];
  unificada?: boolean;
  sem_caixas?: boolean;
};

export type ResumoEmails = {
  caixas: number;
  caixas_ativas: number;
  sem_senha: number;
  teste_falhou: number;
  empresas: number;
  admin_servidor: boolean;
  helper: { configurado: boolean; online: boolean; erro?: string } | null;
};

export type CaixaServidor = { endereco: string; dominio: string; uso_bytes: number | null };
export type Redirecionamento = { origem: string; destinos: string[] };

export type EnvioPayload = {
  caixa_id: number;
  para: string;
  cc?: string;
  assunto: string;
  corpo_texto: string;
  corpo_html?: string;
  em_resposta_a?: string;
  referencias?: string;
  anexos?: File[];
};

function formDataEnvio(payload: EnvioPayload): FormData {
  const fd = new FormData();
  fd.append('caixa_id', String(payload.caixa_id));
  fd.append('para', payload.para);
  fd.append('cc', payload.cc || '');
  fd.append('assunto', payload.assunto);
  fd.append('corpo_texto', payload.corpo_texto);
  fd.append('corpo_html', payload.corpo_html || '');
  fd.append('em_resposta_a', payload.em_resposta_a || '');
  fd.append('referencias', payload.referencias || '');
  (payload.anexos || []).forEach((arquivo) => fd.append('anexos', arquivo));
  return fd;
}

export const emailsService = {
  resumo: async () => (await api.get<ResumoEmails>('emails/resumo/')).data,

  minhasCaixas: async (): Promise<CaixaEmail[]> => {
    const { data } = await api.get<CaixaEmail[] | PaginatedResponse<CaixaEmail>>('emails/caixas/');
    return unwrapListResults(data);
  },
  criarCaixa: async (payload: CaixaEmailPayload) =>
    (await api.post<CaixaEmail>('emails/caixas/', payload)).data,
  atualizarCaixa: async (id: number, payload: CaixaEmailPayload) =>
    (await api.patch<CaixaEmail>(`emails/caixas/${id}/`, payload)).data,
  apagarCaixa: async (id: number) => {
    await api.delete(`emails/caixas/${id}/`);
  },
  testarCaixa: async (id: number) =>
    (await api.post<{ ok: boolean; mensagem: string }>(`emails/caixas/${id}/testar/`)).data,

  pastas: async (caixaId: number): Promise<PastaEmail[]> =>
    (await api.get<{ pastas: PastaEmail[] }>(`emails/caixas/${caixaId}/pastas/`)).data.pastas,

  mensagens: async (params: {
    caixa: number | 'todas';
    pasta?: string;
    busca?: string;
    limite?: number;
    deslocamento?: number;
  }) => (await api.get<ListaMensagens>('emails/mensagens/', { params })).data,

  mensagem: async (caixaId: number, uid: string, pasta: string) =>
    (
      await api.get<MensagemDetalhe>(`emails/caixas/${caixaId}/mensagens/${uid}/`, {
        params: { pasta },
      })
    ).data,

  baixarAnexo: async (caixaId: number, uid: string, pasta: string, indice: number, nome: string) => {
    const { data } = await api.get(
      `emails/caixas/${caixaId}/mensagens/${uid}/anexos/${indice}/`,
      { params: { pasta }, responseType: 'blob' },
    );
    const url = URL.createObjectURL(data as Blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = nome;
    link.click();
    URL.revokeObjectURL(url);
  },

  acaoMensagem: async (
    caixaId: number,
    uid: string,
    acao: string,
    pasta: string,
    destino?: string,
  ) =>
    (
      await api.post(`emails/caixas/${caixaId}/mensagens/${uid}/acao/`, {
        acao,
        pasta,
        destino: destino || '',
      })
    ).data,

  enviar: async (payload: EnvioPayload) =>
    (
      await api.post<{ enviado: boolean; recusados: string[]; salvo_enviados: boolean }>(
        'emails/enviar/',
        formDataEnvio(payload),
        { headers: { 'Content-Type': 'multipart/form-data' } },
      )
    ).data,

  salvarRascunho: async (payload: EnvioPayload) =>
    (
      await api.post<{ salvo: boolean; pasta: string }>('emails/rascunho/', formDataEnvio(payload), {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
    ).data,

  // Admin do servidor (helper) — só admin global no backend.
  adminStatus: async () =>
    (await api.get<{ configurado: boolean; online: boolean; dominios?: string[]; caixas?: number; uso_bytes?: number; erro?: string }>(
      'emails/admin/status/',
    )).data,
  adminCaixas: async () =>
    (await api.get<{ caixas: CaixaServidor[]; dominios: string[] }>('emails/admin/caixas/')).data,
  adminCriarCaixa: async (endereco: string, senha: string) =>
    (await api.post('emails/admin/caixas/', { endereco, senha })).data,
  adminTrocarSenha: async (endereco: string, senha: string) =>
    (await api.post('emails/admin/caixas/senha/', { endereco, senha })).data,
  adminApagarCaixa: async (endereco: string, apagarMensagens: boolean) =>
    (await api.post('emails/admin/caixas/apagar/', {
      endereco,
      apagar_mensagens: apagarMensagens,
    })).data,
  adminRedirecionamentos: async () =>
    (await api.get<{ redirecionamentos: Redirecionamento[] }>('emails/admin/redirecionamentos/')).data,
  adminSalvarRedirecionamento: async (origem: string, destinos: string) =>
    (await api.post('emails/admin/redirecionamentos/', { origem, destinos })).data,
  adminApagarRedirecionamento: async (origem: string) =>
    (await api.post('emails/admin/redirecionamentos/apagar/', { origem })).data,
};
