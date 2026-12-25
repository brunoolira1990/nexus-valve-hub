import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import RhPainelPage from './RhPainelPage';
import RhColaboradoresPage from './RhColaboradoresPage';
import RhFolhaDetalhePage from './RhFolhaDetalhePage';
import RhMeusHoleritesPage from './RhMeusHoleritesPage';
import { rhService } from '@/services/api/rh';

vi.mock('@/services/api/rh', () => ({
  rhService: {
    painel: vi.fn(),
    colaboradoresParaSelect: vi.fn(),
    listarVinculos: vi.fn(),
    vinculosParaSelect: vi.fn(),
    obterVinculo: vi.fn(),
    criarVinculo: vi.fn(),
    atualizarVinculo: vi.fn(),
    desligarVinculo: vi.fn(),
    saldoFerias: vi.fn(),
    bancoHoras: vi.fn(),
    listarRubricas: vi.fn(),
    criarRubrica: vi.fn(),
    atualizarRubrica: vi.fn(),
    listarTabelas: vi.fn(),
    criarTabela: vi.fn(),
    atualizarTabela: vi.fn(),
    listarFolhas: vi.fn(),
    obterFolha: vi.fn(),
    criarFolha: vi.fn(),
    acaoFolha: vi.fn(),
    holeritesDaFolha: vi.fn(),
    baixarHoleritePdf: vi.fn(),
    meusHolerites: vi.fn(),
    listarFerias: vi.fn(),
    criarFerias: vi.fn(),
    aprovarFerias: vi.fn(),
    listarPonto: vi.fn(),
    criarPonto: vi.fn(),
    importarPontoCsv: vi.fn(),
    listarBeneficios: vi.fn(),
    criarBeneficio: vi.fn(),
    atualizarBeneficio: vi.fn(),
    listarProvisoes: vi.fn(),
    listarObrigacoes: vi.fn(),
    criarObrigacao: vi.fn(),
    marcarObrigacao: vi.fn(),
  },
}));

const pagina = <T,>(results: T[]) => ({
  count: results.length,
  page: 1,
  page_size: 20,
  total_pages: 1,
  next: null,
  previous: null,
  results,
});

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(rhService.painel).mockResolvedValue({
    colaboradores_ativos: 12,
    folha_mes: { competencia: '2026-12', liquido: '42000.00', custo_total: '58000.00', status: 'CALCULADA' },
    ferias_proximas: [{ vinculo_nome: 'Maria Silva', inicio: '2027-01-05', fim: '2027-01-24', dias: 20 }],
    obrigacoes_pendentes: [{ tipo: 'ESOCIAL_S1200', prazo: '2027-01-15', status: 'PENDENTE', competencia: '2026-12' }],
    aniversariantes_mes: [{ nome: 'João Santos', data: '2026-12-20' }],
    admissoes_90d: 2,
    desligamentos_90d: 1,
    custo_por_departamento: [
      { departamento: 'Comercial', custo: '30000.00' },
      { departamento: 'Produção', custo: '28000.00' },
    ],
    provisao_mes: { competencia: '2026-12', total: '6500.00', por_tipo: {} },
  });
  vi.mocked(rhService.listarVinculos).mockResolvedValue(
    pagina([
      {
        id: 7,
        colaborador: 3,
        colaborador_nome: 'Maria Silva',
        cpf_mascarado: '***.456.789-**',
        empresa: 1,
        empresa_nome: 'Nexus',
        matricula: '000123',
        cargo: 'Vendedora interna',
        departamento: 'Comercial',
        salario: '3500.00',
        tipo_contrato: 'CLT',
        data_admissao: '2024-03-01',
        status: 'ATIVO',
      },
    ]),
  );
  vi.mocked(rhService.obterFolha).mockResolvedValue({
    id: 5,
    empresa: 1,
    empresa_nome: 'Nexus',
    competencia_ano: 2026,
    competencia_mes: 12,
    tipo: 'MENSAL',
    status: 'CALCULADA',
    data_pagamento: '2027-01-05',
    total_proventos: '45000.00',
    total_descontos: '3000.00',
    total_liquido: '42000.00',
    total_inss: '3800.00',
    total_irrf: '900.00',
    total_fgts: '3600.00',
    total_encargos_patronais: '8000.00',
    custo_total: '58000.00',
  });
  vi.mocked(rhService.holeritesDaFolha).mockResolvedValue([
    {
      id: 51,
      vinculo: 7,
      vinculo_nome: 'Maria Silva',
      cargo: 'Vendedora interna',
      departamento: 'Comercial',
      salario_base: '3500.00',
      total_proventos: '3700.00',
      total_descontos: '420.00',
      liquido: '3280.00',
      inss: '330.00',
      irrf: '90.00',
      fgts: '296.00',
      encargos_patronais: '740.00',
      itens: [
        { rubrica_codigo: '001', descricao: 'Salário base', tipo: 'PROVENTO', referencia: '220', valor: '3500.00' },
        { rubrica_codigo: '901', descricao: 'INSS', tipo: 'DESCONTO', referencia: '9', valor: '330.00' },
      ],
    },
  ]);
  vi.mocked(rhService.meusHolerites).mockResolvedValue({
    itens: [
      {
        id: 51,
        competencia: '2026-12',
        tipo_folha: 'MENSAL',
        liquido: '3280.00',
        total_proventos: '3700.00',
        total_descontos: '420.00',
      },
    ],
  });
});

