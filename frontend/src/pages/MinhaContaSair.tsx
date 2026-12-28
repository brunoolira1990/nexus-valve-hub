import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ConfirmationPage } from '@/components/pattern/ConfirmationPage';
import { clearAuthSession } from '@/services/api/config';
import { clearAppContextoCache } from '@/hooks/useAppContexto';
import {
  apagarDadosDoAparelho,
  listarRegistrosPendentes,
} from '@/services/api/motoristaOffline';

/** Sair do sistema: página de confirmação do protótipo, sem janela. */
export default function MinhaContaSair() {
  const navigate = useNavigate();
  const [pendentes, setPendentes] = useState(0);
  useEffect(() => {
    void listarRegistrosPendentes().then((lista) => setPendentes(lista.length));
  }, []);
  return (
    <ConfirmationPage
      title="Sair do sistema?"
      description={
        pendentes > 0
          ? `Você tem ${pendentes === 1 ? '1 registro da rota aguardando internet' : `${pendentes} registros da rota aguardando internet`} neste aparelho. Se sair agora, ${pendentes === 1 ? 'ele será apagado e não chega' : 'eles serão apagados e não chegam'} ao escritório. O melhor é esperar a internet voltar e enviar antes de sair.`
          : 'Você precisará entrar de novo para continuar. A rota guardada neste aparelho será apagada.'
      }
      confirmLabel={pendentes > 0 ? 'Sair e apagar os registros' : 'Sim, sair'}
      cancelLabel="Continuar no sistema"
      onConfirm={() => {
        void apagarDadosDoAparelho().finally(() => {
          clearAppContextoCache();
          clearAuthSession();
          navigate('/login');
        });
      }}
      onCancel={() => navigate('/minha-conta')}
    />
  );
}
