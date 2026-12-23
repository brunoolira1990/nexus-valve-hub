import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { filtrarModulosPermitidos, podeAcessarModulo } from './rbac';
import { AcessoNegado } from '@/pages/AcessoNegado';
import type { AppContextoRbac } from '@/services/api/appContexto';

const restrito: AppContextoRbac = {
  acesso_total: false,
  legado: false,
  restrito: true,
  papel: 'operador',
  papeis_por_empresa: { '1': 'operador' },
  modulos: ['financeiro', 'dashboard'],
  pode_gerenciar_acessos: false,
};

const total: AppContextoRbac = {
  ...restrito,
  acesso_total: true,
  legado: true,
  restrito: false,
  modulos: [],
};

describe('RBAC frontend (Onda 2, Módulo 2)', () => {
  it('usuário restrito só acessa os módulos permitidos', () => {
    expect(podeAcessarModulo(restrito, 'financeiro')).toBe(true);
    expect(podeAcessarModulo(restrito, 'comercial')).toBe(false);
  });

  it('acesso total (admin/legado) e payload ausente não escondem nada', () => {
    expect(podeAcessarModulo(total, 'comercial')).toBe(true);
    expect(podeAcessarModulo(undefined, 'comercial')).toBe(true);
    expect(podeAcessarModulo(null, 'comercial')).toBe(true);
  });

  it('grade filtra módulos sem permissão', () => {
    const modulos = [{ id: 'comercial' }, { id: 'financeiro' }, { id: 'fiscal' }];
    expect(filtrarModulosPermitidos(restrito, modulos).map((m) => m.id)).toEqual([
      'financeiro',
    ]);
    expect(filtrarModulosPermitidos(total, modulos)).toHaveLength(3);
  });

  it('página de acesso negado é dedicada, sem modal', () => {
    render(
      <MemoryRouter>
        <AcessoNegado moduloLabel="Comercial" />
      </MemoryRouter>,
    );
    expect(screen.getByText('Acesso negado')).toBeTruthy();
    expect(screen.getByText(/módulo Comercial/)).toBeTruthy();
    expect(screen.queryByRole('dialog')).toBeNull();
  });
});
