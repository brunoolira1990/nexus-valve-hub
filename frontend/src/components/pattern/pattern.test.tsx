import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { ConfirmationPage } from './ConfirmationPage';
import { ListPageShell } from './ListPageShell';
import { ReportShell } from './ReportShell';
import { FormField } from '@/components/nexus/FormField';
import { TextInput } from '@/components/nexus/inputs';

describe('componentes oficiais do padrão de telas dedicadas', () => {
  it('FormField liga label, ajuda e erro acessível ao controle', () => {
    render(
      <FormField label="Nome" required helperText="Nome completo" error="Informe o nome.">
        <TextInput />
      </FormField>,
    );
    const input = screen.getByLabelText(/Nome/);
    expect(input).toHaveAttribute('aria-invalid', 'true');
    expect(input.getAttribute('aria-describedby')).toContain('helper');
    expect(input.getAttribute('aria-describedby')).toContain('error');
    expect(screen.getByRole('alert')).toHaveTextContent('Informe o nome.');
  });

  it('ListPageShell mostra vazio com ação e paginação quando há registros', () => {
    const { rerender } = render(
      <MemoryRouter>
        <ListPageShell title="Clientes" empty emptyTitle="Nenhum cliente" emptyActionLabel="Novo cliente" onEmptyAction={vi.fn()} />
      </MemoryRouter>,
    );
    expect(screen.getByText('Nenhum cliente')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Novo cliente' })).toBeInTheDocument();

    rerender(
      <MemoryRouter>
        <ListPageShell
          title="Clientes"
          pagination={{
            page: 1,
            pageSize: 20,
            count: 1,
            totalPages: 1,
            onPageChange: vi.fn(),
            onPageSizeChange: vi.fn(),
          }}
        >
          <p>Cliente A</p>
        </ListPageShell>
      </MemoryRouter>,
    );
    expect(screen.getByText('Cliente A')).toBeInTheDocument();
    expect(screen.getByLabelText('Registros por página')).toBeInTheDocument();
  });

  it('ReportShell mantém filtros e mostra erro com nova tentativa', () => {
    const onRetry = vi.fn();
    render(
      <MemoryRouter>
        <ReportShell title="Relatório" filters={<p>Filtros do período</p>} error="Falha ao carregar." onRetry={onRetry} />
      </MemoryRouter>,
    );
    expect(screen.getByText('Filtros do período')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /tentar novamente/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it('ConfirmationPage destrutiva foca em Voltar e exige justificativa mínima', () => {
    const onConfirm = vi.fn();
    render(
      <ConfirmationPage
        title="Cancelar documento"
        recordTitle="Documento 123"
        consequences={['O documento será cancelado.']}
        justification={{ value: '', onChange: vi.fn(), required: true, minLength: 10 }}
        confirmLabel="Cancelar documento"
        destructive
        onConfirm={onConfirm}
        onCancel={vi.fn()}
      />,
    );
    expect(screen.getAllByRole('button', { name: /Voltar/ }).at(-1)).toHaveFocus();
    expect(screen.getByRole('button', { name: 'Cancelar documento' })).toBeDisabled();
    expect(screen.getByText('O documento será cancelado.')).toBeInTheDocument();
  });
});