describe('Módulo 12 Folha/RH', () => {
  it('painel mostra KPIs, custo por departamento, férias e obrigações', async () => {
    render(
      <MemoryRouter>
        <RhPainelPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Colaboradores ativos')).toBeTruthy();
    expect(screen.getByText('12')).toBeTruthy();
    expect(screen.getByText(/Custo da folha · dezembro\/2026/)).toBeTruthy();
    expect(screen.getByText('Comercial')).toBeTruthy();
    expect(screen.getByText('Maria Silva')).toBeTruthy();
    expect(screen.getByText('eSocial S-1200 (remuneração)')).toBeTruthy();
    expect(screen.getByText('João Santos')).toBeTruthy();
    expect(screen.getByText('Meus holerites')).toBeTruthy();
  });

  it('lista de colaboradores mostra vínculo compacto com CPF mascarado', async () => {
    render(
      <MemoryRouter>
        <RhColaboradoresPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Maria Silva')).toBeTruthy();
    expect(screen.getByText(/CPF \*\*\*\.456\.789-\*\*/)).toBeTruthy();
    expect(screen.getByText('Vendedora interna')).toBeTruthy();
    expect(screen.getByText(/3\.500,00/)).toBeTruthy();
    expect(screen.getByText('Novo vínculo')).toBeTruthy();
  });

  it('detalhe da folha expande holerite com itens e ações sem modal', async () => {
    render(
      <MemoryRouter initialEntries={['/rh/folhas/5']}>
        <Routes>
          <Route path="/rh/folhas/:id" element={<RhFolhaDetalhePage />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByText(/Folha mensal · dezembro\/2026/)).toBeTruthy();
    expect(screen.getByText('Maria Silva')).toBeTruthy();
    expect(screen.getByText('Calcular')).toBeTruthy();
    expect(screen.getByText('Gerar títulos')).toBeTruthy();
    fireEvent.click(screen.getByText('Maria Silva'));
    expect(await screen.findByText('001')).toBeTruthy();
    expect(screen.getByText(/FGTS \(depósito\)/)).toBeTruthy();
  });

  it('meus holerites lista competência com líquido e PDF', async () => {
    render(
      <MemoryRouter>
        <RhMeusHoleritesPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('dezembro/2026')).toBeTruthy();
    expect(screen.getByText(/3\.280,00/)).toBeTruthy();
    expect(screen.getByText('PDF')).toBeTruthy();
  });

  it('meus holerites sem vínculo mostra o detail do backend sem quebrar', async () => {
    vi.mocked(rhService.meusHolerites).mockResolvedValue({
      itens: [],
      detail: 'Usuário sem colaborador vinculado.',
    });
    render(
      <MemoryRouter>
        <RhMeusHoleritesPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Usuário sem colaborador vinculado.')).toBeTruthy();
  });
});
