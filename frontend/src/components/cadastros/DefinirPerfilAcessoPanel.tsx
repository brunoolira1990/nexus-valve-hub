import { useState } from 'react';
import { InlinePanel } from '@/components/workspace/InlinePanel';
import { colaboradoresService } from '@/services/api/colaboradores';
import { apiErrorMessage } from '@/services/api/config';
import { PERFIS_ACESSO, perfilInicialSugerido } from '@/lib/colaboradorAcesso';
import type { Colaborador } from '@/types';

type Props = {
  colaborador: Colaborador;
  onSuccess: () => void;
  onClose: () => void;
};

export function DefinirPerfilAcessoPanel({ colaborador, onSuccess, onClose }: Props) {
  const [perfil, setPerfil] = useState(perfilInicialSugerido(colaborador));
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async () => {
    if (!perfil) {
      setError('Selecione um perfil de acesso.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      await colaboradoresService.definirPerfil(colaborador.id, perfil);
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
      title="Definir perfil de acesso"
      onCancel={onClose}
      onSave={() => void handleSubmit()}
      saving={loading}
      saveLabel="Definir perfil"
      error={error}
    >
      <p className="text-sm text-muted-foreground mb-4">
        Usuário <strong>{colaborador.usuario_login}</strong> está ativo sem perfil/grupo.
      </p>
      <div>
        <label className="erp-label">Perfil de acesso *</label>
        <select className="erp-select mt-1 w-full" value={perfil} onChange={(e) => setPerfil(e.target.value)}>
          {PERFIS_ACESSO.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      </div>
    </InlinePanel>
  );
}
