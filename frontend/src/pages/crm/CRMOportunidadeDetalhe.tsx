import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft, CalendarPlus, CheckCircle2, Clock3, ExternalLink, FilePlus2, MessageSquarePlus, PackagePlus, Pencil, RefreshCw, Save, Star, Trash2, UserPlus } from 'lucide-react';
import { toast } from 'sonner';
import { PageHeader } from '@/components/PageHeader';
import { NexusCard } from '@/components/nexus/NexusCard';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { apiErrorMessage } from '@/services/api/config';
import {
  crmService,
  type CrmAtividade,
  type CrmHistoricoOportunidade,
  type CrmLead,
  type CrmOportunidade,
  type CrmOportunidadeItemEscopo,
  type CrmOportunidadePayload,
  type CrmRastreabilidade,
  type CrmStakeholderOportunidade,
} from '@/services/api/crm';
import {
  calcularDiasSemMovimentacao,
  calcularReceitaPonderada,
  classificarAtividadePendente,
  classificarPrazoData,
  isOportunidadeEstagnada,
} from '@/lib/crmPipeline';
import { clientesService } from '@/services/api/clientes';
import { colaboradoresService } from '@/services/api/colaboradores';
import { produtosService } from '@/services/api/produtos';
import type { Cliente, Colaborador, Produto } from '@/types';

type OpportunityForm = {
  titulo: string;
  status: string;
  etapa: string;
  lead_id: string;
  cliente_id: string;
  responsavel_id: string;
  valor_estimado: string;
  probabilidade: string;
  previsao_fechamento: string;
  proxima_acao: string;
  motivo_perda: string;
  observacoes: string;
};

const emptyForm: OpportunityForm = {
  titulo: '',
  status: 'ABERTA',
  etapa: 'QUALIFICACAO',
  lead_id: '',
  cliente_id: '',
  responsavel_id: '',
  valor_estimado: '0',
  probabilidade: '0',
  previsao_fechamento: '',
  proxima_acao: '',
  motivo_perda: '',
  observacoes: '',
};

function opportunityToForm(opportunity: CrmOportunidade): OpportunityForm {
  return {
    titulo: opportunity.titulo || '',
    status: opportunity.status || 'ABERTA',
    etapa: opportunity.etapa || 'QUALIFICACAO',
    lead_id: opportunity.lead_id ? String(opportunity.lead_id) : '',
    cliente_id: opportunity.cliente_id ? String(opportunity.cliente_id) : '',
    responsavel_id: opportunity.responsavel_id ? String(opportunity.responsavel_id) : '',
    valor_estimado: opportunity.valor_estimado || '0',
    probabilidade: String(opportunity.probabilidade ?? 0),
    previsao_fechamento: opportunity.previsao_fechamento || '',
    proxima_acao: opportunity.proxima_acao || '',
    motivo_perda: opportunity.motivo_perda || '',
    observacoes: opportunity.observacoes || '',
  };
}

const ETAPA_LABELS: Record<string, string> = {
  QUALIFICACAO: 'Qualificação',
  ESPECIFICACAO: 'Especificação técnica',
  PROPOSTA: 'Proposta',
  NEGOCIACAO: 'Negociação',
  FECHAMENTO: 'Fechamento',
};

const HISTORICO_TIPO_OPTIONS = [
  ['', 'Todos os eventos'],
  ['NOTA', 'Notas rápidas'],
  ['ETAPA_ALTERADA', 'Etapa alterada'],
  ['STATUS_ALTERADO', 'Status alterado'],
  ['VALOR_ALTERADO', 'Valor alterado'],
  ['PROPOSTA_VINCULADA', 'Proposta vinculada'],
  ['CONVERSAO', 'Conversão em pedido'],
  ['PEDIDO_EXCLUIDO', 'Pedido excluído'],
  ['ATIVIDADE', 'Atividades'],
  ['CRIADO', 'Criação'],
] as const;

const STAKEHOLDER_PAPEL_OPTIONS = [
  ['DECISOR', 'Decisor'],
  ['COMPRADOR', 'Comprador'],
  ['ENGENHARIA_TECNICO', 'Engenharia / Técnico'],
  ['FINANCEIRO', 'Financeiro'],
  ['INFLUENCIADOR', 'Influenciador'],
  ['OUTRO', 'Outro'],
] as const;

