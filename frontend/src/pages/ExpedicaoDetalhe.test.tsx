import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import ExpedicaoDetalhe from './ExpedicaoDetalhe';
import { expedicaoService } from '@/services/api/expedicao';
import type {
  ExpedicaoEvento,
  ExpedicaoItem,
  ExpedicaoPrefillOrigem,
  ItemExpedicao,
} from '@/types/expedicao';

vi.mock('@/components/layout/Chatter', () => ({
  Chatter: ({ entityType, entityId }: { entityType: string; entityId: number | null }) => (
    <div data-testid="expedicao-chatter-mock">
      Chatter {entityType} #{entityId ?? 'novo'}
    </div>
  ),
}));

vi.mock('@/lib/downloadBlobFile', () => ({
  PopupBlockedError: class PopupBlockedError extends Error {},
  visualizarPdfEmNovaAba: vi.fn(async (fn: () => Promise<Blob>) => {
    await fn();
  }),
}));

vi.mock('@/services/api/expedicao', () => ({
  expedicaoService: {
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    delete: vi.fn(),
    alterarStatus: vi.fn(),
    cancelar: vi.fn(),
    etiquetasPdf: vi.fn(),
    sincronizarNumeracaoNfe: vi.fn(),
    romaneioPdf: vi.fn(),
    registrarCanhoto: vi.fn(),
    canhotoArquivoBlob: vi.fn(),
    eventos: vi.fn(),
    preencherOrigem: vi.fn(),
    opcoesVinculos: vi.fn(),
    listarItens: vi.fn(),
    adicionarItem: vi.fn(),
    atualizarItem: vi.fn(),
    removerItem: vi.fn(),
    carregarItensOrigem: vi.fn(),
    conferirTodosItens: vi.fn(),
  },
}));

vi.mock('@/services/api/clientes', () => ({
  clientesService: { search: vi.fn().mockResolvedValue([]) },
}));
vi.mock('@/services/api/fornecedores', () => ({
  fornecedoresService: { search: vi.fn().mockResolvedValue([]) },
}));
vi.mock('@/services/api/transportadoras', () => ({
  transportadorasService: { search: vi.fn().mockResolvedValue([]) },
}));

const expDetalheMock: ExpedicaoItem = {
  id: 41,
  codigo: 'EXP-20261207-0041',
  tipo_operacao: 'ESTOQUE_PROPRIO',
  tipo_operacao_label: 'Estoque próprio',
  status: 'RASCUNHO',
  status_label: 'Rascunho',
  transicoes_permitidas: ['AGUARDANDO_SEPARACAO', 'MOTORISTA_ENVIADO', 'EM_TRANSITO', 'OCORRENCIA', 'CANCELADO'],
  cliente: 10,
  cliente_nome: 'Refinaria Sul S/A',
  fornecedor: null,
  fornecedor_nome: '',
  transportadora: 7,
  transportadora_nome: 'TransValve Ltda',
  motorista_nome: 'Carlos',
  motorista_documento: '',
  telefone_motorista: '',
  placa_veiculo: 'BRA2E19',
  volumes: 4,
  peso_bruto: '250.000',
  peso_liquido: '230.000',
  data_prevista_retirada: '2026-12-08',
  data_prevista_entrega: '2026-12-10',
  data_hora_retirada_real: null,
  data_hora_entrega_real: null,
  observacoes: 'Entrega programada',
  ocorrencia_descricao: '',
  pedido_venda: 12,
  pedido_venda_numero: 'PV-20261207-0012',
  pedido_cliente_numero: 'OC-CLI-7788',
  pedido_compra: null,
  pedido_compra_numero: '',
  faturamento: 3,
  faturamento_numero: 'FAT-0003',
  nfe_saida: 88,
  nfe_saida_numero: '000410',
  nfe_saida_chave_acesso: '',
  nfe_saida_status: 'RASCUNHO',
  nfe_saida_autorizada: false,
  nfe_saida_numeracao_volumes: '',
  nfe_saida_modalidade_frete: '0',
  alocacao_atendimento: null,
  nfe_entrada: null,
  nfe_entrada_numero: '',
  cte_entrada: null,
  cte_entrada_numero: '',
  criado_em: '2026-12-07T10:00:00Z',
  atualizado_em: '2026-12-07T10:00:00Z',
};

