import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import ContratoDetalhePage from '@/pages/representacao/ContratoDetalhePage';

const getByIdMock = vi.fn();
const ativarMock = vi.fn();

vi.mock('@/services/api/representacao', () => ({
  representadasService: {
    search: vi.fn().mockResolvedValue([
      { id: 10, razao_social: 'Representada Teste LTDA', cnpj: '04252011000110', ativo: true },
    ]),
  },
  contratosRepresentacaoService: {
    getById: (...args: unknown[]) => getByIdMock(...args),
    create: vi.fn(),
    update: vi.fn(),
    criarNovaVersao: vi.fn(),
  },
  contratoVersoesService: {
    update: vi.fn(),
    ativar: (...args: unknown[]) => ativarMock(...args),
    encerrar: vi.fn(),
  },
  faixasComissaoService: {
    create: vi.fn(),
    delete: vi.fn(),
  },
}));

vi.mock('@/services/api/empresas', () => ({
  empresasService: {
    getAll: vi.fn().mockResolvedValue([
      { id: 1, razao_social: 'Prestadora Teste LTDA', cnpj: '11222333000181' },
    ]),
  },
}));

vi.mock('@/services/api/auditoria', () => ({
  auditoriaService: {
    historicoObjeto: vi.fn().mockResolvedValue({ count: 0, next: null, previous: null, results: [] }),
  },
}));

