import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  Ban,
  Check,
  CheckCheck,
  Clock3,
  Download,
  ExternalLink,
  FileCheck2,
  FileText,
  PackageCheck,
  Plus,
  Printer,
  RefreshCw,
  Save,
  Trash2,
} from 'lucide-react';
import { toast } from 'sonner';
import { PageHeader } from '@/components/PageHeader';
import { InlineConfirmationSection, type InlineConfirmation } from '@/components/pattern/InlineConfirmationSection';
import { Chatter } from '@/components/layout/Chatter';
import { NexusCard } from '@/components/nexus/NexusCard';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { ClienteComercialField } from '@/components/comercial/ClienteComercialField';
import { AsyncAutocomplete } from '@/components/ui/AsyncAutocomplete';
import { fornecedoresService } from '@/services/api/fornecedores';
import { transportadorasService } from '@/services/api/transportadoras';
import { expedicaoService } from '@/services/api/expedicao';
import { fiscalRedesenhoService, type Mdfe } from '@/services/api/fiscalRedesenho';
import { AvisosClienteExpedicao } from '@/components/expedicao/AvisosClienteExpedicao';
import { motoristaService } from '@/services/api/motorista';
import { apiErrorMessage } from '@/services/api/config';
import { PopupBlockedError, visualizarPdfEmNovaAba } from '@/lib/downloadBlobFile';
import type { Cliente, Fornecedor, Transportadora } from '@/types';
import {
  STATUS_EXPEDICAO,
  TIPOS_OPERACAO_EXPEDICAO,
  type ExpedicaoEvento,
  type ExpedicaoItem,
  type ExpedicaoPayload,
  type ExpedicaoPrefillOrigem,
  type ExpedicaoVinculoOpcao,
  type ItemExpedicao,
  type ItemExpedicaoResumo,
  type StatusExpedicao,
  type TipoOperacaoExpedicao,
} from '@/types/expedicao';
import {
  fmtDateTimeBr,
  isStatusTerminalExpedicao,
  LABEL_STATUS_EXPEDICAO,
  LABEL_TIPO_OPERACAO,
  transicoesPermitidasExpedicao,
} from '@/lib/expedicaoUi';

type FormState = {
  tipo_operacao: TipoOperacaoExpedicao;
  status: StatusExpedicao;
  motorista_nome: string;
  motorista_documento: string;
  telefone_motorista: string;
  placa_veiculo: string;
  motorista_usuario: string;
  destino_tipo: string;
  rota_data: string;
  rota_ordem: string;
  volumes: string;
  peso_bruto: string;
  peso_liquido: string;
  data_prevista_retirada: string;
  data_prevista_entrega: string;
  data_hora_retirada_real: string;
  data_hora_entrega_real: string;
  observacoes: string;
  ocorrencia_descricao: string;
};

const emptyForm = (): FormState => ({
  tipo_operacao: 'ESTOQUE_PROPRIO',
  status: 'RASCUNHO',
  motorista_nome: '',
  motorista_documento: '',
  telefone_motorista: '',
  placa_veiculo: '',
  motorista_usuario: '',
  destino_tipo: '',
  rota_data: '',
  rota_ordem: '',
  volumes: '',
  peso_bruto: '',
  peso_liquido: '',
  data_prevista_retirada: '',
  data_prevista_entrega: '',
  data_hora_retirada_real: '',
  data_hora_entrega_real: '',
  observacoes: '',
  ocorrencia_descricao: '',
});

function toLocalInput(iso: string | null | undefined): string {
  if (!iso) return '';
  if (iso.length >= 16 && iso.includes('T')) return iso.slice(0, 16);
  return iso.slice(0, 10);
}

function parseDecimalField(v: string): string | null {
  const s = v.trim().replace(',', '.');
  if (!s) return null;
  const n = Number(s);
  return Number.isFinite(n) && n >= 0 ? s : null;
}

function parseVolumes(v: string): number {
  const s = v.trim();
  if (!s) return 0;
  const n = Number(s.replace(',', '.'));
  return Number.isFinite(n) && n >= 0 ? Math.trunc(n) : 0;
}

function toApiDateTime(v: string): string | null {
  const s = v.trim();
  if (!s) return null;
  return s.length === 16 ? `${s}:00` : s;
}

function positiveIntParam(raw: string | null): number | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  if (!/^[1-9]\d*$/.test(trimmed)) return null;
  const num = Number(trimmed);
  return Number.isSafeInteger(num) ? num : null;
}

function safeReturnToParam(raw: string | null): string | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  if (!trimmed.startsWith('/') || trimmed.startsWith('//')) return null;
  return trimmed;
}

function makeOpcao(id: number | null | undefined, titulo: string, subtitulo = ''): ExpedicaoVinculoOpcao | null {
  if (!id) return null;
  return { id, titulo: titulo || `#${id}`, subtitulo };
}

function formFromItem(item: ExpedicaoItem): FormState {
  return {
    tipo_operacao: item.tipo_operacao,
    status: item.status,
    motorista_nome: item.motorista_nome || '',
    motorista_documento: item.motorista_documento || '',
    telefone_motorista: item.telefone_motorista || '',
    placa_veiculo: item.placa_veiculo || '',
    motorista_usuario: item.motorista_usuario ? String(item.motorista_usuario) : '',
    destino_tipo: item.destino_tipo || '',
    rota_data: item.rota_data || '',
    rota_ordem: item.rota_ordem ? String(item.rota_ordem) : '',
    volumes: item.volumes != null ? String(item.volumes) : '',
    peso_bruto: item.peso_bruto ?? '',
    peso_liquido: item.peso_liquido ?? '',
    data_prevista_retirada: toLocalInput(item.data_prevista_retirada),
    data_prevista_entrega: toLocalInput(item.data_prevista_entrega),
    data_hora_retirada_real: toLocalInput(item.data_hora_retirada_real),
    data_hora_entrega_real: toLocalInput(item.data_hora_entrega_real),
    observacoes: item.observacoes || '',
    ocorrencia_descricao: item.ocorrencia_descricao || '',
  };
}

