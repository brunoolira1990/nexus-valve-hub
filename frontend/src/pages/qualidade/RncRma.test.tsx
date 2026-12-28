import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import RncRmaPage from './RncRmaPage';
import RncDetalhePage from './RncDetalhePage';
import RmaDetalhePage from './RmaDetalhePage';
import { rncRmaService } from '@/services/api/rncRma';
import { estoqueAvancadoService } from '@/services/api/estoqueAvancado';

vi.mock('@/services/api/rncRma', () => ({
  rncRmaService: {
    painel: vi.fn(),
    listRncs: vi.fn(),
    getRnc: vi.fn(),
    createRnc: vi.fn(),
    mudarStatusRnc: vi.fn(),
    concluirRnc: vi.fn(),
    cancelarRnc: vi.fn(),
    criarAcao: vi.fn(),
    concluirAcao: vi.fn(),
    cancelarAcao: vi.fn(),
    verificarEficacia: vi.fn(),
    autorizarRmaDeRnc: vi.fn(),
    listRmas: vi.fn(),
    getRma: vi.fn(),
    createRma: vi.fn(),
    receberRma: vi.fn(),
    inspecionarRma: vi.fn(),
    concluirRetrabalhoRma: vi.fn(),
    compensacaoRma: vi.fn(),
    ressarcimentoRma: vi.fn(),
    concluirRma: vi.fn(),
    cancelarRma: vi.fn(),
  },
}));

vi.mock('@/services/api/estoqueAvancado', () => ({
  estoqueAvancadoService: { listDepositos: vi.fn() },
}));

vi.mock('@/services/api/produtos', () => ({
  produtosService: { search: vi.fn().mockResolvedValue([]) },
}));

const rnc = {
  id: 7,
  numero: 'RNC-2026-0001',
  empresa: 1,
  empresa_nome: 'Nexus M10',
  origem: 'CLIENTE' as const,
  origem_label: 'Cliente',
  produto: 1,
  produto_codigo: 'M10-VAL',
  produto_descricao: 'Valvula esfera M10',
  quantidade_afetada: '4.000',
  cliente: 2,
  cliente_nome: 'Cliente M10',
  cliente_cnpj_mascarado: '12.***.***/****-34',
  fornecedor: 3,
  fornecedor_nome: 'Fornecedor M10',
  fornecedor_cnpj_mascarado: '98.***.***/****-76',
  pedido_venda: 5,
  pedido_venda_numero: 'PED-M10-001',
  item_pedido_venda: 11,
  nfe_saida: null,
  nfe_saida_numero: '',
  nfe_entrada: null,
  nfe_entrada_numero: '',
  expedicao: null,
  expedicao_codigo: '',
  canhoto: null,
  certificado_qualidade: null,
  certificado_numero: '',
  corrida: null,
  corrida_numero: '',
  titulo: 'Valvula com vazamento M10',
  descricao: 'Cliente relatou vazamento na haste.',
  motivo: 'DEFEITO_PRODUTO',
  motivo_label: 'Defeito do produto',
  severidade: 'ALTA',
  severidade_label: 'Alta',
  disposicao: 'PENDENTE',
  disposicao_label: 'Pendente de disposição',
  status: 'ABERTA' as const,
  status_label: 'Aberta',
  responsavel: 'Qualidade M10',
  prazo_resolucao: '2026-12-29',
  atrasado: false,
  causa_raiz: '',
  concluida_em: null,
  cancelada_em: null,
  motivo_cancelamento: '',
  acoes_total: 1,
  acoes_abertas: 1,
  rmas_total: 1,
  criado_por_nome: 'Bruno',
  criado_em: '2026-12-24T05:30:00-03:00',
  atualizado_em: '2026-12-24T05:30:00-03:00',
  acoes: [
    {
      id: 21, rnc: 7, rnc_numero: 'RNC-2026-0001', tipo: 'CORRETIVA',
      tipo_label: 'Corretiva', descricao: 'Trocar lote da haste',
      responsavel: 'Qualidade M10', prazo: '2026-12-27', status: 'ABERTA',
      status_label: 'Aberta', concluida_em: null, eficacia: 'PENDENTE',
      eficacia_label: 'Aguardando verificação', verificada_em: null,
      verificada_por_nome: '', observacao_verificacao: '', vencida: false,
      criado_em: '2026-12-24T05:30:00-03:00',
      atualizado_em: '2026-12-24T05:30:00-03:00',
    },
  ],
  eventos: [
    {
      id: 31, tipo: 'ABERTURA', descricao: 'RNC aberto',
      status_anterior: '', status_novo: 'ABERTA',
      registrado_por_nome: 'Bruno', registrado_em: '2026-12-24T05:30:00-03:00',
    },
  ],
};

