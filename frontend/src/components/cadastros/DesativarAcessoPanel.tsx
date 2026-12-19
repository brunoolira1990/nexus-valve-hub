import { useState } from 'react';
import { InlinePanel } from '@/components/workspace/InlinePanel';
import { colaboradoresService } from '@/services/api/colaboradores';
import { apiErrorMessage } from '@/services/api/config';
import type { Colaborador } from '@/types';

type Props = {
  colaborador: Colaborador;
  onSuccess: () => void;
  onClose: () => void;
};

export function DesativarAcessoPanel({ colaborador, onSuccess, onClose }: Props) {
  const [motivo, setMotivo] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async () => {
    setLoading(true);
    setError(null);
    try {
      await colaboradoresService.desativarAcesso(colaborador.id, motivo.trim() || undefined);
      onSuccess();
      onClose();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <InlinePanel
      title="Desativar acesso"
      onCancel={onClose}
      onSave={() => void handleSubmit()}
      saving={loading}
      saveLabel="Desativar acesso"
      variant="destructive"
      error={error}
    >
      <p className="text-sm text-muted-foreground mb-4">
        O usuário não poderá mais acessar o sistema, mas o cadastro do colaborador será mantido.
      </p>
      <div>
        <label className="erp-label">Motivo (opcional)</label>
        <input className="erp-input mt-1" value={motivo} onChange={(e) => setMotivo(e.target.value)} />
      </div>
    </InlinePanel>
  );
}
