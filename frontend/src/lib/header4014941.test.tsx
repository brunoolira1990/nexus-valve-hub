import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { TopBar } from '@/components/layout/TopBar';
import { getUsuarioNomeExibicao } from '@/lib/usuarioExibicao';

vi.mock('@/hooks/useAppContexto', () => ({
  useAppContexto: () => ({
    contexto: {
      empresa: null,
      usuario: {
        id: 1,
        nome: 'admin',
        nome_exibicao: 'admin',
        colaborador_nome: 'BRUNO PRADO DE LIRA',
        colaborador_id: 1,
        email: 'admin@localhost',
        username: 'admin',
        perfil: 'Administrador geral',
        perfil_label: 'Administrador geral',
        is_admin: true,
      },
      colaborador: null,
      ambiente: 'homologacao',
      ambiente_label: 'Homologação',
    },
    loading: false,
  }),
  clearAppContextoCache: vi.fn(),
}));

vi.mock('@/components/layout/NotificacoesSino', () => ({
  NotificacoesSino: () => <a href="/notificacoes" aria-label="Notificações" />,
}));

describe('Usuário 4014941', () => {
  it('mostra colaborador_nome quando nome_exibicao ainda é o login', () => {
    expect(
      getUsuarioNomeExibicao({
        nome: 'admin',
        nome_exibicao: 'admin',
        colaborador_nome: 'BRUNO PRADO DE LIRA',
        username: 'admin',
      } as never),
    ).toBe('BRUNO PRADO DE LIRA');
    render(
      <MemoryRouter>
        <TopBar />
      </MemoryRouter>,
    );
    expect(
      screen.getByRole('link', { name: /Minha conta de BRUNO PRADO DE LIRA/i }),
    ).toHaveAttribute('href', '/minha-conta');
    expect(screen.queryByText(/^admin$/)).not.toBeInTheDocument();
  });

  it('não abre dropdown de usuário', () => {
    render(
      <MemoryRouter>
        <TopBar />
      </MemoryRouter>,
    );
    expect(screen.queryByRole('menu')).not.toBeInTheDocument();
    expect(screen.queryByRole('menuitem', { name: /Alterar senha/i })).not.toBeInTheDocument();
  });
});
