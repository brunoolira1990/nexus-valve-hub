import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { SaidaExecutiveKpis } from '@/components/fiscal/SaidaExecutiveKpis';

describe('SaidaExecutiveKpis', () => {
  it('agrega corretamente divergenciasFiscais + itensSemCobertura em alerta vermelho', () => {
    render(
      <SaidaExecutiveKpis
        statusConferencia="EM_CONFERENCIA"
        pendenciasConferencia={1}
        divergenciasFiscais={2}
        itensSemCobertura={1}
        valorTotalNf={4320.5}
        totalItens={5}
      />,
    );

    expect(screen.getByTestId('saida-kpi-divergencias-count')).toHaveTextContent('3');
    expect(screen.getByTestId('saida-kpi-sefaz')).toHaveTextContent('Não emitida');
    expect(screen.getByTestId('saida-kpi-valor')).toHaveTextContent('5 itens');
  });

  it('exibe protocolo nProt e barra 100% quando autorizada sem divergências', () => {
    render(
      <SaidaExecutiveKpis
        statusConferencia="PRONTA_PARA_EMISSAO"
        divergenciasFiscais={0}
        itensSemCobertura={0}
        statusEmissaoSefaz="AUTORIZADA_PRODUCAO"
        protocoloAutorizacao="135260000777888"
        autorizada={true}
        valorTotalNf={1000}
        totalItens={1}
      />,
    );

    expect(screen.getByTestId('saida-kpi-divergencias-count')).toHaveTextContent('0');
    expect(screen.getByTestId('saida-kpi-sefaz')).toHaveTextContent('nProt 135260000777888');
    expect(screen.getByTestId('saida-kpi-prontidao-bar')).toHaveStyle({ width: '100%' });
    expect(screen.getByTestId('saida-kpi-valor')).toHaveTextContent('1 item');
  });
});
