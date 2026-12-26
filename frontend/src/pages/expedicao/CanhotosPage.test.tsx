import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import CanhotosPage from './CanhotosPage';
import { canhotosService } from '@/services/api/canhotos';

vi.mock('@/services/api/canhotos', () => ({
  canhotosService: {
    list: vi.fn(),
    resumo: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    delete: vi.fn(),
  },
}));

const canhotoRecebido = {
  id: 1, empresa: 1, expedicao: 10, expedicao_codigo: 'EXP-001',
  cliente: 3, cliente_nome: 'Cliente Canhoto', pedido_venda: 5,
  pedido_venda_numero: 'PED-001', faturamento: null, faturamento_numero: '',
  nfe_saida: 7, nfe_saida_numero: '469', status: 'RECEBIDO' as const,
  status_label: 'Recebido', recebedor_nome: 'Maria Recebedora',
  recebedor_documento: '123.456.789-00',
  data_hora_entrega: '2026-12-23T10:30:00-03:00',
  observacao: 'Entregue sem avaria.', arquivo: 'expedicao/canhotos/c.png',
  arquivo_nome: 'c.png', arquivo_url: '/api/canhotos/1/arquivo/',
  registrado_por: 2, registrado_por_nome: 'Bruno',
  criado_em: '2026-12-23T10:31:00-03:00', atualizado_em: '2026-12-23T10:31:00-03:00',
};

describe('Canhotos de entrega (Onda 2, M5)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(canhotosService.list).mockResolvedValue([canhotoRecebido]);
    vi.mocked(canhotosService.resumo).mockResolvedValue({
      pendentes: 2, recebidos: 1, divergencias: 1, total: 4,
    });
    vi.mocked(canhotosService.create).mockResolvedValue(canhotoRecebido);
  });

  it('lista canhotos com NF-e, pedido, recebedor e resumo', async () => {
    render(<MemoryRouter><CanhotosPage /></MemoryRouter>);
    expect(await screen.findByText('Cliente Canhoto')).toBeTruthy();
    expect(screen.getByText(/NF-e 469/)).toBeTruthy();
    expect(screen.getByText(/Pedido PED-001/)).toBeTruthy();
    expect(screen.getByText(/Maria Recebedora/)).toBeTruthy();
    expect(screen.getByText(/pendente\(s\)/)).toBeTruthy();
    expect(screen.getByText('Ver foto')).toBeTruthy();
    // lista primeiro: formulário recolhido atrás do botão
    expect(screen.queryByLabelText('Status')).toBeNull();
    expect(screen.getByRole('button', { name: 'Novo canhoto' })).toBeTruthy();
  });

  it('registra canhoto recebido pelo formulário', async () => {
    render(<MemoryRouter><CanhotosPage /></MemoryRouter>);
    await screen.findByText('Cliente Canhoto');
    fireEvent.click(screen.getByRole('button', { name: 'Novo canhoto' }));
    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'RECEBIDO' } });
    fireEvent.change(screen.getByLabelText('Quem recebeu'), {
      target: { value: 'João Porteiro' },
    });
    fireEvent.click(screen.getByText('Salvar canhoto'));
    await waitFor(() => expect(canhotosService.create).toHaveBeenCalled());
    expect(vi.mocked(canhotosService.create).mock.calls[0][0]).toMatchObject({
      status: 'RECEBIDO', recebedor_nome: 'João Porteiro',
    });
  });

  it('não salva recebido sem recebedor', async () => {
    render(<MemoryRouter><CanhotosPage /></MemoryRouter>);
    await screen.findByText('Cliente Canhoto');
    fireEvent.click(screen.getByRole('button', { name: 'Novo canhoto' }));
    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'RECEBIDO' } });
    fireEvent.click(screen.getByText('Salvar canhoto'));
    expect(await screen.findByRole('alert')).toBeTruthy();
    expect(canhotosService.create).not.toHaveBeenCalled();
  });
});
