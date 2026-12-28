import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import PedidoRepresentacaoDetalhePage from '@/pages/representacao/PedidoRepresentacaoDetalhePage';

const getByIdMock = vi.fn();
const timelineMock = vi.fn();
const createMock = vi.fn();
const enviarMock = vi.fn();
const confirmarMock = vi.fn();
const representadasSearchMock = vi.fn();
const clientesSearchMock = vi.fn();

vi.mock('@/services/api/representacao', () => ({
  representadasService: {
    search: (...args: unknown[]) => representadasSearchMock(...args),
  },
  pedidosRepresentacaoService: {
    getById: (...args: unknown[]) => getByIdMock(...args),
    timeline: (...args: unknown[]) => timelineMock(...args),
    create: (...args: unknown[]) => createMock(...args),
    update: vi.fn(),
    enviar: (...args: unknown[]) => enviarMock(...args),
    confirmar: (...args: unknown[]) => confirmarMock(...args),
    cancelar: vi.fn(),
    encerrar: vi.fn(),
    downloadPdf: vi.fn(),
  },
}));

vi.mock('@/services/api/empresas', () => ({
  empresasService: {
    getAll: vi.fn().mockResolvedValue([
      { id: 1, razao_social: 'Prestadora Teste LTDA', cnpj: '11222333000181' },
    ]),
  },
}));

vi.mock('@/services/api/clientes', () => ({
  clientesService: {
    search: (...args: unknown[]) => clientesSearchMock(...args),
  },
}));

vi.mock('@/services/api/auditoria', () => ({
  auditoriaService: {
    historicoObjeto: vi.fn().mockResolvedValue({ count: 0, next: null, previous: null, results: [] }),
  },
}));

