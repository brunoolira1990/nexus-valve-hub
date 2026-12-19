import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Search } from 'lucide-react';
import { useAppContexto } from '@/hooks/useAppContexto';
import { getUsuarioNomeExibicao } from '@/lib/usuarioExibicao';
import { NotificacoesSino } from '@/components/layout/NotificacoesSino';

/**
 * Barra superior do protótipo aprovado: marca (volta ao início), busca,
 * notificações e usuário — cada um abre sua página dedicada. Sem grade de
 * módulos, sem botão Novo e sem Sair aqui (sair fica em Minha conta, com
 * página de confirmação).
 */
export const TopBar = () => {
  const navigate = useNavigate();
  const { contexto, loading } = useAppContexto();
  const [query, setQuery] = useState('');
  const nomeUsuario = getUsuarioNomeExibicao(contexto.usuario);
  const cargoUsuario = contexto.usuario.perfil_label || '';
  const iniciais = nomeUsuario.split(/\s+/).filter(Boolean).slice(0, 2).map((parte) => parte[0]).join('').toUpperCase() || 'N';

  const handleSearch = (event: FormEvent) => {
    event.preventDefault();
    const termo = query.trim();
    navigate(termo ? `/busca?q=${encodeURIComponent(termo)}` : '/busca');
  };

  return (
    <header className="flex shrink-0 flex-wrap items-center gap-4 bg-nexus-petrol py-[10px] text-white shadow-topbar px-[max(18px,calc((100%-1180px)/2))]">
      <Link
        to="/apps"
        aria-label="Ir para a tela inicial"
        className="flex min-h-11 shrink-0 items-center gap-2.5 rounded-[10px] px-0.5 py-1.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nexus-orange"
      >
        <span className="flex h-9 w-9 items-center justify-center rounded-[9px] bg-nexus-orange font-display text-[19px] font-extrabold text-white">
          N
        </span>
        <span className="leading-[1.1]">
          <span className="block font-display text-[17px] font-bold">Nexus Válvulas</span>
          <span className="block text-[11px] tracking-[.04em] text-white/70">ERP</span>
        </span>
      </Link>

      <form onSubmit={handleSearch} role="search" className="ml-auto flex min-w-0 max-w-[460px] flex-1 basis-[260px]">
        <div className="relative min-w-0 flex-1">
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Buscar tela, cliente, documento..."
            aria-label="Buscar tela, cliente, documento"
            className="h-[42px] w-full rounded-l-[10px] border border-r-0 border-white/25 bg-white/10 px-3.5 text-white outline-none placeholder:text-white/60 focus:border-nexus-orange focus:bg-white/[.16]"
          />
        </div>
        <button
          type="submit"
          aria-label="Buscar"
          className="inline-flex h-[42px] shrink-0 items-center justify-center rounded-r-[10px] bg-nexus-orange px-4 font-semibold text-white transition-colors hover:bg-nexus-orange-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"
        >
          <Search className="h-[18px] w-[18px]" aria-hidden />
        </button>
      </form>

      <NotificacoesSino />

      <Link
        to="/minha-conta"
        aria-label={`Minha conta${nomeUsuario ? ` de ${nomeUsuario}` : ''}`}
        title={nomeUsuario || 'Minha conta'}
        className="flex min-h-11 min-w-0 shrink-0 items-center gap-[9px] rounded-[10px] px-0.5 py-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nexus-orange"
      >
        {loading ? (
          <span data-testid="topbar-usuario-loading" aria-hidden className="flex items-center gap-[9px]">
            <span className="h-9 w-9 shrink-0 animate-pulse rounded-full bg-white/40" />
            <span className="hidden md:block">
              <span className="block h-3.5 w-24 animate-pulse rounded bg-white/40" />
              <span className="mt-1.5 block h-2.5 w-16 animate-pulse rounded bg-white/25" />
            </span>
          </span>
        ) : (
          <>
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white text-[13px] font-bold text-nexus-petrol" aria-hidden>
              {iniciais}
            </span>
            <span className="hidden leading-[1.15] md:block">
              <span className="block max-w-40 truncate text-left text-[13.5px] font-semibold">{nomeUsuario}</span>
              {cargoUsuario ? <span className="block max-w-40 truncate text-left text-[11px] text-white/70">{cargoUsuario}</span> : null}
            </span>
          </>
        )}
      </Link>
    </header>
  );
};

export default TopBar;
