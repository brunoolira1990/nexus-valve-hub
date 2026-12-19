import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import MinhaConta from '@/pages/MinhaConta';
import MinhaContaEditar from '@/pages/MinhaContaEditar';
import { appContextoService } from '@/services/api/appContexto';

vi.mock('@/hooks/useAppContexto', () => ({
  setAppContextoCache: vi.fn(),
  clearAppContextoCache: vi.fn(),
}));

const minhaContaMock = {
  empresa: {
    id: 1,
    nome_exibicao: 'NEXUS VÃLVULAS E CONEXÃ•ES INDUSTRIAIS LTDA',
    razao_social: 'NEXUS VÃLVULAS E CONEXÃ•ES INDUSTRIAIS LTDA',
    cnpj: '12345678000199',
    ambiente: 'homologacao',
  },
  usuario: {
    id: 1,
    nome: 'BRUNO PRADO DE LIRA',
    nome_exibicao: 'BRUNO PRADO DE LIRA',
    email: 'admin@localhost',
    email_tecnico: true,
    username: 'admin',
    perfil: 'SuperusuÃ¡rio',
    perfil_label: 'SuperusuÃ¡rio',
    is_admin: true,
    is_staff: true,
    is_superuser: true,
    is_active: true,
  },
  colaborador: {
    id: 1,
    nome: 'BRUNO PRADO DE LIRA',
    codigo: 'B001',
    email: 'admin@localhost',
    telefone: '11999998888',
    cargo: 'Diretor',
    departamento: 'TI',
    ativo: true,
    funcoes_internas: ['Admin'],
  },
  ambiente: 'homologacao',
  ambiente_label: 'HomologaÃ§Ã£o',
  avisos: ['Este e-mail parece ser tÃ©cnico ou local. Para produÃ§Ã£o, informe um e-mail real.'],
};

describe('MinhaConta 401494', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(appContextoService, 'getMinhaConta').mockResolvedValue(minhaContaMock);
    vi.spyOn(appContextoService, 'patchMinhaConta').mockResolvedValue({
      ...minhaContaMock,
      usuario: { ...minhaContaMock.usuario, email: 'bruno@test.com' },
      mensagem: 'Seus dados foram atualizados.',
    });
  });

  it('mostra Nome e Login separados', async () => {
    render(
      <MemoryRouter>
        <MinhaConta />
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /Dados pessoais/i })).toBeInTheDocument();
    });
    const blocoPessoais = screen.getByRole('heading', { name: /Dados pessoais/i }).closest('section');
    expect(blocoPessoais).toHaveTextContent('BRUNO PRADO DE LIRA');
    const blocoAcesso = screen.getByRole('heading', { name: /Dados de acesso/i }).closest('section');
    expect(blocoAcesso).toHaveTextContent('admin');
  });

  it('mostra aviso para e-mail tÃ©cnico', async () => {
    render(
      <MemoryRouter>
        <MinhaConta />
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(screen.getByText(/tÃ©cnico ou local/i)).toBeInTheDocument();
    });
  });

  it('tem aÃ§Ã£o Editar meus dados', async () => {
    render(
      <MemoryRouter>
        <MinhaConta />
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(screen.getByRole('link', { name: /Editar meus dados/i })).toHaveAttribute(
        'href',
        '/minha-conta/editar',
      );
    });
  });

  it('Alterar senha continua acessÃ­vel', async () => {
    render(
      <MemoryRouter>
        <MinhaConta />
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(screen.getByRole('link', { name: /Trocar senha/i })).toHaveAttribute(
        'href',
        '/minha-conta/alterar-senha',
      );
    });
  });

  it('Editar meus dados salva e atualiza', async () => {
    render(
      <MemoryRouter initialEntries={['/minha-conta/editar']}>
        <Routes>
          <Route path="/minha-conta" element={<MinhaConta />} />
          <Route path="/minha-conta/editar" element={<MinhaContaEditar />} />
        </Routes>
      </MemoryRouter>,
    );
    const emailInput = await screen.findByLabelText(/E-mail/i);
    fireEvent.change(emailInput, { target: { value: 'bruno@test.com' } });
    fireEvent.click(screen.getAllByRole('button', { name: /Salvar meus dados/i })[0]);
    await waitFor(() => {
      expect(appContextoService.patchMinhaConta).toHaveBeenCalledWith(
        expect.objectContaining({ email: 'bruno@test.com' }),
      );
    });
  });
});
