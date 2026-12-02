import { act, renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { FamiliaProduto } from '@/types';
import { produtosService } from '@/services/api/produtos';
import { useProdutoForm } from './useProdutoForm';

vi.mock('@/services/api/produtos', () => ({
  produtosService: {
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    previewCodigo: vi.fn(),
    search: vi.fn().mockResolvedValue([]),
  },
  familiasProdutoService: {
    getAll: vi.fn().mockResolvedValue([]),
  },
}));

const FAMILIA_DOIS_SCHEDULES: FamiliaProduto = {
  id: 193,
  codigo_figura: '0050',
  descricao_base: 'NIPLE REDUCAO EXCENTRICO ACO CARBONO',
  tipo_regra_codigo: 'BASE_DOIS_SCHEDULES_DUAS_POLEGADAS',
  tipo_dimensional: 'REDUCAO_NPS',
  categoria_produto: 'PRODUTO_TECNICO',
  usa_rosca_conexao: false,
  usa_schedule: true,
  usa_polegada_principal: true,
  usa_polegada_secundaria: true,
  separador_base_medidas: '.',
  ativo: true,
  requisitos_produto: {
    usa_rosca_conexao: false,
    usa_schedule: true,
    usa_schedule_secundario: true,
    usa_polegada_principal: true,
    usa_polegada_secundaria: true,
    exige_od_mm: false,
    exige_espessura_mm: false,
    exige_comprimento_mm: false,
    exige_diametro_interno_mm: false,
    exige_diametro_mostrador_mm: false,
    incluir_schedule_na_descricao: true,
  },
};

describe('useProdutoForm — geração automática de código e descrição em dois schedules', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('limpa rosca não aplicável e preenche automaticamente código, descrição e complemento ao preencher medidas e extremidades', async () => {
    vi.mocked(produtosService.previewCodigo).mockResolvedValue({
      codigo: '005040X80.0908',
      descricao_sugerida:
        'NIPLE REDUCAO EXCENTRICO ACO CARBONO CHANFRADA SCH 40 X PLANA/LISA SW SCH 80 2" X 1.1/2"',
      complemento_sugerido:
        'EXTREMIDADE MAIOR CHANFRADA SCH 40, EXTREMIDADE MENOR PLANA/LISA PREPARADO PARA ENCAIXE SOLDA SCH 80',
      descricao_tamanho: 88,
      descricao_limite: 120,
      descricao_contagem: '88/120',
      descricao_status: 'ok',
      descricao_alerta: '',
      mensagem: '',
    });

    const { result } = renderHook(() => useProdutoForm(undefined, [FAMILIA_DOIS_SCHEDULES], undefined, []));

    act(() => {
      result.current.setForm((prev) => ({
        ...prev,
        rosca_conexao_id: 2, // rosca residual de outra família não deve vazar para regra sem rosca
        familia_id: 193,
        polegada_principal_ref_id: 9,
        polegada_secundaria_ref_id: 8,
        schedule_ref_id: 40,
        schedule_secundario_ref_id: 80,
        dimensoes_json: {
          extremidade_maior: 'CHANFRADA',
          extremidade_menor: 'PLANA_LISA_ENCAIXE_SOLDA',
        },
      }));
    });

    await waitFor(() => {
      expect(produtosService.previewCodigo).toHaveBeenCalled();
    });

    const payloadEnviado = vi.mocked(produtosService.previewCodigo).mock.calls.at(-1)?.[0];
    expect(payloadEnviado).toMatchObject({
      familia_id: 193,
      rosca_conexao_id: null,
      schedule_ref_id: 40,
      schedule_secundario_ref_id: 80,
      polegada_principal_ref_id: 9,
      polegada_secundaria_ref_id: 8,
      dimensoes_json: {
        extremidade_maior: 'CHANFRADA',
        extremidade_menor: 'PLANA_LISA_ENCAIXE_SOLDA',
      },
    });

    await waitFor(() => {
      expect(result.current.preview.codigo).toBe('005040X80.0908');
      expect(result.current.form.descricao).toBe(
        'NIPLE REDUCAO EXCENTRICO ACO CARBONO CHANFRADA SCH 40 X PLANA/LISA SW SCH 80 2" X 1.1/2"',
      );
      expect(result.current.form.complemento_descricao).toBe(
        'EXTREMIDADE MAIOR CHANFRADA SCH 40, EXTREMIDADE MENOR PLANA/LISA PREPARADO PARA ENCAIXE SOLDA SCH 80',
      );
    });

    // Edição manual na descrição não é sobrescrita por novas prévias
    act(() => {
      result.current.setForm((prev) => ({
        ...prev,
        descricao: 'DESCRICAO MANUAL DO OPERADOR',
        dimensoes_json: {
          extremidade_maior: 'CHANFRADA',
          extremidade_menor: 'PLANA_LISA',
        },
      }));
    });

    await waitFor(() => {
      expect(vi.mocked(produtosService.previewCodigo).mock.calls.length).toBeGreaterThanOrEqual(2);
    });
    expect(result.current.form.descricao).toBe('DESCRICAO MANUAL DO OPERADOR');
  });
});

