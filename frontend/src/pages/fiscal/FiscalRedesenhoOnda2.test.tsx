import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import FiscalPainelPage from './FiscalPainelPage';
import { MdfeListaPage } from './MdfePages';
import { CertificadosDigitaisPage, LivrosRelatoriosPage } from './CertificadosLivrosPages';
import { fiscalRedesenhoService } from '@/services/api/fiscalRedesenho';

vi.mock('@/services/api/fiscalRedesenho', () => ({
  fiscalRedesenhoService: {
    painel: vi.fn(),
    certificados: vi.fn(),
    livros: vi.fn(),
    baixarLivroCsv: vi.fn(),
    mdfeResumo: vi.fn(),
    mdfeLista: vi.fn(),
    mdfeDetalhe: vi.fn(),
    mdfeSalvar: vi.fn(),
    mdfeEncerrar: vi.fn(),
    mdfeCancelar: vi.fn(),
    mdfeImportarXml: vi.fn(),
  },
}));

const servico = vi.mocked(fiscalRedesenhoService);

beforeEach(() => {
  vi.clearAllMocks();
  servico.painel.mockResolvedValue({
    ano: 2026, mes: 12, modo_escopo: 'empresa',
    empresas: [{ id: 1, razao_social: 'Nexus', cnpj: '03.999.102/0001-50', uf: 'SP', eh_filial: false, empresa_pai_id: null }],
    kpis: {
      nfe_saida_autorizadas: 3, valor_saidas_autorizadas: '3000.00',
      nfe_saida_rejeitadas: 1, nfe_entrada_mes: 2, valor_entradas_mes: '900.00',
      cte_mes: 1, valor_frete_cte_mes: '120.00', dfe_aguardando_manifestacao: 5,
      guias_abertas: 2, valor_guias_abertas: '80.00', mdfe_abertos: 1,
      certificados_em_alerta: 1,
    },
    pendencias: [{
      codigo: 'manifestacao', titulo: '5 Documentos aguardando manifestação',
      quantidade: 5, rota: '/central-dfe', severidade: 'media',
    }],
    apuracao: null, numeracoes: [], certificados: [],
  });
  servico.mdfeResumo.mockResolvedValue({
    total: 1, autorizados_abertos: 1, rascunhos: 0, encerrados: 0,
    cancelados: 0, valor_carga_aberta: '1000.00',
  });
  servico.mdfeLista.mockResolvedValue({
    count: 1,
    results: [{
      id: 7, empresa: 1, empresa_nome: 'Nexus', numero: '7', serie: '1',
      chave_acesso: '35261203999102000150580010000000071123456789',
      status: 'AUTORIZADO', status_label: 'Autorizado',
      data_emissao: '2026-12-20', uf_inicio: 'SP', uf_fim: 'MG',
      municipio_inicio: '', municipio_fim: '', placa_veiculo: 'ABC1D23',
      motorista_nome: 'Motorista', motorista_cpf: '', valor_carga: '1000.00',
      peso_bruto_kg: '800.000', quantidade_documentos: 1,
      chaves_nfe_vinculadas: [], chaves_cte_vinculadas: [],
      protocolo_autorizacao: '', protocolo_encerramento: '',
      encerrado_em: null, cancelado_em: null, motivo_cancelamento: '',
      observacoes: '', criado_em: '', atualizado_em: '',
    }],
  });
  servico.certificados.mockResolvedValue({
    modo_escopo: 'empresa',
    resumo: { total: 1, validos: 0, vencendo_30d: 1, vencidos: 0, sem_certificado: 0 },
    itens: [{
      id: 1, razao_social: 'Nexus', cnpj: '03.999.102/0001-50', uf: 'SP',
      eh_filial: false, empresa_pai_id: null, tem_certificado: true,
      validade: '2027-01-04', dias_para_vencer: 10, situacao: 'VENCENDO',
      ambiente: 'PRODUCAO',
    }],
  });
  servico.livros.mockResolvedValue({
    ano: 2026, mes: 12, modo_escopo: 'empresa', empresas: [],
    resumo: [{ tipo: 'NF-e saída', quantidade: 3, valor: '3000.00' }],
    total_documentos: 3,
    documentos: [{
      tipo: 'NF-e saída', empresa: 'Nexus', numero: '1', serie: '1',
      data: '2026-12-20', participante: 'Cliente', chave: '3526',
      valor: '1000.00', status: 'AUTORIZADA_PRODUCAO',
    }],
  });
});

describe('Fiscal redesenho Onda 2', () => {
  it('painel mostra KPIs e pendências acionáveis', async () => {
    render(<MemoryRouter><FiscalPainelPage /></MemoryRouter>);
    expect(await screen.findByText('Painel Fiscal')).toBeTruthy();
    expect(await screen.findByText('5 Documentos aguardando manifestação')).toBeTruthy();
    expect(screen.getByText('Notas de venda autorizadas')).toBeTruthy();
    expect(screen.getByText('Manifesto de transporte (MDF-e)')).toBeTruthy();
  });

  it('lista de MDF-e mostra documento aberto', async () => {
    render(<MemoryRouter><MdfeListaPage /></MemoryRouter>);
    expect(await screen.findByText(/Nº 7\/1/)).toBeTruthy();
    expect(screen.getByText('ABC1D23')).toBeTruthy();
    expect(screen.getByText('Autorizado')).toBeTruthy();
  });

  it('certificados mostra alerta de vencimento', async () => {
    render(<MemoryRouter><CertificadosDigitaisPage /></MemoryRouter>);
    expect((await screen.findAllByText('Vencendo em 30 dias')).length).toBeGreaterThan(0);
    expect(screen.getByText('03.999.102/0001-50')).toBeTruthy();
  });

  it('livros mostra resumo e documento', async () => {
    render(<MemoryRouter><LivrosRelatoriosPage /></MemoryRouter>);
    expect(await screen.findByText('Livros e relatórios fiscais')).toBeTruthy();
    expect(await screen.findByText('Cliente')).toBeTruthy();
    expect(screen.getByText('Baixar CSV')).toBeTruthy();
  });
});
