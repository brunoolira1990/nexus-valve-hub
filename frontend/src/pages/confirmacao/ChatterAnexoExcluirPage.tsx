import { useEffect, useState } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { ConfirmationPage } from '@/components/pattern/ConfirmationPage';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { chatterNotasService, type AnexoChatter } from '@/services/api/chatterNotas';
import { apiErrorMessage } from '@/services/api/config';

function formatarTamanho(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/**
 * Excluir anexo do Chatter em página de confirmação dedicada
 * (/chatter/anexos/:id/excluir), no padrão de pages/confirmacao/.
 * Voltar respeita `state.voltar` (tela do registro de origem).
 */
export default function ChatterAnexoExcluirPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const anexoId = Number(id);
  const state = location.state as
    | { voltar?: unknown; nome_original?: unknown; tamanho_bytes?: unknown }
    | null;
  const voltar =
    typeof state?.voltar === 'string' && state.voltar.startsWith('/') ? state.voltar : '/apps';

  const [anexo, setAnexo] = useState<AnexoChatter | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    if (!Number.isInteger(anexoId) || anexoId <= 0) {
      setLoadError('Anexo inválido.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError(null);
    void chatterNotasService
      .obterAnexo(anexoId)
      .then((data) => {
        if (active) setAnexo(data);
      })
      .catch((err) => {
        if (!active) return;
        // Sem leitura do anexo, a confirmação ainda pode usar o nome vindo
        // da tela de origem; a exclusão continua validada pelo backend.
        if (typeof state?.nome_original === 'string' && state.nome_original) {
          setAnexo({
            id: anexoId,
            nota: 0,
            nome_original: state.nome_original,
            tamanho_bytes: typeof state.tamanho_bytes === 'number' ? state.tamanho_bytes : 0,
            criado_em: '',
            arquivo_url: '',
          });
        } else {
          setLoadError(apiErrorMessage(err, { fallback: 'Não foi possível carregar o anexo.' }));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
    // state é o da navegação de origem; recarregar só quando o id muda.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [anexoId]);

  const confirmar = async () => {
    setConfirming(true);
    setConfirmError(null);
    try {
      await chatterNotasService.excluirAnexo(anexoId);
      toast.success('Anexo excluído.');
      navigate(voltar);
    } catch (err) {
      setConfirmError(
        apiErrorMessage(err, { fallback: 'Não foi possível excluir o anexo. Tente novamente.' }),
      );
    } finally {
      setConfirming(false);
    }
  };

  if (loading) return <LoadingState variant="page" message="Carregando anexo…" />;
  if (loadError || !anexo) {
    return (
      <ErrorState
        title="Anexo não carregado"
        message={loadError ?? 'Anexo não encontrado.'}
        onRetry={() => navigate(voltar)}
      />
    );
  }

  return (
    <ConfirmationPage
      title="Excluir anexo?"
      description={`O arquivo "${anexo.nome_original}" será removido permanentemente.`}
      recordTitle={anexo.nome_original}
      recordDescription={
        anexo.tamanho_bytes ? `Tamanho: ${formatarTamanho(anexo.tamanho_bytes)}` : undefined
      }
      consequences={['O arquivo sai da nota interna e não pode ser recuperado.']}
      confirmLabel="Excluir"
      destructive
      loading={confirming}
      error={confirmError}
      onConfirm={confirmar}
      onCancel={() => navigate(voltar)}
    />
  );
}
