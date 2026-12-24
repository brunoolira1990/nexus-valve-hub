import api from './config';
import {
  buildListParams,
  type ListQueryParams,
  type PaginatedResponse,
  unwrapListResults,
} from '@/lib/apiList';
import type {
  CatalogoRelatorioRepresentacao,
  ConfiguracaoNfseEmpresa,
  ContaReceberComissao,
  ContatoRepresentada,
  AnexoContratoRepresentacao,
  ContratoRepresentacao,
  ContratosResumoRepresentacao,
  ContratoTermosJuridicos,
  ContratoVinculosRepresentacao,
  EstadoCadastro,
  PaisCadastro,
  ContratoRepresentacaoVersao,
  DashboardRepresentacaoData,
  DocumentoFiscalTerceiro,
  EmpresaRepresentada,
  EventoComercialRepresentacao,
  EventoFinanceiroOperacaoRepresentacao,
  EventoFiscalDocumentoTerceiro,
  FechamentoComissao,
  FechamentoComissaoEvento,
  FilialRepresentadaAutorizada,
  FiltrosGerenciaisRepresentacao,
  ItemPedidoRepresentacao,
  LancamentoComissao,
  LoteImportacaoXmlRepresentacao,
  NfseComissao,
  NfseComissaoEvento,
  NfseResumoRepresentacao,
  OpcoesFinanceiroErpComissao,
  ParametroTributarioRepresentacao,
  PedidoRepresentacao,
  PedidoRepresentacaoHistorico,
  PreviaFechamentoComissao,
  RegraComissaoFaixa,
  RelatorioRepresentacaoDados,
  RespostaImportacaoXmlLote,
  ResultadoApuracaoPeriodo,
  ResultadoSimulacaoTributaria,
  ResumoContasReceberComissao,
  TipoEventoComercialRepresentacao,
  TipoRelatorioRepresentacao,
  TomadorNfseResolvido,
  VinculoFaturamentoHistorico,
  VinculoFaturamentoRepresentacao,
} from '@/types/representacao';

const BASE = 'representacao';

export const representadasService = {
  listPaginated: async (params?: ListQueryParams) => {
    const response = await api.get<PaginatedResponse<EmpresaRepresentada>>(`${BASE}/representadas/`, {
      params: buildListParams(params),
    });
    return response.data;
  },
  getAll: async (params?: ListQueryParams) => {
    const response = await api.get<EmpresaRepresentada[] | PaginatedResponse<EmpresaRepresentada>>(
      `${BASE}/representadas/`,
      { params: buildListParams(params?.page ? params : { ...params, limit: params?.limit ?? 100 }) },
    );
    return unwrapListResults(response.data);
  },
  getById: async (id: number) =>
    (await api.get<EmpresaRepresentada>(`${BASE}/representadas/${id}/`)).data,
  create: async (data: Partial<EmpresaRepresentada>) =>
    (await api.post<EmpresaRepresentada>(`${BASE}/representadas/`, data)).data,
  update: async (id: number, data: Partial<EmpresaRepresentada>) =>
    (await api.patch<EmpresaRepresentada>(`${BASE}/representadas/${id}/`, data)).data,
  delete: async (id: number) => {
    await api.delete(`${BASE}/representadas/${id}/`);
  },
  search: async (term: string, limit = 25) => {
    const response = await api.get<EmpresaRepresentada[] | PaginatedResponse<EmpresaRepresentada>>(
      `${BASE}/representadas/`,
      { params: { search: term, limit } },
    );
    return unwrapListResults(response.data);
  },
  /**
   * Cria (ou reaproveita) a empresa representada a partir de um fornecedor já
   * cadastrado, copiando os dados dele. Idempotente no backend.
   */
  vincularFornecedor: async (fornecedorId: number) =>
    (
      await api.post<EmpresaRepresentada>(`${BASE}/representadas/vincular-fornecedor/`, {
        fornecedor_id: fornecedorId,
      })
    ).data,
};

export const filiaisRepresentadaService = {
  create: async (data: Omit<FilialRepresentadaAutorizada, 'id'>) =>
    (await api.post<FilialRepresentadaAutorizada>(`${BASE}/filiais-autorizadas/`, data)).data,
  update: async (id: number, data: Partial<FilialRepresentadaAutorizada>) =>
    (await api.patch<FilialRepresentadaAutorizada>(`${BASE}/filiais-autorizadas/${id}/`, data)).data,
  delete: async (id: number) => {
    await api.delete(`${BASE}/filiais-autorizadas/${id}/`);
  },
};