describe('useProdutoForm — Fase 3 (validação, erro imediato e fallback de família inativa)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('retorna erro diretamente em salvar() na primeira tentativa sem depender de render anterior', async () => {
    const { result } = renderHook(() => useProdutoForm(undefined, [FAMILIA_DOIS_SCHEDULES], undefined, []));

    let retorno: Awaited<ReturnType<typeof result.current.salvar>> | undefined;
    await act(async () => {
      retorno = await result.current.salvar();
    });

    expect(retorno).toMatchObject({
      sucesso: false,
      campo: 'descricao',
      erro: 'Informe a descrição do produto.',
    });
    expect(result.current.erro).toBe('Informe a descrição do produto.');
  });

  it('permite omitir comprimento_mm quando a família define comprimento_padrao_barra_m e não bloqueia sem material_ref', async () => {
    const familiaBarra: FamiliaProduto = {
      ...FAMILIA_DOIS_SCHEDULES,
      id: 301,
      codigo_figura: 'BARRA01',
      descricao_base: 'BARRA REDONDA ACO CARBONO',
      tipo_regra_codigo: 'BASE_OD_MM_ESPESSURA',
      tipo_dimensional: 'OD_MM_X_ESPESSURA_X_COMPRIMENTO',
      comprimento_padrao_barra_m: 6,
      material_base_ref: null,
      requisitos_produto: {
        usa_rosca_conexao: false,
        usa_schedule: false,
        usa_schedule_secundario: false,
        usa_polegada_principal: false,
        usa_polegada_secundaria: false,
        exige_od_mm: true,
        exige_espessura_mm: false,
        exige_comprimento_mm: true,
        exige_diametro_interno_mm: false,
        exige_diametro_mostrador_mm: false,
        incluir_schedule_na_descricao: false,
      },
    };
    vi.mocked(produtosService.create).mockResolvedValueOnce({
      id: 999,
      codigo_completo: 'BARRA01.25.6000',
      descricao: 'BARRA REDONDA ACO CARBONO OD 25MM',
    } as never);

    const { result } = renderHook(() => useProdutoForm(undefined, [familiaBarra], undefined, []));

    act(() => {
      result.current.setForm((prev) => ({
        ...prev,
        modo_codigo: 'INTERNO',
        familia_id: 301,
        descricao: 'BARRA REDONDA ACO CARBONO OD 25MM',
        od_mm: 25,
        comprimento_mm: null,
        material_ref: null,
        material: '',
      }));
    });

    let retorno: Awaited<ReturnType<typeof result.current.salvar>> | undefined;
    await act(async () => {
      retorno = await result.current.salvar();
    });

    expect(retorno).toEqual({ sucesso: true, id: 999 });
    expect(produtosService.create).toHaveBeenCalledTimes(1);
    expect(vi.mocked(produtosService.create).mock.calls[0][0]).toMatchObject({
      familia_id: 301,
      od_mm: 25,
      comprimento_mm: null,
      material_ref: null,
    });
  });

  it('exige comprimento_mm quando a família exige comprimento e não define comprimento_padrao_barra_m', async () => {
    const familiaSemBarraPadrao: FamiliaProduto = {
      ...FAMILIA_DOIS_SCHEDULES,
      id: 302,
      codigo_figura: 'BARRA02',
      comprimento_padrao_barra_m: null,
      requisitos_produto: {
        usa_rosca_conexao: false,
        usa_schedule: false,
        usa_schedule_secundario: false,
        usa_polegada_principal: false,
        usa_polegada_secundaria: false,
        exige_od_mm: true,
        exige_espessura_mm: false,
        exige_comprimento_mm: true,
        exige_diametro_interno_mm: false,
        exige_diametro_mostrador_mm: false,
        incluir_schedule_na_descricao: false,
      },
    };

    const { result } = renderHook(() => useProdutoForm(undefined, [familiaSemBarraPadrao], undefined, []));

    act(() => {
      result.current.setForm((prev) => ({
        ...prev,
        modo_codigo: 'INTERNO',
        familia_id: 302,
        descricao: 'BARRA REDONDA SEM PADRAO',
        od_mm: 25,
        comprimento_mm: null,
      }));
    });

    let retorno: Awaited<ReturnType<typeof result.current.salvar>> | undefined;
    await act(async () => {
      retorno = await result.current.salvar();
    });

    expect(retorno?.sucesso).toBe(false);
    expect(retorno?.campo).toBe('comprimento_mm');
    expect(retorno?.erro).toContain('Comprimento (mm)');
    expect(produtosService.create).not.toHaveBeenCalled();
  });

  it('faz fallback de familiaSelecionada para editing.familia_detalhes quando a família está inativa', async () => {
    const familiaInativaDetalhes = {
      ...FAMILIA_DOIS_SCHEDULES,
      id: 404,
      codigo_figura: 'INAT01',
      descricao_base: 'FAMILIA INATIVA HISTORICA',
      nome: 'INAT01 — FAMILIA INATIVA HISTORICA',
      ativo: false,
    };
    vi.mocked(produtosService.getById).mockResolvedValueOnce({
      id: 77,
      modo_codigo: 'INTERNO',
      codigo_completo: 'INAT0140X80.0908',
      descricao: 'PRODUTO DE FAMILIA INATIVA',
      familia_id: 404,
      familia_detalhes: familiaInativaDetalhes,
    } as never);

    // Lista de famílias ativas NÃO contém a família 404
    const { result } = renderHook(() => useProdutoForm(77, [FAMILIA_DOIS_SCHEDULES], undefined, []));

    await waitFor(() => {
      expect(result.current.carregando).toBe(false);
      expect(result.current.editing?.id).toBe(77);
    });

    expect(result.current.familiaSelecionada?.id).toBe(404);
    expect(result.current.familiaSelecionada?.codigo_figura).toBe('INAT01');
  });
});
