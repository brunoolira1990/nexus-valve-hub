import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import MotoristaPage from './MotoristaPage';
import { motoristaService } from '@/services/api/motorista';
import {
  lerRotaSalva,
  listarAvisos,
  listarRegistrosPendentes,
} from '@/services/api/motoristaOffline';
import type { ParadaRota } from '@/types/expedicao';

vi.mock('@/services/api/motorista', () => ({
  motoristaService: {
    rota: vi.fn(),
    opcoes: vi.fn(),
    acao: vi.fn(),
    concluir: vi.fn(),
    reordenar: vi.fn(),
    prepararMelhorRota: vi.fn(),
    documentos: vi.fn(),
    adicionarParada: vi.fn(),
    conferirCarga: vi.fn(),
    despesas: vi.fn(async () => ({
      eh_motorista: true, pedagios: [], abastecimentos: [],
      quilometragens: [], km_rodados: [],
      totais: {
        pedagios_valor: '0', pedagios_qtd: 0, abastecimentos_valor: '0',
        abastecimentos_qtd: 0, litros: '0', km_rodados_total: '0',
      },
    })),
    registrarPedagio: vi.fn(),
    registrarAbastecimento: vi.fn(),
    registrarQuilometragem: vi.fn(),
  },
  capturarGeo: vi.fn(async () => ({})),
}));