const prefillMock: ExpedicaoPrefillOrigem = {
  tipo_operacao_sugerido: 'ESTOQUE_PROPRIO',
  cliente: 10,
  cliente_nome: 'Refinaria Sul S/A',
  fornecedor: null,
  fornecedor_nome: '',
  transportadora: 7,
  transportadora_nome: 'TransValve Ltda',
  placa_veiculo: 'BRA2E19',
  volumes: 4,
  peso_bruto: '250.000',
  peso_liquido: '230.000',
  pedido_venda: 12,
  pedido_venda_numero: 'PV-20261207-0012',
  pedido_compra: null,
  pedido_compra_numero: '',
  faturamento: 3,
  faturamento_numero: 'FAT-0003',
  nfe_saida: 88,
  nfe_saida_numero: '000410',
  alocacao_atendimento: null,
  nfe_entrada: null,
  nfe_entrada_numero: '',
  cte_entrada: null,
  cte_entrada_numero: '',
  pedido_cliente_numero: 'OC-CLI-7788',
  expedicoes_existentes: [
    { id: 5, codigo: 'EXP-20261206-0005', status: 'EM_TRANSITO', status_label: 'Em trânsito' },
  ],
};

const eventosMock: ExpedicaoEvento[] = [
  {
    id: 1,
    expedicao_id: 41,
    tipo: 'CRIADA',
    tipo_label: 'Expedição criada',
    status_anterior: '',
    status_novo: 'RASCUNHO',
    descricao: 'Expedição EXP-20261207-0041 criada.',
    dados: {},
    usuario_id: 1,
    usuario_nome: 'Lucas Logística',
    criado_em: '2026-12-07T10:00:00Z',
  },
];

const itemPendenteMock: ItemExpedicao = {
  id: 301,
  expedicao_id: 41,
  produto: 50,
  item_nf_saida: 700,
  item_pedido_venda: null,
  alocacao_atendimento: null,
  codigo_produto: 'VG-400-150-WCB',
  descricao: 'Válvula Gaveta 4" 150# WCB',
  unidade: 'UN',
  lote_corrida: 'COR-2026-9981',
  pedido_cliente_numero: 'OC-CLI-7788',
  pedido_cliente_item: '00010',
  quantidade_prevista: '4.000',
  quantidade_separada: '0.000',
  conferido: false,
  conferido_em: null,
  conferido_por_id: null,
  conferido_por_nome: '',
  observacao: '',
  criado_em: '2026-12-07T10:05:00Z',
  atualizado_em: '2026-12-07T10:05:00Z',
};

const itemConferidoMock: ItemExpedicao = {
  ...itemPendenteMock,
  quantidade_separada: '4.000',
  conferido: true,
  conferido_em: '2026-12-07T10:15:00Z',
  conferido_por_id: 1,
  conferido_por_nome: 'Ana Conferente',
};

function LocationProbe() {
  const loc = useLocation();
  return <div data-testid="detalhe-location">{`${loc.pathname}${loc.search}`}</div>;
}

