import api from './config';
import type { DocumentosDisponiveis, OpcaoMotorista, ParadaRota, RotaMotorista } from '@/types/expedicao';

export type Geo = { latitude?: number; longitude?: number };

export function capturarGeo(): Promise<Geo> {
  return new Promise((resolve) => {
    if (!navigator.geolocation) {
      resolve({});
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => resolve({ latitude: pos.coords.latitude, longitude: pos.coords.longitude }),
      () => resolve({}),
      { timeout: 6000, maximumAge: 60000 },
    );
  });
}

export const motoristaService = {
  rota: async (data?: string, motorista?: number) =>
    (
      await api.get<RotaMotorista>('motorista/rota/', {
        params: { data: data || undefined, motorista: motorista || undefined },
      })
    ).data,
  opcoes: async () => (await api.get<OpcaoMotorista[]>('motorista/opcoes/')).data,
  acao: async (id: number, acao: 'sair' | 'chegar' | 'ocorrencia', descricao = '') => {
    const geo = await capturarGeo();
    return (
      await api.post<ParadaRota>(`motorista/paradas/${id}/acao/`, {
        acao,
        descricao,
        ...geo,
      })
    ).data;
  },
  concluir: async (
    id: number,
    dados: {
      recebedor_nome: string;
      recebedor_documento?: string;
      observacao?: string;
      assinatura?: Blob | null;
      foto?: File | null;
      arquivo?: File | null;
    },
  ) => {
    const geo = await capturarGeo();
    const fd = new FormData();
    fd.append('recebedor_nome', dados.recebedor_nome);
    if (dados.recebedor_documento) fd.append('recebedor_documento', dados.recebedor_documento);
    if (dados.observacao) fd.append('observacao', dados.observacao);
    if (geo.latitude !== undefined) fd.append('latitude', String(geo.latitude));
    if (geo.longitude !== undefined) fd.append('longitude', String(geo.longitude));
    if (dados.assinatura) fd.append('assinatura', dados.assinatura, 'assinatura.png');
    if (dados.foto) fd.append('foto', dados.foto);
    if (dados.arquivo) fd.append('arquivo', dados.arquivo);
    return (
      await api.post<{ ok: boolean; parada: ParadaRota }>(
        `motorista/paradas/${id}/concluir/`,
        fd,
        { headers: { 'Content-Type': 'multipart/form-data' } },
      )
    ).data;
  },
  reordenar: async (ids: number[]) =>
    (await api.post('motorista/rota/reordenar/', { ids })).data,
  documentos: async (busca = '') =>
    (
      await api.get<DocumentosDisponiveis>('motorista/documentos/', {
        params: { busca: busca || undefined },
      })
    ).data,
  adicionarParada: async (dados: {
    documento_tipo: 'nfe' | 'pedido_compra';
    documento_id: number;
    destino_tipo?: 'CLIENTE' | 'TRANSPORTADORA';
    data?: string;
  }) => (await api.post<ParadaRota>('motorista/rota/adicionar/', dados)).data,
  conferirCarga: async (
    id: number,
    itens: Array<{
      id: number;
      quantidade_motorista: string;
      divergencia_motivo?: string;
    }>,
  ) =>
    (
      await api.post<{ ok: boolean; conferidos: number; divergencias: number; parada: ParadaRota }>(
        `motorista/paradas/${id}/conferir-carga/`,
        { itens },
      )
    ).data,
};
