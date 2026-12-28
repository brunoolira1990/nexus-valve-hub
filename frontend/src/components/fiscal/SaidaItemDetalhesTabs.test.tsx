import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { SaidaItemDetalhesTabs } from '@/components/fiscal/SaidaItemDetalhesTabs';
import type { SaidaItemView } from '@/components/fiscal/SaidaItemCompacto';

const baseItem: SaidaItemView = {
  id: 501,
  item_id: 501,
  n_item: 1,
  produto_id: 88,
  produto_codigo: 'VLV-01',
  descricao: 'Válvula Esfera Inox 2"',
  ncm: '84818099',
  cfop: '5102',
  unidade: 'PC',
  quantidade: '2.000',
  valor_unitario: '500.00',
  valor_total: '1000.00',
  fiscal_atual: {
    ncm: '84818099',
    icms: { cst_icms: '00', base_icms: '1000.00', aliquota: '18.00', valor: '180.00' },
    ipi: { cst: '53', aliquota: '0.00', valor: '0.00' },
    pis: { cst: '01', aliquota: '1.65', valor: '16.50' },
    cofins: { cst: '01', aliquota: '7.60', valor: '76.00' },
    origem_regra: 'CENARIO_SAIDA',
    snapshot_fiscal: { cfop: '5102', cst_icms: '00' },
  },
  reforma_tributaria: {
    cst_ibs_cbs: '200',
    classificacao_tributaria: '200001',
    base_ibs: '1000.00',
    aliquota_ibs_estadual: '0.10',
    valor_ibs_estadual: '0.40',
    aliquota_cbs: '0.90',
    valor_cbs: '3.60',
    gRed: { pRedAliq: '60', pAliqEfet: '0.04', pAliqEfetCbs: '0.36' },
    gMono: true,
    MonoReten: true,
  },
  reforma_diagnostico: 'Redução de 60% aplicada conforme cClassTrib 200001.',
};

