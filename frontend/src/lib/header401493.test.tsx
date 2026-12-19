import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { Header } from '@/components/Header';
import { TopBar } from '@/components/layout/TopBar';
import { EmpresaAtualBadge } from '@/components/header/EmpresaAtualBadge';

vi.mock('@/hooks/useAppContexto', () => ({
  useAppContexto: () => ({
    contexto: {
      empresa: {
        id: 1,
        nome_exibicao: 'NEXUS VÁLVULAS',
        razao_social: 'NEXUS VÁLVULAS E CONEXÕES INDUSTRIAIS LTDA',
        cnpj: '12345678000199',
        ambiente: 'homologacao',
      },
      usuario: {
        id: 1,
        nome: 'Admin',
        nome_exibicao: 'Admin',
        email: 'admin@test.com',
        username: 'admin',
        perfil: 'Administrador',
        perfil_label: 'Administrador',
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
  NotificacoesSino: () => <button type="button" aria-label="Notificações" />,
}));

describe('Header 401493', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('exibe nome da empresa', () => {
    render(
      <MemoryRouter>
        <Header breadcrumbs={[{ label: 'Início', path: '/apps' }, { label: 'Clientes' }]} />
      </MemoryRouter>,
    );
    expect(screen.getByText('NEXUS VÁLVULAS')).toBeInTheDocument();
  });

  it('mantém selo Homologação', () => {
    render(
      <MemoryRouter>
        <Header breadcrumbs={[{ label: 'Início', path: '/apps' }, { label: 'Clientes' }]} />
      </MemoryRouter>,
    );
    expect(screen.getByText('Homologação')).toBeInTheDocument();
  });

  it('não exibe Minha conta solto', () => {
    render(
      <MemoryRouter>
        <Header breadcrumbs={[{ label: 'Início', path: '/apps' }, { label: 'Clientes' }]} />
      </MemoryRouter>,
    );
    expect(screen.queryByRole('link', { name: /^Minha conta$/i })).not.toBeInTheDocument();
  });

  it('usuário da TopBar é link para a página Minha conta', () => {
    render(
      <MemoryRouter>
        <TopBar />
      </MemoryRouter>,
    );
    expect(screen.getByRole('link', { name: /Minha conta de Admin/i })).toHaveAttribute('href', '/minha-conta');
  });

  it('exibe busca que leva à página dedicada', () => {
    render(
      <MemoryRouter>
        <TopBar />
      </MemoryRouter>,
    );
    expect(screen.getByLabelText('Buscar tela, cliente, documento')).toBeInTheDocument();
    expect(screen.getByPlaceholderText('Buscar tela, cliente, documento...')).toBeInTheDocument();
  });

  it('barra do protótipo: sem Novo, sem Sair e sem menu', () => {
    render(
      <MemoryRouter>
        <TopBar />
      </MemoryRouter>,
    );
    expect(screen.queryByRole('link', { name: /Criar novo registro/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /sair/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('menu')).not.toBeInTheDocument();
  });
});

describe('Usuário no shell', () => {
  it('não abre dropdown: o destino é a página Minha conta', () => {
    render(
      <MemoryRouter>
        <TopBar />
      </MemoryRouter>,
    );
    expect(screen.getByRole('link', { name: /Minha conta/i })).toHaveAttribute('href', '/minha-conta');
    expect(screen.queryByRole('menu')).not.toBeInTheDocument();
  });
});

describe('EmpresaAtualBadge', () => {
  it('mostra empresa não configurada', () => {
    render(
      <MemoryRouter>
        <EmpresaAtualBadge empresa={null} />
      </MemoryRouter>,
    );
    expect(screen.getByText(/Empresa não configurada/i)).toBeInTheDocument();
  });
});
