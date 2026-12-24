import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import Login from './Login';

const { mockLogin, mockPersist, mockNavigate } = vi.hoisted(() => ({
  mockLogin: vi.fn(),
  mockPersist: vi.fn(),
  mockNavigate: vi.fn(),
}));

vi.mock('react-router-dom', async (importOriginal) => {
  const original = await importOriginal<typeof import('react-router-dom')>();
  return { ...original, useNavigate: () => mockNavigate };
});

vi.mock('@/services/api/auth', () => ({
  login: mockLogin,
  persistTokens: mockPersist,
}));

vi.mock('@/hooks/useAppContexto', () => ({
  clearAppContextoCache: vi.fn(),
}));

describe('Login', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockLogin.mockResolvedValue({ access: 'a', refresh: 'r' });
  });

  it('Enter no campo senha submete o formulário de login', async () => {
    render(
      <MemoryRouter>
        <Login />
      </MemoryRouter>,
    );
    fireEvent.change(screen.getByLabelText('Usuário'), { target: { value: 'bruno' } });
    const senha = screen.getByLabelText('Senha');
    fireEvent.change(senha, { target: { value: 'segredo' } });
    fireEvent.keyDown(senha, { key: 'Enter', code: 'Enter' });

    await waitFor(() => {
      expect(mockLogin).toHaveBeenCalledTimes(1);
    });
    expect(mockLogin).toHaveBeenCalledWith('bruno', 'segredo');
    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith('/apps');
    });
  });

  it('Enter no campo usuário também submete (sem duplicar)', async () => {
    render(
      <MemoryRouter>
        <Login />
      </MemoryRouter>,
    );
    const usuario = screen.getByLabelText('Usuário');
    fireEvent.change(usuario, { target: { value: 'bruno' } });
    fireEvent.change(screen.getByLabelText('Senha'), { target: { value: 'segredo' } });
    fireEvent.keyDown(usuario, { key: 'Enter', code: 'Enter' });

    await waitFor(() => {
      expect(mockLogin).toHaveBeenCalledTimes(1);
    });
  });
});
