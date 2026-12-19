import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import RegrasFiscaisEntradaPage from '@/pages/regrasFiscais/RegrasFiscaisEntradaPage';
import RegrasFiscaisLegadoPage from '@/pages/regrasFiscais/RegrasFiscaisLegadoPage';
import SimuladorDualTaxPage from '@/pages/regrasFiscais/SimuladorDualTaxPage';
import CockpitReforma2027Page from '@/pages/regrasFiscais/CockpitReforma2027Page';
import { reforma2027Service, type SimulacaoDualTaxResponse } from '@/services/api/reforma2027';
import { auditoriaService } from '@/services/api/auditoria';

vi.mock('@/components/RegrasFiscaisEntradaTab', () => ({
  RegrasFiscaisEntradaTab: ({
    autoOpenNew,
    prefill,
  }: {
    autoOpenNew?: boolean;
    prefill?: { cfop?: string; ncm?: string };
  }) => (
    <div data-testid="mock-entrada-tab">
      Entrada {autoOpenNew ? 'AUTO_OPEN' : ''} {prefill?.cfop ?? ''} {prefill?.ncm ?? ''}
    </div>
  ),
}));

vi.mock('@/components/RegrasFiscaisLegadoTab', () => ({
  RegrasFiscaisLegadoTab: () => <div data-testid="mock-legado-tab">Legado tab</div>,
}));

function LocationEcho({ prefix }: { prefix: string }) {
  const loc = useLocation();
  return (
    <div data-testid="location-echo">
      {prefix}:{loc.pathname}
      {loc.search}
    </div>
  );
}

const MOCK_SIMULACAO_CROSS: SimulacaoDualTaxResponse = {
  modo: 'DATA_UNICA',
  datas_simuladas: ['2029-06-15'],
  comparativo_resumo: [
    {
      data_operacao: '2029-06-15',
      ano: 2029,
      calendario_nome: 'Transição Gradual 2029',
      calendario_fase: 'TRANSICAO_GRADUAL',
      total_tributos_atuais: '108.00',
      total_tributos_reforma_bruto: '95.00',
      total_reforma_compensavel: '0.00',
      total_tributos_reforma_efetivo: '95.00',
      carga_tributaria_efetiva: '203.00',
      carga_percentual: '20.3000',
      total_credito_destinatario_estimado: '95.00',
      delta_carga_vs_primeira_data: '0.00',
      delta_percentual_vs_primeira_data: '0.0000',
      por_tributo: { ICMS: '108.00', CBS: '80.00', IBS_UF: '15.00' },
    },
  ],
  resultados_por_data: [
    {
      data_operacao: '2029-06-15',
      contexto: { direcao: 'SAIDA' },
      alertas: [],
      trace_global: {
        calendario_transicao: {
          vencedor: {
            id: 1,
            nome: 'Transição Gradual 2029',
            fase: 'TRANSICAO_GRADUAL',
            vigencia_inicio: '2029-01-01',
            vigencia_fim: '2032-12-31',
          },
          descartados: [],
        },
        cenario_tradicional: { vencedor: null, descartados: [] },
        aliquota_icms_uf_destino: null,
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
                nome: 'Saída SP→MG NCM 84818099',
                score: 760,
                prioridade: 10,
                motivos_match: ['NCM exato'],
                vigencia_inicio: '2026-01-01',
                vigencia_fim: null,
              },
              descartadas: [],
            },
            regra_reforma: {
              vencedora: {
                id: 301,
                origem: 'ESTRUTURADA',
                nome: 'Reforma Saída Válvulas 2029',
                cst: '000',
                classificacao_tributaria: '000001',
                vigencia_inicio: '2027-01-01',
                vigencia_fim: null,
              },
              descartadas: [],
            },
            aliquota_is: { vencedora: null, descartadas: [] },
            aliquotas_referencia_ibs_cbs: { cbs_id: null, ibs_uf_id: null, ibs_municipal_id: null },
          },
          memoria_calculo: [],
          totais_item: {
            total_tributos_atuais: '108.00',
            total_tributos_reforma_bruto: '95.00',
            total_reforma_compensavel: '0.00',
            total_tributos_reforma_efetivo: '95.00',
            carga_tributaria_efetiva: '203.00',
            carga_percentual: '20.3000',
            total_credito_destinatario_estimado: '95.00',
          },
        },
      ],
      totais_operacao: {
        base_operacao_total: '1000.00',
        total_tributos_atuais: '108.00',
        total_tributos_reforma_bruto: '95.00',
        total_reforma_compensavel: '0.00',
        total_tributos_reforma_efetivo: '95.00',
        carga_tributaria_efetiva: '203.00',
        carga_percentual: '20.3000',
        total_credito_destinatario_estimado: '95.00',
        por_tributo: { ICMS: '108.00', CBS: '80.00', IBS_UF: '15.00' },
      },
    },
  ],
};

