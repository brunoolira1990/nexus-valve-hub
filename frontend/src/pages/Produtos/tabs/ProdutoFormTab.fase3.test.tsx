import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { FamiliaProduto, Produto } from '@/types';
import type { ProdutoFormState } from '../types';
import { ProdutoFormTab } from './ProdutoFormTab';

vi.mock('@/services/api/produtoComposicao', () => ({
  listProdutoComposicoes: vi.fn().mockResolvedValue([]),
  createProdutoComposicao: vi.fn(),
  updateProdutoComposicao: vi.fn(),
  deleteProdutoComposicao: vi.fn(),
}));

vi.mock('@/services/api/produtos', async (importOriginal) => {
  const mod = await importOriginal<typeof import('@/services/api/produtos')>();
  return {
    ...mod,
    roscasConexaoService: { ...mod.roscasConexaoService, getAll: vi.fn().mockResolvedValue([]) },
    schedulesEspessuraService: { ...mod.schedulesEspessuraService, getAll: vi.fn().mockResolvedValue([]) },
    polegadasService: {
      ...mod.polegadasService,
      getAll: vi.fn().mockResolvedValue([
        {
          id: 11,
          codigo: '11',
          codigo_oficial: '2',
          descricao: '2"',
          valor_decimal: '2',
          valor_mm: '50.8',
          tipo_medida: 'OD',
          ativo: true,
        },
        {
          id: 12,
          codigo: '12',
          codigo_oficial: '1/4',
          descricao: '1/4"',
          valor_decimal: '0.25',
          valor_mm: '6.35',
          tipo_medida: 'OD',
          ativo: true,
        },
      ]),
    },
  };
});

function formBase(partial: Partial<ProdutoFormState> = {}): ProdutoFormState {
  return {
    modo_codigo: 'INTERNO',
    familia_id: 10,
    rosca_conexao_id: null,
    schedule_ref_id: null,
    schedule_secundario_ref_id: null,
    polegada_principal_ref_id: null,
    polegada_secundaria_ref_id: null,
    figura: '',
    sufixo: '',
    schedule: '',
    polegada_principal: '',
    polegada_secundaria: '',
    descricao: 'PRODUTO TESTE',
    complemento_descricao: '',
    material: '',
    material_ref: null,
    tipo_peca: '',
    pressao_nominal: '',
    norma: '',
    conexao: '',
    ncm: '',
    unidade: 'PC',
    ncm_especifico: '',
    unidade_especifica: '',
    tipo_controle_unidade: '',
    tipo_fisico: '',
    unidade_estoque: '',
    unidade_venda_padrao: '',
    unidade_compra_padrao: '',
    unidade_fiscal: 'PC',
    unidades_venda_permitidas: [],
    unidades_compra_permitidas: [],
    observacoes_conversao: '',
    comprimento_padrao_barra_m: null,
    peso_por_metro_kg: null,
    peso_por_peca_kg: null,
    peso_por_chapa_kg: null,
    densidade: null,
    usa_conversao_dimensional: false,
    controla_composicao_fisica: false,
    exige_certificado_qualidade: false,
    tipo_composicao_fisica: 'BARRA_M',
    preco_custo: 0,
    preco_venda: 0,
    estoque_minimo: 0,
    codigo_completo: '',
    od_mm: null,
    diametro_interno_mm: null,
    espessura_mm: null,
    comprimento_mm: null,
    diametro_mostrador_mm: null,
    escala: '',
    unidade_escala: '',
    fluido: '',
    dim_espessura_mm: null,
    dim_largura_mm: null,
    dim_comprimento_mm: null,
    dim_altura_mm: null,
    dim_furo_mm: null,
    dim_aba_mm: null,
    dim_aba_polegada_ref: null,
    dim_espessura_polegada_ref: null,
    dimensao_codigo: '',
    dimensao_descricao: '',
    dimensoes_json: {},
    ...partial,
  };
}

function familiaBase(partial: Partial<FamiliaProduto>): FamiliaProduto {
  return {
    id: 10,
    codigo_figura: 'FAM10',
    descricao_base: 'FAMILIA TESTE',
    tipo_regra_codigo: 'BASE_OD_MM',
    tipo_dimensional: 'CHAPA_MM',
    categoria_produto: 'MATERIAL_DIMENSIONAL',
    usa_rosca_conexao: false,
    usa_schedule: false,
    usa_polegada_principal: false,
    usa_polegada_secundaria: false,
    separador_base_medidas: '.',
    ativo: true,
    requisitos_produto: {
      usa_rosca_conexao: false,
      usa_schedule: false,
      usa_schedule_secundario: false,
      usa_polegada_principal: false,
      usa_polegada_secundaria: false,
      exige_od_mm: false,
      exige_espessura_mm: false,
      exige_comprimento_mm: false,
      exige_diametro_interno_mm: false,
      exige_diametro_mostrador_mm: false,
      incluir_schedule_na_descricao: false,
    },
    ...partial,
  } as FamiliaProduto;
}

