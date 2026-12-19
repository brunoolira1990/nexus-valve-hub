import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { BIFilterBar } from '@/components/bi/BIFilterBar';
import { BIKpiCard } from '@/components/bi/BIKpiCard';
import { BIChartCard } from '@/components/bi/BIChartCard';
import { formatKpiValor, formatVariacao } from '@/components/bi/biFormat';
import { formatPeriodoLabel } from '@/components/bi/dashboardBiConfig';
import type { BIKpi } from '@/services/api/dashboard';

describe('BI etapa 3 — variação vs período anterior', () => {
  it('formata percentual e variação com sinal', () => {
    const kpi: BIKpi = {
      id: 'taxa_conversao',
      titulo: 'Conversão',
      valor: '50.0',
      formato: 'percentual',
      variacao_pct: '12.5',
    };
    expect(formatKpiValor(kpi)).toBe('50,0%');
    expect(formatVariacao(kpi)).toBe('+12,5% vs período anterior');
    expect(formatVariacao({ ...kpi, variacao_pct: '-3.0' })).toBe('-3,0% vs período anterior');
    expect(formatVariacao({ ...kpi, variacao_pct: null })).toBe('sem base no período anterior');
    expect(formatVariacao({ id: 'x', titulo: 'X', valor: 1 })).toBeNull();
  });

  it('card de KPI mostra chip de variação e link de drill-down', () => {
    render(
      <MemoryRouter>
        <BIKpiCard
          kpi={{
            id: 'valor_faturado',
            titulo: 'Vendas faturadas no período',
            valor: '400.00',
            formato: 'moeda',
            link: '/pedidos-venda?status=FATURADO',
            variacao_pct: '100.0',
            valor_anterior: '200.00',
          }}
        />
      </MemoryRouter>,
    );
    expect(screen.getByText('+100,0% vs período anterior')).toBeTruthy();
    expect(screen.getByRole('link').getAttribute('href')).toBe('/pedidos-venda?status=FATURADO');
  });

  it('KPI de foto sem variação não mostra chip', () => {
    render(
      <MemoryRouter>
        <BIKpiCard kpi={{ id: 'pedidos_abertos', titulo: 'Pedidos abertos', valor: 3 }} />
      </MemoryRouter>,
    );
    expect(screen.queryByText(/vs período anterior/)).toBeNull();
  });
});

describe('BI etapa 3 — filtros de período', () => {
  it('label de 90 dias e ano em pt-BR', () => {
    expect(
      formatPeriodoLabel({
        data_inicio: '2026-09-16',
        data_fim: '2026-12-14',
        label: '',
        periodo: 'ultimos_90_dias',
        empresa_id: null,
        status: null,
      }),
    ).toBe('Últimos 90 dias');
    expect(
      formatPeriodoLabel({
        data_inicio: '2026-01-01',
        data_fim: '2026-12-14',
        label: '',
        periodo: 'ano_atual',
        empresa_id: null,
        status: null,
      }),
    ).toBe('Ano 2026');
  });

  it('personalizado exige datas válidas para aplicar', () => {
    const onApply = vi.fn();
    render(
      <BIFilterBar
        filters={{ periodo: 'personalizado', empresa_id: '' }}
        onApply={onApply}
        onClear={vi.fn()}
        showEmpresa={false}
      />,
    );
    const aplicar = screen.getByRole('button', { name: 'Aplicar' }) as HTMLButtonElement;
    expect(aplicar.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('Data inicial'), { target: { value: '2026-12-01' } });
    fireEvent.change(screen.getByLabelText('Data final'), { target: { value: '2026-12-14' } });
    expect(aplicar.disabled).toBe(false);
    fireEvent.click(aplicar);
    expect(onApply).toHaveBeenCalledWith(
      expect.objectContaining({
        periodo: 'personalizado',
        data_inicio: '2026-12-01',
        data_fim: '2026-12-14',
      }),
    );
  });
});

describe('BI etapa 3 — drill-down de gráfico', () => {
  it('gráfico com link mostra Ver detalhes para a lista', () => {
    render(
      <MemoryRouter>
        <BIChartCard
          chart={{
            id: 'vendas_valor_periodo',
            titulo: 'Vendas faturadas por mês (R$)',
            tipo: 'bar',
            dados: [{ label: '12/2026', valor: 400 }],
            link: '/pedidos-venda?status=FATURADO',
          }}
        />
      </MemoryRouter>,
    );
    expect(screen.getByRole('link', { name: /Ver detalhes/ }).getAttribute('href')).toBe(
      '/pedidos-venda?status=FATURADO',
    );
  });
});
