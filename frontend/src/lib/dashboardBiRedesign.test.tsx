import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';

import { BISparkline } from '@/components/bi/BISparkline';
import { BIAnimatedValue } from '@/components/bi/BIAnimatedValue';
import { BISkeletonHome, BISkeletonPainel } from '@/components/bi/BISkeleton';
import { BIKpiCard } from '@/components/bi/BIKpiCard';
import { BIChartCard } from '@/components/bi/BIChartCard';
import { BIFilterBar } from '@/components/bi/BIFilterBar';
import { BIRankingList } from '@/components/bi/BIRankingList';
import { KPI_SPARK_CHART, serieDoGrafico } from '@/components/bi/dashboardBiConfig';
import { EMPTY_DASHBOARD_MODULO } from './dashboardBiDefaults';

const backendBi = readFileSync(
  resolve(process.cwd(), '../backend/nexus_erp/dashboard_bi_service.py'),
  'utf8',
);

describe('BI redesign Power BI — sparkline honesta', () => {
  it('não desenha sem série real (menos de 2 pontos ou tudo zero)', () => {
    const { container: c1 } = render(<BISparkline valores={[10]} />);
    expect(c1.firstChild).toBeNull();
    const { container: c2 } = render(<BISparkline valores={[0, 0, 0]} />);
    expect(c2.firstChild).toBeNull();
    const { container: c3 } = render(<BISparkline valores={[]} />);
    expect(c3.firstChild).toBeNull();
  });

  it('desenha com série real de 2+ pontos', () => {
    const { container } = render(<BISparkline valores={[3, 7, 5, 9]} className="h-9 w-full" />);
    expect(container.firstChild).not.toBeNull();
  });

  it('mapa KPI→gráfico só referencia gráficos que o backend produz', () => {
    const pares = Object.values(KPI_SPARK_CHART).flatMap((m) => Object.entries(m ?? {}));
    expect(pares.length).toBeGreaterThan(0);
    for (const [kpiId, chartId] of pares) {
      expect(backendBi, `gráfico '${chartId}' não existe no backend`).toContain(`'${chartId}'`);
      expect(backendBi, `KPI '${kpiId}' não existe no backend`).toContain(`'${kpiId}'`);
    }
  });

  it('serieDoGrafico extrai os valores do payload do módulo', () => {
    const data = {
      ...EMPTY_DASHBOARD_MODULO,
      graficos: [
        {
          id: 'vendas_valor_periodo',
          titulo: 'Vendas faturadas por mês (R$)',
          tipo: 'bar',
          dados: [
            { label: '11/2026', valor: 100 },
            { label: '12/2026', valor: 250.5 },
          ],
        },
      ],
    };
    expect(serieDoGrafico(data, 'vendas_valor_periodo')).toEqual([100, 250.5]);
    expect(serieDoGrafico(data, 'grafico_inexistente')).toEqual([]);
    expect(serieDoGrafico(data, undefined)).toEqual([]);
  });
});

describe('BI redesign Power BI — KPI card executivo', () => {
  it('mostra eyebrow do módulo, valor e variação', async () => {
    render(
      <MemoryRouter>
        <BIKpiCard
          eyebrow="Comercial"
          kpi={{
            id: 'valor_aberto',
            titulo: 'Valor a faturar',
            valor: '1200.00',
            formato: 'moeda',
            variacao_pct: '10.0',
            valor_anterior: '1090.00',
          }}
        />
      </MemoryRouter>,
    );
    expect(screen.getByText('Comercial')).toBeInTheDocument();
    expect(screen.getByText('Valor a faturar')).toBeInTheDocument();
    // Contador animado: aguarda o valor final (600ms de ease-out).
    expect(await screen.findByText(/R\$\s*1\.200,00/)).toBeInTheDocument();
    expect(screen.getByText('+10,0% vs período anterior')).toBeInTheDocument();
  });
});

describe('BI redesign Power BI — dados do gráfico em tabela', () => {
  it('o botão "Ver dados da tabela" expõe os mesmos números do gráfico', () => {
    render(
      <MemoryRouter>
        <BIChartCard
          chart={{
            id: 'vendas_valor_periodo',
            titulo: 'Vendas faturadas por mês (R$)',
            tipo: 'bar',
            dados: [{ label: '12/2026', valor: 400 }],
          }}
        />
      </MemoryRouter>,
    );
    expect(screen.queryByText('R$ 400,00')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: /Ver dados da tabela/ }));
    expect(screen.getByText('12/2026')).toBeInTheDocument();
    expect(screen.getByText('R$ 400,00')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Ocultar dados/ }));
    expect(screen.queryByText('R$ 400,00')).toBeNull();
  });
});

describe('BI redesign Power BI — movimento e carregamento', () => {
  it('com prefers-reduced-motion o contador já nasce no valor final', () => {
    const original = window.matchMedia;
    window.matchMedia = ((query: string) => ({
      matches: true,
      media: query,
      onchange: null,
      addListener: () => {},
      removeListener: () => {},
      addEventListener: () => {},
      removeEventListener: () => {},
      dispatchEvent: () => false,
    })) as typeof window.matchMedia;
    try {
      render(
        <BIAnimatedValue
          kpi={{ id: 'valor_faturado', titulo: 'Faturado', valor: '400.00', formato: 'moeda' }}
        />,
      );
      expect(screen.getByText(/R\$\s*400,00/)).toBeInTheDocument();
    } finally {
      window.matchMedia = original;
    }
  });

  it('esqueletos de carregamento anunciam o status sem conteúdo fantasma', () => {
    const { unmount } = render(<BISkeletonPainel />);
    expect(screen.getByRole('status', { name: /carregando indicadores/i })).toBeInTheDocument();
    unmount();
    render(<BISkeletonHome />);
    expect(screen.getByRole('status', { name: /carregando dashboard/i })).toBeInTheDocument();
  });
});

describe('BI redesign Power BI — slicers e destaque cruzado', () => {
  it('slicer rápido aplica o período na hora, preservando a empresa', () => {
    const onApply = vi.fn();
    render(
      <BIFilterBar
        filters={{ periodo: 'mes_atual', empresa_id: '3', status: '' }}
        onApply={onApply}
        onClear={vi.fn()}
        showEmpresa={false}
      />,
    );
    expect(screen.getByRole('button', { name: 'Mês atual' })).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(screen.getByRole('button', { name: '30 dias' }));
    expect(onApply).toHaveBeenCalledWith(
      expect.objectContaining({ periodo: 'ultimos_30_dias', empresa_id: '3' }),
    );
  });

  it('ranking destaca o rótulo do cross-filter e esmaece os demais', () => {
    const { container } = render(
      <MemoryRouter>
        <BIRankingList
          ranking={{
            id: 'top_clientes',
            titulo: 'Top clientes',
            itens: [
              { label: 'Cliente A', valor: '100' },
              { label: 'Cliente B', valor: '50' },
            ],
          }}
          highlightLabel="Cliente A"
        />
      </MemoryRouter>,
    );
    const itens = container.querySelectorAll('li');
    expect(itens[0].className).toMatch(/ring-nexus-blue/);
    expect(itens[1].className).toMatch(/opacity-50/);
  });
});
