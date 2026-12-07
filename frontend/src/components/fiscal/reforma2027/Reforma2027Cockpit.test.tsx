import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  classificarStatusVigencia,
  detectarSobreposicoesVigencia,
  reforma2027Service,
  type SimulacaoDualTaxResponse,
} from '@/services/api/reforma2027';
import { auditoriaService } from '@/services/api/auditoria';
import { SimuladorDualTaxPanel } from './SimuladorDualTaxPanel';
import { CockpitReforma2027Panel } from './CockpitReforma2027Panel';
import { NFeReformaTributariaResumo } from '@/components/fiscal/NFeReformaTributariaResumo';

const MOCK_SIMULACAO: SimulacaoDualTaxResponse = {
  modo: 'COMPARATIVO_MULTI_ANO',
  datas_simuladas: ['2026-06-15', '2027-06-15'],
  comparativo_resumo: [
    {
      data_operacao: '2026-06-15',
      ano: 2026,
      calendario_nome: 'Calibragem 2026',
      calendario_fase: 'TESTE',
      total_tributos_atuais: '201.40',
      total_tributos_reforma_bruto: '8.80',
      total_reforma_compensavel: '8.80',
      total_tributos_reforma_efetivo: '0.00',
      carga_tributaria_efetiva: '201.40',
      carga_percentual: '20.1400',
      total_credito_destinatario_estimado: '0.00',
      delta_carga_vs_primeira_data: '0.00',
      delta_percentual_vs_primeira_data: '0.0000',
      por_tributo: { ICMS: '120.00', PIS: '14.52', COFINS: '66.88' },
    },
    {
      data_operacao: '2027-06-15',
      ano: 2027,
      calendario_nome: 'Transição Federal 2027',
      calendario_fase: 'TRANSICAO_FEDERAL',
      total_tributos_atuais: '120.00',
      total_tributos_reforma_bruto: '87.79',
      total_reforma_compensavel: '0.00',
      total_tributos_reforma_efetivo: '87.79',
      carga_tributaria_efetiva: '207.79',
      carga_percentual: '20.7790',
      total_credito_destinatario_estimado: '60.19',
      delta_carga_vs_primeira_data: '6.39',
      delta_percentual_vs_primeira_data: '3.1728',
      por_tributo: { ICMS: '120.00', CBS: '60.19', IS: '27.60' },
    },
  ],
  resultados_por_data: [
    {
      data_operacao: '2026-06-15',
      contexto: { direcao: 'SAIDA' },
      alertas: [],
      trace_global: {
        calendario_transicao: {
          vencedor: {
            id: 1,
            nome: 'Calibragem 2026',
            fase: 'TESTE',
            vigencia_inicio: '2026-01-01',
            vigencia_fim: '2026-12-31',
          },
          descartados: [],
        },
        cenario_tradicional: {
          vencedor: {
            id: 10,
            nome: 'Cenário Lucro Real',
            regime_tributario: 'lucro_real',
            vigencia_inicio: '2026-01-01',
            vigencia_fim: null,
          },
          descartados: [],
        },
        aliquota_icms_uf_destino: {
          id: 5,
          uf: 'MG',
          aliquota_interna: '18.0000',
          aliquota_interestadual: '12.0000',
          aliquota_fcp: '2.0000',
          usa_base_dupla: false,
          vigencia_inicio: '2026-01-01',
          vigencia_fim: '2026-12-31',
        },
      },
      itens: [
        {
          indice: 0,
          referencia: 'ITEM-1',
          produto_id: null,
          ncm: '84818099',
          quantidade: '1.0000',
          base_operacao: '1000.00',
          origem_reforma: 'ESTRUTURADA',
          trace_decisao: {
            regra_tradicional: {
              vencedora: {
                id: 101,
                origem: 'CENARIO_SAIDA',
                nome: 'Saída SP->MG NCM 84818099',
                score: 760,
                prioridade: 10,
                motivos_match: ['NCM exato', 'UF destino'],
                vigencia_inicio: '2026-01-01',
                vigencia_fim: '2035-12-31',
              },
              descartadas: [
                {
                  id: 102,
                  nome: 'Regra Expirada 2025',
                  motivo: 'FORA_DE_VIGENCIA',
                  vigencia_inicio: '2025-01-01',
                  vigencia_fim: '2025-12-31',
                },
              ],
            },
            regra_reforma: {
              vencedora: {
                id: 201,
                origem: 'ESTRUTURADA',
                nome: 'Regra Reforma BH/MG',
                cst: '200',
                classificacao_tributaria: '200010',
                fundamento_legal: 'LC 214/2025',
                vigencia_inicio: '2026-01-01',
                vigencia_fim: null,
              },
              descartadas: [],
            },
            aliquota_is: { vencedora: null, descartadas: [] },
            aliquotas_referencia_ibs_cbs: { cbs_id: 1, ibs_uf_id: 2, ibs_municipal_id: 3 },
          },
          memoria_calculo: [
            {
              tributo: 'ICMS',
              bloco: 'ATUAL',
              aplicavel: true,
              motivo_nao_aplicacao: '',
              cst: '00',
              classificacao_tributaria: '',
              base_bruta: '1000.00',
              deducoes_exclusoes: [],
              total_deducoes: '0.00',
              base_calculo: '1000.00',
              aliquota_nominal: '12.0000',
              fator_transicao_percentual: '100.0000',
              reducao_percentual: '0.0000',
              aliquota_efetiva: '12.0000',
              valor_bruto_tributo: '120.00',
              diferimento_percentual: '0.0000',
              valor_diferido: '0.00',
              credito_presumido_percentual: '0.0000',
              valor_credito_presumido: '0.00',
              valor_tributo: '120.00',
              valor_credito_destinatario_estimado: '0.00',
              valor_especifico_unidade: null,
              unidade_tributavel: '',
              compensavel_com_tributos_atuais: false,
              referencia_origem: 'RegraFiscalSaida#101',
              fundamento_legal: '',
              vigencia_inicio: '2026-01-01',
              vigencia_fim: '2035-12-31',
            },
            {
              tributo: 'CBS',
              bloco: 'REFORMA',
              aplicavel: true,
              motivo_nao_aplicacao: '',
              cst: '200',
              classificacao_tributaria: '200010',
              base_bruta: '1000.00',
              deducoes_exclusoes: [{ tributo_ou_item: 'ICMS', valor: '120.00' }],
              total_deducoes: '120.00',
              base_calculo: '880.00',
              aliquota_nominal: '0.9000',
              fator_transicao_percentual: '100.0000',
              reducao_percentual: '0.0000',
              aliquota_efetiva: '0.9000',
              valor_bruto_tributo: '7.92',
              diferimento_percentual: '0.0000',
              valor_diferido: '0.00',
              credito_presumido_percentual: '0.0000',
              valor_credito_presumido: '0.00',
              valor_tributo: '7.92',
              valor_credito_destinatario_estimado: '0.00',
              valor_especifico_unidade: null,
              unidade_tributavel: '',
              compensavel_com_tributos_atuais: true,
              referencia_origem: 'RegraReformaTributaria#201',
              fundamento_legal: 'LC 214/2025',
              vigencia_inicio: '2026-01-01',
              vigencia_fim: null,
            },
          ],
          totais_item: {
            total_tributos_atuais: '201.40',
            total_tributos_reforma_bruto: '8.80',
            total_reforma_compensavel: '8.80',
            total_tributos_reforma_efetivo: '0.00',
            carga_tributaria_efetiva: '201.40',
            carga_percentual: '20.1400',
            total_credito_destinatario_estimado: '0.00',
          },
        },
      ],
      totais_operacao: {
        base_operacao_total: '1000.00',
        total_tributos_atuais: '201.40',
        total_tributos_reforma_bruto: '8.80',
        total_reforma_compensavel: '8.80',
        total_tributos_reforma_efetivo: '0.00',
        carga_tributaria_efetiva: '201.40',
        carga_percentual: '20.1400',
        total_credito_destinatario_estimado: '0.00',
        por_tributo: { ICMS: '120.00', CBS: '7.92' },
      },
    },
  ],
};

