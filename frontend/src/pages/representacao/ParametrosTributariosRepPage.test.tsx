import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ParametrosTributariosRepPage from './ParametrosTributariosRepPage';

vi.mock('sonner', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

vi.mock('@/services/api/empresas', () => ({
  empresasService: {
    getAll: vi.fn().mockResolvedValue([]),
  },
}));

const { mockList, mockSimular } = vi.hoisted(() => ({
  mockList: vi.fn(),
  mockSimular: vi.fn(),
}));

vi.mock('@/services/api/representacao', () => ({
  representadasService: {
    search: vi.fn().mockResolvedValue([]),
  },
  parametrosTributariosRepService: {
    listPaginated: mockList,
    create: vi.fn(),
    simular: mockSimular,
  },
}));

describe('ParametrosTributariosRepPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockList.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 1,
          empresa: 1,
          empresa_nome: 'Nexus LTDA',
          representada: null,
          representada_nome: '',
          descricao: 'Lucro Presumido Servicos 2026',
          regime_tributario: 'LUCRO_PRESUMIDO',
          regime_tributario_label: 'Lucro Presumido',
          vigencia_inicio: '2026-01-01',
          vigencia_fim: '2026-12-31',
          ativo: true,
          codigo_servico_lc116: '10.09',
          codigo_tributacao_municipio: '',
          codigo_cnae: '',
          codigo_nbs: '102010000',
          aliquota_iss: '2.0000',
          iss_retido_padrao: false,
          municipio_incidencia_ibge: '3550308',
          exigibilidade_iss: '',
          aliquota_pis: null,
          aliquota_cofins: null,
          base_presuncao_irpj_percentual: null,
          aliquota_irpj: null,
          base_presuncao_csll_percentual: null,
          aliquota_csll: null,
          reter_irrf: true,
          aliquota_irrf: '1.5000',
          valor_minimo_retencao_irrf: '10.00',
          criterio_minimo_irrf: 'VALOR_RETIDO',
          reter_pcc: false,
          aliquota_pis_retido: null,
          aliquota_cofins_retido: null,
          aliquota_csll_retido: null,
          valor_minimo_retencao_pcc: null,
          criterio_minimo_pcc: 'VALOR_RETIDO',
          reter_inss: false,
          aliquota_inss_retido: null,
          valor_minimo_retencao_inss: null,
          criterio_minimo_inss: 'VALOR_RETIDO',
          habilitar_ibs_cbs_servicos: true,
          cst_ibs_cbs_servico: '000',
          classificacao_tributaria_ibs_cbs: '',
          aliquota_ibs_estadual: '0.0500',
          aliquota_ibs_municipal: '0.0500',
          aliquota_cbs: '0.9000',
          reducao_base_ibs_cbs_percentual: null,
          regras_ibs_cbs_json: {},
          observacoes: '',
        },
      ],
    });
    mockSimular.mockResolvedValue({
      parametro_tributario_id: 1,
      parametro_descricao: 'Lucro Presumido Servicos 2026',
      regime_tributario: 'LUCRO_PRESUMIDO',
      valor_servicos: '1000.00',
      valor_deducoes: '0.00',
      base_calculo_iss: '1000.00',
      aliquota_iss: '2.0000',
      valor_iss: '20.00',
      iss_retido: false,
      valor_irrf_retido: '15.00',
      valor_pis_retido: '0.00',
      valor_cofins_retido: '0.00',
      valor_csll_retido: '0.00',
      valor_inss_retido: '0.00',
      total_retencoes: '15.00',
      valor_ibs_estimado: '1.00',
      valor_cbs_estimado: '9.00',
      valor_liquido_nfse: '985.00',
      memoria_tributaria: {},
    });
  });

  it('lista parâmetros vigentes e executa simulação tributária com retenções e IBS/CBS', async () => {
    render(
      <MemoryRouter>
        <ParametrosTributariosRepPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText('Lucro Presumido Servicos 2026')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Valor dos Serviços/i), {
      target: { value: '1000.00' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Simular Tributos/i }));

    await waitFor(() => {
      expect(mockSimular).toHaveBeenCalledWith(
        expect.objectContaining({ valor_servicos: '1000.00' }),
      );
    });
    expect(await screen.findByText(/Parâmetro aplicado: Lucro Presumido Servicos 2026/i)).toBeInTheDocument();
  });
});
