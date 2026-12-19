import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { NFeSaidaConferenciaPanel } from '@/components/fiscal/NFeSaidaConferenciaPanel';
import { nfeSaidasService, type NFeSaidaConferenciaPayload } from '@/services/api/fiscal';

vi.mock('@/services/api/fiscal', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/services/api/fiscal')>();
  return {
    ...actual,
    nfeSaidasService: {
      ...actual.nfeSaidasService,
      conferencia: vi.fn(),
      efeitosEmissao: vi.fn().mockResolvedValue({
        nfe_id: 103,
        status: 'RASCUNHO',
        pode_aplicar_autorizacao: true,
        efeitos: [],
      }),
      eventosNFeSaida: vi.fn().mockResolvedValue({ eventos: [] }),
      parcelas: vi.fn().mockResolvedValue({ parcelas: [] }),
    },
  };
});

vi.mock('@/components/comercial/AlocacaoAtendimentoGerenciarPanel', () => ({
  AlocacaoAtendimentoGerenciarSection: () => (
    <div data-testid="mock-alocacao-atendimento">Alocação Atendimento</div>
  ),
}));

vi.mock('@/components/fiscal/NFeFinanceiroPanel', () => ({
  NFeFinanceiroPanel: ({ modoCockpit }: { modoCockpit?: boolean }) => (
    <div data-testid="mock-nfe-financeiro-panel" data-modo-cockpit={String(Boolean(modoCockpit))}>
      <span>Parcelas e Sugestão do Pedido</span>
    </div>
  ),
}));

vi.mock('@/components/fiscal/NFeSaidaEfeitosPanel', () => ({
  NFeSaidaEfeitosPanel: ({ somenteLeitura }: { somenteLeitura?: boolean }) => (
    <div data-testid="mock-nfe-efeitos-panel" data-readonly={String(Boolean(somenteLeitura))}>
      Timeline e Efeitos de Emissão
    </div>
  ),
}));

vi.mock('@/components/fiscal/TransportadoraNFeField', () => ({
  TransportadoraNFeField: () => <div data-testid="mock-transportadora-field">Transportadora</div>,
}));

function buildPayload(
  overrides?: Partial<NFeSaidaConferenciaPayload> & { cenario_fiscal?: unknown },
): NFeSaidaConferenciaPayload {
  return {
    nfe: {
      id: 103,
      numero: 'RASCUNHO-103',
      serie: '1',
      status: 'RASCUNHO',
      data: '2026-11-29',
      valor_total: 1500,
      cliente_nome: 'Cliente Industrial SA',
      empresa_emitente_nome: 'Nexus Valve LTDA',
      natureza_operacao: 'Venda de mercadoria',
      fin_nfe: '1',
      ambiente_emissao: 'HOMOLOGACAO',
      pedido_venda_id: 55,
      pedido_venda_numero: 'PV-0055',
    },
    itens: [
      {
        item_id: 1,
        produto_id: 10,
        produto_codigo: 'VALV-100',
        descricao: 'Válvula Esfera Inox 2"',
        ncm: '84818099',
        cfop: '5102',
        unidade: 'UN',
        quantidade: 2,
        valor_unitario: 750,
        valor_total: 1500,
      },
    ],
    totais_comerciais: { total_produtos: 1500, valor_total_nf: 1500 },
    fiscal_atual: {
      por_item: [],
      totais: { valor_icms: '270.00', valor_ipi: '0.00', valor_pis: '24.75', valor_cofins: '114.00' },
    },
    reforma_tributaria: {
      resumo: { itens_com_reforma: 0, status: 'NAO_CONFIGURADA' },
      totais: { valor_cbs: '0.00', valor_ibs_estadual: '0.00', valor_ibs_municipal: '0.00', total_ibs_cbs: '0.00' },
      itens: [],
    },
    transporte: { modalidade_frete: '9' },
    observacoes: { informacoes_adicionais: '', observacoes_internas: '' },
    indicadores_fiscais: { ind_final: '1', ind_pres: '1' },
    difal: {
      uf_origem: 'SP',
      uf_destinatario: 'SP',
      uf_destino: 'SP',
      aplicavel: false,
      bloqueado: false,
      endereco_entrada_fisica_confirmado: false,
      pendencias: [],
      itens: [],
      totais: {},
    },
    checklist: {
      nfe_saida_id: 103,
      numero: 'RASCUNHO-103',
      status: 'RASCUNHO',
      status_prontidao: 'PRONTA',
      pode_emitir: false,
      total_pendencias: 0,
      total_alertas: 0,
      grupos: {},
      mensagens: [],
    },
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
      pode_validar_conferencia: true,
      pode_tentar_emitir_homologacao: true,
      pode_emitir_homologacao: true,
      ambiente_emissao_definido: true,
    },
    emissao_sefaz: {
      status_emissao_sefaz: '',
      status_conferencia: 'EM_CONFERENCIA',
    },
    financeiro: {
      financeiro_gerado: false,
      pode_gerar_contas_receber: false,
    },
    cenario_fiscal: {
      resumo: {
        itens_verificados: 1,
        itens_com_regra_vigente: 1,
        itens_sem_cobertura: 0,
        itens_divergentes: 0,
      },
      por_item: [],
    },
    ...overrides,
  } as unknown as NFeSaidaConferenciaPayload;
}

