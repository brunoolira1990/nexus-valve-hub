import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { DedicatedSection } from './DedicatedSection';
import { InlineConfirmationSection } from './InlineConfirmationSection';

describe('DedicatedSection (Lote 6A)', () => {
  it('renderiza seção no fluxo da página, sem dialog, com Voltar', () => {
    const onClose = vi.fn();
    render(
      <DedicatedSection title="Manifestar NF-e destinada" onClose={onClose}>
        <p>Conteúdo da ação</p>
      </DedicatedSection>,
    );
    expect(screen.getByRole('region', { name: 'Manifestar NF-e destinada' })).toBeInTheDocument();
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Voltar/ }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('InlineConfirmationSection desabilita Voltar e confirmar durante loading', () => {
    render(
      <InlineConfirmationSection
        confirmation={{
          title: 'Importar XML da NF-e',
          message: 'Consequência',
          confirmLabel: 'Importar XML',
          loading: true,
          onConfirm: vi.fn(),
        }}
        onCancel={vi.fn()}
      />,
    );
    expect(screen.getByRole('button', { name: /Voltar/ })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Importar XML' })).toBeDisabled();
  });
});