const rma = {
  id: 8,
  numero: 'RMA-2026-0001',
  empresa: 1,
  empresa_nome: 'Nexus M10',
  rnc: 7,
  rnc_numero: 'RNC-2026-0001',
  tipo: 'TROCA_CLIENTE',
  tipo_label: 'Troca para o cliente',
  cliente: 2,
  cliente_nome: 'Cliente M10',
  cliente_cnpj_mascarado: '12.***.***/****-34',
  fornecedor: 3,
  fornecedor_nome: 'Fornecedor M10',
  fornecedor_cnpj_mascarado: '98.***.***/****-76',
  pedido_venda: 5,
  pedido_venda_numero: 'PED-M10-001',
  nfe_saida: null,
  nfe_saida_numero: '',
  nfe_entrada: null,
  expedicao: null,
  status: 'RECEBIDA' as const,
  status_label: 'Recebida (em quarentena)',
  validade_autorizacao: '2027-01-23',
  deposito_quarentena: 4,
  deposito_quarentena_nome: 'QUARENTENA — Quarentena — Qualidade/RMA',
  localizacao_quarentena: null,
  localizacao_quarentena_codigo: '',
  compensacao_tipo: 'PENDENTE',
  compensacao_label: 'Pendente',
  valor_credito: '0.00',
  compensacao_observacao: '',
  compensacao_registrada_em: null,
  ressarcimento_status: 'PENDENTE',
  ressarcimento_label: 'Pendente',
  valor_ressarcimento: '0.00',
  responsavel: 'Qualidade M10',
  observacao: '',
  concluida_em: null,
  cancelada_em: null,
  motivo_cancelamento: '',
  itens_total: 1,
  quantidade_autorizada_total: '4.000',
  quantidade_recebida_total: '4.000',
  quantidade_em_quarentena_total: '4.000',
  valor_em_quarentena_total: '1200.00',
  criado_por_nome: 'Bruno',
  criado_em: '2026-12-24T05:30:00-03:00',
  atualizado_em: '2026-12-24T05:30:00-03:00',
  itens: [
    {
      id: 41, rma: 8, produto: 1, produto_codigo: 'M10-VAL',
      produto_descricao: 'Valvula esfera M10', corrida_origem: null,
      corrida_origem_numero: '', quantidade_autorizada: '4.000',
      quantidade_recebida: '4.000', quantidade_pendente_recebimento: '0.000',
      quantidade_em_quarentena: '4.000', quantidade_estoque_bom: '0.000',
      quantidade_retrabalho: '0.000', quantidade_descartada: '0.000',
      quantidade_devolvida_fornecedor: '0.000', valor_unitario: '300.0000',
      valor_autorizado: '1200.00', valor_em_quarentena: '1200.00',
      corrida_quarentena: 9, corrida_quarentena_numero: 'RMA-2026-0001-41',
      inspecionado_em: null, inspecionado_por_nome: '',
      observacao_inspecao: '',
    },
  ],
  eventos: [],
};

const painel = {
  empresa_id: 1,
  gerado_em: '2026-12-24T05:30:00-03:00',
  kpis: {
    rnc_abertos: 1, rnc_criticos: 1, rnc_atrasados: 0, rnc_concluidos_mes: 2,
    tempo_medio_resolucao_dias: '3.5', rma_abertos: 1,
    quantidade_em_quarentena: '4.000', valor_em_quarentena: '1200.00',
    valor_credito_aberto: '0.00', ressarcimento_pendente: '1200.00',
    acoes_abertas: 1, acoes_vencidas: 0, acoes_eficacia_pendente: 0,
  },
  por_fornecedor: [{ chave: '3', rotulo: 'Fornecedor M10', total: 1, abertos: 1 }],
  por_cliente: [],
  por_produto: [{ chave: '1', rotulo: 'M10-VAL — Valvula esfera M10', total: 1, abertos: 1 }],
  por_motivo: [{ chave: 'DEFEITO_PRODUTO', rotulo: 'Defeito do produto', total: 1, abertos: 1 }],
  por_origem: [{ chave: 'CLIENTE', rotulo: 'Cliente', total: 1, abertos: 1 }],
  por_severidade_abertos: [],
  proximos_prazos: [
    {
      id: 7, numero: 'RNC-2026-0001', titulo: 'Valvula com vazamento M10',
      produto_descricao: 'Valvula esfera M10', origem: 'CLIENTE',
      origem_label: 'Cliente', severidade: 'ALTA', severidade_label: 'Alta',
      status: 'ABERTA', status_label: 'Aberta',
      prazo_resolucao: '2026-12-29', atrasado: false,
    },
  ],
  acoes_proximas: [],
  rmas_recentes: [],
};