function cardPorTitulo(titulo: string) {
  const h = screen.getByRole('heading', { name: titulo });
  const card = h.closest('.rounded-lg, .rounded-xl') ?? h.parentElement?.parentElement;
  if (!card) throw new Error(`Card não encontrado: ${titulo}`);
  return within(card as HTMLElement);
}

describe('ProdutoFormTab — Fase 3 (Manômetro, Materiais Dimensionais, Legado, Duplicado e Fiscal)', () => {
  it('promove Manômetro para o Bloco 2 de Medidas respeitando trava de medidas no mostrador', () => {
    const familiaManometro = familiaBase({
      codigo_figura: 'MAN01',
      descricao_base: 'MANOMETRO GLICERINA INOX',
      categoria_produto: 'PRODUTO_TECNICO',
      tipo_dimensional: 'MANOMETRO',
      tipo_regra_codigo: 'BASE_ROSCA_POLEGADA',
      requisitos_produto: {
        usa_rosca_conexao: true,
        usa_schedule: false,
        usa_schedule_secundario: false,
        usa_polegada_principal: true,
        usa_polegada_secundaria: false,
        exige_od_mm: false,
        exige_espessura_mm: false,
        exige_comprimento_mm: false,
        exige_diametro_interno_mm: false,
        exige_diametro_mostrador_mm: true,
        incluir_schedule_na_descricao: false,
      },
    });
    const produtoSalvo = {
      id: 55,
      codigo_completo: 'MAN01.100.N.03',
      descricao: 'MANOMETRO 100MM',
    } as Produto;

    render(
      <ProdutoFormTab
        form={formBase({
          diametro_mostrador_mm: 100,
          escala: '0 A 16',
          unidade_escala: 'BAR',
          fluido: 'GLICERINA',
        })}
        setForm={vi.fn()}
        familiaSelecionada={familiaManometro}
        produto={produtoSalvo}
        campoErro="diametro_mostrador_mm"
      />,
    );

    // Visível no Bloco 2 imediatamente, sem abrir Painel Avançado
    const medidas = cardPorTitulo('Medidas');
    expect(medidas.getByText('Manômetro')).toBeInTheDocument();
    expect(document.getElementById('campo_diametro_mostrador_mm')).not.toBeNull();
    // Mostrador travado em produto salvo; escala/unidade/fluido continuam editáveis
    expect(medidas.getByDisplayValue('100')).toBeDisabled();
    expect(medidas.getByDisplayValue('0 A 16')).toBeEnabled();
    expect(medidas.getByDisplayValue('BAR')).toBeEnabled();
    expect(medidas.getByDisplayValue('GLICERINA')).toBeEnabled();

    // Abrir Painel Avançado não deve duplicar o bloco Manômetro
    fireEvent.click(screen.getByRole('button', { name: /Painel Avançado/i }));
    expect(screen.getAllByText('Manômetro')).toHaveLength(1);
  });

  it('filtra campos dimensionais em CHAPA_MM e METALON_MM (altura x largura x espessura)', () => {
    const { rerender } = render(
      <ProdutoFormTab
        form={formBase()}
        setForm={vi.fn()}
        familiaSelecionada={familiaBase({ tipo_dimensional: 'CHAPA_MM' })}
      />,
    );

    let medidas = cardPorTitulo('Medidas');
    expect(medidas.getByText('Espessura (mm)')).toBeInTheDocument();
    expect(medidas.getByText('Largura (mm)')).toBeInTheDocument();
    expect(medidas.getByText('Comprimento (mm)')).toBeInTheDocument();
    expect(medidas.queryByText('Altura (mm)')).toBeNull();
    expect(medidas.queryByText('Furo (mm)')).toBeNull();
    expect(medidas.queryByText('Aba (mm)')).toBeNull();

    rerender(
      <ProdutoFormTab
        form={formBase()}
        setForm={vi.fn()}
        familiaSelecionada={familiaBase({ tipo_dimensional: 'METALON_MM' })}
      />,
    );

    medidas = cardPorTitulo('Medidas');
    expect(medidas.getByText('Altura (mm)')).toBeInTheDocument();
    expect(medidas.getByText('Largura (mm)')).toBeInTheDocument();
    expect(medidas.getByText('Espessura (mm)')).toBeInTheDocument();
    expect(medidas.queryByText('Comprimento (mm)')).toBeNull();
    expect(medidas.queryByText('Furo (mm)')).toBeNull();
    expect(medidas.queryByText('Aba (mm)')).toBeNull();

    rerender(
      <ProdutoFormTab
        form={formBase()}
        setForm={vi.fn()}
        familiaSelecionada={familiaBase({ tipo_dimensional: 'PERFIL_RETANGULAR_MM' })}
      />,
    );

    medidas = cardPorTitulo('Medidas');
    expect(medidas.getByText('Altura (mm)')).toBeInTheDocument();
    expect(medidas.getByText('Largura (mm)')).toBeInTheDocument();
    expect(medidas.getByText('Espessura (mm)')).toBeInTheDocument();
    expect(medidas.queryByText('Comprimento (mm)')).toBeNull();
    expect(medidas.queryByText('Furo (mm)')).toBeNull();
    expect(medidas.queryByText('Aba (mm)')).toBeNull();
  });

  it('exibe campos de CANTONEIRA_POLEGADA sem duplicar polegadas genéricas e suporta DIMENSIONAL_LIVRE_CONTROLADO', () => {
    const familiaCantoneiraPol = familiaBase({
      tipo_dimensional: 'CANTONEIRA_POLEGADA',
      requisitos_produto: {
        usa_rosca_conexao: false,
        usa_schedule: false,
        usa_schedule_secundario: false,
        usa_polegada_principal: true,
        usa_polegada_secundaria: true,
        exige_od_mm: false,
        exige_espessura_mm: false,
        exige_comprimento_mm: false,
        exige_diametro_interno_mm: false,
        exige_diametro_mostrador_mm: false,
        incluir_schedule_na_descricao: false,
      },
    });

    const { rerender } = render(
      <ProdutoFormTab
        form={formBase()}
        setForm={vi.fn()}
        familiaSelecionada={familiaCantoneiraPol}
      />,
    );

    let medidas = cardPorTitulo('Medidas');
    expect(medidas.getByText('Dimensões da cantoneira (polegada)')).toBeInTheDocument();
    expect(medidas.getByText('Aba (polegada)')).toBeInTheDocument();
    expect(medidas.getByText('Espessura (polegada)')).toBeInTheDocument();
    expect(medidas.queryByText('Polegada principal')).toBeNull();
    expect(medidas.queryByText('Polegada secundária')).toBeNull();

    const setFormSpy = vi.fn();
    rerender(
      <ProdutoFormTab
        form={formBase({ dimensao_codigo: '100X50X3', dimensao_descricao: '100 X 50 X 3MM' })}
        setForm={setFormSpy}
        familiaSelecionada={familiaBase({ tipo_dimensional: 'DIMENSIONAL_LIVRE_CONTROLADO' })}
      />,
    );

    medidas = cardPorTitulo('Medidas');
    expect(medidas.getByText('Dimensão livre controlada')).toBeInTheDocument();
    expect(medidas.getByText('Código da dimensão')).toBeInTheDocument();
    expect(medidas.getByText('Descrição da dimensão')).toBeInTheDocument();
    expect(medidas.getByDisplayValue('100X50X3')).toBeEnabled();
    expect(medidas.getByDisplayValue('100 X 50 X 3MM')).toBeEnabled();
  });

  it('exibe prévia de código LEGADO via genCodigoLegadoPreview e link direto para produto duplicado', () => {
    render(
      <ProdutoFormTab
        form={formBase({
          modo_codigo: 'LEGADO',
          familia_id: null,
          figura: '6119',
          sufixo: 'F04',
          schedule: '40',
          polegada_principal: '1 1/2"',
          polegada_secundaria: '3/4"',
        })}
        setForm={vi.fn()}
        duplicateCodigo="6119.F04.40.1 1/2x3/4"
        duplicateProdutoId={321}
      />,
    );

    const ident = cardPorTitulo('Identificação');
    expect(ident.getByText('6119.F04.40.1 1/2x3/4')).toBeInTheDocument();
    const link = ident.getByRole('link', { name: /Abrir produto existente/i });
    expect(link).toHaveAttribute('href', '/produtos/321');
  });

  it('oculta campos fiscais legados vazios e exibe somente leitura quando já preenchidos', () => {
    const { rerender } = render(
      <ProdutoFormTab
        form={formBase({ ncm_especifico: '', unidade_especifica: '' })}
        setForm={vi.fn()}
      />,
    );

    fireEvent.click(screen.getByRole('button', { name: /Painel Avançado/i }));
    let fiscalAv = cardPorTitulo('Fiscal (avançado)');
    expect(fiscalAv.queryByText('NCM específico')).toBeNull();
    expect(fiscalAv.queryByText('Unidade específica')).toBeNull();

    rerender(
      <ProdutoFormTab
        form={formBase({ ncm_especifico: '84818099', unidade_especifica: 'MT' })}
        setForm={vi.fn()}
      />,
    );

    fiscalAv = cardPorTitulo('Fiscal (avançado)');
    expect(fiscalAv.getByDisplayValue('84818099')).toBeDisabled();
    expect(fiscalAv.getByDisplayValue('MT')).toBeDisabled();
  });
});
