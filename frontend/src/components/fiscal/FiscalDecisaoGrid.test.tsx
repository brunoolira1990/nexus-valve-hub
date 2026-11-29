import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { FiscalDecisaoGrid } from '@/components/fiscal/FiscalDecisaoGrid';
import { nfeEntradaConferenciaService } from '@/services/api/nfeEntradaConferencia';
import type { DecisaoFiscalItemPayload } from '@/types';

vi.mock('@/services/api/nfeEntradaConferencia', () => ({
  nfeEntradaConferenciaService: {
    decidirFiscal: vi.fn(),
  },
}));

const payloadBase = (patch: Partial<DecisaoFiscalItemPayload> = {}): DecisaoFiscalItemPayload => ({
  fato_xml: {
    produto: { CFOP: '5102', NCM: '84818099' },
    imposto: {
      ICMS: { ICMS00: { CST: '00', orig: '0', modBC: '0', vBC: '100.00', pICMS: '18.00', vICMS: '18.00' } },
      IPI: { IPITrib: { CST: '50', vBC: '100.00', pIPI: '5.00', vIPI: '5.00' } },
      PIS: { PISAliq: { CST: '01', vBC: '100.00', pPIS: '1.65', vPIS: '1.65' } },
      COFINS: { COFINSAliq: { CST: '01', vBC: '100.00', pCOFINS: '7.60', vCOFINS: '7.60' } },
    },
  },
  sugestao: {
    cenario_id: 1,
    score: 120,
    origem: 'REGRA_ESPECIFICA',
    regras_equivalentes: [10],
    valores: {
      cfop_entrada: '2102',
      cst_icms_esperado: '00',
      aliquota_icms: '18',
      cst_ipi_esperado: '00',
      aliquota_ipi: '5',
      cst_pis_esperado: '50',
      aliquota_pis: '1.65',
      cst_cofins_esperado: '50',
      aliquota_cofins: '7.6',
    },
  },
  ambiguidade: [],
  decisao_humana: null,
  situacao_atual: {
    item_id: 42,
    empresa_id: 1,
    cenario_id: 1,
    motivo: '',
    situacao: 'PENDENTE_DECISAO',
    motivo_revisao: '',
    estoque_bloqueado: false,
    motivo_bloqueio_estoque: '',
    campos_efetivos: {},
  },
  ...patch,
});

