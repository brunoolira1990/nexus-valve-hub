import { useEffect, useState, type ReactNode } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { ConfirmationPage } from '@/components/pattern/ConfirmationPage';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { apiErrorMessage } from '@/services/api/config';

export interface RegistroConfirmacao {
  titulo: ReactNode;
  descricao?: ReactNode;
}

export interface ConfirmacaoRegistroPageProps {
  /** Título da página, com o verbo real (ex.: "Excluir produto"). */
  title: string;
  description?: string;
  /** Rótulo do botão final, com o verbo real. */
  confirmLabel: string;
  destructive?: boolean;
  consequences: ReactNode[];
  /** Lista/detalhe de origem; Voltar respeita `state.voltar` quando presente. */
  backPath: string;
  /** Destino após confirmar (padrão: backPath). */
  afterPath?: string;
  successMessage: string;
  loadErrorFallback: string;
  confirmErrorFallback: string;
  load: (id: number) => Promise<RegistroConfirmacao>;
  onConfirm: (id: number) => Promise<void>;
}

/**
 * Confirmação dedicada genérica do Lote 1: carrega o registro, mostra a
 * consequência e executa a ação na própria página (sem janela sobreposta).
 * Erro de exclusão fica na página; nada é alterado quando a API recusa.
 */
export function ConfirmacaoRegistroPage({
  title,
  description,
  confirmLabel,
  destructive = true,
  consequences,
  backPath,
  afterPath,
  successMessage,
  loadErrorFallback,
  confirmErrorFallback,
  load,
  onConfirm,
}: ConfirmacaoRegistroPageProps) {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const registroId = Number(id);
  const voltarState = (location.state as { voltar?: unknown } | null)?.voltar;
  const voltar =
    typeof voltarState === 'string' && voltarState.startsWith('/') ? voltarState : backPath;

  const [registro, setRegistro] = useState<RegistroConfirmacao | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    if (!Number.isFinite(registroId) || registroId <= 0) {
      setLoadError('Registro inválido.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError(null);
    void load(registroId)
      .then((data) => {
        if (active) setRegistro(data);
      })
      .catch((err) => {
        if (active) setLoadError(apiErrorMessage(err, { fallback: loadErrorFallback }));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
    // load é definido inline nas páginas; recarregar só quando o id muda.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [registroId]);

  const confirmar = async () => {
    setConfirming(true);
    setConfirmError(null);
    try {
      await onConfirm(registroId);
      toast.success(successMessage);
      navigate(afterPath ?? backPath);
    } catch (err) {
      setConfirmError(apiErrorMessage(err, { fallback: confirmErrorFallback }));
    } finally {
      setConfirming(false);
    }
  };

  if (loading) return <LoadingState variant="page" message="Carregando registro…" />;
  if (loadError || !registro) {
    return (
      <ErrorState
        title="Registro não carregado"
        message={loadError ?? 'Registro não encontrado.'}
        onRetry={() => navigate(voltar)}
      />
    );
  }

  return (
    <ConfirmationPage
      title={title}
      description={description ?? 'Confira o registro antes de confirmar.'}
      recordTitle={registro.titulo}
      recordDescription={registro.descricao}
      consequences={consequences}
      confirmLabel={confirmLabel}
      destructive={destructive}
      loading={confirming}
      error={confirmError}
      onConfirm={confirmar}
      onCancel={() => navigate(voltar)}
    />
  );
}