const formatDateTime = (value: string) => {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat('pt-BR', {
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(date);
};

function positiveInt(value: unknown): number | null {
  const n = Number(value);
  return Number.isInteger(n) && n > 0 ? n : null;
}

const CRMOportunidadeDetalhe = () => {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const [searchParams] = useSearchParams();
  const rawLeadId = searchParams.get('lead_id');
  const rawClienteId = searchParams.get('cliente_id');
  const rawResponsavelId = searchParams.get('responsavel_id');
  const leadIdInicial = rawLeadId && /^[1-9]\d*$/.test(rawLeadId) ? rawLeadId : '';
  const clienteIdInicial = rawClienteId && /^[1-9]\d*$/.test(rawClienteId) ? rawClienteId : '';
  const responsavelIdInicial = rawResponsavelId && /^[1-9]\d*$/.test(rawResponsavelId) ? rawResponsavelId : '';
  const isNova = id === undefined || id === 'nova';
  const idValido = !isNova && /^[1-9]\d*$/.test(id) && Number.isSafeInteger(Number(id));

  const [oportunidade, setOportunidade] = useState<CrmOportunidade | null>(null);
  const [form, setForm] = useState<OpportunityForm>(emptyForm);
  const [loading, setLoading] = useState(!isNova && idValido);
  const [loadError, setLoadError] = useState<string | null>(
    !isNova && !idValido ? 'Identificador de oportunidade inválido.' : null,
  );
  const [attempt, setAttempt] = useState(0);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [leads, setLeads] = useState<CrmLead[]>([]);
  const [clientes, setClientes] = useState<Cliente[]>([]);
  const [colaboradores, setColaboradores] = useState<Colaborador[]>([]);
  const [produtos, setProdutos] = useState<Produto[]>([]);
  const [itensEscopo, setItensEscopo] = useState<CrmOportunidadeItemEscopo[]>([]);
  const [itemEditandoId, setItemEditandoId] = useState<number | null>(null);
  const [itemProdutoId, setItemProdutoId] = useState('');
  const [itemDescricao, setItemDescricao] = useState('');
  const [itemQuantidade, setItemQuantidade] = useState('1');
  const [itemValorUnit, setItemValorUnit] = useState('0');
  const [itemObservacao, setItemObservacao] = useState('');
  const [itemAtualizarValor, setItemAtualizarValor] = useState(false);
  const [salvandoItem, setSalvandoItem] = useState(false);
  const [aplicandoValor, setAplicandoValor] = useState(false);
  const [itemErro, setItemErro] = useState<string | null>(null);
  const [stakeholders, setStakeholders] = useState<CrmStakeholderOportunidade[]>([]);
  const [stEditandoId, setStEditandoId] = useState<number | null>(null);
  const [stNome, setStNome] = useState('');
  const [stCargo, setStCargo] = useState('');
  const [stPapel, setStPapel] = useState('COMPRADOR');
  const [stEmail, setStEmail] = useState('');
  const [stTelefone, setStTelefone] = useState('');
  const [stPrincipal, setStPrincipal] = useState(false);
  const [stObservacoes, setStObservacoes] = useState('');
  const [salvandoSt, setSalvandoSt] = useState(false);
  const [stErro, setStErro] = useState<string | null>(null);
  const [atividades, setAtividades] = useState<CrmAtividade[]>([]);
  const [historico, setHistorico] = useState<CrmHistoricoOportunidade[]>([]);
  const [historicoLoading, setHistoricoLoading] = useState(false);
  const [historicoTipo, setHistoricoTipo] = useState('');
  const [historicoBusca, setHistoricoBusca] = useState('');
  const [notaTitulo, setNotaTitulo] = useState('');
  const [notaDescricao, setNotaDescricao] = useState('');
  const [salvandoNota, setSalvandoNota] = useState(false);
  const [notaErro, setNotaErro] = useState<string | null>(null);
  const [gerandoProposta, setGerandoProposta] = useState(false);
  const [rastreabilidade, setRastreabilidade] = useState<CrmRastreabilidade | null>(null);

  const loadAtividades = useCallback((oportunidadeId: number) => {
    const listFn = crmService.atividades?.listPaginated;
    if (typeof listFn !== 'function') return;
    listFn({ oportunidade_id: oportunidadeId, limit: 20 })
      .then((res) => setAtividades(res.results || []))
      .catch(() => setAtividades([]));
  }, []);

  const loadHistorico = useCallback(
    (oportunidadeId: number, tipoFiltro = '', buscaFiltro = '') => {
      const histFn = crmService.oportunidades?.historico;
      if (typeof histFn !== 'function') return;
      setHistoricoLoading(true);
      histFn(oportunidadeId, {
        limit: 50,
        tipo: tipoFiltro || undefined,
        search: buscaFiltro.trim() || undefined,
      })
        .then((res) => setHistorico(res.results || []))
        .catch(() => setHistorico([]))
        .finally(() => setHistoricoLoading(false));
    },
    [],
  );

  useEffect(() => {
    let active = true;
    Promise.all([
      crmService.leads.getAll({ limit: 100 }).catch(() => []),
      clientesService.getAll({ limit: 100 }).catch(() => []),
      colaboradoresService.getAll({ ativo: true, limit: 100 }).catch(() => []),
      typeof produtosService?.getAll === 'function'
        ? produtosService.getAll({ limit: 100 }).catch(() => [])
        : Promise.resolve([]),
    ]).then(([loadedLeads, loadedClientes, loadedColaboradores, loadedProdutos]) => {
      if (!active) return;
      setLeads(loadedLeads);
      setClientes(loadedClientes);
      setColaboradores(loadedColaboradores);
      setProdutos(Array.isArray(loadedProdutos) ? loadedProdutos : []);
    });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (isNova) {
      setOportunidade(null);
      setForm({
        ...emptyForm,
        lead_id: leadIdInicial,
        cliente_id: clienteIdInicial,
        responsavel_id: responsavelIdInicial,
      });
      setLoadError(null);
      setFormError(null);
      setLoading(false);
      return;
    }
    if (!idValido) {
      setOportunidade(null);
      setLoadError('Identificador de oportunidade inválido.');
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    setLoadError(null);
    crmService.oportunidades.getById(Number(id)).then(
      (loaded) => {
        if (!active) return;
        setOportunidade(loaded);
        setForm(opportunityToForm(loaded));
        setItensEscopo(Array.isArray(loaded.itens_escopo) ? loaded.itens_escopo : []);
        setStakeholders(Array.isArray(loaded.stakeholders) ? loaded.stakeholders : []);
        setFormError(null);
        setLoading(false);
        loadAtividades(loaded.id);
        loadHistorico(loaded.id, '', '');
        if (typeof crmService.oportunidades?.rastreabilidade === 'function') {
          crmService.oportunidades
            .rastreabilidade(loaded.id)
            .then((data) => {
              if (active) setRastreabilidade(data);
            })
            .catch(() => {
              if (active) setRastreabilidade(null);
            });
        }
      },
      () => {
        if (!active) return;
        setLoadError('Não foi possível carregar a oportunidade.');
        setLoading(false);
      },
    );
    return () => {
      active = false;
    };
  }, [id, isNova, idValido, attempt, leadIdInicial, clienteIdInicial, responsavelIdInicial, loadAtividades, loadHistorico]);

  const gerarPropostaDireto = async () => {
    if (!oportunidade || gerandoProposta) return;
    setGerandoProposta(true);
    try {
      const resultado = await crmService.oportunidades.gerarProposta(oportunidade.id);
      toast.success(
        `Proposta ${resultado.proposta_numero} gerada com ${resultado.itens} item(ns) do escopo.`,
      );
      navigate(`/propostas/${resultado.proposta_id}`);
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setGerandoProposta(false);
    }
  };

  const concluirAtividade = async (atividade: CrmAtividade) => {
    if (!oportunidade || typeof crmService.atividades?.update !== 'function') return;
    try {
      await crmService.atividades.update(atividade.id, { status: 'CONCLUIDA' });
      toast.success(`Atividade "${atividade.titulo}" concluída.`);
      loadAtividades(oportunidade.id);
      loadHistorico(oportunidade.id, historicoTipo, historicoBusca);
    } catch (err) {
      setFormError(apiErrorMessage(err));
    }
  };

  const adicionarNota = async () => {
    if (!oportunidade || typeof crmService.oportunidades?.criarNota !== 'function') return;
    if (!notaDescricao.trim()) {
      setNotaErro('Informe o conteúdo da nota.');
      return;
    }
    setSalvandoNota(true);
    setNotaErro(null);
    try {
      await crmService.oportunidades.criarNota(oportunidade.id, {
        titulo: notaTitulo.trim() || undefined,
        descricao: notaDescricao.trim(),
      });
      setNotaTitulo('');
      setNotaDescricao('');
      toast.success('Nota adicionada à linha do tempo.');
      loadHistorico(oportunidade.id, historicoTipo, historicoBusca);
    } catch (err) {
      setNotaErro(apiErrorMessage(err));
    } finally {
      setSalvandoNota(false);
    }
  };

  const resetFormItemEscopo = () => {
    setItemEditandoId(null);
    setItemProdutoId('');
    setItemDescricao('');
    setItemQuantidade('1');
    setItemValorUnit('0');
    setItemObservacao('');
    setItemErro(null);
  };

  const selecionarProdutoEscopo = (produtoIdStr: string) => {
    setItemProdutoId(produtoIdStr);
    if (!produtoIdStr) return;
    const prod = produtos.find((p) => String(p.id) === produtoIdStr);
    if (prod && !itemDescricao.trim()) {
      setItemDescricao(prod.descricao || '');
    }
  };

  const iniciarEdicaoItemEscopo = (item: CrmOportunidadeItemEscopo) => {
    setItemEditandoId(item.id);
    setItemProdutoId(item.produto_id ? String(item.produto_id) : '');
    setItemDescricao(item.descricao_tecnica || item.produto_descricao || '');
    setItemQuantidade(String(item.quantidade ?? '1'));
    setItemValorUnit(String(item.valor_unitario_estimado ?? '0'));
    setItemObservacao(item.observacao_tecnica || '');
    setItemErro(null);
  };

  const salvarItemEscopo = async () => {
    if (!oportunidade) return;
    const qtd = Number(itemQuantidade);
    const valUnit = Number(itemValorUnit || 0);
    if (!itemProdutoId && !itemDescricao.trim()) {
      setItemErro('Selecione um produto ou informe a descrição técnica do item.');
      return;
    }
    if (!Number.isFinite(qtd) || qtd <= 0) {
      setItemErro('Informe uma quantidade maior que zero.');
      return;
    }
    if (!Number.isFinite(valUnit) || valUnit < 0) {
      setItemErro('O valor unitário estimado não pode ser negativo.');
      return;
    }
    setSalvandoItem(true);
    setItemErro(null);
    try {
      const payload = {
        produto_id: itemProdutoId ? Number(itemProdutoId) : null,
        descricao_tecnica: itemDescricao.trim(),
        quantidade: itemQuantidade,
        valor_unitario_estimado: itemValorUnit || '0',
        observacao_tecnica: itemObservacao.trim(),
        atualizar_valor_estimado: itemAtualizarValor,
      };
      if (itemEditandoId) {
        const updated = await crmService.oportunidades.atualizarItemEscopo(
          oportunidade.id,
          itemEditandoId,
          payload,
        );
        setItensEscopo((prev) => prev.map((it) => (it.id === itemEditandoId ? updated : it)));
        if (updated.oportunidade_valor_estimado !== undefined && itemAtualizarValor) {
          const novoVal = updated.oportunidade_valor_estimado;
          setOportunidade((prev) => (prev ? { ...prev, valor_estimado: novoVal } : prev));
          setForm((prev) => ({ ...prev, valor_estimado: novoVal }));
          loadHistorico(oportunidade.id, historicoTipo, historicoBusca);
        }
        toast.success('Item do escopo técnico atualizado.');
      } else {
        const created = await crmService.oportunidades.criarItemEscopo(oportunidade.id, payload);
        setItensEscopo((prev) => [...prev, created]);
        if (created.oportunidade_valor_estimado !== undefined && itemAtualizarValor) {
          const novoVal = created.oportunidade_valor_estimado;
          setOportunidade((prev) => (prev ? { ...prev, valor_estimado: novoVal } : prev));
          setForm((prev) => ({ ...prev, valor_estimado: novoVal }));
          loadHistorico(oportunidade.id, historicoTipo, historicoBusca);
        }
        toast.success('Item adicionado ao escopo técnico.');
      }
      resetFormItemEscopo();
    } catch (err) {
      setItemErro(apiErrorMessage(err));
    } finally {
      setSalvandoItem(false);
    }
  };

  const removerItemEscopo = async (item: CrmOportunidadeItemEscopo) => {
    if (!oportunidade) return;
    try {
      const res = await crmService.oportunidades.excluirItemEscopo(oportunidade.id, item.id, {
        atualizar_valor_estimado: itemAtualizarValor,
      });
      setItensEscopo((prev) => prev.filter((it) => it.id !== item.id));
      if (itemEditandoId === item.id) {
        resetFormItemEscopo();
      }
      if (res.oportunidade_valor_estimado !== undefined && itemAtualizarValor) {
        const novoVal = res.oportunidade_valor_estimado;
        setOportunidade((prev) => (prev ? { ...prev, valor_estimado: novoVal } : prev));
        setForm((prev) => ({ ...prev, valor_estimado: novoVal }));
        loadHistorico(oportunidade.id, historicoTipo, historicoBusca);
      }
      toast.success('Item removido do escopo técnico.');
    } catch (err) {
      setItemErro(apiErrorMessage(err));
    }
  };

  const aplicarSomaEscopoNoValor = async () => {
    if (!oportunidade || typeof crmService.oportunidades?.aplicarValorEscopo !== 'function') return;
    setAplicandoValor(true);
    setItemErro(null);
    try {
      const res = await crmService.oportunidades.aplicarValorEscopo(oportunidade.id);
      setOportunidade((prev) => (prev ? { ...prev, valor_estimado: res.valor_estimado } : prev));
      setForm((prev) => ({ ...prev, valor_estimado: res.valor_estimado }));
      toast.success('Valor estimado da oportunidade atualizado com a soma do escopo.');
      loadHistorico(oportunidade.id, historicoTipo, historicoBusca);
    } catch (err) {
      setItemErro(apiErrorMessage(err));
    } finally {
      setAplicandoValor(false);
    }
  };

  const valorEscopoCalculado = itensEscopo.reduce(
    (acc, item) => acc + Number(item.valor_total_estimado || 0),
    0,
  );

  const resetFormStakeholder = () => {
    setStEditandoId(null);
    setStNome('');
    setStCargo('');
    setStPapel('COMPRADOR');
    setStEmail('');
    setStTelefone('');
    setStPrincipal(false);
    setStObservacoes('');
    setStErro(null);
  };

  const iniciarEdicaoStakeholder = (st: CrmStakeholderOportunidade) => {
    setStEditandoId(st.id);
    setStNome(st.nome || '');
    setStCargo(st.cargo || '');
    setStPapel(st.papel || 'COMPRADOR');
    setStEmail(st.email || '');
    setStTelefone(st.telefone || '');
    setStPrincipal(Boolean(st.principal));
    setStObservacoes(st.observacoes || '');
    setStErro(null);
  };

  const salvarStakeholder = async () => {
    if (!oportunidade) return;
    if (!stNome.trim()) {
      setStErro('Informe o nome do stakeholder/contato.');
      return;
    }
    setSalvandoSt(true);
    setStErro(null);
    try {
      const payload = {
        nome: stNome.trim(),
        cargo: stCargo.trim(),
        papel: stPapel,
        email: stEmail.trim(),
        telefone: stTelefone.trim(),
        principal: stPrincipal,
        observacoes: stObservacoes.trim(),
      };
      if (stEditandoId) {
        const updated = await crmService.oportunidades.atualizarStakeholder(
          oportunidade.id,
          stEditandoId,
          payload,
        );
        setStakeholders((prev) =>
          prev.map((row) =>
            row.id === stEditandoId
              ? updated
              : updated.principal
                ? { ...row, principal: false }
                : row,
          ),
        );
        toast.success('Stakeholder atualizado.');
      } else {
        const created = await crmService.oportunidades.criarStakeholder(oportunidade.id, payload);
        setStakeholders((prev) => {
          const base = created.principal ? prev.map((row) => ({ ...row, principal: false })) : prev;
          return created.principal ? [created, ...base] : [...base, created];
        });
        toast.success('Stakeholder adicionado à oportunidade.');
      }
      resetFormStakeholder();
    } catch (err) {
      setStErro(apiErrorMessage(err));
    } finally {
      setSalvandoSt(false);
    }
  };

  const removerStakeholder = async (st: CrmStakeholderOportunidade) => {
    if (!oportunidade) return;
    try {
      await crmService.oportunidades.excluirStakeholder(oportunidade.id, st.id);
      setStakeholders((prev) => prev.filter((row) => row.id !== st.id));
      if (stEditandoId === st.id) {
        resetFormStakeholder();
      }
      toast.success('Stakeholder removido.');
    } catch (err) {
      setStErro(apiErrorMessage(err));
    }
  };

  const field = (key: keyof OpportunityForm, value: string) =>
    setForm((previous) => ({ ...previous, [key]: value }));

  const save = async () => {
    if (!form.titulo.trim()) {
      setFormError('Informe o título da oportunidade.');
      return;
    }
    if (!form.lead_id && !form.cliente_id) {
      setFormError('Vincule um interessado ou um cliente.');
      return;
    }
    if (form.status === 'PERDIDA' && !form.motivo_perda.trim()) {
      setFormError('Informe o motivo da perda.');
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      const payload: CrmOportunidadePayload = {
        titulo: form.titulo.trim(),
        status: form.status,
        etapa: form.etapa,
        lead_id: form.lead_id ? Number(form.lead_id) : null,
        cliente_id: form.cliente_id ? Number(form.cliente_id) : null,
        responsavel_id: form.responsavel_id ? Number(form.responsavel_id) : null,
        valor_estimado: form.valor_estimado || '0',
        probabilidade: Math.max(0, Math.min(100, Number(form.probabilidade) || 0)),
        previsao_fechamento: form.previsao_fechamento || null,
        proxima_acao: form.proxima_acao || null,
        motivo_perda: form.motivo_perda.trim(),
        observacoes: form.observacoes.trim(),
      };
      if (isNova) {
        const criada = await crmService.oportunidades.create(payload);
        toast.success('Oportunidade criada com sucesso.');
        navigate(`/crm/oportunidades/${criada.id}`, { replace: true });
      } else if (oportunidade) {
        const atualizada = await crmService.oportunidades.update(oportunidade.id, payload);
        setOportunidade(atualizada);
        setForm(opportunityToForm(atualizada));
        toast.success('Oportunidade salva com sucesso.');
        loadHistorico(atualizada.id, historicoTipo, historicoBusca);
      }
    } catch (err) {
      setFormError(apiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const remove = () => {
    if (!oportunidade) return;
    navigate(`/crm/oportunidades/${oportunidade.id}/excluir`, {
      state: { voltar: `/crm/oportunidades/${oportunidade.id}` },
    });
  };

  if (loading) {
    return <p role="status" className="p-4 text-sm text-muted-foreground">Carregando oportunidade...</p>;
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
          <Link to="/crm/oportunidades" className="erp-btn-outline">
            Voltar para oportunidades
          </Link>
        </div>
      </div>
    );
  }

  const propostas = oportunidade?.propostas_resumo ?? [];
  const pedidos = oportunidade?.pedidos_venda_resumo ?? [];

  return (
    <div className="space-y-4">
      <PageHeader
        title={isNova ? 'Nova oportunidade' : oportunidade?.titulo || 'Oportunidade'}
        description={
          isNova
            ? 'Cadastre uma nova negociação no funil de vendas comercial do relacionamento com clientes.'
            : 'Gerencie etapas, responsáveis, propostas comerciais e pedidos de venda vinculados.'
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link to="/crm/oportunidades" className="erp-btn-outline inline-flex items-center gap-1.5">
              <ArrowLeft className="h-4 w-4" />
              <span>Voltar</span>
            </Link>
            {!isNova && oportunidade ? (
              <button
                type="button"
                className="erp-btn-outline inline-flex items-center gap-1.5 text-primary"
                onClick={() => navigate(`/propostas/nova?oportunidade_id=${oportunidade.id}`)}
              >
                <FilePlus2 className="h-4 w-4" />
                <span>Gerar proposta</span>
              </button>
            ) : null}
            {!isNova && oportunidade ? (
              <button
                type="button"
                className="erp-btn-primary inline-flex items-center gap-1.5"
                onClick={() => void gerarPropostaDireto()}
                disabled={gerandoProposta}
                title="Cria a proposta já com cliente e itens do escopo, sem redigitar"
              >
                <FilePlus2 className="h-4 w-4" />
                <span>{gerandoProposta ? 'Gerando...' : 'Gerar com itens do escopo'}</span>
              </button>
            ) : null}
            <button
              type="button"
              className="erp-btn-primary inline-flex items-center gap-1.5"
              onClick={() => void save()}
              disabled={saving}
            >
              <Save className="h-4 w-4" />
              <span>{saving ? 'Salvando...' : 'Salvar'}</span>
            </button>
            {!isNova && oportunidade ? (
              <button
                type="button"
                className="erp-btn-ghost text-destructive inline-flex items-center gap-1.5"
                onClick={remove}
              >
                <Trash2 className="h-4 w-4" />
                <span>Excluir</span>
              </button>
            ) : null}
          </div>
        }
      />

      {!isNova && oportunidade ? (
        <div className="grid grid-cols-2 gap-3 rounded-lg border border-border bg-muted/15 px-4 py-2.5 text-sm lg:grid-cols-4">
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Cliente / Interessado</span>
            {oportunidade.cliente_id ? (
              <Link
                to={`/crm/contas/${oportunidade.cliente_id}`}
                className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                title="Abrir visão Conta 360°"
              >
                <span>{oportunidade.cliente_nome || `Conta #${oportunidade.cliente_id}`}</span>
                <ExternalLink className="h-3 w-3" />
              </Link>
            ) : (
              <span className="font-medium text-foreground">
                {oportunidade.lead_nome || '—'}
              </span>
            )}
          </div>
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Etapa / Status</span>
            <div className="mt-0.5 flex flex-wrap items-center gap-2">
              <span className="font-medium text-foreground">
                {ETAPA_LABELS[oportunidade.etapa] || oportunidade.etapa || '—'}
              </span>
              <StatusBadge status={oportunidade.status || 'ABERTA'} />
              {isOportunidadeEstagnada(oportunidade) ? (
                <span className="inline-flex items-center gap-1 rounded bg-warning-soft px-1.5 py-0.5 text-[11px] font-semibold text-warning-soft-foreground ">
                  <Clock3 className="h-3 w-3" />
                  Estagnada ({calcularDiasSemMovimentacao(oportunidade)}d)
                </span>
              ) : null}
            </div>
          </div>
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Valor / Ponderado</span>
            <span className="font-semibold tabular-nums text-foreground">
              R$ {Number(oportunidade.valor_estimado || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2 })}
            </span>
            <span className="block text-xs tabular-nums text-primary">
              {oportunidade.probabilidade ?? 0}% · Pond.: R${' '}
              {calcularReceitaPonderada(oportunidade.valor_estimado, oportunidade.probabilidade).toLocaleString('pt-BR', {
                minimumFractionDigits: 2,
              })}
            </span>
          </div>
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Prazos & Propostas</span>
            <span className="block font-medium text-foreground">
              {oportunidade.propostas_count ?? propostas.length} proposta(s) · {pedidos.length} pedido(s)
            </span>
            {oportunidade.origem_label ? (
              <span className="mt-0.5 block text-xs text-muted-foreground">
                Origem do interessado: {oportunidade.origem_label}
              </span>
            ) : null}
            {oportunidade.proxima_acao ? (
              <span className="mt-0.5 inline-flex items-center gap-1 text-xs text-muted-foreground">
                <span>Próx. ação: {new Date(`${oportunidade.proxima_acao}T12:00:00`).toLocaleDateString('pt-BR')}</span>
                {oportunidade.status === 'ABERTA' && classificarPrazoData(oportunidade.proxima_acao) === 'ATRASADA' ? (
                  <span className="rounded bg-destructive/15 px-1.5 py-0.5 text-[10px] font-semibold text-destructive">
                    Atrasada
                  </span>
                ) : null}
              </span>
            ) : null}
          </div>
        </div>
      ) : null}

      <NexusCard>
        <h2 className="mb-4 text-sm font-semibold text-foreground">Dados da oportunidade</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <label className="sm:col-span-2 lg:col-span-3 text-sm font-medium">
            Título *
            <input
              className="erp-input mt-1 w-full"
              value={form.titulo}
              onChange={(event) => field('titulo', event.target.value)}
            />
          </label>
          <label className="text-sm font-medium">
            Interessado
            <select
              className="erp-select mt-1 w-full"
              value={form.lead_id}
              onChange={(event) => field('lead_id', event.target.value)}
            >
              <option value="">Nenhum interessado</option>
              {leads.map((lead) => (
                <option key={lead.id} value={lead.id}>
                  {lead.nome}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm font-medium">
            Cliente
            <select
              className="erp-select mt-1 w-full"
              value={form.cliente_id}
              onChange={(event) => field('cliente_id', event.target.value)}
            >
              <option value="">Nenhum cliente</option>
              {clientes.map((cliente) => (
                <option key={cliente.id} value={cliente.id}>
                  {cliente.razao_social}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm font-medium">
            Responsável
            <select
              className="erp-select mt-1 w-full"
              value={form.responsavel_id}
              onChange={(event) => field('responsavel_id', event.target.value)}
            >
              <option value="">Sem responsável</option>
              {colaboradores.map((colaborador) => (
                <option key={colaborador.id} value={colaborador.id}>
                  {colaborador.nome}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm font-medium">
            Etapa
            <select
              className="erp-select mt-1 w-full"
              value={form.etapa}
              onChange={(event) => field('etapa', event.target.value)}
            >
              <option value="QUALIFICACAO">Qualificação</option>
              <option value="ESPECIFICACAO">Especificação técnica</option>
              <option value="PROPOSTA">Proposta</option>
              <option value="NEGOCIACAO">Negociação</option>
              <option value="FECHAMENTO">Fechamento</option>
            </select>
          </label>
          <label className="text-sm font-medium">
            Status
            <select
              className="erp-select mt-1 w-full"
              value={form.status}
              onChange={(event) => field('status', event.target.value)}
            >
              <option value="ABERTA">Aberta</option>
              <option value="GANHA">Ganha</option>
              <option value="PERDIDA">Perdida</option>
            </select>
          </label>
          <label className="text-sm font-medium">
            Valor estimado
            <input
              type="number"
              min="0"
              step="0.01"
              className="erp-input mt-1 w-full"
              value={form.valor_estimado}
              onChange={(event) => field('valor_estimado', event.target.value)}
            />
          </label>
          <label className="text-sm font-medium">
            Probabilidade (%)
            <input
              type="number"
              min="0"
              max="100"
              className="erp-input mt-1 w-full"
              value={form.probabilidade}
              onChange={(event) => field('probabilidade', event.target.value)}
            />
          </label>
          <label className="text-sm font-medium">
            Previsão de fechamento
            <input
              type="date"
              className="erp-input mt-1 w-full"
              value={form.previsao_fechamento}
              onChange={(event) => field('previsao_fechamento', event.target.value)}
            />
          </label>
          <label className="text-sm font-medium">
            Próxima ação
            <input
              type="date"
              className="erp-input mt-1 w-full"
              value={form.proxima_acao}
              onChange={(event) => field('proxima_acao', event.target.value)}
            />
          </label>
          <label className="sm:col-span-2 lg:col-span-3 text-sm font-medium">
            Motivo da perda
            <input
              className="erp-input mt-1 w-full"
              value={form.motivo_perda}
              onChange={(event) => field('motivo_perda', event.target.value)}
            />
          </label>
          <label className="sm:col-span-2 lg:col-span-3 text-sm font-medium">
            Observações
            <textarea
              className="erp-input mt-1 min-h-24 w-full"
              value={form.observacoes}
              onChange={(event) => field('observacoes', event.target.value)}
            />
          </label>
        </div>
        {formError ? <p role="alert" className="mt-4 text-sm text-destructive">{formError}</p> : null}
      </NexusCard>

      {!isNova && oportunidade ? (
        <NexusCard>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-foreground">Escopo Técnico / Itens Estimados</h2>
              <p className="text-xs text-muted-foreground">
                {itensEscopo.length} item(ns) · Soma estimada:{' '}
                <strong className="tabular-nums text-foreground">
                  R$ {valorEscopoCalculado.toLocaleString('pt-BR', { minimumFractionDigits: 2 })}
                </strong>
              </p>
            </div>
            {itensEscopo.length > 0 ? (
              <button
                type="button"
                className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
                disabled={aplicandoValor}
                onClick={() => void aplicarSomaEscopoNoValor()}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                <span>{aplicandoValor ? 'Aplicando...' : 'Aplicar soma no valor estimado'}</span>
              </button>
            ) : null}
          </div>

          <div className="mb-4 rounded-lg border border-border bg-muted/15 p-3">
            <div className="mb-2 flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-foreground">
                <PackagePlus className="h-3.5 w-3.5 text-primary" />
                <span>{itemEditandoId ? 'Editar item do escopo' : 'Adicionar item técnico'}</span>
              </span>
              {itemEditandoId ? (
                <button
                  type="button"
                  onClick={resetFormItemEscopo}
                  className="text-xs font-medium text-muted-foreground hover:text-foreground hover:underline"
                >
                  Cancelar edição
                </button>
              ) : null}
            </div>

            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-6">
              <select
                aria-label="Produto do catálogo (opcional)"
                className="erp-select h-9 text-xs lg:col-span-2"
                value={itemProdutoId}
                onChange={(event) => selecionarProdutoEscopo(event.target.value)}
              >
                <option value="">Item técnico avulso (sem produto)</option>
                {produtos.map((produto) => (
                  <option key={produto.id} value={String(produto.id)}>
                    {produto.codigo_completo ? `${produto.codigo_completo} — ` : ''}
                    {produto.descricao}
                  </option>
                ))}
              </select>
              <input
                aria-label="Descrição técnica do item"
                className="erp-input h-9 text-xs lg:col-span-2"
                placeholder="Descrição técnica (ex.: Válvula esfera 2 pol 300# WCB)"
                value={itemDescricao}
                onChange={(event) => setItemDescricao(event.target.value)}
              />
              <input
                type="number"
                min="0.001"
                step="0.001"
                aria-label="Quantidade do item"
                className="erp-input h-9 text-xs"
                placeholder="Qtd."
                value={itemQuantidade}
                onChange={(event) => setItemQuantidade(event.target.value)}
              />
              <input
                type="number"
                min="0"
                step="0.01"
                aria-label="Valor unitário estimado"
                className="erp-input h-9 text-xs"
                placeholder="Vlr. unit. (R$)"
                value={itemValorUnit}
                onChange={(event) => setItemValorUnit(event.target.value)}
              />
              <input
                aria-label="Observação técnica do item"
                className="erp-input h-9 text-xs sm:col-span-2 lg:col-span-4"
                placeholder="Observação técnica (norma, vedação, atuador, prazo...)"
                value={itemObservacao}
                onChange={(event) => setItemObservacao(event.target.value)}
              />
              <div className="flex items-center justify-end gap-2 sm:col-span-2 lg:col-span-2">
                <button
                  type="button"
                  className="erp-btn-primary erp-btn-sm w-full sm:w-auto"
                  disabled={salvandoItem}
                  onClick={() => void salvarItemEscopo()}
                >
                  {salvandoItem ? 'Salvando...' : itemEditandoId ? 'Salvar item' : 'Adicionar item'}
                </button>
              </div>
            </div>

            <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
              <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs text-muted-foreground">
                <input
                  type="checkbox"
                  checked={itemAtualizarValor}
                  onChange={(event) => setItemAtualizarValor(event.target.checked)}
                />
                <span>Atualizar valor estimado da oportunidade ao salvar/remover</span>
              </label>
              <span className="text-[11px] text-muted-foreground">
                Ao gerar proposta, estes itens serão pré-carregados mantendo o motor fiscal e de precificação padrão.
              </span>
            </div>
            {itemErro ? <p role="alert" className="mt-2 text-xs text-destructive">{itemErro}</p> : null}
          </div>

          {itensEscopo.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Nenhum item técnico estimado cadastrado para esta oportunidade ainda.
            </p>
          ) : (
            <ul className="space-y-2">
              {itensEscopo.map((item) => (
                <li
                  key={item.id}
                  className="flex flex-col gap-2 rounded-md border border-border bg-muted/15 px-3 py-2 text-xs sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-0.5">
                    <div className="flex flex-wrap items-center gap-1.5">
                      {item.produto_codigo ? (
                        <span className="rounded bg-primary/10 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-primary">
                          {item.produto_codigo}
                        </span>
                      ) : (
                        <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
                          Item avulso
                        </span>
                      )}
                      <span className="font-semibold text-foreground">
                        {item.descricao_tecnica || item.produto_descricao}
                      </span>
                    </div>
                    {item.observacao_tecnica ? (
                      <p className="text-[11px] text-muted-foreground">{item.observacao_tecnica}</p>
                    ) : null}
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    <div className="text-right tabular-nums">
                      <div className="font-semibold text-foreground">
                        R$ {Number(item.valor_total_estimado || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2 })}
                      </div>
                      <div className="text-[11px] text-muted-foreground">
                        {Number(item.quantidade || 0).toLocaleString('pt-BR')} {item.produto_unidade || 'un'} × R${' '}
                        {Number(item.valor_unitario_estimado || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2 })}
                      </div>
                    </div>
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        className="erp-btn-ghost erp-btn-sm"
                        title="Editar item"
                        aria-label={`Editar item ${item.descricao_tecnica || item.produto_descricao}`}
                        onClick={() => iniciarEdicaoItemEscopo(item)}
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        className="erp-btn-ghost erp-btn-sm text-destructive"
                        title="Remover item"
                        aria-label={`Remover item ${item.descricao_tecnica || item.produto_descricao}`}
                        onClick={() => void removerItemEscopo(item)}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </NexusCard>
      ) : null}

      {!isNova && oportunidade ? (
        <NexusCard>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-foreground">Stakeholders / Contatos do Negócio</h2>
              <p className="text-xs text-muted-foreground">
                {stakeholders.length} contato(s) mapeado(s) nesta negociação (decisores, compras, engenharia e financeiro).
              </p>
            </div>
            {oportunidade.cliente_id ? (
              <Link
                to={`/crm/contas/${oportunidade.cliente_id}`}
                className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
              >
                <span>Ver Conta 360°</span>
                <ExternalLink className="h-3.5 w-3.5" />
              </Link>
            ) : null}
          </div>

          <div className="mb-4 rounded-lg border border-border bg-muted/15 p-3">
            <div className="mb-2 flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-foreground">
                <UserPlus className="h-3.5 w-3.5 text-primary" />
                <span>{stEditandoId ? 'Editar stakeholder' : 'Adicionar stakeholder'}</span>
              </span>
              {stEditandoId ? (
                <button
                  type="button"
                  onClick={resetFormStakeholder}
                  className="text-xs font-medium text-muted-foreground hover:text-foreground hover:underline"
                >
                  Cancelar edição
                </button>
              ) : null}
            </div>

            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-6">
              <input
                aria-label="Nome do stakeholder"
                className="erp-input h-9 text-xs lg:col-span-2"
                placeholder="Nome completo (ex.: Eng. Roberto Silva)"
                value={stNome}
                onChange={(event) => setStNome(event.target.value)}
              />
              <select
                aria-label="Papel do stakeholder"
                className="erp-select h-9 text-xs"
                value={stPapel}
                onChange={(event) => setStPapel(event.target.value)}
              >
                {STAKEHOLDER_PAPEL_OPTIONS.map(([codigo, label]) => (
                  <option key={codigo} value={codigo}>
                    {label}
                  </option>
                ))}
              </select>
              <input
                aria-label="Cargo do stakeholder"
                className="erp-input h-9 text-xs"
                placeholder="Cargo (ex.: Gerente de Compras)"
                value={stCargo}
                onChange={(event) => setStCargo(event.target.value)}
              />
              <input
                type="email"
                aria-label="E-mail do stakeholder"
                className="erp-input h-9 text-xs"
                placeholder="E-mail"
                value={stEmail}
                onChange={(event) => setStEmail(event.target.value)}
              />
              <input
                aria-label="Telefone do stakeholder"
                className="erp-input h-9 text-xs"
                placeholder="Telefone / WhatsApp"
                value={stTelefone}
                onChange={(event) => setStTelefone(event.target.value)}
              />
              <input
                aria-label="Observações do stakeholder"
                className="erp-input h-9 text-xs sm:col-span-2 lg:col-span-4"
                placeholder="Observações (influência na decisão, preferências técnicas...)"
                value={stObservacoes}
                onChange={(event) => setStObservacoes(event.target.value)}
              />
              <div className="flex items-center justify-end gap-2 sm:col-span-2 lg:col-span-2">
                <button
                  type="button"
                  className="erp-btn-primary erp-btn-sm w-full sm:w-auto"
                  disabled={salvandoSt}
                  onClick={() => void salvarStakeholder()}
                >
                  {salvandoSt ? 'Salvando...' : stEditandoId ? 'Salvar stakeholder' : 'Adicionar stakeholder'}
                </button>
              </div>
            </div>

            <label className="mt-2 inline-flex cursor-pointer items-center gap-1.5 text-xs text-muted-foreground">
              <input
                type="checkbox"
                checked={stPrincipal}
                onChange={(event) => setStPrincipal(event.target.checked)}
              />
              <span>Contato principal desta oportunidade</span>
            </label>
            {stErro ? <p role="alert" className="mt-2 text-xs text-destructive">{stErro}</p> : null}
          </div>

          {stakeholders.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Nenhum stakeholder cadastrado para esta oportunidade ainda.
            </p>
          ) : (
            <ul className="space-y-2">
              {stakeholders.map((st) => (
                <li
                  key={st.id}
                  className="flex flex-col gap-2 rounded-md border border-border bg-muted/15 px-3 py-2 text-xs sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-0.5">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-semibold text-foreground">{st.nome}</span>
                      <span className="rounded bg-primary/10 px-1.5 py-0.5 text-[10px] font-semibold text-primary">
                        {st.papel_label || st.papel}
                      </span>
                      {st.principal ? (
                        <span className="inline-flex items-center gap-0.5 rounded bg-warning-soft px-1.5 py-0.5 text-[10px] font-semibold text-warning-soft-foreground ">
                          <Star className="h-2.5 w-2.5" />
                          Principal
                        </span>
                      ) : null}
                    </div>
                    <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-muted-foreground">
                      {st.cargo ? <span>{st.cargo}</span> : null}
                      {st.email ? <span>{st.email}</span> : null}
                      {st.telefone ? <span>{st.telefone}</span> : null}
                    </div>
                    {st.observacoes ? (
                      <p className="text-[11px] text-muted-foreground">{st.observacoes}</p>
                    ) : null}
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      className="erp-btn-ghost erp-btn-sm"
                      title="Editar contato"
                      aria-label={`Editar stakeholder ${st.nome}`}
                      onClick={() => iniciarEdicaoStakeholder(st)}
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      className="erp-btn-ghost erp-btn-sm text-destructive"
                      title="Remover contato"
                      aria-label={`Remover stakeholder ${st.nome}`}
                      onClick={() => void removerStakeholder(st)}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </NexusCard>
      ) : null}

      {!isNova && oportunidade ? (
        <NexusCard>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-foreground">Propostas e Pedidos vinculados</h2>
              <p className="text-xs text-muted-foreground">
                {oportunidade.propostas_count ?? propostas.length} proposta(s) comercial(is) vinculada(s) a esta oportunidade
              </p>
            </div>
            <button
              type="button"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
              onClick={() => navigate(`/propostas/nova?oportunidade_id=${oportunidade.id}`)}
            >
              <FilePlus2 className="h-3.5 w-3.5" />
              <span>Nova proposta desta oportunidade</span>
            </button>
          </div>

          {propostas.length === 0 ? (
            <p className="mt-3 text-sm text-muted-foreground">
              Nenhuma proposta vinculada a esta oportunidade ainda.
            </p>
          ) : (
            <ul className="mt-3 space-y-2">
              {propostas.map((proposta) => (
                <li
                  key={proposta.id}
                  className="flex flex-col gap-2 rounded-md border border-border bg-muted/15 px-3 py-2.5 text-sm sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      to={`/propostas/${proposta.id}`}
                      className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
                    >
                      <span>{proposta.numero}</span>
                      <ExternalLink className="h-3.5 w-3.5" />
                    </Link>
                    <StatusBadge status={proposta.status || 'Pendente'} />
                    {proposta.data ? (
                      <span className="text-xs text-muted-foreground">
                        {new Date(`${proposta.data}T12:00:00`).toLocaleDateString('pt-BR')}
                      </span>
                    ) : null}
                    <span className="text-xs font-medium tabular-nums text-foreground">
                      R$ {Number(proposta.valor_total || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2 })}
                    </span>
                  </div>
                  {proposta.pedidos_gerados_resumo?.length ? (
                    <div className="flex flex-wrap items-center gap-2">
                      {proposta.pedidos_gerados_resumo.map((pedido) => (
                        <Link
                          key={pedido.id}
                          to={`/pedidos-venda?pedido=${pedido.id}`}
                          className="inline-flex items-center gap-1 rounded bg-background px-2 py-0.5 text-xs font-medium text-foreground ring-1 ring-border hover:text-primary"
                        >
                          <span>Pedido {pedido.numero}</span>
                          <ExternalLink className="h-3 w-3" />
                        </Link>
                      ))}
                    </div>
                  ) : null}
                </li>
              ))}
            </ul>
          )}

          {rastreabilidade ? (
            <div className="mt-4 border-t border-border pt-3">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Rastreabilidade da ponte
              </h3>
              <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs">
                {rastreabilidade.lead ? (
                  <>
                    <Link
                      to={`/crm/leads/${rastreabilidade.lead.id}`}
                      className="rounded-md border border-border bg-card px-2 py-1 font-medium hover:text-primary"
                    >
                      Interessado {rastreabilidade.lead.nome}
                      {rastreabilidade.lead.origem_label
                        ? ` (${rastreabilidade.lead.origem_label})`
                        : ''}
                    </Link>
                    <span aria-hidden="true">→</span>
                  </>
                ) : null}
                <span className="rounded-md border border-primary/40 bg-primary/5 px-2 py-1 font-medium">
                  Oportunidade
                </span>
                {rastreabilidade.propostas.map((proposta) => (
                  <span key={proposta.id} className="contents">
                    <span aria-hidden="true">→</span>
                    <Link
                      to={`/propostas/${proposta.id}`}
                      className="rounded-md border border-border bg-card px-2 py-1 font-medium hover:text-primary"
                    >
                      {proposta.numero}
                    </Link>
                    {proposta.pedidos.map((pedido) => (
                      <span key={pedido.id} className="contents">
                        <span aria-hidden="true">→</span>
                        <Link
                          to={`/pedidos-venda/${pedido.id}`}
                          className="rounded-md border border-border bg-card px-2 py-1 font-medium hover:text-primary"
                        >
                          Pedido {pedido.numero}
                        </Link>
                        {pedido.nfes.map((nfe) => (
                          <span key={nfe.id} className="contents">
                            <span aria-hidden="true">→</span>
                            <span className="rounded-md border border-border bg-muted/40 px-2 py-1 font-medium">
                              NF-e {nfe.numero}
                              {nfe.status ? ` (${nfe.status})` : ''}
                            </span>
                          </span>
                        ))}
                      </span>
                    ))}
                  </span>
                ))}
              </div>
              {rastreabilidade.conversoes.length > 0 ? (
                <p className="mt-2 text-xs text-muted-foreground">
                  {rastreabilidade.conversoes
                    .map(
                      (c) =>
                        `${c.tipo_label}${c.usuario_nome ? ` por ${c.usuario_nome}` : ''} em ${formatDateTime(c.criado_em)}`,
                    )
                    .join(' · ')}
                </p>
              ) : null}
            </div>
          ) : null}

          {pedidos.length > 0 ? (
            <div className="mt-4 border-t border-border pt-3">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Pedidos de venda derivados ({pedidos.length})
              </h3>
              <div className="mt-2 flex flex-wrap gap-2">
                {pedidos.map((pedido) => (
                  <Link
                    key={pedido.id}
                    to={`/pedidos-venda?pedido=${pedido.id}`}
                    className="inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-2.5 py-1 text-xs font-medium text-foreground hover:border-primary/50 hover:text-primary"
                  >
                    <span>{pedido.numero}</span>
                    <span className="text-muted-foreground">({pedido.proposta_numero})</span>
                    <ExternalLink className="h-3 w-3" />
                  </Link>
                ))}
              </div>
            </div>
          ) : null}
        </NexusCard>
      ) : null}

      {!isNova && oportunidade ? (
        <NexusCard>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-foreground">Atividades e Retorno</h2>
              <p className="text-xs text-muted-foreground">
                {atividades.filter((a) => a.status === 'PENDENTE').length} pendente(s) de {atividades.length} atividade(s) vinculada(s)
              </p>
            </div>
            <button
              type="button"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
              onClick={() => {
                const params = new URLSearchParams({ oportunidade_id: String(oportunidade.id) });
                if (oportunidade.lead_id) params.set('lead_id', String(oportunidade.lead_id));
                navigate(`/crm/atividades/nova?${params.toString()}`);
              }}
            >
              <CalendarPlus className="h-3.5 w-3.5" />
              <span>Agendar atividade</span>
            </button>
          </div>
          {atividades.length === 0 ? (
            <p className="mt-3 text-sm text-muted-foreground">
              Nenhuma atividade registrada para esta oportunidade.
            </p>
          ) : (
            <ul className="mt-3 space-y-2">
              {atividades.map((atv) => {
                const alerta = classificarAtividadePendente(atv);
                return (
                  <li
                    key={atv.id}
                    className="flex flex-col gap-2 rounded-md border border-border bg-muted/15 px-3 py-2 text-xs sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        to={`/crm/atividades/${atv.id}`}
                        className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
                      >
                        <span>{atv.titulo}</span>
                        <ExternalLink className="h-3 w-3" />
                      </Link>
                      <StatusBadge status={atv.status || 'PENDENTE'} />
                      {alerta === 'VENCIDA' ? (
                        <span className="rounded bg-destructive/15 px-1.5 py-0.5 text-[10px] font-semibold text-destructive">
                          Vencida
                        </span>
                      ) : alerta === 'HOJE' ? (
                        <span className="rounded bg-warning-soft px-1.5 py-0.5 text-[10px] font-semibold text-warning-soft-foreground ">
                          Hoje
                        </span>
                      ) : null}
                    </div>
                    {atv.status === 'PENDENTE' ? (
                      <button
                        type="button"
                        className="erp-btn-ghost erp-btn-sm inline-flex items-center gap-1 text-primary"
                        onClick={() => void concluirAtividade(atv)}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        <span>Concluir</span>
                      </button>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          )}
        </NexusCard>
      ) : null}

      {!isNova && oportunidade ? (
        <NexusCard>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-foreground">Linha do Tempo / Feed da Oportunidade</h2>
              <p className="text-xs text-muted-foreground">
                Histórico unificado de etapas, propostas, conversões, atividades e notas rápidas.
              </p>
            </div>
            <button
              type="button"
              className="erp-btn-outline erp-btn-sm"
              onClick={() => loadHistorico(oportunidade.id, historicoTipo, historicoBusca)}
              disabled={historicoLoading}
            >
              Atualizar feed
            </button>
          </div>

          <div className="mb-4 rounded-lg border border-border bg-muted/15 p-3">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-foreground">
              <MessageSquarePlus className="h-3.5 w-3.5 text-primary" />
              <span>Nota rápida</span>
            </div>
            <div className="space-y-2">
              <input
                className="erp-input h-8 w-full text-xs"
                placeholder="Título opcional (ex.: Retorno comprador)"
                aria-label="Título da nota"
                value={notaTitulo}
                onChange={(event) => setNotaTitulo(event.target.value)}
              />
              <textarea
                className="erp-input min-h-16 w-full text-sm"
                placeholder="Registre uma observação comercial, alinhamento técnico ou próximo passo..."
                aria-label="Conteúdo da nota"
                value={notaDescricao}
                onChange={(event) => setNotaDescricao(event.target.value)}
              />
              <div className="flex flex-wrap items-center justify-between gap-2">
                {notaErro ? <span role="alert" className="text-xs text-destructive">{notaErro}</span> : <span />}
                <button
                  type="button"
                  className="erp-btn-primary erp-btn-sm inline-flex items-center gap-1.5"
                  onClick={() => void adicionarNota()}
                  disabled={salvandoNota}
                >
                  <MessageSquarePlus className="h-3.5 w-3.5" />
                  <span>{salvandoNota ? 'Salvando nota...' : 'Adicionar nota'}</span>
                </button>
              </div>
            </div>
          </div>

          <div className="mb-4 flex flex-col gap-2 sm:flex-row">
            <select
              className="erp-select h-8 text-xs sm:w-48"
              aria-label="Filtrar eventos por tipo"
              value={historicoTipo}
              onChange={(event) => {
                const novoTipo = event.target.value;
                setHistoricoTipo(novoTipo);
                loadHistorico(oportunidade.id, novoTipo, historicoBusca);
              }}
            >
              {HISTORICO_TIPO_OPTIONS.map(([value, label]) => (
                <option key={value || 'ALL'} value={value}>
                  {label}
                </option>
              ))}
            </select>
            <input
              className="erp-input h-8 flex-1 text-xs"
              placeholder="Buscar no histórico da oportunidade..."
              aria-label="Buscar no histórico"
              value={historicoBusca}
              onChange={(event) => {
                const novaBusca = event.target.value;
                setHistoricoBusca(novaBusca);
                loadHistorico(oportunidade.id, historicoTipo, novaBusca);
              }}
            />
          </div>

          {historicoLoading ? (
            <p className="py-4 text-center text-xs text-muted-foreground">Carregando linha do tempo...</p>
          ) : historico.length === 0 ? (
            <div className="flex flex-col items-center gap-1.5 py-6 text-center text-xs text-muted-foreground">
              <Clock3 className="h-6 w-6 opacity-50" />
              <p>Nenhum evento registrado na linha do tempo desta oportunidade.</p>
            </div>
          ) : (
            <ol className="relative space-y-4 border-l border-border pl-5">
              {historico.map((item) => {
                const dados = item.dados || {};
                const propId = positiveInt(dados.proposta_id);
                const pedidoId = positiveInt(dados.pedido_venda_id);
                const atvId = positiveInt(dados.atividade_id);
                return (
                  <li key={item.id} className="relative">
                    <span className="absolute -left-[1.58rem] top-1 h-3 w-3 rounded-full border-2 border-background bg-primary" />
                    <div className="flex flex-col gap-1 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-medium text-foreground">
                          {item.titulo || item.tipo_label}
                        </span>
                        <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
                          {item.tipo_label || item.tipo.replace(/_/g, ' ')}
                        </span>
                      </div>
                      <time className="shrink-0 text-xs text-muted-foreground">{formatDateTime(item.criado_em)}</time>
                    </div>
                    {item.descricao ? (
                      <p className="mt-1 whitespace-pre-wrap text-xs text-muted-foreground">{item.descricao}</p>
                    ) : null}
                    {(propId || pedidoId || atvId) ? (
                      <div className="mt-1.5 flex flex-wrap gap-2 text-xs">
                        {propId ? (
                          <Link
                            to={`/propostas/${propId}`}
                            className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                          >
                            <span>Proposta {String(dados.proposta_numero || `#${propId}`)}</span>
                            <ExternalLink className="h-3 w-3" />
                          </Link>
                        ) : null}
                        {pedidoId ? (
                          <Link
                            to={`/pedidos-venda?pedido=${pedidoId}`}
                            className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                          >
                            <span>Pedido {String(dados.pedido_venda_numero || `#${pedidoId}`)}</span>
                            <ExternalLink className="h-3 w-3" />
                          </Link>
                        ) : null}
                        {atvId ? (
                          <Link
                            to={`/crm/atividades/${atvId}`}
                            className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                          >
                            <span>Atividade #{atvId}</span>
                            <ExternalLink className="h-3 w-3" />
                          </Link>
                        ) : null}
                      </div>
                    ) : null}
                    {item.usuario_nome ? (
                      <p className="mt-1 text-[11px] text-muted-foreground">Por {item.usuario_nome}</p>
                    ) : null}
                  </li>
                );
              })}
            </ol>
          )}
        </NexusCard>
      ) : null}
    </div>
  );
};

export default CRMOportunidadeDetalhe;
