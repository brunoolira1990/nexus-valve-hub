import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { Modal } from '@/components/Modal';
import { FormShell } from '@/components/layout/FormShell';
import { UnifiedEntradaFeed } from '@/components/auditoria/UnifiedEntradaFeed';
import {
  FinanceiroEntradaBloco,
  type FinanceiroEntradaBlocoHandle,
} from '@/components/fiscal/FinanceiroEntradaBloco';
import {
  EstoqueEntradaBloco,
  type EstoqueEntradaBlocoHandle,
} from '@/components/fiscal/EstoqueEntradaBloco';
import { EquivalenciaEntradaBloco } from '@/components/fiscal/EquivalenciaEntradaBloco';
import { FiscalAdjustmentModal, FiscalHistoricoModal } from '@/components/fiscal/FiscalAdjustmentModal';
import { ItemConferenciaCompacto } from '@/components/fiscal/ItemConferenciaCompacto';
import { FornecedorEntradaAcoes } from '@/components/fiscal/FornecedorEntradaAcoes';
import { NFeEntradaFinanceiroAcoes } from '@/components/fiscal/NFeEntradaFinanceiroAcoes';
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
  badgeClassStatusConferencia,
  badgeClassElegibilidadeEstoque,
  badgeClassStatusFiscalEntrada,
  divergenciasFiscaisResumo,
  labelAlertaResumoQuantitativo,
  labelElegibilidadeEstoque,
  labelDivergenciaConferencia,
  labelItemPedidoCompraOption,
  labelProdutoLinhaConferencia,
  labelStatusConferenciaItem,
  labelStatusConferenciaCabecalho,
  labelStatusFiscalEntrada,
  labelStatusQuantitativoPedido,
  labelStatusSaldoGlobalPedido,
  labelSugestaoItemPedidoCurta,
  NOTA_SALDO_CONFERENCIA_PEDIDO,
  SCORE_SUGESTAO_ITEM_PEDIDO_ALTO,
} from '@/lib/conferenciaNfeLabels';
import { aplicarStatusAutomaticoItem } from '@/lib/conferenciaNfeStatus';
import { prepararEstoqueErrorMessage } from '@/lib/conferenciaNfePreparar';
import { conferenciaNfeStatusToSteps } from '@/lib/statusPipelineHelpers';
import {
  buildCriarRegraFiscalEntradaUrl,
  mensagemFiscalEntrada,
  resumoImpostosLinha,
  tituloMatchRegraFiscal,
} from '@/lib/regrasFiscaisEntradaHelpers';
import { apiErrorMessage } from '@/services/api/config';
import { nfeEntradaConferenciaService } from '@/services/api/nfeEntradaConferencia';
import { produtosService } from '@/services/api/produtos';
import { normalizeOperationalInput } from '@/lib/textNormalize';
import { AtenderVendasPendentesBlock } from '@/components/AtenderVendasPendentesBlock';
import { AlocarEntradaParaVendaBlock } from '@/components/fiscal/AlocarEntradaParaVendaBlock';
import {formatMoneyBRL, formatQuantityBR} from '@/lib/numberFields';
import {
  deveExibirBlocoAlocarEntradaVenda,
  deveOrientarVincularProdutoParaAlocacao,
} from '@/lib/alocarEntradaVendaVisibilidade';
import {
  CorridaSplitEditor,
  criarSplitsIniciais,
  itemUsaSplitCorrida,
  mapItemPayloadCorrida,
  qtyAlvoItemConferencia,
} from '@/components/fiscal/CorridaSplitEditor';
import {
  colunaAlvoEquivalenciaNf,
  criarEquivalenciasIniciais,
  EquivalenciaEntradaEditor,
  fatoresEquivalenciaDoProduto,
  itemUsaEquivalenciaEntrada,
  mapItemPayloadConferencia,
  itemControlaComposicaoFisica,
  itemTipoComposicaoFisica,
} from '@/components/fiscal/EquivalenciaEntradaEditor';
import {
  computarProgressoConferencia,
  filtrarItensOperador,
  itemPendenteProduto,
  patchVinculoItemPedido,
  proximoPassoOperador,
} from '@/lib/conferenciaNfeOperadorUi';
import type {
  CandidatosPedidoConferencia,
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

const REGRA_GENERICA_TOOLTIP =
  'Esperado vem de regra genérica (sem NCM/produto específico). Divergência contra default, não contra regra real. Valide o XML ou aplique ajuste manual se o cenário fiscal difere.';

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
  const [resumoAberto, setResumoAberto] = useState(false);
  const [resumoFiscalAberto, setResumoFiscalAberto] = useState(false);
  const [resumoElegibilidadeAberto, setResumoElegibilidadeAberto] = useState(false);
  const [soPendencias, setSoPendencias] = useState(true);
  const [modoTecnico, setModoTecnico] = useState(false);
  const [fiscalAjusteItem, setFiscalAjusteItem] = useState<{ id: number; numero: number | string } | null>(null);
  const [fiscalHistoricoItem, setFiscalHistoricoItem] = useState<{ id: number; numero: number | string } | null>(null);
  const reabrirBlocoRef = useRef<ReaberturaEntradaBlocoHandle>(null);
  const devolucaoBlocoRef = useRef<DevolucaoEntradaBlocoHandle>(null);
  const financeiroBlocoRef = useRef<FinanceiroEntradaBlocoHandle>(null);
  const estoqueBlocoRef = useRef<EstoqueEntradaBlocoHandle>(null);
  const [sugestoesCorrelacaoIgnoradas, setSugestoesCorrelacaoIgnoradas] = useState<Set<number>>(
    () => new Set(),
  );
  const [loading, setLoading] = useState(false);
  const [carregandoConferencia, setCarregandoConferencia] = useState(true);
  const [conferenciaCarregada, setConferenciaCarregada] = useState(false);
  const [estadoChegada, setEstadoChegada] = useState<EstadoChegadaNFeEntrada | null>(null);
  const [finalidadeEntrada, setFinalidadeEntrada] = useState<FinalidadeEntrada>('COMPRA_REVENDA');
  const [candidatosPedido, setCandidatosPedido] = useState<CandidatosPedidoConferencia | null>(null);
  const [erroCandidatos, setErroCandidatos] = useState('');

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

  const progresso = useMemo(() => computarProgressoConferencia(dados), [dados]);
  const proximoPasso = useMemo(() => proximoPassoOperador(dados, progresso), [dados, progresso]);
  const itensVisiveis = useMemo(
    () => filtrarItensOperador(dados?.itens ?? [], soPendencias),
    [dados?.itens, soPendencias],
  );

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

  const salvar = async () => {
    if (!dados) return;
    acoes.setBusy(true);
    acoes.setErro('');
    try {
      const payload = {
        pedido_compra_id: dados.pedido_compra_id,
        data_entrada: dados.data_entrada || null,
        divergencias_aceitas: dados.divergencias_aceitas,
        observacao_divergencias: dados.observacao_divergencias,
        itens: dados.itens.map((it) => mapItemPayloadConferencia(it)),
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

  const salvarSilencioso = async (): Promise<NFeEntradaConferencia | null> => {
    if (!dados || !nfId) return null;
    const payload = {
      pedido_compra_id: dados.pedido_compra_id,
      data_entrada: dados.data_entrada || null,
      divergencias_aceitas: dados.divergencias_aceitas,
      observacao_divergencias: dados.observacao_divergencias,
      itens: dados.itens.map((it) => ({
        id: it.id,
        produto_id: it.produto_id ?? null,
        item_pedido_compra_id: it.item_pedido_compra_id ?? null,
        corrida: it.corrida ?? '',
        lote: it.lote ?? '',
        status: it.status,
        motivo_ignorado: it.motivo_ignorado ?? '',
        observacao: it.observacao ?? '',
      })),
    };
    return nfeEntradaConferenciaService.salvar(nfId, payload);
  };

  const preparar = async () => {
    if (!dados) return;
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
        itens: dados.itens.map((it) => mapItemPayloadConferencia(it)),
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

  const pctProdutos =
    progresso.itensAtivos > 0
      ? Math.round((progresso.produtosOk / progresso.itensAtivos) * 100)
      : 0;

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

  /**
   * O banner é âncora, não um segundo jogo de botões: os controles reais de fornecedor já
   * vivem no bloco autocontido `FornecedorEntradaAcoes` (que abre os próprios modais), e
   * duplicá-lo no topo criaria exatamente a ambiguidade que esta fase quer eliminar.
   */
  const rolarParaAncora = (id: string) => {
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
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
      {dados ? (
      <>
      {dados.iniciada && finalidadeRegistrada ? (
        <p className="mb-4 text-xs text-muted-foreground">
          <span className="inline-block rounded border px-2 py-1">Finalidade: {finalidadeRegistrada.label}</span>
        </p>
      ) : null}
      {temPendenciaConferencia ? (
        <div
          role="alert"
          data-testid="banner-pendencias-conferencia"
          className="mb-4 rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-amber-800"
        >
          <p className="text-sm font-semibold">
            Atenção: Existem pendências que impedem a finalização segura.
          </p>
          <ul className="mt-2 space-y-2 text-xs">
            {pendenciaFornecedor ? (
              <li className="flex flex-wrap items-center gap-2">
                <span>Fornecedor não identificado nesta nota de entrada.</span>
                <button
                  type="button"
                  data-testid="banner-ancora-fornecedor"
                  className="erp-btn-outline erp-btn-sm border-amber-300 bg-white/70"
                  onClick={() => rolarParaAncora('conferencia-fornecedor-acoes')}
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
      {dados ? (
        <div className="mb-4 rounded-lg border border-border bg-muted/30 px-4 py-3 space-y-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium text-foreground">{proximoPasso}</p>
              <p className="text-xs text-muted-foreground mt-1">
                Salvar ou finalizar só revisa a nota — estoque e financeiro só depois, se você pedir.
              </p>
            </div>
            <div className="text-xs text-muted-foreground shrink-0">
              {labelStatusConferenciaCabecalho(dados.status)}
              {estoqueJaAplicado ? (
                <span className="erp-badge-success text-[10px] ml-2">Estoque aplicado</span>
              ) : null}
            </div>
          </div>
          <div>
            <div className="flex justify-between text-[11px] text-muted-foreground mb-1">
              <span>
                Produtos vinculados: {progresso.produtosOk}/{progresso.itensAtivos || progresso.totalItens}
              </span>
              <span>{pctProdutos}%</span>
            </div>
            <div className="h-2 rounded-full bg-muted overflow-hidden">
              <div
                className="h-full rounded-full bg-emerald-600 transition-[width] duration-300"
                style={{ width: `${pctProdutos}%` }}
              />
            </div>
            {(progresso.produtosFaltando > 0 ||
              progresso.fiscalBloqueado > 0 ||
              progresso.fiscalSemRegra > 0 ||
              progresso.divergentes > 0) && (
              <p className="mt-2 text-[11px] text-muted-foreground">
                {[
                  progresso.produtosFaltando > 0 ? `${progresso.produtosFaltando} sem produto` : null,
                  progresso.fiscalBloqueado > 0 ? `${progresso.fiscalBloqueado} fiscal bloqueado` : null,
                  progresso.fiscalSemRegra > 0 ? `${progresso.fiscalSemRegra} sem regra` : null,
                  progresso.divergentes > 0 ? `${progresso.divergentes} com diferença no pedido` : null,
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </p>
            )}
          </div>
        </div>
      ) : null}
      {dados && (
        <div className="erp-card p-4 mb-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-sm">
          <div><div className="text-muted-foreground text-xs">Fornecedor</div><div>{dados.fornecedor_nome}</div></div>
          <div><div className="text-muted-foreground text-xs">CNPJ</div><div>{dados.fornecedor_cnpj || '—'}</div></div>
          <div><div className="text-muted-foreground text-xs">Nota</div><div>{dados.numero}/{dados.serie}</div></div>
          <div>
            <div className="text-muted-foreground text-xs">Situação</div>
            <div>{labelStatusConferenciaCabecalho(dados.status)}</div>
            {estoqueJaAplicado ? (
              <span className="erp-badge-success text-[10px] mt-1 inline-block">Estoque aplicado</span>
            ) : null}
            {dados.pedido_baixa_aplicado_em ? (
              <span className="erp-badge-success text-[10px] mt-1 inline-block ml-1">Pedido baixado</span>
            ) : null}
          </div>
          <div><div className="text-muted-foreground text-xs">Emissão</div><div>{dados.data_emissao?.slice(0, 10)}</div></div>
          <div>
            <div className="text-muted-foreground text-xs">Data de entrada *</div>
            <input
              type="date"
              className="erp-input mt-1 w-full max-w-[11rem]"
              value={dados.data_entrada?.slice(0, 10) || ''}
              disabled={estoqueJaAplicado}
              onChange={(e) => acoes.patchDados({ data_entrada: e.target.value || null })}
            />
            <p className="text-[11px] text-muted-foreground mt-1">
              Data em que a mercadoria entrou. Pode ser diferente da emissão (ex.: virada de mês).
            </p>
          </div>
          <div><div className="text-muted-foreground text-xs">Valor total</div><div>{formatMoneyBRL(dados.valor_total || 0)}</div></div>
          <div className="md:col-span-2">
            <div className="text-muted-foreground text-xs">Pedido de compra vinculado</div>
            <select
              className="erp-select mt-1"
              value={dados.pedido_compra_id ?? ''}
              onChange={(e) => onChangePedidoCompra(e.target.value ? Number(e.target.value) : null)}
            >
              <option value="">
                Sem pedido vinculado
              </option>
              {dados.pedido_compra_id && !candidatosPedido?.candidatos.some((p) => p.pedido_compra_id === dados.pedido_compra_id) ? (
                <option value={dados.pedido_compra_id}>
                  {dados.pedido_compra_numero || pedidoSelecionado?.numero || `Pedido ${dados.pedido_compra_id}`} (já vinculado)
                </option>
              ) : null}
              {(candidatosPedido?.candidatos ?? []).map((p) => (
                <option key={p.pedido_compra_id} value={p.pedido_compra_id} disabled={!p.pode_selecionar}>
                  {p.numero}{p.motivo_bloqueio ? ` — ${p.motivo_bloqueio}` : ''}
                </option>
              ))}
            </select>
            {erroCandidatos ? (
              <p className="text-xs text-destructive mt-2">Não foi possível carregar candidatos: {erroCandidatos}</p>
            ) : candidatosPedido?.motivo === 'FORNECEDOR_NAO_VINCULADO' ? (
              <p className="text-xs text-muted-foreground mt-2">O fornecedor da nota não está vinculado; não há candidatos disponíveis.</p>
            ) : candidatosPedido?.motivo === 'NENHUM_PEDIDO_COMPATIVEL' ? (
              <p className="text-xs text-muted-foreground mt-2">Nenhum pedido compatível encontrado.</p>
            ) : candidatosPedido?.candidatos.length ? (
              <p className="text-xs text-muted-foreground mt-2">A empresa compradora não pode ser comprovada pelo pedido. Confira antes de selecionar.</p>
            ) : null}
            {!dados.pedido_compra_id ? (
              <p className="text-xs text-muted-foreground mt-2">
                Sem pedido vinculado. A conferência segue sem comparar com pedido.
              </p>
            ) : (
              <p className="text-xs text-muted-foreground mt-2">
                Opcional: vincule cada linha ao item do pedido para comparar quantidades.
              </p>
            )}
          </div>
          <div className="md:col-span-4" id="conferencia-fornecedor-acoes">
            <FornecedorEntradaAcoes
              status={dados.fornecedor}
              busy={busy}
              onVincular={async (fornecedorId) => {
                const res = await nfeEntradaConferenciaService.vincularFornecedor(nfId, fornecedorId);
                if (!ativoRef.current) return;
                acoes.setDados(res.conferencia);
                await carregarCandidatos();
              }}
              onCadastrar={async (payload) => {
                const res = await nfeEntradaConferenciaService.cadastrarVincularFornecedor(nfId, payload);
                if (!ativoRef.current) return;
                acoes.setDados(res.conferencia);
                await carregarCandidatos();
              }}
            />
          </div>
          <div className="md:col-span-4 pt-2 border-t border-border/60">
            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground mb-2">Financeiro</p>
            <NFeEntradaFinanceiroAcoes
              nfeEntradaId={nfId}
              conferenciaStatus={dados.status}
              financeiro={dados.financeiro ?? null}
              onGerar={() => financeiroBlocoRef.current?.abrir()}
            />
          </div>
        </div>
      )}
      {avisoPedido ? <div className="text-amber-700 dark:text-amber-300 text-sm mb-3">{avisoPedido}</div> : null}
      {dados ? (
        <details className="erp-card mb-4 group" open={resumoAberto} onToggle={(e) => setResumoAberto(e.currentTarget.open)}>
          <summary className="cursor-pointer list-none px-4 py-3 flex flex-wrap items-center gap-2 border-b border-border/60">
            <span className="text-sm font-medium">Comparação com o pedido</span>
            {dados.resumo_pedido?.pedido_selecionado ? (
              <>
                <span className="erp-badge-success text-[10px]">Vinculados: {dados.resumo_pedido.totais.vinculados}</span>
                <span className={dados.resumo_pedido.totais.faltantes ? 'erp-badge-warning text-[10px]' : 'erp-badge-success text-[10px]'}>
                  Faltantes: {dados.resumo_pedido.totais.faltantes}
                </span>
                <span className={dados.resumo_pedido.totais.extras ? 'erp-badge-warning text-[10px]' : 'erp-badge-success text-[10px]'}>
                  Extras: {dados.resumo_pedido.totais.extras}
                </span>
                <span className={dados.resumo_pedido.totais.itens_parciais ? 'erp-badge-warning text-[10px]' : 'erp-badge-info text-[10px]'}>
                  Parciais: {dados.resumo_pedido.totais.itens_parciais ?? 0}
                </span>
                <span className={dados.resumo_pedido.totais.itens_excedentes ? 'erp-badge-danger text-[10px]' : 'erp-badge-info text-[10px]'}>
                  Excedentes: {dados.resumo_pedido.totais.itens_excedentes ?? 0}
                </span>
                <span className={dados.resumo_pedido.totais.itens_completos ? 'erp-badge-success text-[10px]' : 'erp-badge-info text-[10px]'}>
                  Completos: {dados.resumo_pedido.totais.itens_completos ?? 0}
                </span>
              </>
            ) : null}
          </summary>
          <div className="px-4 py-3 text-sm space-y-3">
            {!dados.resumo_pedido ? (
              <p className="text-muted-foreground text-xs">Salve a conferência para atualizar o resumo após alterar o pedido ou vínculos.</p>
            ) : !dados.resumo_pedido.pedido_selecionado ? (
              <p className="text-muted-foreground">{dados.resumo_pedido.mensagem}</p>
            ) : (
              <>
                {dados.resumo_pedido.totais.faltantes === 0 &&
                dados.resumo_pedido.totais.extras === 0 &&
                dados.resumo_pedido.totais.itens_nf > 0 ? (
                  <p className="text-emerald-700 dark:text-emerald-300 font-medium">
                    Todos os itens da NF estão vinculados ao pedido.
                  </p>
                ) : null}
                {dados.resumo_pedido.itens_pedido_sem_nf.length > 0 ? (
                  <div>
                    <p className="font-medium text-amber-800 dark:text-amber-300 mb-1">
                      Itens do pedido não encontrados na NF ({dados.resumo_pedido.itens_pedido_sem_nf.length})
                    </p>
                    <ul className="text-xs text-muted-foreground space-y-1 max-h-32 overflow-auto">
                      {dados.resumo_pedido.itens_pedido_sem_nf.map((row) => (
                        <li key={row.id}>
                          {row.produto_codigo || '—'} · {row.descricao || '—'} · {Number(row.quantidade).toFixed(3)}{' '}
                          {row.unidade} · {formatMoneyBRL(row.valor_unitario)}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}
                {dados.resumo_pedido.itens_nf_sem_pedido.length > 0 ? (
                  <div>
                    <p className="font-medium text-amber-800 dark:text-amber-300 mb-1">
                      Itens da NF sem vínculo com pedido ({dados.resumo_pedido.itens_nf_sem_pedido.length})
                    </p>
                    <ul className="text-xs text-muted-foreground space-y-1 max-h-32 overflow-auto">
                      {dados.resumo_pedido.itens_nf_sem_pedido.map((row) => (
                        <li key={row.id}>
                          Item {row.n_item} · {row.codigo_fornecedor || '—'} · {row.descricao_fornecedor || '—'} ·{' '}
                          {Number(row.quantidade).toFixed(3)} {row.unidade} · {formatMoneyBRL(row.valor_unitario)}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}
                {(dados.resumo_pedido.resumo_quantitativo?.length ?? 0) > 0 ? (
                  <div>
                    <p className="font-medium mb-2">Quantidade por item do pedido</p>
                    <ul className="space-y-3 max-h-64 overflow-auto">
                      {dados.resumo_pedido.resumo_quantitativo.map((row) => (
                        <li key={row.item_pedido_id} className="text-xs border border-border/60 rounded-md p-2 space-y-1">
                          <div className="font-medium">
                            {row.produto_codigo || '—'} · {row.descricao || '—'}
                          </div>
                          <div className="text-muted-foreground grid grid-cols-2 sm:grid-cols-4 gap-x-3 gap-y-0.5">
                            <span>Pedido: {formatQuantityBR(Number(row.quantidade_pedido), row.unidade)}</span>
                            <span>NF vinculada: {formatQuantityBR(Number(row.quantidade_nf_vinculada), row.unidade)}</span>
                            <span>Saldo: {formatQuantityBR(Number(row.saldo_na_nf), row.unidade)}</span>
                            <span>
                              Status:{' '}
                              <span
                                className={
                                  row.status_quantitativo === 'completo'
                                    ? 'text-emerald-700 dark:text-emerald-300'
                                    : row.status_quantitativo === 'excedente'
                                      ? 'text-destructive'
                                      : row.status_quantitativo === 'parcial'
                                        ? 'text-amber-700 dark:text-amber-300'
                                        : ''
                                }
                              >
                                {labelStatusQuantitativoPedido(row.status_quantitativo)}
                              </span>
                            </span>
                          </div>
                          {row.linhas_vinculadas.length > 0 ? (
                            <div className="text-muted-foreground">
                              Linhas NF: {row.linhas_vinculadas.map((lv) => `item ${lv.n_item}`).join(', ')}
                            </div>
                          ) : null}
                          {row.alertas.length > 0 ? (
                            <ul className="space-y-0.5">
                              {row.alertas.map((codigo) => (
                                <li
                                  key={codigo}
                                  className={
                                    codigo === 'quantidade_nf_maior_que_pedido'
                                      ? 'text-destructive'
                                      : 'text-amber-700 dark:text-amber-300'
                                  }
                                >
                                  {labelAlertaResumoQuantitativo(codigo)}
                                </li>
                              ))}
                            </ul>
                          ) : null}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}
                {(dados.resumo_pedido.saldo_pedido_global?.length ?? 0) > 0 ? (
                  <details className="border border-border/60 rounded-md">
                    <summary className="cursor-pointer px-3 py-2 text-sm font-medium">
                      Saldo acumulado do pedido
                      <span className="ml-2 erp-badge-info text-[10px]">
                        Parciais: {dados.resumo_pedido.totais.itens_parciais_global ?? 0}
                      </span>
                      <span className="ml-1 erp-badge-success text-[10px]">
                        Completos: {dados.resumo_pedido.totais.itens_completos_global ?? 0}
                      </span>
                    </summary>
                    <div className="px-3 pb-3 space-y-3 text-xs">
                      <p className="text-muted-foreground">{NOTA_SALDO_CONFERENCIA_PEDIDO}</p>
                      {(dados.resumo_pedido.totais.itens_completos_global ?? 0) > 0 &&
                      (dados.resumo_pedido.totais.itens_parciais_global ?? 0) === 0 &&
                      (dados.resumo_pedido.totais.itens_excedentes_global ?? 0) === 0 &&
                      (dados.resumo_pedido.totais.itens_pendentes_global ?? 0) === 0 ? (
                        <p className="text-emerald-700 dark:text-emerald-300 font-medium">
                          Pedido completamente atendido pelas conferências vinculadas.
                        </p>
                      ) : null}
                      <ul className="space-y-3 max-h-72 overflow-auto">
                        {dados.resumo_pedido.saldo_pedido_global.map((row) => (
                          <li key={row.item_pedido_id} className="border border-border/40 rounded-md p-2 space-y-1">
                            <div className="font-medium">
                              {row.produto_codigo || '—'} · {row.descricao || '—'}
                            </div>
                            <div className="text-muted-foreground grid grid-cols-2 sm:grid-cols-3 gap-x-3 gap-y-0.5">
                              <span>Pedido: {formatQuantityBR(Number(row.quantidade_pedido), row.unidade)}</span>
                              <span>Esta NF: {formatQuantityBR(Number(row.quantidade_nf_atual), row.unidade)}</span>
                              <span>Outras NFs: {formatQuantityBR(Number(row.quantidade_outras_nfs), row.unidade)}</span>
                              <span>Total conferido: {Number(row.quantidade_total_conferida).toFixed(3)}</span>
                              <span>Saldo: {Number(row.saldo_pedido).toFixed(3)}</span>
                              <span>
                                Status:{' '}
                                <span
                                  className={
                                    row.status_saldo === 'completo'
                                      ? 'text-emerald-700 dark:text-emerald-300'
                                      : row.status_saldo === 'excedente'
                                        ? 'text-destructive'
                                        : row.status_saldo === 'parcial'
                                          ? 'text-amber-700 dark:text-amber-300'
                                          : ''
                                  }
                                >
                                  {labelStatusSaldoGlobalPedido(row.status_saldo)}
                                </span>
                              </span>
                            </div>
                            {row.conferencias_relacionadas.length > 0 ? (
                              <div className="text-muted-foreground">
                                NFs:{' '}
                                {row.conferencias_relacionadas
                                  .map((c) =>
                                    `${c.nf_numero}/${c.nf_serie} (${Number(c.quantidade).toFixed(3)}${c.atual ? ', esta NF' : ''})`,
                                  )
                                  .join(' · ')}
                              </div>
                            ) : null}
                            {row.status_saldo === 'excedente' ? (
                              <p className="text-destructive">
                                Quantidade conferida acumulada excede o pedido.
                              </p>
                            ) : null}
                            {row.status_saldo === 'parcial' ? (
                              <p className="text-amber-700 dark:text-amber-300">
                                Item parcialmente atendido considerando múltiplas NFs.
                              </p>
                            ) : null}
                          </li>
                        ))}
                      </ul>
                    </div>
                  </details>
                ) : null}
              </>
            )}
          </div>
        </details>
      ) : null}

      {dados?.equivalencias ? (
        <EquivalenciaEntradaBloco
          equivalencias={dados.equivalencias}
          nfId={nfId}
          estoqueJaAplicado={estoqueJaAplicado}
          onResultado={(conferencia) => {
            acoes.setDados(conferencia);
            void acoes.hydrateProdutoCache(conferencia);
          }}
          onErro={(msg) => acoes.setErro(msg)}
        />
      ) : null}

      {dados?.resumo_fiscal ? (
        <details
          className="erp-card mb-4 group"
          open={resumoFiscalAberto}
          onToggle={(e) => setResumoFiscalAberto(e.currentTarget.open)}
        >
          <summary className="cursor-pointer list-none px-4 py-3 flex flex-wrap items-center gap-2 border-b border-border/60">
            <span className="text-sm font-medium">Situação fiscal</span>
            <span className="erp-badge-success text-[10px]">OK: {dados.resumo_fiscal.ok}</span>
            <span className="erp-badge-warning text-[10px]">Alerta: {dados.resumo_fiscal.alerta}</span>
            <span className="erp-badge-warning text-[10px]">Sem regra: {dados.resumo_fiscal.sem_regra}</span>
            <span className="erp-badge-danger text-[10px]">Bloqueado: {dados.resumo_fiscal.bloqueado}</span>
            <span className="erp-badge-info text-[10px]">
              Mov. estoque: {dados.resumo_fiscal.movimenta_estoque}
            </span>
            <span className="erp-badge-info text-[10px]">
              Cert. fornec.: {dados.resumo_fiscal.exige_certificado_fornecedor}
            </span>
          </summary>
          <div className="px-4 py-3 text-sm space-y-2">
            <p className="text-xs text-muted-foreground">
              Diagnóstico das regras fiscais de entrada por item. Itens com status Bloqueado (regra com severidade
              BLOQUEIO) impedem finalizar a conferência até revisão fiscal.
              {dados.resumo_fiscal.bloqueado > 0 ? (
                <span className="block mt-1 text-destructive font-medium">
                  Esta NF possui {dados.resumo_fiscal.bloqueado} item(ns) bloqueado(s) — revise antes de finalizar a conferência.
                </span>
              ) : null}
            </p>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
              <div>
                <span className="text-muted-foreground">Itens avaliados</span>
                <div className="font-medium">{dados.resumo_fiscal.total_itens}</div>
              </div>
              <div>
                <span className="text-muted-foreground">Ignorados</span>
                <div className="font-medium">{dados.resumo_fiscal.ignorados}</div>
              </div>
              {(dados.resumo_fiscal.uf_origem || dados.resumo_fiscal.uf_destino) ? (
                <div className="sm:col-span-2">
                  <span className="text-muted-foreground">UF NF</span>
                  <div className="font-medium">
                    {dados.resumo_fiscal.uf_origem || '—'} → {dados.resumo_fiscal.uf_destino || '—'}
                  </div>
                </div>
              ) : null}
            </div>
            {dados.resumo_fiscal.sem_regra > 0 ? (
              <p className="text-amber-700 dark:text-amber-300 text-xs">
                {dados.resumo_fiscal.sem_regra} item(ns) sem classificação fiscal cadastrada. Cadastre em Regras Fiscais →
                Classificação de entrada ou valide com o fiscal.
              </p>
            ) : null}
          </div>
        </details>
      ) : null}

      {dados?.resumo_elegibilidade_estoque ? (
        <details
          className="erp-card mb-4 group"
          open={resumoElegibilidadeAberto}
          onToggle={(e) => setResumoElegibilidadeAberto(e.currentTarget.open)}
        >
          <summary className="cursor-pointer list-none px-4 py-3 flex flex-wrap items-center gap-2 border-b border-border/60">
            <span className="text-sm font-medium">Pronto para estoque?</span>
            <span className="erp-badge-success text-[10px]">Aptos: {dados.resumo_elegibilidade_estoque.aptos}</span>
            <span className="erp-badge-warning text-[10px]">
              Com alerta: {dados.resumo_elegibilidade_estoque.aptos_com_alerta}
            </span>
            <span className="erp-badge-danger text-[10px]">
              Bloqueados: {dados.resumo_elegibilidade_estoque.bloqueados}
            </span>
            <span className="erp-badge-info text-[10px]">
              Não movimentam: {dados.resumo_elegibilidade_estoque.nao_movimentam}
            </span>
          </summary>
          <div className="px-4 py-3 text-sm space-y-2">
            <p className="text-xs text-muted-foreground">
              Este checklist indica elegibilidade para uma futura aplicação de estoque. Ainda não representa
              movimentação efetiva.
            </p>
            {dados.resumo_elegibilidade_estoque.bloqueados > 0 ? (
              <p className="text-xs text-destructive">
                Itens bloqueados no checklist podem coincidir com bloqueio fiscal; consulte também o resumo fiscal.
              </p>
            ) : null}
          </div>
        </details>
      ) : null}

      {dados && !dados.pedido_compra_id ? (
        <p className="text-xs text-muted-foreground mb-2 px-1">
          Selecione um pedido se quiser comparar com a nota. A conferência pode seguir sem pedido.
        </p>
      ) : null}
      {dados ? (
        <div className="mb-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-md border border-border/70 bg-muted/20 px-3 py-2" id="conferencia-itens">
          <div className="flex flex-wrap items-center gap-3">
            <div
              className="inline-flex rounded-md border border-border bg-background p-0.5 shadow-sm"
              role="group"
              aria-label="Exibir linhas"
            >
              <button
                type="button"
                className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                  !soPendencias
                    ? 'bg-primary text-primary-foreground'
                    : 'text-muted-foreground hover:text-foreground'
                }`}
                aria-pressed={!soPendencias}
                onClick={() => setSoPendencias(false)}
              >
                Todas
              </button>
              <button
                type="button"
                className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                  soPendencias
                    ? 'bg-primary text-primary-foreground'
                    : 'text-muted-foreground hover:text-foreground'
                }`}
                aria-pressed={soPendencias}
                onClick={() => setSoPendencias(true)}
              >
                Pendências
                {progresso.produtosFaltando +
                  progresso.divergentes +
                  progresso.fiscalBloqueado +
                  progresso.fiscalSemRegra >
                0
                  ? ` (${itensVisiveis.length})`
                  : ''}
              </button>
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
          <p className="text-[11px] text-muted-foreground tabular-nums">
            {soPendencias
              ? itensVisiveis.length === 0
                ? 'Nenhuma pendência'
                : `${itensVisiveis.length} de ${dados.itens.length} linhas`
              : `${dados.itens.length} linhas`}
          </p>
        </div>
      ) : null}
      <div className="erp-card overflow-x-auto">
        <div className="text-sm">
            {itensVisiveis.map((it) => {
              const idxOriginal = (dados?.itens ?? []).findIndex((x) => x.id === it.id);
              const numItem = idxOriginal >= 0 ? idxOriginal + 1 : it.numero_item || '—';
              return (
              <ItemConferenciaCompacto
                key={it.id}
                className={`border-b border-border border-b-border hover:bg-muted/50 ${itemPendenteProduto(it) ? 'border-l-4 border-warning' : ''}`}
                resumo={(
                  <>
                    <span className={`${badgeClassStatusConferencia(it.status)} text-[10px] mb-1 inline-block`}>
                      {labelStatusConferenciaItem(it.status)}
                    </span>
                    <span
                      className={`${
                        it.resultado_fiscal?.regra_generico === true
                          ? 'erp-badge bg-muted text-muted-foreground'
                          : badgeClassStatusFiscalEntrada(it.fiscal_status || 'SEM_REGRA')
                      } text-[10px] inline-block`}
                      title={it.resultado_fiscal?.regra_generico === true ? REGRA_GENERICA_TOOLTIP : undefined}
                    >
                      Fiscal: {labelStatusFiscalEntrada(it.fiscal_status || 'SEM_REGRA')}
                    </span>
                    {(it.resultado_fiscal?.ajustes_fiscais_ativos || []).length > 0 ? (
                      <span
                        className="erp-badge-info text-[10px] inline-block"
                        title="Classificação fiscal ajustada manualmente (auditada)"
                      >
                        Ajustado
                      </span>
                    ) : null}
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
                <div className="grid grid-cols-1 gap-4 px-4 pb-4 md:grid-cols-2">
                <section className="min-w-0 space-y-3">
                  <h3 className="text-xs font-medium uppercase tracking-wide">Origem (NF-e XML)</h3>
                <div>
                  <div className="flex flex-col gap-1">
                    <span>{numItem}</span>
                    {it.item_pedido_compra_id ? (
                      <span className="erp-badge-success text-[10px] w-fit">Com pedido</span>
                    ) : (
                      <span className="erp-badge-warning text-[10px] w-fit">Sem pedido</span>
                    )}
                  </div>
                </div>
                <div>
                  <div>{it.dados_nf?.codigo_fornecedor || '—'}</div>
                  <div className="text-xs text-muted-foreground">{it.dados_nf?.descricao_fornecedor || '—'}</div>
                </div>
                {modoTecnico ? (
                <div className="text-xs whitespace-nowrap">
                  {it.dados_nf?.ncm || '—'} / {it.dados_nf?.cfop || '—'}
                </div>
                ) : null}
                <div>
                  Quantidade da nota: {Number(it.quantidade_nf || 0).toFixed(3)} {it.unidade_nf}
                </div>
                </section>
                <section className="min-w-0 space-y-3">
                  <h3 className="text-xs font-medium uppercase tracking-wide">Destino (ERP / regra fiscal)</h3>
                <div className="min-w-0">
                  {(() => {
                    const rf = it.resultado_fiscal;
                    const trib = it.tributos_nf;
                    const cstLabel = [trib?.cst_icms, trib?.csosn].filter(Boolean).join(' / ') || '—';
                    const msg = mensagemFiscalEntrada(rf);
                    const criarRegraUrl = buildCriarRegraFiscalEntradaUrl(rf, dados?.resumo_fiscal);
                    const cfopNf = (rf?.cfop_nf || it.dados_nf?.cfop || '').trim();
                    const cfopEntradaEsp = (rf?.cfop_entrada_esperado || '').trim();
                    const cenario =
                      (rf?.descricao_cenario || '').trim() || (rf?.regra_nome || '').trim() || 'Sem regra';
                    const tituloMatch = tituloMatchRegraFiscal(rf);
                    const motivosMatch = (rf?.regra_match_motivos || []).filter(
                      (motivo) => motivo !== 'Critérios gerais',
                    );
                    return (
                      <div className="space-y-1 text-[10px]">
                        {modoTecnico && cfopNf ? (
                          <div className="text-muted-foreground font-mono">
                            CFOP fornecedor: {cfopNf}
                            {cfopEntradaEsp ? ` · CFOP esperado (ERP): ${cfopEntradaEsp}` : ''}
                          </div>
                        ) : null}
                        {modoTecnico && (rf?.ncm_nf || dados?.resumo_fiscal) ? (
                          <div className="text-muted-foreground">
                            NCM {rf?.ncm_nf || '—'} · UF {dados?.resumo_fiscal?.uf_origem || '*'}→
                            {dados?.resumo_fiscal?.uf_destino || '*'}
                          </div>
                        ) : null}
                        {modoTecnico
                          ? (() => {
                              const impResumo = resumoImpostosLinha(
                                trib as Record<string, string | undefined> | undefined,
                              );
                              return impResumo ? (
                                <div
                                  className="text-muted-foreground line-clamp-2"
                                  title="CST de entrada (convertido do XML do fornecedor)"
                                >
                                  {impResumo}
                                </div>
                              ) : (
                                <div className="text-muted-foreground">CST: {cstLabel}</div>
                              );
                            })()
                          : null}
                        {modoTecnico ? (
                          <div className="truncate font-medium" title={tituloMatch ? `${cenario}\n${tituloMatch}` : cenario}>
                            {motivosMatch.length ? `Match: ${motivosMatch.join(' · ')}` : cenario}
                          </div>
                        ) : null}
                        {modoTecnico && (rf?.divergencias?.length ?? 0) > 0 ? (
                          <ul
                            className={
                              rf?.regra_generico === true
                                ? 'text-muted-foreground space-y-0.5'
                                : 'text-amber-700 dark:text-amber-300 space-y-0.5'
                            }
                            title={rf?.regra_generico === true ? REGRA_GENERICA_TOOLTIP : undefined}
                          >
                            {divergenciasFiscaisResumo(rf, 3).map((d) => (
                              <li key={d} className="truncate" title={d}>
                                {d}
                              </li>
                            ))}
                          </ul>
                        ) : null}
                        {msg ? (
                          <div
                            className={
                              rf?.regra_generico === true
                                ? 'text-muted-foreground line-clamp-3'
                                : 'text-amber-700 dark:text-amber-300 line-clamp-3'
                            }
                            title={rf?.regra_generico === true ? `${REGRA_GENERICA_TOOLTIP}\n${msg}` : msg}
                          >
                            {msg}
                          </div>
                        ) : null}
                        {(() => {
                          const ajustesAtivos = rf?.ajustes_fiscais_ativos || [];
                          const exibir =
                            modoTecnico ||
                            (rf?.divergencias?.length ?? 0) > 0 ||
                            ajustesAtivos.length > 0;
                          if (!exibir) return null;
                          return (
                            <div className="space-y-1 pt-1">
                              {ajustesAtivos.length > 0 ? (
                                <div
                                  className="text-muted-foreground line-clamp-2"
                                  title={ajustesAtivos
                                    .map((a) => `${a.rotulo}: ${a.valor_xml || '—'} → ${a.valor_efetivo || '—'}`)
                                    .join('\n')}
                                >
                                  Ajustado manualmente: {ajustesAtivos.map((a) => a.rotulo).join(', ')}
                                </div>
                              ) : null}
                              <div className="flex flex-wrap items-center gap-2">
                                <button
                                  type="button"
                                  className="erp-btn-outline erp-btn-sm"
                                  onClick={() => setFiscalAjusteItem({ id: it.id, numero: numItem })}
                                >
                                  Ajustar Classificação Fiscal
                                </button>
                                <button
                                  type="button"
                                  className="text-primary underline"
                                  onClick={() => setFiscalHistoricoItem({ id: it.id, numero: numItem })}
                                >
                                  Ver histórico de ajustes
                                </button>
                              </div>
                            </div>
                          );
                        })()}
                        {rf?.status === 'SEM_REGRA' ? (
                          <Link
                            to={criarRegraUrl}
                            className="text-primary underline block truncate"
                            title="Abrir cadastro de regra fiscal de entrada"
                          >
                            {modoTecnico ? 'Criar regra fiscal de entrada' : 'Criar regra fiscal'}
                          </Link>
                        ) : null}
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
                <div>
                  <h4 className="mb-1 text-xs font-medium">Corrida / lote</h4>
                  {it.status === 'IGNORADO' ? (
                    <span className="text-xs text-muted-foreground">—</span>
                  ) : itemUsaSplitCorrida(it) ? (
                    <div className="space-y-1">
                      <CorridaSplitEditor
                        qtyAlvo={qtyAlvoItemConferencia(it)}
                        unidade={
                          it.unidade_estoque_calculada
                          || produtosMap.get(it.produto_id || 0)?.unidade_estoque_efetiva
                          || it.unidade_nf
                          || 'UN'
                        }
                        splits={it.corridas_split || []}
                        disabled={estoqueJaAplicado}
                        onChange={(corridas_split) => acoes.updateItem(it.id, { corridas_split, corrida: '', lote: '' })}
                      />
                      {!estoqueJaAplicado ? (
                        <button
                          type="button"
                          className="text-[11px] text-primary hover:underline"
                          onClick={() => acoes.updateItem(it.id, { corridas_split: [], corrida: '', lote: '' })}
                        >
                          Usar corrida única
                        </button>
                      ) : null}
                    </div>
                  ) : (
                    <div className="space-y-1 min-w-0 sm:min-w-[9rem]">
                      <div className="grid grid-cols-2 gap-1">
                        <input
                          className="erp-input h-8 text-xs"
                          placeholder="Corrida"
                          value={it.corrida || ''}
                          disabled={estoqueJaAplicado}
                          onChange={(e) => acoes.updateItem(it.id, { corrida: normalizeOperationalInput(e.target.value) })}
                        />
                        <input
                          className="erp-input h-8 text-xs"
                          placeholder="Lote"
                          value={it.lote || ''}
                          disabled={estoqueJaAplicado}
                          onChange={(e) => acoes.updateItem(it.id, { lote: normalizeOperationalInput(e.target.value) })}
                        />
                      </div>
                      {!estoqueJaAplicado ? (
                        <div className="flex flex-col gap-0.5">
                          <button
                            type="button"
                            className="text-[11px] text-primary hover:underline text-left"
                            onClick={() =>
                              acoes.updateItem(it.id, {
                                corridas_split: criarSplitsIniciais(qtyAlvoItemConferencia(it)),
                                corrida: '',
                                lote: '',
                              })
                            }
                          >
                            Dividir por corrida
                          </button>
                          <button
                            type="button"
                            className="text-[11px] text-primary hover:underline text-left"
                            onClick={() => {
                              const produto = it.produto_id ? produtosMap.get(it.produto_id) : null;
                              const modoComp = itemControlaComposicaoFisica(it, produto);
                              const tipoComp = itemTipoComposicaoFisica(it, produto);
                              const fatores = fatoresEquivalenciaDoProduto(produto);
                              const col = colunaAlvoEquivalenciaNf(it.unidade_nf);
                              acoes.updateItem(it.id, {
                                equivalencias: criarEquivalenciasIniciais(
                                  Number(it.quantidade_nf || 0),
                                  col,
                                  {
                                    modoComposicaoFisica: modoComp,
                                    tipoComposicaoFisica: tipoComp,
                                    comprimentoPadraoBarraM: fatores.comprimentoPadraoBarraM,
                                    unidadeNf: it.unidade_nf,
                                    fatores,
                                  },
                                ),
                              });
                            }}
                          >
                            {itemControlaComposicaoFisica(
                              it,
                              it.produto_id ? produtosMap.get(it.produto_id) : null,
                            )
                              ? 'Informar composição'
                              : 'Informar equivalência'}
                          </button>
                        </div>
                      ) : null}
                    </div>
                  )}
                </div>
                <div>
                  <h4 className="mb-1 text-xs font-medium">{modoTecnico ? 'Estoque calculado' : 'Conversão'}</h4>
                  {it.status === 'IGNORADO' ? (
                    <span className="text-xs text-muted-foreground">—</span>
                  ) : itemUsaEquivalenciaEntrada(it) ? (
                    <div className="space-y-1">
                      <EquivalenciaEntradaEditor
                        qtyAlvo={Number(it.quantidade_nf || 0)}
                        unidadeAlvo={it.unidade_nf || 'M'}
                        colunaAlvo={colunaAlvoEquivalenciaNf(it.unidade_nf)}
                        equivalencias={it.equivalencias || []}
                        fatores={fatoresEquivalenciaDoProduto(
                          it.produto_id ? produtosMap.get(it.produto_id) : null,
                        )}
                        modoComposicaoFisica={itemControlaComposicaoFisica(
                          it,
                          it.produto_id ? produtosMap.get(it.produto_id) : null,
                        )}
                        tipoComposicaoFisica={itemTipoComposicaoFisica(
                          it,
                          it.produto_id ? produtosMap.get(it.produto_id) : null,
                        )}
                        disabled={estoqueJaAplicado}
                        onChange={(equivalencias) => acoes.updateItem(it.id, { equivalencias })}
                      />
                      {!estoqueJaAplicado ? (
                        <button
                          type="button"
                          className="text-[11px] text-primary hover:underline"
                          onClick={() => acoes.updateItem(it.id, { equivalencias: [] })}
                        >
                          Remover {itemControlaComposicaoFisica(
                            it,
                            it.produto_id ? produtosMap.get(it.produto_id) : null,
                          )
                            ? 'composição'
                            : 'equivalência'}
                        </button>
                      ) : null}
                      {Number(it.quantidade_estoque_calculada || 0) > 0 ? (
                        <div className="text-[11px] text-muted-foreground">
                          Estoque calc.: {Number(it.quantidade_estoque_calculada).toFixed(3)}{' '}
                          {it.unidade_estoque_calculada || '—'}
                          {Number(it.peso_total_kg || 0) > 0
                            ? ` · ${Number(it.peso_total_kg).toFixed(3)} kg`
                            : ''}
                        </div>
                      ) : null}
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
                  ) : (
                    <>
                      {Number(it.quantidade_estoque_calculada || 0).toFixed(3)}{' '}
                      {it.unidade_estoque_calculada || produtosMap.get(it.produto_id || 0)?.unidade_estoque_efetiva || '—'}
                    </>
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
                <div className="min-w-0">
                  <label className="mb-1 block text-xs font-medium" htmlFor={`${camposId}-status-${it.id}`}>
                    Status
                  </label>
                  <select
                    id={`${camposId}-status-${it.id}`}
                    className="erp-select h-8 text-xs w-full"
                    value={it.status}
                    onChange={(e) =>
                      acoes.updateItem(it.id, {
                        status: normalizeOperationalInput(e.target.value) as ItemConferenciaNFeEntrada['status'],
                      })
                    }
                  >
                    <option value="PENDENTE_PRODUTO">{labelStatusConferenciaItem('PENDENTE_PRODUTO')}</option>
                    <option value="PRODUTO_VINCULADO">{labelStatusConferenciaItem('PRODUTO_VINCULADO')}</option>
                    <option value="CONFERIDO">{labelStatusConferenciaItem('CONFERIDO')}</option>
                    <option value="DIVERGENTE">{labelStatusConferenciaItem('DIVERGENTE')}</option>
                    <option value="IGNORADO">{labelStatusConferenciaItem('IGNORADO')}</option>
                  </select>
                  {it.status === 'IGNORADO' ? (
                    <>
                      <label className="sr-only" htmlFor={`${camposId}-motivo-ignorado-${it.id}`}>
                        Motivo para ignorar
                      </label>
                      <input
                        id={`${camposId}-motivo-ignorado-${it.id}`}
                        className="erp-input h-8 text-xs mt-1"
                        placeholder="Motivo para ignorar"
                        value={it.motivo_ignorado || ''}
                        onChange={(e) =>
                          acoes.updateItem(it.id, { motivo_ignorado: normalizeOperationalInput(e.target.value) })
                        }
                      />
                    </>
                  ) : null}
                </div>
                </section>
                </div>
              </ItemConferenciaCompacto>
              );
            })}
        </div>
      </div>
      <div className="erp-card p-4 mt-4">
          {dados?.divergencias_aceitas ? (
            <div className="erp-card p-4 mt-4">
              <span className="erp-badge-success text-[10px]">Diferenças aceitas ✓</span>
            </div>
          ) : (
            <button
              type="button"
              className="erp-button--primary w-full"
              onClick={async () => {
                setLoading(true);
                try {
                  const payload = {
                    divergencias_aceitas: true,
                  };
                  const next = await nfeEntradaConferenciaService.salvar(nfId, payload);
                  if (!ativoRef.current) return;
                  acoes.setDados(next);
                  await acoes.hydrateProdutoCache(next);
                  if (ativoRef.current) toast.success('Diferenças aceitas e salvas');
                } catch (err) {
                  if (ativoRef.current) toast.error('Não foi possível salvar divergências');
                } finally {
                  if (ativoRef.current) setLoading(false);
                }
              }}
              disabled={loading}
            >
              {loading ? 'Salvando...' : 'Aceitar diferenças e salvar'}
            </button>
          )}
          <textarea
            className="erp-input w-full min-h-[88px]"
            placeholder="Observação das diferenças (se houver)"
            value={dados?.observacao_divergencias || ''}
            onChange={(e) =>
              dados && acoes.setDados({ ...dados, observacao_divergencias: normalizeOperationalInput(e.target.value) })
            }
          />
        </div>
      {/**
       * Sprint 3.18-3 (upgrade de UX): barra agrupada, única fonte de ações nos dois modos
       * (decisão do PO — o cabeçalho do FormShell ficou só com título, pipeline e voltar).
       * Grupo navegação | grupo conferência | grupo operacional. Os handlers são os mesmos de
       * sempre; mudaram o rótulo, o agrupamento e os gates: 'Finalizar conferência' habilita em
       * PENDENTE|CONFERIDA e 'Aplicar estoque' só habilita em CONFERIDA. 'Gerar Financeiro' não
       * entrou aqui porque o gatilho já existe no bloco de Financeiro (NFeEntradaFinanceiroAcoes).
       */}
      <div
        data-testid="barra-acoes-conferencia"
        className="mt-4 flex flex-col-reverse items-stretch gap-3 sm:flex-row sm:flex-wrap sm:items-center sm:justify-end"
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
          <button type="button" className="erp-btn-outline w-full sm:w-auto justify-center" onClick={() => void salvar()} disabled={busy}>
            {dados?.financeiro?.possui_pendencias_operacionais
              ? 'Salvar com pendências'
              : 'Salvar rascunho'}
          </button>
          <button
            type="button"
            className="erp-btn-primary w-full sm:w-auto justify-center"
            onClick={() => void preparar()}
            disabled={busy || !podeFinalizarConferencia}
            title={
              podeFinalizarConferencia
                ? undefined
                : 'A conferência já foi finalizada; use Reabrir para correção antes de editar de novo.'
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
        <p className="text-xs text-emerald-700 mt-3 max-w-3xl ml-auto text-right">
          Estoque aplicado em{' '}
          {dados?.estoque_aplicado_em ? new Date(dados.estoque_aplicado_em).toLocaleString('pt-BR') : '—'}.
        </p>
      ) : (
        <p className="text-xs text-muted-foreground mt-3 max-w-3xl ml-auto text-right">
          Finalizar encerra a revisão da nota. Aplicar estoque só depois, quando você confirmar.
        </p>
      )}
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
      ) : null}

      <FiscalAdjustmentModal
        open={fiscalAjusteItem !== null}
        itemId={fiscalAjusteItem?.id ?? null}
        numeroItem={fiscalAjusteItem?.numero ?? ''}
        fornecedor={dados?.fornecedor_nome ?? ''}
        onOpenChange={(aberto) => { if (!aberto) setFiscalAjusteItem(null); }}
        onApplied={async () => {
          if (!ativoRef.current) return;
          await acoes.load(nfId);
          notifyUpdated();
        }}
      />
      <FiscalHistoricoModal
        open={fiscalHistoricoItem !== null}
        itemId={fiscalHistoricoItem?.id ?? null}
        numeroItem={fiscalHistoricoItem?.numero ?? ''}
        onOpenChange={(aberto) => { if (!aberto) setFiscalHistoricoItem(null); }}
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
