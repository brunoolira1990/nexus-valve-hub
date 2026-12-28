import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, ExternalLink, Save, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { PageHeader } from '@/components/PageHeader';
import { NexusCard } from '@/components/nexus/NexusCard';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { apiErrorMessage } from '@/services/api/config';
import {
  crmService,
  type CrmAtividade,
  type CrmAtividadePayload,
  type CrmLead,
  type CrmOportunidade,
} from '@/services/api/crm';
import { colaboradoresService } from '@/services/api/colaboradores';
import type { Colaborador } from '@/types';

const ACTIVITY_TYPES = [
  ['LIGACAO', 'Ligação'],
  ['EMAIL', 'E-mail'],
  ['WHATSAPP', 'WhatsApp'],
  ['REUNIAO', 'Reunião'],
  ['VISITA', 'Visita'],
  ['TAREFA', 'Tarefa'],
  ['NOTA', 'Nota'],
  ['OUTRA', 'Outra'],
] as const;

type ActivityForm = {
  titulo: string;
  tipo: string;
  status: string;
  lead_id: string;
  oportunidade_id: string;
  proposta_id: string;
  responsavel_id: string;
  agendada_para: string;
  descricao: string;
};

const emptyForm: ActivityForm = {
  titulo: '',
  tipo: 'TAREFA',
  status: 'PENDENTE',
  lead_id: '',
  oportunidade_id: '',
  proposta_id: '',
  responsavel_id: '',
  agendada_para: '',
  descricao: '',
};

const toDateTimeInput = (value: string | null) => {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value.slice(0, 16);
  const offset = date.getTimezoneOffset();
  return new Date(date.getTime() - offset * 60 * 1000).toISOString().slice(0, 16);
};

