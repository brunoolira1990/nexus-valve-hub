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

  it('valida campos obrigatórios de CANTONEIRA_POLEGADA, PERFIL_RETANGULAR_MM e DIMENSIONAL_LIVRE_CONTROLADO antes de chamar API', async () => {
    const famCantPol: FamiliaProduto = {
      ...FAMILIA_DOIS_SCHEDULES,
      id: 501,
      codigo_figura: '7107',
      categoria_produto: 'MATERIAL_DIMENSIONAL',
      tipo_dimensional: 'CANTONEIRA_POLEGADA',
      tipo_regra_codigo: 'BASE_POLEGADA',
    };
    const famPerfil: FamiliaProduto = {
      ...FAMILIA_DOIS_SCHEDULES,
      id: 502,
      codigo_figura: '7108',
      categoria_produto: 'MATERIAL_DIMENSIONAL',
      tipo_dimensional: 'PERFIL_RETANGULAR_MM',
      tipo_regra_codigo: 'BASE_POLEGADA',
    };
    const famLivre: FamiliaProduto = {
      ...FAMILIA_DOIS_SCHEDULES,
      id: 503,
      codigo_figura: '7106',
      categoria_produto: 'MATERIAL_DIMENSIONAL',
      tipo_dimensional: 'DIMENSIONAL_LIVRE_CONTROLADO',
      tipo_regra_codigo: 'BASE_POLEGADA',
    };

    const { result } = renderHook(() =>
      useProdutoForm(undefined, [famCantPol, famPerfil, famLivre], undefined, []),
    );

    act(() => {
      result.current.setForm((prev) => ({
        ...prev,
        modo_codigo: 'INTERNO',
        familia_id: 501,
        descricao: 'CANTONEIRA POLEGADA TESTE',
        dim_aba_polegada_ref: null,
        dim_espessura_polegada_ref: null,
      }));
    });
    let r1: Awaited<ReturnType<typeof result.current.salvar>> | undefined;
    await act(async () => {
      r1 = await result.current.salvar();
    });
    expect(r1?.sucesso).toBe(false);
    expect(r1?.campo).toBe('dim_aba_polegada_ref');

    act(() => {
      result.current.setForm((prev) => ({
        ...prev,
        familia_id: 502,
        descricao: 'PERFIL RETANGULAR TESTE',
        dim_altura_mm: null,
        dim_largura_mm: 40,
        dim_espessura_mm: 2,
      }));
    });
    let r2: Awaited<ReturnType<typeof result.current.salvar>> | undefined;
    await act(async () => {
      r2 = await result.current.salvar();
    });
    expect(r2?.sucesso).toBe(false);
    expect(r2?.campo).toBe('dim_altura_mm');

    act(() => {
      result.current.setForm((prev) => ({
        ...prev,
        familia_id: 503,
        descricao: 'PERFIL LIVRE TESTE',
        dimensao_codigo: '',
        dimensao_descricao: '',
      }));
    });
    let r3: Awaited<ReturnType<typeof result.current.salvar>> | undefined;
    await act(async () => {
      r3 = await result.current.salvar();
    });
    expect(r3?.sucesso).toBe(false);
    expect(r3?.campo).toBe('dimensao_codigo');
    expect(produtosService.create).not.toHaveBeenCalled();
  });

  it('detecta código duplicado em tempo real no modo LEGADO e não mascara erro não-duplicado no modo MANUAL', async () => {
    vi.mocked(produtosService.search).mockResolvedValue([
      { id: 88, codigo_completo: '8801.1/2', descricao: 'EXISTENTE LEGADO' } as never,
    ]);

    const { result } = renderHook(() => useProdutoForm(undefined, [], undefined, []));

    act(() => {
      result.current.setForm((prev) => ({
        ...prev,
        modo_codigo: 'LEGADO',
        figura: '8801',
        polegada_principal: '1/2"',
        descricao: 'LEGADO DUPLICADO',
      }));
    });

    await waitFor(() => {
      expect(result.current.duplicateCodigo).toBe('8801.1/2');
      expect(result.current.duplicateProdutoId).toBe(88);
    });

    // No modo MANUAL, erro 400 por descrição > 120 chars NÃO deve virar erro de duplicidade
    vi.mocked(produtosService.create).mockRejectedValueOnce({
      response: {
        data: {
          descricao: ['Descrição excede 120 chars do <xProd> (130/120); reduza atributos ou use infAdProd.'],
        },
      },
    });

    act(() => {
      result.current.setForm((prev) => ({
        ...prev,
        modo_codigo: 'MANUAL',
        codigo_completo: 'FAB-UNICO-999',
        descricao: 'X'.repeat(130),
      }));
    });

    let ret: Awaited<ReturnType<typeof result.current.salvar>> | undefined;
    await act(async () => {
      ret = await result.current.salvar();
    });
    expect(ret?.sucesso).toBe(false);
    expect(ret?.erro).toContain('120 chars');
    expect(result.current.duplicateCodigo).toBeNull();
  });

  it('evita race condition em getById e na busca de código duplicado ao trocar de produto/código', async () => {
    let resolveProd10!: (value: unknown) => void;
    let resolveProd20!: (value: unknown) => void;
    vi.mocked(produtosService.getById)
      .mockImplementationOnce(
        () =>
          new Promise((resolve) => {
            resolveProd10 = resolve;
          }) as never,
      )
      .mockImplementationOnce(
        () =>
          new Promise((resolve) => {
            resolveProd20 = resolve;
          }) as never,
      );

    const { result, rerender } = renderHook(
      ({ prodId }: { prodId?: number }) => useProdutoForm(prodId, [], undefined, []),
      { initialProps: { prodId: 10 as number | undefined } },
    );

    // Troca rapidamente para o produto 20 antes de 10 responder
    rerender({ prodId: 20 });

    await act(async () => {
      resolveProd20({
        id: 20,
        modo_codigo: 'MANUAL',
        codigo_completo: 'COD-20',
        descricao: 'PRODUTO 20 ATUAL',
      });
    });

    await waitFor(() => {
      expect(result.current.editing?.id).toBe(20);
      expect(result.current.form.descricao).toBe('PRODUTO 20 ATUAL');
    });

    // Resposta atrasada do produto 10 NÃO pode sobrescrever o produto 20
    await act(async () => {
      resolveProd10({
        id: 10,
        modo_codigo: 'MANUAL',
        codigo_completo: 'COD-10',
        descricao: 'PRODUTO 10 OBSOLETO',
      });
    });

    expect(result.current.editing?.id).toBe(20);
    expect(result.current.form.descricao).toBe('PRODUTO 20 ATUAL');
  });
});
