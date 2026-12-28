import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ContabilPainelPage from './ContabilPainelPage';
import LancamentoContabilFormPage from './LancamentoContabilFormPage';
import LancamentoContabilDetalhePage from './LancamentoContabilDetalhePage';
import RelatoriosContabeisPage from './RelatoriosContabeisPage';
import ObrigacoesSpedPage from './ObrigacoesSpedPage';
import { contabilOnda2Service } from '@/services/api/contabilOnda2';

vi.mock('@/services/api/contabilOnda2', () => ({
  contabilOnda2Service: {
    painel: vi.fn(),
    listLancamentos: vi.fn(),
    getLancamento: vi.fn(),
    createLancamento: vi.fn(),
    postarLancamento: vi.fn(),
    estornarLancamento: vi.fn(),
    gerarAutomaticos: vi.fn(),
    balancete: vi.fn(),
    dre: vi.fn(),
    balanco: vi.fn(),
    listMapeamentos: vi.fn(),
    createMapeamento: vi.fn(),
    seedPlano: vi.fn(),
    listObrigacoes: vi.fn(),
    createObrigacao: vi.fn(),
    gerarObrigacao: vi.fn(),
    validarObrigacao: vi.fn(),
    marcarEntregue: vi.fn(),
    baixarObrigacao: vi.fn(),
    listContas: vi.fn(),
  },
}));

const lancamento = {
  id: 9,
  numero: 'LC-2026-0009',
  empresa: 1,
  data: '2026-12-10',
  historico: 'Venda de válvula esfera M11',
  origem: 'AUTOMATICO',
  origem_label: 'Automático',
  referencia: 'NF-e 1234',
  status: 'RASCUNHO' as const,
  status_label: 'Rascunho',
  valor_total: '1500.00',
  partidas: [
    {
      id: 1, conta: 1, conta_codigo: '1.1.02', conta_nome: 'Clientes',
      tipo: 'D' as const, valor: '1500.00',
    },
    {
      id: 2, conta: 2, conta_codigo: '3.1.01', conta_nome: 'Receita de vendas',
      tipo: 'C' as const, valor: '1500.00',
    },
  ],
  criado_em: '2026-12-10T09:00:00-03:00',
};

const obrigacaoPendente = {
  id: 5,
  empresa: 1,
  empresa_nome: 'Nexus M11',
  empresa_cnpj: '12345678000134',
  tipo: 'EFD_ICMS_IPI',
  tipo_label: 'EFD ICMS/IPI',
  ano: 2026,
  mes: 12,
  competencia: '2026-12',
  status: 'PENDENTE',
  status_label: 'Pendente',
  prazo: '2027-01-25',
  arquivo_nome: null,
  hash_arquivo: null,
  linhas: 0,
  gerado_em: null,
  validacao: null,
  observacao: '',
};

const obrigacaoGerada = {
  ...obrigacaoPendente,
  status: 'GERADA',
  status_label: 'Gerada',
  arquivo_nome: 'efd-icms-2026-12.txt',
  hash_arquivo: 'abc123def4567890abc123',
  linhas: 42,
  gerado_em: '2026-12-24T10:00:00-03:00',
  validacao: {
    ok: true,
    erros: [],
    avisos: ['Confira o registro de abertura com o contador.'],
  },
};

const painel = {
  competencia: '2026-12',
  kpis: {
    lancamentos_mes: 12,
    postados: 9,
    rascunhos: 3,
    valor_postado: '45000.00',
    resultado_mes: '8200.50',
    obrigacoes_pendentes: 2,
    obrigacoes_vencidas: 1,
    mapeamentos_faltantes: 1,
  },
  pendencias: [
    {
      tipo: 'MAPEAMENTO',
      titulo: 'Evento sem mapeamento: Imposto apurado',
      detalhe: 'Defina as contas de débito e crédito para gerar o lançamento.',
    },
  ],
  ultimos_lancamentos: [lancamento],
  obrigacoes: [obrigacaoPendente],
};

