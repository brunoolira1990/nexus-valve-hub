import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, CalendarPlus, CheckCircle2, Clock3, ExternalLink, FilePlus2, KanbanSquare, RotateCcw, Save, Trash2, XCircle } from 'lucide-react';
import { toast } from 'sonner';
import { PageHeader } from '@/components/PageHeader';
import { NexusCard } from '@/components/nexus/NexusCard';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { ErrorState } from '@/components/list/ListStates';
import { apiErrorMessage } from '@/services/api/config';
import {
  crmService,
  type CrmAtividade,
  type CrmHistoricoLead,
  type CrmLead,
  type CrmLeadPayload,
} from '@/services/api/crm';
import { classificarAtividadePendente } from '@/lib/crmPipeline';
import { clientesService } from '@/services/api/clientes';
import { colaboradoresService } from '@/services/api/colaboradores';
import type { Cliente, Colaborador } from '@/types';

type LeadForm = {
  nome: string;
  cnpj: string;
  nome_contato: string;
  email: string;
  telefone: string;
  cidade: string;
  uf: string;
  produto_interesse: string;
  origem: string;
  status: string;
  responsavel_id: string;
  cliente_id: string;
  observacoes: string;
};

const emptyForm: LeadForm = {
  nome: '',
  cnpj: '',
  nome_contato: '',
  email: '',
  telefone: '',
  cidade: '',
  uf: '',
  produto_interesse: '',
  origem: 'OUTRA',
  status: 'NOVO',
  responsavel_id: '',
  cliente_id: '',
  observacoes: '',
};

function leadToForm(lead: CrmLead): LeadForm {
  return {
    nome: lead.nome || '',
    cnpj: lead.cnpj || '',
    nome_contato: lead.nome_contato || '',
    email: lead.email || '',
    telefone: lead.telefone || '',
    cidade: lead.cidade || '',
    uf: lead.uf || '',
    produto_interesse: lead.produto_interesse || '',
    origem: lead.origem || 'OUTRA',
    status: lead.status || 'NOVO',
    responsavel_id: lead.responsavel_id ? String(lead.responsavel_id) : '',
    cliente_id: lead.cliente_id ? String(lead.cliente_id) : '',
    observacoes: lead.observacoes || '',
  };
}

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