export const contatosRepresentadaService = {
  create: async (data: Omit<ContatoRepresentada, 'id' | 'tipo_label'>) =>
    (await api.post<ContatoRepresentada>(`${BASE}/contatos/`, data)).data,
  update: async (id: number, data: Partial<ContatoRepresentada>) =>
    (await api.patch<ContatoRepresentada>(`${BASE}/contatos/${id}/`, data)).data,
  delete: async (id: number) => {
    await api.delete(`${BASE}/contatos/${id}/`);
  },
};

export const paisesEstadosService = {
  listarPaises: async (search?: string) =>
    (
      await api.get<PaisCadastro[]>('paises/', {
        params: search ? { search } : undefined,
      })
    ).data,
  listarEstados: async (params?: { pais?: number; search?: string }) =>
    (await api.get<EstadoCadastro[]>('estados/', { params })).data,
};

export const contratosRepresentacaoService = {
  listPaginated: async (params?: ListQueryParams) => {
    const response = await api.get<PaginatedResponse<ContratoRepresentacao>>(`${BASE}/contratos/`, {
      params: buildListParams(params),
    });
    return response.data;
  },
  getById: async (id: number) =>
    (await api.get<ContratoRepresentacao>(`${BASE}/contratos/${id}/`)).data,
  create: async (
    data: {
      empresa: number;
      representada: number;
      titulo: string;
      numero?: string;
      observacoes?: string;
    } & Partial<ContratoRepresentacao>,
  ) => (await api.post<ContratoRepresentacao>(`${BASE}/contratos/`, data)).data,
  resumo: async () =>
    (await api.get<ContratosResumoRepresentacao>(`${BASE}/contratos/resumo/`)).data,
  termosJuridicos: async (id: number) =>
    (
      await api.get<ContratoTermosJuridicos>(
        `${BASE}/contratos/${id}/termos-juridicos/`,
      )
    ).data,
  termosJuridicosPdf: async (id: number) =>
    (
      await api.get<Blob>(`${BASE}/contratos/${id}/termos-juridicos/pdf/`, {
        responseType: 'blob',
        headers: { Accept: 'application/pdf' },
      })
    ).data,
  vinculos: async (id: number) =>
    (await api.get<ContratoVinculosRepresentacao>(`${BASE}/contratos/${id}/vinculos/`))
      .data,
  listarAnexos: async (id: number) =>
    (await api.get<AnexoContratoRepresentacao[]>(`${BASE}/contratos/${id}/anexos/`))
      .data,
  enviarAnexo: async (
    id: number,
    payload: { arquivo: File; tipo?: string; descricao?: string },
  ) => {
    const fd = new FormData();
    fd.append('arquivo', payload.arquivo);
    if (payload.tipo) fd.append('tipo', payload.tipo);
    if (payload.descricao) fd.append('descricao', payload.descricao);
    return (
      await api.post<AnexoContratoRepresentacao>(`${BASE}/contratos/${id}/anexos/`, fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
    ).data;
  },
  baixarAnexo: async (id: number, anexoId: number) =>
    (
      await api.get<Blob>(`${BASE}/contratos/${id}/anexos/${anexoId}/arquivo/`, {
        responseType: 'blob',
      })
    ).data,
  update: async (id: number, data: Partial<ContratoRepresentacao>) =>
    (await api.patch<ContratoRepresentacao>(`${BASE}/contratos/${id}/`, data)).data,
  delete: async (id: number) => {
    await api.delete(`${BASE}/contratos/${id}/`);
  },
  criarNovaVersao: async (
    contratoId: number,
    payload: {
      vigencia_inicio: string;
      vigencia_fim?: string | null;
      clonar_de_versao_id?: number | null;
    } & Partial<ContratoRepresentacaoVersao>,
  ) =>
    (
      await api.post<ContratoRepresentacaoVersao>(
        `${BASE}/contratos/${contratoId}/nova-versao/`,
        payload,
      )
    ).data,
  buscarVigente: async (params: { empresa: number; representada: number; data?: string }) =>
    (await api.get<ContratoRepresentacaoVersao>(`${BASE}/contratos/vigente/`, { params })).data,
};

export const contratoVersoesService = {
  update: async (id: number, data: Partial<ContratoRepresentacaoVersao>) =>
    (await api.patch<ContratoRepresentacaoVersao>(`${BASE}/contrato-versoes/${id}/`, data)).data,
  delete: async (id: number) => {
    await api.delete(`${BASE}/contrato-versoes/${id}/`);
  },
  ativar: async (id: number, encerrarAnteriorAutomaticamente = false) =>
    (
      await api.post<ContratoRepresentacaoVersao>(`${BASE}/contrato-versoes/${id}/ativar/`, {
        encerrar_anterior_automaticamente: encerrarAnteriorAutomaticamente,
      })
    ).data,
  encerrar: async (id: number, dataEncerramento?: string) =>
    (
      await api.post<ContratoRepresentacaoVersao>(`${BASE}/contrato-versoes/${id}/encerrar/`, {
        ...(dataEncerramento ? { data_encerramento: dataEncerramento } : {}),
      })
    ).data,
  tomadorNfse: async (id: number) =>
    (await api.get<TomadorNfseResolvido>(`${BASE}/contrato-versoes/${id}/tomador-nfse/`)).data,
};

export const faixasComissaoService = {
  create: async (data: Omit<RegraComissaoFaixa, 'id' | 'familia_produto_nome' | 'cliente_especifico_nome'>) =>
    (await api.post<RegraComissaoFaixa>(`${BASE}/faixas-comissao/`, data)).data,
  update: async (id: number, data: Partial<RegraComissaoFaixa>) =>
    (await api.patch<RegraComissaoFaixa>(`${BASE}/faixas-comissao/${id}/`, data)).data,
  delete: async (id: number) => {
    await api.delete(`${BASE}/faixas-comissao/${id}/`);
  },
};

export interface PedidoRepresentacaoWritePayload {
  numero?: string;
  empresa: number;
  representada: number;
  contrato_versao?: number | null;
  cliente: number;
  vendedor?: number | null;
  colaborador_responsavel?: number | null;
  numero_pedido_cliente?: string;
  numero_pedido_representada?: string;
  data_emissao?: string;
  previsao_faturamento?: string | null;
  condicao_pagamento_texto?: string;
  observacoes?: string;
  itens?: ItemPedidoRepresentacao[];
}

export const pedidosRepresentacaoService = {
  listPaginated: async (params?: ListQueryParams) => {
    const response = await api.get<PaginatedResponse<PedidoRepresentacao>>(`${BASE}/pedidos/`, {
      params: buildListParams(params),
    });
    return response.data;
  },
  getById: async (id: number) =>
    (await api.get<PedidoRepresentacao>(`${BASE}/pedidos/${id}/`)).data,
  create: async (data: PedidoRepresentacaoWritePayload) =>
    (await api.post<PedidoRepresentacao>(`${BASE}/pedidos/`, data)).data,
  update: async (id: number, data: Partial<PedidoRepresentacaoWritePayload>) =>
    (await api.patch<PedidoRepresentacao>(`${BASE}/pedidos/${id}/`, data)).data,
  delete: async (id: number) => {
    await api.delete(`${BASE}/pedidos/${id}/`);
  },
  enviar: async (id: number, observacao = '') =>
    (await api.post<PedidoRepresentacao>(`${BASE}/pedidos/${id}/enviar/`, { observacao })).data,
  confirmar: async (id: number, payload?: { numero_pedido_representada?: string; observacao?: string }) =>
    (await api.post<PedidoRepresentacao>(`${BASE}/pedidos/${id}/confirmar/`, payload ?? {})).data,
  cancelar: async (id: number, motivo: string) =>
    (await api.post<PedidoRepresentacao>(`${BASE}/pedidos/${id}/cancelar/`, { motivo })).data,
  encerrar: async (id: number, motivo = '') =>
    (await api.post<PedidoRepresentacao>(`${BASE}/pedidos/${id}/encerrar/`, { motivo })).data,
  timeline: async (id: number) =>
    (await api.get<PedidoRepresentacaoHistorico[]>(`${BASE}/pedidos/${id}/timeline/`)).data,
  downloadPdf: async (id: number) =>
    (
      await api.get<Blob>(`${BASE}/pedidos/${id}/pdf/`, {
        responseType: 'blob',
        headers: { Accept: 'application/pdf' },
      })
    ).data,
};

export interface VinculoFaturamentoPayloadItem {
  pedido: number;
  item_pedido?: number | null;
  item_documento?: number | null;
  quantidade_vinculada?: string | number;
  valor_vinculado: string | number;
  observacoes?: string;
}

export const documentosTerceirosService = {
  listPaginated: async (params?: ListQueryParams) => {
    const response = await api.get<PaginatedResponse<DocumentoFiscalTerceiro>>(
      `${BASE}/documentos-terceiros/`,
      { params: buildListParams(params) },
    );
    return response.data;
  },
  getAll: async (params?: ListQueryParams) => {
    const response = await api.get<
      DocumentoFiscalTerceiro[] | PaginatedResponse<DocumentoFiscalTerceiro>
    >(`${BASE}/documentos-terceiros/`, {
      params: buildListParams(params?.page ? params : { ...params, limit: params?.limit ?? 100 }),
    });
    return unwrapListResults(response.data);
  },
  getById: async (id: number) =>
    (await api.get<DocumentoFiscalTerceiro>(`${BASE}/documentos-terceiros/${id}/`)).data,
  importarXmls: async (payload: {
    arquivos: File[];
    empresa?: number | null;
    representada?: number | null;
    pedido?: number | null;
    observacoes?: string;
  }) => {
    const fd = new FormData();
    payload.arquivos.forEach((f) => fd.append('arquivos', f));
    if (payload.empresa) fd.append('empresa', String(payload.empresa));
    if (payload.representada) fd.append('representada', String(payload.representada));
    if (payload.pedido) fd.append('pedido', String(payload.pedido));
    if (payload.observacoes) fd.append('observacoes', payload.observacoes);
    const response = await api.post<RespostaImportacaoXmlLote>(
      `${BASE}/documentos-terceiros/importar-xml/`,
      fd,
      { headers: { 'Content-Type': 'multipart/form-data' } },
    );
    return response.data;
  },
  autorizarExcecao: async (
    id: number,
    payload: {
      categoria_excecao?: string;
      justificativa: string;
      representada?: number | null;
      cliente?: number | null;
    },
  ) =>
    (
      await api.post<DocumentoFiscalTerceiro>(
        `${BASE}/documentos-terceiros/${id}/autorizar-excecao/`,
        payload,
      )
    ).data,
  vincularPedidos: async (
    id: number,
    payload: { itens: VinculoFaturamentoPayloadItem[]; motivo?: string },
  ) =>
    (
      await api.post<{
        documento: DocumentoFiscalTerceiro;
        vinculos_criados: VinculoFaturamentoRepresentacao[];
      }>(`${BASE}/documentos-terceiros/${id}/vincular-pedidos/`, payload)
    ).data,
  corrigirVinculos: async (
    id: number,
    payload: { itens: VinculoFaturamentoPayloadItem[]; motivo: string },
  ) =>
    (
      await api.post<{
        documento: DocumentoFiscalTerceiro;
        vinculos_ativos: VinculoFaturamentoRepresentacao[];
      }>(`${BASE}/documentos-terceiros/${id}/corrigir-vinculos/`, payload)
    ).data,
  historicoVinculos: async (id: number) =>
    (
      await api.get<VinculoFaturamentoHistorico[]>(
        `${BASE}/documentos-terceiros/${id}/historico-vinculos/`,
      )
    ).data,
  downloadXml: async (id: number, motivo = '') =>
    (
      await api.get<Blob>(`${BASE}/documentos-terceiros/${id}/download-xml/`, {
        params: motivo ? { motivo } : undefined,
        responseType: 'blob',
        headers: { Accept: 'application/xml' },
      })
    ).data,
  verificarIntegridade: async (id: number) =>
    (
      await api.get<{
        arquivo_xml_id: number;
        nome_arquivo_original: string;
        sha256_armazenado: string;
        sha256_calculado: string;
        tamanho_armazenado: number;
        tamanho_calculado: number;
        integro: boolean;
      }>(`${BASE}/documentos-terceiros/${id}/verificar-integridade/`)
    ).data,
};

export const importacoesXmlRepresentacaoService = {
  listPaginated: async (params?: ListQueryParams) => {
    const response = await api.get<PaginatedResponse<LoteImportacaoXmlRepresentacao>>(
      `${BASE}/importacoes-xml/`,
      { params: buildListParams(params) },
    );
    return response.data;
  },
  getById: async (id: number) =>
    (await api.get<LoteImportacaoXmlRepresentacao>(`${BASE}/importacoes-xml/${id}/`)).data,
};

export const eventosFiscaisRepresentacaoService = {
  listPaginated: async (params?: ListQueryParams) => {
    const response = await api.get<PaginatedResponse<EventoFiscalDocumentoTerceiro>>(
      `${BASE}/eventos-fiscais/`,
      { params: buildListParams(params) },
    );
    return response.data;
  },
  importarXmlEvento: async (arquivo: File, empresa?: number | null) => {
    const fd = new FormData();
    fd.append('arquivo', arquivo);
    if (empresa) fd.append('empresa', String(empresa));
    return (
      await api.post<{ criado: boolean; evento: EventoFiscalDocumentoTerceiro }>(
        `${BASE}/eventos-fiscais/importar-xml-evento/`,
        fd,
        { headers: { 'Content-Type': 'multipart/form-data' } },
      )
    ).data;
  },
  vincularDevolucao: async (payload: {
    documento_original: number;
    documento_correlato: number;
  }) =>
    (
      await api.post<{ criado: boolean; evento: EventoFiscalDocumentoTerceiro }>(
        `${BASE}/eventos-fiscais/vincular-devolucao/`,
        payload,
      )
    ).data,
};

export const eventosComerciaisRepresentacaoService = {
  listPaginated: async (params?: ListQueryParams) => {
    const response = await api.get<PaginatedResponse<EventoComercialRepresentacao>>(
      `${BASE}/eventos-comerciais/`,
      { params: buildListParams(params) },
    );
    return response.data;
  },
  create: async (payload: {
    empresa?: number | null;
    representada?: number | null;
    pedido?: number | null;
    documento?: number | null;
    tipo_evento_comercial: TipoEventoComercialRepresentacao;
    categoria_motivo?: string;
    justificativa: string;
    valor_base_impacto?: string | number;
    valor_comissao_impacto?: string | number;
    exige_aprovacao?: boolean | null;
  }) =>
    (await api.post<EventoComercialRepresentacao>(`${BASE}/eventos-comerciais/`, payload)).data,
  aprovar: async (id: number, motivo_decisao = '') =>
    (
      await api.post<EventoComercialRepresentacao>(`${BASE}/eventos-comerciais/${id}/aprovar/`, {
        motivo_decisao,
      })
    ).data,
  rejeitar: async (id: number, motivo_decisao: string) =>
    (
      await api.post<EventoComercialRepresentacao>(`${BASE}/eventos-comerciais/${id}/rejeitar/`, {
        motivo_decisao,
      })
    ).data,
  estornar: async (id: number, motivo_decisao: string) =>
    (
      await api.post<EventoComercialRepresentacao>(`${BASE}/eventos-comerciais/${id}/estornar/`, {
        motivo_decisao,
      })
    ).data,
};

export const eventosFinanceirosRepresentacaoService = {
  listPaginated: async (params?: ListQueryParams) => {
    const response = await api.get<PaginatedResponse<EventoFinanceiroOperacaoRepresentacao>>(
      `${BASE}/eventos-financeiros/`,
      { params: buildListParams(params) },
    );
    return response.data;
  },
  registrarLiquidacao: async (payload: {
    documento: number;
    numero_parcela_duplicata?: string;
    data_evento_financeiro: string;
    valor_liquidado: string | number;
    valor_parcela_original?: string | number | null;
    vencimento_duplicata?: string | null;
    referencia_comprovante?: string;
    observacoes?: string;
  }) =>
    (
      await api.post<{ criado: boolean; evento: EventoFinanceiroOperacaoRepresentacao }>(
        `${BASE}/eventos-financeiros/registrar-liquidacao/`,
        payload,
      )
    ).data,
  registrarInadimplencia: async (payload: {
    documento: number;
    numero_parcela_duplicata?: string;
    data_evento_financeiro: string;
    valor_parcela_original?: string | number | null;
    vencimento_duplicata?: string | null;
    observacoes?: string;
  }) =>
    (
      await api.post<{ criado: boolean; evento: EventoFinanceiroOperacaoRepresentacao }>(
        `${BASE}/eventos-financeiros/registrar-inadimplencia/`,
        payload,
      )
    ).data,
  estornar: async (id: number, motivo_estorno: string, data_estorno?: string) =>
    (
      await api.post<EventoFinanceiroOperacaoRepresentacao>(
        `${BASE}/eventos-financeiros/${id}/estornar/`,
        {
          motivo_estorno,
          ...(data_estorno ? { data_estorno } : {}),
        },
      )
    ).data,
};

export const lancamentosComissaoService = {
  listPaginated: async (params?: ListQueryParams) => {
    const response = await api.get<PaginatedResponse<LancamentoComissao>>(
      `${BASE}/lancamentos-comissao/`,
      { params: buildListParams(params) },
    );
    return response.data;
  },
  apurarPeriodo: async (payload: {
    empresa?: number | null;
    representada: number;
    competencia_inicio: string;
    competencia_fim: string;
    dry_run?: boolean;
  }) =>
    (
      await api.post<ResultadoApuracaoPeriodo>(
        `${BASE}/lancamentos-comissao/apurar-periodo/`,
        payload,
      )
    ).data,
  aprovarRevisao: async (id: number, observacao = '') =>
    (
      await api.post<LancamentoComissao>(
        `${BASE}/lancamentos-comissao/${id}/aprovar-revisao/`,
        { observacao },
      )
    ).data,
};

export const fechamentosComissaoService = {
  listPaginated: async (params?: ListQueryParams) => {
    const response = await api.get<PaginatedResponse<FechamentoComissao>>(
      `${BASE}/fechamentos/`,
      { params: buildListParams(params) },
    );
    return response.data;
  },
  getById: async (id: number) =>
    (await api.get<FechamentoComissao>(`${BASE}/fechamentos/${id}/`)).data,
  previa: async (payload: {
    empresa?: number | null;
    representada: number;
    competencia_inicio: string;
    competencia_fim: string;
    incluir_anteriores_em_aberto?: boolean;
  }) => (await api.post<PreviaFechamentoComissao>(`${BASE}/fechamentos/previa/`, payload)).data,
  create: async (payload: {
    empresa?: number | null;
    representada: number;
    competencia_inicio: string;
    competencia_fim: string;
    data_corte?: string | null;
    observacoes?: string;
    incluir_anteriores_em_aberto?: boolean;
    apurar_automaticamente?: boolean;
  }) => (await api.post<FechamentoComissao>(`${BASE}/fechamentos/`, payload)).data,
  atualizarItens: async (id: number, incluir_anteriores_em_aberto = true) =>
    (
      await api.post<{ novos_itens: number; fechamento: FechamentoComissao }>(
        `${BASE}/fechamentos/${id}/atualizar-itens/`,
        { incluir_anteriores_em_aberto },
      )
    ).data,
  conferir: async (id: number, observacao = '') =>
    (await api.post<FechamentoComissao>(`${BASE}/fechamentos/${id}/conferir/`, { observacao })).data,
  aprovar: async (id: number, observacao = '') =>
    (await api.post<FechamentoComissao>(`${BASE}/fechamentos/${id}/aprovar/`, { observacao })).data,
  enviarRepresentada: async (id: number, observacao = '') =>
    (
      await api.post<FechamentoComissao>(`${BASE}/fechamentos/${id}/enviar-representada/`, {
        observacao,
      })
    ).data,
  contestar: async (id: number, motivo: string) =>
    (await api.post<FechamentoComissao>(`${BASE}/fechamentos/${id}/contestar/`, { motivo })).data,
  fechar: async (id: number, observacao = '') =>
    (await api.post<FechamentoComissao>(`${BASE}/fechamentos/${id}/fechar/`, { observacao })).data,
  reabrir: async (id: number, motivo: string) =>
    (await api.post<FechamentoComissao>(`${BASE}/fechamentos/${id}/reabrir/`, { motivo })).data,
  cancelar: async (id: number, motivo: string) =>
    (await api.post<FechamentoComissao>(`${BASE}/fechamentos/${id}/cancelar/`, { motivo })).data,
  timeline: async (id: number) =>
    (await api.get<FechamentoComissaoEvento[]>(`${BASE}/fechamentos/${id}/timeline/`)).data,
  downloadPdf: async (id: number) =>
    (
      await api.get<Blob>(`${BASE}/fechamentos/${id}/pdf/`, {
        responseType: 'blob',
        headers: { Accept: 'application/pdf' },
      })
    ).data,
  downloadXlsx: async (id: number) =>
    (
      await api.get<Blob>(`${BASE}/fechamentos/${id}/xlsx/`, {
        responseType: 'blob',
      })
    ).data,
};

export const parametrosTributariosRepService = {
  listPaginated: async (params?: ListQueryParams) => {
    const response = await api.get<PaginatedResponse<ParametroTributarioRepresentacao>>(
      `${BASE}/parametros-tributarios/`,
      { params: buildListParams(params) },
    );
    return response.data;
  },
  getAll: async (params?: ListQueryParams) => {
    const response = await api.get<
      ParametroTributarioRepresentacao[] | PaginatedResponse<ParametroTributarioRepresentacao>
    >(`${BASE}/parametros-tributarios/`, {
      params: buildListParams(params?.page ? params : { ...params, limit: params?.limit ?? 100 }),
    });
    return unwrapListResults(response.data);
  },
  create: async (data: Partial<ParametroTributarioRepresentacao>) =>
    (await api.post<ParametroTributarioRepresentacao>(`${BASE}/parametros-tributarios/`, data)).data,
  update: async (id: number, data: Partial<ParametroTributarioRepresentacao>) =>
    (
      await api.patch<ParametroTributarioRepresentacao>(
        `${BASE}/parametros-tributarios/${id}/`,
        data,
      )
    ).data,
  simular: async (payload: {
    empresa?: number | null;
    representada?: number | null;
    parametro_tributario?: number | null;
    data_referencia?: string | null;
    valor_servicos: string | number;
    valor_deducoes?: string | number;
    iss_retido_override?: boolean | null;
  }) =>
    (
      await api.post<ResultadoSimulacaoTributaria>(
        `${BASE}/parametros-tributarios/simular/`,
        payload,
      )
    ).data,
};

export const configuracaoNfseRepService = {
  getAll: async (params?: ListQueryParams) => {
    const response = await api.get<
      ConfiguracaoNfseEmpresa[] | PaginatedResponse<ConfiguracaoNfseEmpresa>
    >(`${BASE}/nfse-configuracao/`, {
      params: buildListParams(params?.page ? params : { ...params, limit: params?.limit ?? 50 }),
    });
    return unwrapListResults(response.data);
  },
  create: async (data: Partial<ConfiguracaoNfseEmpresa>) =>
    (await api.post<ConfiguracaoNfseEmpresa>(`${BASE}/nfse-configuracao/`, data)).data,
  update: async (id: number, data: Partial<ConfiguracaoNfseEmpresa>) =>
    (await api.patch<ConfiguracaoNfseEmpresa>(`${BASE}/nfse-configuracao/${id}/`, data)).data,
};

export const nfseComissaoService = {
  listPaginated: async (params?: ListQueryParams) => {
    const response = await api.get<PaginatedResponse<NfseComissao>>(`${BASE}/nfse/`, {
      params: buildListParams(params),
    });
    return response.data;
  },
  getById: async (id: number) => (await api.get<NfseComissao>(`${BASE}/nfse/${id}/`)).data,
  resumo: async (competencia?: string) =>
    (
      await api.get<NfseResumoRepresentacao>(`${BASE}/nfse/resumo/`, {
        params: competencia ? { competencia } : undefined,
      })
    ).data,
  preparar: async (payload: {
    fechamento: number;
    vendedor?: number | null;
    parametro_tributario?: number | null;
    discriminacao_servicos?: string;
    valor_deducoes?: string | number;
    iss_retido_override?: boolean | null;
    observacoes?: string;
  }) => (await api.post<NfseComissao>(`${BASE}/nfse/`, payload)).data,
  editarRascunho: async (
    id: number,
    payload: {
      vendedor?: number | null;
      discriminacao_servicos?: string;
      valor_deducoes?: string | number;
      iss_retido_override?: boolean | null;
      parametro_tributario?: number | null;
      observacoes?: string;
    },
  ) => (await api.patch<NfseComissao>(`${BASE}/nfse/${id}/`, payload)).data,
  gerarRps: async (id: number) =>
    (await api.post<NfseComissao>(`${BASE}/nfse/${id}/gerar-rps/`, {})).data,
  registrarExterna: async (
    id: number,
    payload: {
      numero_nfse: string;
      codigo_verificacao?: string;
      chave_nfse_nacional?: string;
      data_emissao_nfse?: string;
      link_consulta_externa?: string;
      observacoes?: string;
      xml_autorizado?: File | null;
    },
  ) => {
    const fd = new FormData();
    fd.append('numero_nfse', payload.numero_nfse);
    if (payload.codigo_verificacao) fd.append('codigo_verificacao', payload.codigo_verificacao);
    if (payload.chave_nfse_nacional) fd.append('chave_nfse_nacional', payload.chave_nfse_nacional);
    if (payload.data_emissao_nfse) fd.append('data_emissao_nfse', payload.data_emissao_nfse);
    if (payload.link_consulta_externa) {
      fd.append('link_consulta_externa', payload.link_consulta_externa);
    }
    if (payload.observacoes) fd.append('observacoes', payload.observacoes);
    if (payload.xml_autorizado) fd.append('xml_autorizado', payload.xml_autorizado);
    return (
      await api.post<NfseComissao>(`${BASE}/nfse/${id}/registrar-externa/`, fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
    ).data;
  },
  cancelar: async (id: number, motivo: string, xmlCancelamento?: File | null) => {
    const fd = new FormData();
    fd.append('motivo', motivo);
    if (xmlCancelamento) fd.append('xml_cancelamento', xmlCancelamento);
    return (
      await api.post<NfseComissao>(`${BASE}/nfse/${id}/cancelar/`, fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
    ).data;
  },
  substituir: async (
    id: number,
    payload: { motivo: string; discriminacao_servicos?: string; parametro_tributario?: number | null },
  ) =>
    (
      await api.post<{ nfse_substituida: NfseComissao; nova_nfse: NfseComissao }>(
        `${BASE}/nfse/${id}/substituir/`,
        payload,
      )
    ).data,
  timeline: async (id: number) =>
    (await api.get<NfseComissaoEvento[]>(`${BASE}/nfse/${id}/timeline/`)).data,
  downloadXml: async (id: number, tipo: 'rps' | 'autorizado' | 'cancelamento') =>
    (
      await api.get<Blob>(`${BASE}/nfse/${id}/download-xml/`, {
        params: { tipo },
        responseType: 'blob',
        headers: { Accept: 'application/xml' },
      })
    ).data,
};

export const contasReceberComissaoService = {
  listPaginated: async (params?: ListQueryParams) => {
    const response = await api.get<PaginatedResponse<ContaReceberComissao>>(
      `${BASE}/contas-receber/`,
      { params: buildListParams(params) },
    );
    return response.data;
  },
  getById: async (id: number) =>
    (await api.get<ContaReceberComissao>(`${BASE}/contas-receber/${id}/`)).data,
  resumo: async (params?: ListQueryParams) =>
    (
      await api.get<ResumoContasReceberComissao>(`${BASE}/contas-receber/resumo/`, {
        params: buildListParams(params),
      })
    ).data,
  opcoesErp: async () =>
    (await api.get<OpcoesFinanceiroErpComissao>(`${BASE}/contas-receber/opcoes-erp/`)).data,
  gerar: async (payload: {
    fechamento: number;
    nfse?: number | null;
    numero_parcela?: number;
    data_emissao?: string | null;
    data_vencimento?: string | null;
    sincronizar_financeiro_erp?: boolean;
    cliente_erp?: number | null;
    conta_financeira_prevista?: number | null;
    categoria?: number | null;
    centro_custo?: number | null;
    forma_pagamento_prevista_codigo?: string;
    observacoes?: string;
  }) => (await api.post<ContaReceberComissao>(`${BASE}/contas-receber/`, payload)).data,
  sincronizarErp: async (
    id: number,
    payload: {
      cliente_erp?: number | null;
      conta_financeira_prevista?: number | null;
      categoria?: number | null;
      centro_custo?: number | null;
      forma_pagamento_prevista_codigo?: string;
    },
  ) =>
    (
      await api.post<{
        criado_agora: boolean;
        titulo_financeiro_erp_id: number;
        titulo_financeiro_erp_numero: string;
        conta_receber: ContaReceberComissao;
      }>(`${BASE}/contas-receber/${id}/sincronizar-erp/`, payload)
    ).data,
  registrarBaixa: async (
    id: number,
    payload: {
      data_recebimento: string;
      valor_recebido: string | number;
      forma_pagamento_codigo?: string;
      conta_financeira?: number | null;
      juros?: string | number;
      multa?: string | number;
      desconto?: string | number;
      tarifa?: string | number;
      referencia_bancaria?: string;
      chave_idempotencia?: string;
      observacoes?: string;
    },
  ) =>
    (
      await api.post<{
        criada_agora: boolean;
        baixa_id: number;
        conta_receber: ContaReceberComissao;
      }>(`${BASE}/contas-receber/${id}/registrar-baixa/`, payload)
    ).data,
  estornarBaixa: async (id: number, payload: { baixa_id: number; motivo: string }) =>
    (
      await api.post<ContaReceberComissao>(
        `${BASE}/contas-receber/${id}/estornar-baixa/`,
        payload,
      )
    ).data,
  cancelar: async (id: number, motivo: string) =>
    (
      await api.post<ContaReceberComissao>(`${BASE}/contas-receber/${id}/cancelar/`, { motivo })
    ).data,
};

function buildFiltrosGerenciaisParams(filtros?: FiltrosGerenciaisRepresentacao) {
  if (!filtros) return undefined;
  const out: Record<string, string | number> = {};
  if (filtros.empresa) out.empresa = filtros.empresa;
  if (filtros.representada) out.representada = filtros.representada;
  if (filtros.contrato) out.contrato = filtros.contrato;
  if (filtros.cliente) out.cliente = filtros.cliente;
  if (filtros.situacao) out.situacao = filtros.situacao;
  if (filtros.data_inicio) out.data_inicio = filtros.data_inicio;
  if (filtros.data_fim) out.data_fim = filtros.data_fim;
  if (filtros.dias_vencimento_contrato !== undefined) {
    out.dias_vencimento_contrato = filtros.dias_vencimento_contrato;
  }
  return out;
}

export const relatoriosRepresentacaoService = {
  dashboard: async (filtros?: FiltrosGerenciaisRepresentacao) =>
    (
      await api.get<DashboardRepresentacaoData>(`${BASE}/dashboard/`, {
        params: buildFiltrosGerenciaisParams(filtros),
      })
    ).data,
  catalogo: async () =>
    (await api.get<{ relatorios: CatalogoRelatorioRepresentacao[] }>(`${BASE}/relatorios/`)).data,
  relatorioJson: async (
    tipo: TipoRelatorioRepresentacao,
    filtros?: FiltrosGerenciaisRepresentacao,
  ) =>
    (
      await api.get<RelatorioRepresentacaoDados>(`${BASE}/relatorios/${tipo}/`, {
        params: { ...buildFiltrosGerenciaisParams(filtros), formato: 'json' },
      })
    ).data,
  downloadPdf: async (
    tipo: TipoRelatorioRepresentacao,
    filtros?: FiltrosGerenciaisRepresentacao,
  ) =>
    (
      await api.get<Blob>(`${BASE}/relatorios/${tipo}/`, {
        params: { ...buildFiltrosGerenciaisParams(filtros), formato: 'pdf' },
        responseType: 'blob',
        headers: { Accept: 'application/pdf' },
      })
    ).data,
  downloadXlsx: async (
    tipo: TipoRelatorioRepresentacao,
    filtros?: FiltrosGerenciaisRepresentacao,
  ) =>
    (
      await api.get<Blob>(`${BASE}/relatorios/${tipo}/`, {
        params: { ...buildFiltrosGerenciaisParams(filtros), formato: 'xlsx' },
        responseType: 'blob',
      })
    ).data,
};
