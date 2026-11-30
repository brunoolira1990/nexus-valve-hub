import { useNavigate, useParams } from 'react-router-dom';
import { FormShell } from '@/components/layout/FormShell';
import { NFeSaidaConferenciaPanel } from '@/components/fiscal/NFeSaidaConferenciaPanel';

const NFeSaidaConferenciaPage = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const nfeId = Number(id);

  if (!Number.isInteger(nfeId) || nfeId <= 0) {
    return (
      <FormShell
        titulo="NF-e Saída"
        subtitulo="Identificador inválido"
        onVoltar={() => navigate('/nfe-saida')}
      >
        <div className="rounded-lg border border-border bg-card p-6 text-sm text-muted-foreground">
          NF-e de saída não encontrada.
        </div>
      </FormShell>
    );
  }

  return (
    <NFeSaidaConferenciaPanel
      key={nfeId}
      nfeId={nfeId}
      onClose={() => navigate('/nfe-saida')}
    />
  );
};

export default NFeSaidaConferenciaPage;
