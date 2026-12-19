import { useEffect, useState } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { ConfirmationPage } from '@/components/pattern/ConfirmationPage';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { certificadosQualidadeService } from '@/services/api/qualidade';
import { apiErrorMessage } from '@/services/api/config';
import type { CertificadoQualidade } from '@/types';

/** Reemissão de CQ em página dedicada (Lote 3), sem enfraquecer validações da API. */
export default function CertificadoQualidadeReemitirPage() {
  const { id } = useParams();
  const registroId = Number(id);
  const navigate = useNavigate();
  const location = useLocation();
  const voltarState = (location.state as { voltar?: unknown } | null)?.voltar;
  const voltar =
    typeof voltarState === 'string' && voltarState.startsWith('/')
      ? voltarState
      : `/certificados-qualidade/${registroId}`;

  const [item, setItem] = useState<CertificadoQualidade | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    if (!Number.isFinite(registroId) || registroId <= 0) {
      setError('Certificado inválido.');
      setLoading(false);
      return;
    }
    certificadosQualidadeService
      .getById(registroId)
      .then((data) => { if (active) setItem(data); })
      .catch((err) => {
        if (active) setError(apiErrorMessage(err, { fallback: 'Não foi possível carregar o certificado.' }));
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [registroId]);

  if (loading) return <LoadingState variant="page" message="Carregando certificado…" />;
  if (error || !item) {
    return <ErrorState title="Certificado não carregado" message={error ?? 'Certificado não encontrado.'} onRetry={() => navigate(voltar)} />;
  }
  const numero = item.numero_formatado || item.numero || `#${item.id}`;
  if (item.status !== 'emitido') {
    return (
      <ErrorState
        title="Reemissão não permitida"
        message={`Somente certificados emitidos podem ser reemitidos. O certificado ${numero} está com status ${item.status}.`}
        onRetry={() => navigate(voltar)}
      />
    );
  }

  return (
    <ConfirmationPage
      title="Reemitir certificado de qualidade"
      description="Confira o registro antes de reemitir."
      recordTitle={`Certificado ${numero}`}
      recordDescription={item.cliente_nome_snapshot || undefined}
      consequences={[
        'Será criado um NOVO certificado em rascunho, com série incrementada.',
        'Este certificado será marcado como SUBSTITUÍDO e preservado para auditoria.',
        'O novo rascunho precisa ser conferido e emitido novamente.',
      ]}
      confirmLabel="Reemitir certificado"
      loading={saving}
      error={confirmError}
      onCancel={() => navigate(voltar)}
      onConfirm={async () => {
        setSaving(true);
        setConfirmError(null);
        try {
          const novo = await certificadosQualidadeService.reemitir(item.id);
          toast.success(`Certificado reemitido: ${novo.numero_formatado || novo.numero}.`);
          navigate(`/certificados-qualidade/${novo.id}`);
        } catch (err) {
          setConfirmError(apiErrorMessage(err, { fallback: 'Não foi possível reemitir o certificado.' }));
        } finally {
          setSaving(false);
        }
      }}
    />
  );
}
