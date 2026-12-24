import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import ContratoTermosJuridicosPage from './ContratoTermosJuridicosPage';
import { downloadBlobFile } from '@/lib/downloadBlobFile';
import { contratosRepresentacaoService } from '@/services/api/representacao';

vi.mock('@/lib/downloadBlobFile', () => ({
  downloadBlobFile: vi.fn(),
}));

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
    termosJuridicosPdf: vi
      .fn()
      .mockResolvedValue(new Blob(['%PDF-1.4'], { type: 'application/pdf' })),
  },
}));

function renderPagina() {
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
}

describe('ContratoTermosJuridicosPage', () => {
  it('exibe cláusulas geradas e botão de imprimir', async () => {
    renderPagina();
    expect(
      await screen.findByText(/CONTRATO DE REPRESENTAÇÃO COMERCIAL/),
    ).toBeInTheDocument();
    expect(screen.getByText(/comissão de 5% até o dia 10/)).toBeInTheDocument();
    expect(screen.getByText(/art\. 34, 1\/12/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Imprimir/i })).toBeInTheDocument();
  });

  it('baixa o PDF dos termos jurídicos pelo botão Baixar PDF', async () => {
    renderPagina();
    const botao = await screen.findByRole('button', { name: /Baixar PDF/i });
    await waitFor(() => expect(botao).toBeEnabled());
    fireEvent.click(botao);
    await waitFor(() =>
      expect(contratosRepresentacaoService.termosJuridicosPdf).toHaveBeenCalledWith(7),
    );
    await waitFor(() =>
      expect(downloadBlobFile).toHaveBeenCalledWith(
        expect.any(Blob),
        'contrato-CTR-1-termos-juridicos.pdf',
      ),
    );
  });
});