const ExpedicaoDetalhe = () => {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const [searchParams] = useSearchParams();

  const isNova = id === undefined || id === 'nova';
  const idValido = !isNova && /^[1-9]\d*$/.test(id) && Number.isSafeInteger(Number(id));
  const nfeParamId = positiveIntParam(searchParams.get('nfe_saida_id'));
  const pvParamId = positiveIntParam(searchParams.get('pedido_venda_id'));
  const alocParamId = positiveIntParam(searchParams.get('alocacao_atendimento_id'));
  const returnTo = safeReturnToParam(searchParams.get('return_to'));

  const [expedicao, setExpedicao] = useState<ExpedicaoItem | null>(null);
  const [opcoesMotorista, setOpcoesMotorista] = useState<Array<{ id: number; nome: string }>>([]);

  useEffect(() => {
    motoristaService.opcoes().then(setOpcoesMotorista).catch(() => setOpcoesMotorista([]));
  }, []);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [loading, setLoading] = useState(!isNova && idValido);
  const [loadError, setLoadError] = useState<string | null>(
    !isNova && !idValido ? 'Identificador de expedição inválido.' : null,
  );
  const [attempt, setAttempt] = useState(0);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [prefillLoading, setPrefillLoading] = useState(false);
  const [etiquetaLoading, setEtiquetaLoading] = useState(false);
  const [romaneioLoading, setRomaneioLoading] = useState(false);
  const [canhotoLoading, setCanhotoLoading] = useState(false);
  const [canhotoError, setCanhotoError] = useState<string | null>(null);
  const [canhotoRecebedor, setCanhotoRecebedor] = useState('');
  const [canhotoDocumento, setCanhotoDocumento] = useState('');
  const [canhotoObs, setCanhotoObs] = useState('');
  const [canhotoEntregaEm, setCanhotoEntregaEm] = useState('');
  const [canhotoMarcarEntregue, setCanhotoMarcarEntregue] = useState(false);
  const [canhotoArquivo, setCanhotoArquivo] = useState<File | null>(null);

  const [selCliente, setSelCliente] = useState<Cliente | null>(null);
  const [selFornecedor, setSelFornecedor] = useState<Fornecedor | null>(null);
  const [selTransportadora, setSelTransportadora] = useState<Transportadora | null>(null);

  const [selPedidoVenda, setSelPedidoVenda] = useState<ExpedicaoVinculoOpcao | null>(null);
  const [selPedidoCompra, setSelPedidoCompra] = useState<ExpedicaoVinculoOpcao | null>(null);
  const [selFaturamento, setSelFaturamento] = useState<ExpedicaoVinculoOpcao | null>(null);
  const [selNfeSaida, setSelNfeSaida] = useState<ExpedicaoVinculoOpcao | null>(null);
  const [selAlocacao, setSelAlocacao] = useState<ExpedicaoVinculoOpcao | null>(null);
  const [selNfeEntrada, setSelNfeEntrada] = useState<ExpedicaoVinculoOpcao | null>(null);
  const [selCteEntrada, setSelCteEntrada] = useState<ExpedicaoVinculoOpcao | null>(null);

  const [pedidoClienteNumero, setPedidoClienteNumero] = useState('');
  const [nfeMeta, setNfeMeta] = useState<{
    id: number;
    numero: string;
    chave_acesso: string;
    status: string;
    autorizada: boolean;
    numeracao_volumes: string;
    modalidade_frete: string;
  } | null>(null);
  const [syncNfeLoading, setSyncNfeLoading] = useState(false);
  const [expedicoesExistentes, setExpedicoesExistentes] = useState<
    ExpedicaoPrefillOrigem['expedicoes_existentes']
  >([]);

  const [eventos, setEventos] = useState<ExpedicaoEvento[]>([]);
  const [eventosLoading, setEventosLoading] = useState(false);

  const [itens, setItens] = useState<ItemExpedicao[]>([]);
  const [itensResumo, setItensResumo] = useState<ItemExpedicaoResumo>({
    total: 0,
    conferidos: 0,
    pendentes: 0,
    pronto_para_transito: true,
  });
  const [itensLoading, setItensLoading] = useState(false);
  const [itemActionBusy, setItemActionBusy] = useState(false);
  const [itensError, setItensError] = useState<string | null>(null);
  const [qtdDraft, setQtdDraft] = useState<Record<number, string>>({});
  const [loteDraft, setLoteDraft] = useState<Record<number, string>>({});
  const [motivoDraft, setMotivoDraft] = useState<Record<number, string>>({});
  const [novoItemDescricao, setNovoItemDescricao] = useState('');
  const [novoItemQtd, setNovoItemQtd] = useState('1');
  const [novoItemUnidade, setNovoItemUnidade] = useState('UN');
  const [novoItemLote, setNovoItemLote] = useState('');

  const [novoStatus, setNovoStatus] = useState<StatusExpedicao | ''>('');
  const [ocorrenciaAcao, setOcorrenciaAcao] = useState('');
  const [motivoCancelamento, setMotivoCancelamento] = useState('');
  const [acaoStatusLoading, setAcaoStatusLoading] = useState(false);
  const [confirmacaoPendente, setConfirmacaoPendente] = useState<InlineConfirmation | null>(null);

  const buscarFornecedor = useCallback(
    (term: string, limit?: number) => fornecedoresService.search(term, limit ?? 25),
    [],
  );
  const buscarTransportadora = useCallback(
    (term: string, limit?: number) => transportadorasService.search(term, limit ?? 25),
    [],
  );
  const buscarPedidoVenda = useCallback(
    (term: string, limit?: number) =>
      expedicaoService.opcoesVinculos('pedido_venda', term, { limit: limit ?? 20 }),
    [],
  );
  const buscarPedidoCompra = useCallback(
    (term: string, limit?: number) =>
      expedicaoService.opcoesVinculos('pedido_compra', term, { limit: limit ?? 20 }),
    [],
  );
  const buscarFaturamento = useCallback(
    (term: string, limit?: number) =>
      expedicaoService.opcoesVinculos('faturamento', term, {
        limit: limit ?? 20,
        pedido_venda_id: selPedidoVenda?.id ?? null,
      }),
    [selPedidoVenda?.id],
  );
  const buscarNfeSaida = useCallback(
    (term: string, limit?: number) =>
      expedicaoService.opcoesVinculos('nfe_saida', term, { limit: limit ?? 20 }),
    [],
  );
  const buscarAlocacao = useCallback(
    (term: string, limit?: number) =>
      expedicaoService.opcoesVinculos('alocacao_atendimento', term, { limit: limit ?? 20 }),
    [],
  );
  const buscarNfeEntrada = useCallback(
    (term: string, limit?: number) =>
      expedicaoService.opcoesVinculos('nfe_entrada', term, { limit: limit ?? 20 }),
    [],
  );
  const buscarCteEntrada = useCallback(
    (term: string, limit?: number) =>
      expedicaoService.opcoesVinculos('cte_entrada', term, { limit: limit ?? 20 }),
    [],
  );

  const loadEventos = useCallback((expedicaoId: number) => {
    const fn = expedicaoService.eventos;
    if (typeof fn !== 'function') return;
    setEventosLoading(true);
    fn(expedicaoId, { limit: 50 })
      .then((res) => setEventos(res.results || []))
      .catch(() => setEventos([]))
      .finally(() => setEventosLoading(false));
  }, []);

  const sincronizarListaItens = useCallback((lista: ItemExpedicao[], resumo?: ItemExpedicaoResumo) => {
    setItens(lista);
    const total = resumo?.total ?? lista.length;
    const conferidos = resumo?.conferidos ?? lista.filter((it) => it.conferido).length;
    const pendentes = resumo?.pendentes ?? Math.max(0, total - conferidos);
    setItensResumo({
      total,
      conferidos,
      pendentes,
      pronto_para_transito: resumo?.pronto_para_transito ?? pendentes === 0,
    });
    const nextQtd: Record<number, string> = {};
    const nextLote: Record<number, string> = {};
    for (const it of lista) {
      nextQtd[it.id] = it.quantidade_separada ?? '0';
      nextLote[it.id] = it.lote_corrida ?? '';
    }
    setQtdDraft(nextQtd);
    setLoteDraft(nextLote);
  }, []);

  const loadItens = useCallback(
    (expedicaoId: number) => {
      const fn = expedicaoService.listarItens;
      if (typeof fn !== 'function') return;
      setItensLoading(true);
      setItensError(null);
      fn(expedicaoId)
        .then((res) => sincronizarListaItens(res.results || [], res.resumo))
        .catch(() => {
          setItens([]);
          setItensError('Não foi possível carregar os itens da expedição.');
        })
        .finally(() => setItensLoading(false));
    },
    [sincronizarListaItens],
  );

  const aplicarPrefill = useCallback((data: ExpedicaoPrefillOrigem, sobreescreverTipo = false) => {
    if (data.cliente) {
      setSelCliente({ id: data.cliente, razao_social: data.cliente_nome } as Cliente);
    }
    if (data.fornecedor) {
      setSelFornecedor({ id: data.fornecedor, razao_social: data.fornecedor_nome } as Fornecedor);
    }
    if (data.transportadora) {
      setSelTransportadora({ id: data.transportadora, razao_social: data.transportadora_nome } as Transportadora);
    }
    if (data.pedido_venda) {
      setSelPedidoVenda(makeOpcao(data.pedido_venda, data.pedido_venda_numero || `PV #${data.pedido_venda}`));
    }
    if (data.pedido_compra) {
      setSelPedidoCompra(makeOpcao(data.pedido_compra, data.pedido_compra_numero || `PC #${data.pedido_compra}`));
    }
    if (data.faturamento) {
      setSelFaturamento(makeOpcao(data.faturamento, data.faturamento_numero || `FAT #${data.faturamento}`));
    }
    if (data.nfe_saida) {
      setSelNfeSaida(makeOpcao(data.nfe_saida, `NF-e ${data.nfe_saida_numero || data.nfe_saida}`));
      setNfeMeta({
        id: data.nfe_saida,
        numero: data.nfe_saida_numero || String(data.nfe_saida),
        chave_acesso: data.nfe_saida_chave_acesso || '',
        status: data.nfe_saida_status || '',
        autorizada: Boolean(data.nfe_saida_autorizada),
        numeracao_volumes: data.nfe_saida_numeracao_volumes || '',
        modalidade_frete: data.nfe_saida_modalidade_frete || '',
      });
    }
    if (data.alocacao_atendimento) {
      setSelAlocacao(makeOpcao(data.alocacao_atendimento, `Alocação #${data.alocacao_atendimento}`));
    }
    if (data.nfe_entrada) {
      setSelNfeEntrada(makeOpcao(data.nfe_entrada, `NF-e Ent. ${data.nfe_entrada_numero || data.nfe_entrada}`));
    }
    if (data.cte_entrada) {
      setSelCteEntrada(makeOpcao(data.cte_entrada, `CT-e ${data.cte_entrada_numero || data.cte_entrada}`));
    }
    if (data.pedido_cliente_numero) {
      setPedidoClienteNumero(data.pedido_cliente_numero);
    }
    setExpedicoesExistentes(data.expedicoes_existentes || []);
    setForm((prev) => ({
      ...prev,
      tipo_operacao: sobreescreverTipo && data.tipo_operacao_sugerido ? data.tipo_operacao_sugerido : prev.tipo_operacao,
      placa_veiculo: data.placa_veiculo || prev.placa_veiculo,
      volumes: data.volumes > 0 ? String(data.volumes) : prev.volumes,
      peso_bruto: data.peso_bruto || prev.peso_bruto,
      peso_liquido: data.peso_liquido || prev.peso_liquido,
    }));
  }, []);

  const carregarPrefillOrigem = useCallback(
    async (
      params: { nfe_saida_id?: number; pedido_venda_id?: number; alocacao_atendimento_id?: number },
      sobreescreverTipo = false,
      silencioso = false,
    ) => {
      if (typeof expedicaoService.preencherOrigem !== 'function') return;
      setPrefillLoading(true);
      try {
        const data = await expedicaoService.preencherOrigem(params);
        aplicarPrefill(data, sobreescreverTipo);
        if (!silencioso) {
          toast.success('Dados de origem pré-preenchidos na expedição.');
        }
      } catch (err) {
        if (!silencioso) {
          toast.error(apiErrorMessage(err, { fallback: 'Não foi possível pré-preencher os dados de origem.' }));
        }
      } finally {
        setPrefillLoading(false);
      }
    },
    [aplicarPrefill],
  );

  const hidratarDeItem = useCallback((loaded: ExpedicaoItem) => {
    setExpedicao(loaded);
    setForm(formFromItem(loaded));
    setSelCliente(loaded.cliente ? ({ id: loaded.cliente, razao_social: loaded.cliente_nome } as Cliente) : null);
    setSelFornecedor(
      loaded.fornecedor ? ({ id: loaded.fornecedor, razao_social: loaded.fornecedor_nome } as Fornecedor) : null,
    );
    setSelTransportadora(
      loaded.transportadora
        ? ({ id: loaded.transportadora, razao_social: loaded.transportadora_nome } as Transportadora)
        : null,
    );
    setSelPedidoVenda(makeOpcao(loaded.pedido_venda, loaded.pedido_venda_numero || `PV #${loaded.pedido_venda}`));
    setSelPedidoCompra(makeOpcao(loaded.pedido_compra, loaded.pedido_compra_numero || `PC #${loaded.pedido_compra}`));
    setSelFaturamento(makeOpcao(loaded.faturamento, loaded.faturamento_numero || `FAT #${loaded.faturamento}`));
    setSelNfeSaida(makeOpcao(loaded.nfe_saida, `NF-e ${loaded.nfe_saida_numero || loaded.nfe_saida}`));
    setNfeMeta(
      loaded.nfe_saida
        ? {
            id: loaded.nfe_saida,
            numero: loaded.nfe_saida_numero || String(loaded.nfe_saida),
            chave_acesso: loaded.nfe_saida_chave_acesso || '',
            status: loaded.nfe_saida_status || '',
            autorizada: Boolean(loaded.nfe_saida_autorizada),
            numeracao_volumes: loaded.nfe_saida_numeracao_volumes || '',
            modalidade_frete: loaded.nfe_saida_modalidade_frete || '',
          }
        : null,
    );
    setSelAlocacao(makeOpcao(loaded.alocacao_atendimento, `Alocação #${loaded.alocacao_atendimento}`));
    setSelNfeEntrada(makeOpcao(loaded.nfe_entrada, `NF-e Ent. ${loaded.nfe_entrada_numero || loaded.nfe_entrada}`));
    setSelCteEntrada(makeOpcao(loaded.cte_entrada, `CT-e ${loaded.cte_entrada_numero || loaded.cte_entrada}`));
    setPedidoClienteNumero(loaded.pedido_cliente_numero || '');
    const permitidas = transicoesPermitidasExpedicao(loaded.status, loaded.transicoes_permitidas);
    setNovoStatus(permitidas[0] || '');
    setOcorrenciaAcao(loaded.ocorrencia_descricao || '');
    setCanhotoRecebedor(loaded.recebedor_nome || '');
    setCanhotoDocumento(loaded.recebedor_documento || '');
    setCanhotoObs(loaded.canhoto_observacao || '');
    setCanhotoEntregaEm(toLocalInput(loaded.data_hora_entrega_real));
    setCanhotoMarcarEntregue(false);
    setCanhotoArquivo(null);
    setCanhotoError(null);
  }, []);

  useEffect(() => {
    if (isNova) {
      setExpedicao(null);
      setForm(emptyForm());
      setSelCliente(null);
      setSelFornecedor(null);
      setSelTransportadora(null);
      setSelPedidoVenda(null);
      setSelPedidoCompra(null);
      setSelFaturamento(null);
      setSelNfeSaida(null);
      setSelAlocacao(null);
      setSelNfeEntrada(null);
      setSelCteEntrada(null);
      setPedidoClienteNumero('');
      setNfeMeta(null);
      setExpedicoesExistentes([]);
      setEventos([]);
      sincronizarListaItens([]);
      setItensError(null);
      setLoadError(null);
      setFormError(null);
      setLoading(false);
      if (nfeParamId || pvParamId || alocParamId) {
        void carregarPrefillOrigem(
          {
            nfe_saida_id: nfeParamId ?? undefined,
            pedido_venda_id: pvParamId ?? undefined,
            alocacao_atendimento_id: alocParamId ?? undefined,
          },
          true,
          true,
        );
      }
      return;
    }

    if (!idValido) {
      setExpedicao(null);
      setLoadError('Identificador de expedição inválido.');
      setLoading(false);
      return;
    }

    let active = true;
    setLoading(true);
    setLoadError(null);
    expedicaoService.getById(Number(id)).then(
      (loaded) => {
        if (!active) return;
        hidratarDeItem(loaded);
        setFormError(null);
        setLoading(false);
        loadEventos(loaded.id);
        loadItens(loaded.id);
      },
      () => {
        if (!active) return;
        setLoadError('Não foi possível carregar a expedição.');
        setLoading(false);
      },
    );
    return () => {
      active = false;
    };
  }, [
    id,
    isNova,
    idValido,
    attempt,
    nfeParamId,
    pvParamId,
    alocParamId,
    carregarPrefillOrigem,
    hidratarDeItem,
    loadEventos,
    loadItens,
    sincronizarListaItens,
  ]);

  const terminal = Boolean(expedicao && isStatusTerminalExpedicao(expedicao.status));
  const transicoesPermitidas = useMemo(
    () => (expedicao ? transicoesPermitidasExpedicao(expedicao.status, expedicao.transicoes_permitidas) : []),
    [expedicao],
  );

  const handleSave = async () => {
    const temVinculo = Boolean(
      selCliente?.id ||
        selFornecedor?.id ||
        selPedidoVenda?.id ||
        selPedidoCompra?.id ||
        selFaturamento?.id ||
        selNfeSaida?.id ||
        selAlocacao?.id ||
        selNfeEntrada?.id ||
        selCteEntrada?.id,
    );
    if (!temVinculo) {
      setFormError('Informe ao menos cliente, fornecedor ou um vínculo operacional (NF-e, pedido, faturamento, etc.).');
      return;
    }

    setSaving(true);
    setFormError(null);
    try {
      const payload: ExpedicaoPayload = {
        tipo_operacao: form.tipo_operacao,
        status: form.status,
        cliente: selCliente?.id ?? null,
        fornecedor: selFornecedor?.id ?? null,
        transportadora: selTransportadora?.id ?? null,
        motorista_nome: form.motorista_nome.trim(),
        motorista_documento: form.motorista_documento.trim(),
        telefone_motorista: form.telefone_motorista.trim(),
        placa_veiculo: form.placa_veiculo.trim(),
        motorista_usuario: form.motorista_usuario ? Number(form.motorista_usuario) : null,
        destino_tipo: (form.destino_tipo || '') as ExpedicaoPayload['destino_tipo'],
        rota_data: form.rota_data || null,
        rota_ordem: parseVolumes(form.rota_ordem),
        volumes: parseVolumes(form.volumes),
        peso_bruto: parseDecimalField(form.peso_bruto),
        peso_liquido: parseDecimalField(form.peso_liquido),
        data_prevista_retirada: form.data_prevista_retirada || null,
        data_prevista_entrega: form.data_prevista_entrega || null,
        data_hora_retirada_real: toApiDateTime(form.data_hora_retirada_real),
        data_hora_entrega_real: toApiDateTime(form.data_hora_entrega_real),
        observacoes: form.observacoes.trim(),
        ocorrencia_descricao: form.ocorrencia_descricao.trim(),
        pedido_venda: selPedidoVenda?.id ?? null,
        pedido_compra: selPedidoCompra?.id ?? null,
        faturamento: selFaturamento?.id ?? null,
        nfe_saida: selNfeSaida?.id ?? null,
        alocacao_atendimento: selAlocacao?.id ?? null,
        nfe_entrada: selNfeEntrada?.id ?? null,
        cte_entrada: selCteEntrada?.id ?? null,
      };
      if (isNova) {
        const criada = await expedicaoService.create(payload);
        toast.success(`Expedição ${criada.codigo} criada.`);
        const destino = returnTo
          ? `/expedicao/${criada.id}?return_to=${encodeURIComponent(returnTo)}`
          : `/expedicao/${criada.id}`;
        navigate(destino, { replace: true });
      } else if (expedicao) {
        const atualizada = await expedicaoService.update(expedicao.id, payload);
        hidratarDeItem(atualizada);
        loadEventos(atualizada.id);
        toast.success('Expedição atualizada.');
      }
    } catch (err) {
      setFormError(apiErrorMessage(err, { fallback: 'Não foi possível salvar a expedição.' }));
    } finally {
      setSaving(false);
    }
  };

  const handleAlterarStatus = async () => {
    if (!expedicao || !novoStatus) return;
    setAcaoStatusLoading(true);
    setFormError(null);
    try {
      const atualizada = await expedicaoService.alterarStatus(expedicao.id, {
        status: novoStatus,
        ocorrencia_descricao: novoStatus === 'OCORRENCIA' ? ocorrenciaAcao : undefined,
      });
      hidratarDeItem(atualizada);
      loadEventos(atualizada.id);
      toast.success('Status da expedição atualizado.');
    } catch (err) {
      setFormError(apiErrorMessage(err, { fallback: 'Não foi possível alterar o status.' }));
    } finally {
      setAcaoStatusLoading(false);
    }
  };

  const handleCancelar = async () => {
    if (!expedicao) return;
    setAcaoStatusLoading(true);
    setFormError(null);
    try {
      const cancelada = await expedicaoService.cancelar(expedicao.id, motivoCancelamento);
      hidratarDeItem(cancelada);
      setMotivoCancelamento('');
      loadEventos(cancelada.id);
      toast.success('Expedição cancelada.');
    } catch (err) {
      setFormError(apiErrorMessage(err, { fallback: 'Não foi possível cancelar a expedição.' }));
    } finally {
      setAcaoStatusLoading(false);
    }
  };

  const handleExcluir = () => {
    if (!expedicao) return;
    navigate(`/expedicao/${expedicao.id}/excluir`, { state: { voltar: `/expedicao/${expedicao.id}` } });
  };

  const handleEtiquetas = async () => {
    if (!expedicao) return;
    setEtiquetaLoading(true);
    try {
      await visualizarPdfEmNovaAba(() => expedicaoService.etiquetasPdf(expedicao.id));
      toast.success(`Etiquetas ${expedicao.codigo} prontas para impressão.`);
    } catch (e) {
      const msg = e instanceof PopupBlockedError ? e.message : apiErrorMessage(e, { fallback: 'Não foi possível gerar etiquetas.' });
      toast.error(msg);
    } finally {
      setEtiquetaLoading(false);
    }
  };

  const handleRomaneio = async () => {
    if (!expedicao) return;
    setRomaneioLoading(true);
    try {
      await visualizarPdfEmNovaAba(() => expedicaoService.romaneioPdf(expedicao.id));
      toast.success(`Romaneio ${expedicao.codigo} pronto para impressão.`);
    } catch (e) {
      const msg = e instanceof PopupBlockedError ? e.message : apiErrorMessage(e, { fallback: 'Não foi possível gerar o romaneio PDF.' });
      toast.error(msg);
    } finally {
      setRomaneioLoading(false);
    }
  };

  const handleRegistrarCanhoto = async () => {
    if (!expedicao) return;
    if (!canhotoRecebedor.trim()) {
      setCanhotoError('Informe o nome de quem recebeu a entrega.');
      return;
    }
    setCanhotoLoading(true);
    setCanhotoError(null);
    try {
      const atualizada = await expedicaoService.registrarCanhoto(expedicao.id, {
        recebedor_nome: canhotoRecebedor.trim(),
        recebedor_documento: canhotoDocumento.trim(),
        canhoto_observacao: canhotoObs.trim(),
        data_hora_entrega_real: toApiDateTime(canhotoEntregaEm),
        marcar_entregue: canhotoMarcarEntregue,
        canhoto_arquivo: canhotoArquivo,
      });
      hidratarDeItem(atualizada);
      loadEventos(atualizada.id);
      toast.success('Canhoto / comprovante registrado.');
    } catch (err) {
      setCanhotoError(apiErrorMessage(err, { fallback: 'Não foi possível registrar o canhoto.' }));
    } finally {
      setCanhotoLoading(false);
    }
  };

  const handleAbrirComprovante = async () => {
    if (!expedicao) return;
    try {
      await visualizarPdfEmNovaAba(() => expedicaoService.canhotoArquivoBlob(expedicao.id));
    } catch (e) {
      const msg = e instanceof PopupBlockedError ? e.message : apiErrorMessage(e, { fallback: 'Não foi possível abrir o comprovante.' });
      toast.error(msg);
    }
  };

  const handleSincronizarNumeracaoNfe = async () => {
    if (!expedicao) return;
    setSyncNfeLoading(true);
    setFormError(null);
    try {
      const atualizada = await expedicaoService.sincronizarNumeracaoNfe(expedicao.id);
      hidratarDeItem(atualizada);
      loadEventos(atualizada.id);
      toast.success(`Código ${atualizada.codigo} aplicado na numeração de volumes (nVol) da NF-e.`);
    } catch (err) {
      setFormError(apiErrorMessage(err, { fallback: 'Não foi possível sincronizar a numeração de volumes na NF-e.' }));
    } finally {
      setSyncNfeLoading(false);
    }
  };

  const handleCarregarItensOrigem = async (origem: 'auto' | 'nfe_saida' | 'pedido_venda' | 'pedido_compra' | 'alocacao_atendimento') => {
    if (!expedicao) return;
    setItemActionBusy(true);
    setItensError(null);
    try {
      const res = await expedicaoService.carregarItensOrigem(expedicao.id, { origem });
      sincronizarListaItens(res.results || [], res.resumo);
      loadEventos(expedicao.id);
      toast.success(
        res.criados > 0
          ? `${res.criados} item(ns) carregado(s) da origem.`
          : 'Todos os itens dessa origem já estavam carregados.',
      );
    } catch (err) {
      setItensError(apiErrorMessage(err, { fallback: 'Não foi possível carregar itens da origem.' }));
    } finally {
      setItemActionBusy(false);
    }
  };

  const handleToggleConferenciaItem = async (item: ItemExpedicao) => {
    if (!expedicao) return;
    const proximoConferido = !item.conferido;
    const rawQtd = (qtdDraft[item.id] ?? item.quantidade_separada ?? '').trim().replace(',', '.');
    const parsedQtd = Number(rawQtd);
    const qtdEnviar =
      proximoConferido && (!Number.isFinite(parsedQtd) || parsedQtd <= 0) && Number(item.quantidade_prevista) > 0
        ? item.quantidade_prevista
        : rawQtd || '0';
    setItemActionBusy(true);
    setItensError(null);
    try {
      const atualizado = await expedicaoService.atualizarItem(expedicao.id, item.id, {
        quantidade_separada: qtdEnviar,
        lote_corrida: (loteDraft[item.id] ?? item.lote_corrida ?? '').trim(),
        conferido: proximoConferido,
        divergencia_separacao_motivo: (
          motivoDraft[item.id] ?? item.divergencia_separacao_motivo ?? ''
        ).trim(),
      });
      const novaLista = itens.map((row) => (row.id === atualizado.id ? atualizado : row));
      sincronizarListaItens(novaLista);
      loadEventos(expedicao.id);
      toast.success(proximoConferido ? 'Item marcado como conferido.' : 'Item marcado como pendente.');
    } catch (err) {
      setItensError(apiErrorMessage(err, { fallback: 'Não foi possível atualizar a conferência do item.' }));
    } finally {
      setItemActionBusy(false);
    }
  };

  const handleConferirTodos = async () => {
    if (!expedicao) return;
    setItemActionBusy(true);
    setItensError(null);
    try {
      const res = await expedicaoService.conferirTodosItens(expedicao.id);
      sincronizarListaItens(res.results || [], res.resumo);
      loadEventos(expedicao.id);
      toast.success(`${res.conferidos_lote} item(ns) conferido(s) em lote.`);
    } catch (err) {
      setItensError(apiErrorMessage(err, { fallback: 'Não foi possível conferir todos os itens.' }));
    } finally {
      setItemActionBusy(false);
    }
  };

  const handleAdicionarItemManual = async () => {
    if (!expedicao) return;
    const desc = novoItemDescricao.trim();
    if (!desc) {
      setItensError('Informe a descrição do item.');
      return;
    }
    setItemActionBusy(true);
    setItensError(null);
    try {
      const criado = await expedicaoService.adicionarItem(expedicao.id, {
        descricao: desc,
        quantidade_prevista: novoItemQtd.trim().replace(',', '.') || '0',
        unidade: novoItemUnidade.trim() || 'UN',
        lote_corrida: novoItemLote.trim(),
      });
      sincronizarListaItens([...itens, criado]);
      setNovoItemDescricao('');
      setNovoItemQtd('1');
      setNovoItemLote('');
      loadEventos(expedicao.id);
      toast.success('Item adicionado à expedição.');
    } catch (err) {
      setItensError(apiErrorMessage(err, { fallback: 'Não foi possível adicionar o item.' }));
    } finally {
      setItemActionBusy(false);
    }
  };

  const handleRemoverItem = async (item: ItemExpedicao) => {
    if (!expedicao) return;
    setItemActionBusy(true);
    setItensError(null);
    try {
      await expedicaoService.removerItem(expedicao.id, item.id);
      sincronizarListaItens(itens.filter((row) => row.id !== item.id));
      loadEventos(expedicao.id);
      toast.success('Item removido da expedição.');
    } catch (err) {
      setItensError(apiErrorMessage(err, { fallback: 'Não foi possível remover o item.' }));
    } finally {
      setItemActionBusy(false);
    }
  };

  if (loading) {
    return <p role="status" className="p-4 text-sm text-muted-foreground">Carregando expedição...</p>;
  }

  if (loadError) {
    return (
      <div className="space-y-4 p-4">
        <p role="alert" className="text-sm text-destructive">{loadError}</p>
        <div className="flex flex-wrap gap-2">
          {idValido ? (
            <button type="button" className="erp-btn-outline" onClick={() => setAttempt((n) => n + 1)}>
              Tentar novamente
            </button>
          ) : null}
          <Link to="/expedicao" className="erp-btn-outline">
            Voltar para expedições
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title={isNova ? 'Nova expedição' : `Expedição ${expedicao?.codigo || ''}`}
        description="Documentos ligados a esta expedição. Ligar um documento aqui não mexe sozinho em estoque, contas ou nota fiscal."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {returnTo ? (
              <Link to={returnTo} className="erp-btn-outline inline-flex items-center gap-1.5">
                <ArrowLeft className="h-4 w-4" />
                <span>Voltar para NF-e</span>
              </Link>
            ) : null}
            <Link to="/expedicao" className="erp-btn-outline inline-flex items-center gap-1.5">
              <ArrowLeft className="h-4 w-4" />
              <span>{returnTo ? 'Expedições' : 'Voltar'}</span>
            </Link>
            {!isNova && expedicao && expedicao.status !== 'CANCELADO' ? (
              <>
                <button
                  type="button"
                  className="erp-btn-outline inline-flex items-center gap-1.5"
                  disabled={romaneioLoading}
                  onClick={() => void handleRomaneio()}
                >
                  <FileText className="h-4 w-4" />
                  <span>{romaneioLoading ? 'Gerando...' : 'Romaneio PDF'}</span>
                </button>
                <button
                  type="button"
                  className="erp-btn-outline inline-flex items-center gap-1.5"
                  disabled={etiquetaLoading}
                  onClick={() => void handleEtiquetas()}
                >
                  <Printer className="h-4 w-4" />
                  <span>{etiquetaLoading ? 'Gerando...' : 'Etiquetas PDF'}</span>
                </button>
              </>
            ) : null}
            {!terminal ? (
              <button
                type="button"
                className="erp-btn-primary inline-flex items-center gap-1.5"
                onClick={() => void handleSave()}
                disabled={saving || prefillLoading}
              >
                <Save className="h-4 w-4" />
                <span>{saving ? 'Salvando...' : 'Salvar'}</span>
              </button>
            ) : null}
            {!isNova && expedicao?.status === 'RASCUNHO' ? (
              <button
                type="button"
                className="erp-btn-ghost text-destructive inline-flex items-center gap-1.5"
                onClick={handleExcluir}
              >
                <Trash2 className="h-4 w-4" />
                <span>Excluir</span>
              </button>
            ) : null}
          </div>
        }
      />

      <InlineConfirmationSection confirmation={confirmacaoPendente} onCancel={() => setConfirmacaoPendente(null)} />

      {!isNova && expedicao ? (
        <MdfeVinculadoExpedicao expedicaoId={expedicao.id} />
      ) : null}

      {!isNova && expedicao ? (
        <div className="grid grid-cols-2 gap-3 rounded-lg border border-border bg-muted/15 px-4 py-2.5 text-sm lg:grid-cols-4">
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Status</span>
            <div className="mt-0.5">
              <StatusBadge status={expedicao.status_label || LABEL_STATUS_EXPEDICAO[expedicao.status]} />
            </div>
          </div>
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Tipo de operação</span>
            <span className="font-medium text-foreground">
              {expedicao.tipo_operacao_label || LABEL_TIPO_OPERACAO[expedicao.tipo_operacao]}
            </span>
          </div>
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">OC / Pedido do cliente (xPed)</span>
            <span className="font-mono text-xs font-semibold text-foreground" data-testid="expedicao-xped-readonly">
              {pedidoClienteNumero || '—'}
            </span>
          </div>
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Retirada / Entrega real</span>
            <span className="block text-xs text-muted-foreground">
              Ret.: {fmtDateTimeBr(expedicao.data_hora_retirada_real)}
            </span>
            <span className="block text-xs text-muted-foreground">
              Ent.: {fmtDateTimeBr(expedicao.data_hora_entrega_real)}
            </span>
          </div>
        </div>
      ) : null}

      {isNova && expedicoesExistentes.length > 0 ? (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-warning/40 bg-warning-soft px-4 py-2.5 text-xs text-warning-soft-foreground "
        >
          <span className="inline-flex items-center gap-1.5 font-medium">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>Já existe(m) expedição(ões) vinculada(s) a este documento de origem:</span>
          </span>
          <div className="flex flex-wrap gap-2">
            {expedicoesExistentes.map((ex) => (
              <Link
                key={ex.id}
                to={`/expedicao/${ex.id}`}
                className="inline-flex items-center gap-1 rounded bg-background px-2 py-0.5 font-semibold text-primary hover:underline"
              >
                <span>{ex.codigo}</span>
                <span className="text-[10px] text-muted-foreground">({ex.status_label})</span>
                <ExternalLink className="h-3 w-3" />
              </Link>
            ))}
          </div>
        </div>
      ) : null}

      {isNova && pedidoClienteNumero ? (
        <div className="rounded-lg border border-border bg-muted/15 px-4 py-2 text-xs">
          <span className="font-semibold text-muted-foreground">OC / Pedido do cliente (xPed · somente leitura): </span>
          <span className="font-mono font-semibold text-foreground" data-testid="expedicao-xped-readonly">
            {pedidoClienteNumero}
          </span>
        </div>
      ) : null}

      {nfeMeta ? (
        <div
          className="rounded-lg border border-border bg-muted/15 px-4 py-3 text-xs space-y-2"
          data-testid="expedicao-nfe-resumo"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-foreground">
                NF-e de Saída nº {nfeMeta.numero}
              </span>
              <span
                className={
                  nfeMeta.autorizada
                    ? 'rounded bg-success-soft px-2 py-0.5 text-[11px] font-semibold text-success-soft-foreground '
                    : 'rounded bg-warning-soft px-2 py-0.5 text-[11px] font-semibold text-warning-soft-foreground '
                }
              >
                {nfeMeta.autorizada
                  ? `Autorizada (imutável${nfeMeta.status ? ` · ${nfeMeta.status}` : ''})`
                  : `Rascunho / Conferência${nfeMeta.status ? ` · ${nfeMeta.status}` : ''}`}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {!isNova &&
              expedicao &&
              !terminal &&
              !nfeMeta.autorizada &&
              nfeMeta.modalidade_frete !== '9' &&
              nfeMeta.numeracao_volumes !== expedicao.codigo ? (
                <button
                  type="button"
                  className="erp-btn-primary erp-btn-sm text-xs"
                  disabled={syncNfeLoading}
                  onClick={() => void handleSincronizarNumeracaoNfe()}
                >
                  {syncNfeLoading ? 'Sincronizando...' : `Aplicar ${expedicao.codigo} em nVol da NF-e`}
                </button>
              ) : null}
              <Link
                to={`/nfe-saida/${nfeMeta.id}/conferencia`}
                className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
              >
                <span>Abrir Conferência da NF-e</span>
                <ExternalLink className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3 text-[11px]">
            <div>
              <span className="block text-muted-foreground">Chave de acesso (somente leitura)</span>
              <span className="font-mono text-foreground break-all" data-testid="expedicao-nfe-chave-readonly">
                {nfeMeta.chave_acesso || 'Ainda não transmitida'}
              </span>
            </div>
            <div>
              <span className="block text-muted-foreground">Numeração de volumes (nVol)</span>
              <span className="font-mono font-semibold text-foreground" data-testid="expedicao-nfe-nvol-readonly">
                {nfeMeta.numeracao_volumes || '—'}
              </span>
              {!nfeMeta.autorizada && nfeMeta.modalidade_frete === '9' ? (
                <span className="block text-[10px] text-warning-soft-foreground ">
                  Modalidade 9 na NF-e (sem transporte): nVol não é preenchido.
                </span>
              ) : null}
            </div>
            <div>
              <span className="block text-muted-foreground">OC / Pedido do cliente (xPed)</span>
              <span className="font-mono font-semibold text-foreground">
                {pedidoClienteNumero || '—'}
              </span>
            </div>
          </div>
        </div>
      ) : null}

      <NexusCard>
        <h2 className="mb-3 text-sm font-semibold text-foreground">Documentos ligados</h2>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          <div>
            <label className="erp-label">NF-e de saída (produção/rascunho)</label>
            <AsyncAutocomplete<ExpedicaoVinculoOpcao>
              wrapClassName="w-full"
              minChars={1}
              value={selNfeSaida?.id ?? null}
              selectedOption={selNfeSaida}
              onChange={(val, opt) => {
                const chosen = val != null && opt ? opt : null;
                setSelNfeSaida(chosen);
                if (chosen) {
                  void carregarPrefillOrigem({ nfe_saida_id: chosen.id });
                }
              }}
              search={buscarNfeSaida}
              getOptionValue={(o) => o.id}
              getOptionLabel={(o) => o.titulo}
              renderOption={(o) => (
                <div>
                  <div className="font-medium leading-snug">{o.titulo}</div>
                  {o.subtitulo ? <div className="text-xs text-muted-foreground">{o.subtitulo}</div> : null}
                </div>
              )}
              placeholder="Buscar NF-e saída por número, cliente ou OC..."
              disabled={terminal || prefillLoading}
            />
          </div>

          <div>
            <label className="erp-label">Pedido de venda</label>
            <AsyncAutocomplete<ExpedicaoVinculoOpcao>
              wrapClassName="w-full"
              minChars={1}
              value={selPedidoVenda?.id ?? null}
              selectedOption={selPedidoVenda}
              onChange={(val, opt) => {
                const chosen = val != null && opt ? opt : null;
                setSelPedidoVenda(chosen);
                if (chosen && !selNfeSaida) {
                  void carregarPrefillOrigem({ pedido_venda_id: chosen.id });
                }
              }}
              search={buscarPedidoVenda}
              getOptionValue={(o) => o.id}
              getOptionLabel={(o) => o.titulo}
              renderOption={(o) => (
                <div>
                  <div className="font-medium leading-snug">{o.titulo}</div>
                  {o.subtitulo ? <div className="text-xs text-muted-foreground">{o.subtitulo}</div> : null}
                </div>
              )}
              placeholder="Buscar pedido de venda por número, cliente ou OC..."
              disabled={terminal || prefillLoading}
            />
          </div>

          <div>
            <label className="erp-label">Faturamento</label>
            <AsyncAutocomplete<ExpedicaoVinculoOpcao>
              wrapClassName="w-full"
              minChars={1}
              value={selFaturamento?.id ?? null}
              selectedOption={selFaturamento}
              onChange={(val, opt) => setSelFaturamento(val != null && opt ? opt : null)}
              search={buscarFaturamento}
              getOptionValue={(o) => o.id}
              getOptionLabel={(o) => o.titulo}
              renderOption={(o) => (
                <div>
                  <div className="font-medium leading-snug">{o.titulo}</div>
                  {o.subtitulo ? <div className="text-xs text-muted-foreground">{o.subtitulo}</div> : null}
                </div>
              )}
              placeholder="Buscar faturamento vinculado..."
              disabled={terminal}
            />
          </div>

          <div>
            <label className="erp-label">Alocação de atendimento</label>
            <AsyncAutocomplete<ExpedicaoVinculoOpcao>
              wrapClassName="w-full"
              minChars={1}
              value={selAlocacao?.id ?? null}
              selectedOption={selAlocacao}
              onChange={(val, opt) => {
                const chosen = val != null && opt ? opt : null;
                setSelAlocacao(chosen);
                if (chosen) {
                  void carregarPrefillOrigem({ alocacao_atendimento_id: chosen.id }, isNova);
                }
              }}
              search={buscarAlocacao}
              getOptionValue={(o) => o.id}
              getOptionLabel={(o) => o.titulo}
              renderOption={(o) => (
                <div>
                  <div className="font-medium leading-snug">{o.titulo}</div>
                  {o.subtitulo ? <div className="text-xs text-muted-foreground">{o.subtitulo}</div> : null}
                </div>
              )}
              placeholder="Buscar alocação por ID, PV ou produto..."
              disabled={terminal || prefillLoading}
            />
          </div>

          <div>
            <label className="erp-label">Pedido de compra</label>
            <AsyncAutocomplete<ExpedicaoVinculoOpcao>
              wrapClassName="w-full"
              minChars={1}
              value={selPedidoCompra?.id ?? null}
              selectedOption={selPedidoCompra}
              onChange={(val, opt) => setSelPedidoCompra(val != null && opt ? opt : null)}
              search={buscarPedidoCompra}
              getOptionValue={(o) => o.id}
              getOptionLabel={(o) => o.titulo}
              renderOption={(o) => (
                <div>
                  <div className="font-medium leading-snug">{o.titulo}</div>
                  {o.subtitulo ? <div className="text-xs text-muted-foreground">{o.subtitulo}</div> : null}
                </div>
              )}
              placeholder="Buscar pedido de compra..."
              disabled={terminal}
            />
          </div>

          <div>
            <label className="erp-label">NF-e de entrada</label>
            <AsyncAutocomplete<ExpedicaoVinculoOpcao>
              wrapClassName="w-full"
              minChars={1}
              value={selNfeEntrada?.id ?? null}
              selectedOption={selNfeEntrada}
              onChange={(val, opt) => setSelNfeEntrada(val != null && opt ? opt : null)}
              search={buscarNfeEntrada}
              getOptionValue={(o) => o.id}
              getOptionLabel={(o) => o.titulo}
              renderOption={(o) => (
                <div>
                  <div className="font-medium leading-snug">{o.titulo}</div>
                  {o.subtitulo ? <div className="text-xs text-muted-foreground">{o.subtitulo}</div> : null}
                </div>
              )}
              placeholder="Buscar NF-e de entrada..."
              disabled={terminal}
            />
          </div>

          <div>
            <label className="erp-label">CT-e de entrada</label>
            <AsyncAutocomplete<ExpedicaoVinculoOpcao>
              wrapClassName="w-full"
              minChars={1}
              value={selCteEntrada?.id ?? null}
              selectedOption={selCteEntrada}
              onChange={(val, opt) => setSelCteEntrada(val != null && opt ? opt : null)}
              search={buscarCteEntrada}
              getOptionValue={(o) => o.id}
              getOptionLabel={(o) => o.titulo}
              renderOption={(o) => (
                <div>
                  <div className="font-medium leading-snug">{o.titulo}</div>
                  {o.subtitulo ? <div className="text-xs text-muted-foreground">{o.subtitulo}</div> : null}
                </div>
              )}
              placeholder="Buscar CT-e de entrada..."
              disabled={terminal}
            />
          </div>
        </div>
      </NexusCard>

      <NexusCard>
        <h2 className="mb-3 text-sm font-semibold text-foreground">Dados Operacionais e Transporte</h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <label className="text-sm font-medium">
            Tipo de operação *
            <select
              aria-label="Tipo de operação"
              className="erp-select mt-1 w-full"
              value={form.tipo_operacao}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, tipo_operacao: e.target.value as TipoOperacaoExpedicao }))}
            >
              {TIPOS_OPERACAO_EXPEDICAO.map((t) => (
                <option key={t} value={t}>
                  {LABEL_TIPO_OPERACAO[t]}
                </option>
              ))}
            </select>
          </label>

          {isNova ? (
            <label className="text-sm font-medium">
              Status inicial
              <select
                aria-label="Status inicial"
                className="erp-select mt-1 w-full"
                value={form.status}
                onChange={(e) => setForm((p) => ({ ...p, status: e.target.value as StatusExpedicao }))}
              >
                {STATUS_EXPEDICAO.filter((s) => s !== 'CANCELADO' && s !== 'ENTREGUE_CLIENTE').map((s) => (
                  <option key={s} value={s}>
                    {LABEL_STATUS_EXPEDICAO[s]}
                  </option>
                ))}
              </select>
            </label>
          ) : null}

          <div>
            <label className="erp-label">Cliente</label>
            <ClienteComercialField
              valueId={selCliente?.id ?? null}
              selectedCliente={selCliente}
              onSelect={(c) => setSelCliente(c)}
              onClear={() => setSelCliente(null)}
              disabled={terminal}
            />
          </div>

          <div>
            <label className="erp-label">Fornecedor</label>
            <AsyncAutocomplete<Fornecedor>
              wrapClassName="w-full"
              value={selFornecedor?.id ?? null}
              selectedOption={selFornecedor}
              onChange={(val, opt) => setSelFornecedor(val != null && opt ? opt : null)}
              search={buscarFornecedor}
              getOptionValue={(f) => f.id}
              getOptionLabel={(f) => f.razao_social}
              renderOption={(f) => (
                <div>
                  <div className="font-medium leading-snug">{f.razao_social}</div>
                  {f.cnpj ? <div className="text-xs text-muted-foreground">{f.cnpj}</div> : null}
                </div>
              )}
              placeholder="Buscar fornecedor..."
              disabled={terminal}
            />
          </div>

          <div>
            <label className="erp-label">Transportadora</label>
            <AsyncAutocomplete<Transportadora>
              wrapClassName="w-full"
              value={selTransportadora?.id ?? null}
              selectedOption={selTransportadora}
              onChange={(val, opt) => setSelTransportadora(val != null && opt ? opt : null)}
              search={buscarTransportadora}
              getOptionValue={(t) => t.id}
              getOptionLabel={(t) => t.razao_social}
              renderOption={(t) => (
                <div>
                  <div className="font-medium leading-snug">{t.razao_social}</div>
                  {t.cnpj ? <div className="text-xs text-muted-foreground">{t.cnpj}</div> : null}
                </div>
              )}
              placeholder="Buscar transportadora..."
              disabled={terminal}
            />
          </div>

          <label className="text-sm font-medium">
            Motorista
            <input
              aria-label="Motorista"
              className="erp-input mt-1 w-full"
              value={form.motorista_nome}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, motorista_nome: e.target.value }))}
            />
          </label>

          <label className="text-sm font-medium">
            Documento do motorista
            <input
              className="erp-input mt-1 w-full"
              value={form.motorista_documento}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, motorista_documento: e.target.value }))}
            />
          </label>

          <label className="text-sm font-medium">
            Telefone do motorista
            <input
              className="erp-input mt-1 w-full"
              value={form.telefone_motorista}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, telefone_motorista: e.target.value }))}
            />
          </label>

          <label className="text-sm font-medium">
            Placa do veículo
            <input
              aria-label="Placa do veículo"
              className="erp-input mt-1 w-full"
              value={form.placa_veiculo}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, placa_veiculo: e.target.value }))}
            />
          </label>

          <label className="text-sm font-medium">
            Motorista da rota (perfil Motorista)
            <select
              aria-label="Motorista da rota"
              className="erp-select mt-1 w-full"
              value={form.motorista_usuario}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, motorista_usuario: e.target.value }))}
            >
              <option value="">Sem motorista atribuído</option>
              {opcoesMotorista.map((o) => (
                <option key={o.id} value={o.id}>{o.nome}</option>
              ))}
            </select>
          </label>

          <label className="text-sm font-medium">
            Destino da entrega/coleta
            <select
              aria-label="Destino da entrega ou coleta"
              className="erp-select mt-1 w-full"
              value={form.destino_tipo}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, destino_tipo: e.target.value }))}
            >
              <option value="">Automático pelos vínculos</option>
              <option value="CLIENTE">Cliente</option>
              <option value="TRANSPORTADORA">Transportadora</option>
              <option value="FORNECEDOR">Fornecedor (coleta)</option>
            </select>
          </label>

          <label className="text-sm font-medium">
            Data da rota
            <input
              type="date"
              aria-label="Data da rota"
              className="erp-input mt-1 w-full"
              value={form.rota_data}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, rota_data: e.target.value }))}
            />
          </label>

          <label className="text-sm font-medium">
            Ordem na rota
            <input
              type="number"
              min="0"
              aria-label="Ordem na rota"
              className="erp-input mt-1 w-full"
              value={form.rota_ordem}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, rota_ordem: e.target.value }))}
            />
          </label>

          <label className="text-sm font-medium">
            Volumes
            <input
              type="number"
              min="0"
              aria-label="Volumes"
              className="erp-input mt-1 w-full"
              value={form.volumes}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, volumes: e.target.value }))}
            />
          </label>

          <label className="text-sm font-medium">
            Peso bruto (kg)
            <input
              className="erp-input mt-1 w-full"
              value={form.peso_bruto}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, peso_bruto: e.target.value }))}
            />
          </label>

          <label className="text-sm font-medium">
            Peso líquido (kg)
            <input
              className="erp-input mt-1 w-full"
              value={form.peso_liquido}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, peso_liquido: e.target.value }))}
            />
          </label>

          <label className="text-sm font-medium">
            Prev. retirada
            <input
              type="date"
              className="erp-input mt-1 w-full"
              value={form.data_prevista_retirada}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, data_prevista_retirada: e.target.value }))}
            />
          </label>

          <label className="text-sm font-medium">
            Prev. entrega
            <input
              type="date"
              className="erp-input mt-1 w-full"
              value={form.data_prevista_entrega}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, data_prevista_entrega: e.target.value }))}
            />
          </label>

          <label className="sm:col-span-2 lg:col-span-3 text-sm font-medium">
            Observações
            <textarea
              className="erp-input mt-1 min-h-20 w-full"
              value={form.observacoes}
              disabled={terminal}
              onChange={(e) => setForm((p) => ({ ...p, observacoes: e.target.value }))}
            />
          </label>
        </div>

        {formError ? <p role="alert" className="mt-4 text-sm text-destructive">{formError}</p> : null}
      </NexusCard>

      {!isNova && expedicao ? (
        <NexusCard>
          <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="inline-flex items-center gap-1.5 text-sm font-semibold text-foreground">
                <PackageCheck className="h-4 w-4 text-primary" />
                <span>Itens e as duas conferências</span>
              </h2>
              <p className="text-xs text-muted-foreground">
                1ª conferência: o conferente separa e confere contra a nota/pedido. 2ª: o motorista confere a carga na rota. Divergência pede motivo e fica registrada, sem travar.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-1.5 text-xs">
              <span
                className="rounded-md border border-border bg-muted/20 px-2 py-1 font-medium text-foreground"
                data-testid="expedicao-itens-resumo"
              >
                {itensResumo.conferidos}/{itensResumo.total} conferido(s)
              </span>
              {itensResumo.total > 0 ? (
                itensResumo.pendentes === 0 ? (
                  <span className="rounded-md bg-success-soft px-2 py-1 font-semibold text-success-soft-foreground ">
                    Pronto para Em trânsito
                  </span>
                ) : (
                  <span className="rounded-md bg-warning-soft px-2 py-1 font-semibold text-warning-soft-foreground ">
                    {itensResumo.pendentes} pendente(s) · bloqueia Em trânsito
                  </span>
                )
              ) : null}
            </div>
          </div>

          {!terminal ? (
            <div className="mb-3 flex flex-wrap items-center gap-2">
              {expedicao.nfe_saida ? (
                <button
                  type="button"
                  className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                  disabled={itemActionBusy}
                  onClick={() => void handleCarregarItensOrigem('nfe_saida')}
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>Carregar itens da NF-e</span>
                </button>
              ) : null}
              {expedicao.pedido_venda ? (
                <button
                  type="button"
                  className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                  disabled={itemActionBusy}
                  onClick={() => void handleCarregarItensOrigem('pedido_venda')}
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>Carregar itens do PV</span>
                </button>
              ) : null}
              {expedicao.pedido_compra ? (
                <button
                  type="button"
                  className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                  disabled={itemActionBusy}
                  onClick={() => void handleCarregarItensOrigem('pedido_compra')}
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>Carregar itens do pedido de compra</span>
                </button>
              ) : null}
              {expedicao.alocacao_atendimento ? (
                <button
                  type="button"
                  className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                  disabled={itemActionBusy}
                  onClick={() => void handleCarregarItensOrigem('alocacao_atendimento')}
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>Carregar da Alocação</span>
                </button>
              ) : null}
              {itensResumo.pendentes > 0 ? (
                <button
                  type="button"
                  className="erp-btn-primary erp-btn-sm inline-flex items-center gap-1"
                  disabled={itemActionBusy}
                  onClick={() => void handleConferirTodos()}
                >
                  <CheckCheck className="h-3.5 w-3.5" />
                  <span>Conferir todos</span>
                </button>
              ) : null}
            </div>
          ) : null}

          {itensError ? <p role="alert" className="mb-3 text-xs text-destructive">{itensError}</p> : null}

          {itensLoading ? (
            <p className="text-xs text-muted-foreground">Carregando itens...</p>
          ) : itens.length === 0 ? (
            <p className="text-xs text-muted-foreground">
              Nenhum item carregado. Use os botões acima para importar da NF-e/PV vinculado ou adicione um item manualmente abaixo.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[760px] text-left text-xs">
                <thead>
                  <tr className="border-b border-border text-[11px] uppercase text-muted-foreground">
                    <th className="py-2 pr-2">Item / Produto</th>
                    <th className="py-2 pr-2">Lote / Corrida</th>
                    <th className="py-2 pr-2 text-right">Previsto</th>
                    <th className="py-2 pr-2 text-right">Separado</th>
                    <th className="py-2 pr-2">Conferência</th>
                    {!terminal ? <th className="py-2 text-right">Ações</th> : null}
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/60">
                  {itens.map((it) => (
                    <tr key={it.id}>
                      <td className="py-2 pr-2 align-top">
                        <div className="font-medium text-foreground">{it.descricao}</div>
                        <div className="mt-0.5 flex flex-wrap gap-2 text-[11px] text-muted-foreground">
                          {it.codigo_produto ? <span className="font-mono">{it.codigo_produto}</span> : null}
                          {it.pedido_cliente_numero ? (
                            <span className="font-mono">
                              OC: {it.pedido_cliente_numero}
                              {it.pedido_cliente_item ? ` / Item ${it.pedido_cliente_item}` : ''}
                            </span>
                          ) : null}
                        </div>
                      </td>
                      <td className="py-2 pr-2 align-top">
                        {terminal ? (
                          <span>{it.lote_corrida || '—'}</span>
                        ) : (
                          <input
                            aria-label={`Lote/corrida do item ${it.descricao}`}
                            className="erp-input h-8 w-28 text-xs"
                            value={loteDraft[it.id] ?? it.lote_corrida ?? ''}
                            onChange={(e) => setLoteDraft((prev) => ({ ...prev, [it.id]: e.target.value }))}
                          />
                        )}
                      </td>
                      <td className="py-2 pr-2 text-right align-top tabular-nums">
                        {it.quantidade_prevista} {it.unidade}
                      </td>
                      <td className="py-2 pr-2 text-right align-top">
                        {terminal ? (
                          <span className="tabular-nums">
                            {it.quantidade_separada} {it.unidade}
                          </span>
                        ) : (
                          <input
                            aria-label={`Quantidade separada de ${it.descricao}`}
                            className="erp-input h-8 w-24 text-right text-xs tabular-nums"
                            value={qtdDraft[it.id] ?? it.quantidade_separada ?? ''}
                            onChange={(e) => setQtdDraft((prev) => ({ ...prev, [it.id]: e.target.value }))}
                          />
                        )}
                      </td>
                      <td className="py-2 pr-2 align-top">
                        {it.conferido ? (
                          <div>
                            <span className="inline-flex items-center gap-1 rounded bg-success-soft px-1.5 py-0.5 text-[11px] font-semibold text-success-soft-foreground ">
                              <Check className="h-3 w-3" />
                              <span>Conferido</span>
                            </span>
                            {it.conferido_por_nome ? (
                              <span className="mt-0.5 block text-[10px] text-muted-foreground">
                                Conferente: {it.conferido_por_nome} · {fmtDateTimeBr(it.conferido_em)}
                              </span>
                            ) : null}
                          </div>
                        ) : (
                          <span className="rounded bg-warning-soft px-1.5 py-0.5 text-[11px] font-semibold text-warning-soft-foreground ">
                            Pendente do conferente
                          </span>
                        )}
                        {it.divergencia_separacao_motivo ? (
                          <span className="mt-1 block text-[11px] font-semibold text-amber-700">
                            Divergência: {it.divergencia_separacao_motivo}
                          </span>
                        ) : null}
                        {!terminal &&
                        Number((qtdDraft[it.id] ?? it.quantidade_separada ?? '0').replace(',', '.')) !==
                          Number(it.quantidade_prevista) &&
                        Number((qtdDraft[it.id] ?? it.quantidade_separada ?? '0').replace(',', '.')) > 0 ? (
                          <input
                            aria-label={`Motivo da divergência de ${it.descricao}`}
                            className="erp-input mt-1 h-8 w-44 text-xs"
                            placeholder="Motivo da divergência"
                            value={motivoDraft[it.id] ?? it.divergencia_separacao_motivo ?? ''}
                            onChange={(e) =>
                              setMotivoDraft((prev) => ({ ...prev, [it.id]: e.target.value }))
                            }
                          />
                        ) : null}
                        <span className="mt-1 block text-[11px] text-muted-foreground">
                          {it.motorista_conferido
                            ? `Motorista conferiu ${it.quantidade_motorista} ${it.unidade}${
                                it.motorista_conferido_por_nome
                                  ? ` · ${it.motorista_conferido_por_nome}`
                                  : ''
                              } · ${fmtDateTimeBr(it.motorista_conferido_em)}`
                            : 'Motorista ainda não conferiu'}
                        </span>
                        {it.divergencia_motorista_motivo ? (
                          <span className="mt-0.5 block text-[11px] font-semibold text-amber-700">
                            Divergência do motorista: {it.divergencia_motorista_motivo}
                          </span>
                        ) : null}
                      </td>
                      {!terminal ? (
                        <td className="py-2 text-right align-top">
                          <div className="inline-flex items-center gap-1">
                            <button
                              type="button"
                              className={it.conferido ? 'erp-btn-outline erp-btn-sm' : 'erp-btn-primary erp-btn-sm'}
                              disabled={itemActionBusy}
                              onClick={() => void handleToggleConferenciaItem(it)}
                            >
                              {it.conferido ? 'Desmarcar' : 'Conferir'}
                            </button>
                            <button
                              type="button"
                              aria-label={`Remover item ${it.descricao}`}
                              className="erp-btn-ghost erp-btn-sm text-destructive"
                              disabled={itemActionBusy}
                              onClick={() => setConfirmacaoPendente({
                                title: 'Remover item da expedição',
                                message: `Remover “${it.descricao}” desta expedição?`,
                                confirmLabel: 'Remover item',
                                destructive: true,
                                onConfirm: () => { setConfirmacaoPendente(null); void handleRemoverItem(it); },
                              })}
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </td>
                      ) : null}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {!terminal ? (
            <div className="mt-4 grid grid-cols-1 gap-2 border-t border-border pt-3 sm:grid-cols-12">
              <input
                aria-label="Descrição do novo item"
                className="erp-input h-9 text-xs sm:col-span-5"
                placeholder="Adicionar item manual (descrição)..."
                value={novoItemDescricao}
                onChange={(e) => setNovoItemDescricao(e.target.value)}
              />
              <input
                aria-label="Quantidade prevista do novo item"
                className="erp-input h-9 text-xs sm:col-span-2"
                placeholder="Qtd. prev."
                value={novoItemQtd}
                onChange={(e) => setNovoItemQtd(e.target.value)}
              />
              <input
                aria-label="Unidade do novo item"
                className="erp-input h-9 text-xs sm:col-span-1"
                placeholder="UN"
                value={novoItemUnidade}
                onChange={(e) => setNovoItemUnidade(e.target.value)}
              />
              <input
                aria-label="Lote/corrida do novo item"
                className="erp-input h-9 text-xs sm:col-span-2"
                placeholder="Lote/corrida"
                value={novoItemLote}
                onChange={(e) => setNovoItemLote(e.target.value)}
              />
              <button
                type="button"
                className="erp-btn-outline h-9 text-xs inline-flex items-center justify-center gap-1 sm:col-span-2"
                disabled={itemActionBusy}
                onClick={() => void handleAdicionarItemManual()}
              >
                <Plus className="h-3.5 w-3.5" />
                <span>Adicionar item</span>
              </button>
            </div>
          ) : null}
        </NexusCard>
      ) : null}

      {!isNova && expedicao && !terminal ? (
        <NexusCard>
          <h2 className="mb-3 text-sm font-semibold text-foreground">Alterar Status ou Cancelar</h2>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="space-y-2 rounded-lg border border-border bg-muted/15 p-3">
              <label htmlFor="detalhe-novo-status" className="erp-label">
                Próximo status permitido
              </label>
              <div className="flex flex-col gap-2 sm:flex-row">
                <select
                  id="detalhe-novo-status"
                  aria-label="Próximo status da expedição"
                  className="erp-select h-9 flex-1 text-xs"
                  value={novoStatus}
                  onChange={(e) => setNovoStatus(e.target.value as StatusExpedicao)}
                >
                  {transicoesPermitidas.map((s) => (
                    <option key={s} value={s}>
                      {LABEL_STATUS_EXPEDICAO[s]}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="erp-btn-primary erp-btn-sm"
                  disabled={acaoStatusLoading || !novoStatus}
                  onClick={() => void handleAlterarStatus()}
                >
                  {acaoStatusLoading ? 'Atualizando...' : 'Aplicar status'}
                </button>
              </div>
              {novoStatus === 'EM_TRANSITO' && itensResumo.pendentes > 0 ? (
                <p className="text-xs text-warning-soft-foreground ">
                  Atenção: existem {itensResumo.pendentes} item(ns) pendente(s) de conferência. Confira os itens acima antes de avançar para Em trânsito.
                </p>
              ) : null}
              {novoStatus === 'OCORRENCIA' ? (
                <textarea
                  aria-label="Descrição da ocorrência"
                  className="erp-input min-h-16 w-full text-xs"
                  placeholder="Descreva a ocorrência logística..."
                  value={ocorrenciaAcao}
                  onChange={(e) => setOcorrenciaAcao(e.target.value)}
                />
              ) : null}
            </div>

            <div className="space-y-2 rounded-lg border border-destructive/30 bg-destructive/5 p-3">
              <label htmlFor="detalhe-motivo-cancel" className="erp-label text-destructive">
                Cancelar expedição (operacional)
              </label>
              <div className="flex flex-col gap-2 sm:flex-row">
                <input
                  id="detalhe-motivo-cancel"
                  aria-label="Motivo do cancelamento"
                  className="erp-input h-9 flex-1 text-xs"
                  placeholder="Motivo opcional do cancelamento..."
                  value={motivoCancelamento}
                  onChange={(e) => setMotivoCancelamento(e.target.value)}
                />
                <button
                  type="button"
                  className="erp-btn-destructive erp-btn-sm inline-flex items-center gap-1"
                  disabled={acaoStatusLoading}
                  onClick={() => setConfirmacaoPendente({
                    title: 'Cancelar expedição',
                    message: 'O cancelamento é operacional e não reverte estoque, financeiro ou documentos fiscais. O registro permanece com status Cancelado.',
                    confirmLabel: 'Cancelar expedição',
                    destructive: true,
                    onConfirm: () => { setConfirmacaoPendente(null); void handleCancelar(); },
                  })}
                >
                  <Ban className="h-3.5 w-3.5" />
                  <span>Cancelar expedição</span>
                </button>
              </div>
            </div>
          </div>
        </NexusCard>
      ) : null}

      {!isNova && expedicao && expedicao.status !== 'CANCELADO' ? (
        <NexusCard>
          <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="inline-flex items-center gap-1.5 text-sm font-semibold text-foreground">
                <FileCheck2 className="h-4 w-4 text-primary" />
                <span>Canhoto / Comprovante de Entrega</span>
              </h2>
              <p className="text-xs text-muted-foreground">
                Registre quem recebeu os volumes e anexe opcionalmente o comprovante assinado (PDF/imagem).
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              {expedicao.possui_canhoto ? (
                <span
                  className="rounded-md bg-success-soft px-2 py-1 font-semibold text-success-soft-foreground "
                  data-testid="expedicao-canhoto-status"
                >
                  Canhoto registrado · {fmtDateTimeBr(expedicao.canhoto_registrado_em)}
                </span>
              ) : (
                <span
                  className="rounded-md border border-border bg-muted/20 px-2 py-1 text-muted-foreground"
                  data-testid="expedicao-canhoto-status"
                >
                  Aguardando canhoto
                </span>
              )}
              {expedicao.canhoto_arquivo_nome ? (
                <button
                  type="button"
                  className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                  onClick={() => void handleAbrirComprovante()}
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  <span>Ver comprovante ({expedicao.canhoto_arquivo_nome})</span>
                </button>
              ) : null}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <label className="text-xs font-medium">
              Nome do recebedor *
              <input
                aria-label="Nome do recebedor"
                className="erp-input mt-1 h-9 w-full text-xs"
                placeholder="Quem recebeu no destino..."
                value={canhotoRecebedor}
                onChange={(e) => setCanhotoRecebedor(e.target.value)}
              />
            </label>

            <label className="text-xs font-medium">
              Documento (RG/CPF)
              <input
                aria-label="Documento do recebedor"
                className="erp-input mt-1 h-9 w-full text-xs"
                placeholder="Opcional"
                value={canhotoDocumento}
                onChange={(e) => setCanhotoDocumento(e.target.value)}
              />
            </label>

            <label className="text-xs font-medium">
              Data/hora da entrega
              <input
                type="datetime-local"
                aria-label="Data/hora da entrega do canhoto"
                className="erp-input mt-1 h-9 w-full text-xs"
                value={canhotoEntregaEm}
                onChange={(e) => setCanhotoEntregaEm(e.target.value)}
              />
            </label>

            <label className="text-xs font-medium">
              Anexar comprovante (PDF/Img)
              <input
                type="file"
                aria-label="Anexar comprovante do canhoto"
                accept=".pdf,.png,.jpg,.jpeg,.webp"
                className="erp-input mt-1 h-9 w-full py-1 text-xs"
                onChange={(e) => setCanhotoArquivo(e.target.files?.[0] ?? null)}
              />
            </label>

            <label className="sm:col-span-2 lg:col-span-3 text-xs font-medium">
              Observação do recebimento
              <input
                aria-label="Observação do canhoto"
                className="erp-input mt-1 h-9 w-full text-xs"
                placeholder="Ressalvas, portaria, número de volumes recebidos..."
                value={canhotoObs}
                onChange={(e) => setCanhotoObs(e.target.value)}
              />
            </label>

            <div className="flex flex-col justify-end gap-2">
              {expedicao.status !== 'ENTREGUE_CLIENTE' && transicoesPermitidas.includes('ENTREGUE_CLIENTE') ? (
                <label className="inline-flex items-center gap-1.5 text-xs text-foreground">
                  <input
                    type="checkbox"
                    checked={canhotoMarcarEntregue}
                    onChange={(e) => setCanhotoMarcarEntregue(e.target.checked)}
                  />
                  <span>Marcar como Entregue ao cliente</span>
                </label>
              ) : null}
              <button
                type="button"
                className="erp-btn-primary h-9 text-xs inline-flex items-center justify-center gap-1.5"
                disabled={canhotoLoading}
                onClick={() => void handleRegistrarCanhoto()}
              >
                <FileCheck2 className="h-3.5 w-3.5" />
                <span>{canhotoLoading ? 'Salvando...' : expedicao.possui_canhoto ? 'Atualizar canhoto' : 'Registrar canhoto'}</span>
              </button>
            </div>
          </div>

          {canhotoError ? <p role="alert" className="mt-2 text-xs text-destructive">{canhotoError}</p> : null}
        </NexusCard>
      ) : null}

      {!isNova && expedicao ? <AvisosClienteExpedicao expedicaoId={expedicao.id} /> : null}

      {!isNova && expedicao ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <NexusCard className="lg:col-span-7">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-foreground">Linha do Tempo / Eventos da Expedição</h2>
                <p className="text-xs text-muted-foreground">
                  Registro append-only de criação, edições, mudanças de status, ocorrências e cancelamento.
                </p>
              </div>
              <button
                type="button"
                className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                onClick={() => loadEventos(expedicao.id)}
                disabled={eventosLoading}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                <span>Atualizar eventos</span>
              </button>
            </div>

            {eventosLoading ? (
              <p className="text-xs text-muted-foreground">Carregando eventos...</p>
            ) : eventos.length === 0 ? (
              <p className="text-sm text-muted-foreground">Nenhum evento operacional registrado.</p>
            ) : (
              <ul className="space-y-2">
                {eventos.map((ev) => (
                  <li
                    key={ev.id}
                    className="rounded-md border border-border bg-muted/15 px-3 py-2 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="rounded bg-primary/10 px-1.5 py-0.5 text-[10px] font-semibold text-primary">
                          {ev.tipo_label || ev.tipo}
                        </span>
                        {ev.status_novo ? (
                          <span className="font-medium text-foreground">
                            {ev.status_anterior ? `${ev.status_anterior} → ` : ''}
                            {ev.status_novo}
                          </span>
                        ) : null}
                      </div>
                      <span className="inline-flex items-center gap-1 text-[11px] text-muted-foreground">
                        <Clock3 className="h-3 w-3" />
                        <span>{fmtDateTimeBr(ev.criado_em)}</span>
                        {ev.usuario_nome ? <span>· {ev.usuario_nome}</span> : null}
                      </span>
                    </div>
                    {ev.descricao ? <p className="mt-1 text-foreground">{ev.descricao}</p> : null}
                  </li>
                ))}
              </ul>
            )}
          </NexusCard>

          <NexusCard className="lg:col-span-5" data-testid="expedicao-chatter-card">
            <Chatter entityType="expedicao" entityId={expedicao.id} />
          </NexusCard>
        </div>
      ) : null}
    </div>
  );
};

export default ExpedicaoDetalhe;


/** Fase 2: manifesto de transporte (MDF-e) ligado a esta expedição. */
function MdfeVinculadoExpedicao({ expedicaoId }: { expedicaoId: number }) {
  const [mdfes, setMdfes] = useState<Mdfe[]>([]);
  useEffect(() => {
    let ativo = true;
    fiscalRedesenhoService
      .mdfeLista({ expedicao: expedicaoId })
      .then((lista) => {
        if (ativo) setMdfes(lista.results);
      })
      .catch(() => {
        if (ativo) setMdfes([]);
      });
    return () => {
      ativo = false;
    };
  }, [expedicaoId]);
  if (mdfes.length === 0) return null;
  return (
    <section
      aria-label="Manifesto de transporte ligado"
      className="rounded-lg border border-border bg-card px-4 py-3"
    >
      <h2 className="text-sm font-bold">
        Manifesto de transporte (MDF-e) desta viagem
      </h2>
      <ul className="mt-2 flex flex-wrap gap-2">
        {mdfes.map((mdfe) => (
          <li key={mdfe.id}>
            <Link
              to={`/fiscal/mdfe/${mdfe.id}`}
              className="block rounded-[10px] border border-border px-3 py-2 hover:border-nexus-petrol/50"
            >
              <span className="block text-sm font-semibold">
                MDF-e {mdfe.numero || mdfe.id}
                {mdfe.serie ? `/${mdfe.serie}` : ''} ›
              </span>
              <span className="block text-xs text-muted-foreground">
                {mdfe.status_label}
                {mdfe.motorista_nome ? ` · ${mdfe.motorista_nome}` : ''}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
