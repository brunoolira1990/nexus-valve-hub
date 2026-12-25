import api from './config';

/**
 * Consulta em linguagem natural ao ERP (Onda 2, sem custo/LLM):
 * interpretador determinístico no backend — ver docs/ia-erp-onda2.md.
 * A empresa ativa vai no header X-Empresa-Id pelo interceptor da API.
 */

export type ConsultaNaturalSugestao = {
  intencao: string;
  rotulo: string;
  pergunta: string;
};

export type ConsultaNaturalValor = {
  rotulo: string;
  valor: string | number;
  formato: 'moeda' | 'inteiro' | 'quantidade';
};

export type ConsultaNaturalItem = {
  titulo: string;
  subtitulo: string;
  valor: string | number;
  formato: 'moeda' | 'inteiro' | 'quantidade';
};

export type ConsultaNaturalResposta = {
  reconhecida: boolean | null;
  pergunta: string;
  intencao?: string | null;
  rotulo?: string | null;
  resposta?: string;
  valor_principal?: ConsultaNaturalValor | null;
  detalhes?: ConsultaNaturalValor[];
  itens?: ConsultaNaturalItem[];
  link?: { rotulo: string; url: string } | null;
  periodo?: { rotulo: string; inicio: string; fim: string } | null;
  escopo: { descricao: string; empresa_ids: number[] | null };
  sugestoes: ConsultaNaturalSugestao[];
};

export const consultaNaturalService = {
  sugestoes: async () =>
    (await api.get<ConsultaNaturalResposta>('consulta-natural/')).data,
  perguntar: async (pergunta: string) =>
    (
      await api.get<ConsultaNaturalResposta>('consulta-natural/', {
        params: { pergunta },
      })
    ).data,
};
