import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import NovaRegraFiscalPage from './NovaRegraFiscalPage';

const create = vi.fn(async () => ({ id: 7, nome: 'Venda SP' }));
const createEscopo = vi.fn(async () => ({ id: 9 }));

vi.mock('@/services/api/cenarios-fiscais-saida', () => ({
  cenariosFiscaisSaidaService: {
    getAll: vi.fn(async () => []),
    create: (...args: unknown[]) => create(...(args as [])),
    createEscopo: (...args: unknown[]) => createEscopo(...(args as [])),
  },
}));
vi.mock('@/services/api/cenarios-fiscais-entrada', () => ({
  cenariosFiscaisEntradaService: { getAll: vi.fn(async () => []), create: vi.fn(), createEscopo: vi.fn() },
}));
vi.mock('@/services/api/produtos', () => ({ produtosService: { search: vi.fn(async () => []) } }));

describe('NovaRegraFiscalPage', () => {
  it('cria conjunto + classificação NCM e segue para informar impostos', async () => {
    render(
      <MemoryRouter initialEntries={['/regras-fiscais/nova']}>
        <Routes>
          <Route path="/regras-fiscais/nova" element={<NovaRegraFiscalPage />} />
          <Route path="/regras-fiscais/saida/cenarios/:c/escopos/:e/regras/nova" element={<p>impostos</p>} />
        </Routes>
      </MemoryRouter>,
    );
    fireEvent.change(screen.getByPlaceholderText('Ex.: Venda dentro de SP'), {
      target: { value: 'Venda SP' },
    });
    fireEvent.change(screen.getByPlaceholderText('Ex.: 84818095'), {
      target: { value: '84818095' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Criar e informar os impostos/ }));
    await waitFor(() => expect(screen.getByText('impostos')).toBeInTheDocument());
    expect(create).toHaveBeenCalledWith(expect.objectContaining({ nome: 'Venda SP' }));
    expect(createEscopo).toHaveBeenCalledWith(7, expect.objectContaining({ tipo_escopo: 'NCM', ncm: '84818095' }));
  });
});