describe('Helpers de vigência Reforma 2027+', () => {
  it('classifica vigência ativa, futura, expirada e base', () => {
    expect(classificarStatusVigencia(null, null, '2027-06-01')).toBe('BASE_SEM_DATA');
    expect(classificarStatusVigencia('2027-01-01', '2027-12-31', '2027-06-01')).toBe('ATIVA');
    expect(classificarStatusVigencia('2028-01-01', null, '2027-06-01')).toBe('FUTURA');
    expect(classificarStatusVigencia('2026-01-01', '2026-12-31', '2027-06-01')).toBe('EXPIRADA');
  });

  it('detecta sobreposições apenas entre registros ativos na mesma chave', () => {
    const conflitos = detectarSobreposicoesVigencia(
      [
        { id: 1, ativo: true, vigencia_inicio: '2027-01-01', vigencia_fim: '2027-12-31', chave: 'CBS' },
        { id: 2, ativo: true, vigencia_inicio: '2027-06-01', vigencia_fim: '2028-06-01', chave: 'CBS' },
        { id: 3, ativo: true, vigencia_inicio: '2028-01-01', vigencia_fim: null, chave: 'IBS_UF:SP' },
        { id: 4, ativo: false, vigencia_inicio: '2027-01-01', vigencia_fim: null, chave: 'CBS' },
      ],
      (r) => r.chave,
    );
    expect(conflitos.has(1)).toBe(true);
    expect(conflitos.has(2)).toBe(true);
    expect(conflitos.has(3)).toBe(false);
    expect(conflitos.has(4)).toBe(false);
  });
});

