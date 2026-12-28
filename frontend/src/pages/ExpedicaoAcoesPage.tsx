import { useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { ConfirmationPage } from '@/components/pattern/ConfirmationPage';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { FormField } from '@/components/nexus/FormField';
import { SelectInput, TextareaInput } from '@/components/nexus/inputs';
import { ConfirmacaoRegistroPage } from '@/pages/confirmacao/ConfirmacaoRegistroPage';
import { expedicaoService } from '@/services/api/expedicao';
import { apiErrorMessage } from '@/services/api/config';
import {
  fmtDateTimeBr,
  isStatusTerminalExpedicao,
  LABEL_STATUS_EXPEDICAO,
  LABEL_TIPO_OPERACAO,
  transicoesPermitidasExpedicao,
} from '@/lib/expedicaoUi';
import type { ExpedicaoItem, StatusExpedicao } from '@/types/expedicao';

function useVoltarExpedicao(id: number) {
  const location = useLocation();
  const voltarState = (location.state as { voltar?: unknown } | null)?.voltar;
  return typeof voltarState === 'string' && voltarState.startsWith('/')
    ? voltarState
    : `/expedicao/${id}`;
}

function useExpedicao(id: number) {
  const [item, setItem] = useState<ExpedicaoItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let active = true;
    if (!Number.isFinite(id) || id <= 0) {
      setError('Expedição inválida.');
      setLoading(false);
      return;
    }
    expedicaoService
      .getById(id)
      .then((data) => { if (active) setItem(data); })
      .catch((err) => {
        if (active) setError(apiErrorMessage(err, { fallback: 'Não foi possível carregar a expedição.' }));
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [id]);
  return { item, loading, error };
}

function descricaoExpedicao(item: ExpedicaoItem) {
  return `${LABEL_TIPO_OPERACAO[item.tipo_operacao]} · ${LABEL_STATUS_EXPEDICAO[item.status]}${item.cliente_nome ? ` · ${item.cliente_nome}` : ''}`;
}

export function ExpedicaoExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir expedição"
      confirmLabel="Excluir expedição"
      consequences={[
        'Somente rascunhos podem ser excluídos; os demais status não permitem exclusão.',
        'A exclusão remove o registro da expedição e não pode ser desfeita.',
      ]}
      backPath="/expedicao"
      successMessage="Expedição excluída."
      loadErrorFallback="Não foi possível carregar a expedição."
      confirmErrorFallback="Não foi possível excluir a expedição."
      load={async (id) => {
        const item = await expedicaoService.getById(id);
        return { titulo: `Expedição ${item.codigo}`, descricao: descricaoExpedicao(item) };
      }}
      onConfirm={async (id) => { await expedicaoService.delete(id); }}
    />
  );
}

export function ExpedicaoCancelarPage() {
  const { id } = useParams();
  const registroId = Number(id);
  const navigate = useNavigate();
  const voltar = useVoltarExpedicao(registroId);
  const { item, loading, error } = useExpedicao(registroId);
  const [motivo, setMotivo] = useState('');
  const [saving, setSaving] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);

  if (loading) return <LoadingState variant="page" message="Carregando expedição…" />;
  if (error || !item) {
    return <ErrorState title="Expedição não carregada" message={error ?? 'Expedição não encontrada.'} onRetry={() => navigate(voltar)} />;
  }

  return (
    <ConfirmationPage
      title="Cancelar expedição"
      description="Confira o registro antes de cancelar."
      recordTitle={`Expedição ${item.codigo}`}
      recordDescription={descricaoExpedicao(item)}
      consequences={[
        'O cancelamento é operacional e não reverte estoque, financeiro ou documentos fiscais.',
        'O registro permanece no sistema com status Cancelado para consulta.',
      ]}
      details={
        <FormField label="Motivo do cancelamento (opcional)" htmlFor="expedicao-cancelar-motivo">
          <TextareaInput
            id="expedicao-cancelar-motivo"
            value={motivo}
            onChange={(e) => setMotivo(e.target.value)}
            placeholder="Informe o motivo, se houver."
          />
        </FormField>
      }
      confirmLabel="Cancelar expedição"
      destructive
      loading={saving}
      error={confirmError}
      onCancel={() => navigate(voltar)}
      onConfirm={async () => {
        setSaving(true);
        setConfirmError(null);
        try {
          await expedicaoService.cancelar(item.id, motivo);
          toast.success('Expedição cancelada.');
          navigate(voltar);
        } catch (err) {
          setConfirmError(apiErrorMessage(err, { fallback: 'Não foi possível cancelar a expedição.' }));
        } finally {
          setSaving(false);
        }
      }}
    />
  );
}

