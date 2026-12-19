import { useNavigate, useParams } from 'react-router-dom';
import { NFeSaidaDetalheSecao } from '@/components/fiscal/NFeSaidaDetalheSecao';

/**
 * Página da nota (protótipo: Fiscal › NF-e de saída › NF-e), com dados,
 * itens, eventos e ações. Cancelar e carta de correção abrem páginas
 * próprias a partir daqui — nada de janela por cima da nota.
 */
export default function NFeSaidaDetalhePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const nfeId = Number(id);
  return (
    <NFeSaidaDetalheSecao
      nfeId={Number.isInteger(nfeId) && nfeId > 0 ? nfeId : null}
      open
      onClose={() => navigate('/nfe-saida')}
      onOpenConferencia={(nfe) => navigate(`/nfe-saida/${nfe.id}/conferencia`)}
    />
  );
}
