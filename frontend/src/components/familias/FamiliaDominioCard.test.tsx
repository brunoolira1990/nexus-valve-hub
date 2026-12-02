import { createRef } from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  familiaVariacoesService,
  polegadasService,
  roscasConexaoService,
  schedulesEspessuraService,
} from '@/services/api/produtos';
import { FamiliaDominioCard, type FamiliaDominioHandle } from './FamiliaDominioCard';

vi.mock('@/services/api/produtos', () => ({
  roscasConexaoService: { getAll: vi.fn() },
  schedulesEspessuraService: { getAll: vi.fn() },
  polegadasService: { getAll: vi.fn() },
  familiaVariacoesService: {
    listRoscasPermitidas: vi.fn(),
    listSchedulesPermitidos: vi.fn(),
    listPolegadasPermitidas: vi.fn(),
    addRoscaPermitida: vi.fn(),
    addSchedulePermitido: vi.fn(),
    addPolegadaPermitida: vi.fn(),
    patchRoscaPermitida: vi.fn(),
    patchSchedulePermitido: vi.fn(),
    patchPolegadaPermitida: vi.fn(),
    removeRoscaPermitida: vi.fn(),
    removeSchedulePermitido: vi.fn(),
    removePolegadaPermitida: vi.fn(),
  },
}));

describe('FamiliaDominioCard (Fase 4)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(roscasConexaoService.getAll).mockResolvedValue([
      { id: 10, codigo: 'N', descricao: 'NPT', ativo: true },
    ] as never);
    vi.mocked(schedulesEspessuraService.getAll).mockResolvedValue([
      { id: 20, codigo: '40', codigo_schedule: '40', descricao: 'Schedule 40', ativo: true },
    ] as never);
    vi.mocked(polegadasService.getAll).mockResolvedValue([
      { id: 30, codigo: '04', codigo_oficial: '1/2', descricao: '1/2"', tipo_medida: 'NPS', ativo: true },
      { id: 31, codigo: '54', codigo_oficial: '1/2', descricao: 'OD 1/2"', tipo_medida: 'OD', ativo: true },
    ] as never);
  });

  it('reativa registros previamente inativos em rosca, schedule e polegada em vez de ignorá-los', async () => {
    vi.mocked(familiaVariacoesService.listRoscasPermitidas).mockResolvedValue([
      { id: 101, familia: 7, rosca_conexao: 10, padrao_da_familia: false, ativo: false },
    ] as never);
    vi.mocked(familiaVariacoesService.listSchedulesPermitidos).mockResolvedValue([
      { id: 201, familia: 7, schedule: 20, padrao_da_familia: false, ativo: false },
    ] as never);
    vi.mocked(familiaVariacoesService.listPolegadasPermitidas).mockResolvedValue([
      { id: 301, familia: 7, polegada: 30, tipo: 'ambas', ativo: false },
    ] as never);

    const ref = createRef<FamiliaDominioHandle>();
    render(
      <FamiliaDominioCard
        ref={ref}
        familiaId={7}
        tipoRegraCodigo="BASE_ROSCA_SCHEDULE_POLEGADA"
        tipoDimensional="NPS_SCHEDULE"
      />,
    );

    const chkRosca = await screen.findByLabelText('NPT');
    const chkSch = screen.getByLabelText('40 — Schedule 40');
    const chkPol = screen.getByLabelText('04 — 1/2" (NPS)');

    fireEvent.click(chkRosca);
    fireEvent.click(chkSch);
    fireEvent.click(chkPol);

    await ref.current?.salvarDominio();

    expect(familiaVariacoesService.patchRoscaPermitida).toHaveBeenCalledWith(101, {
      ativo: true,
      padrao_da_familia: false,
    });
    expect(familiaVariacoesService.patchSchedulePermitido).toHaveBeenCalledWith(201, {
      ativo: true,
      padrao_da_familia: false,
    });
    expect(familiaVariacoesService.patchPolegadaPermitida).toHaveBeenCalledWith(301, {
      ativo: true,
    });
    expect(familiaVariacoesService.addRoscaPermitida).not.toHaveBeenCalled();
    expect(familiaVariacoesService.addSchedulePermitido).not.toHaveBeenCalled();
    expect(familiaVariacoesService.addPolegadaPermitida).not.toHaveBeenCalled();
  });

  it('filtra seções pela regra da família e polegadas por tipo_medida (OD vs NPS)', async () => {
    vi.mocked(familiaVariacoesService.listRoscasPermitidas).mockResolvedValue([]);
    vi.mocked(familiaVariacoesService.listSchedulesPermitidos).mockResolvedValue([]);
    vi.mocked(familiaVariacoesService.listPolegadasPermitidas).mockResolvedValue([]);

    render(
      <FamiliaDominioCard
        familiaId={7}
        tipoRegraCodigo="BASE_POLEGADA"
        tipoDimensional="OD_POLEGADA"
      />,
    );

    await waitFor(() => {
      expect(screen.getByText(/OD 1\/2"/)).toBeInTheDocument();
    });
    expect(screen.queryByText('Roscas / conexões')).toBeNull();
    expect(screen.queryByText('Espessura da parede (schedule)')).toBeNull();
    expect(screen.queryByText('04 — 1/2" (NPS)')).toBeNull();
    expect(screen.getByText(/não bloqueia o uso de outras opções/i)).toBeInTheDocument();
  });
});
