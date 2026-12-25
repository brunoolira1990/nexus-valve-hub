import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { CadastroKpi, CadastroStatusFiltro, numeroResumo } from './CadastroResumo';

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
