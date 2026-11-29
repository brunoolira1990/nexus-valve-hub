import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';

import { FiscalDecisaoGrid } from '@/components/fiscal/FiscalDecisaoGrid';
import { ItemConferenciaCompacto } from '@/components/fiscal/ItemConferenciaCompacto';
import { ItemConferenciaDetalhesTabs } from '@/components/fiscal/ItemConferenciaDetalhesTabs';
import { derivarStatusItemConferencia } from '@/components/fiscal/StatusDerivadoBadge';
import type { DecisaoFiscalItemPayload } from '@/types';

vi.mock('@/services/api/nfeEntradaConferencia', () => ({
  nfeEntradaConferenciaService: {
    decidirFiscal: vi.fn(),
  },
}));

const payloadFiscal = (patch: Partial<DecisaoFiscalItemPayload> = {}): DecisaoFiscalItemPayload => ({
  fato_xml: {
    produto: { CFOP: '5102', NCM: '84818099' },
    imposto: {
      ICMS: { ICMS00: { CST: '00', pICMS: '18.00' } },
      IPI: { IPITrib: { CST: '50', pIPI: '5.00' } },
      PIS: { PISAliq: { CST: '01', pPIS: '1.65' } },
      COFINS: { COFINSAliq: { CST: '01', pCOFINS: '7.60' } },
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
    },
  },
  ambiguidade: [],
  decisao_humana: null,
  situacao_atual: {
    item_id: 99,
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

beforeAll(() => {
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  cleanup();
});

describe('ItemConferenciaDetalhesTabs (V3 — abas na expansão do item)', () => {
  it('Teste 1: expandir item exibe as abas com "Resumo" ativa por padrão e botão "Ir para Fiscal"', () => {
    const dados = payloadFiscal();
    render(
      <ItemConferenciaCompacto resumo={<span>Item 1 · Válvula</span>}>
        <ItemConferenciaDetalhesTabs
          itemId={99}
          situacaoFiscal="PENDENTE_DECISAO"
          pendenciaCriticaFiscal={false}
          pendenciaCriticaEstoque={true}
          statusDerivado={derivarStatusItemConferencia({
            produtoId: null,
            situacaoFiscal: 'PENDENTE_DECISAO',
          })}
          modoTecnico={false}
          resumoChave={{ ncm: '84818099', cfop: '2102', cstIcms: '00' }}
          origemResumo={<div>XML Origem</div>}
          conteudoFiscal={<FiscalDecisaoGrid itemId={99} dados={dados} onConfirmado={vi.fn()} />}
          conteudoErp={<div>Conteúdo ERP</div>}
          conteudoTecnico={<div>Conteúdo Técnico</div>}
        />
      </ItemConferenciaCompacto>,
    );

    // Expande a linha
    fireEvent.click(screen.getByText('Detalhes'));

    expect(screen.getByTestId('tab-resumo-99')).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByTestId('tab-fiscal-99')).toHaveAttribute('aria-selected', 'false');
    expect(screen.getByTestId('tab-erp-99')).toHaveAttribute('aria-selected', 'false');
    expect(screen.getByTestId('tab-erp-alerta-99')).toBeInTheDocument();
    expect(screen.getByTestId('tab-status-derivado-99')).toHaveTextContent('Pendente: Falta Produto');
    // Aba Técnicos oculta quando modoTecnico=false
    expect(screen.queryByTestId('tab-tecnicos-99')).toBeNull();

    // Resumo mostra os 3 campos chave e botão "Ir para Fiscal"
    expect(screen.getByTestId('resumo-ncm-99')).toHaveTextContent('84818099');
    expect(screen.getByTestId('resumo-cfop-99')).toHaveTextContent('2102');
    expect(screen.getByTestId('resumo-cst-99')).toHaveTextContent('00');
    expect(screen.getByTestId('btn-ir-para-fiscal-99')).toBeInTheDocument();
  });

  it('Teste 2: clicar em "Dados Fiscais" mostra acordeons fechados e expandir "ICMS" revela os inputs', () => {
    const dados = payloadFiscal();
    render(
      <ItemConferenciaDetalhesTabs
        itemId={99}
        situacaoFiscal="PENDENTE_DECISAO"
        pendenciaCriticaFiscal={false}
        modoTecnico={true}
        resumoChave={{ ncm: '84818099', cfop: '2102', cstIcms: '00' }}
        origemResumo={<div>XML Origem</div>}
        conteudoFiscal={<FiscalDecisaoGrid itemId={99} dados={dados} onConfirmado={vi.fn()} />}
        conteudoErp={<div>Conteúdo ERP</div>}
        conteudoTecnico={<div>Payload XML Raw</div>}
      />,
    );

    // Modo técnico exibe a 4ª aba "Técnicos"
    expect(screen.getByTestId('tab-tecnicos-99')).toBeInTheDocument();

    // Clica na aba "Dados Fiscais"
    fireEvent.click(screen.getByTestId('tab-fiscal-99'));
    expect(screen.getByTestId('tabpanel-fiscal-99')).toBeInTheDocument();

    // Acordeons começam fechados por padrão
    expect(screen.getByTestId('toggle-grupo-icms-99')).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByLabelText('CST ICMS (Decisão Humana)')).toBeNull();

    // Expande ICMS -> inputs visíveis
    fireEvent.click(screen.getByTestId('toggle-grupo-icms-99'));
    expect(screen.getByTestId('toggle-grupo-icms-99')).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByLabelText('CST ICMS (Decisão Humana)')).toBeInTheDocument();

    // Alternar para Técnicos funciona
    fireEvent.click(screen.getByTestId('tab-tecnicos-99'));
    expect(screen.getByTestId('tabpanel-tecnicos-99')).toHaveTextContent('Payload XML Raw');
  });

  it('Teste 3: pendência fiscal crítica (REVISAO_NECESSARIA) abre direto em "Dados Fiscais"', () => {
    const dados = payloadFiscal({
      situacao_atual: {
        ...payloadFiscal().situacao_atual,
        situacao: 'REVISAO_NECESSARIA',
        motivo_revisao: 'Produto alterado desde sua última confirmação',
      },
    });
    render(
      <ItemConferenciaDetalhesTabs
        itemId={99}
        situacaoFiscal="REVISAO_NECESSARIA"
        motivoRevisao="Produto alterado desde sua última confirmação"
        pendenciaCriticaFiscal={true}
        modoTecnico={false}
        resumoChave={{ ncm: '84818099', cfop: '2102', cstIcms: '00' }}
        origemResumo={<div>XML Origem</div>}
        conteudoFiscal={<FiscalDecisaoGrid itemId={99} dados={dados} onConfirmado={vi.fn()} />}
        conteudoErp={<div>Conteúdo ERP</div>}
        conteudoTecnico={<div>Conteúdo Técnico</div>}
      />,
    );

    expect(screen.getByTestId('tab-fiscal-99')).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByTestId('tabpanel-fiscal-99')).toBeInTheDocument();
    expect(screen.getByTestId('aviso-revisao-necessaria-99')).toHaveTextContent(
      'Produto alterado desde sua última confirmação',
    );
  });
});
