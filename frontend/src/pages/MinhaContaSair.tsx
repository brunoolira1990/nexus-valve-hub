import { useNavigate } from 'react-router-dom';
import { ConfirmationPage } from '@/components/pattern/ConfirmationPage';
import { clearAuthSession } from '@/services/api/config';
import { clearAppContextoCache } from '@/hooks/useAppContexto';

/** Sair do sistema: página de confirmação do protótipo, sem janela. */
export default function MinhaContaSair() {
  const navigate = useNavigate();
  return (
    <ConfirmationPage
      title="Sair do sistema?"
      description="Você precisará entrar de novo para continuar."
      confirmLabel="Sim, sair"
      cancelLabel="Continuar no sistema"
      onConfirm={() => {
        clearAppContextoCache();
        clearAuthSession();
        navigate('/login');
      }}
      onCancel={() => navigate('/minha-conta')}
    />
  );
}