function renderDetalhe(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <LocationProbe />
      <Routes>
        <Route path="/expedicao/nova" element={<ExpedicaoDetalhe />} />
        <Route path="/expedicao/:id" element={<ExpedicaoDetalhe />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('ExpedicaoDetalhe page (Fase 1B.2)', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(expedicaoService.preencherOrigem).mockResolvedValue(prefillMock);
    vi.mocked(expedicaoService.getById).mockResolvedValue(expDetalheMock);
    vi.mocked(expedicaoService.eventos).mockResolvedValue({
      count: eventosMock.length,
      page: 1,
      page_size: 50,
      total_pages: 1,
      next: null,
      previous: null,
      results: eventosMock,
    });
    vi.mocked(expedicaoService.create).mockResolvedValue({ ...expDetalheMock, id: 99, codigo: 'EXP-20261207-0099' });
    vi.mocked(expedicaoService.alterarStatus).mockResolvedValue({
      ...expDetalheMock,
      status: 'AGUARDANDO_SEPARACAO',
      status_label: 'Aguardando separação',
    });
    vi.mocked(expedicaoService.listarItens).mockResolvedValue({
      results: [],
      resumo: { total: 0, conferidos: 0, pendentes: 0, pronto_para_transito: true },
    });
    vi.mocked(expedicaoService.carregarItensOrigem).mockResolvedValue({
      origem: 'nfe_saida',
      criados: 1,
      ignorados: 0,
      total_itens: 1,
      results: [itemPendenteMock],
      resumo: { total: 1, conferidos: 0, pendentes: 1, pronto_para_transito: false },
    });
    vi.mocked(expedicaoService.atualizarItem).mockResolvedValue(itemConferidoMock);
    vi.mocked(expedicaoService.adicionarItem).mockResolvedValue({
      ...itemPendenteMock,
      id: 302,
      descricao: 'Kit Parafusos',
      quantidade_prevista: '2',
      conferido: false,
    });
    vi.mocked(expedicaoService.romaneioPdf).mockResolvedValue(new Blob(['%PDF-1.4'], { type: 'application/pdf' }));
    vi.mocked(expedicaoService.sincronizarNumeracaoNfe).mockResolvedValue({
      ...expDetalheMock,
      nfe_saida_numeracao_volumes: 'EXP-20261207-0041',
    });
    vi.mocked(expedicaoService.registrarCanhoto).mockResolvedValue({
      ...expDetalheMock,
      recebedor_nome: 'Marcos Portaria',
      recebedor_documento: '12.345.678-9',
      canhoto_observacao: 'Recebido sem avarias',
      canhoto_registrado_em: '2026-12-07T14:30:00Z',
      canhoto_arquivo_nome: 'comprovante.pdf',
      possui_canhoto: true,
    });
  });

  afterEach(cleanup);

  it('rejeita identificador invalido sem chamar getById', async () => {
    renderDetalhe('/expedicao/invalido');

    expect(await screen.findByRole('alert')).toHaveTextContent('Identificador de expedição inválido.');
    expect(expedicaoService.getById).not.toHaveBeenCalled();
  });

  it('pre-preenche /expedicao/nova?nfe_saida_id=88, exibe xPed somente leitura e redireciona ao criar', async () => {
    renderDetalhe('/expedicao/nova?nfe_saida_id=88');

    await waitFor(() => {
      expect(expedicaoService.preencherOrigem).toHaveBeenCalledWith({
        nfe_saida_id: 88,
        pedido_venda_id: undefined,
        alocacao_atendimento_id: undefined,
      });
    });

    expect(await screen.findByTestId('expedicao-xped-readonly')).toHaveTextContent('OC-CLI-7788');
    expect(screen.getByRole('link', { name: /EXP-20261206-0005/i })).toHaveAttribute('href', '/expedicao/5');
    expect(screen.getByLabelText('Placa do veículo')).toHaveValue('BRA2E19');
    expect(screen.getByLabelText('Volumes')).toHaveValue(4);

    fireEvent.click(screen.getByRole('button', { name: /Salvar/i }));

    await waitFor(() => {
      expect(expedicaoService.create).toHaveBeenCalledWith(
        expect.objectContaining({
          cliente: 10,
          transportadora: 7,
          pedido_venda: 12,
          faturamento: 3,
          nfe_saida: 88,
          placa_veiculo: 'BRA2E19',
          volumes: 4,
        }),
      );
    });
    expect(await screen.findByTestId('detalhe-location')).toHaveTextContent('/expedicao/99');
  });

  it('carrega detalhe /expedicao/41 com timeline de eventos e aplica transicao inline de status', async () => {
    renderDetalhe('/expedicao/41');

    expect(await screen.findByText('Expedição EXP-20261207-0041')).toBeInTheDocument();
    expect(screen.getByTestId('expedicao-xped-readonly')).toHaveTextContent('OC-CLI-7788');
    expect(await screen.findByText('Expedição EXP-20261207-0041 criada.')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Aplicar status/i }));

    await waitFor(() => {
      expect(expedicaoService.alterarStatus).toHaveBeenCalledWith(41, {
        status: 'AGUARDANDO_SEPARACAO',
        ocorrencia_descricao: undefined,
      });
    });
  });

  it('carrega itens da NF-e inline, confere item e adiciona item manual (Fase 1B.3)', async () => {
    renderDetalhe('/expedicao/41');

    expect(await screen.findByText('Itens e as duas conferências')).toBeInTheDocument();
    expect(screen.getByTestId('expedicao-itens-resumo')).toHaveTextContent('0/0 conferido(s)');

    // 1) Carrega itens da NF-e vinculada
    fireEvent.click(screen.getByRole('button', { name: /Carregar itens da NF-e/i }));
    await waitFor(() => {
      expect(expedicaoService.carregarItensOrigem).toHaveBeenCalledWith(41, { origem: 'nfe_saida' });
    });
    expect(await screen.findByText('Válvula Gaveta 4" 150# WCB')).toBeInTheDocument();
    expect(screen.getByTestId('expedicao-itens-resumo')).toHaveTextContent('0/1 conferido(s)');
    expect(screen.getByText(/1 pendente\(s\) · bloqueia Em trânsito/i)).toBeInTheDocument();

    // 2) Confere o item (auto-preenche quantidade prevista quando separada era 0)
    fireEvent.click(screen.getByRole('button', { name: /^Conferir$/i }));
    await waitFor(() => {
      expect(expedicaoService.atualizarItem).toHaveBeenCalledWith(41, 301, {
        quantidade_separada: '4.000',
        lote_corrida: 'COR-2026-9981',
        conferido: true,
        divergencia_separacao_motivo: '',
      });
    });
    expect(await screen.findByTestId('expedicao-itens-resumo')).toHaveTextContent('1/1 conferido(s)');
    expect(screen.getByText('Pronto para Em trânsito')).toBeInTheDocument();

    // 3) Adiciona item manual inline
    fireEvent.change(screen.getByLabelText('Descrição do novo item'), { target: { value: 'Kit Parafusos' } });
    fireEvent.change(screen.getByLabelText('Quantidade prevista do novo item'), { target: { value: '2' } });
    fireEvent.click(screen.getByRole('button', { name: /Adicionar item/i }));
    await waitFor(() => {
      expect(expedicaoService.adicionarItem).toHaveBeenCalledWith(41, {
        descricao: 'Kit Parafusos',
        quantidade_prevista: '2',
        unidade: 'UN',
        lote_corrida: '',
      });
    });
    expect(await screen.findByText('Kit Parafusos')).toBeInTheDocument();
  });

  it('gera Romaneio PDF e registra Canhoto inline (Fase 1B.4)', async () => {
    renderDetalhe('/expedicao/41');

    expect(await screen.findByText('Canhoto / Comprovante de Entrega')).toBeInTheDocument();
    expect(screen.getByTestId('expedicao-canhoto-status')).toHaveTextContent('Aguardando canhoto');

    fireEvent.click(screen.getByRole('button', { name: /Romaneio PDF/i }));
    await waitFor(() => {
      expect(expedicaoService.romaneioPdf).toHaveBeenCalledWith(41);
    });

    fireEvent.change(screen.getByLabelText('Nome do recebedor'), { target: { value: 'Marcos Portaria' } });
    fireEvent.change(screen.getByLabelText('Documento do recebedor'), { target: { value: '12.345.678-9' } });
    fireEvent.change(screen.getByLabelText('Observação do canhoto'), { target: { value: 'Recebido sem avarias' } });
    fireEvent.click(screen.getByRole('button', { name: /Registrar canhoto/i }));

    await waitFor(() => {
      expect(expedicaoService.registrarCanhoto).toHaveBeenCalledWith(
        41,
        expect.objectContaining({
          recebedor_nome: 'Marcos Portaria',
          recebedor_documento: '12.345.678-9',
          canhoto_observacao: 'Recebido sem avarias',
          marcar_entregue: false,
        }),
      );
    });

    expect(await screen.findByTestId('expedicao-canhoto-status')).toHaveTextContent(/Canhoto registrado/i);
    expect(screen.getByRole('button', { name: /Ver comprovante \(comprovante\.pdf\)/i })).toBeInTheDocument();
    expect(screen.getByTestId('expedicao-chatter-mock')).toHaveTextContent('Chatter expedicao #41');
  });

  it('exibe resumo read-only da NF-e, return_to e sincroniza codigo EXP em nVol de rascunho', async () => {
    renderDetalhe('/expedicao/41?return_to=%2Fnfe-saida%2F88%2Fconferencia');

    expect(await screen.findByRole('link', { name: /Voltar para NF-e/i })).toHaveAttribute(
      'href',
      '/nfe-saida/88/conferencia',
    );
    expect(screen.getByTestId('expedicao-nfe-resumo')).toHaveTextContent('NF-e de Saída nº 000410');

    fireEvent.click(screen.getByRole('button', { name: /Aplicar EXP-20261207-0041 em nVol da NF-e/i }));
    await waitFor(() => {
      expect(expedicaoService.sincronizarNumeracaoNfe).toHaveBeenCalledWith(41);
    });
    expect(await screen.findByTestId('expedicao-nfe-nvol-readonly')).toHaveTextContent('EXP-20261207-0041');
  });
});