describe('PedidoRepresentacaoDetalhePage', () => {
  beforeEach(() => {
    getByIdMock.mockReset();
    timelineMock.mockReset();
    createMock.mockReset();
    enviarMock.mockReset();
    confirmarMock.mockReset();
    representadasSearchMock.mockReset();
    clientesSearchMock.mockReset();
    timelineMock.mockResolvedValue([]);
  });

  it('usa busca padrão AsyncAutocomplete para Representada e Cliente com atalhos para cadastro', async () => {
    clientesSearchMock.mockResolvedValue([]);
    render(
      <MemoryRouter initialEntries={['/representacao/pedidos/novo']}>
        <Routes>
          <Route path="/representacao/pedidos/novo" element={<PedidoRepresentacaoDetalhePage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(
      await screen.findByPlaceholderText(/Buscar empresa por nome ou CNPJ/i),
    ).toBeInTheDocument();
    expect(
      screen.getByPlaceholderText(/Buscar representada por nome ou CNPJ/i),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('link', { name: /Cadastrar nova representada/i }),
    ).toHaveAttribute('href', '/representacao/representadas/nova');

    // Seção opcional de detalhes comerciais inicia recolhida e abre sob demanda
    expect(screen.queryByLabelText(/Previsão de Faturamento/i)).not.toBeInTheDocument();
    fireEvent.click(
      screen.getByRole('button', { name: /Detalhes comerciais e observações/i }),
    );
    expect(await screen.findByLabelText(/Previsão de Faturamento/i)).toBeInTheDocument();

    // Comissão diferenciada começa recolhida para não espremer a grade de itens
    expect(screen.queryByPlaceholderText(/Ex\.: acordo comercial específico aprovado/i)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Comissão diferenciada do item 1/i }));
    expect(
      await screen.findByPlaceholderText(/Ex\.: acordo comercial específico aprovado/i),
    ).toBeInTheDocument();

    const inputCliente = screen.getByPlaceholderText(/Buscar cliente comprador por nome ou CNPJ/i);
    expect(screen.getByRole('link', { name: /Cadastrar novo cliente/i })).toHaveAttribute(
      'href',
      '/clientes/novo',
    );

    fireEvent.focus(inputCliente);
    fireEvent.change(inputCliente, { target: { value: 'Cliente Novo' } });

    expect(await screen.findByText('Nenhum cliente encontrado.')).toBeInTheDocument();
    expect(
      screen.getByRole('link', { name: /Não encontrou\? Cadastrar novo cliente/i }),
    ).toHaveAttribute('href', '/clientes/novo');
  });

  it('exibe pipeline, tomador da NFS-e separado do cliente comprador e dispara ação Enviar', async () => {
    getByIdMock.mockResolvedValue({
      id: 33,
      numero: 'PR-20260502-0001',
      empresa: 1,
      representada: 10,
      representada_nome: 'Fabricante Alfa LTDA',
      representada_cnpj: '04252011000110',
      contrato_versao: 101,
      contrato_numero: 'CTR-20260101-0001',
      contrato_versao_numero: 1,
      cliente: 50,
      cliente_nome: 'Comprador Final LTDA',
      cliente_cnpj: '40688134000161',
      vendedor: null,
      colaborador_responsavel: null,
      numero_pedido_cliente: 'OC-100',
      numero_pedido_representada: '',
      data_emissao: '2026-05-02',
      previsao_faturamento: null,
      condicao_pagamento_texto: '30 dias',
      valor_total_estimado: '2000.00',
      valor_faturado_acumulado: '0.00',
      valor_cancelado_devolvido: '0.00',
      status: 'RASCUNHO',
      status_label: 'Rascunho',
      pode_editar: true,
      motivo_cancelamento: '',
      observacoes: '',
      itens: [
        {
          id: 1,
          ordem: 1,
          codigo_item_representada: 'V-50',
          descricao: 'Válvula Industrial DN50',
          ncm: '84818095',
          unidade: 'UN',
          quantidade: '2',
          valor_unitario: '1000',
          desconto_percentual: '0',
          valor_total: '2000.00',
          aliquota_comissao_override: null,
          justificativa_override_comissao: '',
          observacoes: '',
        },
      ],
      tomador_nfse_contrato: {
        modo: 'REPRESENTADA',
        origem: 'EMPRESA_REPRESENTADA',
        razao_social: 'Fabricante Alfa LTDA',
        cnpj: '04252011000110',
      },
    });
    enviarMock.mockResolvedValue({ id: 33, status: 'ENVIADO_REPRESENTADA' });

    render(
      <MemoryRouter initialEntries={['/representacao/pedidos/33']}>
        <Routes>
          <Route path="/representacao/pedidos/:id" element={<PedidoRepresentacaoDetalhePage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByTestId('status-pipeline')).toBeInTheDocument();
    expect(screen.getByText(/Tomador da NFS-e de comissão:/i)).toBeInTheDocument();
    expect(screen.getByText(/distinto do cliente final comprador/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Enviar à representada/i }));
    await waitFor(() => expect(enviarMock).toHaveBeenCalledWith(33));
  });

  it('bloqueia edição quando pedido está CONFIRMADO', async () => {
    getByIdMock.mockResolvedValue({
      id: 34,
      numero: 'PR-20260502-0002',
      empresa: 1,
      representada: 10,
      representada_nome: 'Fabricante Alfa LTDA',
      representada_cnpj: '04252011000110',
      contrato_versao: 101,
      cliente: 50,
      cliente_nome: 'Comprador Final LTDA',
      cliente_cnpj: '40688134000161',
      vendedor: null,
      colaborador_responsavel: null,
      numero_pedido_cliente: '',
      numero_pedido_representada: 'REP-99',
      data_emissao: '2026-05-02',
      previsao_faturamento: null,
      condicao_pagamento_texto: '',
      valor_total_estimado: '1000.00',
      valor_faturado_acumulado: '0.00',
      valor_cancelado_devolvido: '0.00',
      status: 'CONFIRMADO',
      status_label: 'Confirmado',
      pode_editar: false,
      motivo_cancelamento: '',
      observacoes: '',
      itens: [
        {
          id: 2,
          ordem: 1,
          codigo_item_representada: 'V-80',
          descricao: 'Válvula DN80',
          ncm: '',
          unidade: 'UN',
          quantidade: '1',
          valor_unitario: '1000',
          desconto_percentual: '0',
          aliquota_comissao_override: null,
          justificativa_override_comissao: '',
          observacoes: '',
        },
      ],
      tomador_nfse_contrato: null,
    });

    render(
      <MemoryRouter initialEntries={['/representacao/pedidos/34']}>
        <Routes>
          <Route path="/representacao/pedidos/:id" element={<PedidoRepresentacaoDetalhePage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/PR-20260502-0002/i)).toBeInTheDocument();
    expect(
      screen.getByPlaceholderText(/Buscar cliente comprador por nome ou CNPJ/i),
    ).toBeDisabled();
    expect(screen.queryByRole('button', { name: /Salvar pedido/i })).not.toBeInTheDocument();
  });
});