describe('ContratoDetalhePage — Tomador NFS-e explícito e imutabilidade', () => {
  beforeEach(() => {
    getByIdMock.mockReset();
    ativarMock.mockReset();
  });

  it('exibe tomador explícito da NFS-e em rascunho e permite alternar para tomador customizado', async () => {
    getByIdMock.mockResolvedValue({
      id: 7,
      numero: 'CTR-20261202-0001',
      empresa: 1,
      empresa_nome: 'Prestadora Teste LTDA',
      representada: 10,
      representada_nome: 'Representada Teste LTDA',
      representada_cnpj: '04252011000110',
      titulo: 'Contrato Geral',
      status: 'RASCUNHO',
      status_label: 'Rascunho',
      observacoes: '',
      versoes: [
        {
          id: 101,
          contrato: 7,
          versao: 1,
          vigencia_inicio: '2026-01-01',
          vigencia_fim: null,
          status: 'RASCUNHO',
          status_label: 'Rascunho',
          eh_editavel: true,
          tomador_nfse_modo: 'REPRESENTADA',
          tomador_custom_razao_social: '',
          tomador_custom_cnpj: '',
          tomador_custom_im: '',
          tomador_custom_email_fiscal: '',
          tomador_custom_endereco_json: {},
          tomador_custom_cliente_erp: null,
          tomador_nfse_resolvido: {
            modo: 'REPRESENTADA',
            origem: 'EMPRESA_REPRESENTADA',
            razao_social: 'Representada Teste LTDA',
            cnpj: '04252011000110',
          },
          tipo_fato_gerador: 'FATURAMENTO',
          referencia_vigencia_regra: 'DATA_FATURAMENTO',
          base_calculo_comissao: 'VALOR_PRODUTOS',
          aliquota_comissao_padrao: '4.0000',
          incluir_ipi: false,
          incluir_icms_st: false,
          incluir_frete: false,
          incluir_seguro: false,
          incluir_outras_despesas: false,
          abater_desconto: false,
          abater_icms: false,
          abater_pis_cofins: false,
          abater_ibs_cbs: false,
          periodicidade_fechamento: 'MENSAL',
          dia_corte_fechamento: 31,
          dia_fechamento: null,
          tipo_regra_vencimento: '',
          prazo_vencimento_dias: null,
          dia_fixo_pagamento: null,
          ajustar_dia_util: false,
          regra_calendario_json: {},
          regra_estorno_devolucao: '',
          regra_cancelamento_pos_fechamento: '',
          exige_nfse_para_pagamento: true,
          regras_extras_json: {},
          observacoes: '',
          faixas_comissao: [],
        },
      ],
    });
    ativarMock.mockResolvedValue({ id: 101, status: 'VIGENTE' });

    render(
      <MemoryRouter initialEntries={['/representacao/contratos/7']}>
        <Routes>
          <Route path="/representacao/contratos/:id" element={<ContratoDetalhePage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(
      await screen.findByText(/Tomador do Serviço na NFS-e de Comissão/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/Tomador efetivo resolvido:/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Tomador da NFS-e/i), {
      target: { value: 'TOMADOR_CONTRATUAL_CUSTOMIZADO' },
    });

    expect(await screen.findByLabelText(/Razão Social do Tomador/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/CNPJ do Tomador/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Ativar versão/i }));
    // Confirmação em seção dedicada (Lote 4), sem janela nativa.
    fireEvent.click(await screen.findByRole('button', { name: /Ativar versão v1/i }));
    await waitFor(() => expect(ativarMock).toHaveBeenCalledWith(101, true));
  });

  it('trava edição quando versão já está VIGENTE', async () => {
    getByIdMock.mockResolvedValue({
      id: 8,
      numero: 'CTR-20261202-0002',
      empresa: 1,
      representada: 10,
      titulo: 'Contrato Congelado',
      status: 'ATIVO',
      status_label: 'Ativo',
      observacoes: '',
      versoes: [
        {
          id: 202,
          contrato: 8,
          versao: 1,
          vigencia_inicio: '2026-01-01',
          vigencia_fim: null,
          status: 'VIGENTE',
          status_label: 'Vigente',
          eh_editavel: false,
          tomador_nfse_modo: 'REPRESENTADA',
          tomador_custom_razao_social: '',
          tomador_custom_cnpj: '',
          tomador_custom_im: '',
          tomador_custom_email_fiscal: '',
          tomador_custom_endereco_json: {},
          tomador_custom_cliente_erp: null,
          tipo_fato_gerador: 'FATURAMENTO',
          referencia_vigencia_regra: 'DATA_FATURAMENTO',
          base_calculo_comissao: 'VALOR_PRODUTOS',
          aliquota_comissao_padrao: '4.0000',
          incluir_ipi: false,
          incluir_icms_st: false,
          incluir_frete: false,
          incluir_seguro: false,
          incluir_outras_despesas: false,
          abater_desconto: false,
          abater_icms: false,
          abater_pis_cofins: false,
          abater_ibs_cbs: false,
          periodicidade_fechamento: '',
          dia_corte_fechamento: null,
          dia_fechamento: null,
          tipo_regra_vencimento: '',
          prazo_vencimento_dias: null,
          dia_fixo_pagamento: null,
          ajustar_dia_util: false,
          regra_calendario_json: {},
          regra_estorno_devolucao: '',
          regra_cancelamento_pos_fechamento: '',
          exige_nfse_para_pagamento: true,
          regras_extras_json: {},
          observacoes: '',
          faixas_comissao: [],
        },
      ],
    });

    render(
      <MemoryRouter initialEntries={['/representacao/contratos/8']}>
        <Routes>
          <Route path="/representacao/contratos/:id" element={<ContratoDetalhePage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/Versão congelada \(somente leitura\)/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Tomador da NFS-e/i)).toBeDisabled();
    expect(screen.queryByRole('button', { name: /Ativar versão/i })).not.toBeInTheDocument();
  });

  it('usa busca padrão AsyncAutocomplete para Empresa Representada com atalho de cadastro em novo contrato', async () => {
    render(
      <MemoryRouter initialEntries={['/representacao/contratos/novo']}>
        <Routes>
          <Route path="/representacao/contratos/novo" element={<ContratoDetalhePage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(
      await screen.findByPlaceholderText(/Buscar empresa prestadora por razão social/i),
    ).toBeInTheDocument();
    expect(
      screen.getByPlaceholderText(/Buscar empresa representada por razão social/i),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('link', { name: /Cadastrar nova representada/i }),
    ).toHaveAttribute('href', '/representacao/representadas/nova');
  });
});
