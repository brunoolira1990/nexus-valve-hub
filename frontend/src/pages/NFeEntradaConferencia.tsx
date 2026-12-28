import { useParams } from 'react-router-dom';
import { NFeEntradaConferenciaPanel } from '@/components/fiscal/NFeEntradaConferenciaPanel';
import { TrilhaFiscal } from '@/components/fiscal/TrilhaFiscal';

const NFeEntradaConferenciaPage = () => {
  const { id } = useParams();
  const nfId = Number(id);
  if (!nfId) return null;
  return (
    <div className="space-y-4">
      <TrilhaFiscal tipo="entrada" documentoId={nfId} />
      <NFeEntradaConferenciaPanel key={nfId} nfeHistoricaId={nfId} />
    </div>
  );
};

export default NFeEntradaConferenciaPage;
