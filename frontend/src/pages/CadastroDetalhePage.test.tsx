import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import CadastroDetalhePage from './CadastroDetalhePage';

vi.mock('@/services/api/config', () => ({
  default: {
    get: vi.fn(async (url: string) =>
      url.includes('visao-360')
        ? {
            data: {
              tipo: 'cliente', id: 14, nome: 'Cliente Teste',
              kpis: [{ rotulo: 'A receber em aberto', valor: '1000', formato: 'moeda', rota: '/financeiro/contas-receber?cliente_id=14' }],
              secoes: [], listas: [], vinculos_empresa: [], relacoes: [],
            },
          }
        : { data: { id: 14, razao_social: 'Cliente Teste LTDA', nome_fantasia: 'Cliente Teste', cnpj: '11.111.111/0001-11' } },
    ),
  },
  apiErrorMessage: () => 'erro',
}));
vi.mock('@/components/cadastros/HistoricoNotasSection', () => ({
  HistoricoNotasSection: () => null,
}));

describe('CadastroDetalhePage', () => {
  it('cliente: 360 aberta, editar e nova proposta ligada', async () => {
    render(
      <MemoryRouter initialEntries={['/clientes/14']}>
        <Routes>
          <Route path="/clientes/:id" element={<CadastroDetalhePage tipo="cliente" />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByText('Cliente Teste')).toBeInTheDocument();
    expect(screen.getAllByText(/A receber em aberto/).length).toBeGreaterThan(0);
    expect(screen.getByRole('link', { name: /Editar cadastro/ })).toHaveAttribute('href', '/clientes/14/edit');
    expect(screen.getByRole('link', { name: /Nova proposta/ })).toHaveAttribute('href', '/propostas/nova?cliente_id=14');
  });
});
