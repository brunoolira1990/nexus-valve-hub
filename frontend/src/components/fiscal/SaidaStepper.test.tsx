import { useState } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import {
  SAIDA_ETAPA_TO_TAB,
  SAIDA_TAB_TO_ETAPA,
  SaidaStepper,
  derivarEstadoEtapasSaida,
  derivarEstadosSaidaStepper,
  type SaidaDocumentoTabId,
} from '@/components/fiscal/SaidaStepper';
import { SaidaExecutiveKpis } from '@/components/fiscal/SaidaExecutiveKpis';
import type { NFeSaidaConferenciaPayload } from '@/services/api/fiscal';

function StepperAbasHarness() {
  const [aba, setAba] = useState<SaidaDocumentoTabId>('itens');
  return (
    <div>
      <SaidaStepper
        statusConferencia="EM_CONFERENCIA"
        pendenciasSefaz={1}
        activeEtapa={SAIDA_TAB_TO_ETAPA[aba]}
        onSelectEtapa={(etapa) => setAba(SAIDA_ETAPA_TO_TAB[etapa])}
      />
      <div data-testid="aba-ativa">{aba}</div>
      <button type="button" onClick={() => setAba('fiscal')}>
        Trocar para Fiscal
      </button>
      <button type="button" onClick={() => setAba('financeiro')}>
        Trocar para Financeiro
      </button>
    </div>
  );
}

