import { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiErrorMessage, getApiErrorStatus } from '@/services/api/config';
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
  const formRef = useRef<HTMLFormElement>(null);

  // Enter nos campos submete o login (pedido do Bruno, 23/12/2026):
  // handler explícito além do submit nativo do form, sem duplicar —
  // preventDefault barra o submit nativo e requestSubmit dispara uma
  // única vez, respeitando a validação (required) dos campos.
  const handleEnterSubmit = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key !== 'Enter' || loading) return;
    e.preventDefault();
    formRef.current?.requestSubmit();
  };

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
      // Na tela de entrada, 401 é usuário/senha que não conferem — não
      // "sessão expirada" (mensagem genérica das telas internas).
      setErro(
        getApiErrorStatus(err) === 401
          ? 'Usuário ou senha incorretos. Confira e tente de novo.'
          : apiErrorMessage(err, { fallback: 'Não foi possível entrar. Tente novamente em instantes.' }),
      );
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
        <form ref={formRef} onSubmit={handleLogin} className="nexus-card space-y-4 p-6">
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
              onKeyDown={handleEnterSubmit}
              placeholder="seu usuário"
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
              onKeyDown={handleEnterSubmit}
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