describe('NFeSaidaConferenciaPanel — Fonte única & Anti-duplicação (SPEC G V4)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('elimina duplicação na aba SEFAZ, realoca Ver/Baixar DANFE para Itens, mantém rodapé contextual único e fonte única Stepper↔KPI', async () => {
    vi.mocked(nfeSaidasService.conferencia).mockResolvedValue(buildPayload());

    render(
      <MemoryRouter>
        <NFeSaidaConferenciaPanel nfeId={103} />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('saida-tabpanel-itens')).toBeInTheDocument();
    });

    // 1. Header em duas faixas distintas (Stepper sozinho na Faixa 1; KPIs 4 col na Faixa 2, labels inteiros)
    const faixaStepper = screen.getByTestId('nfe-saida-header-faixa-stepper');
    const faixaKpis = screen.getByTestId('nfe-saida-header-faixa-kpis');
    expect(within(faixaStepper).getByTestId('saida-stepper')).toBeInTheDocument();
    expect(within(faixaStepper).queryByTestId('saida-executive-kpis')).not.toBeInTheDocument();
    expect(within(faixaKpis).getByTestId('saida-executive-kpis')).toBeInTheDocument();
    expect(within(faixaKpis).queryByTestId('saida-stepper')).not.toBeInTheDocument();
    expect(within(faixaKpis).getByText('Divergência Fiscal')).toBeInTheDocument();

    // Fonte única Stepper ↔ KPI: divergência=0 => Fiscal concluido/Alinhado (nunca "Não configurada"), Financeiro pendente (cinza)
    expect(screen.getByTestId('saida-step-fiscal')).toHaveAttribute('data-status', 'concluido');
    expect(screen.getByTestId('saida-step-fiscal')).toHaveAttribute(
      'data-tooltip',
      expect.stringMatching(/Alinhado/i),
    );
    expect(screen.getByTestId('saida-kpi-divergencias')).toHaveTextContent('Alinhado');
    expect(screen.getByTestId('saida-step-financeiro')).toHaveAttribute('data-status', 'pendente');

    // 2. Sidebar identidade pura: zero botões, sem ambiente e sem "Situação SEFAZ", rótulos inteiros
    const sidebar = screen.getByTestId('nfe-saida-cockpit-sidebar');
    expect(within(sidebar).queryAllByRole('button')).toHaveLength(0);
    expect(within(sidebar).queryByText(/Situação SEFAZ/i)).not.toBeInTheDocument();
    expect(within(sidebar).queryByText(/^HOMOLOG$|^PROD$/i)).not.toBeInTheDocument();
    expect(within(sidebar).getByText('Destinatário')).toBeInTheDocument();
    expect(within(sidebar).getByText('Emitente')).toBeInTheDocument();

    // 3. Toolbar de itens = SOMENTE filtragem (ZERO Ver/Baixar DANFE); prévia DANFE no rodapé junto aos secundários
    const toolbarItens = screen.getByTestId('saida-items-toolbar');
    expect(within(toolbarItens).queryByText(/Ver DANFE/i)).not.toBeInTheDocument();
    expect(within(toolbarItens).queryByText(/Baixar DANFE/i)).not.toBeInTheDocument();
    expect(within(toolbarItens).getByTestId('saida-busca-itens')).toBeInTheDocument();
    expect(within(toolbarItens).getByTestId('saida-toggle-modo-tecnico')).toBeInTheDocument();
    expect(within(toolbarItens).getByTestId('saida-contador-itens')).toBeInTheDocument();

    const painelItens = screen.getByTestId('saida-tabpanel-itens');
    expect(within(painelItens).queryByText(/Validar Conferência/i)).not.toBeInTheDocument();
    const footer = screen.getByTestId('nfe-saida-cockpit-footer');
    expect(within(footer).getByTestId('footer-btn-ver-danfe-previa')).toBeInTheDocument();
    expect(within(footer).getByTestId('footer-btn-baixar-danfe-previa')).toBeInTheDocument();
    expect(within(footer).getByTestId('footer-btn-validar')).toBeInTheDocument();

    // 4. Aba SEFAZ / Emissão: SEM "Ambiente", SEM "Status:", SEM "Validar Conferência", SEM "Ver DANFE", SEM repetir "Emitir Homologação"
    fireEvent.click(screen.getByTestId('saida-step-sefaz'));
    const painelSefaz = screen.getByTestId('saida-tabpanel-sefaz');
    expect(painelSefaz).toBeInTheDocument();
    expect(screen.queryByTestId('saida-tabpanel-itens')).not.toBeInTheDocument();
    expect(within(painelSefaz).queryByText(/Ambiente/i)).not.toBeInTheDocument();
    expect(within(painelSefaz).queryByText(/Status:/i)).not.toBeInTheDocument();
    expect(within(painelSefaz).queryByText(/Revise os dados/i)).not.toBeInTheDocument();
    expect(within(painelSefaz).queryByText(/Validar Conferência/i)).not.toBeInTheDocument();
    expect(within(painelSefaz).queryByText(/Ver DANFE/i)).not.toBeInTheDocument();
    expect(within(painelSefaz).queryByText(/Emitir Homologação/i)).not.toBeInTheDocument();
    // Ações próprias da fase SEFAZ estão presentes
    expect(within(painelSefaz).getByTestId('sefaz-timeline')).toBeInTheDocument();
    expect(within(painelSefaz).getByTestId('sefaz-btn-checklist')).toBeInTheDocument();
    expect(within(painelSefaz).getByTestId('sefaz-btn-reservar-numeracao')).toBeInTheDocument();
    expect(within(painelSefaz).getByTestId('sefaz-btn-gerar-xml')).toBeInTheDocument();
    expect(within(painelSefaz).getByTestId('sefaz-btn-autorizacao-interna')).toBeInTheDocument();
    // Rodapé detém a única ação primária "Emitir Homologação"
    expect(screen.getByTestId('footer-btn-emitir')).toHaveTextContent('Emitir Homologação');

    // 5. Aba Fiscal & Reforma: card não repete primária "Atualizar Impostos" (que vive no rodapé)
    fireEvent.click(screen.getByTestId('saida-doc-tab-fiscal'));
    const painelFiscal = screen.getByTestId('saida-tabpanel-fiscal');
    expect(within(painelFiscal).queryByRole('button', { name: /Atualizar Impostos/i })).not.toBeInTheDocument();
    expect(screen.getByTestId('footer-btn-atualizar-impostos')).toBeInTheDocument();
    expect(screen.getByTestId('saida-step-fiscal')).toHaveAttribute('aria-current', 'step');

    // 6. Aba Financeiro: modoCockpit ativo (não repete primária), rodapé mostra Gerar Contas a Receber
    fireEvent.click(screen.getByTestId('saida-doc-tab-financeiro'));
    expect(screen.getByTestId('mock-nfe-financeiro-panel')).toHaveAttribute('data-modo-cockpit', 'true');
    expect(screen.getByTestId('footer-btn-gerar-cr')).toBeInTheDocument();

    // 7. Aba Histórico: modo somente leitura
    fireEvent.click(screen.getByTestId('saida-doc-tab-historico'));
    expect(screen.getByTestId('mock-nfe-efeitos-panel')).toHaveAttribute('data-readonly', 'true');
  });

  it('banner condicional: some quando sem pendências e aparece com link para a aba correta quando há pendência', async () => {
    vi.mocked(nfeSaidasService.conferencia).mockResolvedValue(buildPayload());

    const { unmount } = render(
      <MemoryRouter>
        <NFeSaidaConferenciaPanel nfeId={103} />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('saida-tabpanel-itens')).toBeInTheDocument();
    });
    expect(screen.queryByTestId('saida-banner-pendencia-condicional')).not.toBeInTheDocument();
    unmount();

    vi.mocked(nfeSaidasService.conferencia).mockResolvedValue(
      buildPayload({
        checklist: {
          nfe_saida_id: 103,
          numero: 'RASCUNHO-103',
          status: 'RASCUNHO',
          status_prontidao: 'COM_PENDENCIAS',
          pode_emitir: false,
          total_pendencias: 1,
          total_alertas: 0,
          grupos: {
            fiscal: [
              {
                tipo: 'PENDENCIA',
                grupo: 'fiscal',
                codigo: 'CFOP_DIVERGENTE',
                mensagem: 'CFOP divergente do cenário vigente',
              },
            ],
          },
          mensagens: ['CFOP divergente do cenário vigente'],
        },
        prontidao: {
          status_conferencia: 'COM_PENDENCIAS',
          status_conferencia_display: 'Com pendências',
          pode_validar: true,
          pode_marcar_pronta: false,
          total_pendencias: 1,
          total_alertas: 0,
        },
      }),
    );

    render(
      <MemoryRouter>
        <NFeSaidaConferenciaPanel nfeId={103} />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('saida-banner-pendencia-condicional')).toBeInTheDocument();
    });
    expect(screen.getByTestId('saida-banner-pendencia-condicional')).toHaveTextContent(
      'CFOP divergente do cenário vigente',
    );

    fireEvent.click(screen.getByTestId('saida-banner-pendencia-cta'));
    expect(screen.getByTestId('saida-tabpanel-fiscal')).toBeInTheDocument();
  });

  it('V6 scroll por zona: raiz overflow-hidden, header/abas/toolbar/rodapé shrink-0, sidebar e lista com overflow-y-auto próprios, abas em uma linha com rolagem horizontal e SEM overflow-y', async () => {
    vi.mocked(nfeSaidasService.conferencia).mockResolvedValue(buildPayload());

    render(
      <MemoryRouter>
        <NFeSaidaConferenciaPanel nfeId={103} />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('saida-items-scroll-area')).toBeInTheDocument();
    });

    const layout = screen.getByTestId('nfe-saida-cockpit-layout');
    const header = screen.getByTestId('nfe-saida-cockpit-header');
    const body = screen.getByTestId('nfe-saida-cockpit-body');
    const sidebar = screen.getByTestId('nfe-saida-cockpit-sidebar');
    const mainCol = screen.getByTestId('nfe-saida-cockpit-main-col');
    const docTabs = screen.getByTestId('saida-doc-tabs');
    const docTablist = screen.getByTestId('saida-doc-tablist');
    const toolbar = screen.getByTestId('saida-items-toolbar');
    const itemsScroll = screen.getByTestId('saida-items-scroll-area');
    const footer = screen.getByTestId('nfe-saida-cockpit-footer');
    const virtualList = screen.getByTestId('virtual-item-list');

    // Raiz contida na viewport (sem scroll da página)
    expect(layout.className).toContain('overflow-hidden');
    expect(layout.className).toContain('flex-col');

    // Header fixo (shrink-0, não rolável)
    expect(header.className).toContain('shrink-0');
    expect(header.className).not.toContain('overflow-y-auto');

    // Corpo flex-1 min-h-0 overflow-hidden
    expect(body.className).toContain('min-h-0');
    expect(body.className).toContain('overflow-hidden');

    // Sidebar com scroll próprio
    expect(sidebar.className).toContain('overflow-y-auto');
    expect(sidebar.className).toContain('min-h-0');

    // Main col contida
    expect(mainCol.className).toContain('min-h-0');
    expect(mainCol.className).toContain('overflow-hidden');

    // Abas em uma linha só (Histórico não quebra): rolagem horizontal,
    // sem overflow-y (zero setinhas ▲▼)
    expect(docTabs.className).toContain('shrink-0');
    expect(docTabs.className).not.toContain('overflow-y-auto');
    expect(docTablist.className).toContain('flex-nowrap');
    expect(docTablist.className).not.toContain('flex-wrap');
    expect(docTablist.className).toContain('overflow-x-auto');
    expect(docTablist.className).toContain('overflow-y-hidden');
    expect(docTablist.className).not.toContain('overflow-y-auto');
    expect(screen.getByTestId('saida-doc-tab-historico').className).toContain('whitespace-nowrap');

    // Toolbar fixa + área da lista rolável própria
    expect(toolbar.className).toContain('shrink-0');
    expect(itemsScroll.className).toContain('overflow-y-auto');
    expect(itemsScroll.className).toContain('min-h-0');
    expect(itemsScroll).toHaveAttribute('data-cockpit-scroll', 'true');

    // Com 1 item: lista sem virtualização nem overflow-x-auto interno
    expect(virtualList).toHaveAttribute('data-virtualized', 'false');
    expect(virtualList.className).not.toContain('overflow-x-auto');

    // Rodapé fixo embaixo
    expect(footer.className).toContain('shrink-0');
  });

  it('V6 com N itens (25): ativa virtualização dentro da área rolável própria mantendo header, sidebar e rodapé fixos', async () => {
    const muitosItens = Array.from({ length: 25 }, (_, i) => ({
      item_id: i + 1,
      produto_id: 100 + i,
      produto_codigo: `VALV-${i + 1}`,
      descricao: `Válvula Industrial #${i + 1}`,
      ncm: '84818099',
      cfop: '5102',
      unidade: 'UN',
      quantidade: 1,
      valor_unitario: 100,
      valor_total: 100,
    }));

    vi.mocked(nfeSaidasService.conferencia).mockResolvedValue(buildPayload({ itens: muitosItens }));

    render(
      <MemoryRouter>
        <NFeSaidaConferenciaPanel nfeId={103} />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('virtual-item-list')).toHaveAttribute('data-virtualized', 'true');
    });

    expect(screen.getByTestId('saida-contador-itens')).toHaveTextContent('25 de 25 itens');
    expect(screen.getByTestId('nfe-saida-cockpit-header')).toBeInTheDocument();
    expect(screen.getByTestId('nfe-saida-cockpit-sidebar')).toBeInTheDocument();
    expect(screen.getByTestId('nfe-saida-cockpit-footer')).toBeInTheDocument();
  });

  it('V7 hierarquia e linha compacta: tabs de documento usam text-sm + underline ativo vs sub-tabs 11px muted sem underline', async () => {
    vi.mocked(nfeSaidasService.conferencia).mockResolvedValue(buildPayload());

    render(
      <MemoryRouter>
        <NFeSaidaConferenciaPanel nfeId={103} />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('saida-item-row-1')).toBeInTheDocument();
    });

    const docTabItens = screen.getByTestId('saida-doc-tab-itens');
    // Contrato do protótipo: aba de texto 15px, sublinhado laranja de 3px.
    expect(docTabItens.className).toContain('text-[15px]');
    expect(docTabItens.className).toContain('border-b-[3px]');
    expect(docTabItens.className).toContain('border-nexus-orange');
    expect(docTabItens.className).not.toContain('rounded-full');

    expect(screen.getByTestId('saida-item-badges-1')).toBeInTheDocument();

    // Expande o item e verifica diferenciação visual das sub-abas do item
    fireEvent.click(within(screen.getByTestId('saida-item-row-1')).getByRole('button'));
    const subtabResumo = screen.getByTestId('saida-tab-resumo-1');
    // Sub-aba do item é chip do protótipo (40px, 13,5px), nunca texto miúdo.
    expect(subtabResumo.className).toContain('nexus-chip');
    expect(subtabResumo.className).not.toContain('text-[11px]');
  });

  it('pendência INDICADORES_NAO_CONFIRMADOS direciona para Atendimento/Logística e permite confirmar indFinal/indPres mantendo os valores padrão', async () => {
    const payloadComPendencia = buildPayload({
      indicadores_fiscais: {
        ind_final: '1',
        ind_pres: '1',
        indicadores_fiscais_confirmados: false,
      },
      checklist: {
        nfe_saida_id: 103,
        numero: 'RASCUNHO-103',
        status: 'RASCUNHO',
        status_prontidao: 'COM_PENDENCIAS',
        pode_emitir: false,
        total_pendencias: 1,
        total_alertas: 0,
        grupos: {
          higienizacao_xml: [
            {
              tipo: 'PENDENCIA',
              grupo: 'higienizacao_xml',
              codigo: 'INDICADORES_NAO_CONFIRMADOS',
              mensagem: 'Confirme consumidor final (indFinal) e indicador de presença (indPres) na conferência.',
            },
          ],
        },
        mensagens: ['Confirme consumidor final (indFinal) e indicador de presença (indPres) na conferência.'],
      },
      prontidao: {
        status_conferencia: 'COM_PENDENCIAS',
        status_conferencia_display: 'Com pendências',
        pode_validar: true,
        pode_marcar_pronta: false,
        total_pendencias: 1,
        total_alertas: 0,
      },
    });
    vi.mocked(nfeSaidasService.conferencia).mockResolvedValue(payloadComPendencia);
    const spySalvarValidar = vi
      .spyOn(nfeSaidasService, 'salvarEValidarConferencia')
      .mockResolvedValue({
        conferencia: buildPayload({
          indicadores_fiscais: {
            ind_final: '1',
            ind_pres: '1',
            indicadores_fiscais_confirmados: true,
          },
          prontidao: {
            status_conferencia: 'CONFERIDA',
            status_conferencia_display: 'Conferida',
            pode_validar: true,
            pode_marcar_pronta: true,
            total_pendencias: 0,
            total_alertas: 0,
          },
        }),
        validacao: {
          nfe_saida_id: 103,
          numero: 'RASCUNHO-103',
          status: 'RASCUNHO',
          status_prontidao: 'PRONTA',
          pode_emitir: false,
          total_pendencias: 0,
          total_alertas: 0,
          grupos: {},
          mensagens: [],
        },
        prontidao: {
          status_conferencia: 'CONFERIDA',
          status_conferencia_display: 'Conferida',
          pode_validar: true,
          pode_marcar_pronta: true,
          total_pendencias: 0,
          total_alertas: 0,
        },
        mensagem: 'Conferência validada.',
      });

    render(
      <MemoryRouter>
        <NFeSaidaConferenciaPanel nfeId={103} />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('saida-banner-pendencia-condicional')).toBeInTheDocument();
    });
    expect(screen.getByTestId('saida-banner-pendencia-cta')).toHaveTextContent(
      'Resolver em Atendimento / Logística',
    );
    fireEvent.click(screen.getByTestId('saida-banner-pendencia-cta'));
    expect(screen.getByTestId('saida-tabpanel-atendimento')).toBeInTheDocument();
    expect(screen.getByTestId('atendimento-indicadores-status')).toHaveTextContent('Pendente confirmação');
    expect(screen.getByTestId('footer-btn-salvar')).toBeDisabled();

    fireEvent.click(screen.getByTestId('atendimento-indicadores-confirmacao'));
    expect(screen.getByTestId('atendimento-indicadores-status')).toHaveTextContent('Indicadores confirmados');
    expect(screen.getByTestId('footer-btn-salvar')).not.toBeDisabled();

    fireEvent.click(screen.getByTestId('footer-btn-validar'));
    await waitFor(() => {
      expect(spySalvarValidar).toHaveBeenCalledWith(
        103,
        expect.objectContaining({
          ind_final: '1',
          ind_pres: '1',
          indicadores_fiscais_confirmados: true,
        }),
      );
    });
  });

  it('em Homologação com produção desabilitada exibe Homologação e Emitir Homologação (nunca Emitir Produção)', async () => {
    vi.mocked(nfeSaidasService.conferencia).mockResolvedValue(
      buildPayload({
        apresentacao: {
          titulo_exibicao: 'Conferência NF-e RASCUNHO-FAT-100',
          ambiente_emissao: 'homologacao',
        } as NFeSaidaConferenciaPayload['apresentacao'],
        emissao_sefaz: {
          ambiente_emissao: 'homologacao',
          status_emissao_sefaz: '',
          status_conferencia: 'PRONTA_PARA_EMISSAO',
        },
        prontidao: {
          status_conferencia: 'PRONTA_PARA_EMISSAO',
          status_conferencia_display: 'Pronta para emissão',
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
          pode_validar_conferencia: true,
          pode_tentar_emitir_homologacao: true,
          pode_emitir_homologacao: true,
          ambiente_emissao_definido: true,
          producao_habilitada: false,
          pode_emitir_producao: false,
        },
      }),
    );

    render(
      <MemoryRouter>
        <NFeSaidaConferenciaPanel nfeId={106} />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText(/Cliente Industrial SA · Homologação/i)).toBeInTheDocument();
    });
    expect(screen.queryByText(/Cliente Industrial SA · Produção/i)).not.toBeInTheDocument();

    fireEvent.click(screen.getByTestId('saida-step-sefaz'));
    expect(screen.getByTestId('footer-btn-emitir')).toHaveTextContent('Emitir Homologação');
    expect(screen.getByTestId('footer-btn-emitir')).not.toHaveTextContent('Emitir Produção');
    expect(screen.queryByTestId('nfe-producao-panel')).not.toBeInTheDocument();
    expect(screen.queryByTestId('nfe-producao-desabilitada')).not.toBeInTheDocument();
  });

  it('permite editar pedido_cliente_numero (com aviso >15 chars sem truncar), pedido_cliente_observacao e override por item, ativa dirty state e envia payload completo ao salvar', async () => {
    const base = buildPayload({
      nfe: {
        ...buildPayload().nfe,
        pedido_cliente_numero: '',
        pedido_cliente_observacao: '',
      },
      itens: [
        {
          ...buildPayload().itens[0],
          pedido_cliente_numero: '',
          pedido_cliente_numero_editavel: '',
          pedido_cliente_item: '',
          pedido_cliente_item_editavel: '',
        },
      ],
    });
    vi.mocked(nfeSaidasService.conferencia).mockResolvedValue(base);
    const spySalvar = vi.spyOn(nfeSaidasService, 'salvarConferencia').mockResolvedValue({
      conferencia: buildPayload({
        nfe: {
          ...base.nfe,
          pedido_cliente_numero: 'OC-CLIENTE-2026-0099',
          pedido_cliente_observacao: 'Entregar com certificado EN10204',
        },
        itens: [
          {
            ...base.itens[0],
            pedido_cliente_numero: 'OC-ITEM-77',
            pedido_cliente_numero_editavel: 'OC-ITEM-77',
            pedido_cliente_item: '0010',
            pedido_cliente_item_editavel: '0010',
          },
        ],
      }),
      prontidao: base.prontidao,
    });

    render(
      <MemoryRouter>
        <NFeSaidaConferenciaPanel nfeId={103} />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('saida-input-pedido-cliente-rapido')).toBeInTheDocument();
    });

    // Inicialmente limpo (sem alterações não salvas) e sem OC na sidebar
    expect(screen.getByTestId('footer-btn-salvar')).toBeDisabled();
    expect(screen.queryByTestId('sidebar-pedido-cliente-valor')).not.toBeInTheDocument();

    // Edita pedido_cliente_numero > 15 chars: preserva valor digitado, exibe aviso e atualiza sidebar + dirty state
    const inputRapido = screen.getByTestId('saida-input-pedido-cliente-rapido') as HTMLInputElement;
    fireEvent.change(inputRapido, { target: { value: 'OC-CLIENTE-2026-0099' } });
    expect(inputRapido.value).toBe('OC-CLIENTE-2026-0099');
    expect(screen.getByTestId('saida-aviso-xped-limite')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-pedido-cliente-valor')).toHaveTextContent('OC-CLIENTE-2026-0099');
    expect(screen.getByTestId('footer-btn-salvar')).not.toBeDisabled();

    // Expande item #1 -> aba Complementos -> define override por item e nItemPed
    fireEvent.click(within(screen.getByTestId('saida-item-row-1')).getByRole('button'));
    fireEvent.click(screen.getByTestId('saida-tab-complementos-1'));
    const inputItemXped = screen.getByTestId('saida-input-pedido-cliente-numero-1') as HTMLInputElement;
    expect(inputItemXped.placeholder).toContain('OC-CLIENTE-2026-0099');
    fireEvent.change(inputItemXped, { target: { value: 'OC-ITEM-77' } });
    fireEvent.change(screen.getByTestId('saida-input-pedido-cliente-item-1'), {
      target: { value: '0010' },
    });

    // Navega para aba Atendimento pelo atalho "Observação →" e edita pedido_cliente_observacao
    fireEvent.click(screen.getByTestId('saida-btn-ir-pedido-cliente-atendimento'));
    expect(screen.getByTestId('saida-tabpanel-atendimento')).toBeInTheDocument();
    expect((screen.getByTestId('saida-input-pedido-cliente-numero') as HTMLInputElement).value).toBe(
      'OC-CLIENTE-2026-0099',
    );
    expect(screen.getByTestId('saida-aviso-xped-limite-atendimento')).toBeInTheDocument();
    fireEvent.change(screen.getByTestId('saida-input-pedido-cliente-observacao'), {
      target: { value: 'Entregar com certificado EN10204' },
    });

    // Salva e valida payload enviado ao backend
    fireEvent.click(screen.getByTestId('footer-btn-salvar'));
    await waitFor(() => {
      expect(spySalvar).toHaveBeenCalledWith(
        103,
        expect.objectContaining({
          pedido_cliente_numero: 'OC-CLIENTE-2026-0099',
          pedido_cliente_observacao: 'Entregar com certificado EN10204',
          itens: [
            expect.objectContaining({
              id: 1,
              pedido_cliente_numero: 'OC-ITEM-77',
              pedido_cliente_item: '0010',
            }),
          ],
        }),
      );
    });
  });
});