export function ExpedicaoStatusPage() {
  const { id } = useParams();
  const registroId = Number(id);
  const navigate = useNavigate();
  const voltar = useVoltarExpedicao(registroId);
  const { item, loading, error } = useExpedicao(registroId);
  const [novoStatus, setNovoStatus] = useState<StatusExpedicao | ''>('');
  const [ocorrencia, setOcorrencia] = useState('');
  const [saving, setSaving] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);

  const opcoes = useMemo(
    () => (item ? transicoesPermitidasExpedicao(item.status, item.transicoes_permitidas) : []),
    [item],
  );

  useEffect(() => {
    if (item && opcoes.length > 0) {
      setNovoStatus((prev) => (prev && opcoes.includes(prev) ? prev : opcoes[0]));
      setOcorrencia(item.ocorrencia_descricao || '');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [item]);

  if (loading) return <LoadingState variant="page" message="Carregando expedição…" />;
  if (error || !item) {
    return <ErrorState title="Expedição não carregada" message={error ?? 'Expedição não encontrada.'} onRetry={() => navigate(voltar)} />;
  }
  if (isStatusTerminalExpedicao(item.status) || opcoes.length === 0) {
    return (
      <ErrorState
        title="Status não pode ser alterado"
        message={`A expedição ${item.codigo} está em status terminal (${LABEL_STATUS_EXPEDICAO[item.status]}) e não aceita novas transições.`}
        onRetry={() => navigate(voltar)}
      />
    );
  }

  return (
    <ConfirmationPage
      title="Alterar status da expedição"
      description="Somente transições permitidas para o status atual são oferecidas."
      recordTitle={`Expedição ${item.codigo}`}
      recordDescription={descricaoExpedicao(item)}
      consequences={[
        'A alteração de status é operacional e não movimenta estoque, financeiro ou documentos fiscais.',
        ...(item.data_hora_entrega_real
          ? [`Entrega real registrada: ${fmtDateTimeBr(item.data_hora_entrega_real)}.`]
          : []),
      ]}
      details={
        <div className="space-y-4">
          <FormField label="Novo status" htmlFor="expedicao-novo-status" required>
            <SelectInput
              id="expedicao-novo-status"
              aria-label="Novo status da expedição"
              value={novoStatus}
              onChange={(e) => setNovoStatus(e.target.value as StatusExpedicao)}
            >
              {opcoes.map((s) => (
                <option key={s} value={s}>{LABEL_STATUS_EXPEDICAO[s]}</option>
              ))}
            </SelectInput>
          </FormField>
          {novoStatus === 'OCORRENCIA' ? (
            <FormField label="Descrição da ocorrência" htmlFor="expedicao-ocorrencia">
              <TextareaInput
                id="expedicao-ocorrencia"
                value={ocorrencia}
                onChange={(e) => setOcorrencia(e.target.value)}
              />
            </FormField>
          ) : null}
        </div>
      }
      confirmLabel="Alterar status"
      loading={saving}
      error={confirmError}
      onCancel={() => navigate(voltar)}
      onConfirm={async () => {
        if (!novoStatus) return;
        setSaving(true);
        setConfirmError(null);
        try {
          await expedicaoService.alterarStatus(item.id, {
            status: novoStatus,
            ocorrencia_descricao: novoStatus === 'OCORRENCIA' ? ocorrencia : undefined,
          });
          toast.success('Status da expedição atualizado.');
          navigate(voltar);
        } catch (err) {
          setConfirmError(apiErrorMessage(err, { fallback: 'Não foi possível alterar o status.' }));
        } finally {
          setSaving(false);
        }
      }}
    />
  );
}
