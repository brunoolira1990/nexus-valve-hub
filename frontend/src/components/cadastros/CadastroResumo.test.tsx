import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import {
  CadastroBadgesResumo,
  CadastroIdentidade,
  CadastroKpi,
  CadastroStatusFiltro,
  mascararCodigoColaborador,
  numeroResumo,
} from './CadastroResumo';

describe('CadastroResumo (redesenho Cadastros Onda 2)', () => {
  it('renderiza KPI com rótulo, valor e detalhe', () => {
    render(<CadastroKpi rotulo="Clientes" valor="42" detalhe="40 ativos" />);
    expect(screen.getByText('Clientes')).toBeTruthy();
    expect(screen.getByText('42')).toBeTruthy();
    expect(screen.getByText('40 ativos')).toBeTruthy();
  });

  it('numeroResumo formata e trata ausência', () => {
    expect(numeroResumo({ total: 1234 }, 'total')).toBe('1.234');
    expect(numeroResumo(null, 'total')).toBe('—');
    expect(numeroResumo({}, 'total')).toBe('—');
  });

  it('filtro de status chama onChange, incluindo bloqueados', () => {
    const onChange = vi.fn();
    render(<CadastroStatusFiltro valor="" onChange={onChange} comBloqueados />);
    fireEvent.click(screen.getByText('Ativos'));
    expect(onChange).toHaveBeenCalledWith('true');
    fireEvent.click(screen.getByText('Bloqueados'));
    expect(onChange).toHaveBeenCalledWith('bloqueados');
  });
});

/** Correção visual 2026-12-25 (print do Bruno em /colaboradores). */
describe('CadastroResumo — lista compacta', () => {
  it('nome em uma linha com reticências e detalhe discreto', () => {
    render(
      <CadastroIdentidade
        nome="Bruno Prado de Lira Nome Muito Longo"
        detalhe="bruno@exemplo.com.br"
      />,
    );
    const nome = screen.getByText('Bruno Prado de Lira Nome Muito Longo');
    expect(nome.className).toContain('truncate');
    expect(nome.className).toContain('whitespace-nowrap');
    expect(screen.getByText('bruno@exemplo.com.br')).toBeTruthy();
  });

  it('funções resumidas: 2 badges + "+5", lista completa no title', () => {
    const funcoes = [
      'Vendedor', 'Comprador', 'Fiscal', 'Financeiro',
      'Estoque', 'Qualidade', 'Admin',
    ];
    const { container } = render(<CadastroBadgesResumo rotulos={funcoes} />);
    expect(screen.getByText('Vendedor')).toBeTruthy();
    expect(screen.getByText('Comprador')).toBeTruthy();
    expect(screen.getByText('+5')).toBeTruthy();
    expect(screen.queryByText('Qualidade')).toBeNull();
    expect(container.firstElementChild?.getAttribute('title')).toContain('Qualidade');
  });

  it('código longo (documento pessoal) nunca aparece inteiro', () => {
    expect(mascararCodigoColaborador('12345678901')).toBe('cód. •••01');
    expect(mascararCodigoColaborador('123.456.789-01')).toBe('cód. •••01');
    expect(mascararCodigoColaborador('MAT-42')).toBe('cód. MAT-42');
    expect(mascararCodigoColaborador('')).toBe('');
    expect(mascararCodigoColaborador(null)).toBe('');
  });
});
