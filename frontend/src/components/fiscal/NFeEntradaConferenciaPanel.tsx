import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Menu, Search } from 'lucide-react';
import { toast } from 'sonner';
import { FormShell } from '@/components/layout/FormShell';
import { Sheet, SheetContent, SheetHeader, SheetTitle } from '@/components/ui/sheet';
import { UnifiedEntradaFeed } from '@/components/auditoria/UnifiedEntradaFeed';
import {
  FinanceiroEntradaBloco,
  type FinanceiroEntradaBlocoHandle,
} from '@/components/fiscal/FinanceiroEntradaBloco';
import {
  EstoqueEntradaBloco,
  type EstoqueEntradaBlocoHandle,
} from '@/components/fiscal/EstoqueEntradaBloco';
import {
  ConferenceStepper,
  type CockpitEtapaId,
} from '@/components/fiscal/ConferenceStepper';
import { ExecutiveKpis } from '@/components/fiscal/ExecutiveKpis';
import { SidebarWidgets } from '@/components/fiscal/SidebarWidgets';
import { VirtualConferenciaItemList } from '@/components/fiscal/VirtualConferenciaItemList';
import { FiscalHistoricoModal } from '@/components/fiscal/FiscalAdjustmentModal';
import {
  FiscalDecisaoGrid,
  badgeClassSituacaoDecisaoFiscal,
  extrairResumoChaveFiscal,
  labelSituacaoDecisaoFiscal,
  resolverSituacaoDecisaoFiscal,
  tooltipSituacaoDecisaoFiscal,
} from '@/components/fiscal/FiscalDecisaoGrid';
import { ItemConferenciaDetalhesTabs } from '@/components/fiscal/ItemConferenciaDetalhesTabs';
import { ItemConferenciaCompacto } from '@/components/fiscal/ItemConferenciaCompacto';
import { podePreselecionarAutomaticamente } from '@/components/fiscal/PedidoCompraCombobox';
import {
  ReaberturaEntradaBloco,
  type ReaberturaEntradaBlocoHandle,
} from '@/components/fiscal/ReaberturaEntradaBloco';
import {
  DevolucaoEntradaBloco,
  type DevolucaoEntradaBlocoHandle,
} from '@/components/fiscal/DevolucaoEntradaBloco';
import { AsyncAutocomplete } from '@/components/ui/AsyncAutocomplete';
import { useConferenciaStore } from '@/hooks/useConferenciaStore';
import {
  badgeClassElegibilidadeEstoque,
  labelElegibilidadeEstoque,
  labelDivergenciaConferencia,
  labelItemPedidoCompraOption,
  labelProdutoLinhaConferencia,
  labelSugestaoItemPedidoCurta,
  SCORE_SUGESTAO_ITEM_PEDIDO_ALTO,
} from '@/lib/conferenciaNfeLabels';
import {
  StatusDerivadoBadge,
  derivarStatusItemConferencia,
  extrairQtdPedidoItem,
  resumirStatusDerivados,
} from '@/components/fiscal/StatusDerivadoBadge';
import {
  ResolverDivergenciaModal,
  type DivergenciaContexto,
} from '@/components/fiscal/ResolverDivergenciaModal';
import { aplicarStatusAutomaticoItem } from '@/lib/conferenciaNfeStatus';
import { prepararEstoqueErrorMessage } from '@/lib/conferenciaNfePreparar';
import { conferenciaNfeStatusToSteps } from '@/lib/statusPipelineHelpers';
import { buildCriarRegraFiscalEntradaUrl } from '@/lib/regrasFiscaisEntradaHelpers';
import { apiErrorMessage } from '@/services/api/config';
import { nfeEntradaConferenciaService } from '@/services/api/nfeEntradaConferencia';
import { produtosService } from '@/services/api/produtos';
import { AtenderVendasPendentesBlock } from '@/components/AtenderVendasPendentesBlock';
import { AlocarEntradaParaVendaBlock } from '@/components/fiscal/AlocarEntradaParaVendaBlock';
import {
  deveExibirBlocoAlocarEntradaVenda,
  deveOrientarVincularProdutoParaAlocacao,
} from '@/lib/alocarEntradaVendaVisibilidade';
import {
  mapItemPayloadCorrida,
} from '@/components/fiscal/CorridaSplitEditor';
import {
  mapItemPayloadConferencia,
} from '@/components/fiscal/EquivalenciaEntradaEditor';
import {
  CorridaEquivalenciaBloco,
  calcularPendenciasEstoqueItem,
} from '@/components/fiscal/CorridaEquivalenciaBloco';
import {
  computarProgressoConferencia,
  itemPendenteProduto,
  patchVinculoItemPedido,
} from '@/lib/conferenciaNfeOperadorUi';
import type {
  CandidatosPedidoConferencia,
  DecisaoFiscalItemPayload,
  EstadoChegadaNFeEntrada,
  FinalidadeEntrada,
  ItemConferenciaNFeEntrada,
  NFeEntradaConferencia,
  Produto,
} from '@/types';

const FINALIDADES_ENTRADA: { value: FinalidadeEntrada; label: string }[] = [
  { value: 'COMPRA_REVENDA', label: 'Comprar para Revenda' },
  { value: 'CONSUMO_PROPRIIO', label: 'Uso e Consumo / Ativo' },
  { value: 'INDUSTRIALIZACAO', label: 'Industrialização / Insumo' },
  { value: 'DEVOLUCAO_VENDA', label: 'Devolução de Venda' },
  { value: 'BONIFICACAO', label: 'Bonificação Recebida' },
  { value: 'FRETE_TRANSPORTE', label: 'Frete / Transporte' },
  { value: 'OUTROS', label: 'Outros' },
];

export type NFeEntradaConferenciaPanelProps = {
  nfeHistoricaId: number;
  embedded?: boolean;
  onUpdated?: () => void;
  onChegadaRegistrada?: () => void;
  onClose?: () => void;
};

export function NFeEntradaConferenciaPanel(props: NFeEntradaConferenciaPanelProps) {
  return <NFeEntradaConferenciaPanelInstance key={props.nfeHistoricaId} {...props} />;
}

