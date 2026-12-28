import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { TrilhaFiscal } from './TrilhaFiscal';
import type { TrilhaFiscal as TrilhaDados } from '@/services/api/fiscalRedesenho';

const trilhaEntrada: TrilhaDados = {
  tipo: 'entrada',
  titulo: 'Nota de compra 123/1',
  etapas: [
    { chave: 'chegou', rotulo: 'Chegou', estado: 'feito', detalhe: '20/12/2026', rota: '/central-dfe' },
    { chave: 'manifestado', rotulo: 'Manifestado', estado: 'feito', detalhe: '', rota: '/central-dfe' },
    { chave: 'xml', rotulo: 'XML baixado', estado: 'feito', detalhe: '', rota: '/nfe-entrada/9/conferencia' },
    { chave: 'conferido', rotulo: 'Conferido', estado: 'atual', detalhe: '', rota: '/nfe-entrada/9/conferencia' },
    { chave: 'estoque', rotulo: 'Estoque', estado: 'pendente', detalhe: '', rota: '/estoque/kardex' },
    { chave: 'contas_pagar', rotulo: 'Contas a pagar', estado: 'pendente', detalhe: '', rota: '/nfe-entrada/9/gerar-contas-a-pagar' },
  ],
  vinculos: [
    {
      tipo: 'cte',
      rotulo: 'Conhecimento de transporte (CT-e) 55/1',
      detalhe: 'Frete R$ 200',
      rota: '/cte-historico-importado?id=3',
    },
    {
      tipo: 'pedido_compra',
      rotulo: 'Pedido de compra 42',
      detalhe: '',
      rota: '/pedidos-compra/42',
    },
  ],
};

describe('TrilhaFiscal (fase 2)', () => {
  it('mostra etapas em português simples com a atual destacada', () => {
    render(
      <MemoryRouter>
        <TrilhaFiscal dados={trilhaEntrada} />
      </MemoryRouter>,
    );
    expect(screen.getByText('Caminho do documento')).toBeTruthy();
    for (const rotulo of ['Chegou', 'Manifestado', 'XML baixado', 'Conferido', 'Estoque', 'Contas a pagar']) {
      expect(screen.getByText(new RegExp(rotulo))).toBeTruthy();
    }
    expect(screen.getByTestId('trilha-etapa-conferido').dataset.estado).toBe('atual');
    expect(screen.getByTestId('trilha-etapa-chegou').dataset.estado).toBe('feito');
  });

  it('etapa e vínculo clicáveis abrem o destino filtrado', () => {
    render(
      <MemoryRouter>
        <TrilhaFiscal dados={trilhaEntrada} />
      </MemoryRouter>,
    );
    expect(screen.getByTestId('trilha-etapa-contas_pagar').getAttribute('href')).toBe(
      '/nfe-entrada/9/gerar-contas-a-pagar',
    );
    expect(screen.getByTestId('trilha-vinculo-cte').getAttribute('href')).toBe(
      '/cte-historico-importado?id=3',
    );
    expect(screen.getByTestId('trilha-vinculo-pedido_compra').getAttribute('href')).toBe(
      '/pedidos-compra/42',
    );
  });
});