describe('SimuladorDualTaxPanel', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('executa simulação multi-ano e renderiza trace de regras e memória de cálculo', async () => {
    const spySim = vi.spyOn(reforma2027Service, 'simular').mockResolvedValue(MOCK_SIMULACAO);

    render(<SimuladorDualTaxPanel />);
    fireEvent.click(screen.getByTestId('btn-executar-simulacao'));

    await waitFor(() => {
      expect(spySim).toHaveBeenCalledTimes(1);
    });
    expect(spySim.mock.calls[0][0].anos_comparacao).toEqual([2026, 2027, 2029, 2033]);

    expect(await screen.findByTestId('resultado-simulacao-dual-tax')).toBeInTheDocument();
    expect(screen.getByTestId('comparativo-row-2026')).toBeInTheDocument();
    expect(screen.getByTestId('comparativo-row-2027')).toBeInTheDocument();
    expect(screen.getByText(/Saída SP->MG NCM 84818099/)).toBeInTheDocument();
    expect(screen.getByText(/FORA_DE_VIGENCIA/)).toBeInTheDocument();
    expect(screen.getByText(/Regra Reforma BH\/MG/)).toBeInTheDocument();
    expect(screen.getByText(/Compensável com tributos atuais/)).toBeInTheDocument();
  });
});

