import { describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { fireEvent, render, screen } from '@testing-library/react';
import Empresas from '@/pages/Empresas';

vi.mock('@/services/api/empresas', () => ({
  empresasService: {
    listPaginated: vi.fn().mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      page: 1,
      page_size: 20,
      total_pages: 1,
      results: [
        {
          id: 5,
          razao_social: 'Nexus Valvulas LTDA',
          cnpj: '03999102000150',
          telefone: '(11) 4240-8832',
          cidade: 'São Paulo',
          uf: 'SP',
        },
      ],
    }),
  },
}));

function renderEmpresas() {
  return render(
    <MemoryRouter initialEntries={['/empresas']}>
      <Routes>
        <Route path="/empresas" element={<Empresas />} />
        <Route path="/empresas/:id/editar" element={<div>Página editar empresa</div>} />
        <Route path="/empresas/:id/excluir" element={<div>Página excluir empresa</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('Empresas — linha clicável', () => {
  it('clicar na razão social/linha abre a empresa (editar)', async () => {
    renderEmpresas();
    fireEvent.click(await screen.findByText('Nexus Valvulas LTDA'));
    expect(await screen.findByText('Página editar empresa')).toBeTruthy();
  });

  it('clicar em excluir não abre a edição (ações da linha preservadas)', async () => {
    renderEmpresas();
    fireEvent.click(
      await screen.findByRole('button', { name: /Excluir Nexus Valvulas LTDA/i }),
    );
    expect(await screen.findByText('Página excluir empresa')).toBeTruthy();
    expect(screen.queryByText('Página editar empresa')).toBeNull();
  });
});
