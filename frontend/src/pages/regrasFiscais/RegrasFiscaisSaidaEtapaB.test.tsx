import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import RegrasFiscaisSaidaPage from '@/pages/regrasFiscais/RegrasFiscaisSaidaPage';
import EscopoSaidaMatrizPage from '@/pages/regrasFiscais/EscopoSaidaMatrizPage';
import RegraFiscalSaidaFormPage from '@/pages/regrasFiscais/RegraFiscalSaidaFormPage';
import { cenariosFiscaisSaidaService } from '@/services/api/cenarios-fiscais-saida';
import { regrasFiscaisSaidaService } from '@/services/api/regras-fiscais-saida';
import { reforma2027Service } from '@/services/api/reforma2027';
import { auditoriaService } from '@/services/api/auditoria';

vi.mock('@/components/HomologacaoCenarioSaidaPanel', () => ({
  HomologacaoCenarioSaidaPanel: () => <div>Homologação Saída</div>,
}));
vi.mock('@/components/ChecklistAtivacaoCenarioSaidaPanel', () => ({
  ChecklistAtivacaoCenarioSaidaPanel: () => <div>Checklist Ativação</div>,
}));

describe('Etapa B — Páginas dedicadas de Saída refinadas', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('RegrasFiscaisSaidaPage exibe KPIs, vigência do cenário e filtra por busca', async () => {
    vi.spyOn(cenariosFiscaisSaidaService, 'getAll').mockResolvedValue([
      {
        id: 1,
        nome: 'Cenário Lucro Real 2027',
        regime_tributario: 'Lucro Real',
        ativo: true,
        padrao: true,
        vigencia_inicio: '2027-01-01',
        vigencia_fim: '2027-12-31',
        observacoes: '',
        total_escopos: 4,
        total_configuracoes: 18,
      },
      {
        id: 2,
        nome: 'Cenário Inativo Antigo',
        regime_tributario: 'Simples Nacional',
        ativo: false,
        padrao: false,
        vigencia_inicio: '2024-01-01',
        vigencia_fim: '2024-12-31',
        observacoes: '',
        total_escopos: 1,
        total_configuracoes: 2,
      },
    ]);

    render(
      <MemoryRouter initialEntries={['/regras-fiscais/saida']}>
        <RegrasFiscaisSaidaPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Cenário Lucro Real 2027')).toBeInTheDocument();
    });
    expect(screen.getByTestId('kpis-cenarios-saida')).toHaveTextContent('20');
    expect(screen.getByText(/2027-01-01 → 2027-12-31/)).toBeInTheDocument();

    fireEvent.change(screen.getByPlaceholderText(/Filtrar por nome ou regime/i), {
      target: { value: 'Lucro Real' },
    });
    expect(screen.getByText('Cenário Lucro Real 2027')).toBeInTheDocument();
    expect(screen.queryByText('Cenário Inativo Antigo')).not.toBeInTheDocument();
  });

  it('EscopoSaidaMatrizPage exibe vigência, link pré-preenchido do Simulador e abre auditoria da regra', async () => {
    vi.spyOn(cenariosFiscaisSaidaService, 'getById').mockResolvedValue({
      id: 7,
      nome: 'Cenário SP',
      regime_tributario: 'Lucro Real',
      ativo: true,
      padrao: true,
      observacoes: '',
    });
    vi.spyOn(cenariosFiscaisSaidaService, 'getMatrizEscopo').mockResolvedValue({
      escopo: {
        id: 21,
        tipo_escopo: 'NCM',
        ncm: '84818099',
        label: 'NCM 84818099',
      },
      ufs_sem_configuracao: ['BA', 'RJ'],
      configuracoes: [
        {
          id: 55,
          uf_origem: 'SP',
          uf_destino: 'MG',
          destinatario_contribuinte: 'CONTRIBUINTE',
          tipo_operacao: 'VENDA',
          cfop_venda: '6102',
          cfop_venda_st: '',
          label_configuracao: 'SP→MG 6102',
          resumo_impostos: { icms: 'CST 00 · 12%', ipi: '', pis: '1.65%', cofins: '7.60%' },
          efeitos: { movimenta_estoque: true, gera_financeiro: true },
          status_configuracao: 'CONFIGURADO',
          vigencia_inicio: '2027-01-01',
          vigencia_fim: null,
          ativo: true,
          tem_reforma: true,
        },
      ],
    });
    const histSpy = vi.spyOn(auditoriaService, 'historicoObjeto').mockResolvedValue({
      count: 0,
      results: [],
    } as never);

    render(
      <MemoryRouter initialEntries={['/regras-fiscais/saida/cenarios/7/escopos/21']}>
        <Routes>
          <Route
            path="/regras-fiscais/saida/cenarios/:cenarioId/escopos/:escopoId"
            element={<EscopoSaidaMatrizPage />}
          />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('6102')).toBeInTheDocument();
    });
    expect(screen.getByText(/2027-01-01 → aberto/)).toBeInTheDocument();
    expect(screen.getByTestId('btn-simular-regra-55')).toHaveAttribute(
      'href',
      '/regras-fiscais/simulador?direcao=SAIDA&uf_origem=SP&uf_destino=MG&ncm=84818099',
    );

    fireEvent.click(screen.getByTestId('btn-auditoria-regra-55'));
    await waitFor(() => {
      expect(histSpy).toHaveBeenCalledWith('regras_fiscais', 'regrafiscalsaida', 55, {
        page_size: 50,
      });
    });
  });

  it('RegraFiscalSaidaFormPage usa layout de página, valida/salva vigência e vincula regra 2027+ com CST/cClassTrib do banco', async () => {
    vi.spyOn(regrasFiscaisSaidaService, 'getById').mockResolvedValue({
      id: 55,
      cenario_id: 7,
      escopo_id: 21,
      nome: 'Venda SP→MG',
      codigo: 'V-SP-MG',
      ativo: true,
      prioridade: 10,
      vigencia_inicio: '2026-01-01',
      vigencia_fim: '2026-12-31',
      uf_origem: 'SP',
      uf_destino: 'MG',
      destinatario_contribuinte: 'CONTRIBUINTE',
      cfop_venda: '6102',
      cfop_venda_st: '',
      tipo_operacao: 'VENDA',
      descricao_cenario: '',
      cst_icms: '00',
      csosn: '',
      aliquota_icms: '12.0000',
      cst_ipi: '',
      cst_pis: '01',
      aliquota_pis: '1.6500',
      deduzir_icms_base_pis: true,
      cst_cofins: '01',
      aliquota_cofins: '7.6000',
      deduzir_icms_base_cofins: true,
      movimenta_estoque: true,
      gera_financeiro: true,
      informacoes_complementares: '',
      observacoes: '',
    } as never);
    vi.spyOn(cenariosFiscaisSaidaService, 'getEscopos').mockResolvedValue([
      {
        id: 21,
        cenario: 7,
        tipo_escopo: 'NCM',
        ncm: '84818099',
        prioridade_escopo: 10,
        ativo: true,
      },
    ]);
    vi.spyOn(reforma2027Service, 'listarCsts').mockResolvedValue([
      {
        id: 10,
        codigo: '000',
        descricao: 'Tributação integral',
        tributado_integralmente: true,
        permite_reducao_aliquota: false,
        permite_diferimento: false,
        permite_credito_presumido: false,
        sujeito_monofasia: false,
        isento_ou_imune: false,
        exige_classificacao_tributaria: true,
        vigencia_inicio: '2027-01-01',
        vigencia_fim: null,
        ativo: true,
        fundamento_legal: 'LC 214/2025',
        observacoes: '',
      },
    ]);
    vi.spyOn(reforma2027Service, 'listarClassificacoes').mockResolvedValue([
      {
        id: 100,
        cst: 10,
        cst_codigo: '000',
        codigo: '000001',
        descricao: 'Tributação padrão',
        percentual_reducao_cbs: null,
        percentual_reducao_ibs: null,
        permite_diferimento: false,
        permite_credito_presumido: false,
        permite_aproveitamento_credito: true,
        exige_imposto_seletivo: false,
        exige_motivo_desoneracao: false,
        vigencia_inicio: '2027-01-01',
        vigencia_fim: null,
        ativo: true,
        fundamento_legal: '',
        observacoes: '',
      },
    ]);
    vi.spyOn(reforma2027Service, 'listarAliquotasIS').mockResolvedValue([]);
    vi.spyOn(reforma2027Service, 'listarRegrasReforma').mockResolvedValue([]);
    const criarReformaSpy = vi.spyOn(reforma2027Service, 'criarRegraReforma').mockResolvedValue({
      id: 901,
      nome: 'Reforma Saída #55 (SP→MG)',
    } as never);
    const updateSpy = vi.spyOn(regrasFiscaisSaidaService, 'update').mockResolvedValue({} as never);

    render(
      <MemoryRouter initialEntries={['/regras-fiscais/saida/regras/55']}>
        <Routes>
          <Route path="/regras-fiscais/saida/regras/:regraId" element={<RegraFiscalSaidaFormPage />} />
          <Route
            path="/regras-fiscais/saida/cenarios/:cenarioId/escopos/:escopoId"
            element={<div>Matriz destino</div>}
          />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByDisplayValue('2026-01-01')).toBeInTheDocument();
    });

    // Verifica layout de página (sem max-h-[60vh] de modal)
    const editorEl = document.querySelector('[data-layout-mode="page"]');
    expect(editorEl).not.toBeNull();
    expect(editorEl?.className).not.toContain('max-h-[60vh]');

    // Verifica link pré-preenchido para Simulador no rail
    await waitFor(() => {
      expect(screen.getByTestId('btn-simular-regra-form')).toHaveAttribute(
        'href',
        '/regras-fiscais/simulador?direcao=SAIDA&uf_origem=SP&uf_destino=MG&ncm=84818099',
      );
    });

    // Validação de vigência invertida impede envio
    fireEvent.change(screen.getByLabelText('Vigência fim (opcional)'), {
      target: { value: '2025-12-31' },
    });
    fireEvent.click(screen.getAllByRole('button', { name: /Salvar regra/i })[0]);
    expect(
      await screen.findByText(/A data final de vigência não pode ser anterior à data inicial/i),
    ).toBeInTheDocument();
    expect(updateSpy).not.toHaveBeenCalled();

    // Abre aba Reforma Tributária e vincula regra estruturada 2027+
    fireEvent.click(screen.getByTestId('aba-editor-saida-reforma'));
    await waitFor(() => {
      expect(screen.getByTestId('secao-reforma-2027-estruturada')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByTestId('btn-vincular-reforma-2027'));
    fireEvent.change(screen.getByTestId('select-reforma-cst'), { target: { value: '10' } });
    fireEvent.change(screen.getByTestId('select-reforma-cclasstrib'), { target: { value: '100' } });
    fireEvent.change(screen.getByTestId('input-reforma-vigencia-inicio'), {
      target: { value: '2027-01-01' },
    });
    fireEvent.click(screen.getByTestId('btn-salvar-vinculo-reforma-2027'));

    await waitFor(() => {
      expect(criarReformaSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          direcao: 'SAIDA',
          regra_saida: 55,
          cst: 10,
          classificacao_tributaria: 100,
          vigencia_inicio: '2027-01-01',
          uf_origem: 'SP',
          uf_destino: 'MG',
        }),
      );
    });

    // Corrige vigência e salva a regra de saída
    fireEvent.change(screen.getByLabelText('Vigência fim (opcional)'), {
      target: { value: '2027-12-31' },
    });
    fireEvent.click(screen.getAllByRole('button', { name: /Salvar regra/i })[0]);
    await waitFor(() => {
      expect(updateSpy).toHaveBeenCalledWith(
        55,
        expect.objectContaining({
          vigencia_inicio: '2026-01-01',
          vigencia_fim: '2027-12-31',
        }),
      );
    });
  });
});
