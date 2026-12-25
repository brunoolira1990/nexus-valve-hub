import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import MotoristaPage from './MotoristaPage';
import { motoristaService } from '@/services/api/motorista';
import type { ParadaRota } from '@/types/expedicao';

vi.mock('@/services/api/motorista', () => ({
  motoristaService: {
    rota: vi.fn(),
    opcoes: vi.fn(),
    acao: vi.fn(),
    concluir: vi.fn(),
    reordenar: vi.fn(),
  },
  capturarGeo: vi.fn(async () => ({})),
}));

const paradaBase: ParadaRota = {
  id: 1,
  codigo: 'EXP-001',
  empresa_id: 1,
  empresa_nome: 'Nexus',
  status: 'AGUARDANDO_RETIRADA_FORNECEDOR',
  status_label: 'Aguardando retirada fornecedor',
  destino_tipo: 'FORNECEDOR',
  eh_coleta: true,
  destino_nome: 'Fornecedor Coleta',
  endereco: 'Rua C, 30 - Osasco/SP',
  cidade: 'Osasco',
  uf: 'SP',
  cep: '',
  telefone: '',
  contato: '',
  cliente_nome: '',
  fornecedor_nome: 'Fornecedor Coleta',
  transportadora_nome: '',
  motorista_usuario: 2,
  motorista_nome: 'Carlos',
  placa_veiculo: '',
  volumes: 0,
  peso_bruto: null,
  rota_data: '2026-12-25',
  rota_ordem: 1,
  saiu_em: null,
  chegou_em: null,
  data_hora_entrega_real: null,
  pedido_compra_numero: 'PC-1',
  pedido_venda_numero: '',
  nfe_saida_numero: '',
  nfe_entregue_em: null,
  observacoes: '',
  ocorrencia_descricao: '',
  itens_total: 0,
  itens_conferidos: 0,
  itens: [],
};

describe('Rota do motorista (Onda 2, Expedição)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(motoristaService.opcoes).mockResolvedValue([]);
    vi.mocked(motoristaService.rota).mockResolvedValue({
      data: '2026-12-25',
      motorista: 'Carlos',
      total_paradas: 2,
      concluidas: 0,
      pendentes: 2,
      coletas: 1,
      entregas: 1,
      paradas: [
        paradaBase,
        {
          ...paradaBase,
          id: 2,
          codigo: 'EXP-002',
          status: 'AGUARDANDO_SEPARACAO',
          status_label: 'Aguardando separação',
          destino_tipo: 'TRANSPORTADORA',
          eh_coleta: false,
          destino_nome: 'Transp Rota',
          endereco: 'Av B, 20 - Guarulhos/SP',
          pedido_compra_numero: '',
          nfe_saida_numero: '9001',
          rota_ordem: 2,
        },
      ],
    });
  });

  it('mostra coleta com pedido de compra e entrega na transportadora com NF-e', async () => {
    render(
      <MemoryRouter>
        <MotoristaPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Fornecedor Coleta')).toBeTruthy();
    expect(screen.getByText(/Coleta no fornecedor/)).toBeTruthy();
    expect(screen.getByText(/Pedido de compra PC-1/)).toBeTruthy();
    expect(screen.getByText('Transp Rota')).toBeTruthy();
    expect(screen.getByText(/Entrega na transportadora/)).toBeTruthy();
    expect(screen.getByText(/NF-e 9001/)).toBeTruthy();
    expect(screen.getByText('Coletar e assinar')).toBeTruthy();
    expect(screen.getByText('Entregar e assinar')).toBeTruthy();
    expect(screen.getAllByText('Navegar')).toHaveLength(2);
  });
});