describe('SaidaItemDetalhesTabs', () => {
  it('destaca célula divergente na aba Tributos quando snapshot difere da RegraFiscalSaida', () => {
    const onAplicar = vi.fn();
    render(
      <SaidaItemDetalhesTabs
        item={baseItem}
        cenarioItem={{
          item_id: 501,
          regra_encontrada: true,
          divergente: true,
          regra_nome: 'Venda Interestadual RJ',
          cfop_atual: '5102',
          cfop_vigente: '6102',
          cst_vigente: '20',
        }}
        modoTecnico={false}
        origemComercialTravada={true}
        complementosEditaveis={true}
        podeAtualizarImpostos={true}
        autorizada={false}
        onPatchComplemento={vi.fn()}
        onAplicarRegraVigente={onAplicar}
      />,
    );

    // Como há divergência, abre automaticamente em Tributos / Cenário
    expect(screen.getByTestId('saida-panel-tributos-501')).toBeInTheDocument();
    expect(screen.getByTestId('tributos-row-cfop')).toHaveAttribute('data-divergente', 'true');
    expect(screen.getByTestId('tributos-row-cst-csosn-icms')).toHaveAttribute('data-divergente', 'true');

    fireEvent.click(screen.getByTestId('btn-aplicar-regra-vigente-501'));
    expect(onAplicar).toHaveBeenCalledTimes(1);
  });

  it('exibe pAliqEfet quando gRed está presente e badges Monofásico/Retenção na aba Reforma', () => {
    render(
      <SaidaItemDetalhesTabs
        item={baseItem}
        modoTecnico={false}
        origemComercialTravada={false}
        complementosEditaveis={true}
        podeAtualizarImpostos={true}
        autorizada={false}
        initialTab="reforma"
        onPatchComplemento={vi.fn()}
        onAplicarRegraVigente={vi.fn()}
      />,
    );

    expect(screen.getByTestId('saida-panel-reforma-501')).toBeInTheDocument();
    expect(screen.getByTestId('paliqefet-ibs-uf-501')).toHaveTextContent('pAliqEfet: 0,04%');
    expect(screen.getByTestId('paliqefet-cbs-501')).toHaveTextContent('pAliqEfet: 0,36%');
    expect(screen.getByTestId('badge-monofasico-501')).toHaveTextContent('Monofásico');
    expect(screen.getByTestId('badge-retencao-501')).toHaveTextContent('Retenção');
  });

  it('exibe aba Técnicos com valores fiscais guardados e prévia da nota somente quando modoTecnico ativo', () => {
    render(
      <SaidaItemDetalhesTabs
        item={baseItem}
        modoTecnico={true}
        origemComercialTravada={false}
        complementosEditaveis={true}
        podeAtualizarImpostos={true}
        autorizada={false}
        onPatchComplemento={vi.fn()}
        onAplicarRegraVigente={vi.fn()}
      />,
    );

    fireEvent.click(screen.getByTestId('saida-tab-tecnicos-501'));
    expect(screen.getByTestId('saida-panel-tecnicos-501')).toHaveTextContent('<det nItem="1">');
    expect(screen.getByTestId('saida-panel-tecnicos-501')).toHaveTextContent('Cfop:');
    expect(screen.getByTestId('saida-panel-tecnicos-501')).toHaveTextContent('5102');
  });

  it('V7 hierarquia visual: sub-abas do item são menores (11px), muted e sem underline border-b-2', () => {
    render(
      <SaidaItemDetalhesTabs
        item={baseItem}
        modoTecnico={false}
        origemComercialTravada={false}
        complementosEditaveis={true}
        podeAtualizarImpostos={true}
        autorizada={false}
        onPatchComplemento={vi.fn()}
        onAplicarRegraVigente={vi.fn()}
      />,
    );

    const subtabsBar = screen.getByTestId('saida-item-subtabs-501');
    const resumoTab = screen.getByTestId('saida-tab-resumo-501');
    // Contrato do protótipo: sub-abas do item são chips (40px/13,5px),
    // sem cápsula cinza e sem texto miúdo de 11px.
    expect(subtabsBar.className).not.toContain('bg-muted/60');
    expect(resumoTab.className).toContain('nexus-chip');
    expect(resumoTab.className).not.toContain('text-[11px]');
  });

  it('exibe complemento_descricao herdado e permite editar informacao_adicional_item na aba Complementos', () => {
    const onPatch = vi.fn();
    render(
      <SaidaItemDetalhesTabs
        item={{
          ...baseItem,
          complemento_descricao: 'EXTREMIDADE MAIOR CHANFRADA SCH 40',
          informacao_adicional_item: 'Certificado EN10204',
        }}
        modoTecnico={false}
        origemComercialTravada={true}
        complementosEditaveis={true}
        podeAtualizarImpostos={true}
        autorizada={false}
        onPatchComplemento={onPatch}
        onAplicarRegraVigente={vi.fn()}
      />,
    );

    expect(screen.getByTestId('saida-resumo-complemento-produto-501')).toHaveTextContent(
      'EXTREMIDADE MAIOR CHANFRADA SCH 40',
    );

    fireEvent.click(screen.getByTestId('saida-tab-complementos-501'));
    expect(screen.getByTestId('saida-complemento-produto-501')).toHaveTextContent(
      'EXTREMIDADE MAIOR CHANFRADA SCH 40',
    );

    const textarea = screen.getByTestId('saida-input-inf-ad-item-501') as HTMLTextAreaElement;
    expect(textarea.value).toBe('Certificado EN10204');
    fireEvent.change(textarea, { target: { value: 'Lote 42 - Certificado EN10204' } });
    expect(onPatch).toHaveBeenCalledWith(
      501,
      'informacao_adicional_item',
      'Lote 42 - Certificado EN10204',
    );
  });

  it('permite override de pedido_cliente_numero_editavel na aba Complementos e reflete <xPed>/<nItemPed> na prévia técnica <det>', () => {
    const onPatch = vi.fn();
    const { rerender } = render(
      <SaidaItemDetalhesTabs
        item={{
          ...baseItem,
          pedido_cliente_numero_editavel: '',
          pedido_cliente_item_editavel: '0020',
        }}
        modoTecnico={true}
        origemComercialTravada={true}
        complementosEditaveis={true}
        podeAtualizarImpostos={true}
        autorizada={false}
        initialTab="complementos"
        pedidoClienteCabecalho="OC-CAB-999"
        onPatchComplemento={onPatch}
        onAplicarRegraVigente={vi.fn()}
      />,
    );

    const inputXped = screen.getByTestId('saida-input-pedido-cliente-numero-501') as HTMLInputElement;
    expect(inputXped.value).toBe('');
    expect(inputXped.placeholder).toContain('OC-CAB-999');

    fireEvent.change(inputXped, { target: { value: 'OC-ITEM-EXCLUSIVO-2026' } });
    expect(onPatch).toHaveBeenCalledWith(
      501,
      'pedido_cliente_numero_editavel',
      'OC-ITEM-EXCLUSIVO-2026',
    );

    // Sem override: prévia técnica herda o cabeçalho
    fireEvent.click(screen.getByTestId('saida-tab-tecnicos-501'));
    expect(screen.getByTestId('saida-panel-tecnicos-501')).toHaveTextContent('<xPed>OC-CAB-999</xPed>');
    expect(screen.getByTestId('saida-panel-tecnicos-501')).toHaveTextContent('<nItemPed>0020</nItemPed>');

    // Com override > 15 chars: exibe aviso na aba Complementos e reflete 15 chars no <xPed> técnico
    rerender(
      <SaidaItemDetalhesTabs
        item={{
          ...baseItem,
          pedido_cliente_numero_editavel: 'OC-ITEM-EXCLUSIVO-2026',
          pedido_cliente_item_editavel: '0020',
        }}
        modoTecnico={true}
        origemComercialTravada={true}
        complementosEditaveis={true}
        podeAtualizarImpostos={true}
        autorizada={false}
        initialTab="complementos"
        pedidoClienteCabecalho="OC-CAB-999"
        onPatchComplemento={onPatch}
        onAplicarRegraVigente={vi.fn()}
      />,
    );

    expect(screen.getByTestId('saida-panel-tecnicos-501')).toHaveTextContent(
      '<xPed>OC-ITEM-EXCLUSI</xPed>',
    );
    fireEvent.click(screen.getByTestId('saida-tab-complementos-501'));
    expect(screen.getByTestId('saida-aviso-xped-item-501')).toBeInTheDocument();
  });
});