describe('RNC/RMA (Onda 2, M10)', () => {
  beforeEach(() => {
    vi.mocked(rncRmaService.painel).mockResolvedValue(painel);
    vi.mocked(rncRmaService.listRncs).mockResolvedValue([rnc]);
    vi.mocked(rncRmaService.listRmas).mockResolvedValue([rma]);
    vi.mocked(rncRmaService.getRnc).mockResolvedValue(rnc);
    vi.mocked(rncRmaService.getRma).mockResolvedValue(rma);
    vi.mocked(estoqueAvancadoService.listDepositos).mockResolvedValue([
      { id: 1, codigo: 'GER', nome: 'Geral' } as never,
    ]);
  });

  it('painel mostra KPIs, listas clicaveis e CNPJ mascarado', async () => {
    render(
      <MemoryRouter>
        <RncRmaPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Problemas de qualidade abertos')).toBeTruthy();
    expect(screen.getByText('Em quarentena')).toBeTruthy();
    expect(screen.getAllByText(/Valvula com vazamento M10/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/CNPJ 12\.\*\*\*/).length).toBeGreaterThan(0);
    expect(screen.getAllByText('Troca para o cliente').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Defeito do produto').length).toBeGreaterThan(0);
  });

  it('detalhe do RNC mostra plano de acao e autoriza RMA', async () => {
    vi.mocked(rncRmaService.autorizarRmaDeRnc).mockResolvedValue(rma);
    render(
      <MemoryRouter initialEntries={['/qualidade/rnc/7']}>
        <Routes>
          <Route path="/qualidade/rnc/:id" element={<RncDetalhePage />} />
          <Route path="/qualidade/rma/:id" element={<div>RMA aberto</div>} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByText(/RNC-2026-0001/)).toBeTruthy();
    expect(screen.getByText('Trocar lote da haste')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Autorizar devolução/troca' }));
    await waitFor(() => {
      expect(rncRmaService.autorizarRmaDeRnc).toHaveBeenCalledWith(
        7,
        expect.objectContaining({ tipo: 'TROCA_CLIENTE' }),
      );
    });
    expect(await screen.findByText('RMA aberto')).toBeTruthy();
  });

  it('detalhe do RMA recebe e inspeciona item em quarentena', async () => {
    vi.mocked(rncRmaService.receberRma).mockResolvedValue(rma);
    vi.mocked(rncRmaService.inspecionarRma).mockResolvedValue(rma);
    render(
      <MemoryRouter initialEntries={['/qualidade/rma/8']}>
        <Routes>
          <Route path="/qualidade/rma/:id" element={<RmaDetalhePage />} />
        </Routes>
      </MemoryRouter>,
    );
    expect((await screen.findAllByText(/RMA-2026-0001/)).length).toBeGreaterThan(0);
    expect(screen.getByText(/QUARENTENA/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText('Quantidade recebida na devolução/troca'), {
      target: { value: '4' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Receber em quarentena' }));
    await waitFor(() => {
      expect(rncRmaService.receberRma).toHaveBeenCalledWith(8, 41, '4');
    });
    fireEvent.change(screen.getByLabelText('Quantidade aprovada na inspeção'), {
      target: { value: '2' },
    });
    fireEvent.change(screen.getByLabelText('Quantidade para descarte'), {
      target: { value: '2' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Registrar inspeção' }));
    await waitFor(() => {
      expect(rncRmaService.inspecionarRma).toHaveBeenCalledWith(
        8,
        expect.objectContaining({ item: 41, estoque_bom: '2', descarte: '2' }),
      );
    });
  });
});