const formatDateTime = (value: string | null) => {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat('pt-BR', {
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(date);
};

function activityToForm(atividade: CrmAtividade): ActivityForm {
  return {
    titulo: atividade.titulo || '',
    tipo: atividade.tipo || 'TAREFA',
    status: atividade.status || 'PENDENTE',
    lead_id: atividade.lead_id ? String(atividade.lead_id) : '',
    oportunidade_id: atividade.oportunidade_id ? String(atividade.oportunidade_id) : '',
    proposta_id: atividade.proposta_id ? String(atividade.proposta_id) : '',
    responsavel_id: atividade.responsavel_id ? String(atividade.responsavel_id) : '',
    agendada_para: toDateTimeInput(atividade.agendada_para),
    descricao: atividade.descricao || '',
  };
}

const CRMAtividadeDetalhe = () => {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const [searchParams] = useSearchParams();
  const rawLeadId = searchParams.get('lead_id');
  const rawOportunidadeId = searchParams.get('oportunidade_id');
  const rawPropostaId = searchParams.get('proposta_id');
  const leadIdInicial = rawLeadId && /^[1-9]\d*$/.test(rawLeadId) ? rawLeadId : '';
  const oportunidadeIdInicial = rawOportunidadeId && /^[1-9]\d*$/.test(rawOportunidadeId) ? rawOportunidadeId : '';
  const propostaIdInicial = rawPropostaId && /^[1-9]\d*$/.test(rawPropostaId) ? rawPropostaId : '';

  const isNova = id === undefined || id === 'nova';
  const idValido = !isNova && /^[1-9]\d*$/.test(id) && Number.isSafeInteger(Number(id));

  const [atividade, setAtividade] = useState<CrmAtividade | null>(null);
  const [form, setForm] = useState<ActivityForm>({
    ...emptyForm,
    lead_id: leadIdInicial,
    oportunidade_id: oportunidadeIdInicial,
    proposta_id: propostaIdInicial,
  });
  const [loading, setLoading] = useState(!isNova && idValido);
  const [loadError, setLoadError] = useState<string | null>(
    !isNova && !idValido ? 'Identificador de atividade inválido.' : null,
  );
  const [attempt, setAttempt] = useState(0);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [leads, setLeads] = useState<CrmLead[]>([]);
  const [oportunidades, setOportunidades] = useState<CrmOportunidade[]>([]);
  const [colaboradores, setColaboradores] = useState<Colaborador[]>([]);

  useEffect(() => {
    let active = true;
    Promise.all([
      crmService.leads.getAll({ limit: 200 }).catch(() => []),
      crmService.oportunidades.getAll({ limit: 200 }).catch(() => []),
      colaboradoresService.getAll({ ativo: true, limit: 100 }).catch(() => []),
    ]).then(([loadedLeads, loadedOportunidades, loadedColaboradores]) => {
      if (!active) return;
      setLeads(loadedLeads);
      setOportunidades(loadedOportunidades);
      setColaboradores(loadedColaboradores);
    });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (isNova) {
      setAtividade(null);
      setForm({
        ...emptyForm,
        lead_id: leadIdInicial,
        oportunidade_id: oportunidadeIdInicial,
        proposta_id: propostaIdInicial,
      });
      setLoadError(null);
      setFormError(null);
      setLoading(false);
      return;
    }
    if (!idValido) {
      setAtividade(null);
      setLoadError('Identificador de atividade inválido.');
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    setLoadError(null);
    crmService.atividades.getById(Number(id)).then(
      (loaded) => {
        if (!active) return;
        setAtividade(loaded);
        setForm(activityToForm(loaded));
        setFormError(null);
        setLoading(false);
      },
      () => {
        if (!active) return;
        setLoadError('Não foi possível carregar a atividade.');
        setLoading(false);
      },
    );
    return () => {
      active = false;
    };
  }, [id, isNova, idValido, attempt, leadIdInicial, oportunidadeIdInicial, propostaIdInicial]);

  const field = (key: keyof ActivityForm, value: string) =>
    setForm((previous) => ({ ...previous, [key]: value }));

  const save = async () => {
    if (!form.titulo.trim()) {
      setFormError('Informe o título da atividade.');
      return;
    }
    if (!form.lead_id && !form.oportunidade_id && !form.proposta_id) {
      setFormError('Vincule a atividade a um Interessado, a uma Oportunidade ou a uma Proposta.');
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      const payload: CrmAtividadePayload = {
        titulo: form.titulo.trim(),
        tipo: form.tipo,
        status: form.status,
        lead_id: form.lead_id ? Number(form.lead_id) : null,
        oportunidade_id: form.oportunidade_id ? Number(form.oportunidade_id) : null,
        proposta_id: form.proposta_id ? Number(form.proposta_id) : null,
        responsavel_id: form.responsavel_id ? Number(form.responsavel_id) : null,
        agendada_para: form.agendada_para || null,
        descricao: form.descricao.trim(),
      };
      if (isNova) {
        const criada = await crmService.atividades.create(payload);
        toast.success('Atividade criada com sucesso.');
        navigate(`/crm/atividades/${criada.id}`, { replace: true });
      } else if (atividade) {
        const atualizada = await crmService.atividades.update(atividade.id, payload);
        setAtividade(atualizada);
        setForm(activityToForm(atualizada));
        toast.success('Atividade salva com sucesso.');
      }
    } catch (err) {
      setFormError(apiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const concluir = async () => {
    if (!atividade) return;
    setSaving(true);
    setFormError(null);
    try {
      const atualizada = await crmService.atividades.update(atividade.id, { status: 'CONCLUIDA' });
      setAtividade(atualizada);
      setForm(activityToForm(atualizada));
      toast.success('Atividade marcada como concluída.');
    } catch (err) {
      setFormError(apiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const remove = () => {
    if (!atividade) return;
    navigate(`/crm/atividades/${atividade.id}/excluir`, {
      state: { voltar: `/crm/atividades/${atividade.id}` },
    });
  };

  if (loading) {
    return <p role="status" className="p-4 text-sm text-muted-foreground">Carregando atividade...</p>;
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
          <Link to="/crm/atividades" className="erp-btn-outline">
            Voltar para atividades
          </Link>
        </div>
      </div>
    );
  }

  const filteredOportunidades = form.lead_id
    ? oportunidades.filter((oportunidade) => !oportunidade.lead_id || String(oportunidade.lead_id) === form.lead_id)
    : oportunidades;

  return (
    <div className="space-y-4">
      <PageHeader
        title={isNova ? 'Nova atividade' : atividade?.titulo || 'Atividade'}
        description={
          isNova
            ? 'Agende e vincule uma nova atividade a um Interessado ou Oportunidade do relacionamento com clientes.'
            : 'Acompanhe detalhes, vínculos, agendamento e conclusão da atividade comercial.'
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link to="/crm/atividades" className="erp-btn-outline inline-flex items-center gap-1.5">
              <ArrowLeft className="h-4 w-4" />
              <span>Voltar</span>
            </Link>
            {!isNova && atividade && atividade.status === 'PENDENTE' ? (
              <button
                type="button"
                className="erp-btn-outline inline-flex items-center gap-1.5 text-primary"
                onClick={() => void concluir()}
                disabled={saving}
              >
                <CheckCircle2 className="h-4 w-4" />
                <span>Concluir atividade</span>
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
            {!isNova && atividade ? (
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

      {!isNova && atividade ? (
        <div className="grid grid-cols-2 gap-3 rounded-lg border border-border bg-muted/15 px-4 py-2.5 text-sm lg:grid-cols-5">
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Status</span>
            <div className="mt-0.5">
              <StatusBadge status={atividade.status || 'PENDENTE'} />
            </div>
          </div>
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Interessado</span>
            {atividade.lead_id ? (
              <Link
                to={`/crm/leads/${atividade.lead_id}`}
                className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
              >
                <span>{atividade.lead_nome || `Interessado #${atividade.lead_id}`}</span>
                <ExternalLink className="h-3.5 w-3.5" />
              </Link>
            ) : (
              <span className="text-muted-foreground">Sem Interessado</span>
            )}
          </div>
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Oportunidade</span>
            {atividade.oportunidade_id ? (
              <Link
                to={`/crm/oportunidades/${atividade.oportunidade_id}`}
                className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
              >
                <span>{atividade.oportunidade_titulo || `Oportunidade #${atividade.oportunidade_id}`}</span>
                <ExternalLink className="h-3.5 w-3.5" />
              </Link>
            ) : (
              <span className="text-muted-foreground">Sem oportunidade</span>
            )}
          </div>
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Proposta</span>
            {atividade.proposta_id ? (
              <Link
                to={`/propostas/${atividade.proposta_id}`}
                className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
              >
                <span>{atividade.proposta_numero || `Proposta #${atividade.proposta_id}`}</span>
                <ExternalLink className="h-3.5 w-3.5" />
              </Link>
            ) : (
              <span className="text-muted-foreground">Sem proposta</span>
            )}
          </div>
          <div>
            <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">
              {atividade.concluida_em ? 'Concluída em' : 'Agendada para'}
            </span>
            <span className="font-medium text-foreground">
              {atividade.concluida_em
                ? formatDateTime(atividade.concluida_em)
                : formatDateTime(atividade.agendada_para)}
            </span>
          </div>
        </div>
      ) : null}

      <NexusCard>
        <h2 className="mb-4 text-sm font-semibold text-foreground">Dados da atividade</h2>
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
            Tipo
            <select
              className="erp-select mt-1 w-full"
              value={form.tipo}
              onChange={(event) => field('tipo', event.target.value)}
            >
              {ACTIVITY_TYPES.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm font-medium">
            Status
            <select
              className="erp-select mt-1 w-full"
              value={form.status}
              onChange={(event) => field('status', event.target.value)}
            >
              <option value="PENDENTE">Pendente</option>
              <option value="CONCLUIDA">Concluída</option>
              <option value="CANCELADA">Cancelada</option>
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
            Interessado
            <select
              className="erp-select mt-1 w-full"
              value={form.lead_id}
              onChange={(event) => field('lead_id', event.target.value)}
            >
              <option value="">Selecionar Interessado</option>
              {leads.map((lead) => (
                <option key={lead.id} value={lead.id}>
                  {lead.nome}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm font-medium">
            Oportunidade
            <select
              className="erp-select mt-1 w-full"
              value={form.oportunidade_id}
              onChange={(event) => field('oportunidade_id', event.target.value)}
            >
              <option value="">Selecionar oportunidade</option>
              {filteredOportunidades.map((oportunidade) => (
                <option key={oportunidade.id} value={oportunidade.id}>
                  {oportunidade.titulo}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm font-medium">
            Proposta (ID)
            <input
              className="erp-input mt-1 w-full"
              inputMode="numeric"
              placeholder="ID da proposta (retorno comercial)"
              value={form.proposta_id}
              onChange={(event) =>
                field('proposta_id', event.target.value.replace(/[^0-9]/g, ''))
              }
            />
            {atividade?.proposta_numero ? (
              <span className="mt-1 block text-xs text-muted-foreground">
                {atividade.proposta_numero}
                {atividade.proposta_cliente_nome
                  ? ` · ${atividade.proposta_cliente_nome}`
                  : ''}
              </span>
            ) : null}
          </label>
          <label className="text-sm font-medium">
            Agendada para
            <input
              type="datetime-local"
              className="erp-input mt-1 w-full"
              value={form.agendada_para}
              onChange={(event) => field('agendada_para', event.target.value)}
            />
          </label>
          <label className="sm:col-span-2 lg:col-span-3 text-sm font-medium">
            Descrição
            <textarea
              className="erp-input mt-1 min-h-24 w-full"
              value={form.descricao}
              onChange={(event) => field('descricao', event.target.value)}
            />
          </label>
        </div>
        {formError ? <p role="alert" className="mt-4 text-sm text-destructive">{formError}</p> : null}
      </NexusCard>
    </div>
  );
};

export default CRMAtividadeDetalhe;