describe('FiscalDecisaoGrid (V3 — acordeons recolhidos por padrão + justificativa apenas na revisão)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it('inicia com os 6 acordeons fechados por padrão, abre ICMS sob demanda e possui Expandir Todas', () => {
    render(<FiscalDecisaoGrid itemId={42} dados={payloadBase()} onConfirmado={vi.fn()} />);

    for (const id of ['classificacao', 'icms', 'st_fcp', 'ipi', 'pis', 'cofins']) {
      expect(screen.getByTestId(`grupo-tributario-${id}-42`)).toBeInTheDocument();
      expect(screen.getByTestId(`toggle-grupo-${id}-42`)).toHaveAttribute('aria-expanded', 'false');
    }
    expect(screen.queryByLabelText('CST ICMS (Decisão Humana)')).toBeNull();

    // Expandir família específica ICMS -> inputs ficam visíveis
    fireEvent.click(screen.getByTestId('toggle-grupo-icms-42'));
    expect(screen.getByTestId('toggle-grupo-icms-42')).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByLabelText('CST ICMS (Decisão Humana)')).toBeInTheDocument();

    // Expandir Todas abre as demais famílias
    fireEvent.click(screen.getByTestId('btn-toggle-todas-familias-42'));
    for (const id of ['classificacao', 'icms', 'st_fcp', 'ipi', 'pis', 'cofins']) {
      expect(screen.getByTestId(`toggle-grupo-${id}-42`)).toHaveAttribute('aria-expanded', 'true');
    }
    expect(screen.getByLabelText('CST IPI (Decisão Humana)')).toBeInTheDocument();
  });

  it('Teste 1 (V2): item sem decisão prévia permite alterar CST ICMS sem exigir justificativa (badge Novo Ajuste)', async () => {
    const onConfirmado = vi.fn();
    const ajustado = payloadBase({
      decisao_humana: {
        id: 1,
        origem: 'MANUAL',
        alterado_manualmente: true,
        regra_id: 10,
        cenario_id: 1,
        valores: { cfop_entrada: '2102', cst_icms: '60' },
        motivo: '',
        confirmado_em: '2026-11-26T17:50:00Z',
        confirmado_por_id: 1,
        confirmado_por_nome: 'admin',
      },
      situacao_atual: { ...payloadBase().situacao_atual, situacao: 'AJUSTADO' },
    });
    vi.mocked(nfeEntradaConferenciaService.decidirFiscal).mockResolvedValue(ajustado);

    render(<FiscalDecisaoGrid itemId={42} numeroItem={1} dados={payloadBase()} onConfirmado={onConfirmado} />);

    fireEvent.click(screen.getByTestId('toggle-grupo-icms-42'));
    const cstInput = screen.getByLabelText('CST ICMS (Decisão Humana)');
    fireEvent.change(cstInput, { target: { value: '60' } });

    const badgeNovo = screen.getByTestId('badge-novo-ajuste-42');
    expect(badgeNovo).toHaveTextContent('Novo Ajuste');
    expect(badgeNovo).toHaveAttribute('title', 'Justificativa opcional neste momento');
    expect(screen.queryByTestId('justificativa-correcao-box-42')).toBeNull();

    const btn = screen.getByTestId('btn-confirmar-decisao-42');
    expect(btn).toBeEnabled();
    fireEvent.click(btn);

    await waitFor(() =>
      expect(nfeEntradaConferenciaService.decidirFiscal).toHaveBeenCalledWith(
        42,
        expect.objectContaining({
          motivo: '',
          valores: expect.objectContaining({ cst_icms: '60' }),
        }),
      ),
    );
    expect(onConfirmado).toHaveBeenCalledWith(ajustado);
  });

  it('Teste 2 (V2): item com decisão prévia CONFIRMADO exige justificativa ao alterar CST ICMS novamente (badge Revisão Auditada)', async () => {
    const onConfirmado = vi.fn();
    const jaConfirmado = payloadBase({
      decisao_humana: {
        id: 7,
        origem: 'SUGESTAO',
        alterado_manualmente: false,
        regra_id: 10,
        cenario_id: 1,
        valores: {
          cfop_entrada: '2102',
          cst_icms: '00',
          aliquota_icms: '18',
          cst_ipi: '00',
          aliquota_ipi: '5',
          cst_pis: '50',
          aliquota_pis: '1.65',
          cst_cofins: '50',
          aliquota_cofins: '7.6',
        },
        motivo: '',
        confirmado_em: '2026-11-26T17:40:00Z',
        confirmado_por_id: 1,
        confirmado_por_nome: 'admin',
      },
      situacao_atual: { ...payloadBase().situacao_atual, situacao: 'CONFIRMADO' },
    });
    const revisado = {
      ...jaConfirmado,
      situacao_atual: { ...jaConfirmado.situacao_atual, situacao: 'AJUSTADO' as const },
    };
    vi.mocked(nfeEntradaConferenciaService.decidirFiscal).mockResolvedValue(revisado);

    render(<FiscalDecisaoGrid itemId={42} numeroItem={1} dados={jaConfirmado} onConfirmado={onConfirmado} />);

    fireEvent.click(screen.getByTestId('toggle-grupo-icms-42'));
    const cstInput = screen.getByLabelText('CST ICMS (Decisão Humana)');
    fireEvent.change(cstInput, { target: { value: '60' } });

    const badgeRev = screen.getByTestId('badge-revisao-auditada-42');
    expect(badgeRev).toHaveTextContent('Revisão Auditada');
    expect(badgeRev).toHaveAttribute(
      'title',
      'Alteração de decisão anterior exige justificativa obrigatória',
    );
    const motivoInput = screen.getByLabelText(/Justificativa da correção/i);
    expect(motivoInput).toBeInTheDocument();
    expect(screen.getByTestId('btn-confirmar-decisao-42')).toBeDisabled();

    fireEvent.change(motivoInput, { target: { value: 'Reclassificação para ST após conferência contábil' } });
    expect(screen.getByTestId('btn-confirmar-decisao-42')).toBeEnabled();
    fireEvent.click(screen.getByTestId('btn-confirmar-decisao-42'));

    await waitFor(() =>
      expect(nfeEntradaConferenciaService.decidirFiscal).toHaveBeenCalledWith(
        42,
        expect.objectContaining({
          motivo: 'Reclassificação para ST após conferência contábil',
          valores: expect.objectContaining({ cst_icms: '60' }),
        }),
      ),
    );
    expect(onConfirmado).toHaveBeenCalledWith(revisado);
  });

  it('trava inputs e exibe aviso fixo em BLOQUEADO_ESTOQUE', () => {
    const bloqueado = payloadBase({
      situacao_atual: {
        ...payloadBase().situacao_atual,
        situacao: 'BLOQUEADO_ESTOQUE',
        estoque_bloqueado: true,
        motivo_bloqueio_estoque: 'ESTOQUE_JA_APLICADO',
      },
    });
    render(<FiscalDecisaoGrid itemId={42} dados={bloqueado} onConfirmado={vi.fn()} />);

    expect(screen.getByTestId('aviso-bloqueado-estoque-42')).toHaveTextContent('Edição requer estorno prévio');
    fireEvent.click(screen.getByTestId('toggle-grupo-classificacao-42'));
    expect(screen.getByLabelText('CFOP Entrada (Decisão Humana)')).toBeDisabled();
    expect(screen.queryByTestId('btn-confirmar-decisao-42')).toBeNull();
  });

  it('abre modal de resolução de conflito em AMBIGUIDADE e envia regra escolhida', async () => {
    const onConfirmado = vi.fn();
    const amb = payloadBase({
      sugestao: null,
      ambiguidade: [
        { regra_id: 11, nome: 'Regra A', valores: { cfop_entrada: '2102', cst_icms_esperado: '00' } },
        { regra_id: 12, nome: 'Regra B', valores: { cfop_entrada: '2403', cst_icms_esperado: '60' } },
      ],
      situacao_atual: {
        ...payloadBase().situacao_atual,
        motivo: 'REGRAS_EMPATADAS_COM_VALORES_DIFERENTES',
      },
    });
    const confirmado = payloadBase({
      situacao_atual: { ...payloadBase().situacao_atual, situacao: 'CONFIRMADO' },
    });
    vi.mocked(nfeEntradaConferenciaService.decidirFiscal).mockResolvedValue(confirmado);

    render(<FiscalDecisaoGrid itemId={42} dados={amb} onConfirmado={onConfirmado} />);

    fireEvent.click(screen.getByTestId('btn-resolver-conflito-42'));
    expect(screen.getByText('Resolver Conflito de Regras Fiscais')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('btn-escolher-regra-12'));
    await waitFor(() =>
      expect(nfeEntradaConferenciaService.decidirFiscal).toHaveBeenCalledWith(
        42,
        expect.objectContaining({ regra_id: 12 }),
      ),
    );
    expect(onConfirmado).toHaveBeenCalledWith(confirmado);
  });

  it('exibe badge vermelho e motivo em REVISAO_NECESSARIA', () => {
    const rev = payloadBase({
      situacao_atual: {
        ...payloadBase().situacao_atual,
        situacao: 'REVISAO_NECESSARIA',
        motivo_revisao: 'Produto alterado desde sua última confirmação',
      },
    });
    render(<FiscalDecisaoGrid itemId={42} dados={rev} onConfirmado={vi.fn()} />);

    const badge = screen.getByTestId('fiscal-decisao-situacao-42');
    expect(badge).toHaveTextContent('REVISAO_NECESSARIA');
    expect(badge).toHaveAttribute('title', 'Produto alterado desde sua última confirmação');
    expect(screen.getByTestId('aviso-revisao-necessaria-42')).toHaveTextContent(
      'Produto alterado desde sua última confirmação',
    );
  });
});
