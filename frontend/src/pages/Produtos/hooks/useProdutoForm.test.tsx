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