describe('CockpitReforma2027Panel e Auditoria', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('lista vigências com badge de status/sobreposição e abre trilha de auditoria', async () => {
    vi.spyOn(reforma2027Service, 'listarCalendarios').mockResolvedValue([
      {
        id: 11,
        empresa: null,
        nome: 'Transição Federal 2027',
        fase: 'TRANSICAO_FEDERAL',
        vigencia_inicio: '2027-01-01',
        vigencia_fim: '2028-12-31',
        fator_pis_cofins: '0.0000',
        fator_icms: '100.0000',
        fator_iss: null,
        fator_ipi: null,
        fator_cbs: '100.0000',
        fator_ibs_uf: '0.0000',
        fator_ibs_municipal: '0.0000',
        cbs_ativa: true,
        ibs_ativo: false,
        is_ativo: true,
        compensavel_com_tributos_atuais: false,
        ativo: true,
        fundamento_legal: 'LC 214/2025',
        observacoes: '',
      },
      {
        id: 12,
        empresa: null,
        nome: 'Conflito 2027',
        fase: 'PERSONALIZADA',
        vigencia_inicio: '2027-06-01',
        vigencia_fim: '2027-12-31',
        fator_pis_cofins: null,
        fator_icms: null,
        fator_iss: null,
        fator_ipi: null,
        fator_cbs: null,
        fator_ibs_uf: null,
        fator_ibs_municipal: null,
        cbs_ativa: true,
        ibs_ativo: false,
        is_ativo: false,
        compensavel_com_tributos_atuais: false,
        ativo: true,
        fundamento_legal: '',
        observacoes: '',
      },
    ]);
    vi.spyOn(reforma2027Service, 'listarCsts').mockResolvedValue([]);
    vi.spyOn(reforma2027Service, 'listarClassificacoes').mockResolvedValue([]);
    vi.spyOn(reforma2027Service, 'listarAliquotasIbsCbs').mockResolvedValue([]);
    vi.spyOn(reforma2027Service, 'listarAliquotasIS').mockResolvedValue([]);
    vi.spyOn(reforma2027Service, 'listarAliquotasIcmsUf').mockResolvedValue([]);
    vi.spyOn(reforma2027Service, 'listarRegrasReforma').mockResolvedValue([]);

    const spyAud = vi.spyOn(auditoriaService, 'historicoObjeto').mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 99,
          operacao: 'CREATE',
          ator: { id: 1, nome: 'fiscal_admin' },
          criado_em: '2026-12-03T18:00:00Z',
          alteracoes: {
            fase: { antes: null, depois: 'TRANSICAO_FEDERAL' },
          },
        },
      ],
    });

    render(<CockpitReforma2027Panel />);

    expect(await screen.findByText('Transição Federal 2027')).toBeInTheDocument();
    expect(screen.getAllByTestId('badge-sobreposicao').length).toBeGreaterThanOrEqual(2);

    const botoesAud = screen.getAllByRole('button', { name: /Auditoria/i });
    fireEvent.click(botoesAud[0]);

    await waitFor(() => {
      expect(spyAud).toHaveBeenCalledWith('regras_fiscais', 'calendariotransicaoreforma', 11, {
        page_size: 50,
      });
    });
    expect(await screen.findByTestId('auditoria-reforma-drawer')).toBeInTheDocument();
    expect(screen.getByText(/fiscal_admin/)).toBeInTheDocument();
  });
});

describe('NFeReformaTributariaResumo (Conferência)', () => {
  it('renderiza memória por item com IS e bloco de crédito estimado na entrada', () => {
    render(
      <NFeReformaTributariaResumo
        payload={{
          status: 'homologacao',
          status_label: 'Reforma em homologação',
          config: {
            enabled: true,
            modo: 'homologacao',
            incluir_xml: true,
            incluir_danfe: true,
            producao_bloqueada: true,
          },
          alerta_homologacao: null,
          itens: [
            {
              item_id: 1,
              aplicavel: true,
              cst: '200',
              classificacao_tributaria: '200010',
              base_calculo: '820.00',
              cbs: { aliquota: '8.0000', valor: '65.60' },
              ibs: {
                uf: { aliquota: '12.0000', valor: '98.40' },
                municipio: { aliquota: '2.0000', valor: '16.40' },
                total: '114.80',
              },
              imposto_seletivo: {
                aplicavel: true,
                valor: '16.40',
              },
            },
          ],
          totais: {
            valor_cbs: '65.60',
            valor_ibs: '114.80',
            valor_imposto_seletivo: '16.40',
          },
        }}
        reformaEntrada={{
          data_referencia: '2027-06-15',
          regime_destinatario: 'lucro_real',
          presente_ibscbs: true,
          presente_is: true,
          calendario_transicao_fase: 'TRANSICAO_FEDERAL',
          credito_estimado: {
            cbs: '72.16',
            ibs: '139.40',
            total: '211.56',
            imposto_seletivo_xml: '16.40',
            motivo: 'CREDITO_ESTIMADO_PELO_XML_E_VIGENCIA',
          },
          divergencias_reforma: [],
          alertas: [],
        }}
      />,
    );

    expect(screen.getByText(/cClassTrib 200010/)).toBeInTheDocument();
    expect(screen.getByText(/IS R\$ 16.40/)).toBeInTheDocument();
    expect(screen.getByTestId('reforma-entrada-credito-resumo')).toBeInTheDocument();
    expect(screen.getByText(/R\$ 211.56/)).toBeInTheDocument();
  });
});
