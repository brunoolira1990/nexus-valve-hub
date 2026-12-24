import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import ContratoTermosJuridicosPage from './ContratoTermosJuridicosPage';

vi.mock('@/services/api/representacao', () => ({
  contratosRepresentacaoService: {
    termosJuridicos: vi.fn().mockResolvedValue({
      contrato: 7,
      numero: 'CTR-1',
      titulo: 'CONTRATO DE REPRESENTAÇÃO COMERCIAL Nº CTR-1',
      aviso: 'Modelo padrão. Não constitui parecer jurídico.',
      clausulas: [
        { titulo: 'Cláusula 1ª — Qualificação das partes', texto: 'REPRESENTADA: FV...' },
        { titulo: 'Cláusula 7ª — Comissão e pagamento', texto: 'comissão de 5% até o dia 10' },
        { titulo: 'Cláusula 9ª — Rescisão, aviso prévio e indenização', texto: 'art. 34, 1/12' },
      ],
      assinatura: 'REPRESENTANTE: Vex Steel\nAssinatura: ____',
      texto: '...',
    }),
  },
}));

describe('ContratoTermosJuridicosPage', () => {
  it('exibe cláusulas geradas e botão de imprimir', async () => {
    render(
      <MemoryRouter initialEntries={['/representacao/contratos/7/termos']}>
        <Routes>
          <Route
            path="/representacao/contratos/:id/termos"
            element={<ContratoTermosJuridicosPage />}
          />
        </Routes>
      </MemoryRouter>,
    );
    expect(
      await screen.findByText(/CONTRATO DE REPRESENTAÇÃO COMERCIAL/),
    ).toBeInTheDocument();
    expect(screen.getByText(/comissão de 5% até o dia 10/)).toBeInTheDocument();
    expect(screen.getByText(/art\. 34, 1\/12/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Imprimir/i })).toBeInTheDocument();
  });
});
