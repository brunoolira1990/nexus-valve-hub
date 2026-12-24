import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import ContratosListPage, { resumoTerritorioContrato } from './ContratosListPage';

const UFS_BRASIL = vi.hoisted(() => [
  'AC', 'AL', 'AM', 'AP', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MG', 'MS',
  'MT', 'PA', 'PB', 'PE', 'PI', 'PR', 'RJ', 'RN', 'RO', 'RR', 'RS', 'SC',
  'SE', 'SP', 'TO',
]);

vi.mock('@/services/api/representacao', () => ({
  representadasService: { listPaginated: vi.fn() },
  contratosRepresentacaoService: {
    listPaginated: vi.fn().mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      page: 1,
      page_size: 20,
      total_pages: 1,
      results: [
        {
          id: 2,
          numero: 'CTR-20261224-0002',
          empresa: 1,
          empresa_nome: 'NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
          representada: 1,
          representada_nome: 'FV Sistemas Hidraulicos LTDA',
          representada_cnpj: '05075835000124',
          titulo: '[TESTE] Representação FV Sistemas — termos jurídicos',
          objeto: 'Válvulas e conexões hidráulicas',
          territorio: '',
          ufs_atendidas: UFS_BRASIL,
          exclusividade: true,
          pais: 1,
          pais_nome: 'Brasil',
          estados_detalhe: UFS_BRASIL.map((sigla, i) => ({
            id: i + 1,
            sigla,
            nome: sigla,
            pais: 1,
          })),
          territorio_automatico: 'Território nacional (Brasil)',
          territorio_nacional: true,
          status: 'ATIVO',
          status_label: 'Ativo',
          observacoes: '',
          total_versoes: 1,
          total_anexos: 0,
          versao_vigente: {
            id: 2,
            versao: 1,
            vigencia_inicio: '2026-12-24',
            vigencia_fim: '2027-12-23',
            aliquota_comissao_padrao: '5.0000',
            base_calculo_comissao: 'VALOR_PRODUTOS',
            periodicidade_fechamento: 'MENSAL',
            tipo_regra_vencimento: 'DIA_FIXO_MES_SEGUINTE',
            dia_fixo_pagamento: 10,
            exige_nfse_para_pagamento: true,
          },
        },
      ],
    }),
    resumo: vi.fn().mockResolvedValue({
      contratos_total: 1,
      por_status: { ATIVO: 1 },
      contratos_vigentes: 1,
      versoes_vigentes: 1,
      vencendo_90_dias: 0,
      exclusivos: 1,
      competencia_mes: '2026-12',
      comissao_mes: '0',
      a_receber: '0',
      vencido: '0',
      proximo_pagamento: '2027-01-10',
      dias_pagamento: [10],
    }),
  },
}));

function renderLista() {
  return render(
    <MemoryRouter initialEntries={['/representacao/contratos']}>
      <Routes>
        <Route path="/representacao/contratos" element={<ContratosListPage />} />
        <Route
          path="/representacao/contratos/:id"
          element={<div>Página do contrato</div>}
        />
        <Route
          path="/representacao/contratos/:id/excluir"
          element={<div>Página excluir contrato</div>}
        />
      </Routes>
    </MemoryRouter>,
  );
}

describe('ContratosListPage — padrão profissional', () => {
  it('título em destaque, CNPJ com máscara e território resumido', async () => {
    renderLista();
    expect(
      await screen.findByText('[TESTE] Representação FV Sistemas — termos jurídicos'),
    ).toBeInTheDocument();
    expect(screen.getByText('CTR-20261224-0002')).toBeInTheDocument();
    expect(screen.getByText('05.075.835/0001-24')).toBeInTheDocument();
    expect(screen.queryByText('05075835000124')).toBeNull();
    expect(screen.getByText('Brasil · 27 UFs')).toBeInTheDocument();
    expect(screen.getByText('Exclusivo')).toBeInTheDocument();
    // Nunca a lista gigante de siglas.
    expect(screen.queryByText(/AC, AL, AM/)).toBeNull();
    expect(screen.getByText('5%')).toBeInTheDocument();
    expect(screen.getByText('Pagamento dia 10')).toBeInTheDocument();
    expect(screen.getByText(/24\/12\/2026 → 23\/12\/2027/)).toBeInTheDocument();
    expect(screen.getByText('Ativo')).toBeInTheDocument();
  });

  it('linha clicável abre o contrato; excluir não abre o contrato', async () => {
    renderLista();
    fireEvent.click(
      await screen.findByText('[TESTE] Representação FV Sistemas — termos jurídicos'),
    );
    expect(await screen.findByText('Página do contrato')).toBeInTheDocument();
  });

  it('ação excluir vai para a página de exclusão', async () => {
    renderLista();
    fireEvent.click(
      await screen.findByRole('button', {
        name: /Excluir contrato CTR-20261224-0002/i,
      }),
    );
    expect(await screen.findByText('Página excluir contrato')).toBeInTheDocument();
    expect(screen.queryByText('Página do contrato')).toBeNull();
  });
});

describe('resumoTerritorioContrato', () => {
  it('país inteiro, região, poucas UFs e muitas UFs', () => {
    expect(
      resumoTerritorioContrato({
        territorio_nacional: true,
        pais_nome: 'Brasil',
        ufs_atendidas: UFS_BRASIL,
      }),
    ).toBe('Brasil · 27 UFs');
    expect(
      resumoTerritorioContrato({ ufs_atendidas: ['SP', 'RJ', 'MG', 'ES'] }),
    ).toBe('Região Sudeste · 4 UFs');
    expect(resumoTerritorioContrato({ ufs_atendidas: ['SP', 'RJ'] })).toBe('RJ, SP');
    expect(
      resumoTerritorioContrato({
        ufs_atendidas: ['SP', 'RJ', 'MG', 'BA', 'PR', 'RS', 'SC'],
      }),
    ).toBe('7 UFs · BA, MG, PR…');
    expect(
      resumoTerritorioContrato({ territorio: 'Grande São Paulo' }),
    ).toBe('Grande São Paulo');
  });
});
