import { Link } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';

/**
 * Página de acesso negado do RBAC (Onda 2, Módulo 2): rota direta para
 * módulo sem permissão cai aqui — página dedicada, sem modal e sem
 * submenu lateral, no padrão do protótipo.
 */
export const AcessoNegado = ({ moduloLabel }: { moduloLabel?: string }) => (
  <div className="nexus-card mx-auto max-w-[560px] p-8 text-center">
    <span className="mx-auto mb-4 grid h-12 w-12 place-items-center rounded-[13px] bg-nexus-petrol text-white">
      <ShieldAlert className="h-6 w-6" aria-hidden />
    </span>
    <h1 className="nexus-heading-xl">Acesso negado</h1>
    <p className="mt-2 text-[15px] text-muted-foreground">
      {moduloLabel
        ? `Você não tem permissão para acessar o módulo ${moduloLabel}.`
        : 'Você não tem permissão para acessar esta área.'}{' '}
      Se precisar desse acesso, peça a um administrador para liberar o módulo
      para o seu usuário na empresa ativa.
    </p>
    <Link
      to="/apps"
      className="mt-5 inline-flex items-center gap-1 text-[14px] font-semibold text-nexus-orange-strong hover:underline"
    >
      Voltar para a grade de módulos
    </Link>
  </div>
);

export default AcessoNegado;
