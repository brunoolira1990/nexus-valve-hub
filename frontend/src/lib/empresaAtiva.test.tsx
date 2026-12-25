import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { EmpresaAtualBadge } from '@/components/header/EmpresaAtualBadge';
import {
  EMPRESA_CONSOLIDADO,
  empresaAtivaValida,
  getEmpresaAtivaAtual,
  getEmpresaAtivaDoUsuario,
  setEmpresaAtiva,
} from '@/lib/empresaAtiva';

const NEXUS = {
  id: 1,
  nome_exibicao: 'NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
  razao_social: 'NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
  cnpj: '03999102000150',
  ambiente: 'homologacao',
};
const VEX = {
  id: 2,
  nome_exibicao: 'VEX STEEL REPRESENTACAO',
  razao_social: 'VEX STEEL REPRESENTACAO',
  cnpj: '11111111000111',
  ambiente: 'homologacao',
};

describe('Multiempresa — seletor de empresa ativa', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('com uma empresa só, mantém o selo (sem seletor)', () => {
    render(
      <MemoryRouter>
        <EmpresaAtualBadge empresa={NEXUS} empresas={[NEXUS]} onTrocarEmpresa={vi.fn()} />
      </MemoryRouter>,
    );
    expect(screen.queryByTestId('seletor-empresa-ativa')).not.toBeInTheDocument();
    expect(screen.getByText(NEXUS.nome_exibicao)).toBeInTheDocument();
  });

  it('com duas empresas, seletor lista as duas + consolidado e avisa a troca', () => {
    const onTrocar = vi.fn();
    render(
      <MemoryRouter>
        <EmpresaAtualBadge
          empresa={NEXUS}
          empresas={[NEXUS, VEX]}
          empresaAtivaValor="1"
          onTrocarEmpresa={onTrocar}
        />
      </MemoryRouter>,
    );
    const seletor = screen.getByTestId('seletor-empresa-ativa');
    expect(screen.getByRole('option', { name: VEX.nome_exibicao })).toBeInTheDocument();
    expect(
      screen.getByRole('option', { name: 'Todas as empresas (consolidado)' }),
    ).toBeInTheDocument();
    fireEvent.change(seletor, { target: { value: EMPRESA_CONSOLIDADO } });
    expect(onTrocar).toHaveBeenCalledWith('todas');
  });

  it('grupo matriz+filiais e valor valido (nao volta para a matriz)', () => {
    const empresas = [
      { id: 1, empresa_pai_id: null },
      { id: 17, empresa_pai_id: 1 },
      { id: 2, empresa_pai_id: null },
    ];
    expect(empresaAtivaValida('grupo:1', empresas)).toBe(true);
    expect(empresaAtivaValida('grupo:2', empresas)).toBe(false);
    expect(empresaAtivaValida('todas', empresas)).toBe(true);
    expect(empresaAtivaValida('17', empresas)).toBe(true);
    expect(empresaAtivaValida('99', empresas)).toBe(false);
    expect(empresaAtivaValida(null, empresas)).toBe(false);
  });

  it('persistência é por usuário e espelha a chave atual', () => {
    setEmpresaAtiva(7, '2');
    expect(getEmpresaAtivaAtual()).toBe('2');
    expect(getEmpresaAtivaDoUsuario(7)).toBe('2');
    expect(getEmpresaAtivaDoUsuario(8)).toBeNull();
  });
});
