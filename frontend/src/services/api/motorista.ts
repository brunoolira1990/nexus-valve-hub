import api from './config';
import {
  blobParaArquivoGuardado,
  descartarRegistro,
  enviarRegistrosPendentes,
  guardarDespesas,
  guardarDocumentos,
  guardarRegistro,
  guardarRota,
  listarRegistrosPendentes,
  semInternetAgora,
  type ArquivoGuardado,
  type RegistroPendente,
  type TipoRegistro,
} from './motoristaOffline';
import type {
  DespesasRota,
  MelhorRotaPreparada,
  DocumentosDisponiveis,
  OpcaoMotorista,
  RotaMotorista,
} from '@/types/expedicao';

export type Geo = { latitude?: number; longitude?: number };

/**
 * Localização é um extra do registro — nunca pode travar o clique.
 * Sem permissão já concedida, não abre o pedido do navegador no meio da
 * ação (o pedido pendente segurava Saí/Cheguei para sempre, sem nenhum
 * retorno na tela: o "não dá pra clicar" de 26/12/2026). Com permissão,
 * espera no máximo 2,5 s e segue sem localização se não vier.
 */
export async function capturarGeo(): Promise<Geo> {
  if (!navigator.geolocation) return {};
  try {
    const permissao = await navigator.permissions?.query({ name: 'geolocation' });
    if (permissao && permissao.state !== 'granted') return {};
  } catch {
    return {};
  }
  return new Promise((resolve) => {
    const limite = setTimeout(() => resolve({}), 2500);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        clearTimeout(limite);
        resolve({ latitude: pos.coords.latitude, longitude: pos.coords.longitude });
      },
      () => {
        clearTimeout(limite);
        resolve({});
      },
      { timeout: 2500, maximumAge: 60000 },
    );
  });
}

export type ResultadoRegistro = {
  /** true = ficou guardado no aparelho aguardando internet. */
  pendente: boolean;
};

/**
 * Toda ação da rota nasce como registro guardado no aparelho, com
 * horário real e chave única, e é enviada na hora se houver internet.
 * Sem internet (ou se a internet cair no meio), fica aguardando e é
 * enviada sozinha depois, na ordem — reenvio não duplica. Se o
 * escritório recusar um registro feito agora, com internet, o motivo
 * volta para a tela na hora para o motorista corrigir.
 */
async function registrarEEnviar(
  registro: Omit<
    RegistroPendente,
    'chave' | 'usuario_id' | 'tentativas' | 'criado_em' | 'feito_sem_internet'
  >,
): Promise<ResultadoRegistro> {
  const guardado = await guardarRegistro({
    ...registro,
    criado_em: new Date().toISOString(),
    feito_sem_internet: semInternetAgora(),
  });
  await enviarRegistrosPendentes();
  const restantes = await listarRegistrosPendentes();
  const aindaLa = restantes.find((r) => r.chave === guardado.chave);
  if (!aindaLa) return { pendente: false };
  if (aindaLa.erro) {
    await descartarRegistro(guardado.chave);
    throw new Error(aindaLa.erro);
  }
  return { pendente: true };
}

const ROTULOS: Record<string, string> = {
  sair: 'Saí',
  chegar: 'Cheguei',
  ocorrencia: 'Ocorrência',
};