describe('Etapa C — Páginas Dedicadas de Entrada, Legado, Simulador e Reforma 2027+', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('RegrasFiscaisEntradaPage exibe contexto 2026, prefill via URL e link cruzado para Simulador (Entrada)', () => {
    render(
      <MemoryRouter
        initialEntries={[
          '/regras-fiscais/entrada?nova=1&cfop=1102&ncm=84818099&uf_origem=SP&uf_destino=MG',
        ]}
      >
        <RegrasFiscaisEntradaPage />
      </MemoryRouter>,
    );

    expect(screen.getByTestId('badge-prefill-entrada')).toBeInTheDocument();
    expect(screen.getByTestId('banner-contexto-entrada')).toBeInTheDocument();
    expect(screen.getByTestId('mock-entrada-tab')).toHaveTextContent('AUTO_OPEN');
    expect(screen.getByTestId('mock-entrada-tab')).toHaveTextContent('1102');
    expect(screen.getByTestId('link-simular-entrada')).toHaveAttribute(
      'href',
      '/regras-fiscais/simulador?direcao=ENTRADA&uf_origem=SP&uf_destino=MG&ncm=84818099',
    );
  });

  it('RegrasFiscaisLegadoPage sinaliza fluxo legado de 2026 e liga para Saída, Simulador e Cockpit 2027+', () => {
    render(
      <MemoryRouter initialEntries={['/regras-fiscais/legado']}>
        <RegrasFiscaisLegadoPage />
      </MemoryRouter>,
    );

    expect(screen.getByTestId('badge-fluxo-legado')).toBeInTheDocument();
    expect(screen.getByTestId('banner-transicao-legado')).toBeInTheDocument();
    expect(screen.getByTestId('mock-legado-tab')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Ir para Regras de Saída/i })).toHaveAttribute(
      'href',
      '/regras-fiscais/saida',
    );
  });

  it('SimuladorDualTaxPage carrega contexto da URL e oferece navegação cruzada para Regra de Saída, Auditoria e Cockpit', async () => {
    vi.spyOn(reforma2027Service, 'simular').mockResolvedValue(MOCK_SIMULACAO_CROSS);
    const histSpy = vi.spyOn(auditoriaService, 'historicoObjeto').mockResolvedValue({
      count: 0,
      results: [],
    } as never);

    render(
      <MemoryRouter
        initialEntries={[
          '/regras-fiscais/simulador?direcao=SAIDA&data_operacao=2029-06-15&uf_origem=SP&uf_destino=MG&ncm=84818099',
        ]}
      >
        <Routes>
          <Route path="/regras-fiscais/simulador" element={<SimuladorDualTaxPage />} />
          <Route
            path="/regras-fiscais/saida/regras/:regraId"
            element={<LocationEcho prefix="SAIDA" />}
          />
          <Route
            path="/regras-fiscais/reforma-2027"
            element={<LocationEcho prefix="COCKPIT" />}
          />
        </Routes>
      </MemoryRouter>,
    );

    expect(screen.getByTestId('banner-contexto-simulador')).toHaveTextContent('2029-06-15');
    fireEvent.click(screen.getByTestId('btn-executar-simulacao'));

    await waitFor(() => {
      expect(screen.getByTestId('btn-trace-abrir-regra-saida-101')).toBeInTheDocument();
    });

    // Abre auditoria da regra de saída vencedora diretamente no Simulador
    fireEvent.click(screen.getByTestId('btn-trace-auditoria-regra-saida-101'));
    await waitFor(() => {
      expect(histSpy).toHaveBeenCalledWith('regras_fiscais', 'regrafiscalsaida', 101, {
        page_size: 50,
      });
    });
    fireEvent.click(within(screen.getByTestId('auditoria-reforma-secao')).getByRole('button', { name: /Voltar/ }));

    // Navega do trace diretamente para o editor da regra de saída vencedora
    fireEvent.click(screen.getByTestId('btn-trace-abrir-regra-saida-101'));
    await waitFor(() => {
      expect(screen.getByTestId('location-echo')).toHaveTextContent(
        'SAIDA:/regras-fiscais/saida/regras/101',
      );
    });
  });

  it('CockpitReforma2027Page respeita ?secao=regras e navega para Simulador e Regra de Saída vinculada', async () => {
    vi.spyOn(reforma2027Service, 'listarCalendarios').mockResolvedValue([]);
    vi.spyOn(reforma2027Service, 'listarCsts').mockResolvedValue([]);
    vi.spyOn(reforma2027Service, 'listarClassificacoes').mockResolvedValue([]);
    vi.spyOn(reforma2027Service, 'listarAliquotasIbsCbs').mockResolvedValue([]);
    vi.spyOn(reforma2027Service, 'listarAliquotasIS').mockResolvedValue([]);
    vi.spyOn(reforma2027Service, 'listarAliquotasIcmsUf').mockResolvedValue([]);
    vi.spyOn(reforma2027Service, 'listarRegrasReforma').mockResolvedValue([
      {
        id: 301,
        nome: 'Regra Reforma Válvulas',
        codigo: 'RF-301',
        empresa: null,
        direcao: 'SAIDA',
        regra_saida: 55,
        regra_entrada: null,
        tipo_escopo: 'NCM',
        ncm: '84818099',
        produto: null,
        uf_origem: 'SP',
        uf_destino: 'MG',
        codigo_municipio_destino_ibge: '',
        regime_tributario: '',
        tipo_operacao: '',
        cst: 10,
        cst_codigo: '000',
        classificacao_tributaria: 100,
        classificacao_codigo: '000001',
        aliquota_is: null,
        aliquota_cbs_override: null,
        aliquota_ibs_uf_override: null,
        aliquota_ibs_municipal_override: null,
        reducao_cbs_override: null,
        reducao_ibs_override: null,
        diferimento_cbs: null,
        diferimento_ibs: null,
        credito_presumido_cbs: null,
        credito_presumido_ibs: null,
        modo_base_ibs_cbs: '',
        deduzir_icms_base: false,
        deduzir_pis_base: false,
        deduzir_cofins_base: false,
        deduzir_ipi_base: false,
        deduzir_iss_base: false,
        fonte_regra_base: 'pendente',
        prioridade: 10,
        vigencia_inicio: '2027-01-01',
        vigencia_fim: null,
        ativo: true,
        fundamento_legal: '',
        observacoes: '',
      },
    ]);

    render(
      <MemoryRouter initialEntries={['/regras-fiscais/reforma-2027?secao=regras']}>
        <Routes>
          <Route path="/regras-fiscais/reforma-2027" element={<CockpitReforma2027Page />} />
          <Route path="/regras-fiscais/simulador" element={<LocationEcho prefix="SIM" />} />
          <Route
            path="/regras-fiscais/saida/regras/:regraId"
            element={<LocationEcho prefix="SAIDA" />}
          />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Regra Reforma Válvulas')).toBeInTheDocument();
    });
    expect(screen.getByTestId('btn-abrir-regra-saida-301')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('btn-simular-regra-reforma-301'));
    await waitFor(() => {
      expect(screen.getByTestId('location-echo')).toHaveTextContent(
        'SIM:/regras-fiscais/simulador?direcao=SAIDA&data_operacao=2027-01-01&uf_origem=SP&uf_destino=MG&ncm=84818099',
      );
    });
  });
});
