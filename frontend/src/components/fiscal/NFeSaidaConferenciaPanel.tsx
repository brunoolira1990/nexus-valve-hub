import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  Calculator,
  Check,
  CheckCircle2,
  Circle,
  ClipboardCheck,
  DollarSign,
  Download,
  FileCode,
  FileEdit,
  FileText,
  History,
  Loader2,
  Mail,
  Menu,
  MoreHorizontal,
  Package,
  RefreshCw,
  Save,
  Search,
  Send,
  ShieldAlert,
  Trash2,
  Truck,
  XCircle,
} from 'lucide-react';
import { toast } from 'sonner';

import { AlocacaoAtendimentoGerenciarSection } from '@/components/comercial/AlocacaoAtendimentoGerenciarPanel';
import { AtendimentoOperacionalResumo } from '@/components/comercial/AtendimentoOperacionalResumo';
import { MotivoAcaoDestrutivaModal } from '@/components/comercial/MotivoAcaoDestrutivaModal';
import { FormShell } from '@/components/layout/FormShell';
import { Modal } from '@/components/Modal';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { Sheet, SheetContent, SheetHeader, SheetTitle } from '@/components/ui/sheet';
import { Checkbox } from '@/components/ui/checkbox';
import { Switch } from '@/components/ui/switch';
import { GerarContasReceberNfeModal } from '@/components/fiscal/GerarContasReceberNfeModal';
import { NFeCancelamentoModal } from '@/components/fiscal/NFeCancelamentoModal';
import { NFeCartaCorrecaoModal } from '@/components/fiscal/NFeCartaCorrecaoModal';
import { NFeChecklistHomologacaoModal } from '@/components/fiscal/NFeChecklistHomologacaoModal';
import { NFeConsultaSefazModal } from '@/components/fiscal/NFeConsultaSefazModal';
import { NFeEnvioDanfeXmlModal } from '@/components/fiscal/NFeEnvioDanfeXmlModal';
import { NFeFinanceiroPanel } from '@/components/fiscal/NFeFinanceiroPanel';
import { NFeInutilizacaoModal } from '@/components/fiscal/NFeInutilizacaoModal';
import { NFeSaidaAcoesOperacionais } from '@/components/fiscal/NFeSaidaAcoesOperacionais';
import { NFeSaidaAtualizarImpostosModal } from '@/components/fiscal/NFeSaidaAtualizarImpostosModal';
import { NFeSaidaEfeitosPanel } from '@/components/fiscal/NFeSaidaEfeitosPanel';
import { NFeSaidaEmissaoProducaoPanel } from '@/components/fiscal/NFeSaidaEmissaoProducaoPanel';
import { SaidaExecutiveKpis } from '@/components/fiscal/SaidaExecutiveKpis';
import { SaidaItemCompacto, type SaidaItemView } from '@/components/fiscal/SaidaItemCompacto';
import { SaidaItemDetalhesTabs } from '@/components/fiscal/SaidaItemDetalhesTabs';
import {
  SaidaSidebarWidgets,
  type CenarioFiscalPayload,
} from '@/components/fiscal/SaidaSidebarWidgets';
import {
  SAIDA_ETAPA_TO_TAB,
  SAIDA_TAB_TO_ETAPA,
  SaidaStepper,
  derivarEstadoEtapasSaida,
  type SaidaDocumentoTabId,
  type SaidaEtapaId,
} from '@/components/fiscal/SaidaStepper';
import { PopupBlockedError, visualizarPdfEmNovaAba } from '@/lib/downloadBlobFile';
import { expedicaoService } from '@/services/api/expedicao';
import type { ExpedicaoItem } from '@/types/expedicao';
import { formatMoneyBRL } from '@/lib/numberFields';
import { TransportadoraNFeField } from '@/components/fiscal/TransportadoraNFeField';
import { VirtualConferenciaItemList } from '@/components/fiscal/VirtualConferenciaItemList';
import { buildCartaCorrecaoContextoFromConferencia } from '@/lib/nfeCartaCorrecaoPreview';
import { isNfeAmbienteProducao } from '@/lib/empresaNfeAmbiente';
import {
  deveUsarDanfeAutorizado,
  obterMatrizAcoesNfeSaida,
  resolverContextoNfeSaida,
} from '@/lib/nfeSaidaAcoesMatriz';
import {
  MSG_AMBIENTE_NAO_DEFINIDO,
  ambienteEmissaoNfeDefinido,
  resolverAmbienteEmissaoNfeConferencia,
} from '@/lib/nfeSaidaAmbienteEmissao';
import {
  GRUPO_VALIDACAO_LABELS,
  badgeStatusConferencia,
} from '@/lib/nfeSaidaConferencia';
import {
  conferenciaTemAlteracoesNaoSalvas,
  snapshotConferenciaDirty,
  transporteTemDadosPreenchidos,
  type ConferenciaDirtySnapshot,
} from '@/lib/nfeSaidaConferenciaDirty';
import {
  montarItensComplementaresConferencia,
  type ItemConferenciaComplementar,
} from '@/lib/nfeSaidaConferenciaSave';
import {
  MODALIDADE_FRETE_OPCOES,
  agruparValidacaoPorGrupo,
  agruparValidacaoPorSeveridade,
  alertasTransporteLocal,
  transportadoraStub,
} from '@/lib/nfeSaidaConferenciaUx';
import { podeExibirBotaoEmitirProducao } from '@/lib/nfeSaidaEmissaoProducao';
import {
  deveExibirMensagemProntaEmissao,
  isAutorizadaHomologacao,
  mensagemConfirmacaoDescarteRascunho,
  mensagemProntaParaEmissao,
  nfePodeDescartarRascunho,
  nfeSalvarFormularioBloqueado,
} from '@/lib/nfeSaidaUi';
import { extrairErrosXsd } from '@/lib/nfeXsdErros';
import { cn } from '@/lib/utils';
import { apiErrorMessage } from '@/services/api/config';
import {
  nfeSaidasService,
  type DanfePreviewMeta,
  type NFeSaidaConferenciaPayload,
  type NFeSaidaPreviewXmlResponse,
  type NFeSaidaProntidaoPayload,
  type ValidacaoNFeSaidaItem,
  type ValidacaoNFeSaidaResponse,
} from '@/services/api/fiscal';
import type { Transportadora } from '@/types';
import type { ResumoAtendimentoOperacional } from '@/types/atendimentoOperacional';

type FiltroItensSaida = 'todos' | 'divergencia' | 'reforma' | 'travados';

const SEFAZ_TIMELINE_STEPS = [
  { id: 'RASCUNHO', label: 'Rascunho' },
  { id: 'PRONTA', label: 'Pronta' },
  { id: 'NUMERACAO_RESERVADA', label: 'Numeração' },
  { id: 'XML_ASSINADO', label: 'XML Assinado' },
  { id: 'ENVIADA', label: 'Enviada' },
  { id: 'AUTORIZADA', label: 'Autorizada' },
] as const;

function indiceTimelineSefaz(
  statusConferencia: string,
  statusSefaz: string,
  autorizada: boolean,
): number {
  if (autorizada) return 5;
  if (
    statusSefaz === 'ENVIADA_HOMOLOGACAO' ||
    statusSefaz === 'ENVIADA_PRODUCAO' ||
    statusSefaz === 'AGUARDANDO_PROCESSAMENTO' ||
    statusSefaz === 'LOTE_PROCESSADO_SEM_PROTOCOLO' ||
    statusSefaz.includes('REJEITADA') ||
    statusSefaz === 'ERRO_TRANSMISSAO'
  ) {
    return 4;
  }
  if (statusSefaz === 'XML_ASSINADO') return 3;
  if (statusSefaz === 'NUMERACAO_RESERVADA' || statusSefaz === 'XML_GERADO') return 2;
  if (statusConferencia === 'PRONTA_PARA_EMISSAO') return 1;
  return 0;
}

function resolverAbaParaPendencia(grupo?: string, codigo?: string): SaidaDocumentoTabId {
  const c = (codigo || '').toUpperCase();
  if (c.includes('INDICADOR') || c.includes('INDFINAL') || c.includes('INDPRES')) {
    return 'atendimento';
  }
  const g = (grupo || '').toLowerCase();
  if (g.includes('fiscal') || g.includes('impost') || g.includes('reforma') || g.includes('difal')) {
    return 'fiscal';
  }
  if (g.includes('transp') || g.includes('entreg') || g.includes('atend') || g.includes('indicad') || g.includes('observ')) {
    return 'atendimento';
  }
  if (g.includes('financ') || g.includes('parcel') || g.includes('duplic')) {
    return 'financeiro';
  }
  if (g.includes('item') || g.includes('prod')) {
    return 'itens';
  }
  return 'sefaz';
}

const LABELS_ABAS_SAIDA: Record<SaidaDocumentoTabId, string> = {
  itens: 'Itens',
  fiscal: 'Fiscal & Reforma',
  sefaz: 'SEFAZ / Emissão',
  financeiro: 'Financeiro',
  atendimento: 'Atendimento / Logística',
  historico: 'Histórico',
};

type Props = {
  nfeId: number;
  onClose?: () => void;
  onSaved?: () => void;
  initialTab?: SaidaDocumentoTabId;
};

