import api from './config';

/** Redesenho Fiscal Onda 2: painel, MDF-e, certificados digitais, livros. */

export type FiscalEmpresa = {
  id: number;
  razao_social: string;
  cnpj: string;
  uf: string;
  eh_filial: boolean;
  empresa_pai_id: number | null;
};

export type FiscalPendencia = {
  codigo: string;
  titulo: string;
  quantidade: number;
  valor?: string;
  rota: string;
  severidade: 'alta' | 'media';
};

export type CertificadoDigital = FiscalEmpresa & {
  tem_certificado: boolean;
  validade: string | null;
  dias_para_vencer: number | null;
  situacao: 'VALIDO' | 'VENCENDO' | 'VENCIDO' | 'SEM_CERTIFICADO' | 'SEM_VALIDADE';
  ambiente: string;
};

export type PainelFiscal = {
  ano: number;
  mes: number;
  modo_escopo: string;
  empresas: FiscalEmpresa[];
  kpis: {
    nfe_saida_autorizadas: number;
    valor_saidas_autorizadas: string;
    nfe_saida_rejeitadas: number;
    nfe_entrada_mes: number;
    valor_entradas_mes: string;
    cte_mes: number;
    valor_frete_cte_mes: string;
    dfe_aguardando_manifestacao: number;
    guias_abertas: number;
    valor_guias_abertas: string;
    mdfe_abertos: number;
    certificados_em_alerta: number;
  };
  pendencias: FiscalPendencia[];
  apuracao: {
    id: number;
    status: string;
    data_inicio: string;
    data_fim: string;
    saldo_icms: string;
  } | null;
  numeracoes: {
    id: number;
    empresa_id: number;
    modelo: string;
    serie: string;
    ambiente: string;
    tipo_operacao: string;
    proximo_numero: number;
    ultimo_autorizado: number | null;
  }[];
  certificados: CertificadoDigital[];
};

export type TrilhaFiscalTipo = 'entrada' | 'cte' | 'saida' | 'mdfe' | 'recebido';

export type TrilhaFiscal = {
  tipo: TrilhaFiscalTipo;
  titulo: string;
  etapas: {
    chave: string;
    rotulo: string;
    estado: 'feito' | 'atual' | 'pendente';
    detalhe: string;
    rota: string;
  }[];
  vinculos: { tipo: string; rotulo: string; detalhe: string; rota: string }[];
};

export type Mdfe = {
  id: number;
  empresa: number;
  expedicao: number | null;
  expedicao_resumo: {
    id: number;
    codigo: string;
    status: string;
    status_label: string;
    motorista_nome: string;
    placa_veiculo: string;
    rota: string;
  } | null;
  empresa_nome: string;
  numero: string;
  serie: string;
  chave_acesso: string;
  status: 'RASCUNHO' | 'AUTORIZADO' | 'ENCERRADO' | 'CANCELADO';
  status_label: string;
  data_emissao: string | null;
  uf_inicio: string;
  uf_fim: string;
  municipio_inicio: string;
  municipio_fim: string;
  placa_veiculo: string;
  motorista_nome: string;
  motorista_cpf: string;
  valor_carga: string;
  peso_bruto_kg: string;
  quantidade_documentos: number;
  chaves_nfe_vinculadas: string[];
  chaves_cte_vinculadas: string[];
  protocolo_autorizacao: string;
  protocolo_encerramento: string;
  encerrado_em: string | null;
  cancelado_em: string | null;
  motivo_cancelamento: string;
  observacoes: string;
  criado_em: string;
  atualizado_em: string;
};

export type MdfeResumo = {
  total: number;
  autorizados_abertos: number;
  rascunhos: number;
  encerrados: number;
  cancelados: number;
  valor_carga_aberta: string;
};

export type LivrosRelatorios = {
  ano: number;
  mes: number;
  modo_escopo: string;
  empresas: FiscalEmpresa[];
  resumo: { tipo: string; quantidade: number; valor: string }[];
  total_documentos: number;
  documentos: {
    tipo: string;
    empresa: string;
    numero: string;
    serie: string;
    data: string;
    participante: string;
    chave: string;
    valor: string;
    status: string;
  }[];
};

export const fiscalRedesenhoService = {
  async painel(ano: number, mes: number): Promise<PainelFiscal> {
    const r = await api.get<PainelFiscal>('fiscal/painel/', { params: { ano, mes } });
    return r.data;
  },
  async certificados(): Promise<{
    modo_escopo: string;
    resumo: {
      total: number;
      validos: number;
      vencendo_30d: number;
      vencidos: number;
      sem_certificado: number;
    };
    itens: CertificadoDigital[];
  }> {
    const r = await api.get('fiscal/certificados-digitais/');
    return r.data;
  },
  async livros(ano: number, mes: number): Promise<LivrosRelatorios> {
    const r = await api.get<LivrosRelatorios>('fiscal/livros-relatorios/', {
      params: { ano, mes },
    });
    return r.data;
  },
  async baixarLivroCsv(ano: number, mes: number): Promise<void> {
    const r = await api.get<Blob>('fiscal/livros-relatorios/', {
      params: { ano, mes, formato: 'csv' },
      responseType: 'blob',
    });
    const url = URL.createObjectURL(r.data);
    const a = document.createElement('a');
    a.href = url;
    a.download = `livro-documentos-${ano}-${String(mes).padStart(2, '0')}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  },
  async mdfeResumo(): Promise<MdfeResumo> {
    const r = await api.get<MdfeResumo>('fiscal/mdfe/resumo/');
    return r.data;
  },
  async trilha(tipo: TrilhaFiscalTipo, id: number): Promise<TrilhaFiscal> {
    const r = await api.get<TrilhaFiscal>('fiscal/trilha/', {
      params: { tipo, id },
    });
    return r.data;
  },
  async mdfeLista(params: {
    search?: string;
    status?: string;
    expedicao?: number;
  }): Promise<{
    count: number;
    results: Mdfe[];
  }> {
    const r = await api.get('fiscal/mdfe/', { params });
    return Array.isArray(r.data) ? { count: r.data.length, results: r.data } : r.data;
  },
  async mdfeDetalhe(id: number): Promise<Mdfe> {
    const r = await api.get<Mdfe>(`fiscal/mdfe/${id}/`);
    return r.data;
  },
  async mdfeSalvar(id: number | null, dados: Partial<Mdfe>): Promise<Mdfe> {
    const r = id
      ? await api.patch<Mdfe>(`fiscal/mdfe/${id}/`, dados)
      : await api.post<Mdfe>('fiscal/mdfe/', dados);
    return r.data;
  },
  async mdfeEncerrar(id: number): Promise<Mdfe> {
    const r = await api.post<Mdfe>(`fiscal/mdfe/${id}/encerrar/`, {});
    return r.data;
  },
  async mdfeCancelar(id: number, motivo: string): Promise<Mdfe> {
    const r = await api.post<Mdfe>(`fiscal/mdfe/${id}/cancelar/`, { motivo });
    return r.data;
  },
  async mdfeImportarXml(xml: string): Promise<Mdfe & { ja_existia: boolean }> {
    const r = await api.post('fiscal/mdfe/importar-xml/', { xml });
    return r.data;
  },
};