vi.mock('@/services/api/motoristaOffline', () => ({
  aoMudarRegistros: vi.fn(() => () => undefined),
  apagarDadosDeOutrosUsuarios: vi.fn(async () => undefined),
  atualizarParadaNaRotaSalva: vi.fn(async () => undefined),
  descartarRegistro: vi.fn(async () => undefined),
  guardarRota: vi.fn(async () => undefined),
  enviarRegistrosPendentes: vi.fn(async () => ({
    enviados: 0, restantes: 0, semInternet: false, conflitos: [],
  })),
  lerDespesasGuardadas: vi.fn(async () => null),
  lerDocumentosGuardados: vi.fn(async () => null),
  lerRotaSalva: vi.fn(async () => null),
  ligarEnvioAutomatico: vi.fn(() => () => undefined),
  listarAvisos: vi.fn(async () => []),
  listarRegistrosPendentes: vi.fn(async () => []),
  dispensarAviso: vi.fn(async () => undefined),
  semInternetAgora: vi.fn(() => false),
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
  endereco_completo: true,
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
    vi.mocked(lerRotaSalva).mockResolvedValue(null);
    vi.mocked(listarAvisos).mockResolvedValue([]);
    vi.mocked(listarRegistrosPendentes).mockResolvedValue([]);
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
    expect(screen.getByText('Adicionar parada')).toBeTruthy();
    expect(screen.getByText('Cadastrar motorista')).toBeTruthy();
  });

  it('motorista adiciona parada escolhendo a nota', async () => {
    vi.mocked(motoristaService.documentos).mockResolvedValue({
      notas: [{
        id: 9, numero: '9101', cliente_nome: 'Cliente Entrega',
        transportadora_nome: '', data: '2026-12-26',
        ja_na_rota: false, motorista_nome: '',
      }],
      pedidos_compra: [{
        id: 7, numero: 'PC-9', fornecedor_nome: 'Fornecedor Coleta',
        data: '2026-12-26', ja_na_rota: false, motorista_nome: '',
      }],
    });
    vi.mocked(motoristaService.adicionarParada).mockResolvedValue({ pendente: false });
    render(
      <MemoryRouter>
        <MotoristaPage />
      </MemoryRouter>,
    );
    fireEvent.click(await screen.findByText('Adicionar parada'));
    // Abas claras: Entregar abre com as notas; Coletar mostra os
    // pedidos de compra sem rolar a lista de notas.
    expect(await screen.findByText(/NF-e 9101/)).toBeTruthy();
    expect(screen.queryByText(/PC-9/)).toBeNull();
    fireEvent.click(screen.getByRole('tab', { name: /Coletar/ }));
    expect(await screen.findByText(/PC-9/)).toBeTruthy();
    expect(screen.getByText('Coletar no fornecedor')).toBeTruthy();
    fireEvent.click(screen.getByRole('tab', { name: /Entregar/ }));
    expect(await screen.findByText(/NF-e 9101/)).toBeTruthy();
    fireEvent.click(screen.getByText('Entregar no cliente'));
    expect(motoristaService.adicionarParada).toHaveBeenCalledWith(
      expect.objectContaining({
        documento_tipo: 'nfe', documento_id: 9, destino_tipo: 'CLIENTE',
      }),
    );
  });

  it('motorista confere a carga com divergência apontada', async () => {
    const paradaComItem: ParadaRota = {
      ...paradaBase,
      id: 3,
      eh_coleta: false,
      destino_tipo: 'CLIENTE',
      destino_nome: 'Cliente Entrega',
      itens_total: 1,
      itens_conferidos: 1,
      itens_motorista_conferidos: 0,
      divergencias: 0,
      conferencia_separacao: { conferidos: 1, total: 1, por_nome: 'Ana', em: null },
      conferencia_motorista: { conferidos: 0, total: 1, por_nome: '', em: null },
      itens: [{
        id: 31, descricao: 'Valvula esfera', quantidade_prevista: '4.000',
        quantidade_separada: '4.000', quantidade_motorista: '0.000',
        unidade: 'UN', lote_corrida: '', conferido: true,
        conferido_por_nome: 'Ana', conferido_em: null,
        divergencia_separacao_motivo: '', motorista_conferido: false,
        motorista_conferido_por_nome: '', motorista_conferido_em: null,
        divergencia_motorista_motivo: '',
      }],
    };
    vi.mocked(motoristaService.rota).mockResolvedValue({
      data: '2026-12-26', eh_motorista: true, motorista: 'Carlos',
      total_paradas: 1, concluidas: 0, pendentes: 1, coletas: 0,
      entregas: 1, paradas: [paradaComItem],
    });
    vi.mocked(motoristaService.conferirCarga).mockResolvedValue({ pendente: false });
    render(
      <MemoryRouter>
        <MotoristaPage />
      </MemoryRouter>,
    );
    fireEvent.click(await screen.findByText('Conferir carga'));
    const qtd = await screen.findByLabelText(/Quantidade conferida/);
    fireEvent.change(qtd, { target: { value: '3' } });
    const motivo = await screen.findByLabelText(/Motivo da divergência/);
    fireEvent.change(motivo, { target: { value: 'Faltou 1 caixa' } });
    fireEvent.click(screen.getByText('Registrar minha conferência'));
    expect(motoristaService.conferirCarga).toHaveBeenCalledWith(3, [{
      id: 31, quantidade_motorista: '3', divergencia_motivo: 'Faltou 1 caixa',
    }], 'Cliente Entrega', false);
  });

  it('gestor vê de quem é a parada e setas explicam quando não dá para mover', async () => {
    vi.mocked(motoristaService.rota).mockResolvedValue({
      data: '2026-12-26', eh_motorista: false, usuario_id: 99, motorista: '',
      total_paradas: 1, concluidas: 0, pendentes: 1, coletas: 0,
      entregas: 1,
      paradas: [{
        ...paradaBase, id: 5, eh_coleta: false, destino_tipo: 'CLIENTE',
        destino_nome: 'Cliente Rota', status: 'AGUARDANDO_SEPARACAO',
        status_label: 'Aguardando separação', motorista_usuario: 2,
        motorista_nome: 'Carlos Motorista', itens_total: 1,
        conferencia_separacao: { conferidos: 1, total: 1, por_nome: 'Carlos Motorista', em: null },
        conferencia_motorista: { conferidos: 0, total: 1, por_nome: '', em: null },
      }],
    });
    render(
      <MemoryRouter>
        <MotoristaPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText(/Parada de Carlos Motorista/)).toBeTruthy();
    expect(screen.getByText(/Conferência do motorista: 0\/1/)).toBeTruthy();
    expect(screen.getByText('Só uma parada')).toBeTruthy();
    expect((screen.getByLabelText('Subir parada') as HTMLButtonElement).disabled).toBe(true);
    expect((screen.getByLabelText('Descer parada') as HTMLButtonElement).disabled).toBe(true);
    // Conferir abre e o botão vira fechar (clique com retorno visível).
    fireEvent.click(screen.getByText('Conferir carga'));
    expect(await screen.findByText('Fechar conferência')).toBeTruthy();
  });

  it('documento que já está numa rota não pode ser adicionado de novo', async () => {
    vi.mocked(motoristaService.documentos).mockResolvedValue({
      notas: [{
        id: 9, numero: '9901', cliente_nome: 'Cliente Rota',
        transportadora_nome: '', data: '2026-12-26',
        ja_na_rota: true, motorista_nome: 'Carlos Motorista',
      }],
      pedidos_compra: [],
    });
    render(
      <MemoryRouter>
        <MotoristaPage />
      </MemoryRouter>,
    );
    fireEvent.click(await screen.findByText('Adicionar parada'));
    expect(await screen.findByText(/Já está na rota de Carlos Motorista/)).toBeTruthy();
    const botao = screen.getByText('Entregar no cliente') as HTMLButtonElement;
    expect(botao.disabled).toBe(true);
    fireEvent.click(botao);
    expect(motoristaService.adicionarParada).not.toHaveBeenCalled();
  });

  it('sem internet abre a rota salva e mostra registros aguardando', async () => {
    vi.mocked(motoristaService.rota).mockRejectedValue(new Error('Network Error'));
    vi.mocked(lerRotaSalva).mockResolvedValue({
      usuario_id: 2,
      data: '2026-12-25',
      salvo_em: '2026-12-25T11:12:00.000Z',
      rota: {
        data: '2026-12-25', eh_motorista: true, usuario_id: 2,
        motorista: 'Carlos', total_paradas: 1, concluidas: 0, pendentes: 1,
        coletas: 1, entregas: 0, paradas: [paradaBase],
      },
    });
    vi.mocked(listarRegistrosPendentes).mockResolvedValue([
      {
        chave: 'abc', usuario_id: 2, tipo: 'sair', rotulo: 'Saí',
        parada_id: 1, parada_nome: 'Fornecedor Coleta',
        criado_em: '2026-12-25T12:00:00.000Z', feito_sem_internet: true,
        payload: { acao: 'sair' }, tentativas: 0,
      },
      {
        chave: 'def', usuario_id: 2, tipo: 'ocorrencia', rotulo: 'Ocorrência',
        parada_id: 1, parada_nome: 'Fornecedor Coleta',
        criado_em: '2026-12-25T12:05:00.000Z', feito_sem_internet: true,
        payload: { acao: 'ocorrencia' }, tentativas: 1,
        erro: 'Motivo de teste',
      },
    ]);
    render(
      <MemoryRouter>
        <MotoristaPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText(/Sem internet — mostrando a rota salva neste aparelho/)).toBeTruthy();
    expect(screen.getByText('Fornecedor Coleta')).toBeTruthy();
    expect(screen.getByText(/2 registros aguardando internet/)).toBeTruthy();
    expect(screen.getByText(/Não foi aceito: Motivo de teste/)).toBeTruthy();
    expect(screen.getByText('Tentar de novo')).toBeTruthy();
  });

  it('ordenar pela melhor rota mostra antes/depois e só muda ao confirmar', async () => {
    const empresa = {
      id: 1, nome: 'Nexus Valvulas',
      endereco: 'R MIGUEL LANGONE, 341, ITAQUERA - SAO PAULO/SP - CEP 08215-330',
      endereco_completo: true, bairro: 'ITAQUERA', cidade: 'SAO PAULO',
      uf: 'SP', cep: '08215-330', latitude: '-23.5423',
      longitude: '-46.4712', fonte: 'bairro',
    };
    const longe = {
      ...paradaBase, id: 11, eh_coleta: false, destino_tipo: 'CLIENTE' as const,
      destino_nome: 'Cliente Santo Amaro', status: 'AGUARDANDO_SEPARACAO' as const,
      status_label: 'Aguardando separação', endereco: 'Av Santo Amaro, 1000 - Sao Paulo/SP',
      bairro: 'Santo Amaro', cidade: 'Sao Paulo',
      destino_latitude: '-23.6520', destino_longitude: '-46.7100',
      fonte_localizacao: 'endereco', rota_ordem: 1,
    };
    const perto = {
      ...paradaBase, id: 12, eh_coleta: false, destino_tipo: 'CLIENTE' as const,
      destino_nome: 'Cliente Tatuape', status: 'AGUARDANDO_SEPARACAO' as const,
      status_label: 'Aguardando separação', endereco: 'Rua Tuiuti, 500 - Sao Paulo/SP',
      bairro: 'Tatuape', cidade: 'Sao Paulo',
      destino_latitude: '-23.5400', destino_longitude: '-46.5750',
      fonte_localizacao: 'endereco', rota_ordem: 2,
    };
    vi.mocked(motoristaService.rota).mockResolvedValue({
      data: '2026-12-27', eh_motorista: true, usuario_id: 2,
      motorista: 'Carlos', total_paradas: 2, concluidas: 0, pendentes: 2,
      coletas: 0, entregas: 2, paradas: [longe, perto],
      empresa_saida: empresa,
    });
    vi.mocked(motoristaService.reordenar).mockResolvedValue({ pendente: false });
    render(
      <MemoryRouter>
        <MotoristaPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText(/Saída e volta:/)).toBeTruthy();
    const navegar = screen.getByText('Navegar pela rota').closest('a');
    expect(decodeURIComponent(navegar?.getAttribute('href') || ''))
      .toContain('origin=Nexus Valvulas - R MIGUEL LANGONE, 341');
    expect(decodeURIComponent(navegar?.getAttribute('href') || ''))
      .toContain('destination=Nexus Valvulas - R MIGUEL LANGONE, 341');
    fireEvent.click(screen.getByText('Ordenar pela melhor rota'));
    expect(await screen.findByText('Melhor rota sugerida')).toBeTruthy();
    expect(screen.getByText('Ordem de agora')).toBeTruthy();
    expect(screen.getByText('Ordem sugerida')).toBeTruthy();
    expect(screen.getByText(/Cerca de .* km no giro completo/)).toBeTruthy();
    // Nada muda antes de confirmar.
    expect(motoristaService.reordenar).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText('Usar esta ordem'));
    expect(motoristaService.reordenar).toHaveBeenCalledWith([12, 11]);
    expect(await screen.findByText('Voltar à ordem anterior')).toBeTruthy();
  });
});
