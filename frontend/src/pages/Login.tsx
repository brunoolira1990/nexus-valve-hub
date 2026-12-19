import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiErrorMessage } from '@/services/api/config';
import { login, persistTokens } from '@/services/api/auth';
import { clearAppContextoCache } from '@/hooks/useAppContexto';

/**
 * Entrada no padrão do protótipo: marca petrol/laranja igual à barra
 * superior, título Archivo e cartão branco sobre o fundo #F6F8FA.
 */
const Login = () => {
  const [username, setUsername] = useState('');
  const [senha, setSenha] = useState('');
  const [loading, setLoading] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const navigate = useNavigate();

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro(null);
    setLoading(true);
    try {
      const tokens = await login(username.trim(), senha);
      persistTokens(tokens);
      clearAppContextoCache();
      navigate('/apps');
    } catch (err) {
      setErro(apiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-background px-4">
      <div className="w-full max-w-sm">
        <div className="mb-8 text-center">
          <div
            aria-hidden
            className="mb-4 inline-flex h-16 w-16 items-center justify-center rounded-2xl bg-nexus-petrol font-display text-[32px] font-extrabold text-white"
          >
            <span className="grid h-11 w-11 place-items-center rounded-[11px] bg-nexus-orange">N</span>
          </div>
          <h1 className="nexus-heading-lg">Nexus Válvulas</h1>
          <p className="mt-1 text-sm text-muted-foreground">ERP — Sistema de Gestão Empresarial</p>
        </div>
        <form onSubmit={handleLogin} className="nexus-card space-y-4 p-6">
          {erro && (
            <div
              role="alert"
              className="rounded-[10px] border border-destructive/30 bg-destructive-soft px-3 py-2 text-sm text-destructive-soft-foreground"
            >
              {erro}
            </div>
          )}
          <div>
            <label className="erp-label" htmlFor="login-usuario">
              Usuário
            </label>
            <input
              id="login-usuario"
              type="text"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="mesmo usuário do Django (ex.: admin)"
              className="erp-input mt-1"
              required
            />
          </div>
          <div>
            <label className="erp-label" htmlFor="login-senha">
              Senha
            </label>
            <input
              id="login-senha"
              type="password"
              autoComplete="current-password"
              value={senha}
              onChange={(e) => setSenha(e.target.value)}
              placeholder="••••••••"
              className="erp-input mt-1"
              required
            />
          </div>
          <button type="submit" disabled={loading} className="erp-btn-primary w-full">
            {loading ? 'Entrando...' : 'Entrar'}
          </button>
        </form>
      </div>
    </div>
  );
};

export default Login;