const contas = [
  { id: 1, codigo: '1.1.02', nome: 'Clientes', tipo: 'Analítica', pai_id: null },
  { id: 2, codigo: '3.1.01', nome: 'Receita de vendas', tipo: 'Analítica', pai_id: null },
  { id: 3, codigo: '1.1', nome: 'Ativo circulante', tipo: 'Sintética', pai_id: null },
];

describe('Contábil + SPED (Onda 2, M11)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(contabilOnda2Service.painel).mockResolvedValue(painel);
    vi.mocked(contabilOnda2Service.listContas).mockResolvedValue(contas);
    vi.mocked(contabilOnda2Service.listObrigacoes).mockResolvedValue([
      obrigacaoPendente,
    ]);
    vi.mocked(contabilOnda2Service.getLancamento).mockResolvedValue(lancamento);
    vi.mocked(contabilOnda2Service.balancete).mockResolvedValue({
      linhas: [
        {
          conta_id: 1, codigo: '1.1.02', nome: 'Clientes', natureza: 'D',
          saldo_anterior: '0.00', debitos: '1500.00', creditos: '0.00',
          saldo_atual: '1500.00',
        },
      ],
      totais: { debitos: '1500.00', creditos: '1500.00' },
    });
    vi.mocked(contabilOnda2Service.dre).mockResolvedValue({
      receitas: [{ codigo: '3.1.01', nome: 'Receita de vendas', valor: '1500.00' }],
      custos_despesas: [],
      total_receitas: '1500.00',
      total_custos_despesas: '0.00',
      resultado: '1500.00',
    });
    vi.mocked(contabilOnda2Service.balanco).mockResolvedValue({
      ativo: [{ codigo: '1.1.02', nome: 'Clientes', valor: '1500.00' }],
      passivo: [],
      patrimonio: [],
      total_ativo: '1500.00',
      total_passivo_pl: '1500.00',
      resultado_acumulado: '1500.00',
      diferenca: '0.00',
      confere: true,
    });
  });

  it('painel mostra KPIs, pendências, últimos lançamentos e gera automáticos', async () => {
    vi.mocked(contabilOnda2Service.gerarAutomaticos).mockResolvedValue({
      criados: 2,
      existentes: 1,
      ignorados: 0,
      mensagens: [],
    });
    render(
      <MemoryRouter>
        <ContabilPainelPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Lançamentos no mês')).toBeTruthy();
    expect(screen.getByText('Resultado do mês')).toBeTruthy();
    expect(screen.getByText('Operações sem conta definida')).toBeTruthy();
    expect(
      screen.getByText('Evento sem mapeamento: Imposto apurado'),
    ).toBeTruthy();
    expect(screen.getByText('Venda de válvula esfera M11')).toBeTruthy();
    expect(screen.getAllByText('EFD ICMS/IPI').length).toBeGreaterThan(0);

    fireEvent.click(
      screen.getByRole('button', { name: 'Gerar lançamentos automáticos' }),
    );
    await waitFor(() => {
      expect(contabilOnda2Service.gerarAutomaticos).toHaveBeenCalledWith(
        expect.any(Number),
        expect.any(Number),
      );
    });
    expect(await screen.findByText(/2 criado\(s\)/)).toBeTruthy();
  });

  it('formulário bloqueia lançamento desbalanceado e salva balanceado', async () => {
    vi.mocked(contabilOnda2Service.createLancamento).mockResolvedValue(lancamento);
    render(
      <MemoryRouter initialEntries={['/contabil/lancamentos/novo']}>
        <Routes>
          <Route
            path="/contabil/lancamentos/novo"
            element={<LancamentoContabilFormPage />}
          />
          <Route
            path="/contabil/lancamentos/:id"
            element={<div>Detalhe do lançamento aberto</div>}
          />
        </Routes>
      </MemoryRouter>,
    );
    expect(
      (await screen.findAllByRole('option', { name: /1\.1\.02 — Clientes/ }))
        .length,
    ).toBeGreaterThan(0);

    fireEvent.change(screen.getByLabelText('Histórico do lançamento'), {
      target: { value: 'Venda manual M11' },
    });
    fireEvent.change(screen.getByLabelText('Conta da partida 1'), {
      target: { value: '1' },
    });
    fireEvent.change(screen.getByLabelText('Valor da partida 1'), {
      target: { value: '100,00' },
    });
    fireEvent.change(screen.getByLabelText('Conta da partida 2'), {
      target: { value: '2' },
    });
    fireEvent.change(screen.getByLabelText('Valor da partida 2'), {
      target: { value: '90,00' },
    });

    const salvar = screen.getByRole('button', {
      name: 'Salvar lançamento',
    }) as HTMLButtonElement;
    expect(salvar.disabled).toBe(true);
    expect(screen.getByText(/Falta crédito de/)).toBeTruthy();

    fireEvent.change(screen.getByLabelText('Valor da partida 2'), {
      target: { value: '100,00' },
    });
    expect(salvar.disabled).toBe(false);
    expect(screen.getByText(/Lançamento balanceado/)).toBeTruthy();

    fireEvent.click(salvar);
    await waitFor(() => {
      expect(contabilOnda2Service.createLancamento).toHaveBeenCalledWith(
        expect.objectContaining({
          historico: 'Venda manual M11',
          partidas: [
            { conta: 1, tipo: 'D', valor: '100.00' },
            { conta: 2, tipo: 'C', valor: '100.00' },
          ],
        }),
      );
    });
    expect(await screen.findByText('Detalhe do lançamento aberto')).toBeTruthy();
  });

  it('detalhe posta o rascunho', async () => {
    vi.mocked(contabilOnda2Service.postarLancamento).mockResolvedValue({
      ...lancamento,
      status: 'POSTADO' as const,
      status_label: 'Postado',
    });
    render(
      <MemoryRouter initialEntries={['/contabil/lancamentos/9']}>
        <Routes>
          <Route
            path="/contabil/lancamentos/:id"
            element={<LancamentoContabilDetalhePage />}
          />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByText(/LC-2026-0009/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Postar lançamento' }));
    await waitFor(() => {
      expect(contabilOnda2Service.postarLancamento).toHaveBeenCalledWith(9);
    });
    expect(await screen.findByText(/postado\. Já entra no balancete/)).toBeTruthy();
  });

  it('relatórios mostram balancete, DRE e balanço que confere', async () => {
    render(
      <MemoryRouter>
        <RelatoriosContabeisPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText(/Balanço confere/)).toBeTruthy();
    expect(screen.getAllByText(/Receita de vendas/).length).toBeGreaterThan(0);
    expect(screen.getByText(/Resultado do mês:/)).toBeTruthy();
  });

  it('SPED lista com CNPJ mascarado, avisa que transmissão é do contador e gera', async () => {
    vi.mocked(contabilOnda2Service.gerarObrigacao).mockResolvedValue(
      obrigacaoGerada,
    );
    render(
      <MemoryRouter>
        <ObrigacoesSpedPage />
      </MemoryRouter>,
    );
    expect((await screen.findAllByText('EFD ICMS/IPI')).length).toBeGreaterThan(0);
    expect(screen.getByText(/CNPJ 12\.\*\*\*/)).toBeTruthy();
    expect(screen.queryByText(/12345678/)).toBeNull();
    expect(screen.getByText(/transmissão é do contador/)).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'Gerar arquivo' }));
    await waitFor(() => {
      expect(contabilOnda2Service.gerarObrigacao).toHaveBeenCalledWith(5);
    });
    expect(
      (await screen.findAllByText('efd-icms-2026-12.txt')).length,
    ).toBeGreaterThan(0);
    expect(
      screen.getByText('Confira o registro de abertura com o contador.'),
    ).toBeTruthy();
  });
});
