import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { SaidaSidebarWidgets } from '@/components/fiscal/SaidaSidebarWidgets';
import type { NFeSaidaConferenciaPayload } from '@/services/api/fiscal';

function buildConf(overrides?: Partial<NFeSaidaConferenciaPayload>): NFeSaidaConferenciaPayload {
  return {
    nfe: {
      id: 10,
      numero: '1001',
      serie: '1',
      status: 'RASCUNHO',
      data: '2026-11-29',
      valor_total: 2500,
      cliente_nome: 'Industria Beta LTDA',
      empresa_emitente_nome: 'Nexus Valve LTDA',
      natureza_operacao: 'Venda de mercadoria',
      fin_nfe: '1',
      pedido_venda_id: 77,
      pedido_venda_numero: 'PV-0077',
    },
    itens: [{ item_id: 1, produto_codigo: 'VALV-01', quantidade: 2, valor_total: 2500 }],
    totais_comerciais: {},
    fiscal_atual: {
      por_item: [],
      totais: { valor_icms: '450.00', valor_ipi: '0.00', valor_pis: '41.25', valor_cofins: '190.00' },
    },
    reforma_tributaria: {
      resumo: { itens_com_reforma: 1, status: 'OK' },
      totais: { valor_cbs: '22.50', valor_ibs_estadual: '2.50', total_ibs_cbs: '25.00' },
      itens: [],
    },
    transporte: {},
    observacoes: {},
    difal: {
      uf_origem: 'SP',
      uf_destinatario: 'RJ',
      uf_destino: 'RJ',
      aplicavel: true,
      bloqueado: false,
      endereco_entrada_fisica_confirmado: false,
      pendencias: [],
      itens: [],
      totais: {},
    },
    checklist: null,
    prontidao: {
      status_conferencia: 'EM_CONFERENCIA',
      status_conferencia_display: 'Em conferência',
      pode_validar: true,
      pode_marcar_pronta: false,
      total_pendencias: 0,
      total_alertas: 0,
    },
    permissoes: {
      origem_comercial_travada: true,
      itens_comerciais_editaveis: false,
      dados_complementares_editaveis: true,
      fiscal_editavel: false,
      pode_atualizar_impostos: true,
    },
    emissao_sefaz: {
      status_emissao_sefaz: '',
      status_conferencia: 'EM_CONFERENCIA',
    },
    financeiro: {
      financeiro_gerado: false,
      pode_gerar_contas_receber: false,
    },
    ...overrides,
  } as NFeSaidaConferenciaPayload;
}

describe('SaidaSidebarWidgets (identidade read-only V4)', () => {
  it('renderiza apenas os 4 blocos de identidade sem botões, sem ambiente e sem Situação SEFAZ', () => {
    render(<SaidaSidebarWidgets nfeId={10} conf={buildConf()} />);

    expect(screen.getByTestId('saida-widget-documento')).toBeInTheDocument();
    expect(screen.getByTestId('saida-widget-destinatario')).toBeInTheDocument();
    expect(screen.getByTestId('saida-widget-pedido')).toBeInTheDocument();
    expect(screen.getByTestId('saida-widget-fiscal')).toBeInTheDocument();

    expect(screen.getByTestId('badge-origem-travada')).toBeInTheDocument();
    expect(screen.getByTestId('badge-difal-aplicavel')).toHaveTextContent('DIFAL Aplicável');

    // Anti-duplicação V4: zero botões, sem ambiente e sem Situação SEFAZ na sidebar
    expect(screen.queryAllByRole('button')).toHaveLength(0);
    expect(screen.queryByText(/Situação SEFAZ/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/^HOMOLOG$|^PROD$/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Validar Emissão/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Reservar Numeração/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Emitir Homologação/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Atualizar Impostos/i)).not.toBeInTheDocument();
  });

  it('exibe protocolo nProt como identidade fiscal quando AUTORIZADA e mantém zero botões', () => {
    const conf = buildConf({
      nfe: {
        id: 10,
        numero: '1001',
        serie: '1',
        status: 'AUTORIZADA_PRODUCAO',
        data: '2026-11-29',
        valor_total: 2500,
        cliente_nome: 'Industria Beta LTDA',
        fin_nfe: '1',
      },
      emissao_sefaz: {
        status_emissao_sefaz: 'AUTORIZADA_PRODUCAO',
        protocolo_autorizacao: '135260000987654',
        nfe: {
          protocolo: '135260000987654',
          dh_recbto: '2026-11-29T10:15:00-03:00',
        },
      },
    });

    render(<SaidaSidebarWidgets nfeId={10} conf={conf} />);

    expect(screen.getByTestId('sidebar-sefaz-protocolo')).toHaveTextContent('135260000987654');
    expect(screen.queryByText(/Situação SEFAZ/i)).not.toBeInTheDocument();
    expect(screen.queryAllByRole('button')).toHaveLength(0);
  });

  it('V7 densidade e Emitente: exibe o nome real cadastrado como valor do campo Emitente e usa side-cards do protótipo', () => {
    const conf = buildConf({
      nfe: {
        id: 103,
        numero: 'RASCUNHO-FAT-96',
        serie: '1',
        status: 'RASCUNHO',
        data: '2026-11-11',
        valor_total: 400,
        cliente_nome: 'Cli',
        empresa_emitente_nome: 'Emit',
        natureza_operacao: 'Venda de mercadoria',
        fin_nfe: '1',
        pedido_venda_id: 87,
        pedido_venda_numero: 'PV-36b1af',
      },
    });

    render(<SaidaSidebarWidgets nfeId={103} conf={conf} />);

    const emitenteValor = screen.getByTestId('sidebar-emitente-valor');
    expect(emitenteValor.tagName).toBe('DD');
    expect(emitenteValor).toHaveTextContent('Emit');
    expect(emitenteValor.parentElement?.textContent).toContain('Emitente');
    // Contrato do protótipo: lateral é side-card (padding 20, raio 16),
    // não cartão compacto denso.
    expect(screen.getByTestId('saida-widget-documento').className).toContain('nexus-side-card');
  });

  it('exibe Pedido do Cliente (OC) no widget Documento quando preenchido e mantém zero botões', () => {
    const conf = buildConf({
      nfe: {
        ...buildConf().nfe,
        pedido_cliente_numero: 'OC-45001234',
      },
    });

    render(<SaidaSidebarWidgets nfeId={10} conf={conf} />);

    const pedidoCli = screen.getByTestId('sidebar-pedido-cliente-valor');
    expect(pedidoCli).toHaveTextContent('OC-45001234');
    expect(screen.queryAllByRole('button')).toHaveLength(0);
  });
});
