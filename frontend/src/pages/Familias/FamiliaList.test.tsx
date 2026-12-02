import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { familiasProdutoService } from '@/services/api/produtos';
import type { FamiliaProduto } from '@/types';
import FamiliaList from './FamiliaList';

vi.mock('@/services/api/produtos', () => ({
  familiasProdutoService: {
    getAll: vi.fn(),
    update: vi.fn(),
    delete: vi.fn(),
  },
}));

describe('FamiliaList (Fase 4)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(familiasProdutoService.getAll).mockResolvedValue([
      {
        id: 1,
        codigo_figura: '0153',
        descricao_base: 'NIPLE REDUCAO EXCENTRICO ACO CARBONO',
        tipo_peca: 'Conexão',
        categoria_produto: 'PRODUTO_TECNICO',
        tipo_regra_codigo: 'BASE_DOIS_SCHEDULES_DUAS_POLEGADAS',
        tipo_dimensional: 'REDUCAO_NPS',
        material_base: 'ACO CARBONO A105',
        ncm_padrao: 10,
        ncm_padrao_info: { id: 10, codigo: '73079900', descricao: 'Outros acessórios para tubos' },
        ativo: true,
      },
      {
        id: 2,
        codigo_figura: 'CH01',
        descricao_base: 'CHAPA ACO CARBONO',
        categoria_produto: 'MATERIAL_DIMENSIONAL',
        tipo_regra_codigo: 'BASE_POLEGADA',
        tipo_dimensional: 'CHAPA_MM',
        ncm_padrao: null,
        ncm_padrao_info: null,
        ativo: true,
      },
    ] as unknown as FamiliaProduto[]);
  });

  it('exibe regra de código, tipo dimensional, NCM padrão e badge Sem NCM', async () => {
    render(
      <MemoryRouter>
        <FamiliaList />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('0153')).toBeInTheDocument();
    });

    expect(screen.getByText('Regra de código')).toBeInTheDocument();
    expect(screen.getByText('Tipo dimensional')).toBeInTheDocument();
    expect(screen.getByText('NCM padrão')).toBeInTheDocument();
    expect(screen.getByText('73079900')).toBeInTheDocument();
    expect(screen.getByText('Sem NCM')).toBeInTheDocument();
    expect(screen.getByText('Base + dois schedules + duas polegadas')).toBeInTheDocument();
    expect(screen.getByText(/Chapa mm/i)).toBeInTheDocument();
  });
});