function SeveridadeBloco({
  titulo,
  badgeClass,
  itens,
}: {
  titulo: string;
  badgeClass: string;
  itens: ValidacaoNFeSaidaItem[];
}) {
  if (!itens.length) return null;
  const porGrupo = agruparValidacaoPorGrupo(itens);
  return (
    <div className="rounded-md border border-border overflow-hidden">
      <div className="flex items-center gap-2 px-3 py-2 bg-muted/30 border-b border-border">
        <span className={badgeClass}>{titulo}</span>
        <span className="text-xs text-muted-foreground">{itens.length}</span>
      </div>
      <div className="p-2 space-y-2 max-h-48 overflow-y-auto">
        {Object.entries(porGrupo).map(([grupo, lista]) => (
          <div key={grupo}>
            <p className="text-xs font-medium text-muted-foreground mb-0.5">
              {GRUPO_VALIDACAO_LABELS[grupo] ?? grupo}
            </p>
            <ul className="text-xs space-y-0.5 pl-3 list-disc">
              {lista.map((x, i) => (
                <li key={`${grupo}-${i}`}>{x.mensagem}</li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </div>
  );
}

function montarPayloadConferencia(
  conf: NFeSaidaConferenciaPayload,
  origemComercialTravada: boolean,
): Record<string, unknown> {
  const nfe = conf.nfe;
  const tr = conf.transporte;
  const obs = conf.observacoes;
  const itens = montarItensComplementaresConferencia(
    conf.itens as unknown as ItemConferenciaComplementar[],
    origemComercialTravada,
  );
  return {
    transportadora_id: tr.transportadora_id ?? null,
    modalidade_frete: tr.modalidade_frete ?? '9',
    valor_frete: tr.valor_frete ?? 0,
    quantidade_volumes: tr.quantidade_volumes ?? 0,
    peso_bruto: tr.peso_bruto ?? 0,
    peso_liquido: tr.peso_liquido ?? 0,
    especie_volumes: tr.especie_volumes ?? '',
    marca_volumes: tr.marca_volumes ?? '',
    numeracao_volumes: tr.numeracao_volumes ?? '',
    placa_veiculo: tr.placa_veiculo ?? '',
    uf_veiculo: tr.uf_veiculo ?? '',
    observacoes_nfe: obs.observacoes_nfe ?? '',
    informacoes_adicionais: obs.informacoes_adicionais ?? '',
    informacoes_fisco: obs.informacoes_fisco ?? '',
    observacoes_internas: obs.observacoes_internas ?? '',
    pedido_cliente_numero: nfe.pedido_cliente_numero ?? '',
    pedido_cliente_observacao: nfe.pedido_cliente_observacao ?? '',
    ...(conf.indicadores_fiscais
      ? {
        ind_final: conf.indicadores_fiscais.ind_final,
        ind_pres: conf.indicadores_fiscais.ind_pres,
        indicadores_fiscais_confirmados: Boolean(
          conf.indicadores_fiscais.indicadores_fiscais_confirmados,
        ),
      }
      : {}),
    ...(conf.difal
      ? {
        difal_endereco_entrada_fisica_confirmado: Boolean(
          conf.difal.endereco_entrada_fisica_confirmado,
        ),
      }
      : {}),
    ...(itens ? { itens } : {}),
  };
}

export function NFeSaidaConferenciaPanel({
  nfeId,
  onClose: onCloseProp,
  onSaved: onSavedProp,
  initialTab = 'itens',
}: Props) {
  const navigate = useNavigate();
  const onClose = onCloseProp ?? (() => navigate('/nfe-saida'));
  const onSaved = onSavedProp ?? (() => undefined);

  const [conf, setConf] = useState<NFeSaidaConferenciaPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [saveLoading, setSaveLoading] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [validacao, setValidacao] = useState<ValidacaoNFeSaidaResponse | null>(null);
  const [validacaoLoading, setValidacaoLoading] = useState(false);
  const [marcarProntaLoading, setMarcarProntaLoading] = useState(false);
  const [selectedTransportadora, setSelectedTransportadora] = useState<Transportadora | null>(null);
  const [expandedItems, setExpandedItems] = useState<number[]>([]);
  const [filtroItens, setFiltroItens] = useState<FiltroItensSaida>('todos');
  const [buscaItem, setBuscaItem] = useState('');
  const [modoTecnico, setModoTecnico] = useState(false);
  const [sidebarMobileOpen, setSidebarMobileOpen] = useState(false);
  const [activeTab, setActiveTab] = useState<SaidaDocumentoTabId>(initialTab);
  const [autorizacaoInternaOpen, setAutorizacaoInternaOpen] = useState(false);
  const [autorizacaoInternaLoading, setAutorizacaoInternaLoading] = useState(false);

  const [xmlModalOpen, setXmlModalOpen] = useState(false);
  const [xmlPreview, setXmlPreview] = useState<NFeSaidaPreviewXmlResponse | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [danfeMeta, setDanfeMeta] = useState<DanfePreviewMeta | null>(null);
  const [danfeLoading, setDanfeLoading] = useState(false);
  const [historicoRefreshKey, setHistoricoRefreshKey] = useState(0);
  const [emissaoLoading, setEmissaoLoading] = useState(false);
  const [emissaoMsg, setEmissaoMsg] = useState<string | null>(null);
  const [validarXmlLoading, setValidarXmlLoading] = useState(false);
  const [validacaoXsdErros, setValidacaoXsdErros] = useState<Array<Record<string, unknown>>>([]);
  const [emitirHomologConfirmOpen, setEmitirHomologConfirmOpen] = useState(false);
  const [mod9ConfirmOpen, setMod9ConfirmOpen] = useState(false);
  const [descarteOpen, setDescarteOpen] = useState(false);
  const [descarteLoading, setDescarteLoading] = useState(false);
  const [expedicoesVinculadas, setExpedicoesVinculadas] = useState<ExpedicaoItem[]>([]);
  const [expedicoesLoading, setExpedicoesLoading] = useState(false);

  useEffect(() => {
    if (typeof expedicaoService?.listPaginated !== 'function') return;
    let active = true;
    setExpedicoesLoading(true);
    expedicaoService
      .listPaginated({ nfe_saida_id: nfeId, page_size: 5 })
      .then((res) => {
        if (!active) return;
        setExpedicoesVinculadas(res?.results || []);
      })
      .catch(() => {
        if (!active) return;
        setExpedicoesVinculadas([]);
      })
      .finally(() => {
        if (active) setExpedicoesLoading(false);
      });
    return () => {
      active = false;
    };
  }, [nfeId]);
  const [atualizarImpostosOpen, setAtualizarImpostosOpen] = useState(false);
  const [envioEmailOpen, setEnvioEmailOpen] = useState(false);
  const [checklistOpen, setChecklistOpen] = useState(false);
  const [gerarCrOpen, setGerarCrOpen] = useState(false);
  const [consultaSefazOpen, setConsultaSefazOpen] = useState(false);
  const [cartaCorrecaoOpen, setCartaCorrecaoOpen] = useState(false);
  const [cancelamentoOpen, setCancelamentoOpen] = useState(false);
  const [inutilizacaoOpen, setInutilizacaoOpen] = useState(false);
  const [reservarLoading, setReservarLoading] = useState(false);
  const [baselineSnapshot, setBaselineSnapshot] = useState<ConferenciaDirtySnapshot | null>(null);
  const [acaoLoadingMsg, setAcaoLoadingMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setAcaoLoadingMsg('Carregando conferência...');
    try {
      const data = await nfeSaidasService.conferencia(nfeId, { modo: 'abertura' });
      setConf(data);
      setBaselineSnapshot(snapshotConferenciaDirty(data));
      setValidacao((data.checklist as ValidacaoNFeSaidaResponse | null) ?? null);
      const emissaoSt = data.emissao_sefaz?.status_emissao_sefaz;
      if (emissaoSt !== 'ERRO_TRANSMISSAO') {
        setValidacaoXsdErros([]);
      }
      const tr = data.transporte as {
        transportadora_id?: number | null;
        transportadora_nome?: string;
        transportadora_cnpj?: string;
      };
      if (tr.transportadora_id) {
        setSelectedTransportadora(
          transportadoraStub(tr.transportadora_id, tr.transportadora_nome || '', tr.transportadora_cnpj || ''),
        );
      } else {
        setSelectedTransportadora(null);
      }
    } catch (err) {
      setSaveError(apiErrorMessage(err));
    } finally {
      setLoading(false);
      setAcaoLoadingMsg(null);
    }
  }, [nfeId]);

  useEffect(() => {
    void load();
  }, [load]);

  const validacaoAgrupada = useMemo(() => agruparValidacaoPorSeveridade(validacao), [validacao]);
  const alteracoesNaoSalvas = useMemo(
    () => (conf ? conferenciaTemAlteracoesNaoSalvas(conf, baselineSnapshot) : false),
    [conf, baselineSnapshot],
  );

  const contextoAcao = useMemo(
    () =>
      resolverContextoNfeSaida(
        {
          status: conf?.nfe?.status ? String(conf.nfe.status) : undefined,
          status_emissao_sefaz: conf?.emissao_sefaz?.status_emissao_sefaz,
          ambiente_emissao: conf ? resolverAmbienteEmissaoNfeConferencia(conf) : undefined,
          chave_acesso: conf?.apresentacao?.chave_acesso || conf?.emissao_sefaz?.chave_acesso,
          tem_xml_autorizado: conf?.emissao_sefaz?.tem_xml_autorizado,
          autorizada_producao: conf?.emissao_producao?.autorizada_producao,
        },
        conf?.emissao_sefaz ?? undefined,
      ),
    [conf],
  );

  const acoesFiscaisPosAutorizacao = useMemo(() => {
    if (!conf) return [];
    const autorizadaHomologCtx = isAutorizadaHomologacao(
      { status: String(conf.nfe.status ?? '') },
      conf.emissao_sefaz ?? null,
    );
    const prontidaoCtx = (conf.prontidao ?? {}) as NFeSaidaProntidaoPayload;
    const podeValidarCtx = Boolean(conf.permissoes.pode_validar_conferencia ?? prontidaoCtx.pode_validar);
    const podeTentarHomologCtx =
      Boolean(conf.permissoes.pode_tentar_emitir_homologacao) && !contextoAcao.isAmbienteProducao;
    const descarteCtx = nfePodeDescartarRascunho({
      status: String(conf.nfe.status ?? ''),
      status_emissao_sefaz: conf.emissao_sefaz?.status_emissao_sefaz,
      protocolo_autorizacao:
        conf.emissao_sefaz?.protocolo_autorizacao || conf.apresentacao?.protocolo_autorizacao,
      cstat_autorizacao: conf.nfe.cstat_autorizacao ? String(conf.nfe.cstat_autorizacao) : undefined,
    });
    return obterMatrizAcoesNfeSaida(contextoAcao, {
      podeDescartar: descarteCtx.pode,
      podeValidar: podeValidarCtx && !autorizadaHomologCtx,
      podeEmitirHomolog: podeTentarHomologCtx && !autorizadaHomologCtx,
      podeEmitirProducao:
        contextoAcao.exibirPainelEmissaoProducao &&
        podeExibirBotaoEmitirProducao(conf.emissao_producao, conf.permissoes),
    }).filter((a) => a.grupo === 'fiscal');
  }, [conf, contextoAcao]);

  const cenarioFiscal = useMemo(
    () => (conf as (NFeSaidaConferenciaPayload & { cenario_fiscal?: CenarioFiscalPayload }) | null)?.cenario_fiscal,
    [conf],
  );

  const cenarioPorItem = useMemo(() => {
    const map = new Map<number, NonNullable<CenarioFiscalPayload['por_item']>[number]>();
    for (const row of cenarioFiscal?.por_item || []) {
      map.set(row.item_id, row);
    }
    return map;
  }, [cenarioFiscal]);

  const itensNormalizados: SaidaItemView[] = useMemo(() => {
    if (!conf) return [];
    return conf.itens.map((raw, idx) => {
      const itemId = Number(raw.item_id ?? idx + 1);
      return {
        ...(raw as Record<string, unknown>),
        id: itemId,
        item_id: itemId,
      } as SaidaItemView;
    });
  }, [conf]);

  const itensFiltrados = useMemo(() => {
    const q = buscaItem.trim().toLowerCase();
    const travada = Boolean(conf?.permissoes?.origem_comercial_travada);
    return itensNormalizados.filter((it) => {
      const cenario = cenarioPorItem.get(it.item_id);
      if (filtroItens === 'divergencia') {
        const div = Boolean(cenario?.divergente || (cenario && !cenario.regra_encontrada));
        if (!div) return false;
      } else if (filtroItens === 'reforma') {
        const stRef = String(it.status_reforma || '').toUpperCase();
        if (stRef === 'OK' || stRef === 'CALCULADA') return false;
      } else if (filtroItens === 'travados') {
        if (!travada) return false;
      }

      if (!q) return true;
      const haystack = [it.produto_codigo, it.descricao, it.ncm, it.cfop]
        .filter(Boolean)
        .join(' ')
        .toLowerCase();
      return haystack.includes(q);
    });
  }, [itensNormalizados, buscaItem, filtroItens, cenarioPorItem, conf?.permissoes?.origem_comercial_travada]);

  const handleSelectEtapa = useCallback((etapa: SaidaEtapaId) => {
    setActiveTab(SAIDA_ETAPA_TO_TAB[etapa]);
  }, []);

  if (loading) {
    return (
      <FormShell titulo={`NF-e Saída #${nfeId}`} onVoltar={onClose} mostrarRail={false}>
        <div
          className="flex flex-col items-center justify-center py-16 gap-3 rounded-lg border border-border bg-card"
          data-testid="nfe-saida-conferencia-loading"
        >
          <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
          <p className="text-sm text-muted-foreground">{acaoLoadingMsg ?? 'Carregando conferência...'}</p>
        </div>
      </FormShell>
    );
  }

  if (!conf) {
    return (
      <FormShell titulo={`NF-e Saída #${nfeId}`} onVoltar={onClose} mostrarRail={false}>
        <div
          className="flex flex-col items-center justify-center py-12 gap-4 px-4 text-center rounded-lg border border-border bg-card"
          data-testid="nfe-saida-conferencia-error"
        >
          <p className="text-sm text-destructive">
            {saveError || 'Não foi possível carregar a conferência desta NF-e.'}
          </p>
          <button type="button" className="erp-btn-outline" onClick={() => void load()}>
            Tentar novamente
          </button>
        </div>
      </FormShell>
    );
  }

  const { nfe, permissoes, apresentacao } = conf;
  const statusStr = String(nfe.status ?? '');
  const resumoOperacional = nfe.resumo_atendimento_operacional as ResumoAtendimentoOperacional | undefined;
  const complementosEditaveis = Boolean(permissoes.dados_complementares_editaveis);
  const podeAtualizarImpostos = Boolean(permissoes.pode_atualizar_impostos);
  const podeSalvar = !nfeSalvarFormularioBloqueado(statusStr) && complementosEditaveis;
  const prontidao = (conf.prontidao ?? {}) as NFeSaidaProntidaoPayload;
  const autorizadaHomolog = isAutorizadaHomologacao({ status: statusStr }, conf.emissao_sefaz ?? null);
  const autorizadaProducao = Boolean(contextoAcao.autorizadaProducao);
  const autorizada = Boolean(autorizadaHomolog || autorizadaProducao);
  const cancelada = Boolean(contextoAcao.cancelada);
  const sefazStUpper = (conf.emissao_sefaz?.status_emissao_sefaz || '').trim().toUpperCase();
  const rejeitada =
    sefazStUpper.includes('REJEITADA') ||
    sefazStUpper === 'ERRO_TRANSMISSAO' ||
    sefazStUpper === 'ERRO_RETORNO_SEFAZ';

  const ambienteEmissaoNfe = resolverAmbienteEmissaoNfeConferencia(conf);
  const ambienteEmissaoDefinido =
    Boolean(permissoes.ambiente_emissao_definido) || ambienteEmissaoNfeDefinido(ambienteEmissaoNfe);
  const isAmbienteProducaoNfe = isNfeAmbienteProducao(ambienteEmissaoNfe);
  const exibirMensagemPronta = deveExibirMensagemProntaEmissao(prontidao.status_conferencia, autorizadaHomolog);
  const podeValidarConferencia = Boolean(permissoes.pode_validar_conferencia ?? prontidao.pode_validar);
  const podeMarcarPronta = Boolean(permissoes.pode_marcar_pronta ?? prontidao.pode_marcar_pronta);
  const motivoMarcarProntaBloqueado = permissoes.motivo_marcar_pronta_bloqueado ?? '';
  const podeTentarEmitirHomolog =
    Boolean(permissoes.pode_tentar_emitir_homologacao) && !isAmbienteProducaoNfe;
  const podeEmitirHomolog = Boolean(permissoes.pode_emitir_homologacao);
  const podeEmitirProducao = Boolean(
    conf.emissao_producao?.pode_emitir ?? permissoes.pode_emitir_producao,
  );
  const podeEmitirAtual = isAmbienteProducaoNfe ? podeEmitirProducao : podeEmitirHomolog;
  const motivoEmitirBloqueado = isAmbienteProducaoNfe
    ? conf.emissao_producao?.motivo_bloqueio || permissoes.motivo_emitir_producao_bloqueado || ''
    : permissoes.motivo_emitir_homologacao_bloqueado || '';

  const divergenciasFiscaisCount = Number(cenarioFiscal?.resumo?.itens_divergentes ?? 0);
  const itensSemCoberturaCount = Number(cenarioFiscal?.resumo?.itens_sem_cobertura ?? 0);
  const reformaBadge = badgeStatusConferencia(String(conf.reforma_tributaria?.resumo?.status ?? ''));
  const protocoloAutorizacao =
    conf.emissao_sefaz?.nfe?.protocolo ||
    conf.emissao_sefaz?.protocolo_autorizacao ||
    conf.emissao_producao?.protocolo_autorizacao ||
    apresentacao?.protocolo_autorizacao ||
    '';

  const descartePerm = nfePodeDescartarRascunho({
    status: statusStr,
    status_emissao_sefaz: conf.emissao_sefaz?.status_emissao_sefaz,
    protocolo_autorizacao: protocoloAutorizacao || undefined,
    cstat_autorizacao: nfe.cstat_autorizacao ? String(nfe.cstat_autorizacao) : undefined,
  });

  const transporte = conf.transporte as Record<string, unknown>;
  const modalidadeFrete = String(transporte.modalidade_frete ?? '9');
  const alertasTransp = alertasTransporteLocal({
    modalidade_frete: modalidadeFrete,
    transportadora_id: transporte.transportadora_id as number | null | undefined,
    quantidade_volumes: Number(transporte.quantidade_volumes) || 0,
    peso_bruto: Number(transporte.peso_bruto) || 0,
    peso_liquido: Number(transporte.peso_liquido) || 0,
    valor_frete: Number(transporte.valor_frete) || 0,
    placa_veiculo: String(transporte.placa_veiculo ?? ''),
    uf_veiculo: String(transporte.uf_veiculo ?? ''),
    especie_volumes: String(transporte.especie_volumes ?? ''),
    marca_volumes: String(transporte.marca_volumes ?? ''),
    numeracao_volumes: String(transporte.numeracao_volumes ?? ''),
  });

  const pedidoClienteNumero = String(nfe.pedido_cliente_numero ?? '');
  const pedidoClienteObservacao = String(nfe.pedido_cliente_observacao ?? '');
  const pedidoClienteExcedeXped = pedidoClienteNumero.trim().length > 15;

  const patchNfe = (
    key: 'pedido_cliente_numero' | 'pedido_cliente_observacao',
    value: string,
  ) => {
    setConf((p) => (p ? { ...p, nfe: { ...p.nfe, [key]: value } } : p));
  };

  const patchField = (section: 'observacoes' | 'transporte', key: string, value: unknown) => {
    setConf((p) => {
      if (!p) return p;
      if (section === 'observacoes') {
        return { ...p, observacoes: { ...p.observacoes, [key]: String(value ?? '') } };
      }
      return { ...p, transporte: { ...p.transporte, [key]: value } };
    });
  };

  const patchIndicadores = (key: 'ind_final' | 'ind_pres', value: string) => {
    setConf((p) =>
      p
        ? {
          ...p,
          indicadores_fiscais: {
            ...(p.indicadores_fiscais ?? { ind_final: '1', ind_pres: '1' }),
            [key]: value,
            indicadores_fiscais_confirmados: true,
          },
        }
        : p,
    );
  };

  const patchIndicadoresConfirmacao = (value: boolean) => {
    setConf((p) =>
      p
        ? {
          ...p,
          indicadores_fiscais: {
            ...(p.indicadores_fiscais ?? { ind_final: '1', ind_pres: '1' }),
            indicadores_fiscais_confirmados: value,
          },
        }
        : p,
    );
  };

  const patchDifalConfirmacao = (value: boolean) => {
    setConf((p) =>
      p && p.difal
        ? { ...p, difal: { ...p.difal, endereco_entrada_fisica_confirmado: value } }
        : p,
    );
  };

  const patchItemComplementar = (
    itemId: number,
    key:
      | 'pedido_cliente_numero_editavel'
      | 'pedido_cliente_item_editavel'
      | 'observacao_item'
      | 'informacao_adicional_item',
    value: string,
  ) => {
    setConf((p) => {
      if (!p) return p;
      return {
        ...p,
        itens: p.itens.map((it) =>
          Number(it.item_id) === itemId ? { ...it, [key]: value } : it,
        ),
      };
    });
  };

  const handleModalidadeFreteChange = (novoValor: string) => {
    if (novoValor === '9' && transporteTemDadosPreenchidos(transporte)) {
      setMod9ConfirmOpen(true);
      return;
    }
    patchField('transporte', 'modalidade_frete', novoValor);
  };

  const limparDadosTransporte = () => {
    setSelectedTransportadora(null);
    setConf((p) =>
      p
        ? {
          ...p,
          transporte: {
            ...p.transporte,
            modalidade_frete: '9',
            transportadora_id: null,
            valor_frete: 0,
            quantidade_volumes: 0,
            especie_volumes: '',
            marca_volumes: '',
            numeracao_volumes: '',
            peso_bruto: 0,
            peso_liquido: 0,
            placa_veiculo: '',
            uf_veiculo: '',
          },
        }
        : p,
    );
  };

  const handleImpostosAtualizados = async (novaConf: NFeSaidaConferenciaPayload) => {
    setConf(novaConf);
    setBaselineSnapshot(snapshotConferenciaDirty(novaConf));
    setHistoricoRefreshKey((k) => k + 1);
    setValidacao((novaConf.checklist as ValidacaoNFeSaidaResponse | null) ?? null);
    onSaved();
  };

  const aplicarRespostaProntidao = (res: {
    conferencia: NFeSaidaConferenciaPayload;
    validacao: ValidacaoNFeSaidaResponse;
  }) => {
    setConf(res.conferencia);
    setBaselineSnapshot(snapshotConferenciaDirty(res.conferencia));
    setValidacao(res.validacao);
    onSaved();
  };

  const persistConferencia = async (): Promise<boolean> => {
    if (!podeSalvar) return false;
    setSaveLoading(true);
    setSaveError(null);
    setAcaoLoadingMsg('Salvando alterações...');
    try {
      const payload = montarPayloadConferencia(conf, Boolean(permissoes.origem_comercial_travada));
      const res = await nfeSaidasService.salvarConferencia(nfeId, payload);
      setConf(res.conferencia);
      setBaselineSnapshot(snapshotConferenciaDirty(res.conferencia));
      if (res.conferencia.checklist) {
        setValidacao(res.conferencia.checklist as ValidacaoNFeSaidaResponse);
      }
      return true;
    } catch (err) {
      setSaveError(apiErrorMessage(err));
      return false;
    } finally {
      setSaveLoading(false);
      setAcaoLoadingMsg(null);
    }
  };

  const handleSave = async () => {
    const ok = await persistConferencia();
    if (ok) toast.success('Alterações da conferência salvas.');
  };

  const handleValidarConferencia = async () => {
    if (alteracoesNaoSalvas) {
      await handleSaveAndValidate();
      return;
    }
    setValidacaoLoading(true);
    setSaveError(null);
    try {
      const res = await nfeSaidasService.validarConferencia(nfeId);
      aplicarRespostaProntidao(res);
      toast.success('Conferência validada com os dados salvos.');
    } catch (err) {
      setSaveError(apiErrorMessage(err));
    } finally {
      setValidacaoLoading(false);
    }
  };

  const handleSaveAndValidate = async () => {
    if (!podeSalvar) return;
    setValidacaoLoading(true);
    setSaveError(null);
    try {
      const payload = montarPayloadConferencia(conf, Boolean(permissoes.origem_comercial_travada));
      const res = await nfeSaidasService.salvarEValidarConferencia(nfeId, payload);
      aplicarRespostaProntidao(res);
      toast.success('Alterações salvas e conferência validada.');
    } catch (err) {
      setSaveError(apiErrorMessage(err));
    } finally {
      setValidacaoLoading(false);
    }
  };

  const handleMarcarPronta = async () => {
    if (alteracoesNaoSalvas) {
      toast.error('Salve as alterações antes de marcar a NF-e como pronta.');
      return;
    }
    setMarcarProntaLoading(true);
    setSaveError(null);
    try {
      const res = await nfeSaidasService.marcarPronta(nfeId);
      aplicarRespostaProntidao(res);
      setHistoricoRefreshKey((k) => k + 1);
      toast.success(res.mensagem || 'NF-e marcada como pronta para emissão.');
    } catch (err) {
      setSaveError(apiErrorMessage(err));
    } finally {
      setMarcarProntaLoading(false);
    }
  };

  const handleReservarNumeracao = async () => {
    setReservarLoading(true);
    setSaveError(null);
    try {
      await nfeSaidasService.reservarNumeracao(nfeId);
      toast.success('Numeração reservada com sucesso.');
      await load();
      setHistoricoRefreshKey((k) => k + 1);
    } catch (err) {
      toast.error(apiErrorMessage(err, { fallback: 'Não foi possível reservar numeração.' }));
    } finally {
      setReservarLoading(false);
    }
  };

  const executarValidarXmlLocal = async () => {
    setValidarXmlLoading(true);
    setPreviewError(null);
    try {
      const res = (await nfeSaidasService.validarXmlSchema(nfeId)) as {
        ok?: boolean;
        mensagem?: string;
        erros?: Array<Record<string, unknown>>;
      };
      if (res.ok) {
        setValidacaoXsdErros([]);
        setEmissaoMsg(res.mensagem || 'XML válido contra o schema oficial da SEFAZ.');
      } else {
        setValidacaoXsdErros(extrairErrosXsd(res));
        setEmissaoMsg(res.mensagem || 'Falha na validação XSD local.');
      }
    } catch (err) {
      setPreviewError(apiErrorMessage(err));
    } finally {
      setValidarXmlLoading(false);
    }
  };

  const executarEmitirHomologacao = async () => {
    setEmissaoLoading(true);
    setEmissaoMsg(null);
    try {
      const res = await nfeSaidasService.emitirHomologacao(nfeId);
      setEmissaoMsg(res.mensagem || res.nfe?.xmotivo || 'Retorno SEFAZ recebido.');
      setEmitirHomologConfirmOpen(false);
      await load();
      setHistoricoRefreshKey((k) => k + 1);
      onSaved();
    } catch (err) {
      setPreviewError(apiErrorMessage(err));
    } finally {
      setEmissaoLoading(false);
    }
  };

  const handleBaixarDanfeDireto = async () => {
    setDanfeLoading(true);
    try {
      const usarAutorizado = deveUsarDanfeAutorizado({
        autorizadaHomolog,
        autorizadaProducao,
        cancelada,
        temXmlAutorizado: Boolean(conf.emissao_sefaz?.tem_xml_autorizado),
      });
      if (usarAutorizado) {
        await nfeSaidasService.baixarDanfeAutorizado(nfeId);
      } else {
        await nfeSaidasService.baixarDanfePreview(nfeId);
      }
    } catch (err) {
      toast.error(apiErrorMessage(err, { fallback: 'Não foi possível baixar o DANFE.' }));
    } finally {
      setDanfeLoading(false);
    }
  };

  const handleVerDanfePrevia = async () => {
    if (danfeLoading) return;
    setPreviewError(null);
    setDanfeLoading(true);
    try {
      await visualizarPdfEmNovaAba(async () => {
        const { blob, meta } = await nfeSaidasService.previewDanfeBlob(nfeId);
        setDanfeMeta(meta ?? null);
        return blob;
      });
    } catch (err) {
      if (err instanceof PopupBlockedError) {
        toast.error(err.message);
      } else {
        toast.error(apiErrorMessage(err, { fallback: 'Não foi possível gerar a prévia do DANFE.' }));
      }
    } finally {
      setDanfeLoading(false);
    }
  };

  const handleGerarXmlOficial = async () => {
    setPreviewError(null);
    try {
      const payload = await nfeSaidasService.previewXmlOficial(nfeId);
      setXmlPreview(payload);
      setXmlModalOpen(true);
    } catch (err) {
      setPreviewError(apiErrorMessage(err, { fallback: 'Não foi possível gerar o XML oficial.' }));
    }
  };

  const descartarRascunho = async (motivo: string) => {
    setDescarteLoading(true);
    try {
      const r = await nfeSaidasService.descartarRascunho(nfeId, { motivo });
      toast.success(r.mensagem || 'NF-e rascunho descartada internamente.');
      onSaved();
      onClose();
    } catch (err) {
      toast.error(apiErrorMessage(err, { fallback: 'Não foi possível descartar o rascunho.' }));
      throw err;
    } finally {
      setDescarteLoading(false);
    }
  };

  const executarGerarEntradaDevolucao = async () => {
    try {
      const res = await nfeSaidasService.gerarEntradaDevolucao(nfeId);
      if (!res.ok && !res.nf_entrada_id) {
        toast.error(res.mensagem || res.detail || 'Não foi possível gerar a entrada própria.');
        return;
      }
      toast.success(res.mensagem || 'Rascunho de entrada própria criado.');
      onClose();
      navigate(`/nfe-entrada?detalhe=${res.nf_entrada_id}`);
    } catch (err) {
      toast.error(apiErrorMessage(err, { fallback: 'Não foi possível gerar a entrada própria.' }));
    }
  };

  const toggleItemExpand = (itemId: number) => {
    setExpandedItems((prev) =>
      prev.includes(itemId) ? prev.filter((id) => id !== itemId) : [...prev, itemId],
    );
  };

  const handleIrParaItem = (itemId: number) => {
    setActiveTab('itens');
    setFiltroItens('todos');
    setBuscaItem('');
    setExpandedItems((prev) => (prev.includes(itemId) ? prev : [...prev, itemId]));
    setSidebarMobileOpen(false);
    window.setTimeout(() => {
      const el = document.querySelector(`[data-testid="saida-item-row-${itemId}"]`);
      if (el && typeof el.scrollIntoView === 'function') {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }, 60);
  };

  const handleAutorizacaoInterna = async () => {
    setAutorizacaoInternaLoading(true);
    try {
      await nfeSaidasService.aplicarEfeitosAutorizacaoInterna(
        nfeId,
        'Simulação interna dos efeitos da autorização.',
      );
      setAutorizacaoInternaOpen(false);
      toast.success('Efeitos de autorização interna aplicados.');
      await load();
      setHistoricoRefreshKey((k) => k + 1);
      onSaved();
    } catch (err) {
      toast.error(apiErrorMessage(err, { fallback: 'Não foi possível aplicar autorização interna.' }));
    } finally {
      setAutorizacaoInternaLoading(false);
    }
  };

  const statusConferenciaNorm = (prontidao.status_conferencia || '').trim().toUpperCase();
  const prontaParaEmissao = statusConferenciaNorm === 'PRONTA_PARA_EMISSAO';
  const busyGlobal =
    saveLoading ||
    validacaoLoading ||
    marcarProntaLoading ||
    emissaoLoading ||
    reservarLoading ||
    autorizacaoInternaLoading;

  const isDevolucao = String(nfe.fin_nfe || '1') === '4';
  const financeiroGerado = Boolean(conf.financeiro?.financeiro_gerado);
  const podeGerarCr = Boolean(
    autorizada &&
      !cancelada &&
      !isDevolucao &&
      !financeiroGerado &&
      conf.financeiro?.pode_gerar_contas_receber !== false,
  );
  const numeracaoReservada = Boolean(
    sefazStUpper === 'NUMERACAO_RESERVADA' ||
      sefazStUpper === 'XML_GERADO' ||
      sefazStUpper === 'XML_ASSINADO' ||
      conf.emissao_sefaz?.numero_nfe,
  );
  const pendenciasSefazCount =
    (!ambienteEmissaoDefinido ? 1 : 0) + (rejeitada ? 1 : 0) + (validacaoXsdErros.length > 0 ? 1 : 0);
  const totalAlertasFiscais = divergenciasFiscaisCount + itensSemCoberturaCount;
  const itensProblematicosFiscais = (cenarioFiscal?.por_item || []).filter(
    (item) => item.divergente || !item.regra_encontrada,
  );
  const totaisFiscais = conf.fiscal_atual?.totais || {};
  const difal = conf.difal;
  const difalEntregaDivergente = Boolean(
    difal?.uf_entrega && difal?.uf_destinatario && difal.uf_entrega !== difal.uf_destinatario,
  );
  const entregaCompleta =
    Boolean(String(transporte.entrega_cUF ?? '').trim()) &&
    Boolean(String(transporte.entrega_cMun ?? '').trim()) &&
    Boolean(String(transporte.entrega_xLgr ?? '').trim());
  const timelineSefazIdx = indiceTimelineSefaz(statusConferenciaNorm, sefazStUpper, autorizada);

  // Banner condicional: só aparece quando houver pendência que bloqueie validar/emitir; some quando resolvido.
  const pendenciaBanner: {
    mensagem: string;
    tabAlvo: SaidaDocumentoTabId;
    ctaLabel: string;
  } | null = !autorizada && !cancelada
    ? alteracoesNaoSalvas
      ? {
          mensagem:
            'Há alterações não salvas nos complementos. Salve antes de validar os dados persistidos ou marcar pronta.',
          tabAlvo: 'atendimento',
          ctaLabel: 'Revisar em Atendimento / Logística',
        }
      : !ambienteEmissaoDefinido
        ? {
            mensagem: MSG_AMBIENTE_NAO_DEFINIDO,
            tabAlvo: 'sefaz',
            ctaLabel: 'Abrir SEFAZ / Emissão',
          }
        : validacaoAgrupada.pendencias.length > 0 || (prontidao.total_pendencias ?? 0) > 0
          ? (() => {
              const primeira = validacaoAgrupada.pendencias[0];
              const tabAlvo = resolverAbaParaPendencia(primeira?.grupo, primeira?.codigo);
              return {
                mensagem:
                  primeira?.mensagem ||
                  `Existem ${prontidao.total_pendencias ?? validacaoAgrupada.pendencias.length} pendência(s) bloqueando a validação da NF-e.`,
                tabAlvo,
                ctaLabel: `Resolver em ${LABELS_ABAS_SAIDA[tabAlvo]}`,
              };
            })()
          : totalAlertasFiscais > 0
            ? {
                mensagem: `${totalAlertasFiscais} item(ns) com divergência fiscal ou sem cobertura de regra vigente.`,
                tabAlvo: 'fiscal',
                ctaLabel: 'Abrir Fiscal & Reforma',
              }
            : null
    : null;

  const estadoEtapas = derivarEstadoEtapasSaida(conf, null, {
    divergenciasFiscais: divergenciasFiscaisCount,
    itensSemCobertura: itensSemCoberturaCount,
    pendenciasSefaz: pendenciasSefazCount,
  });

  const sidebarContent = <SaidaSidebarWidgets nfeId={nfeId} conf={conf} />;

  const activeEtapaStepper = SAIDA_TAB_TO_ETAPA[activeTab];

  const docTabs: Array<{
    id: SaidaDocumentoTabId;
    label: string;
    badge?: number;
    badgeTone?: 'danger' | 'warning' | 'muted';
    doneDot?: boolean;
  }> = [
    { id: 'itens', label: 'Itens', badge: itensNormalizados.length, badgeTone: 'muted' },
    {
      id: 'fiscal',
      label: 'Fiscal & Reforma',
      badge: totalAlertasFiscais > 0 ? totalAlertasFiscais : undefined,
      badgeTone: itensSemCoberturaCount > 0 ? 'danger' : 'warning',
    },
    {
      id: 'sefaz',
      label: 'SEFAZ / Emissão',
      badge: pendenciasSefazCount > 0 ? pendenciasSefazCount : undefined,
      badgeTone: 'danger',
      doneDot: autorizada,
    },
    {
      id: 'financeiro',
      label: 'Financeiro',
      doneDot: financeiroGerado,
    },
    { id: 'atendimento', label: 'Atendimento / Logística' },
    { id: 'historico', label: 'Histórico' },
  ];

  return (
    <FormShell
      titulo={apresentacao?.titulo_exibicao || `NF-e Saída #${String(nfe.numero || nfeId)}`}
      subtitulo={
        nfe.cliente_nome
          ? `${String(nfe.cliente_nome)} · ${isAmbienteProducaoNfe ? 'Produção' : 'Homologação'}`
          : undefined
      }
      onVoltar={onClose}
      mostrarRail={false}
    >
      <div
        className="h-[calc(100vh-10.5rem)] min-h-[580px] flex flex-col rounded-lg border border-border bg-background overflow-hidden"
        data-testid="nfe-saida-cockpit-layout"
      >
        {/* ZONA 1 — HEADER EXECUTIVO EM DUAS FAIXAS VERTICAIS (shrink-0, fixo no topo) */}
        <header
          data-testid="nfe-saida-cockpit-header"
          className="shrink-0 z-30 bg-card border-b border-border shadow-sm flex flex-col"
        >
          {/* Faixa 1: Stepper sozinho, full-width, sem KPIs ao lado */}
          <div
            data-testid="nfe-saida-header-faixa-stepper"
            className="min-h-[48px] w-full px-5 py-2.5 border-b border-border/60 flex items-center gap-3"
          >
            <button
              type="button"
              data-testid="btn-abrir-sidebar-mobile"
              aria-label="Abrir painel contextual"
              className="md:hidden erp-btn-outline erp-btn-sm p-2 shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              onClick={() => setSidebarMobileOpen(true)}
            >
              <Menu className="h-4 w-4" aria-hidden="true" />
            </button>
            <div className="flex-1 min-w-0">
              <SaidaStepper
                estadoEtapas={estadoEtapas}
                activeEtapa={activeEtapaStepper}
                onSelectEtapa={handleSelectEtapa}
              />
            </div>
          </div>

          {/* Faixa 2: KPIs em grid responsivo */}
          <div
            data-testid="nfe-saida-header-faixa-kpis"
            className="min-h-[64px] w-full px-5 py-2.5 flex items-center"
          >
            <SaidaExecutiveKpis
              estadoEtapas={estadoEtapas}
              valorTotalNf={(nfe.valor_total as number | string) ?? 0}
              totalItens={itensNormalizados.length}
            />
          </div>
        </header>

        {/* ZONAS 2 e 3 — CORPO COM SCROLL INDEPENDENTE POR ZONA */}
        <div
          data-testid="nfe-saida-cockpit-body"
          className="flex flex-1 min-h-0 overflow-hidden"
        >
          {/* ZONA 2 — SIDEBAR CONTEXTUAL (scroll próprio) */}
          <aside
            data-testid="nfe-saida-cockpit-sidebar"
            className="hidden md:block md:w-[272px] lg:w-[304px] xl:w-[324px] shrink-0 overflow-y-auto min-h-0 border-r border-border bg-muted/20 p-3.5"
          >
            {sidebarContent}
          </aside>

          {/* ZONA 2 — DRAWER MOBILE (<md) com handle visual */}
          <Sheet open={sidebarMobileOpen} onOpenChange={setSidebarMobileOpen}>
            <SheetContent
              side="left"
              className="w-[300px] sm:w-[320px] p-3 overflow-y-auto"
            >
              <div
                aria-hidden="true"
                className="mx-auto mb-3 h-1.5 w-10 rounded-full bg-muted-foreground/30"
              />
              <SheetHeader className="pb-2.5 border-b border-border mb-4">
                <SheetTitle className="text-sm font-semibold uppercase tracking-tight">
                  Contexto da NF-e
                </SheetTitle>
              </SheetHeader>
              {sidebarContent}
            </SheetContent>
          </Sheet>

          {/* ZONA 3 — COLUNA MAIN (abas fixas + conteúdo rolável próprio + rodapé fixo) */}
          <div
            data-testid="nfe-saida-cockpit-main-col"
            className="flex-1 min-w-0 min-h-0 flex flex-col overflow-hidden"
          >
            {/* BARRA DE ABAS DE DOCUMENTO — linha fixa, SEM overflow-y (zero setinhas ▲▼) */}
            <div
              data-testid="saida-doc-tabs"
              className="shrink-0 bg-card border-b border-border px-5 overflow-hidden"
            >
              {/* Mobile (<md): dropdown seletor de aba */}
              <div className="md:hidden py-2.5 flex items-center gap-2">
                <label className="sr-only" htmlFor="saida-doc-tabs-mobile-select">
                  Selecionar aba do documento
                </label>
                <span className="text-xs font-medium text-muted-foreground shrink-0">Seção:</span>
                <select
                  id="saida-doc-tabs-mobile-select"
                  data-testid="saida-doc-tabs-mobile-select"
                  value={activeTab}
                  onChange={(e) => setActiveTab(e.target.value as SaidaDocumentoTabId)}
                  className="erp-select h-8 text-xs font-semibold flex-1"
                >
                  {docTabs.map((tab) => (
                    <option key={tab.id} value={tab.id}>
                      {tab.label}
                      {tab.badge !== undefined && tab.badge > 0 ? ` (${tab.badge})` : ''}
                    </option>
                  ))}
                </select>
              </div>

              {/* Tablet/Desktop (>=md): abas horizontais fixas sem overflow-y nem margem negativa */}
              <div
                role="tablist"
                aria-label="Seções da NF-e de saída"
                data-testid="saida-doc-tablist"
                className="hidden md:flex flex-wrap items-center gap-x-6 gap-y-1"
              >
                {docTabs.map((tab) => {
                  const ativa = activeTab === tab.id;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      role="tab"
                      aria-selected={ativa}
                      aria-controls={`saida-tabpanel-${tab.id}`}
                      id={`saida-doc-tab-${tab.id}`}
                      data-testid={`saida-doc-tab-${tab.id}`}
                      onClick={() => setActiveTab(tab.id)}
                      className={cn(
                        'relative py-3 text-sm font-medium transition-colors duration-150 border-b-2 inline-flex items-center gap-1.5 whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                        ativa
                          ? 'border-primary text-primary font-semibold'
                          : 'border-transparent text-muted-foreground hover:text-foreground hover:border-border',
                      )}
                    >
                      <span>{tab.label}</span>
                      {tab.badge !== undefined && tab.badge > 0 ? (
                        <span
                          className={cn(
                            'inline-flex items-center justify-center min-w-[18px] h-4 rounded-full px-1.5 text-[10px] font-bold tabular-nums',
                            tab.badgeTone === 'danger'
                              ? 'bg-red-600 text-white'
                              : tab.badgeTone === 'warning'
                                ? 'bg-amber-500 text-amber-950'
                                : 'bg-muted text-muted-foreground',
                          )}
                        >
                          {tab.badge}
                        </span>
                      ) : null}
                      {tab.doneDot ? (
                        <span
                          className="inline-block h-1.5 w-1.5 rounded-full bg-emerald-500"
                          aria-hidden="true"
                        />
                      ) : null}
                    </button>
                  );
                })}
              </div>
            </div>

            <main
              data-testid="nfe-saida-cockpit-main"
              className="flex-1 min-w-0 min-h-0 flex flex-col overflow-hidden"
            >
              {/* Banner condicional: só aparece quando houver pendência que bloqueie validar/emitir */}
              {pendenciaBanner ? (
                <div className="shrink-0 px-4 pt-3">
                  <div
                    role="alert"
                    data-testid="saida-banner-pendencia-condicional"
                    className="rounded-md border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-900 dark:text-amber-100 flex flex-wrap items-center justify-between gap-2"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-amber-400 shrink-0" aria-hidden="true" />
                      <span className="leading-snug">{pendenciaBanner.mensagem}</span>
                    </div>
                    {activeTab !== pendenciaBanner.tabAlvo ? (
                      <button
                        type="button"
                        data-testid="saida-banner-pendencia-cta"
                        onClick={() => setActiveTab(pendenciaBanner.tabAlvo)}
                        className="text-xs font-semibold text-amber-900 dark:text-amber-200 underline underline-offset-2 hover:opacity-80 shrink-0"
                      >
                        {pendenciaBanner.ctaLabel} →
                      </button>
                    ) : null}
                  </div>
                </div>
              ) : exibirMensagemPronta ? (
                <div className="shrink-0 px-4 pt-3">
                  <div
                    data-testid="saida-banner-pronta"
                    className="rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-800 dark:text-emerald-200"
                  >
                    {mensagemProntaParaEmissao(ambienteEmissaoNfe)}
                  </div>
                </div>
              ) : null}

              {/* ABA 1: ITENS (toolbar fixa shrink-0 + lista rolável própria flex-1 overflow-y-auto min-h-0) */}
              {activeTab === 'itens' ? (
                <section
                  id="saida-tabpanel-itens"
                  role="tabpanel"
                  aria-labelledby="saida-doc-tab-itens"
                  data-testid="saida-tabpanel-itens"
                  className="flex-1 min-h-0 flex flex-col overflow-hidden px-4 pt-4"
                >
                  <div
                    data-testid="saida-items-toolbar"
                    className="shrink-0 mb-3 flex flex-col sm:flex-row sm:flex-wrap sm:items-center justify-between gap-2.5 rounded-lg border border-border bg-card p-3 shadow-xs"
                  >
                    <div className="flex flex-wrap items-center gap-1.5">
                      {(
                        [
                          { id: 'todos', label: 'Todos' },
                          { id: 'divergencia', label: 'Com Divergência Fiscal' },
                          { id: 'reforma', label: 'Pendentes Reforma' },
                          { id: 'travados', label: 'Itens Comerciais Travados' },
                        ] as Array<{ id: FiltroItensSaida; label: string }>
                      ).map((f) => (
                        <button
                          key={f.id}
                          type="button"
                          data-testid={`saida-filtro-${f.id}`}
                          onClick={() => setFiltroItens(f.id)}
                          className={cn(
                            'rounded-full px-3 py-1 text-xs font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                            filtroItens === f.id
                              ? 'bg-primary text-primary-foreground shadow-xs'
                              : 'bg-muted text-muted-foreground hover:bg-muted/80 hover:text-foreground',
                          )}
                        >
                          {f.label}
                        </button>
                      ))}
                    </div>

                    <div className="flex flex-wrap items-center gap-3 w-full sm:w-auto sm:ml-auto">
                      <div className="relative flex-1 sm:flex-initial">
                        <Search
                          className="h-4 w-4 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
                          aria-hidden="true"
                        />
                        <input
                          type="search"
                          value={buscaItem}
                          onChange={(e) => setBuscaItem(e.target.value)}
                          placeholder="SKU, descrição, NCM, CFOP..."
                          data-testid="saida-busca-itens"
                          className="erp-input h-8 pl-9 pr-3 text-xs w-full sm:w-56"
                        />
                      </div>

                      <div className="inline-flex items-center gap-2 shrink-0">
                        <Switch
                          id="saida-toggle-modo-tecnico"
                          checked={modoTecnico}
                          data-testid="saida-toggle-modo-tecnico"
                          onCheckedChange={setModoTecnico}
                        />
                        <label
                          htmlFor="saida-toggle-modo-tecnico"
                          className="text-xs font-medium text-muted-foreground cursor-pointer select-none"
                        >
                          Modo técnico
                        </label>
                      </div>

                      <span
                        data-testid="saida-contador-itens"
                        className="text-xs font-mono tabular-nums text-muted-foreground text-right ml-auto"
                      >
                        {itensFiltrados.length} de {itensNormalizados.length} itens
                      </span>
                    </div>
                  </div>

                  {/* Acesso rápido: Pedido de Compra do Cliente (xPed) */}
                  <div
                    data-testid="saida-barra-pedido-cliente"
                    className="shrink-0 mb-3 rounded-lg border border-border bg-card px-3 py-2 shadow-xs"
                  >
                    <div className="flex flex-col md:flex-row md:items-center gap-2 md:gap-3 text-xs">
                      <div className="flex items-center gap-2 min-w-0 md:flex-1">
                        <FileText className="h-3.5 w-3.5 text-primary shrink-0" aria-hidden="true" />
                        <label
                          htmlFor="saida-pedido-cliente-rapido"
                          className="text-[11px] font-semibold text-foreground whitespace-nowrap shrink-0"
                        >
                          Pedido de Compra do Cliente (xPed)
                        </label>
                        <input
                          id="saida-pedido-cliente-rapido"
                          data-testid="saida-input-pedido-cliente-rapido"
                          className="erp-input h-8 text-xs flex-1 min-w-[160px] max-w-xs font-mono"
                          readOnly={!complementosEditaveis}
                          value={pedidoClienteNumero}
                          placeholder="Ex.: OC-12345 (herdado pelos itens)"
                          onChange={(e) => patchNfe('pedido_cliente_numero', e.target.value)}
                        />
                        <span className="text-[10px] font-mono text-muted-foreground tabular-nums shrink-0">
                          {pedidoClienteNumero.trim().length}/15
                        </span>
                      </div>
                      <div className="flex items-center justify-between md:justify-end gap-3 text-[11px] text-muted-foreground">
                        <span className="truncate">
                          Propaga para &lt;xPed&gt;, &lt;infAdProd&gt; e &lt;infCpl&gt; (DANFE/XML)
                        </span>
                        <button
                          type="button"
                          data-testid="saida-btn-ir-pedido-cliente-atendimento"
                          onClick={() => setActiveTab('atendimento')}
                          className="text-primary hover:underline font-medium whitespace-nowrap shrink-0"
                        >
                          Observação →
                        </button>
                      </div>
                    </div>
                    {pedidoClienteExcedeXped ? (
                      <p
                        role="alert"
                        data-testid="saida-aviso-xped-limite"
                        className="mt-1.5 flex items-center gap-1.5 text-[11px] text-amber-700 dark:text-amber-300"
                      >
                        <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <span>
                          A tag &lt;xPed&gt; do XML NF-e 4.00 aceita no máximo 15 caracteres (o valor digitado será preservado na NF-e, mas &lt;xPed&gt; no XML usará os 15 primeiros caracteres).
                        </span>
                      </p>
                    ) : null}
                  </div>

                  {/* Área rolável da lista de itens (scroll próprio só quando estourar) */}
                  <div
                    data-testid="saida-items-scroll-area"
                    data-cockpit-scroll="true"
                    className="flex-1 min-h-0 overflow-y-auto pb-4"
                  >
                    {itensFiltrados.length === 0 ? (
                      <div className="rounded-lg border border-dashed border-border bg-card p-6 text-center text-xs text-muted-foreground">
                        Nenhum item corresponde aos filtros selecionados.
                      </div>
                    ) : (
                      <div className="rounded-lg border border-border bg-card">
                        <div
                          aria-hidden="true"
                          className="hidden md:flex items-center gap-3 sticky top-0 z-10 bg-card border-b border-border pl-8 pr-4 py-2 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground rounded-t-lg"
                        >
                          <span className="min-w-0 flex-1 pl-6">Produto</span>
                          <span className="w-[240px] lg:w-[270px] text-right shrink-0">Tributação</span>
                          <div className="flex items-center gap-3 text-right shrink-0">
                            <span className="w-20">Qtd × Unid</span>
                            <span className="w-24">Vlr Unit</span>
                            <span className="w-24">Vlr Total</span>
                          </div>
                        </div>

                        <VirtualConferenciaItemList
                          items={itensFiltrados}
                          pinnedItemIds={expandedItems}
                          containerClassName="w-full"
                          renderItem={(it) => (
                            <SaidaItemCompacto
                              key={it.item_id}
                              item={it}
                              cenarioItem={cenarioPorItem.get(it.item_id)}
                              expanded={expandedItems.includes(it.item_id)}
                              origemComercialTravada={Boolean(permissoes.origem_comercial_travada)}
                              zebraIndex={itensFiltrados.indexOf(it)}
                              onToggleExpand={() => toggleItemExpand(it.item_id)}
                            >
                              <SaidaItemDetalhesTabs
                                item={it}
                                cenarioItem={cenarioPorItem.get(it.item_id)}
                                modoTecnico={modoTecnico}
                                origemComercialTravada={Boolean(permissoes.origem_comercial_travada)}
                                complementosEditaveis={complementosEditaveis}
                                podeAtualizarImpostos={podeAtualizarImpostos}
                                autorizada={autorizada}
                                pedidoClienteCabecalho={pedidoClienteNumero}
                                onPatchComplemento={patchItemComplementar}
                                onAplicarRegraVigente={() => setAtualizarImpostosOpen(true)}
                              />
                            </SaidaItemCompacto>
                          )}
                        />
                      </div>
                    )}
                  </div>
                </section>
              ) : (
                <div
                  data-testid="saida-tab-scroll-area"
                  data-cockpit-scroll="true"
                  className="flex-1 min-h-0 overflow-y-auto p-5 lg:p-6 pb-8 space-y-5"
                >

              {/* ABA 2: FISCAL & REFORMA */}
              {activeTab === 'fiscal' ? (
                <section
                  id="saida-tabpanel-fiscal"
                  role="tabpanel"
                  aria-labelledby="saida-doc-tab-fiscal"
                  data-testid="saida-tabpanel-fiscal"
                  className="space-y-4"
                >
                  <div className="rounded-lg border border-border bg-card p-4 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex items-center gap-2">
                        <Calculator className="h-5 w-5 text-primary shrink-0" aria-hidden="true" />
                        <div>
                          <h3 className="text-sm font-semibold text-foreground">
                            Resumo Fiscal & Reforma Tributária (IBS/CBS/IS)
                          </h3>
                          <p className="text-xs text-muted-foreground">
                            Totais tributários da NF-e e conferência contra a RegraFiscalSaida vigente.
                          </p>
                        </div>
                      </div>
                    </div>

                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                      <div className="rounded-lg border border-border/70 bg-muted/40 p-3">
                        <span className="text-[11px] uppercase tracking-wide text-muted-foreground block">
                          ICMS
                        </span>
                        <span className="text-lg font-mono font-bold tabular-nums text-foreground">
                          {formatMoneyBRL(totaisFiscais.valor_icms || 0)}
                        </span>
                      </div>
                      <div className="rounded-lg border border-border/70 bg-muted/40 p-3">
                        <span className="text-[11px] uppercase tracking-wide text-muted-foreground block">
                          IPI
                        </span>
                        <span className="text-lg font-mono font-bold tabular-nums text-foreground">
                          {formatMoneyBRL(totaisFiscais.valor_ipi || 0)}
                        </span>
                      </div>
                      <div className="rounded-lg border border-border/70 bg-muted/40 p-3">
                        <span className="text-[11px] uppercase tracking-wide text-muted-foreground block">
                          PIS / COFINS
                        </span>
                        <span className="text-lg font-mono font-bold tabular-nums text-foreground">
                          {formatMoneyBRL(
                            Number(totaisFiscais.valor_pis || 0) + Number(totaisFiscais.valor_cofins || 0),
                          )}
                        </span>
                      </div>
                      <div className="rounded-lg border border-border/70 bg-muted/40 p-3">
                        <span className="text-[11px] uppercase tracking-wide text-muted-foreground block">
                          Total IBS / CBS
                        </span>
                        <span className="text-lg font-mono font-bold tabular-nums text-foreground">
                          {formatMoneyBRL(conf.reforma_tributaria?.totais?.total_ibs_cbs || 0)}
                        </span>
                      </div>
                    </div>

                    {/* Detalhamento Reforma + DIFAL */}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                      <div className="rounded-md border border-border/70 bg-muted/20 p-3 space-y-1.5">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-foreground">Reforma Tributária</span>
                          <span className="rounded-full bg-muted px-2 py-0.5 text-[11px] font-medium">
                            {reformaBadge.label}
                          </span>
                        </div>
                        <dl className="grid grid-cols-3 gap-2 pt-1 font-mono tabular-nums">
                          <div>
                            <dt className="text-[10px] text-muted-foreground font-sans">CBS</dt>
                            <dd className="font-semibold">
                              {formatMoneyBRL(conf.reforma_tributaria?.totais?.valor_cbs || 0)}
                            </dd>
                          </div>
                          <div>
                            <dt className="text-[10px] text-muted-foreground font-sans">IBS UF</dt>
                            <dd className="font-semibold">
                              {formatMoneyBRL(conf.reforma_tributaria?.totais?.valor_ibs_estadual || 0)}
                            </dd>
                          </div>
                          <div>
                            <dt className="text-[10px] text-muted-foreground font-sans">IBS Mun</dt>
                            <dd className="font-semibold">
                              {formatMoneyBRL(conf.reforma_tributaria?.totais?.valor_ibs_municipal || 0)}
                            </dd>
                          </div>
                        </dl>
                      </div>

                      <div className="rounded-md border border-border/70 bg-muted/20 p-3 space-y-1.5">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-foreground">Rota & DIFAL</span>
                          <span className="font-mono font-bold inline-flex items-center gap-1">
                            {difal?.uf_origem || '—'}
                            <ArrowRight className="h-3 w-3 text-muted-foreground" aria-hidden="true" />
                            {difal?.uf_destinatario || '—'}
                          </span>
                        </div>
                        <p className="text-muted-foreground">
                          {difal?.aplicavel
                            ? 'Operação interestadual com DIFAL aplicável.'
                            : 'Operação interna ou sem DIFAL aplicável.'}
                        </p>
                      </div>
                    </div>
                  </div>

                  {/* Divergências vs RegraFiscalSaida */}
                  <div className="rounded-lg border border-border bg-card p-4 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                        Aderência à RegraFiscalSaida Vigente
                      </h4>
                      <span className="text-xs font-mono tabular-nums text-muted-foreground">
                        {itensProblematicosFiscais.length} divergência(s)
                      </span>
                    </div>

                    {itensProblematicosFiscais.length > 0 ? (
                      <div className="divide-y divide-border rounded-md border border-amber-300/70 bg-amber-50/40 dark:border-amber-800/70 dark:bg-amber-950/20">
                        {itensProblematicosFiscais.map((it) => (
                          <div
                            key={it.item_id}
                            className="p-3 flex flex-wrap items-center justify-between gap-2 text-xs"
                          >
                            <div className="min-w-0 space-y-0.5">
                              <p className="font-semibold text-foreground">
                                Item #{it.item_id} — {it.descricao || it.ncm || 'Produto'}
                              </p>
                              <p className="text-muted-foreground">
                                {it.divergente
                                  ? `CFOP atual ${it.cfop_atual || '—'} → vigente ${it.cfop_vigente || '—'}${it.cst_vigente ? ` · CST ${it.cst_vigente}` : ''}`
                                  : 'Sem cobertura de RegraFiscalSaida vigente'}
                                {it.regra_nome ? ` · Regra: ${it.regra_nome}` : ''}
                              </p>
                            </div>
                            <button
                              type="button"
                              className="erp-btn-outline erp-btn-sm text-xs shrink-0"
                              onClick={() => handleIrParaItem(it.item_id)}
                            >
                              Abrir na aba Itens
                            </button>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="rounded-md border border-emerald-300/70 bg-emerald-50/60 dark:border-emerald-800 dark:bg-emerald-950/30 p-3 flex items-center gap-2 text-xs text-emerald-800 dark:text-emerald-200">
                        <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                        Todos os itens estão alinhados à RegraFiscalSaida vigente.
                      </div>
                    )}
                  </div>
                </section>
              ) : null}

              {/* ABA 3: SEFAZ / EMISSÃO (sem duplicação de ambiente, status macro ou ações primárias) */}
              {activeTab === 'sefaz' ? (
                <section
                  id="saida-tabpanel-sefaz"
                  role="tabpanel"
                  aria-labelledby="saida-doc-tab-sefaz"
                  data-testid="saida-tabpanel-sefaz"
                  className="space-y-4"
                >
                  <div className="rounded-lg border border-border bg-card p-4 space-y-4">
                    <div className="flex items-center gap-2">
                      <Send className="h-5 w-5 text-primary shrink-0" aria-hidden="true" />
                      <h3 className="text-sm font-semibold text-foreground">
                        SEFAZ / Emissão
                      </h3>
                    </div>

                    {/* Timeline horizontal compacta — único indicador de progresso fino da fase */}
                    <ol
                      aria-label="Linha do tempo SEFAZ"
                      data-testid="sefaz-timeline"
                      className="flex flex-wrap items-center gap-2 rounded-md bg-muted/30 border border-border/60 px-3 py-2"
                    >
                      {SEFAZ_TIMELINE_STEPS.map((step, idx) => {
                        const done = idx < timelineSefazIdx || (autorizada && idx === 5);
                        const current = !autorizada && idx === timelineSefazIdx;
                        return (
                          <li key={step.id} className="inline-flex items-center gap-1.5 text-[11px]">
                            {done ? (
                              <span className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-emerald-600 text-white shrink-0">
                                <Check className="h-2.5 w-2.5" aria-hidden="true" />
                              </span>
                            ) : current ? (
                              <span
                                className={cn(
                                  'inline-flex h-4 w-4 items-center justify-center rounded-full shrink-0',
                                  rejeitada || cancelada ? 'bg-red-600' : 'bg-primary',
                                )}
                              >
                                <span className="h-1.5 w-1.5 rounded-full bg-white" />
                              </span>
                            ) : (
                              <Circle className="h-4 w-4 text-muted-foreground/40 shrink-0" aria-hidden="true" />
                            )}
                            <span
                              className={
                                current
                                  ? 'font-semibold text-foreground'
                                  : done
                                    ? 'text-emerald-800 dark:text-emerald-300'
                                    : 'text-muted-foreground'
                              }
                            >
                              {step.label}
                            </span>
                            {idx < SEFAZ_TIMELINE_STEPS.length - 1 ? (
                              <span className="text-muted-foreground/40 mx-0.5" aria-hidden="true">
                                ›
                              </span>
                            ) : null}
                          </li>
                        );
                      })}
                    </ol>

                    {/* Ações secundárias da etapa SEFAZ (ação primária Emitir/Baixar DANFE vive no rodapé) */}
                    <div
                      data-testid="sefaz-acoes-concentradas"
                      className="flex flex-wrap items-center gap-2 rounded-md border border-border/70 bg-muted/20 p-3"
                    >
                      <button
                        type="button"
                        data-testid="sefaz-btn-checklist"
                        className="erp-btn-outline erp-btn-sm text-xs"
                        onClick={() => setChecklistOpen(true)}
                      >
                        <ShieldAlert className="h-3.5 w-3.5 mr-1 inline" aria-hidden="true" />
                        Checklist de Homologação
                      </button>

                      {!autorizada && !cancelada && !numeracaoReservada ? (
                        <button
                          type="button"
                          data-testid="sefaz-btn-reservar-numeracao"
                          className="erp-btn-outline erp-btn-sm text-xs"
                          disabled={!prontaParaEmissao || busyGlobal}
                          title={
                            !prontaParaEmissao
                              ? 'Disponível somente quando status_conferencia = PRONTA_PARA_EMISSAO.'
                              : undefined
                          }
                          onClick={() => void handleReservarNumeracao()}
                        >
                          {reservarLoading ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin mr-1 inline" aria-hidden="true" />
                          ) : null}
                          Reservar Numeração
                        </button>
                      ) : null}

                      {!autorizada && !cancelada ? (
                        <>
                          <button
                            type="button"
                            data-testid="sefaz-btn-gerar-xml"
                            className="erp-btn-outline erp-btn-sm text-xs"
                            disabled={busyGlobal}
                            onClick={() => void handleGerarXmlOficial()}
                          >
                            <FileCode className="h-3.5 w-3.5 mr-1 inline" aria-hidden="true" />
                            Gerar XML Oficial
                          </button>

                          <button
                            type="button"
                            data-testid="sefaz-btn-validar-xsd"
                            className="erp-btn-outline erp-btn-sm text-xs"
                            disabled={validarXmlLoading || busyGlobal}
                            onClick={() => void executarValidarXmlLocal()}
                          >
                            {validarXmlLoading ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin mr-1 inline" aria-hidden="true" />
                            ) : null}
                            Validar XML (XSD)
                          </button>

                          <button
                            type="button"
                            data-testid="sefaz-btn-autorizacao-interna"
                            className="erp-btn-ghost erp-btn-sm text-xs"
                            disabled={busyGlobal}
                            onClick={() => setAutorizacaoInternaOpen(true)}
                          >
                            Aplicar Autorização Interna
                          </button>
                        </>
                      ) : null}

                      {autorizada && !cancelada ? (
                        <button
                          type="button"
                          data-testid="sefaz-btn-enviar-email"
                          className="erp-btn-outline erp-btn-sm text-xs"
                          onClick={() => setEnvioEmailOpen(true)}
                        >
                          <Mail className="h-3.5 w-3.5 mr-1 inline" aria-hidden="true" />
                          Enviar E-mail (DANFE + XML)
                        </button>
                      ) : null}
                    </div>

                    <NFeSaidaAcoesOperacionais
                      nfeId={nfeId}
                      autorizadaHomolog={autorizadaHomolog}
                      autorizadaProducao={autorizadaProducao}
                      cancelada={cancelada}
                      statusConferencia={prontidao.status_conferencia}
                      emissaoLoading={emissaoLoading}
                      danfeLoading={danfeLoading}
                      validarXmlLoading={validarXmlLoading}
                      podeTentarEmitirHomolog={podeTentarEmitirHomolog && !autorizadaHomolog}
                      podeEmitirHomolog={podeEmitirHomolog && !autorizadaHomolog && !isAmbienteProducaoNfe}
                      labelEmitir="Emitir Homologação"
                      emissaoSefaz={conf.emissao_sefaz}
                      danfeMeta={danfeMeta}
                      validacaoXsdErros={validacaoXsdErros}
                      modoCockpitSefaz
                      onEmitir={() => setEmitirHomologConfirmOpen(true)}
                      onValidarXmlLocal={() => void executarValidarXmlLocal()}
                      onPreviewError={setPreviewError}
                      onDanfeMeta={setDanfeMeta}
                      onDanfeLoading={setDanfeLoading}
                      onXmlPreview={setXmlPreview}
                      onXmlModalOpen={setXmlModalOpen}
                    >
                      {emissaoMsg ? (
                        <div className="w-full rounded-md border border-border bg-muted/20 p-2.5 text-xs">
                          {emissaoMsg}
                        </div>
                      ) : null}
                      {previewError ? (
                        <div className="w-full rounded-md border border-destructive/40 bg-destructive/10 p-2.5 text-xs text-destructive">
                          {previewError}
                        </div>
                      ) : null}
                    </NFeSaidaAcoesOperacionais>

                    {contextoAcao.exibirPainelEmissaoProducao ? (
                      <NFeSaidaEmissaoProducaoPanel
                        nfeId={nfeId}
                        emissaoProducao={conf.emissao_producao}
                        permissoes={permissoes}
                        statusConferencia={prontidao.status_conferencia}
                        marcadaProntaEm={prontidao.marcada_pronta_em}
                        onAbrirGerarContasReceber={() => setGerarCrOpen(true)}
                        onEmissaoConcluida={async () => {
                          await load();
                          setHistoricoRefreshKey((k) => k + 1);
                          onSaved();
                        }}
                      />
                    ) : null}

                    {acoesFiscaisPosAutorizacao.length ? (
                      <div className="pt-2 border-t border-border/60 space-y-1.5">
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                          Eventos Fiscais SEFAZ
                        </p>
                        <div className="flex flex-wrap gap-2">
                          {acoesFiscaisPosAutorizacao.map((acao) => (
                            <button
                              key={acao.id}
                              type="button"
                              data-testid={`sefaz-acao-${acao.id}`}
                              className={cn(
                                'erp-btn-outline erp-btn-sm text-xs',
                                acao.id === 'cancelamento' && 'text-destructive border-destructive/40',
                              )}
                              disabled={!acao.habilitada}
                              title={acao.title}
                              onClick={() => {
                                if (acao.id === 'consulta_sefaz') setConsultaSefazOpen(true);
                                if (acao.id === 'carta_correcao') setCartaCorrecaoOpen(true);
                                if (acao.id === 'gerar_entrada_devolucao') void executarGerarEntradaDevolucao();
                                if (acao.id === 'cancelamento') setCancelamentoOpen(true);
                                if (acao.id === 'inutilizacao') setInutilizacaoOpen(true);
                              }}
                            >
                              {acao.label}
                            </button>
                          ))}
                        </div>
                      </div>
                    ) : null}

                    <div className="space-y-2">
                      <SeveridadeBloco
                        titulo="Pendências bloqueantes"
                        badgeClass="erp-badge-danger"
                        itens={validacaoAgrupada.pendencias}
                      />
                      <SeveridadeBloco
                        titulo="Alertas"
                        badgeClass="erp-badge-warning"
                        itens={validacaoAgrupada.alertas}
                      />
                    </div>
                  </div>
                </section>
              ) : null}

              {/* ABA 4: FINANCEIRO */}
              {activeTab === 'financeiro' ? (
                <section
                  id="saida-tabpanel-financeiro"
                  role="tabpanel"
                  aria-labelledby="saida-doc-tab-financeiro"
                  data-testid="saida-tabpanel-financeiro"
                  className="rounded-lg border border-border bg-card p-4 space-y-4"
                >
                  {isDevolucao ? (
                    <div className="rounded-md border border-border bg-muted/30 p-4 text-xs text-muted-foreground">
                      NF-e de devolução (finNFe=4) — não gera Contas a Receber.
                    </div>
                  ) : (
                    <NFeFinanceiroPanel
                      nfeId={nfeId}
                      status={statusStr}
                      statusEmissaoSefaz={conf.emissao_sefaz?.status_emissao_sefaz}
                      resumoEmissaoSefaz={conf.emissao_sefaz ?? null}
                      financeiro={conf.financeiro ?? null}
                      numeroNfe={
                        apresentacao?.numero_fiscal ||
                        conf.emissao_sefaz?.numero_nfe ||
                        String(nfe.numero ?? '')
                      }
                      serieNfe={apresentacao?.serie_fiscal || conf.emissao_sefaz?.serie_nfe || ''}
                      clienteNome={String(nfe.cliente_nome ?? '')}
                      valorTotal={nfe.valor_total as number | string | undefined}
                      quantidadeParcelas={
                        typeof nfe.quantidade_parcelas === 'number' ? nfe.quantidade_parcelas : null
                      }
                      modoCockpit
                      onGerar={() => setGerarCrOpen(true)}
                    />
                  )}
                </section>
              ) : null}

              {/* ABA 5: ATENDIMENTO / LOGÍSTICA */}
              {activeTab === 'atendimento' ? (
                <section
                  id="saida-tabpanel-atendimento"
                  role="tabpanel"
                  aria-labelledby="saida-doc-tab-atendimento"
                  data-testid="saida-tabpanel-atendimento"
                  className="space-y-5 max-w-6xl"
                >
                  {/* Indicadores fiscais & confirmação entrega física */}
                  <div className="rounded-lg border border-border bg-card p-5 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-border/60">
                      <div className="flex items-center gap-2">
                        <Package className="h-4 w-4 text-primary shrink-0" aria-hidden="true" />
                        <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                          Indicadores de Operação & Entrega
                        </h3>
                      </div>
                      <span
                        data-testid="atendimento-indicadores-status"
                        className={cn(
                          'rounded-full px-2.5 py-0.5 text-[11px] font-semibold',
                          conf.indicadores_fiscais?.indicadores_fiscais_confirmados
                            ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200'
                            : 'bg-amber-100 text-amber-900 dark:bg-amber-950/60 dark:text-amber-200',
                        )}
                      >
                        {conf.indicadores_fiscais?.indicadores_fiscais_confirmados
                          ? 'Indicadores confirmados'
                          : 'Pendente confirmação'}
                      </span>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                      <label className="block space-y-1.5">
                        <span className="block text-xs font-medium text-muted-foreground">Consumidor final (indFinal)</span>
                        <select
                          className="erp-input w-full h-9 text-xs"
                          disabled={autorizada || !complementosEditaveis}
                          value={String(conf.indicadores_fiscais?.ind_final ?? '1')}
                          onChange={(e) => patchIndicadores('ind_final', e.target.value)}
                        >
                          <option value="1">Sim — consumidor final</option>
                          <option value="0">Não — revenda/industrialização</option>
                        </select>
                      </label>
                      <label className="block space-y-1.5">
                        <span className="block text-xs font-medium text-muted-foreground">Indicador de presença (indPres)</span>
                        <select
                          className="erp-input w-full h-9 text-xs"
                          disabled={autorizada || !complementosEditaveis}
                          value={String(conf.indicadores_fiscais?.ind_pres ?? '1')}
                          onChange={(e) => patchIndicadores('ind_pres', e.target.value)}
                        >
                          {(
                            conf.indicadores_fiscais?.ind_pres_opcoes ?? [
                              { valor: '1', label: 'Operação presencial' },
                              { valor: '2', label: 'Operação não presencial, internet' },
                              { valor: '9', label: 'Operação não presencial, outros' },
                            ]
                          ).map((op) => (
                            <option key={op.valor} value={op.valor}>
                              {op.label}
                            </option>
                          ))}
                        </select>
                      </label>
                    </div>

                    <div className="border-t border-border/60 pt-3.5 flex items-start gap-2.5">
                      <Checkbox
                        id="atendimento-indicadores-confirmacao"
                        data-testid="atendimento-indicadores-confirmacao"
                        checked={Boolean(conf.indicadores_fiscais?.indicadores_fiscais_confirmados)}
                        disabled={autorizada || !complementosEditaveis}
                        onCheckedChange={(checked) => patchIndicadoresConfirmacao(Boolean(checked))}
                        className="mt-0.5"
                      />
                      <label
                        htmlFor="atendimento-indicadores-confirmacao"
                        className="text-xs leading-relaxed text-foreground cursor-pointer select-none"
                      >
                        Confirmo consumidor final (indFinal) e indicador de presença (indPres) para esta NF-e.
                      </label>
                    </div>

                    {difal && difalEntregaDivergente ? (
                      <div className="border-t border-border/60 pt-3.5 space-y-1.5">
                        <div className="flex items-start gap-2.5">
                          <Checkbox
                            id="atendimento-difal-confirmacao"
                            data-testid="atendimento-difal-confirmacao"
                            checked={Boolean(difal.endereco_entrada_fisica_confirmado)}
                            disabled={!complementosEditaveis || !entregaCompleta}
                            onCheckedChange={(checked) => patchDifalConfirmacao(Boolean(checked))}
                            className="mt-0.5"
                          />
                          <label
                            htmlFor="atendimento-difal-confirmacao"
                            className="text-xs leading-relaxed text-foreground cursor-pointer select-none"
                          >
                            Confirmo entrada física no endereço de Entrega (UF {difal.uf_entrega}).
                          </label>
                        </div>
                        {!entregaCompleta ? (
                          <p className="text-[11px] text-amber-700 dark:text-amber-300">
                            Preencha logradouro, município e UF de entrega para habilitar.
                          </p>
                        ) : null}
                      </div>
                    ) : null}
                  </div>

                  {/* Pedido de Compra do Cliente (xPed / OC) */}
                  <div
                    data-testid="saida-card-pedido-cliente"
                    className="rounded-lg border border-border bg-card p-5 space-y-4 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-border/60">
                      <div className="flex items-center gap-2">
                        <FileText className="h-4 w-4 text-primary shrink-0" aria-hidden="true" />
                        <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                          Pedido de Compra do Cliente (OC / xPed)
                        </h3>
                      </div>
                      <span className="text-[11px] text-muted-foreground">
                        Enviado no XML (&lt;xPed&gt;, &lt;infAdProd&gt;, &lt;infCpl&gt;) e DANFE
                      </span>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <label className="block space-y-1.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-xs font-medium text-muted-foreground">
                            Pedido de Compra do Cliente (xPed)
                          </span>
                          <span className="text-[11px] font-mono text-muted-foreground tabular-nums">
                            {pedidoClienteNumero.trim().length}/15 (XML xPed)
                          </span>
                        </div>
                        <input
                          data-testid="saida-input-pedido-cliente-numero"
                          className="erp-input h-9 text-xs w-full font-mono"
                          readOnly={!complementosEditaveis}
                          value={pedidoClienteNumero}
                          placeholder="Ex.: OC-12345 (aplicado aos itens sem override)"
                          onChange={(e) => patchNfe('pedido_cliente_numero', e.target.value)}
                        />
                        {pedidoClienteExcedeXped ? (
                          <p
                            role="alert"
                            data-testid="saida-aviso-xped-limite-atendimento"
                            className="flex items-start gap-1.5 text-[11px] leading-relaxed text-amber-700 dark:text-amber-300 pt-0.5"
                          >
                            <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" aria-hidden="true" />
                            <span>
                              O valor excede 15 caracteres: será salvo integralmente na NF-e, mas a tag &lt;xPed&gt; do XML NF-e 4.00 utiliza até 15 caracteres.
                            </span>
                          </p>
                        ) : null}
                      </label>
                      <label className="block space-y-1.5">
                        <span className="block text-xs font-medium text-muted-foreground">
                          Observação do Pedido do Cliente
                        </span>
                        <input
                          data-testid="saida-input-pedido-cliente-observacao"
                          className="erp-input h-9 text-xs w-full"
                          readOnly={!complementosEditaveis}
                          value={pedidoClienteObservacao}
                          placeholder="Observação ou referência complementar da OC do cliente"
                          onChange={(e) => patchNfe('pedido_cliente_observacao', e.target.value)}
                        />
                      </label>
                    </div>
                  </div>

                  {/* Transporte, Volumes & Observações */}
                  <div className="rounded-lg border border-border bg-card p-5 space-y-4 text-xs">
                    <div className="flex flex-wrap items-center gap-2 pb-2.5 border-b border-border/60">
                      <Truck className="h-4 w-4 text-primary shrink-0" aria-hidden="true" />
                      <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                        Transporte, Volumes & Observações
                      </h3>
                    </div>

                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                      <TransportadoraNFeField
                        valueId={(transporte.transportadora_id as number | null) ?? null}
                        selected={selectedTransportadora}
                        disabled={!complementosEditaveis}
                        onSelect={(t) => {
                          setSelectedTransportadora(t);
                          patchField('transporte', 'transportadora_id', t.id);
                        }}
                        onClear={() => {
                          setSelectedTransportadora(null);
                          patchField('transporte', 'transportadora_id', null);
                        }}
                      />
                      <label className="block space-y-1.5">
                        <span className="erp-label block">Modalidade do frete</span>
                        <select
                          className="erp-input w-full h-9 text-xs"
                          disabled={!complementosEditaveis}
                          value={modalidadeFrete}
                          onChange={(e) => handleModalidadeFreteChange(e.target.value)}
                        >
                          {MODALIDADE_FRETE_OPCOES.map((o) => (
                            <option key={o.value} value={o.value}>
                              {o.label}
                            </option>
                          ))}
                        </select>
                      </label>
                    </div>
                    {alertasTransp.length ? (
                      <ul className="rounded-md border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-800 dark:text-amber-200 list-disc pl-7 space-y-1">
                        {alertasTransp.map((a) => (
                          <li key={a}>{a}</li>
                        ))}
                      </ul>
                    ) : null}
                    <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3.5">
                      <label className="block space-y-1.5">
                        <span className="block text-xs font-medium text-muted-foreground">Qtd. volumes</span>
                        <input
                          type="number"
                          className="erp-input h-9 text-xs w-full"
                          readOnly={!complementosEditaveis}
                          value={Number(transporte.quantidade_volumes) || 0}
                          onChange={(e) => patchField('transporte', 'quantidade_volumes', +e.target.value)}
                        />
                      </label>
                      <label className="block space-y-1.5">
                        <span className="block text-xs font-medium text-muted-foreground">Peso bruto (kg)</span>
                        <input
                          type="number"
                          step="0.001"
                          className="erp-input h-9 text-xs w-full"
                          readOnly={!complementosEditaveis}
                          value={Number(transporte.peso_bruto) || 0}
                          onChange={(e) => patchField('transporte', 'peso_bruto', +e.target.value)}
                        />
                      </label>
                      <label className="block space-y-1.5">
                        <span className="block text-xs font-medium text-muted-foreground">Peso líquido (kg)</span>
                        <input
                          type="number"
                          step="0.001"
                          className="erp-input h-9 text-xs w-full"
                          readOnly={!complementosEditaveis}
                          value={Number(transporte.peso_liquido) || 0}
                          onChange={(e) => patchField('transporte', 'peso_liquido', +e.target.value)}
                        />
                      </label>
                      <label className="block space-y-1.5">
                        <span className="block text-xs font-medium text-muted-foreground">Placa</span>
                        <input
                          className="erp-input h-9 text-xs w-full"
                          readOnly={!complementosEditaveis}
                          value={String(transporte.placa_veiculo ?? '')}
                          onChange={(e) => patchField('transporte', 'placa_veiculo', e.target.value)}
                        />
                      </label>
                    </div>
                    <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-stretch">
                      <label className="block space-y-1.5 xl:col-span-4">
                        <span className="block text-xs font-medium text-muted-foreground">Numeração de volumes (nVol)</span>
                        <input
                          aria-label="Numeração de volumes (nVol)"
                          className="erp-input h-9 text-xs w-full font-mono"
                          readOnly={!complementosEditaveis || modalidadeFrete === '9'}
                          placeholder={modalidadeFrete === '9' ? 'Indisponível na modalidade 9' : 'Ex.: EXP-20261207-0001'}
                          value={String(transporte.numeracao_volumes ?? '')}
                          onChange={(e) => patchField('transporte', 'numeracao_volumes', e.target.value)}
                        />
                      </label>
                      <div
                        className="xl:col-span-8 rounded-md border border-border bg-muted/15 px-4 py-3 flex flex-col justify-between gap-2.5"
                        data-testid="nfe-saida-expedicao-box"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2.5">
                          <span className="text-xs font-semibold text-foreground">
                            Expedição vinculada (código EXP-... / logística)
                          </span>
                          {!cancelada && !autorizadaHomolog && !(ambienteEmissaoNfe === 'homologacao') ? (
                            <div className="flex flex-wrap items-center gap-2">
                              {expedicoesVinculadas.length > 0 ? (
                                expedicoesVinculadas.map((exp) => (
                                  <button
                                    key={exp.id}
                                    type="button"
                                    className="erp-btn-outline erp-btn-sm text-xs"
                                    onClick={() =>
                                      navigate(
                                        `/expedicao/${exp.id}?return_to=${encodeURIComponent(`/nfe-saida/${nfeId}/conferencia`)}`,
                                      )
                                    }
                                  >
                                    Abrir {exp.codigo} ({exp.status_label})
                                  </button>
                                ))
                              ) : null}
                              <button
                                type="button"
                                className="erp-btn-primary erp-btn-sm text-xs"
                                onClick={() =>
                                  navigate(
                                    `/expedicao/nova?nfe_saida_id=${nfeId}&return_to=${encodeURIComponent(`/nfe-saida/${nfeId}/conferencia`)}`,
                                  )
                                }
                              >
                                {autorizadaProducao
                                  ? 'Nova expedição pós-autorização'
                                  : expedicoesVinculadas.length > 0
                                    ? 'Nova expedição'
                                    : 'Gerar expedição (obter EXP-...)'}
                              </button>
                            </div>
                          ) : (
                            <span className="text-xs text-muted-foreground">
                              {cancelada
                                ? 'NF-e cancelada não gera expedição.'
                                : 'NF-e em homologação não gera expedição operacional.'}
                            </span>
                          )}
                        </div>
                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs leading-relaxed text-muted-foreground">
                          {expedicoesLoading ? (
                            <span>Verificando expedições vinculadas...</span>
                          ) : modalidadeFrete === '9' ? (
                            <span>Modalidade 9 (sem ocorrência de transporte) não utiliza numeração de volumes.</span>
                          ) : complementosEditaveis &&
                            !autorizada &&
                            !cancelada &&
                            expedicoesVinculadas.length > 0 &&
                            String(transporte.numeracao_volumes ?? '').trim() !== expedicoesVinculadas[0].codigo ? (
                            <>
                              <span>
                                Aplique o código da expedição na numeração de volumes antes de transmitir à SEFAZ.
                              </span>
                              <button
                                type="button"
                                className="font-semibold text-primary hover:underline shrink-0"
                                onClick={() =>
                                  patchField('transporte', 'numeracao_volumes', expedicoesVinculadas[0].codigo)
                                }
                              >
                                Aplicar {expedicoesVinculadas[0].codigo} em nVol
                              </button>
                            </>
                          ) : autorizadaProducao ? (
                            <span>
                              NF-e autorizada é imutável; o vínculo na expedição exibe número, chave, nVol e xPed somente leitura.
                            </span>
                          ) : (
                            <span>
                              Gere a expedição no rascunho para preencher nVol com o código EXP-... respeitando a modalidade de frete.
                            </span>
                          )}
                        </div>
                      </div>
                    </div>
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-1">
                      <label className="block space-y-1.5">
                        <span className="block text-xs font-medium text-muted-foreground">Informações adicionais (DANFE/XML)</span>
                        <textarea
                          className={cn('erp-input w-full min-h-[84px] text-xs leading-relaxed')}
                          readOnly={!complementosEditaveis}
                          value={conf.observacoes.informacoes_adicionais || ''}
                          onChange={(e) => patchField('observacoes', 'informacoes_adicionais', e.target.value)}
                        />
                      </label>
                      <label className="block space-y-1.5">
                        <span className="block text-xs font-medium text-muted-foreground">Observações internas (somente ERP)</span>
                        <textarea
                          className={cn('erp-input w-full min-h-[84px] text-xs leading-relaxed')}
                          readOnly={!complementosEditaveis}
                          value={conf.observacoes.observacoes_internas || ''}
                          onChange={(e) => patchField('observacoes', 'observacoes_internas', e.target.value)}
                        />
                      </label>
                    </div>
                  </div>

                  {/* Atendimento Operacional (retirada/entrega/entrada conciliada) */}
                  <div className="rounded-lg border border-border bg-card p-5 space-y-4">
                    <AtendimentoOperacionalResumo resumo={resumoOperacional} />
                    <AlocacaoAtendimentoGerenciarSection
                      nfeSaidaId={nfeId}
                      resumoInicial={resumoOperacional}
                      compacto
                      nfeItens={itensNormalizados.map((it) => ({
                        item_nf_saida_id: it.item_id,
                        produto_id: Number(it.produto_id ?? 0),
                        label: String(it.descricao ?? 'Item'),
                        quantidade: String(it.quantidade ?? '1'),
                      }))}
                    />
                  </div>
                </section>
              ) : null}

              {/* ABA 6: HISTÓRICO */}
              {activeTab === 'historico' ? (
                <section
                  id="saida-tabpanel-historico"
                  role="tabpanel"
                  aria-labelledby="saida-doc-tab-historico"
                  data-testid="saida-tabpanel-historico"
                  className="rounded-lg border border-border bg-card p-4 space-y-3"
                >
                  <div className="flex items-center gap-2">
                    <History className="h-4 w-4 text-primary shrink-0" aria-hidden="true" />
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                      Eventos, Efeitos de Emissão & Timeline
                    </h3>
                  </div>
                  <NFeSaidaEfeitosPanel
                    key={historicoRefreshKey}
                    nfeSaidaId={nfeId}
                    nfeNumero={String(nfe.numero ?? '')}
                    nfeStatus={statusStr}
                    autoLoad
                    conferenciaLayout
                    somenteLeitura
                    onNfeAtualizada={() => {
                      void load();
                      onSaved();
                    }}
                  />
                </section>
              ) : null}
                </div>
              )}
            </main>

            {/* RODAPÉ FIXO SIMPLIFICADO (shrink-0, sticky bottom-0 dentro do main) */}
            <footer
              data-testid="nfe-saida-cockpit-footer"
              className="shrink-0 sticky bottom-0 z-20 min-h-[3.75rem] bg-background border-t border-border shadow-inner px-5 py-2.5 flex flex-wrap items-center justify-between gap-3"
            >
              {/* Esquerda: ações secundárias da fase + ação destrutiva isolada */}
              <div className="flex flex-wrap items-center gap-2 min-w-0">
                {complementosEditaveis && !autorizada && !cancelada ? (
                  <button
                    type="button"
                    data-testid="footer-btn-salvar"
                    className="erp-btn-ghost erp-btn-sm text-xs"
                    disabled={!podeSalvar || !alteracoesNaoSalvas || saveLoading}
                    onClick={() => void handleSave()}
                  >
                    {saveLoading ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin mr-1 inline" aria-hidden="true" />
                    ) : (
                      <Save className="h-3.5 w-3.5 mr-1 inline" aria-hidden="true" />
                    )}
                    Salvar Complementos
                  </button>
                ) : null}

                {activeTab === 'itens' && !autorizada && !cancelada ? (
                  <>
                    <button
                      type="button"
                      data-testid="footer-btn-ver-danfe-previa"
                      className="erp-btn-outline erp-btn-sm text-xs"
                      disabled={danfeLoading}
                      onClick={() => void handleVerDanfePrevia()}
                    >
                      {danfeLoading ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin mr-1 inline" aria-hidden="true" />
                      ) : (
                        <FileText className="h-3.5 w-3.5 mr-1 inline" aria-hidden="true" />
                      )}
                      Ver DANFE
                    </button>
                    <button
                      type="button"
                      data-testid="footer-btn-baixar-danfe-previa"
                      className="erp-btn-outline erp-btn-sm text-xs"
                      disabled={danfeLoading}
                      onClick={() => void handleBaixarDanfeDireto()}
                    >
                      <Download className="h-3.5 w-3.5 mr-1 inline" aria-hidden="true" />
                      Baixar DANFE
                    </button>
                  </>
                ) : null}

                {descartePerm.pode && !autorizada ? (
                  <>
                    {(complementosEditaveis || activeTab === 'itens') && !cancelada ? (
                      <span aria-hidden="true" className="h-5 w-px bg-border" />
                    ) : null}
                    <button
                      type="button"
                      data-testid="footer-btn-descartar"
                      className="erp-btn-ghost erp-btn-sm text-xs text-destructive hover:bg-destructive/10"
                      disabled={descarteLoading || busyGlobal}
                      onClick={() => setDescarteOpen(true)}
                    >
                      <Trash2 className="h-3.5 w-3.5 mr-1 inline" aria-hidden="true" />
                      Descartar rascunho
                    </button>
                  </>
                ) : null}

                {saveError ? (
                  <p className="text-xs text-destructive max-w-xs truncate ml-2" title={saveError}>
                    {saveError}
                  </p>
                ) : null}
              </div>

              {/* Direita: ação primária contextual única alinhada à aba + estado */}
              <div className="flex items-center gap-2 ml-auto shrink-0">
                {activeTab === 'sefaz' ? (
                  autorizada ? (
                    <>
                      <button
                        type="button"
                        data-testid="footer-btn-baixar-danfe"
                        className="erp-btn-primary erp-btn-sm"
                        disabled={danfeLoading}
                        onClick={() => void handleBaixarDanfeDireto()}
                      >
                        <Download className="h-3.5 w-3.5 mr-1.5 inline" aria-hidden="true" />
                        Baixar DANFE
                      </button>
                      {!cancelada ? (
                        <DropdownMenu>
                          <DropdownMenuTrigger asChild>
                            <button
                              type="button"
                              data-testid="footer-btn-mais-acoes"
                              aria-label="Mais ações pós-autorização"
                              className="erp-btn-outline erp-btn-sm px-2"
                            >
                              <MoreHorizontal className="h-4 w-4" aria-hidden="true" />
                            </button>
                          </DropdownMenuTrigger>
                          <DropdownMenuContent align="end" className="w-48">
                            <DropdownMenuItem
                              className="cursor-pointer"
                              onSelect={() => setEnvioEmailOpen(true)}
                            >
                              <Mail className="h-3.5 w-3.5 mr-2" aria-hidden="true" />
                              Enviar E-mail
                            </DropdownMenuItem>
                            <DropdownMenuItem
                              className="cursor-pointer"
                              onSelect={() => setCartaCorrecaoOpen(true)}
                            >
                              <FileEdit className="h-3.5 w-3.5 mr-2" aria-hidden="true" />
                              Carta de Correção (CC-e)
                            </DropdownMenuItem>
                            <DropdownMenuSeparator />
                            <DropdownMenuItem
                              className="cursor-pointer text-destructive focus:text-destructive"
                              onSelect={() => setCancelamentoOpen(true)}
                            >
                              <XCircle className="h-3.5 w-3.5 mr-2" aria-hidden="true" />
                              Cancelar NF-e
                            </DropdownMenuItem>
                          </DropdownMenuContent>
                        </DropdownMenu>
                      ) : null}
                    </>
                  ) : cancelada ? (
                    <button
                      type="button"
                      data-testid="footer-btn-baixar-danfe"
                      className="erp-btn-outline erp-btn-sm"
                      disabled={danfeLoading}
                      onClick={() => void handleBaixarDanfeDireto()}
                    >
                      <Download className="h-3.5 w-3.5 mr-1.5 inline" aria-hidden="true" />
                      Baixar DANFE
                    </button>
                  ) : (
                    <button
                      type="button"
                      data-testid="footer-btn-emitir"
                      className="erp-btn-primary erp-btn-sm"
                      disabled={!prontaParaEmissao || !podeEmitirAtual || emissaoLoading}
                      title={
                        !prontaParaEmissao
                          ? 'Disponível somente quando status_conferencia = PRONTA_PARA_EMISSAO.'
                          : motivoEmitirBloqueado || undefined
                      }
                      onClick={() => {
                        if (!isAmbienteProducaoNfe) {
                          setEmitirHomologConfirmOpen(true);
                        }
                      }}
                    >
                      <Send className="h-3.5 w-3.5 mr-1.5 inline" aria-hidden="true" />
                      {isAmbienteProducaoNfe ? 'Emitir Produção' : 'Emitir Homologação'}
                    </button>
                  )
                ) : activeTab === 'financeiro' ? (
                  !isDevolucao && !financeiroGerado ? (
                    <button
                      type="button"
                      data-testid="footer-btn-gerar-cr"
                      className="erp-btn-primary erp-btn-sm"
                      disabled={!podeGerarCr || busyGlobal}
                      title={
                        !autorizada
                          ? 'Disponível somente após autorização da NF-e.'
                          : conf.financeiro?.motivo_bloqueio_financeiro || undefined
                      }
                      onClick={() => setGerarCrOpen(true)}
                    >
                      <DollarSign className="h-3.5 w-3.5 mr-1.5 inline" aria-hidden="true" />
                      Gerar Contas a Receber
                    </button>
                  ) : autorizada || cancelada ? (
                    <button
                      type="button"
                      data-testid="footer-btn-baixar-danfe"
                      className="erp-btn-outline erp-btn-sm"
                      disabled={danfeLoading}
                      onClick={() => void handleBaixarDanfeDireto()}
                    >
                      <Download className="h-3.5 w-3.5 mr-1.5 inline" aria-hidden="true" />
                      Baixar DANFE
                    </button>
                  ) : null
                ) : activeTab === 'fiscal' ? (
                  !autorizada && !cancelada ? (
                    <button
                      type="button"
                      data-testid="footer-btn-atualizar-impostos"
                      className="erp-btn-primary erp-btn-sm"
                      disabled={!podeAtualizarImpostos || busyGlobal}
                      onClick={() => setAtualizarImpostosOpen(true)}
                    >
                      <RefreshCw className="h-3.5 w-3.5 mr-1.5 inline" aria-hidden="true" />
                      Atualizar Impostos
                    </button>
                  ) : (
                    <button
                      type="button"
                      data-testid="footer-btn-baixar-danfe"
                      className="erp-btn-outline erp-btn-sm"
                      disabled={danfeLoading}
                      onClick={() => void handleBaixarDanfeDireto()}
                    >
                      <Download className="h-3.5 w-3.5 mr-1.5 inline" aria-hidden="true" />
                      Baixar DANFE
                    </button>
                  )
                ) : autorizada || cancelada ? (
                  <button
                    type="button"
                    data-testid="footer-btn-baixar-danfe"
                    className="erp-btn-primary erp-btn-sm"
                    disabled={danfeLoading}
                    onClick={() => void handleBaixarDanfeDireto()}
                  >
                    <Download className="h-3.5 w-3.5 mr-1.5 inline" aria-hidden="true" />
                    Baixar DANFE
                  </button>
                ) : prontaParaEmissao ? (
                  <button
                    type="button"
                    data-testid="footer-btn-emitir"
                    className="erp-btn-primary erp-btn-sm"
                    disabled={!podeEmitirAtual || emissaoLoading}
                    title={motivoEmitirBloqueado || undefined}
                    onClick={() => setActiveTab('sefaz')}
                  >
                    <Send className="h-3.5 w-3.5 mr-1.5 inline" aria-hidden="true" />
                    Ir para Emissão (SEFAZ)
                  </button>
                ) : statusConferenciaNorm === 'CONFERIDA' ? (
                  <button
                    type="button"
                    data-testid="footer-btn-marcar-pronta"
                    className="erp-btn-primary erp-btn-sm"
                    disabled={!podeMarcarPronta || marcarProntaLoading || alteracoesNaoSalvas}
                    title={motivoMarcarProntaBloqueado || undefined}
                    onClick={() => void handleMarcarPronta()}
                  >
                    {marcarProntaLoading ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin mr-1.5 inline" aria-hidden="true" />
                    ) : (
                      <CheckCircle2 className="h-3.5 w-3.5 mr-1.5 inline" aria-hidden="true" />
                    )}
                    Marcar Pronta para Emissão
                  </button>
                ) : (
                  <button
                    type="button"
                    data-testid="footer-btn-validar"
                    className="erp-btn-primary erp-btn-sm"
                    disabled={!podeValidarConferencia || validacaoLoading}
                    onClick={() => void handleValidarConferencia()}
                  >
                    {validacaoLoading ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin mr-1.5 inline" aria-hidden="true" />
                    ) : (
                      <ClipboardCheck className="h-3.5 w-3.5 mr-1.5 inline" aria-hidden="true" />
                    )}
                    Validar Conferência
                  </button>
                )}
              </div>
            </footer>
          </div>
        </div>
      </div>

      {/* MODAIS DE AÇÕES E CONFIRMAÇÃO */}
      <NFeSaidaAtualizarImpostosModal
        nfeId={nfeId}
        isOpen={atualizarImpostosOpen}
        onClose={() => setAtualizarImpostosOpen(false)}
        origemComercialTravada={Boolean(permissoes.origem_comercial_travada)}
        onApplied={handleImpostosAtualizados}
      />

      <NFeEnvioDanfeXmlModal
        open={envioEmailOpen}
        nfeId={nfeId}
        onClose={() => setEnvioEmailOpen(false)}
        onEnviado={() => setHistoricoRefreshKey((k) => k + 1)}
      />

      <NFeChecklistHomologacaoModal
        open={checklistOpen}
        onClose={() => setChecklistOpen(false)}
        nfeSaidaId={nfeId}
      />

      <AlertDialog open={mod9ConfirmOpen} onOpenChange={setMod9ConfirmOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Modalidade sem ocorrência de transporte</AlertDialogTitle>
            <AlertDialogDescription>
              Alterar para modalidade 9 limpa transportadora, volumes, pesos e placa. Deseja continuar?
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancelar</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                limparDadosTransporte();
                setMod9ConfirmOpen(false);
              }}
            >
              Confirmar
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <AlertDialog open={emitirHomologConfirmOpen} onOpenChange={setEmitirHomologConfirmOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Confirmar emissão em homologação SEFAZ</AlertDialogTitle>
            <AlertDialogDescription>
              A NF-e será transmitida ao ambiente de homologação da SEFAZ (sem valor fiscal). Deseja prosseguir?
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={emissaoLoading}>Cancelar</AlertDialogCancel>
            <AlertDialogAction disabled={emissaoLoading} onClick={() => void executarEmitirHomologacao()}>
              {emissaoLoading ? 'Transmitindo...' : 'Emitir homologação'}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <AlertDialog open={autorizacaoInternaOpen} onOpenChange={setAutorizacaoInternaOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Aplicar autorização interna (simulação)</AlertDialogTitle>
            <AlertDialogDescription>
              Simulação operacional pré-SEFAZ. Não transmite para a SEFAZ, não gera protocolo fiscal real. Deseja aplicar os efeitos internos?
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={autorizacaoInternaLoading}>Cancelar</AlertDialogCancel>
            <AlertDialogAction
              disabled={autorizacaoInternaLoading}
              onClick={() => void handleAutorizacaoInterna()}
            >
              {autorizacaoInternaLoading ? 'Aplicando...' : 'Aplicar autorização interna'}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <Modal isOpen={xmlModalOpen} onClose={() => setXmlModalOpen(false)} title="Prévia XML NF-e" size="lg">
        {xmlPreview?.xml ? (
          <div className="space-y-2">
            <p className="text-xs text-muted-foreground">{xmlPreview.mensagem ?? 'Prévia sem transmissão SEFAZ'}</p>
            <pre className="max-h-[50vh] overflow-auto text-xs bg-muted p-2 rounded">{xmlPreview.xml}</pre>
            <button
              type="button"
              className="erp-btn-outline erp-btn-sm"
              onClick={() => void navigator.clipboard.writeText(xmlPreview.xml)}
            >
              Copiar XML
            </button>
          </div>
        ) : null}
      </Modal>

      <MotivoAcaoDestrutivaModal
        open={descarteOpen}
        onOpenChange={setDescarteOpen}
        title="Descartar NF-e rascunho"
        description={mensagemConfirmacaoDescarteRascunho({
          numero_nfe: nfe.numero_nfe ? String(nfe.numero_nfe) : undefined,
          serie_nfe: conf.emissao_sefaz?.serie_nfe || (nfe.serie_nfe ? String(nfe.serie_nfe) : undefined),
        })}
        avisoSefaz="Nenhum evento será enviado à SEFAZ porque a NF-e não está autorizada."
        detalhes={
          <p className="text-sm text-muted-foreground">
            NF-e: <strong>{apresentacao?.titulo_exibicao || String(nfe.numero)}</strong>
          </p>
        }
        confirmLabel="Descartar rascunho"
        loading={descarteLoading}
        onConfirm={descartarRascunho}
      />

      <GerarContasReceberNfeModal
        open={gerarCrOpen}
        nfeId={nfeId}
        onClose={() => setGerarCrOpen(false)}
        onGenerated={() => {
          toast.success('Contas a receber geradas com sucesso.');
          void load();
        }}
      />

      <NFeConsultaSefazModal
        open={consultaSefazOpen}
        nfeId={nfeId}
        onClose={() => setConsultaSefazOpen(false)}
        onConsultaConcluida={() => {
          void load();
          setHistoricoRefreshKey((k) => k + 1);
        }}
      />

      <NFeCartaCorrecaoModal
        open={cartaCorrecaoOpen}
        nfeId={nfeId}
        homologacao={autorizadaHomolog}
        contextoInicial={buildCartaCorrecaoContextoFromConferencia(conf, autorizadaHomolog)}
        onClose={() => setCartaCorrecaoOpen(false)}
        onEmitida={() => {
          void load();
          setHistoricoRefreshKey((k) => k + 1);
        }}
      />

      <NFeCancelamentoModal
        open={cancelamentoOpen}
        nfeId={nfeId}
        onClose={() => setCancelamentoOpen(false)}
        onCancelada={() => {
          void load();
          setHistoricoRefreshKey((k) => k + 1);
        }}
      />

      <NFeInutilizacaoModal
        mode="nfe"
        open={inutilizacaoOpen}
        nfeId={nfeId}
        onClose={() => setInutilizacaoOpen(false)}
        onInutilizada={() => {
          void load();
          setHistoricoRefreshKey((k) => k + 1);
        }}
      />
    </FormShell>
  );
}