function NFeEntradaConferenciaPanelInstance({
  nfeHistoricaId,
  embedded = false,
  onUpdated,
  onChegadaRegistrada,
  onClose,
}: NFeEntradaConferenciaPanelProps) {
  const navigate = useNavigate();
  const camposId = useId();
  const nfId = nfeHistoricaId;
  const ativoRef = useRef(true);
  useLayoutEffect(() => {
    ativoRef.current = true;
    return () => { ativoRef.current = false; };
  }, []);
  // PR 8a (Fase 2): os hubs de domínio da conferência vivem no store; o painel é
  // o único consumidor. Ambiente (nfId, embedded, onUpdated, onClose) fica aqui.
  const { estado, acoes } = useConferenciaStore();
  const { dados, pedidos, produtoCache, erro, avisoPedido, busy } = estado;
  const [filtroItens, setFiltroItens] = useState<'todas' | 'pendencias' | 'confirmadas'>('todas');
  const [buscaTexto, setBuscaTexto] = useState('');
  const [sidebarMobileAberta, setSidebarMobileAberta] = useState(false);
  const [modoTecnico, setModoTecnico] = useState(false);
  const [fiscalHistoricoItem, setFiscalHistoricoItem] = useState<{ id: number; numero: number | string } | null>(null);
  const [decisoesFiscais, setDecisoesFiscais] = useState<Record<number, DecisaoFiscalItemPayload>>({});
  const [decisoesCarregando, setDecisoesCarregando] = useState<Record<number, boolean>>({});
  const [decisoesErro, setDecisoesErro] = useState<Record<number, string>>({});
  const [expandirItemToken, setExpandirItemToken] = useState<Record<number, number>>({});
  const reabrirBlocoRef = useRef<ReaberturaEntradaBlocoHandle>(null);
  const devolucaoBlocoRef = useRef<DevolucaoEntradaBlocoHandle>(null);
  const financeiroBlocoRef = useRef<FinanceiroEntradaBlocoHandle>(null);
  const estoqueBlocoRef = useRef<EstoqueEntradaBlocoHandle>(null);
  const [sugestoesCorrelacaoIgnoradas, setSugestoesCorrelacaoIgnoradas] = useState<Set<number>>(
    () => new Set(),
  );
  const [divergenciaModal, setDivergenciaModal] = useState<DivergenciaContexto | null>(null);
  const [salvandoDivergencia, setSalvandoDivergencia] = useState(false);
  const [carregandoConferencia, setCarregandoConferencia] = useState(true);
  const [conferenciaCarregada, setConferenciaCarregada] = useState(false);
  const [estadoChegada, setEstadoChegada] = useState<EstadoChegadaNFeEntrada | null>(null);
  const [finalidadeEntrada, setFinalidadeEntrada] = useState<FinalidadeEntrada>('COMPRA_REVENDA');
  const [candidatosPedido, setCandidatosPedido] = useState<CandidatosPedidoConferencia | null>(null);
  const [erroCandidatos, setErroCandidatos] = useState('');
  const [autoPreselecaoDescartada, setAutoPreselecaoDescartada] = useState(false);
  const [autoPreselecionadoId, setAutoPreselecionadoId] = useState<number | null>(null);

  const produtosMap = produtoCache;
  const estoqueJaAplicado = Boolean(dados?.estoque_aplicado_em);
  const podeAplicarEstoque =
    dados &&
    !estoqueJaAplicado &&
    (dados.status === 'PREPARADA' || dados.status === 'CONFERIDA');
  // Sprint 3.18-3 (gate decidido pelo PO): 'Finalizar conferência' habilita enquanto a nota
  // ainda é revisável; 'Aplicar estoque' continua aparecendo enquanto o estoque não foi
  // aplicado, mas só habilita com a conferência CONFERIDA. O guard do backend aceita
  // CONFERIDA|PREPARADA (aplicacao_estoque_conferencia.py:386-389) — a restrição é de tela,
  // não de domínio, e é declarada na entrega.
  const podeFinalizarConferencia =
    Boolean(dados) && (dados?.status === 'PENDENTE' || dados?.status === 'CONFERIDA');
  const acaoOperacionalDisponivel =
    Boolean(dados) && (dados?.status === 'CONFERIDA' || dados?.status === 'PREPARADA');
  const aplicarEstoqueHabilitado = Boolean(podeAplicarEstoque) && dados?.status === 'CONFERIDA';

  const buscarProdutos = useCallback((term: string, limit?: number) => produtosService.search(term, limit ?? 40), []);

  const pedidoSelecionado = useMemo(
    () => (dados?.pedido_compra_id ? pedidos.find((p) => p.id === dados.pedido_compra_id) : undefined),
    [dados?.pedido_compra_id, pedidos],
  );

  const candidatoAutoPreselect = useMemo(
    () => podePreselecionarAutomaticamente(candidatosPedido),
    [candidatosPedido],
  );

  const progresso = useMemo(() => computarProgressoConferencia(dados), [dados]);

  const carregarCandidatos = useCallback(async () => {
    try {
      const candidatos = await nfeEntradaConferenciaService.candidatosPedido(nfId);
      if (!ativoRef.current) return;
      setCandidatosPedido(candidatos);
      setErroCandidatos('');
    } catch (e) {
      if (!ativoRef.current) return;
      setCandidatosPedido(null);
      setErroCandidatos(apiErrorMessage(e));
    }
  }, [nfId]);

  useEffect(() => {
    setCarregandoConferencia(true);
    setConferenciaCarregada(false);
    setEstadoChegada(null);
    setCandidatosPedido(null);
    setAutoPreselecaoDescartada(false);
    setAutoPreselecionadoId(null);
    acoes.setDados(null);
    void nfeEntradaConferenciaService.getEstado(nfId)
      .then(async (resultado) => {
        if (!ativoRef.current) return;
        if (resultado.conferencia) await acoes.load(nfId);
        if (ativoRef.current) {
          setEstadoChegada(resultado);
          setConferenciaCarregada(true);
        }
      })
      .catch((e) => { if (ativoRef.current) acoes.setErro(apiErrorMessage(e)); })
      .finally(() => { if (ativoRef.current) setCarregandoConferencia(false); });
    void carregarCandidatos();
  }, [nfId, carregarCandidatos]);

  const chegadaDesatualizada = Boolean(dados && estadoChegada?.conferencia && (
    dados.status !== estadoChegada.conferencia.status ||
    (dados.chegada_em ?? null) !== (estadoChegada.conferencia.chegada_em ?? null) ||
    (dados.preparado_em ?? null) !== (estadoChegada.conferencia.preparado_em ?? null) ||
    (dados.estoque_aplicado_em ?? null) !== (estadoChegada.conferencia.estoque_aplicado_em ?? null)
  ));

  useEffect(() => {
    if (!chegadaDesatualizada) return;
    let cancelado = false;
    void nfeEntradaConferenciaService.getEstado(nfId)
      .then((resultado) => { if (!cancelado && ativoRef.current) setEstadoChegada(resultado); })
      .catch((e) => { if (!cancelado && ativoRef.current) acoes.setErro(apiErrorMessage(e)); });
    return () => { cancelado = true; };
  }, [nfId, chegadaDesatualizada, dados?.status, dados?.chegada_em, dados?.preparado_em, dados?.estoque_aplicado_em]);

  const registrarChegada = async () => {
    acoes.setBusy(true);
    acoes.setErro('');
    try {
      const resultado = await nfeEntradaConferenciaService.iniciar(nfId, { finalidade_entrada: finalidadeEntrada });
      if (!ativoRef.current) return;
      setEstadoChegada(resultado);
      if (resultado.conferencia) await acoes.load(nfId);
      if (!ativoRef.current) return;
      if (resultado.iniciada) {
        if (onChegadaRegistrada) onChegadaRegistrada();
        else notifyUpdated();
      }
    } catch (e) {
      if (ativoRef.current) acoes.setErro(apiErrorMessage(e));
    } finally {
      if (ativoRef.current) acoes.setBusy(false);
    }
  };

  const produtoIdDoItemPedido = (itemPedidoId: number | null | undefined): number | null => {
    if (!itemPedidoId || !pedidoSelecionado) return null;
    const ipc = pedidoSelecionado.itens.find((row) => row.id === itemPedidoId);
    return ipc?.produto_id ?? null;
  };

  const vincularItemPedido = (item: ItemConferenciaNFeEntrada, itemPedidoId: number | null) => {
    const produtoId = produtoIdDoItemPedido(itemPedidoId);
    if (produtoId && !item.produto_id) {
      const ipc = pedidoSelecionado?.itens.find((row) => row.id === itemPedidoId);
      acoes.upsertProdutoCache(
        {
          id: produtoId,
          codigo_completo: '',
          descricao: ipc?.produto_nome || '',
        } as Produto,
        { apenasSeAusente: true },
      );
      void produtosService.getById(produtoId).then((p) => {
        if (p && ativoRef.current) acoes.upsertProdutoCache(p);
      });
    }
    acoes.updateItem(item.id, patchVinculoItemPedido({ item, itemPedidoId, produtoIdDoPedido: produtoId }));
  };

  const notifyUpdated = () => {
    if (ativoRef.current) onUpdated?.();
  };

  const onChangePedidoCompra = (pedidoId: number | null) => {
    if (!dados) return;
    const tinhaVinculos = dados.itens.some((it) => it.item_pedido_compra_id);
    const pedidoMudou = pedidoId !== dados.pedido_compra_id;
    const itensAtualizados =
      pedidoMudou && tinhaVinculos
        ? dados.itens.map((it) => aplicarStatusAutomaticoItem({ ...it, item_pedido_compra_id: null }))
        : dados.itens.map((it) => aplicarStatusAutomaticoItem(it));
    acoes.setDados({
      ...dados,
      pedido_compra_id: pedidoId,
      itens: itensAtualizados,
      resumo_pedido: pedidoMudou ? undefined : dados.resumo_pedido,
    });
    if (pedidoMudou && tinhaVinculos) {
      acoes.setAvisoPedido(
        'O pedido de compra foi alterado. Os vínculos de itens do pedido nas linhas foram removidos; vincule novamente.',
      );
    } else {
      acoes.setAvisoPedido('');
    }
  };

  // Auto-preselect só com 1 candidato, selecionável e todos os itens casando por produto.
  // A decisão é local (estado), a persistência continua exclusiva do "Salvar".
  useEffect(() => {
    if (!dados || autoPreselecaoDescartada) return;
    if (dados.pedido_compra_id != null) return;
    if (!candidatoAutoPreselect) return;
    onChangePedidoCompra(candidatoAutoPreselect.pedido_compra_id);
    setAutoPreselecionadoId(candidatoAutoPreselect.pedido_compra_id);
    // onChangePedidoCompra é recriada a cada render; o gatilho real é dados/candidatos.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dados, candidatoAutoPreselect, autoPreselecaoDescartada]);

  const selecionarPedidoCompraManual = (pedidoId: number | null) => {
    setAutoPreselecaoDescartada(true);
    setAutoPreselecionadoId((atual) => (pedidoId != null && atual === pedidoId ? atual : null));
    onChangePedidoCompra(pedidoId);
  };

  const desvincularPedidoCompra = () => {
    setAutoPreselecaoDescartada(true);
    setAutoPreselecionadoId(null);
    onChangePedidoCompra(null);
  };

  const carregarDecisaoItem = useCallback(async (itemId: number) => {
    if (typeof nfeEntradaConferenciaService.decisaoFiscal !== 'function') return;
    setDecisoesCarregando((prev) => ({ ...prev, [itemId]: true }));
    setDecisoesErro((prev) => ({ ...prev, [itemId]: '' }));
    try {
      const payload = await nfeEntradaConferenciaService.decisaoFiscal(itemId);
      if (!ativoRef.current) return;
      setDecisoesFiscais((prev) => ({ ...prev, [itemId]: payload }));
    } catch (e) {
      if (!ativoRef.current) return;
      setDecisoesErro((prev) => ({ ...prev, [itemId]: apiErrorMessage(e) }));
    } finally {
      if (ativoRef.current) {
        setDecisoesCarregando((prev) => ({ ...prev, [itemId]: false }));
      }
    }
  }, []);

  const itensDecisaoKey = (dados?.itens ?? [])
    .map((it) => `${it.id}:${it.produto_id ?? ''}`)
    .join(',');

  useEffect(() => {
    const itens = dados?.itens ?? [];
    if (!itens.length || typeof nfeEntradaConferenciaService.decisaoFiscal !== 'function') return;
    for (const it of itens) {
      void carregarDecisaoItem(it.id);
    }
  }, [itensDecisaoKey, dados?.status, dados?.finalidade_entrada, dados?.estoque_aplicado_em, carregarDecisaoItem]);

  const itemFiscalPendente = useCallback(
    (it: ItemConferenciaNFeEntrada): boolean => {
      if (it.status === 'IGNORADO') return false;
      const dec = decisoesFiscais[it.id];
      if (!dec) {
        return it.resultado_fiscal?.decisao_fiscal_confirmada === false;
      }
      const sit = dec.situacao_atual.situacao;
      return sit === 'PENDENTE_DECISAO' || sit === 'REVISAO_NECESSARIA';
    },
    [decisoesFiscais],
  );

  const primeiroItemFiscalPendente = useMemo(
    () => (dados?.itens ?? []).find((it) => itemFiscalPendente(it)) ?? null,
    [dados?.itens, itemFiscalPendente],
  );

  const temPendenciaFiscal = Boolean(primeiroItemFiscalPendente);

  const itensVisiveis = useMemo(() => {
    const todos = dados?.itens ?? [];
    const termo = buscaTexto.trim().toLowerCase();
    return todos.filter((it) => {
      const dec = decisoesFiscais[it.id] ?? null;
      const sit = resolverSituacaoDecisaoFiscal(dec, estoqueJaAplicado);
      const confirmado = sit === 'CONFIRMADO' || sit === 'AJUSTADO' || sit === 'BLOQUEADO_ESTOQUE';
      const temPendencia = itemPendenteProduto(it) || itemFiscalPendente(it) || (it.divergencias?.length ?? 0) > 0;
      if (filtroItens === 'pendencias' && !temPendencia) return false;
      if (filtroItens === 'confirmadas' && !confirmado) return false;
      if (!termo) return true;
      const texto = [
        it.dados_nf?.codigo_fornecedor,
        it.dados_nf?.descricao_fornecedor,
        it.dados_nf?.ncm,
        it.dados_nf?.cfop,
        it.produto_nome,
        String(it.id),
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase();
      return texto.includes(termo);
    });
  }, [dados?.itens, buscaTexto, filtroItens, decisoesFiscais, estoqueJaAplicado, itemFiscalPendente]);

  const pinnedItemIds = useMemo(
    () => Object.keys(expandirItemToken).map(Number).filter((id) => (expandirItemToken[id] ?? 0) > 0),
    [expandirItemToken],
  );

  const focarPrimeiraPendenciaFiscal = useCallback((): boolean => {
    if (!primeiroItemFiscalPendente) return false;
    const itemId = primeiroItemFiscalPendente.id;
    if (!itensVisiveis.some((x) => x.id === itemId)) {
      setFiltroItens('todas');
      setBuscaTexto('');
    }
    setExpandirItemToken((prev) => ({ ...prev, [itemId]: (prev[itemId] ?? 0) + 1 }));
    const msg =
      'Existem itens com decisão fiscal pendente ou revisão necessária. Confirme a grade fiscal antes de salvar ou finalizar.';
    acoes.setErro(msg);
    toast.warning(msg);
    window.setTimeout(() => {
      const el = document.getElementById(`item-conferencia-${itemId}`);
      if (el && typeof el.scrollIntoView === 'function') {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }, 60);
    return true;
  }, [primeiroItemFiscalPendente, itensVisiveis, acoes]);

  const handleDecisaoFiscalConfirmada = useCallback(
    (itemId: number, payload: DecisaoFiscalItemPayload) => {
      setDecisoesFiscais((prev) => ({ ...prev, [itemId]: payload }));
      setDecisoesErro((prev) => ({ ...prev, [itemId]: '' }));
      if (payload.resultado_fiscal) {
        acoes.updateItem(itemId, {
          resultado_fiscal: payload.resultado_fiscal,
          fiscal_status: payload.resultado_fiscal.status,
        });
      }
    },
    [acoes],
  );

  const salvar = async () => {
    if (!dados) return;
    if (temPendenciaBloqueanteDerivada) {
      if (focarPrimeiraPendenciaFiscal()) return;
      const primeiroSemProduto = (dados.itens ?? []).find(
        (it) => it.status !== 'IGNORADO' && !it.produto_id,
      );
      if (primeiroSemProduto) {
        setExpandirItemToken((prev) => ({
          ...prev,
          [primeiroSemProduto.id]: (prev[primeiroSemProduto.id] ?? 0) + 1,
        }));
        window.setTimeout(() => rolarParaAncora(`item-conferencia-${primeiroSemProduto.id}`), 60);
      }
      toast.error(resumoStatusDerivado.resumoTexto);
      return;
    }
    acoes.setBusy(true);
    acoes.setErro('');
    try {
      const payload = {
        pedido_compra_id: dados.pedido_compra_id,
        data_entrada: dados.data_entrada || null,
        divergencias_aceitas: dados.divergencias_aceitas,
        observacao_divergencias: dados.observacao_divergencias,
        itens: dados.itens.map((it) => ({
          ...mapItemPayloadConferencia(it),
          status: it.status,
          corridas_split: it.corridas_split ?? [],
          item_nfe_historico: it.item_nfe_historico,
          unidade_nf: it.unidade_nf,
          quantidade_nf: it.quantidade_nf,
          valor_unitario_nf: it.valor_unitario_nf,
          valor_total_nf: it.valor_total_nf,
        })),
      };
      const next = await nfeEntradaConferenciaService.salvar(nfId, payload);
      if (!ativoRef.current) return;
      acoes.setDados(next);
      await acoes.hydrateProdutoCache(next);
      if (!ativoRef.current) return;
      acoes.setAvisoPedido('');
      if (next.financeiro?.possui_pendencias_operacionais) {
        toast.success(
          'Conferência salva com pendências. Você ainda pode gerar contas a pagar, mas a conferência não foi finalizada e a aplicação de estoque permanece pendente.',
        );
      } else {
        toast.success('Conferência salva.');
      }
      notifyUpdated();
    } catch (e) {
      if (!ativoRef.current) return;
      const msg = apiErrorMessage(e);
      acoes.setErro(msg);
      toast.error(msg.split('\n')[0] || 'Não foi possível salvar a conferência.');
    } finally {
      if (ativoRef.current) acoes.setBusy(false);
    }
  };

  const confirmarResolucaoDivergencia = async (registroAuditavel: string) => {
    if (!dados) return;
    setSalvandoDivergencia(true);
    try {
      const anterior = (dados.observacao_divergencias || '').trim();
      const observacaoAtualizada = anterior
        ? `${anterior}\n${registroAuditavel}`
        : registroAuditavel;
      const next = await nfeEntradaConferenciaService.salvar(nfId, {
        divergencias_aceitas: true,
        observacao_divergencias: observacaoAtualizada,
      });
      if (!ativoRef.current) return;
      acoes.setDados(next);
      await acoes.hydrateProdutoCache(next);
      if (ativoRef.current) {
        setDivergenciaModal(null);
        toast.success('Divergência resolvida e registrada no histórico.');
      }
    } catch (e) {
      if (ativoRef.current) {
        toast.error(apiErrorMessage(e) || 'Não foi possível registrar a aceitação da divergência.');
      }
    } finally {
      if (ativoRef.current) setSalvandoDivergencia(false);
    }
  };

  const salvarSilencioso = async (): Promise<NFeEntradaConferencia | null> => {
    if (!dados || !nfId) return null;
    const payload = {
      pedido_compra_id: dados.pedido_compra_id,
      data_entrada: dados.data_entrada || null,
      divergencias_aceitas: dados.divergencias_aceitas,
      observacao_divergencias: dados.observacao_divergencias,
      itens: dados.itens.map((it) => ({
        id: it.id,
        item_nfe_historico: it.item_nfe_historico,
        produto_id: it.produto_id ?? null,
        item_pedido_compra_id: it.item_pedido_compra_id ?? null,
        corrida: it.corrida ?? '',
        lote: it.lote ?? '',
        status: it.status,
        motivo_ignorado: it.motivo_ignorado ?? '',
        observacao: it.observacao ?? '',
        unidade_nf: it.unidade_nf,
        quantidade_nf: it.quantidade_nf,
        valor_unitario_nf: it.valor_unitario_nf,
        valor_total_nf: it.valor_total_nf,
      })),
    };
    return nfeEntradaConferenciaService.salvar(nfId, payload);
  };

  const preparar = async () => {
    if (!dados) return;
    if (temPendenciaBloqueanteDerivada) {
      if (focarPrimeiraPendenciaFiscal()) return;
      toast.error(resumoStatusDerivado.resumoTexto);
      return;
    }
    if (!dados.data_entrada) {
      acoes.setErro('Informe a data de entrada da NF-e antes de finalizar a conferência.');
      return;
    }
    acoes.setBusy(true);
    acoes.setErro('');
    try {
      const payload = {
        pedido_compra_id: dados.pedido_compra_id,
        data_entrada: dados.data_entrada || null,
        divergencias_aceitas: dados.divergencias_aceitas,
        observacao_divergencias: dados.observacao_divergencias,
        itens: dados.itens.map((it) => ({
          ...mapItemPayloadConferencia(it),
          status: it.status,
          corridas_split: it.corridas_split ?? [],
          item_nfe_historico: it.item_nfe_historico,
          unidade_nf: it.unidade_nf,
          quantidade_nf: it.quantidade_nf,
          valor_unitario_nf: it.valor_unitario_nf,
          valor_total_nf: it.valor_total_nf,
        })),
      };
      const saved = await nfeEntradaConferenciaService.salvar(nfId, payload);
      if (!ativoRef.current) return;
      acoes.setDados(saved);
      await acoes.hydrateProdutoCache(saved);
      if (!ativoRef.current) return;
      const next = await nfeEntradaConferenciaService.prepararEstoque(nfId, {
        data_entrada: dados.data_entrada || null,
      });
      if (!ativoRef.current) return;
      acoes.setDados(next);
      acoes.setAvisoPedido('');
      toast.success('Conferência finalizada com sucesso.');
      notifyUpdated();
    } catch (e) {
      if (!ativoRef.current) return;
      const msg = prepararEstoqueErrorMessage(e);
      acoes.setErro(msg);
      toast.error(msg.split('\n')[0] || 'Não foi possível finalizar a conferência.');
    } finally {
      if (ativoRef.current) acoes.setBusy(false);
    }
  };

  // Sprint 3.18-3 (upgrade de UX): a barra de baixo voltou a ser a única fonte de ações
  // (decisão do PO), então não existem mais arrays de ação para o cabeçalho do shell — o
  // FormShell fica com título + pipeline + seta de voltar.
  // As duas condições do banner são as do spec. 'itens_sem_vinculo' NÃO existe na API: o
  // número vem do mesmo computarProgressoConferencia que já alimenta o card de progresso,
  // e 'produtosFaltando' conta exatamente as linhas ativas com itemPendenteProduto() = true.
  const finalidadeRegistrada = FINALIDADES_ENTRADA.find((opcao) => opcao.value === dados?.finalidade_entrada);
  const pendenciaFornecedor = Boolean(dados) && !dados?.fornecedor_id;
  const itensSemVinculo = progresso.produtosFaltando;
  const temPendenciaConferencia = Boolean(dados) && (pendenciaFornecedor || itensSemVinculo > 0);

  // Spec E: métricas consolidadas para o Cockpit Operacional (Header + Sidebar)
  const recepcaoPendencias =
    (dados && !dados.fornecedor_id ? 1 : 0) + (dados && !dados.data_entrada ? 1 : 0);
  const recepcaoConcluida = Boolean(dados) && recepcaoPendencias === 0;
  const itensAtivosLista = (dados?.itens ?? []).filter((it) => it.status !== 'IGNORADO');
  const totalAtivos = itensAtivosLista.length;
  const itensFiscaisPendentesCount = itensAtivosLista.filter((it) => itemFiscalPendente(it)).length;
  const fiscalPendenciasTotal = itensFiscaisPendentesCount + itensSemVinculo;
  const fiscalConcluido =
    Boolean(dados) && totalAtivos > 0 && fiscalPendenciasTotal === 0;
  const financeiroGerado = Boolean(dados?.financeiro?.financeiro_gerado);
  const statusDerivadoPorItem = useMemo(() => {
    const mapa: Record<number, ReturnType<typeof derivarStatusItemConferencia>> = {};
    const resumoQuant = dados?.resumo_pedido?.resumo_quantitativo;
    for (const it of dados?.itens ?? []) {
      const dec = decisoesFiscais[it.id] ?? null;
      const sit = resolverSituacaoDecisaoFiscal(dec, estoqueJaAplicado);
      const qtdPedido = extrairQtdPedidoItem(it, resumoQuant);
      mapa[it.id] = derivarStatusItemConferencia({
        produtoId: it.produto_id,
        situacaoFiscal: sit,
        pedidoVinculado: Boolean(it.item_pedido_compra_id),
        qtdRecebida: Number(it.quantidade_nf || 0),
        qtdPedido,
        ignorado: it.status === 'IGNORADO',
      });
    }
    return mapa;
  }, [dados?.itens, dados?.resumo_pedido?.resumo_quantitativo, decisoesFiscais, estoqueJaAplicado]);

  const resumoStatusDerivado = useMemo(
    () =>
      resumirStatusDerivados(
        itensAtivosLista.map((it) => statusDerivadoPorItem[it.id]).filter(Boolean),
      ),
    [itensAtivosLista, statusDerivadoPorItem],
  );
  const temPendenciaBloqueanteDerivada = resumoStatusDerivado.bloqueantes > 0;
  const estoquePendenciasDetalhamento = useMemo(
    () =>
      itensAtivosLista.filter((it) => {
        const prod = it.produto_id ? produtosMap.get(it.produto_id) ?? null : null;
        return calcularPendenciasEstoqueItem(it, prod).temPendenciaCritica;
      }).length,
    [itensAtivosLista, produtosMap],
  );

  const { itensRevisados, alertasFiscaisLista, estoquePronto, motivoEstoque } = useMemo(() => {
    let revisados = 0;
    const alertas: string[] = [];
    itensAtivosLista.forEach((it, idx) => {
      const dec = decisoesFiscais[it.id] ?? null;
      const sit = resolverSituacaoDecisaoFiscal(dec, estoqueJaAplicado);
      if (sit === 'CONFIRMADO' || sit === 'AJUSTADO' || sit === 'BLOQUEADO_ESTOQUE') {
        revisados += 1;
      }
      const motivos: string[] = [];
      if (sit === 'REVISAO_NECESSARIA') {
        motivos.push(dec?.situacao_atual?.motivo_revisao || 'Revisão fiscal necessária');
      }
      if ((dec?.ambiguidade?.length ?? 0) > 0) {
        motivos.push('Regras conflitantes');
      }
      if (dec?.situacao_atual?.motivo && sit === 'PENDENTE_DECISAO' && dec.situacao_atual.motivo !== 'REGRAS_EMPATADAS_COM_VALORES_DIFERENTES') {
        motivos.push(dec.situacao_atual.motivo);
      }
      if (!dec && it.resultado_fiscal?.status === 'BLOQUEADO') {
        motivos.push('Bloqueado fiscalmente');
      }
      if (motivos.length > 0) {
        alertas.push(`Item ${idx + 1}: ${motivos.join(' · ')}`);
      }
    });

    let pronto = true;
    let motivo = 'Todos os pré-requisitos atendidos';
    if (estoqueJaAplicado) {
      pronto = true;
      motivo = dados?.estoque_aplicado_em
        ? `Estoque aplicado em ${new Date(dados.estoque_aplicado_em).toLocaleDateString('pt-BR')}`
        : 'Estoque físico já aplicado';
    } else if (itensSemVinculo > 0) {
      pronto = false;
      motivo = itensSemVinculo === 1 ? 'Sem produto vinculado (1 item)' : `Sem produto vinculado (${itensSemVinculo} itens)`;
    } else if (itensFiscaisPendentesCount > 0) {
      pronto = false;
      motivo = 'Decisão fiscal pendente';
    } else if (!dados?.data_entrada) {
      pronto = false;
      motivo = 'Informe a data de entrada da NF-e';
    } else if ((dados?.resumo_elegibilidade_estoque?.bloqueados ?? 0) > 0) {
      pronto = false;
      motivo = `${dados?.resumo_elegibilidade_estoque?.bloqueados} item(ns) bloqueado(s) no checklist`;
    }

    return {
      itensRevisados: revisados,
      alertasFiscaisLista: alertas,
      estoquePronto: pronto,
      motivoEstoque: motivo,
    };
  }, [
    itensAtivosLista,
    decisoesFiscais,
    estoqueJaAplicado,
    dados?.estoque_aplicado_em,
    dados?.data_entrada,
    dados?.resumo_elegibilidade_estoque?.bloqueados,
    itensSemVinculo,
    itensFiscaisPendentesCount,
  ]);

  /**
   * O banner é âncora, não um segundo jogo de botões: os controles reais de fornecedor já
   * vivem no bloco autocontido `FornecedorEntradaAcoes` (que abre os próprios modais), e
   * duplicá-lo no topo criaria exatamente a ambiguidade que esta fase quer eliminar.
   */
  const rolarParaAncora = (id: string) => {
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  };

  const irParaPendenciasDashboard = () => {
    setSidebarMobileAberta(false);
    setFiltroItens('pendencias');
    setBuscaTexto('');
    if (primeiroItemFiscalPendente) {
      const itemId = primeiroItemFiscalPendente.id;
      setExpandirItemToken((prev) => ({ ...prev, [itemId]: (prev[itemId] ?? 0) + 1 }));
      window.setTimeout(() => rolarParaAncora(`item-conferencia-${itemId}`), 60);
      return;
    }
    rolarParaAncora('zona-fiscal');
  };

  const navegarEtapaStepper = (etapa: CockpitEtapaId) => {
    if (etapa === 'recepcao') {
      if (window.innerWidth < 1024) {
        setSidebarMobileAberta(true);
      } else {
        rolarParaAncora(pendenciaFornecedor ? 'conferencia-fornecedor-acoes' : 'zona-recepcao');
      }
      return;
    }
    if (etapa === 'fiscal') {
      irParaPendenciasDashboard();
      return;
    }
    if (etapa === 'estoque') {
      rolarParaAncora(fiscalConcluido ? 'zona-estoque' : 'zona-fiscal');
      return;
    }
    if (window.innerWidth < 1024) {
      setSidebarMobileAberta(true);
    } else {
      rolarParaAncora('zona-financeiro');
    }
  };

  const conteudo = (
    <>
      {erro && <div className="text-destructive text-sm mb-3 whitespace-pre-line">{erro}</div>}
      {carregandoConferencia ? <p className="text-sm text-muted-foreground">Carregando conferência...</p> : null}
      {conferenciaCarregada && !chegadaDesatualizada && estadoChegada && !estadoChegada.iniciada ? (
        estadoChegada.pode_registrar_chegada ? (
          <div className="erp-card p-4 mb-4 space-y-2">
            <p className="text-sm">A chegada desta nota ainda não foi registrada.</p>
            <label className="block text-sm">
              Finalidade da Operação
              <select
                className="erp-input w-full mt-1"
                value={finalidadeEntrada}
                onChange={(event) => setFinalidadeEntrada(event.target.value as FinalidadeEntrada)}
                disabled={busy}
              >
                {FINALIDADES_ENTRADA.map((opcao) => (
                  <option key={opcao.value} value={opcao.value}>{opcao.label}</option>
                ))}
              </select>
            </label>
            <button type="button" className="erp-btn-primary" onClick={() => void registrarChegada()} disabled={busy}>
              {estadoChegada.conferencia ? 'Registrar chegada' : 'Iniciar conferência'}
            </button>
          </div>
        ) : (
          <p className="text-xs text-muted-foreground mb-4">
            Chegada não registrada — documento anterior ao controle de chegada.
          </p>
        )
      ) : null}
      {!dados && !carregandoConferencia ? (
        !embedded ? (
          <button type="button" className="erp-btn-outline" onClick={() => navigate('/nfe-entrada-historica-importada')}>
            Voltar
          </button>
        ) : onClose ? (
          <button type="button" className="erp-btn-outline" onClick={onClose}>Fechar</button>
        ) : null
      ) : null}
      {dados ? (() => {
      const sidebarConteudo = (
        <SidebarWidgets
          nfId={nfId}
          dados={dados}
          finalidadeLabel={finalidadeRegistrada?.label}
          busy={busy}
          estoqueJaAplicado={estoqueJaAplicado}
          estoquePronto={estoquePronto}
          motivoEstoque={motivoEstoque}
          estoquePendenciasDetalhamento={estoquePendenciasDetalhamento}
          resumoStatusDerivado={resumoStatusDerivado}
          temPendenciaFiscal={temPendenciaFiscal}
          itensRevisados={itensRevisados}
          totalAtivos={totalAtivos}
          candidatosPedido={candidatosPedido}
          erroCandidatos={erroCandidatos}
          pedidoSelecionado={pedidoSelecionado}
          autoPreselecionado={
            autoPreselecionadoId != null && autoPreselecionadoId === dados.pedido_compra_id
          }
          onChangeDataEntrada={(val) => acoes.patchDados({ data_entrada: val })}
          onSelectPedido={selecionarPedidoCompraManual}
          onDesvincularPedido={desvincularPedidoCompra}
          onVincularFornecedor={async (fornecedorId) => {
            const res = await nfeEntradaConferenciaService.vincularFornecedor(nfId, fornecedorId);
            if (!ativoRef.current) return;
            acoes.setDados(res.conferencia);
            await carregarCandidatos();
          }}
          onCadastrarFornecedor={async (payload) => {
            const res = await nfeEntradaConferenciaService.cadastrarVincularFornecedor(nfId, payload);
            if (!ativoRef.current) return;
            acoes.setDados(res.conferencia);
            await carregarCandidatos();
          }}
          onIrParaPendentes={irParaPendenciasDashboard}
          onGerarFinanceiro={() => financeiroBlocoRef.current?.abrir()}
          onResolverDivergencia={setDivergenciaModal}
        />
      );
      return (
      <>
      {/* Cockpit Operacional em 3 Zonas Fixas (Spec E) */}
      <div
        data-testid="cockpit-conferencia"
        className="grid grid-cols-1 lg:grid-cols-[280px_1fr] lg:grid-rows-[80px_1fr] rounded-lg border border-border bg-background min-h-[calc(100vh-11rem)]"
      >
        {/* Zona 1 — Header Executivo (sticky top-0 z-50, 80px) */}
        <header
          data-testid="cockpit-header"
          className="lg:col-span-2 sticky top-0 z-50 min-h-[80px] lg:h-[80px] bg-background/95 backdrop-blur-sm border-b border-border px-3 py-2 flex flex-wrap lg:flex-nowrap items-center justify-between gap-2.5"
        >
          <div className="flex items-center gap-2 min-w-0">
            <button
              type="button"
              className="lg:hidden erp-btn-outline erp-btn-sm px-2 py-1.5"
              aria-label="Abrir painel contextual"
              data-testid="btn-abrir-sidebar-mobile"
              onClick={() => setSidebarMobileAberta(true)}
            >
              <Menu className="h-4 w-4" />
            </button>
            <ConferenceStepper
              recepcaoConcluida={recepcaoConcluida}
              recepcaoPendencias={recepcaoPendencias}
              fiscalConcluido={fiscalConcluido}
              fiscalPendencias={fiscalPendenciasTotal}
              estoqueAplicado={estoqueJaAplicado}
              estoquePendencias={estoquePendenciasDetalhamento}
              financeiroGerado={financeiroGerado}
              onSelectEtapa={navegarEtapaStepper}
            />
          </div>
          <div className="w-full lg:w-auto lg:min-w-[420px] lg:max-w-[540px]">
            <ExecutiveKpis
              itensRevisados={itensRevisados}
              totalAtivos={totalAtivos}
              temPendenteDecisao={temPendenciaFiscal}
              alertasFiscais={alertasFiscaisLista}
              estoqueAplicado={estoqueJaAplicado}
              estoquePronto={estoquePronto}
              motivoEstoque={motivoEstoque}
              valorTotalNf={dados.valor_total || 0}
            />
          </div>
        </header>

        {/* Zona 2 — Sidebar Contextual (280px desktop; Drawer <lg) */}
        <aside
          data-testid="cockpit-sidebar-desktop"
          className="hidden lg:block w-[280px] overflow-y-auto border-r border-border bg-muted/10 p-3 max-h-[calc(100vh-16rem)]"
        >
          {sidebarConteudo}
        </aside>

        <Sheet open={sidebarMobileAberta} onOpenChange={setSidebarMobileAberta}>
          <SheetContent
            side="left"
            className="w-[300px] sm:w-[320px] p-4 overflow-y-auto"
            data-testid="cockpit-sidebar-drawer"
          >
            <SheetHeader className="mb-3 text-left">
              <SheetTitle className="text-sm">Contexto da Conferência</SheetTitle>
            </SheetHeader>
            {sidebarConteudo}
          </SheetContent>
        </Sheet>

        {/* Zona 3 — Área de Trabalho */}
        <main
          data-testid="cockpit-main"
          className="flex-1 min-w-0 flex flex-col overflow-hidden"
        >
          {/* Toolbar Superior */}
          <div
            id="zona-fiscal"
            className="flex flex-wrap items-center justify-between gap-2 border-b border-border/70 bg-muted/20 px-3 py-2"
          >
            <div className="flex flex-wrap items-center gap-2 min-w-0 flex-1">
              <div
                className="inline-flex rounded-md border border-border bg-background p-0.5 shadow-sm"
                role="group"
                aria-label="Filtrar itens"
              >
                <button
                  type="button"
                  data-testid="filtro-itens-todas"
                  className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                    filtroItens === 'todas'
                      ? 'bg-primary text-primary-foreground'
                      : 'text-muted-foreground hover:text-foreground'
                  }`}
                  aria-pressed={filtroItens === 'todas'}
                  onClick={() => setFiltroItens('todas')}
                >
                  Todas
                </button>
                <button
                  type="button"
                  data-testid="filtro-itens-pendencias"
                  className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                    filtroItens === 'pendencias'
                      ? 'bg-primary text-primary-foreground'
                      : 'text-muted-foreground hover:text-foreground'
                  }`}
                  aria-pressed={filtroItens === 'pendencias'}
                  onClick={() => setFiltroItens('pendencias')}
                >
                  Pendências
                  {fiscalPendenciasTotal > 0 ? ` (${fiscalPendenciasTotal})` : ''}
                </button>
                <button
                  type="button"
                  data-testid="filtro-itens-confirmadas"
                  className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                    filtroItens === 'confirmadas'
                      ? 'bg-primary text-primary-foreground'
                      : 'text-muted-foreground hover:text-foreground'
                  }`}
                  aria-pressed={filtroItens === 'confirmadas'}
                  onClick={() => setFiltroItens('confirmadas')}
                >
                  Confirmadas
                </button>
              </div>

              <div className="relative flex-1 min-w-[160px] max-w-xs">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
                <input
                  type="search"
                  value={buscaTexto}
                  onChange={(e) => setBuscaTexto(e.target.value)}
                  placeholder="Buscar SKU, descrição, NCM..."
                  aria-label="Buscar itens da conferência"
                  data-testid="busca-itens-conferencia"
                  className="erp-input h-8 w-full pl-8 text-xs"
                />
              </div>

              <button
                type="button"
                className={`rounded-md border px-2.5 py-1 text-xs transition-colors ${
                  modoTecnico
                    ? 'border-primary/40 bg-primary/10 text-foreground'
                    : 'border-transparent text-muted-foreground hover:border-border hover:bg-background'
                }`}
                aria-pressed={modoTecnico}
                onClick={() => setModoTecnico((v) => !v)}
              >
                {modoTecnico ? 'Ocultar detalhes técnicos' : 'Detalhes técnicos'}
              </button>
            </div>

            <p className="text-[11px] text-muted-foreground tabular-nums shrink-0">
              {itensVisiveis.length === 0
                ? 'Nenhum item exibido'
                : `${itensVisiveis.length} de ${dados.itens.length} linhas`}
            </p>
          </div>

          {/* Lista de Itens com scroll próprio */}
          <div
            id="conferencia-itens"
            data-cockpit-scroll="true"
            className="flex-1 overflow-y-auto p-3 space-y-3 max-h-[calc(100vh-22rem)]"
          >
            {avisoPedido ? (
              <div className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-800 dark:border-amber-800 dark:bg-amber-950/30 dark:text-amber-200">
                {avisoPedido}
              </div>
            ) : null}
            {temPendenciaConferencia ? (
              <div
                role="alert"
                data-testid="banner-pendencias-conferencia"
                className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2.5 text-amber-800"
              >
                <p className="text-xs font-semibold">
                  Atenção: Existem pendências que impedem a finalização segura.
                </p>
                <ul className="mt-1.5 space-y-1.5 text-xs">
                  {pendenciaFornecedor ? (
                    <li className="flex flex-wrap items-center gap-2">
                      <span>Fornecedor não identificado nesta nota de entrada.</span>
                      <button
                        type="button"
                        data-testid="banner-ancora-fornecedor"
                        className="erp-btn-outline erp-btn-sm border-amber-300 bg-white/70"
                        onClick={() => navegarEtapaStepper('recepcao')}
                      >
                        Cadastrar ou vincular fornecedor
                      </button>
                    </li>
                  ) : null}
                  {itensSemVinculo > 0 ? (
                    <li className="flex flex-wrap items-center gap-2">
                      <span>
                        {itensSemVinculo === 1
                          ? '1 item sem vínculo com o produto.'
                          : `${itensSemVinculo} itens sem vínculo com o produto.`}
                      </span>
                      <button
                        type="button"
                        data-testid="banner-ancora-itens"
                        className="erp-btn-outline erp-btn-sm border-amber-300 bg-white/70"
                        onClick={() => rolarParaAncora('conferencia-itens')}
                      >
                        Ver as linhas
                      </button>
                    </li>
                  ) : null}
                </ul>
              </div>
            ) : null}

            <VirtualConferenciaItemList
              items={itensVisiveis}
              pinnedItemIds={pinnedItemIds}
              renderItem={(it) => {
              const idxOriginal = (dados?.itens ?? []).findIndex((x) => x.id === it.id);
              const numItem = idxOriginal >= 0 ? idxOriginal + 1 : '—';
              const decisaoItem = decisoesFiscais[it.id] ?? null;
              const situacaoItem = resolverSituacaoDecisaoFiscal(decisaoItem, estoqueJaAplicado);
              const pendenteFiscal = itemFiscalPendente(it);
              const motivoRevisaoItem = decisaoItem?.situacao_atual?.motivo_revisao || '';
              const pendenciaCriticaFiscal =
                situacaoItem === 'REVISAO_NECESSARIA' || (decisaoItem?.ambiguidade?.length ?? 0) > 0;
              const produtoItem = it.produto_id ? produtosMap.get(it.produto_id) ?? null : null;
              const pendenciaEstoqueItem = calcularPendenciasEstoqueItem(it, produtoItem);
              const statusDerivadoItem = statusDerivadoPorItem[it.id] ?? derivarStatusItemConferencia({
                produtoId: it.produto_id,
                situacaoFiscal: situacaoItem,
                pedidoVinculado: Boolean(it.item_pedido_compra_id),
                qtdRecebida: Number(it.quantidade_nf || 0),
                qtdPedido: extrairQtdPedidoItem(it, dados?.resumo_pedido?.resumo_quantitativo),
                ignorado: it.status === 'IGNORADO',
              });
              const resumoChave = extrairResumoChaveFiscal(decisaoItem);
              return (
              <ItemConferenciaCompacto
                key={it.id}
                id={`item-conferencia-${it.id}`}
                forceOpenToken={expandirItemToken[it.id]}
                className={`border-b border-border border-b-border hover:bg-muted/50 ${
                  statusDerivadoItem.codigo === 'PENDENTE_PRODUTO'
                    ? 'border-l-4 border-red-500 bg-red-50/20 dark:bg-red-950/10'
                    : pendenteFiscal
                      ? 'border-l-4 border-amber-500 bg-amber-50/30 dark:bg-amber-950/10'
                      : ''
                }`}
                resumo={(
                  <>
                    <StatusDerivadoBadge
                      status={statusDerivadoItem}
                      testId={`resumo-status-derivado-${it.id}`}
                      compact
                    />
                    <span
                      className={badgeClassSituacaoDecisaoFiscal(situacaoItem)}
                      title={tooltipSituacaoDecisaoFiscal(situacaoItem, motivoRevisaoItem)}
                      data-testid={`resumo-situacao-fiscal-${it.id}`}
                    >
                      {labelSituacaoDecisaoFiscal(situacaoItem)}
                    </span>
                    <span className="min-w-0 flex-1 truncate">
                      Item {numItem} · {it.dados_nf?.descricao_fornecedor || '—'}
                    </span>
                    <span className="font-mono text-xs">
                      {it.dados_nf?.codigo_fornecedor || '—'}
                      {modoTecnico ? <> · CFOP {it.dados_nf?.cfop || '—'} · NCM {it.dados_nf?.ncm || '—'}</> : null}
                      {' · '}{Number(it.quantidade_nf || 0).toFixed(3)} {it.unidade_nf}
                    </span>
                  </>
                )}
              >
                <ItemConferenciaDetalhesTabs
                  itemId={it.id}
                  situacaoFiscal={situacaoItem}
                  motivoRevisao={motivoRevisaoItem}
                  pendenciaCriticaFiscal={pendenciaCriticaFiscal}
                  pendenciaCriticaEstoque={pendenciaEstoqueItem.temPendenciaCritica}
                  statusDerivado={statusDerivadoItem}
                  forcarAbaFiscalToken={expandirItemToken[it.id] ?? 0}
                  modoTecnico={modoTecnico}
                  resumoChave={resumoChave}
                  origemResumo={(
                    <div className="space-y-2.5 text-xs">
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                        <div>
                          <div className="text-[10px] uppercase text-muted-foreground">Item / Pedido</div>
                          <div className="flex items-center gap-2 mt-0.5">
                            <span className="font-mono font-semibold">#{numItem}</span>
                            {it.item_pedido_compra_id ? (
                              <span className="erp-badge-success text-[10px] w-fit">Com pedido</span>
                            ) : (
                              <span className="erp-badge-warning text-[10px] w-fit">Sem pedido</span>
                            )}
                          </div>
                        </div>
                        <div>
                          <div className="text-[10px] uppercase text-muted-foreground">Fornecedor (XML)</div>
                          <div className="font-mono">{it.dados_nf?.codigo_fornecedor || '—'}</div>
                          <div className="text-muted-foreground truncate" title={it.dados_nf?.descricao_fornecedor || ''}>
                            {it.dados_nf?.descricao_fornecedor || '—'}
                          </div>
                        </div>
                        <div>
                          <div className="text-[10px] uppercase text-muted-foreground">Quantidade NF</div>
                          <div className="font-mono">
                            {Number(it.quantidade_nf || 0).toFixed(3)} {it.unidade_nf}
                          </div>
                        </div>
                      </div>
                      {(it.divergencias?.length ?? 0) > 0 ? (
                        <div
                          data-testid={`resumo-divergencias-item-${it.id}`}
                          className="flex flex-wrap items-center justify-between gap-2 rounded border border-amber-300/80 bg-amber-50/70 px-2.5 py-2 text-amber-950 dark:border-amber-800 dark:bg-amber-950/35 dark:text-amber-100"
                        >
                          <div className="space-y-0.5 min-w-0 flex-1">
                            <div className="text-[10px] font-semibold uppercase tracking-wide">
                              Divergência detectada neste item
                            </div>
                            <div className="text-xs">
                              {it.divergencias!.map((d) => labelDivergenciaConferencia(d)).join(' · ')}
                            </div>
                          </div>
                          {!estoqueJaAplicado ? (
                            <button
                              type="button"
                              data-testid={`btn-resolver-divergencia-item-${it.id}`}
                              onClick={() =>
                                setDivergenciaModal({
                                  chave: `item-${it.id}`,
                                  titulo: `Item ${numItem} · ${it.dados_nf?.codigo_fornecedor || 'NF'}`,
                                  descricao: it.divergencias!
                                    .map((d) => labelDivergenciaConferencia(d))
                                    .join(' · '),
                                })
                              }
                              className="erp-btn-outline erp-btn-sm border-amber-400 bg-white/80 text-amber-900 hover:bg-amber-100 shrink-0"
                            >
                              Resolver
                            </button>
                          ) : null}
                        </div>
                      ) : null}
                    </div>
                  )}
                  conteudoFiscal={(
                    <>
                      <FiscalDecisaoGrid
                        itemId={it.id}
                        numeroItem={numItem}
                        dados={decisaoItem}
                        carregando={Boolean(decisoesCarregando[it.id])}
                        erro={decisoesErro[it.id] || ''}
                        defaultExpanded={false}
                        onConfirmado={(payload) => handleDecisaoFiscalConfirmada(it.id, payload)}
                        onRecarregar={() => void carregarDecisaoItem(it.id)}
                        onAbrirHistorico={() => setFiscalHistoricoItem({ id: it.id, numero: numItem })}
                      />
                      {decisaoItem?.situacao_atual?.motivo === 'REGRA_NAO_ENCONTRADA' ? (
                        <Link
                          to={buildCriarRegraFiscalEntradaUrl(it.resultado_fiscal, dados?.resumo_fiscal)}
                          className="text-primary underline block truncate text-xs"
                          title="Abrir cadastro de regra fiscal de entrada"
                        >
                          {modoTecnico ? 'Criar regra fiscal de entrada' : 'Criar regra fiscal'}
                        </Link>
                      ) : null}
                    </>
                  )}
                  conteudoErp={(
                    <div className="min-w-0 space-y-3">
                <section className="min-w-0 space-y-3">
                  <h3 className="text-xs font-medium uppercase tracking-wide">Vínculo ERP / Estoque</h3>
                <div className="min-w-0">
                  {(() => {
                    const rf = it.resultado_fiscal;
                    return (
                      <div className="space-y-2 text-[10px]">
                        {modoTecnico && rf?.movimenta_estoque ? (
                          <span className="erp-badge-info text-[9px]">Mov. estoque</span>
                        ) : null}
                        {modoTecnico && rf?.exige_certificado_fornecedor ? (
                          <span className="erp-badge-warning text-[9px]">Cert. fornec.</span>
                        ) : null}
                        {modoTecnico && rf?.tem_reforma_configurada ? (
                          <span
                            className="erp-badge-secondary text-[9px]"
                            title="Reforma Tributária configurada na regra (sem comparação automática nesta fase)"
                          >
                            Reforma configurada
                          </span>
                        ) : null}
                        {it.estoque_status &&
                        (modoTecnico ||
                          it.estoque_status === 'BLOQUEADO' ||
                          it.estoque_status === 'APTO_COM_ALERTA') ? (
                          <div className="pt-1 border-t border-border/50 space-y-0.5">
                            <span
                              className={`${badgeClassElegibilidadeEstoque(it.estoque_status || 'NAO_MOVIMENTA')} inline-block`}
                              title={`Estoque: ${labelElegibilidadeEstoque(it.estoque_status || 'NAO_MOVIMENTA')}`}
                            >
                              Estoque: {(() => {
                              const status = it.estoque_status || 'NAO_MOVIMENTA';
                              let label = labelElegibilidadeEstoque(status);
                              if (status === 'BLOQUEADO' && !it.produto_id) label = `${label} — sem produto`;
                              return label;
                            })()}
                            </span>
                            {(() => {
                              const q = dados?.resumo_pedido?.resumo_quantitativo?.find(
                                (r) => r.item_pedido_id === it.item_pedido_compra_id
                              )?.status_quantitativo;
                              if (!q) return null;
                              if (q === 'completo') return <span className="text-emerald-600 inline-block mr-1 mb-1">Pedido: completo</span>;
                              if (q === 'parcial') return <span className="text-amber-700 inline-block mr-1 mb-1">Pedido: parcial</span>;
                              if (q === 'excedente') return <span className="text-destructive inline-block mr-1 mb-1">Pedido: excedente</span>;
                              if (q === 'nao_vinculado') return <span className="text-muted-foreground inline-block mr-1 mb-1">Pedido: nao_vinculado</span>;
                              return <span className="text-emerald-600 inline-block mr-1 mb-1">Pedido: {q}</span>;
                            })()}
                            {((modoTecnico || it.estoque_status === 'BLOQUEADO') &&
                              (it.elegibilidade_estoque.mensagens || []).length > 0) ? (
                              <p
                                className="text-[9px] text-muted-foreground line-clamp-3"
                                title={it.elegibilidade_estoque.mensagens.join(' ')}
                              >
                                {it.elegibilidade_estoque.mensagens[0]}
                              </p>
                            ) : null}
                            {it.produto_id &&
                            (it.estoque_status === 'APTO' ||
                              it.estoque_status === 'APTO_COM_ALERTA') &&
                            dados?.status === 'PREPARADA' ? (
                              <AtenderVendasPendentesBlock
                                itemConferenciaId={it.id}
                                onVinculado={() => void acoes.load(nfId)}
                              />
                            ) : null}
                          </div>
                        ) : null}
                        {modoTecnico
                          ? (it.vinculos_atendimento ?? []).map((v) => (
                              <span key={v.linha_id} className="erp-badge-info text-[9px] inline-block mt-1">
                                Atende NF saída {v.numero_nf_saida}
                              </span>
                            ))
                          : null}
                      </div>
                    );
                  })()}
                </div>
                <div>
                  {dados?.pedido_compra_id && pedidoSelecionado ? (
                    <label className="mb-1 block text-xs font-medium" htmlFor={`${camposId}-pedido-${it.id}`}>
                      Linha do pedido
                    </label>
                  ) : (
                    <h4 className="mb-1 text-xs font-medium">Linha do pedido</h4>
                  )}
                  {dados?.pedido_compra_id && pedidoSelecionado ? (
                    <div className="space-y-1 min-w-0 sm:min-w-[280px] w-full">
                      {(() => {
                        const melhor = (it.sugestoes_item_pedido || [])[0];
                        const podeSugerir =
                          !it.item_pedido_compra_id &&
                          Boolean(melhor) &&
                          (melhor?.score ?? 0) >= SCORE_SUGESTAO_ITEM_PEDIDO_ALTO;
                        return podeSugerir ? (
                          <div className="text-xs text-muted-foreground">
                            <span>Sugestão: {labelSugestaoItemPedidoCurta(melhor)}</span>
                            <button
                              type="button"
                              className="erp-btn-outline erp-btn-sm ml-2 mt-1"
                              onClick={() => vincularItemPedido(it, melhor.id)}
                            >
                              Aplicar sugestão
                            </button>
                          </div>
                        ) : null;
                      })()}
                      {!it.item_pedido_compra_id && it.status !== 'IGNORADO' ? (
                        <p className="text-[10px] text-amber-700 dark:text-amber-300">
                          Linha ainda sem vínculo com o pedido.
                        </p>
                      ) : null}
                      <select
                        id={`${camposId}-pedido-${it.id}`}
                        className="erp-select w-full"
                        value={it.item_pedido_compra_id ?? ''}
                        onChange={(e) =>
                          vincularItemPedido(it, e.target.value ? Number(e.target.value) : null)
                        }
                      >
                        <option value="">Sem vínculo com pedido</option>
                        {(it.sugestoes_item_pedido || []).map((s) => (
                          <option key={`sug-pc-${s.id}`} value={s.id}>
                            ★ {labelSugestaoItemPedidoCurta(s)} · {Number(s.quantidade).toFixed(3)}{' '}
                            {s.unidade} · R$ {Number(s.valor_unitario).toFixed(2)}
                          </option>
                        ))}
                        {pedidoSelecionado.itens
                          .filter((ipc) => !(it.sugestoes_item_pedido || []).some((s) => s.id === ipc.id))
                          .map((ipc) => (
                            <option key={ipc.id} value={ipc.id}>
                              {labelItemPedidoCompraOption(ipc, produtosMap.get(ipc.produto_id)?.codigo_completo)}
                            </option>
                          ))}
                      </select>
                    </div>
                  ) : (
                    <span className="erp-badge-warning text-[10px]">Sem pedido</span>
                  )}
                </div>
                <div className="min-w-0">
                  <h4 className="mb-1 text-xs font-medium">Produto (estoque)</h4>
                  <div className="space-y-1 [&_input]:mt-0 [&_input]:h-8 [&_input]:text-xs [&_.erp-btn-outline]:text-[10px] [&_.erp-btn-outline]:py-0.5 [&_.erp-btn-outline]:mt-1">
                    {it.produto_sugerido && !it.produto_id && !sugestoesCorrelacaoIgnoradas.has(it.id) ? (
                      <div className="rounded border border-amber-300/80 bg-amber-50 px-2 py-1.5 text-[10px] text-amber-950 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-100">
                        <div className="font-medium">Sugestão pelo histórico deste fornecedor</div>
                        <div className="truncate" title={`${it.produto_sugerido.codigo} · ${it.produto_sugerido.descricao}`}>
                          {it.produto_sugerido.codigo} · {it.produto_sugerido.descricao}
                        </div>
                        <div className="mt-1 flex flex-wrap gap-1">
                          <button
                            type="button"
                            className="erp-btn-outline erp-btn-sm border-amber-400 text-[10px]"
                            onClick={() => {
                              const sug = it.produto_sugerido!;
                              const stub = {
                                id: sug.id,
                                codigo_completo: sug.codigo,
                                descricao: sug.descricao,
                              } as Produto;
                              acoes.upsertProdutoCache(stub);
                              acoes.updateItem(it.id, { produto_id: sug.id });
                            }}
                          >
                            Usar
                          </button>
                          <button
                            type="button"
                            className="erp-btn-outline erp-btn-sm text-[10px]"
                            onClick={() => {
                              setSugestoesCorrelacaoIgnoradas((prev) => new Set(prev).add(it.id));
                            }}
                          >
                            Ignorar
                          </button>
                        </div>
                      </div>
                    ) : null}
                    {(it.sugestoes_produto || []).length > 0 && !it.produto_id ? (
                      <div className="flex flex-wrap gap-1">
                        {(it.sugestoes_produto || []).slice(0, 3).map((s) => (
                          <button
                            key={`sug-prod-${s.id}`}
                            type="button"
                            className="erp-btn-outline erp-btn-sm text-[10px] max-w-full truncate"
                            title={`${s.codigo} · ${s.descricao}`}
                            onClick={() => {
                              const stub = {
                                id: s.id,
                                codigo_completo: s.codigo,
                                descricao: s.descricao,
                              } as Produto;
                              acoes.upsertProdutoCache(stub);
                              acoes.updateItem(it.id, { produto_id: s.id });
                            }}
                          >
                            ★ {s.codigo}
                          </button>
                        ))}
                      </div>
                    ) : null}
                    <AsyncAutocomplete<Produto>
                      value={it.produto_id ?? null}
                      selectedOption={it.produto_id ? produtoCache.get(it.produto_id) ?? null : null}
                      placeholder="Buscar produto (código ou descrição)..."
                      minChars={2}
                      limit={40}
                      search={buscarProdutos}
                      getOptionValue={(p) => p.id}
                      getOptionLabel={labelProdutoLinhaConferencia}
                      listBoxClassName="absolute z-50 mt-1 max-h-72 min-w-[min(100%,22rem)] w-max max-w-[min(100vw-2rem,32rem)] overflow-auto rounded-md border border-border bg-background shadow"
                      renderOption={(p) => (
                        <div className="space-y-0.5 py-0.5 text-left">
                          <div className="font-medium text-foreground break-words">
                            {(p.codigo_completo || '').trim() || '—'}
                          </div>
                          <div className="text-muted-foreground break-words text-xs">{p.descricao}</div>
                        </div>
                      )}
                      onChange={(val, opt) => {
                        if (opt) {
                          acoes.upsertProdutoCache(opt);
                        }
                        acoes.updateItem(it.id, { produto_id: val != null ? Number(val) : null });
                      }}
                    />
                    {deveExibirBlocoAlocarEntradaVenda(it) ? (
                      <AlocarEntradaParaVendaBlock
                        itemConferenciaId={it.id}
                        produtoId={it.produto_id}
                        onAtualizado={() => void acoes.load(nfId)}
                      />
                    ) : deveOrientarVincularProdutoParaAlocacao(it) ? (
                      <p className="text-[9px] text-muted-foreground pt-1">
                        Vincule o produto interno para alocar esta entrada a um Pedido de Venda.
                      </p>
                    ) : null}
                  </div>
                </div>
                <div className="min-w-0">
                  <CorridaEquivalenciaBloco
                    item={it}
                    produto={produtoItem}
                    disabled={estoqueJaAplicado}
                    onChangeCorrida={(corrida) => acoes.updateItem(it.id, { corrida })}
                    onChangeLote={(lote) => acoes.updateItem(it.id, { lote })}
                    onSaveSplits={(corridas_split) =>
                      acoes.updateItem(it.id, { corridas_split, corrida: '', lote: '' })
                    }
                    onSaveEquivalencias={(equivalencias) =>
                      acoes.updateItem(it.id, { equivalencias })
                    }
                  />
                </div>
                <div>
                  <h4 className="mb-1 text-xs font-medium">{modoTecnico ? 'Estoque calculado' : 'Conversão'}</h4>
                  {it.status === 'IGNORADO' ? (
                    <span className="text-xs text-muted-foreground">—</span>
                  ) : (
                    <div className="space-y-1 text-xs">
                      <div className="font-mono text-foreground">
                        {Number(it.quantidade_estoque_calculada || 0).toFixed(3)}{' '}
                        {it.unidade_estoque_calculada || produtoItem?.unidade_estoque_efetiva || '—'}
                        {Number(it.peso_total_kg || 0) > 0
                          ? ` · ${Number(it.peso_total_kg).toFixed(3)} kg`
                          : ''}
                      </div>
                      {(it.estoque_barras?.length ?? 0) > 0 ? (
                        <div className="mt-1 space-y-0.5 rounded border border-border/60 bg-muted/30 p-1.5">
                          <div className="text-[10px] font-medium text-muted-foreground">
                            Barras geradas ({it.estoque_barras!.length})
                          </div>
                          {it.estoque_barras!.map((barra) => (
                            <div key={barra.id} className="text-[10px] text-muted-foreground">
                              <span className="font-mono">{barra.codigo_interno_barra}</span>
                              {' · '}
                              {Number(barra.comprimento_original_m).toFixed(3)} M orig.
                              {' · saldo '}
                              {Number(barra.saldo_m).toFixed(3)} M
                              {' · '}
                              {barra.status}
                              {barra.nf_numero ? ` · NF ${barra.nf_numero}` : ''}
                            </div>
                          ))}
                        </div>
                      ) : null}
                    </div>
                  )}
                  {it.divergencias?.length ? (
                    <div className="text-xs text-amber-600 mt-1 space-y-0.5">
                      {it.divergencias.map((d) => (
                        <div key={d}>{labelDivergenciaConferencia(d)}</div>
                      ))}
                    </div>
                  ) : null}
                  {it.alertas?.length ? <div className="text-xs text-destructive">{it.alertas.join(', ')}</div> : null}
                </div>
                </section>
                    </div>
                  )}
                  conteudoTecnico={(
                    <div className="space-y-3 text-xs">
                      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 rounded-md border border-border/70 bg-muted/20 p-3 font-mono text-[11px]">
                        <div>
                          <div className="text-[10px] uppercase text-muted-foreground font-sans">Item ID</div>
                          <div>{it.id}</div>
                        </div>
                        <div>
                          <div className="text-[10px] uppercase text-muted-foreground font-sans">Conferência / Empresa</div>
                          <div>
                            #{dados?.id ?? '—'} / #{decisaoItem?.situacao_atual?.empresa_id ?? '—'}
                          </div>
                        </div>
                        <div>
                          <div className="text-[10px] uppercase text-muted-foreground font-sans">Cenário / Regra</div>
                          <div>
                            #{decisaoItem?.situacao_atual?.cenario_id ?? '—'} / #{decisaoItem?.decisao_humana?.regra_id ?? decisaoItem?.sugestao?.regras_equivalentes?.join(',') ?? '—'}
                          </div>
                        </div>
                        <div>
                          <div className="text-[10px] uppercase text-muted-foreground font-sans">Origem / Score</div>
                          <div>
                            {decisaoItem?.decisao_humana?.origem ?? decisaoItem?.sugestao?.origem ?? '—'}
                            {decisaoItem?.sugestao?.score !== undefined ? ` (${decisaoItem.sugestao.score})` : ''}
                          </div>
                        </div>
                        <div className="col-span-2">
                          <div className="text-[10px] uppercase text-muted-foreground font-sans">Confirmado em</div>
                          <div>
                            {decisaoItem?.decisao_humana?.confirmado_em
                              ? new Date(decisaoItem.decisao_humana.confirmado_em).toLocaleString('pt-BR')
                              : '—'}
                          </div>
                        </div>
                        <div className="col-span-2">
                          <div className="text-[10px] uppercase text-muted-foreground font-sans">Estoque aplicado em</div>
                          <div>
                            {dados?.estoque_aplicado_em
                              ? new Date(dados.estoque_aplicado_em).toLocaleString('pt-BR')
                              : '—'}
                          </div>
                        </div>
                      </div>
                      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                        <div className="rounded-md border border-border/70 p-2.5 space-y-1">
                          <div className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
                            XML Bruto — prod_json
                          </div>
                          <pre className="max-h-56 overflow-auto rounded bg-muted/40 p-2 font-mono text-[10px] text-foreground">
                            {JSON.stringify(decisaoItem?.fato_xml?.produto ?? it.dados_nf ?? {}, null, 2)}
                          </pre>
                        </div>
                        <div className="rounded-md border border-border/70 p-2.5 space-y-1">
                          <div className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
                            XML Bruto — imposto_json
                          </div>
                          <pre className="max-h-56 overflow-auto rounded bg-muted/40 p-2 font-mono text-[10px] text-foreground">
                            {JSON.stringify(decisaoItem?.fato_xml?.imposto ?? it.tributos_nf ?? {}, null, 2)}
                          </pre>
                        </div>
                      </div>
                    </div>
                  )}
                />
              </ItemConferenciaCompacto>
              );
              }}
            />
          </div>

          {/**
           * Rodapé fixo da Zona 3 (Spec E — Cockpit): mantém a barra agrupada como única fonte
           * de ações nos dois modos, preservando todas as travas da Spec D e bloqueando Salvar/Finalizar
           * enquanto existir qualquer badge derivado vermelho (Falta Produto) ou âmbar (Decisão Fiscal).
           */}
          <footer
            id="zona-estoque"
            data-testid="cockpit-footer"
            className="sticky bottom-0 z-30 border-t border-border bg-background/95 backdrop-blur-sm px-4 py-3"
          >
            <div
              id="barra-acoes-conferencia"
              data-testid="barra-acoes-conferencia"
              className="flex flex-col-reverse items-stretch gap-2.5 sm:flex-row sm:flex-wrap sm:items-center sm:justify-end"
            >
              <div data-testid="barra-grupo-navegacao" className="flex flex-wrap gap-2">
                {!embedded ? (
                  <button type="button" className="erp-btn-outline w-full sm:w-auto justify-center" onClick={() => navigate('/nfe-entrada-historica-importada')}>
                    Voltar
                  </button>
                ) : onClose ? (
                  <button type="button" className="erp-btn-outline w-full sm:w-auto justify-center" onClick={onClose}>
                    Fechar
                  </button>
                ) : null}
              </div>
              <div data-testid="barra-grupo-conferencia" className="flex flex-wrap gap-2">
                <button
                  type="button"
                  className={`erp-btn-outline w-full sm:w-auto justify-center disabled:cursor-not-allowed disabled:opacity-50 ${
                    temPendenciaBloqueanteDerivada ? 'border-amber-400 text-amber-800 dark:text-amber-200' : ''
                  }`}
                  aria-disabled={temPendenciaBloqueanteDerivada || undefined}
                  title={
                    temPendenciaBloqueanteDerivada
                      ? `Bloqueado: ${resumoStatusDerivado.resumoTexto}`
                      : undefined
                  }
                  onClick={() => void salvar()}
                  disabled={busy || temPendenciaBloqueanteDerivada}
                >
                  {dados?.financeiro?.possui_pendencias_operacionais
                    ? 'Salvar com pendências'
                    : 'Salvar rascunho'}
                </button>
                <button
                  type="button"
                  className="erp-btn-primary w-full sm:w-auto justify-center disabled:cursor-not-allowed disabled:opacity-50"
                  aria-disabled={temPendenciaBloqueanteDerivada || undefined}
                  onClick={() => void preparar()}
                  disabled={busy || !podeFinalizarConferencia || temPendenciaBloqueanteDerivada}
                  title={
                    !podeFinalizarConferencia
                      ? 'A conferência já foi finalizada; use Reabrir para correção antes de editar de novo.'
                      : temPendenciaBloqueanteDerivada
                        ? `Bloqueado: ${resumoStatusDerivado.resumoTexto}`
                        : undefined
                  }
                >
                  Finalizar conferência
                </button>
              </div>
              <div data-testid="barra-grupo-operacional" className="flex flex-wrap gap-2">
                {podeAplicarEstoque ? (
                  <button
                    type="button"
                    className="erp-btn-primary w-full sm:w-auto justify-center bg-emerald-700 hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-50"
                    onClick={() => estoqueBlocoRef.current?.abrir()}
                    disabled={busy || !aplicarEstoqueHabilitado}
                    title={
                      aplicarEstoqueHabilitado
                        ? undefined
                        : 'Habilita com a conferência CONFERIDA; em Entrada preparada o estoque já foi tratado por outro caminho.'
                    }
                  >
                    Aplicar estoque
                  </button>
                ) : null}
                {acaoOperacionalDisponivel ? (
                  <button
                    type="button"
                    className="erp-btn-outline w-full sm:w-auto justify-center border-amber-500 text-amber-800 hover:bg-amber-50"
                    onClick={() => devolucaoBlocoRef.current?.abrir()}
                    disabled={busy}
                  >
                    Gerar devolução ao fornecedor
                  </button>
                ) : null}
                {acaoOperacionalDisponivel ? (
                  <button
                    type="button"
                    className="erp-btn-outline w-full sm:w-auto justify-center"
                    onClick={() => reabrirBlocoRef.current?.abrir()}
                    disabled={busy}
                  >
                    Reabrir para correção
                  </button>
                ) : null}
              </div>
            </div>
            {estoqueJaAplicado ? (
              <p className="text-xs text-emerald-700 mt-2 max-w-3xl ml-auto text-right">
                Estoque aplicado em{' '}
                {dados?.estoque_aplicado_em ? new Date(dados.estoque_aplicado_em).toLocaleString('pt-BR') : '—'}.
              </p>
            ) : (
              <p className="text-xs text-muted-foreground mt-2 max-w-3xl ml-auto text-right">
                Finalizar encerra a revisão da nota. Aplicar estoque só depois, quando você confirmar.
              </p>
            )}
          </footer>
        </main>
      </div>
      <EstoqueEntradaBloco
        ref={estoqueBlocoRef}
        nfId={nfId}
        busy={busy}
        dataEntrada={dados?.data_entrada}
        onBusyChange={(next) => { if (ativoRef.current) acoes.setBusy(next); }}
        onValidarAbrir={() => {
          if (!ativoRef.current) return false;
          if (dados?.data_entrada) return true;
          acoes.setErro('Informe a data de entrada da NF-e antes de aplicar estoque físico.');
          return false;
        }}
        onSalvarSilencioso={async () => {
          const saved = await salvarSilencioso();
          if (ativoRef.current && saved) acoes.setDados(saved);
        }}
        onAplicado={async (res) => {
          if (!ativoRef.current) return;
          if (res.conferencia) {
            acoes.setDados(res.conferencia);
            await acoes.hydrateProdutoCache(res.conferencia);
          } else {
            await acoes.load(nfId);
          }
        }}
        onConcluido={notifyUpdated}
      />

      <FinanceiroEntradaBloco
        ref={financeiroBlocoRef}
        nfId={nfId}
        onGerado={(tituloId) => {
          if (!ativoRef.current) return;
          void acoes.load(nfId).catch(() => undefined);
          notifyUpdated();
          if (tituloId && !embedded) {
            navigate(`/financeiro/contas-pagar?titulo=${tituloId}`);
          }
        }}
      />
      <ReaberturaEntradaBloco
        ref={reabrirBlocoRef}
        nfId={nfId}
        embedded={embedded}
        onUpdated={notifyUpdated}
        onConferenciaReaberta={(resultado) => {
          if (!ativoRef.current) return;
          acoes.setDados(resultado.conferencia);
          void acoes.hydrateProdutoCache(resultado.conferencia);
        }}
        onNavigateConferencia={() => { if (ativoRef.current) navigate(`/nfe-entrada/${nfId}/conferencia`); }}
      />

      <DevolucaoEntradaBloco
        ref={devolucaoBlocoRef}
        nfeHistoricaId={nfId}
        itensConferencia={dados?.itens ?? []}
        onDevolucaoGerada={() => { if (ativoRef.current) void acoes.load(nfId); }}
      />
      </>
      );
      })() : null}

      <FiscalHistoricoModal
        open={fiscalHistoricoItem !== null}
        itemId={fiscalHistoricoItem?.id ?? null}
        numeroItem={fiscalHistoricoItem?.numero ?? ''}
        onOpenChange={(aberto) => { if (!aberto) setFiscalHistoricoItem(null); }}
      />

      <ResolverDivergenciaModal
        divergencia={divergenciaModal}
        salvando={salvandoDivergencia}
        onClose={() => { if (!salvandoDivergencia) setDivergenciaModal(null); }}
        onConfirmar={confirmarResolucaoDivergencia}
      />
    </>
  );

  // Sprint 3.18-3: decisão do PO — o shell só existe no modo standalone. Na Central DF-e
  // (embedded=true) o painel continua sendo o `<div>` cru de hoje, sem header nem pipeline.
  if (embedded) {
    return <div>{conteudo}</div>;
  }

  return (
    <FormShell
      titulo="Conferência da nota de entrada"
      onVoltar={() => navigate('/nfe-entrada-historica-importada')}
      pipeline={{ ...conferenciaNfeStatusToSteps(dados ?? {}), somenteLeitura: true }}
      // Sprint 3.18 Fase 1 PR 4: o rail deixou de ser o Chatter de uma entidade só.
      // O feed unificado consulta a CONFERÊNCIA (dados.id = pk de
      // NFeEntradaConferencia) e a NF-e HISTÓRICA (nfId = :id da rota) pelo mesmo
      // caminho do Chatter e mescla por criado_em — os eventos financeiros que o
      // PR 3 grava contra a histórica (gerar_contas_pagar/estornar_contas) passam
      // a aparecer aqui. Degradação por fonte: a falha de uma não esconde a outra.
      rail={
        <UnifiedEntradaFeed conferenceId={dados?.id ?? null} historicaId={nfId} />
      }
    >
      {conteudo}
    </FormShell>
  );
}
