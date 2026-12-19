import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { ConfirmationPage } from '@/components/pattern/ConfirmationPage';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { formatCnpj, formatTelefone } from '@/components/masks';
import { clientesService } from '@/services/api/clientes';
import { apiErrorMessage } from '@/services/api/config';
import type { Cliente } from '@/types';

/** Confirmação de referência: excluir cliente em página dedicada. */
export default function ClienteExcluirPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const clienteId = Number(id);
  const [cliente, setCliente] = useState<Cliente | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    if (!Number.isFinite(clienteId)) {
      setLoadError('Cliente inválido.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError(null);
    void clientesService
      .getById(clienteId)
      .then((data) => {
        if (active) setCliente(data);
      })
      .catch((err) => {
        if (active) {
          setLoadError(
            apiErrorMessage(err, { fallback: 'Não foi possível carregar o cliente.' }),
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [clienteId]);

  const excluir = async () => {
    setDeleting(true);
    setDeleteError(null);
    try {
      await clientesService.delete(clienteId);
      toast.success('Cliente excluído.');
      navigate('/clientes');
    } catch (err) {
      setDeleteError(
        apiErrorMessage(err, { fallback: 'Não foi possível excluir o cliente.' }),
      );
    } finally {
      setDeleting(false);
    }
  };

  if (loading) return <LoadingState variant="page" message="Carregando cliente…" />;
  if (loadError || !cliente) {
    return (
      <ErrorState
        title="Cliente não carregado"
        message={loadError ?? 'Cliente não encontrado.'}
        onRetry={() => navigate('/clientes')}
      />
    );
  }

  return (
    <ConfirmationPage
      title="Excluir cliente"
      description="Confira o registro antes de confirmar. Esta ação não usa janela sobreposta."
      recordTitle={cliente.razao_social}
      recordDescription={
        <dl className="grid gap-1 sm:grid-cols-3">
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide">CNPJ</dt>
            <dd className="tabular-nums">{formatCnpj(cliente.cnpj) || '—'}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide">Telefone</dt>
            <dd className="tabular-nums">{formatTelefone(cliente.telefone) || '—'}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide">Contato</dt>
            <dd>{cliente.contato_responsavel || '—'}</dd>
          </div>
        </dl>
      }
      consequences={[
        'O cliente sai do cadastro e deixa de aparecer nas buscas de novos registros.',
        'Se houver vínculos que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      confirmLabel="Excluir cliente"
      destructive
      loading={deleting}
      error={deleteError}
      onConfirm={excluir}
      onCancel={() => navigate('/clientes')}
    />
  );
}