const CRMLeadDetalhe = () => {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const isNovo = id === undefined || id === 'novo';
  const idValido = !isNovo && /^[1-9]\d*$/.test(id) && Number.isSafeInteger(Number(id));

  const [lead, setLead] = useState<CrmLead | null>(null);
  const [form, setForm] = useState<LeadForm>(emptyForm);
  const [loading, setLoading] = useState(!isNovo && idValido);
  const [loadError, setLoadError] = useState<string | null>(
    !isNovo && !idValido ? 'Identificador de interessado inválido.' : null,
  );
  const [attempt, setAttempt] = useState(0);
  const [saving, setSaving] = useState(false);
  const [convertendo, setConvertendo] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [clientes, setClientes] = useState<Cliente[]>([]);
  const [colaboradores, setColaboradores] = useState<Colaborador[]>([]);

  const [historico, setHistorico] = useState<CrmHistoricoLead[]>([]);
  const [historicoLoading, setHistoricoLoading] = useState(false);
  const [historicoError, setHistoricoError] = useState<string | null>(null);
  const [atividades, setAtividades] = useState<CrmAtividade[]>([]);

  const loadAtividadesLead = useCallback((leadId: number) => {
    const listFn = crmService.atividades?.listPaginated;
    if (typeof listFn !== 'function') return;
    listFn({ lead_id: leadId, limit: 20 })
      .then((res) => setAtividades(res.results || []))
      .catch(() => setAtividades([]));
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      clientesService.getAll({ limit: 100 }).catch(() => []),
      colaboradoresService.getAll({ ativo: true, limit: 100 }).catch(() => []),
    ]).then(([loadedClientes, loadedColaboradores]) => {
      if (!active) return;
      setClientes(loadedClientes);
      setColaboradores(loadedColaboradores);
    });
    return () => {
      active = false;
    };
  }, []);

  const loadHistorico = useCallback((leadId: number) => {
    setHistoricoLoading(true);
    setHistoricoError(null);
    return crmService.historicoLeads
      .listPaginated({ lead_id: leadId, limit: 100 })
      .then((response) => {
        setHistorico(response.results || []);
      })
      .catch((err) => {
        setHistoricoError(apiErrorMessage(err));
      })
      .finally(() => {
        setHistoricoLoading(false);
      });
  }, []);

  useEffect(() => {
    if (isNovo) {
      setLead(null);
      setForm({ ...emptyForm });
      setHistorico([]);
      setHistoricoError(null);
      setLoadError(null);
      setFormError(null);
      setLoading(false);
      return;
    }
    if (!idValido) {
      setLead(null);
      setLoadError('Identificador de interessado inválido.');
      setLoading(false);
      return;
    }
    let active = true;
    const leadId = Number(id);
    setLoading(true);
    setLoadError(null);
    crmService.leads.getById(leadId).then(
      (loaded) => {
        if (!active) return;
        setLead(loaded);
        setForm(leadToForm(loaded));
        setFormError(null);
        setLoading(false);
        void loadHistorico(leadId);
        loadAtividadesLead(leadId);
      },
      () => {
        if (!active) return;
        setLoadError('Não foi possível carregar o interessado.');
        setLoading(false);
      },
    );
    return () => {
      active = false;
    };
  }, [id, isNovo, idValido, attempt, loadHistorico, loadAtividadesLead]);

  const concluirAtividadeLead = async (atividade: CrmAtividade) => {
    if (!lead || typeof crmService.atividades?.update !== 'function') return;
    try {
      await crmService.atividades.update(atividade.id, { status: 'CONCLUIDA' });
      toast.success(`Atividade "${atividade.titulo}" concluída.`);
      loadAtividadesLead(lead.id);
      void loadHistorico(lead.id);
    } catch (err) {
      setFormError(apiErrorMessage(err));
    }
  };

  const field = (key: keyof LeadForm, value: string) =>
    setForm((previous) => ({ ...previous, [key]: value }));

  const save = async () => {
    if (!form.nome.trim()) {
      setFormError('Informe o nome do interessado.');
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      const payload: CrmLeadPayload = {
        nome: form.nome.trim(),
        cnpj: form.cnpj.trim(),
        nome_contato: form.nome_contato.trim(),
        email: form.email.trim(),
        telefone: form.telefone.trim(),
        cidade: form.cidade.trim(),
        uf: form.uf.trim().toUpperCase(),
        produto_interesse: form.produto_interesse.trim(),
        origem: form.origem,
        status: form.status,
        responsavel_id: form.responsavel_id ? Number(form.responsavel_id) : null,
        cliente_id: form.cliente_id ? Number(form.cliente_id) : null,
        observacoes: form.observacoes.trim(),
      };
      if (isNovo) {
        const criado = await crmService.leads.create(payload);
        toast.success('Interessado criado com sucesso.');
        navigate(`/crm/leads/${criado.id}`, { replace: true });
      } else if (lead) {
        const atualizado = await crmService.leads.update(lead.id, payload);
        setLead(atualizado);
        setForm(leadToForm(atualizado));
        toast.success('Interessado salvo com sucesso.');
        void loadHistorico(atualizado.id);
      }
    } catch (err) {
      setFormError(apiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const atualizarStatusLead = async (novoStatus: string, mensagemSucesso: string) => {
    if (!lead) return;
    setSaving(true);
    setFormError(null);
    try {
      const payload: CrmLeadPayload = {
        status: novoStatus,
        cliente_id: form.cliente_id ? Number(form.cliente_id) : null,
        responsavel_id: form.responsavel_id ? Number(form.responsavel_id) : null,
      };
      const atualizado = await crmService.leads.update(lead.id, payload);
      setLead(atualizado);
      setForm(leadToForm(atualizado));
      toast.success(mensagemSucesso);
      void loadHistorico(atualizado.id);
    } catch (err) {
      setFormError(apiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const abrirConversaoOportunidade = async () => {
    if (!lead) return;
    const clienteSelecionado = form.cliente_id ? Number(form.cliente_id) : null;
    const responsavelSelecionado = form.responsavel_id ? Number(form.responsavel_id) : null;
    if (clienteSelecionado !== lead.cliente_id || responsavelSelecionado !== lead.responsavel_id) {
      setSaving(true);
      setFormError(null);
      try {
        const atualizado = await crmService.leads.update(lead.id, {
          cliente_id: clienteSelecionado,
          responsavel_id: responsavelSelecionado,
        });
        setLead(atualizado);
        setForm(leadToForm(atualizado));
      } catch (err) {
        setFormError(apiErrorMessage(err));
        setSaving(false);
        return;
      } finally {
        setSaving(false);
      }
    }
    const params = new URLSearchParams({ lead_id: String(lead.id) });
    if (clienteSelecionado) params.set('cliente_id', String(clienteSelecionado));
    if (responsavelSelecionado) params.set('responsavel_id', String(responsavelSelecionado));
    navigate(`/crm/oportunidades/nova?${params.toString()}`);
  };

  const converterOportunidade = async () => {
    if (!lead || convertendo) return;
    setConvertendo(true);
    try {
      const resultado = await crmService.leads.converterOportunidade(lead.id);
      toast.success(
        resultado.criada
          ? 'Interessado convertido em oportunidade.'
          : 'Este interessado já tem uma oportunidade aberta.',
      );
      navigate(`/crm/oportunidades/${resultado.oportunidade_id}`);
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setConvertendo(false);
    }
  };

  const gerarPropostaDireto = async () => {
    if (!lead || convertendo) return;
    setConvertendo(true);
    try {
      const resultado = await crmService.leads.gerarProposta(lead.id);
      toast.success(`Proposta ${resultado.proposta_numero} gerada a partir do interessado.`);
      navigate(`/propostas/${resultado.proposta_id}`);
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setConvertendo(false);
    }
  };

  const remove = () => {
    if (!lead) return;
    navigate(`/crm/leads/${lead.id}/excluir`, { state: { voltar: `/crm/leads/${lead.id}` } });
  };

  if (loading) {
    return <p role="status" className="p-4 text-sm text-muted-foreground">Carregando interessado...</p>;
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
          <Link to="/crm/leads" className="erp-btn-outline">
            Voltar para interessados
          </Link>
        </div>
      </div>
    );
  }

  const temAtribuicaoSite = Boolean(
    lead?.pagina_origem || lead?.utm_source || lead?.utm_medium || lead?.utm_campaign,
  );

  return (
    <div className="space-y-4">
      <PageHeader
        title={isNovo ? 'Novo interessado' : lead?.nome || 'Interessado'}
        description={
          isNovo
            ? 'Cadastre um novo interessado comercial no relacionamento com clientes.'
            : 'Gerencie dados de qualificação, vínculos comerciais e histórico do interessado.'
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link to="/crm/leads" className="erp-btn-outline inline-flex items-center gap-1.5">
              <ArrowLeft className="h-4 w-4" />
              <span>Voltar</span>
            </Link>
            {!isNovo && lead ? (
              <button
                type="button"
                className="erp-btn-outline inline-flex items-center gap-1.5 text-primary"
                onClick={() => navigate(`/crm/oportunidades/nova?lead_id=${lead.id}`)}
              >
                <KanbanSquare className="h-4 w-4" />
                <span>Nova oportunidade</span>
              </button>
            ) : null}
            {!isNovo && lead ? (
              <button
                type="button"
                className="erp-btn-outline inline-flex items-center gap-1.5"
                onClick={() => void converterOportunidade()}
                disabled={convertendo}
                title="Cria a oportunidade herdando cliente, responsável e origem do interessado"
              >
                <KanbanSquare className="h-4 w-4" />
                <span>{convertendo ? 'Convertendo...' : 'Converter direto'}</span>
              </button>
            ) : null}
            {!isNovo && lead ? (
              <button
                type="button"
                className="erp-btn-primary inline-flex items-center gap-1.5"
                onClick={() => void gerarPropostaDireto()}
                disabled={convertendo}
                title="Interessado → oportunidade → proposta numa ação só"
              >
                <FilePlus2 className="h-4 w-4" />
                <span>Gerar proposta</span>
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
            {!isNovo && lead ? (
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

      {!isNovo && lead ? (
        <div className="grid grid-cols-2 gap-3 rounded-lg border border-border bg-muted/15 px-4 py-2.5 text-sm lg:grid-cols-4">
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Status</span>
            <div className="mt-0.5">
              <StatusBadge status={lead.status || 'NOVO'} />
            </div>
          </div>
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Origem</span>
            <span className="font-medium text-foreground">{lead.origem || '—'}</span>
          </div>
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Responsável</span>
            <span className="font-medium text-foreground">{lead.responsavel_nome || 'Não atribuído'}</span>
          </div>
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Cliente vinculado</span>
            {lead.cliente_id ? (
              <Link
                to={`/crm/contas/${lead.cliente_id}`}
                className="font-medium text-primary hover:underline"
              >
                {lead.cliente_nome || `Conta #${lead.cliente_id}`}
              </Link>
            ) : (
              <span className="font-medium text-foreground">Não vinculado</span>
            )}
          </div>
        </div>
      ) : null}

      {!isNovo && lead ? (
        <NexusCard>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-sm font-semibold text-foreground">Qualificação e conversão do Interessado</h2>
              <p className="text-xs text-muted-foreground">
                Avance o status do interessado, vincule um cliente cadastrado (opcional) e abra a oportunidade no funil de vendas.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {lead.status === 'NOVO' ? (
                <button
                  type="button"
                  className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
                  onClick={() => void atualizarStatusLead('QUALIFICANDO', 'Qualificação iniciada.')}
                  disabled={saving}
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  <span>Iniciar qualificação</span>
                </button>
              ) : null}
              {(lead.status === 'NOVO' || lead.status === 'QUALIFICANDO') ? (
                <>
                  <button
                    type="button"
                    className="erp-btn-primary erp-btn-sm inline-flex items-center gap-1.5"
                    onClick={() => void abrirConversaoOportunidade()}
                    disabled={saving}
                  >
                    <KanbanSquare className="h-3.5 w-3.5" />
                    <span>Converter em oportunidade</span>
                  </button>
                  <button
                    type="button"
                    className="erp-btn-ghost erp-btn-sm text-destructive inline-flex items-center gap-1.5"
                    onClick={() => void atualizarStatusLead('DESCARTADO', 'Interessado marcado como descartado.')}
                    disabled={saving}
                  >
                    <XCircle className="h-3.5 w-3.5" />
                    <span>Descartar interessado</span>
                  </button>
                </>
              ) : null}
              {lead.status === 'DESCARTADO' ? (
                <button
                  type="button"
                  className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
                  onClick={() => void atualizarStatusLead('QUALIFICANDO', 'Interessado reaberto para qualificação.')}
                  disabled={saving}
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>Reabrir qualificação</span>
                </button>
              ) : null}
              {lead.status === 'CONVERTIDO' ? (
                <button
                  type="button"
                  className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5 text-primary"
                  onClick={() => void abrirConversaoOportunidade()}
                  disabled={saving}
                >
                  <KanbanSquare className="h-3.5 w-3.5" />
                  <span>Abrir nova oportunidade</span>
                </button>
              ) : null}
            </div>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
            {(['NOVO', 'QUALIFICANDO', 'CONVERTIDO'] as const).map((etapaStatus, index) => {
              const ordem = { NOVO: 0, QUALIFICANDO: 1, CONVERTIDO: 2, DESCARTADO: -1 } as Record<string, number>;
              const atual = ordem[lead.status] ?? -1;
              const ativo = atual >= index;
              const labels: Record<string, string> = {
                NOVO: '1. Novo',
                QUALIFICANDO: '2. Em qualificação',
                CONVERTIDO: '3. Convertido',
              };
              return (
                <span
                  key={etapaStatus}
                  className={
                    ativo
                      ? 'rounded-full bg-primary/15 px-2.5 py-0.5 font-semibold text-primary'
                      : 'rounded-full bg-muted px-2.5 py-0.5 text-muted-foreground'
                  }
                >
                  {labels[etapaStatus]}
                </span>
              );
            })}
            {lead.status === 'DESCARTADO' ? (
              <span className="rounded-full bg-destructive/15 px-2.5 py-0.5 font-semibold text-destructive">
                Descartado
              </span>
            ) : null}
          </div>

          {(lead.oportunidades_resumo?.length ?? 0) > 0 ? (
            <div className="mt-4 border-t border-border pt-3">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Oportunidades vinculadas ({lead.oportunidades_count ?? lead.oportunidades_resumo?.length ?? 0})
              </h3>
              <ul className="mt-2 space-y-1.5">
                {(lead.oportunidades_resumo ?? []).map((opp) => (
                  <li
                    key={opp.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-muted/15 px-3 py-2 text-xs"
                  >
                    <Link
                      to={`/crm/oportunidades/${opp.id}`}
                      className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
                    >
                      <span>{opp.titulo}</span>
                      <ExternalLink className="h-3 w-3" />
                    </Link>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-muted-foreground">{opp.etapa}</span>
                      <StatusBadge status={opp.status || 'ABERTA'} />
                      <span className="tabular-nums font-medium text-foreground">
                        R$ {Number(opp.valor_estimado || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2 })}
                      </span>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </NexusCard>
      ) : null}

      <NexusCard>
        <h2 className="mb-4 text-sm font-semibold text-foreground">Dados do interessado</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <label className="sm:col-span-2 lg:col-span-2 text-sm font-medium">
            Nome da empresa *
            <input
              className="erp-input mt-1 w-full"
              value={form.nome}
              onChange={(event) => field('nome', event.target.value)}
            />
          </label>
          <label className="text-sm font-medium">
            CNPJ
            <input
              className="erp-input mt-1 w-full"
              value={form.cnpj}
              onChange={(event) => field('cnpj', event.target.value)}
              placeholder="CNPJ numérico ou alfanumérico"
            />
          </label>
          <label className="text-sm font-medium">
            Nome do contato
            <input
              className="erp-input mt-1 w-full"
              value={form.nome_contato}
              onChange={(event) => field('nome_contato', event.target.value)}
            />
          </label>
          <label className="text-sm font-medium">
            E-mail
            <input
              type="email"
              className="erp-input mt-1 w-full"
              value={form.email}
              onChange={(event) => field('email', event.target.value)}
            />
          </label>
          <label className="text-sm font-medium">
            Telefone
            <input
              className="erp-input mt-1 w-full"
              value={form.telefone}
              onChange={(event) => field('telefone', event.target.value)}
            />
          </label>
          <label className="text-sm font-medium">
            Cidade
            <input
              className="erp-input mt-1 w-full"
              value={form.cidade}
              onChange={(event) => field('cidade', event.target.value)}
            />
          </label>
          <label className="text-sm font-medium">
            UF
            <input
              maxLength={2}
              className="erp-input mt-1 w-full uppercase"
              value={form.uf}
              onChange={(event) => field('uf', event.target.value)}
            />
          </label>
          <label className="text-sm font-medium">
            Produto de interesse
            <input
              className="erp-input mt-1 w-full"
              value={form.produto_interesse}
              onChange={(event) => field('produto_interesse', event.target.value)}
            />
          </label>
          <label className="text-sm font-medium">
            Origem
            <select
              className="erp-select mt-1 w-full"
              value={form.origem}
              onChange={(event) => field('origem', event.target.value)}
            >
              <option value="INDICACAO">Indicação</option>
              <option value="SITE">Site</option>
              <option value="WHATSAPP">WhatsApp</option>
              <option value="TELEFONE">Telefone</option>
              <option value="EVENTO">Evento</option>
              <option value="OUTRA">Outra</option>
            </select>
          </label>
          <label className="text-sm font-medium">
            Status
            <select
              className="erp-select mt-1 w-full"
              value={form.status}
              onChange={(event) => field('status', event.target.value)}
            >
              <option value="NOVO">Novo</option>
              <option value="QUALIFICANDO">Em qualificação</option>
              <option value="CONVERTIDO">Convertido</option>
              <option value="DESCARTADO">Descartado</option>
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
          <label className="sm:col-span-2 lg:col-span-3 text-sm font-medium">
            Cliente cadastrado (opcional)
            <select
              className="erp-select mt-1 w-full"
              value={form.cliente_id}
              onChange={(event) => field('cliente_id', event.target.value)}
            >
              <option value="">Nenhum cliente vinculado</option>
              {clientes.map((cliente) => (
                <option key={cliente.id} value={cliente.id}>
                  {cliente.razao_social}
                </option>
              ))}
            </select>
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

        {temAtribuicaoSite && lead ? (
          <div className="mt-4 rounded-md border border-border bg-muted/20 p-3 text-xs text-muted-foreground">
            <span className="font-semibold text-foreground">Atribuição de origem:</span>{' '}
            {[
              lead.pagina_origem ? `Página: ${lead.pagina_origem}` : null,
              lead.utm_source ? `utm_source: ${lead.utm_source}` : null,
              lead.utm_medium ? `utm_medium: ${lead.utm_medium}` : null,
              lead.utm_campaign ? `utm_campaign: ${lead.utm_campaign}` : null,
            ]
              .filter(Boolean)
              .join(' · ')}
          </div>
        ) : null}

        {formError ? <p role="alert" className="mt-4 text-sm text-destructive">{formError}</p> : null}
      </NexusCard>

      {!isNovo && lead ? (
        <NexusCard>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-foreground">Atividades e Retorno do Interessado</h2>
              <p className="text-xs text-muted-foreground">
                {atividades.filter((a) => a.status === 'PENDENTE').length} pendente(s) de {atividades.length} atividade(s)
              </p>
            </div>
            <button
              type="button"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
              onClick={() => navigate(`/crm/atividades/nova?lead_id=${lead.id}`)}
            >
              <CalendarPlus className="h-3.5 w-3.5" />
              <span>Agendar atividade</span>
            </button>
          </div>
          {atividades.length === 0 ? (
            <p className="mt-3 text-sm text-muted-foreground">
              Nenhuma atividade vinculada a este interessado ainda.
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
                        onClick={() => void concluirAtividadeLead(atv)}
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

      {!isNovo && lead ? (
        <div id="historico">
        <NexusCard>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-foreground">Histórico do Interessado</h2>
              <p className="text-xs text-muted-foreground">
                Timeline de criação, alterações, atividades, propostas e conversões vinculadas.
              </p>
            </div>
            <button
              type="button"
              className="erp-btn-outline erp-btn-sm"
              onClick={() => void loadHistorico(lead.id)}
              disabled={historicoLoading}
            >
              Atualizar histórico
            </button>
          </div>

          {historicoLoading ? (
            <p className="py-6 text-center text-sm text-muted-foreground">Carregando histórico...</p>
          ) : null}
          {!historicoLoading && historicoError ? (
            <ErrorState onRetry={() => void loadHistorico(lead.id)} />
          ) : null}
          {!historicoLoading && !historicoError && historico.length === 0 ? (
            <div className="flex flex-col items-center gap-2 py-8 text-center text-sm text-muted-foreground">
              <Clock3 className="h-8 w-8 opacity-50" />
              <p>Nenhum evento registrado para este Interessado.</p>
            </div>
          ) : null}
          {!historicoLoading && !historicoError && historico.length > 0 ? (
            <ol className="relative space-y-5 border-l border-border pl-5">
              {historico.map((item) => {
                const dados = item.dados || {};
                const oppId = positiveInt(dados.oportunidade_id);
                const propId = positiveInt(dados.proposta_id);
                const pedidoId = positiveInt(dados.pedido_venda_id);
                return (
                  <li key={item.id} className="relative">
                    <span className="absolute -left-[1.58rem] top-1 h-3 w-3 rounded-full border-2 border-background bg-primary" />
                    <div className="flex flex-col gap-1 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
                      <div>
                        <p className="font-medium text-foreground">{item.titulo}</p>
                        <p className="text-xs text-muted-foreground">{item.evento.replace(/_/g, ' ')}</p>
                      </div>
                      <time className="shrink-0 text-xs text-muted-foreground">{formatDateTime(item.criado_em)}</time>
                    </div>
                    {item.descricao ? (
                      <p className="mt-2 whitespace-pre-wrap text-sm text-muted-foreground">{item.descricao}</p>
                    ) : null}
                    {(oppId || propId || pedidoId) ? (
                      <div className="mt-2 flex flex-wrap gap-2 text-xs">
                        {oppId ? (
                          <Link
                            to={`/crm/oportunidades/${oppId}`}
                            className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                          >
                            <span>Oportunidade #{oppId}</span>
                            <ExternalLink className="h-3 w-3" />
                          </Link>
                        ) : null}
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
                      </div>
                    ) : null}
                    {item.realizado_por_nome ? (
                      <p className="mt-1 text-xs text-muted-foreground">Por {item.realizado_por_nome}</p>
                    ) : null}
                  </li>
                );
              })}
            </ol>
          ) : null}
        </NexusCard>
        </div>
      ) : null}
    </div>
  );
};

export default CRMLeadDetalhe;