describe('SaidaStepper & derivarEstadoEtapasSaida (fonte única V4)', () => {
  it('mapeia EM_CONFERENCIA com Financeiro pendente (cinza, nunca erro)', () => {
    const etapas = derivarEstadosSaidaStepper({
      statusConferencia: 'EM_CONFERENCIA',
      pendenciasConferencia: 0,
      divergenciasFiscais: 1,
      statusNfe: 'RASCUNHO',
    });

    expect(etapas.find((e) => e.id === 'conferencia')?.status).toBe('atual');
    expect(etapas.find((e) => e.id === 'fiscal')?.status).toBe('atual');
    expect(etapas.find((e) => e.id === 'sefaz')?.status).toBe('pendente');
    expect(etapas.find((e) => e.id === 'financeiro')?.status).toBe('pendente');
  });

  it('mapeia COM_PENDENCIAS e sem cobertura como erro (vermelho) e mantém Financeiro pendente (cinza)', () => {
    const etapas = derivarEstadosSaidaStepper({
      statusConferencia: 'COM_PENDENCIAS',
      pendenciasConferencia: 3,
      itensSemCobertura: 2,
      statusNfe: 'RASCUNHO',
    });

    expect(etapas.find((e) => e.id === 'conferencia')?.status).toBe('erro');
    expect(etapas.find((e) => e.id === 'fiscal')?.status).toBe('erro');
    expect(etapas.find((e) => e.id === 'financeiro')?.status).toBe('pendente');
  });

  it('fonte única Stepper↔KPI: divergência=0 => stepper Fiscal concluido/Alinhado (nunca Não configurada) e Financeiro pendente', () => {
    const conf = {
      nfe: { id: 103, status: 'RASCUNHO', valor_total: 1500, fin_nfe: '1' },
      itens: [{ item_id: 1 }],
      prontidao: { status_conferencia: 'EM_CONFERENCIA', total_pendencias: 0 },
      reforma_tributaria: { resumo: { status: 'NAO_CONFIGURADA' } },
      emissao_sefaz: { status_emissao_sefaz: '' },
      financeiro: { financeiro_gerado: false },
      cenario_fiscal: { resumo: { itens_divergentes: 0, itens_sem_cobertura: 0 } },
    } as unknown as NFeSaidaConferenciaPayload;

    const estado = derivarEstadoEtapasSaida(conf);

    expect(estado.etapas.fiscal.status).toBe('concluido');
    expect(estado.etapas.fiscal.detalhe).toBe('Alinhado');
    expect(estado.etapas.fiscal.tooltip).toMatch(/Alinhado/i);
    expect(estado.etapas.fiscal.tooltip).not.toMatch(/Não configurada/i);
    expect(estado.etapas.financeiro.status).toBe('pendente');

    render(
      <div>
        <SaidaStepper estadoEtapas={estado} onSelectEtapa={vi.fn()} />
        <SaidaExecutiveKpis estadoEtapas={estado} valorTotalNf={1500} totalItens={1} />
      </div>,
    );

    const stepFiscal = screen.getByTestId('saida-step-fiscal');
    expect(stepFiscal).toHaveAttribute('data-status', 'concluido');
    expect(stepFiscal).toHaveAttribute('data-tooltip', expect.stringMatching(/Alinhado/i));
    expect(screen.getByTestId('saida-kpi-divergencias')).toHaveTextContent('Alinhado');
    expect(screen.getByTestId('saida-kpi-divergencias-count')).toHaveTextContent('0');
    expect(screen.getByTestId('saida-step-financeiro')).toHaveAttribute('data-status', 'pendente');
  });

  it('mapeia PRONTA_PARA_EMISSAO com conferência/fiscal concluídos, SEFAZ atual e Financeiro pendente', () => {
    const etapas = derivarEstadosSaidaStepper({
      statusConferencia: 'PRONTA_PARA_EMISSAO',
      divergenciasFiscais: 0,
      itensSemCobertura: 0,
      statusNfe: 'RASCUNHO',
    });

    expect(etapas.find((e) => e.id === 'conferencia')?.status).toBe('concluido');
    expect(etapas.find((e) => e.id === 'fiscal')?.status).toBe('concluido');
    expect(etapas.find((e) => e.id === 'sefaz')?.status).toBe('atual');
    expect(etapas.find((e) => e.id === 'financeiro')?.status).toBe('pendente');
  });

  it('mapeia AUTORIZADA_PRODUCAO + financeiro gerado como 100% concluído e aciona callback de clique', () => {
    const onSelect = vi.fn();
    render(
      <SaidaStepper
        statusConferencia="PRONTA_PARA_EMISSAO"
        statusEmissaoSefaz="AUTORIZADA_PRODUCAO"
        protocoloAutorizacao="135260000123456"
        financeiroGerado
        onSelectEtapa={onSelect}
      />,
    );

    expect(screen.getByTestId('saida-step-conferencia')).toHaveAttribute('data-status', 'concluido');
    expect(screen.getByTestId('saida-step-fiscal')).toHaveAttribute('data-status', 'concluido');
    expect(screen.getByTestId('saida-step-sefaz')).toHaveAttribute('data-status', 'concluido');
    expect(screen.getByTestId('saida-step-financeiro')).toHaveAttribute('data-status', 'concluido');

    fireEvent.click(screen.getByTestId('saida-step-sefaz'));
    expect(onSelect).toHaveBeenCalledWith('sefaz');
  });

  it('marca etapa SEFAZ como erro (vermelho) quando REJEITADA_HOMOLOGACAO', () => {
    const etapas = derivarEstadosSaidaStepper({
      statusConferencia: 'PRONTA_PARA_EMISSAO',
      statusEmissaoSefaz: 'REJEITADA_HOMOLOGACAO',
    });
    expect(etapas.find((e) => e.id === 'sefaz')?.status).toBe('erro');
  });

  it('mantém sincronia bidirecional entre clique no stepper e troca externa de aba + exibe contador SEFAZ', () => {
    render(<StepperAbasHarness />);

    expect(screen.getByTestId('aba-ativa')).toHaveTextContent('itens');
    expect(screen.getByTestId('saida-step-conferencia')).toHaveAttribute('aria-current', 'step');
    expect(screen.getByTestId('saida-step-conferencia')).toHaveAttribute('data-active', 'true');
    expect(screen.getByLabelText('1 pendências em SEFAZ')).toHaveTextContent('1');

    fireEvent.click(screen.getByTestId('saida-step-sefaz'));
    expect(screen.getByTestId('aba-ativa')).toHaveTextContent('sefaz');
    expect(screen.getByTestId('saida-step-sefaz')).toHaveAttribute('aria-current', 'step');
    expect(screen.getByTestId('saida-step-sefaz')).toHaveAttribute('data-active', 'true');

    fireEvent.click(screen.getByText('Trocar para Fiscal'));
    expect(screen.getByTestId('saida-step-fiscal')).toHaveAttribute('aria-current', 'step');
    expect(screen.getByTestId('saida-step-sefaz')).toHaveAttribute('data-active', 'false');

    fireEvent.click(screen.getByText('Trocar para Financeiro'));
    expect(screen.getByTestId('saida-step-financeiro')).toHaveAttribute('aria-current', 'step');
    expect(screen.getByTestId('saida-stepper-mobile-select')).toHaveValue('financeiro');
  });
});