export const motoristaService = {
  rota: async (data?: string, motorista?: number) => {
    const dados = (
      await api.get<RotaMotorista>('motorista/rota/', {
        params: { data: data || undefined, motorista: motorista || undefined },
      })
    ).data;
    // Rota do próprio motorista fica guardada neste aparelho para
    // abrir sem internet na rua.
    if (!motorista) await guardarRota(dados);
    return dados;
  },
  opcoes: async () => (await api.get<OpcaoMotorista[]>('motorista/opcoes/')).data,
  acao: async (
    id: number,
    acao: 'sair' | 'chegar' | 'ocorrencia',
    descricao = '',
    paradaNome = '',
  ): Promise<ResultadoRegistro> => {
    const geo = await capturarGeo();
    return registrarEEnviar({
      tipo: acao as TipoRegistro,
      rotulo: ROTULOS[acao],
      parada_id: id,
      parada_nome: paradaNome,
      payload: { acao, descricao, ...geo },
    });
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
      parada_nome?: string;
      eh_coleta?: boolean;
    },
  ): Promise<ResultadoRegistro> => {
    const geo = await capturarGeo();
    const arquivos: Record<string, ArquivoGuardado> = {};
    if (dados.assinatura) {
      arquivos.assinatura = await blobParaArquivoGuardado(
        dados.assinatura,
        'assinatura.png',
      );
    }
    if (dados.foto) {
      arquivos.foto = await blobParaArquivoGuardado(dados.foto, dados.foto.name);
    }
    if (dados.arquivo) {
      arquivos.arquivo = await blobParaArquivoGuardado(
        dados.arquivo,
        dados.arquivo.name,
      );
    }
    return registrarEEnviar({
      tipo: 'concluir',
      rotulo: dados.eh_coleta ? 'Coleta assinada' : 'Entrega assinada',
      parada_id: id,
      parada_nome: dados.parada_nome || '',
      payload: {
        recebedor_nome: dados.recebedor_nome,
        recebedor_documento: dados.recebedor_documento || '',
        observacao: dados.observacao || '',
        ...geo,
      },
      arquivos,
    });
  },
  /**
   * Localiza os endereços da rota (uma vez; fica guardado) e traz a
   * sugestão de melhor ordem saindo da empresa e voltando para ela.
   * Precisa de internet só para endereço novo; com as coordenadas já
   * guardadas na rota salva, a tela ordena no aparelho, sem internet.
   * Não muda a ordem: quem confirma usa reordenar (fila do aparelho).
   */
  prepararMelhorRota: async (dados: {
    data: string;
    motorista_id?: number;
  }): Promise<MelhorRotaPreparada> =>
    (await api.post<MelhorRotaPreparada>('motorista/rota/melhor-rota/', dados)).data,
  reordenar: async (ids: number[]): Promise<ResultadoRegistro> =>
    registrarEEnviar({
      tipo: 'reordenar',
      rotulo: 'Ordem da rota',
      payload: { ids },
    }),
  documentos: async (busca = '') => {
    const dados = (
      await api.get<DocumentosDisponiveis>('motorista/documentos/', {
        params: { busca: busca || undefined },
      })
    ).data;
    // Documentos conhecidos ficam no aparelho: sem internet dá para
    // adicionar um deles à rota; buscar documento novo exige internet.
    if (!busca) await guardarDocumentos(dados);
    return dados;
  },
  adicionarParada: async (dados: {
    documento_tipo: 'nfe' | 'pedido_compra';
    documento_id: number;
    destino_tipo?: 'CLIENTE' | 'TRANSPORTADORA';
    data?: string;
    motorista_id?: number;
    rotulo?: string;
  }): Promise<ResultadoRegistro> =>
    registrarEEnviar({
      tipo: 'adicionar',
      rotulo: dados.rotulo || 'Adicionar parada',
      payload: {
        documento_tipo: dados.documento_tipo,
        documento_id: dados.documento_id,
        destino_tipo: dados.destino_tipo,
        data: dados.data,
        motorista_id: dados.motorista_id,
      },
    }),
  conferirCarga: async (
    id: number,
    itens: Array<{
      id: number;
      quantidade_motorista: string;
      divergencia_motivo?: string;
    }>,
    paradaNome = '',
    ehColeta = false,
  ): Promise<ResultadoRegistro> =>
    registrarEEnviar({
      tipo: 'conferir',
      rotulo: ehColeta ? 'Conferência da coleta' : 'Conferência da carga',
      parada_id: id,
      parada_nome: paradaNome,
      payload: { itens },
    }),
  despesas: async (filtros: {
    data_inicio?: string;
    data_fim?: string;
    motorista?: number;
    placa?: string;
    tipo?: string;
  } = {}) => {
    const dados = (
      await api.get<DespesasRota>('motorista/despesas/', {
        params: {
          data_inicio: filtros.data_inicio || undefined,
          data_fim: filtros.data_fim || undefined,
          motorista: filtros.motorista || undefined,
          placa: filtros.placa || undefined,
          tipo: filtros.tipo || undefined,
        },
      })
    ).data;
    // O dia do motorista fica guardado no aparelho para abrir offline.
    if (
      filtros.data_inicio &&
      filtros.data_inicio === filtros.data_fim &&
      !filtros.motorista
    ) {
      await guardarDespesas(filtros.data_inicio, dados);
    }
    return dados;
  },
  registrarPedagio: async (dados: {
    valor: string;
    praca_local?: string;
    forma_pagamento: string;
    placa?: string;
    rota_data: string;
    ocorrido_em: string;
    expedicao_id?: number;
    observacao?: string;
    comprovante?: File | null;
  }): Promise<ResultadoRegistro> => {
    const arquivos: Record<string, ArquivoGuardado> = {};
    if (dados.comprovante) {
      arquivos.comprovante = await blobParaArquivoGuardado(
        dados.comprovante, dados.comprovante.name,
      );
    }
    const { comprovante: _foto, ...payload } = dados;
    return registrarEEnviar({
      tipo: 'pedagio',
      rotulo: `Pedágio de R$ ${dados.valor}`,
      payload: { ...payload },
      arquivos,
    });
  },
  registrarAbastecimento: async (dados: {
    valor_total: string;
    litros: string;
    preco_litro?: string;
    tipo_combustivel: string;
    posto?: string;
    odometro_km?: string;
    forma_pagamento: string;
    placa?: string;
    rota_data: string;
    ocorrido_em: string;
    expedicao_id?: number;
    observacao?: string;
    comprovante?: File | null;
  }): Promise<ResultadoRegistro> => {
    const arquivos: Record<string, ArquivoGuardado> = {};
    if (dados.comprovante) {
      arquivos.comprovante = await blobParaArquivoGuardado(
        dados.comprovante, dados.comprovante.name,
      );
    }
    const { comprovante: _foto, ...payload } = dados;
    return registrarEEnviar({
      tipo: 'abastecimento',
      rotulo: `Abastecimento de R$ ${dados.valor_total}`,
      payload: { ...payload },
      arquivos,
    });
  },
  registrarQuilometragem: async (dados: {
    momento: 'INICIO' | 'FIM';
    km: string;
    placa?: string;
    rota_data: string;
    ocorrido_em: string;
    confirmar_diferente?: boolean;
  }): Promise<ResultadoRegistro> =>
    registrarEEnviar({
      tipo: 'quilometragem',
      rotulo: dados.momento === 'INICIO' ? 'Km ao sair' : 'Km ao voltar',
      payload: { ...dados },
    }),
};
