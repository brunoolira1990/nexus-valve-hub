import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import CRMOportunidadeDetalhe from './CRMOportunidadeDetalhe';
import { crmService, type CrmHistoricoOportunidade, type CrmOportunidade } from '@/services/api/crm';
import { clientesService } from '@/services/api/clientes';
import { colaboradoresService } from '@/services/api/colaboradores';
import { produtosService } from '@/services/api/produtos';
import type { Cliente, Colaborador, Produto } from '@/types';

vi.mock('@/services/api/crm', () => ({
  crmService: {
    leads: { getAll: vi.fn() },
    oportunidades: {
      getById: vi.fn(),
      historico: vi.fn(),
      criarNota: vi.fn(),
      criarItemEscopo: vi.fn(),
      atualizarItemEscopo: vi.fn(),
      excluirItemEscopo: vi.fn(),
      aplicarValorEscopo: vi.fn(),
      criarStakeholder: vi.fn(),
      atualizarStakeholder: vi.fn(),
      excluirStakeholder: vi.fn(),
      create: vi.fn(),
      update: vi.fn(),
      delete: vi.fn(),
    },
  },
}));

vi.mock('@/services/api/clientes', () => ({
  clientesService: { getAll: vi.fn() },
}));

vi.mock('@/services/api/colaboradores', () => ({
  colaboradoresService: { getAll: vi.fn() },
}));

vi.mock('@/services/api/produtos', () => ({
  produtosService: { getAll: vi.fn() },
}));

function LocationProbe({ prefix }: { prefix: string }) {
  const location = useLocation();
  return <div>{prefix} {location.pathname}{location.search}</div>;
}

const oppFixture: CrmOportunidade = {
  id: 77,
  titulo: 'Projeto Válvulas Refinaria',
  status: 'ABERTA',
  etapa: 'PROPOSTA',
  lead_id: null,
  lead_nome: '',
  cliente_id: 10,
  cliente_nome: 'Refinaria Sul S/A',
  responsavel_id: 2,
  responsavel_nome: 'Maria Comercial',
  valor_estimado: '45000.00',
  probabilidade: 75,
  previsao_fechamento: '2026-12-20',
  proxima_acao: '2026-12-10',
  motivo_perda: '',
  observacoes: 'Urgente',
  propostas_count: 1,
  propostas_resumo: [
    {
      id: 301,
      numero: 'PROP-20261207-0001',
      status: 'CONVERTIDA',
      data: '2026-12-07',
      valor_total: 45000,
      pedidos_gerados_resumo: [
        { id: 901, numero: 'PV-20261207-0001', status: 'ABERTO', valor_total: 45000 },
      ],
    },
  ],
  pedidos_venda_resumo: [
    {
      id: 901,
      numero: 'PV-20261207-0001',
      status: 'ABERTO',
      data: '2026-12-07',
      valor_total: 45000,
      proposta_id: 301,
      proposta_numero: 'PROP-20261207-0001',
    },
  ],
  criado_em: '2026-12-07T10:00:00Z',
  atualizado_em: '2026-12-07T10:00:00Z',
};

function renderPage(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/crm/oportunidades" element={<div>Listagem Oportunidades</div>} />
        <Route path="/crm/oportunidades/nova" element={<CRMOportunidadeDetalhe />} />
        <Route path="/crm/oportunidades/:id" element={<CRMOportunidadeDetalhe />} />
        <Route path="/propostas/nova" element={<LocationProbe prefix="NovaProposta" />} />
        <Route path="/propostas/:id" element={<LocationProbe prefix="DetalheProposta" />} />
        <Route path="/pedidos-venda" element={<LocationProbe prefix="DetalhePedido" />} />
        <Route path="/crm/atividades/nova" element={<LocationProbe prefix="NovaAtividade" />} />
        <Route path="/crm/atividades/:id" element={<LocationProbe prefix="DetalheAtividade" />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('CRMOportunidadeDetalhe', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(crmService.leads.getAll).mockResolvedValue([]);
    vi.mocked(clientesService.getAll).mockResolvedValue([
      { id: 10, razao_social: 'Refinaria Sul S/A' } as Cliente,
    ]);
    vi.mocked(colaboradoresService.getAll).mockResolvedValue([
      { id: 2, nome: 'Maria Comercial', ativo: true } as Colaborador,
    ]);
    vi.mocked(produtosService.getAll).mockResolvedValue([
      { id: 501, codigo_completo: 'VE-2-300', descricao: 'Válvula Esfera 2" 300#', unidade: 'PC', ncm: '84818200' } as Produto,
    ]);
    vi.mocked(crmService.oportunidades.historico).mockResolvedValue({
      count: 0,
      page: 1,
      page_size: 50,
      total_pages: 1,
      next: null,
      previous: null,
      results: [],
    });
  });

  afterEach(cleanup);

  it('cria nova oportunidade com responsavel_id e redireciona para o detalhe', async () => {
    vi.mocked(crmService.oportunidades.create).mockResolvedValue({ ...oppFixture, id: 88, titulo: 'Nova Negociação' });
    vi.mocked(crmService.oportunidades.getById).mockResolvedValue({ ...oppFixture, id: 88, titulo: 'Nova Negociação' });

    renderPage('/crm/oportunidades/nova');

    expect(await screen.findByRole('heading', { name: 'Nova oportunidade' })).toBeInTheDocument();
    expect(crmService.oportunidades.getById).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/Título/i), { target: { value: 'Nova Negociação' } });
    fireEvent.change(screen.getByLabelText(/^Cliente$/i), { target: { value: '10' } });
    fireEvent.change(screen.getByLabelText(/Responsável/i), { target: { value: '2' } });
    fireEvent.change(screen.getByLabelText(/Observações/i), { target: { value: 'Escopo técnico' } });
    fireEvent.click(screen.getByRole('button', { name: /Salvar/i }));

    await waitFor(() => {
      expect(crmService.oportunidades.create).toHaveBeenCalledWith(
        expect.objectContaining({
          titulo: 'Nova Negociação',
          cliente_id: 10,
          responsavel_id: 2,
          observacoes: 'Escopo técnico',
        }),
      );
    });
    expect(await screen.findByText('Propostas e Pedidos vinculados')).toBeInTheDocument();
  });

  it('carrega detalhe da oportunidade, exibe propostas/pedidos e navega para gerar proposta', async () => {
    vi.mocked(crmService.oportunidades.getById).mockResolvedValue(oppFixture);

    renderPage('/crm/oportunidades/77');

    expect(screen.getByRole('status')).toHaveTextContent('Carregando oportunidade...');
    expect(await screen.findByRole('heading', { name: 'Projeto Válvulas Refinaria' })).toBeInTheDocument();
    expect(crmService.oportunidades.getById).toHaveBeenCalledWith(77);

    expect(screen.getByRole('link', { name: 'PROP-20261207-0001' })).toHaveAttribute('href', '/propostas/301');
    expect(screen.getByRole('link', { name: 'Pedido PV-20261207-0001' })).toHaveAttribute('href', '/pedidos-venda?pedido=901');
    expect(screen.getByText(/75% · Pond\.: R\$ 33\.750,00/)).toBeInTheDocument();
    expect(screen.getByText('Atividades e Retorno')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Gerar proposta' }));
    expect(await screen.findByText('NovaProposta /propostas/nova?oportunidade_id=77')).toBeInTheDocument();
  });

  it('bloqueia ID invalido sem chamar getById', () => {
    renderPage('/crm/oportunidades/invalido');
    expect(screen.getByRole('alert')).toHaveTextContent('Identificador de oportunidade inválido.');
    expect(crmService.oportunidades.getById).not.toHaveBeenCalled();
  });

  it('exibe erro e permite tentar novamente ao falhar carregamento', async () => {
    vi.mocked(crmService.oportunidades.getById)
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce(oppFixture);

    renderPage('/crm/oportunidades/77');
    expect(await screen.findByRole('alert')).toHaveTextContent('Não foi possível carregar a oportunidade.');
    fireEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
    expect(await screen.findByRole('heading', { name: 'Projeto Válvulas Refinaria' })).toBeInTheDocument();
  });

  it('pre-seleciona lead quando aberta via /crm/oportunidades/nova?lead_id=33', async () => {
    vi.mocked(crmService.leads.getAll).mockResolvedValue([
      { id: 33, nome: 'Metalúrgica Horizonte Ltda' } as never,
    ]);
    renderPage('/crm/oportunidades/nova?lead_id=33');
    const leadSelect = (await screen.findByLabelText(/^Interessado$/i)) as HTMLSelectElement;
    await waitFor(() => {
      expect(leadSelect.value).toBe('33');
    });
  });

  it('exibe linha do tempo com links, filtra eventos e cria nota rapida sem recarregar getById', async () => {
    const eventoFeed: CrmHistoricoOportunidade = {
      id: 701,
      oportunidade_id: 77,
      tipo: 'CONVERSAO',
      tipo_label: 'Conversão em pedido',
      titulo: 'Pedido de venda PV-20261207-0001 gerado',
      descricao: 'Conversão total concluída.',
      usuario_id: 2,
      usuario_nome: 'Maria Comercial',
      dados: {
        proposta_id: 301,
        proposta_numero: 'PROP-20261207-0001',
        pedido_venda_id: 901,
        pedido_venda_numero: 'PV-20261207-0001',
        atividade_id: 55,
      },
      criado_em: '2026-12-07T17:30:00Z',
    };
    vi.mocked(crmService.oportunidades.getById).mockResolvedValue(oppFixture);
    vi.mocked(crmService.oportunidades.historico).mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 50,
      total_pages: 1,
      next: null,
      previous: null,
      results: [eventoFeed],
    });
    vi.mocked(crmService.oportunidades.criarNota).mockResolvedValue({
      ...eventoFeed,
      id: 702,
      tipo: 'NOTA',
      tipo_label: 'Nota rápida',
      titulo: 'Retorno comprador',
      descricao: 'Aguardando OC oficial.',
      dados: { origem: 'nota_rapida' },
    });

    renderPage('/crm/oportunidades/77');

    expect(await screen.findByText('Linha do Tempo / Feed da Oportunidade')).toBeInTheDocument();
    expect(await screen.findByText('Pedido de venda PV-20261207-0001 gerado')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Proposta PROP-20261207-0001' })).toHaveAttribute('href', '/propostas/301');
    expect(screen.getByRole('link', { name: 'Atividade #55' })).toHaveAttribute('href', '/crm/atividades/55');

    // Filtrar por tipo chama historico sem rechamar getById
    fireEvent.change(screen.getByLabelText('Filtrar eventos por tipo'), { target: { value: 'NOTA' } });
    await waitFor(() => {
      expect(crmService.oportunidades.historico).toHaveBeenCalledWith(77, {
        limit: 50,
        tipo: 'NOTA',
        search: undefined,
      });
    });
    expect(crmService.oportunidades.getById).toHaveBeenCalledTimes(1);

    // Criar nota rápida
    fireEvent.change(screen.getByLabelText('Título da nota'), { target: { value: 'Retorno comprador' } });
    fireEvent.change(screen.getByLabelText('Conteúdo da nota'), { target: { value: 'Aguardando OC oficial.' } });
    fireEvent.click(screen.getByRole('button', { name: 'Adicionar nota' }));

    await waitFor(() => {
      expect(crmService.oportunidades.criarNota).toHaveBeenCalledWith(77, {
        titulo: 'Retorno comprador',
        descricao: 'Aguardando OC oficial.',
      });
    });
  });

  it('gerencia Escopo Tecnico inline (adicionar, aplicar soma e remover) sem modal', async () => {
    const itemExistente = {
      id: 101,
      oportunidade_id: 77,
      produto_id: 501,
      produto_codigo: 'VE-2-300',
      produto_descricao: 'Válvula Esfera 2" 300#',
      produto_unidade: 'PC',
      produto_ncm: '84818200',
      descricao_tecnica: 'Válvula Esfera 2" 300#',
      quantidade: '2.000',
      valor_unitario_estimado: '1500.00',
      valor_total_estimado: 3000,
      observacao_tecnica: 'Vedação PTFE',
      ordem: 1,
      criado_em: '2026-12-07T10:00:00Z',
      atualizado_em: '2026-12-07T10:00:00Z',
    };
    vi.mocked(crmService.oportunidades.getById).mockResolvedValue({
      ...oppFixture,
      itens_escopo: [itemExistente],
      itens_escopo_count: 1,
      valor_escopo_estimado: 3000,
    });
    vi.mocked(crmService.oportunidades.criarItemEscopo).mockResolvedValue({
      id: 102,
      oportunidade_id: 77,
      produto_id: null,
      produto_codigo: '',
      produto_descricao: '',
      produto_unidade: '',
      produto_ncm: '',
      descricao_tecnica: 'Flange sobreposto 2" A105',
      quantidade: '4.000',
      valor_unitario_estimado: '250.00',
      valor_total_estimado: 1000,
      observacao_tecnica: 'Com juntas',
      ordem: 2,
      criado_em: '2026-12-07T11:00:00Z',
      atualizado_em: '2026-12-07T11:00:00Z',
      valor_escopo_estimado: 4000,
      oportunidade_valor_estimado: '45000.00',
    });
    vi.mocked(crmService.oportunidades.aplicarValorEscopo).mockResolvedValue({
      oportunidade_id: 77,
      valor_estimado: '4000.00',
      valor_escopo_estimado: 4000,
    });
    vi.mocked(crmService.oportunidades.excluirItemEscopo).mockResolvedValue({
      deleted: true,
      valor_escopo_estimado: 3000,
      oportunidade_valor_estimado: '4000.00',
    });

    renderPage('/crm/oportunidades/77');

    expect(await screen.findByText('Escopo Técnico / Itens Estimados')).toBeInTheDocument();
    expect(screen.getByText('VE-2-300')).toBeInTheDocument();
    expect(screen.getByText('Válvula Esfera 2" 300#')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Descrição técnica do item'), {
      target: { value: 'Flange sobreposto 2" A105' },
    });
    fireEvent.change(screen.getByLabelText('Quantidade do item'), { target: { value: '4' } });
    fireEvent.change(screen.getByLabelText('Valor unitário estimado'), { target: { value: '250' } });
    fireEvent.change(screen.getByLabelText('Observação técnica do item'), { target: { value: 'Com juntas' } });
    fireEvent.click(screen.getByRole('button', { name: 'Adicionar item' }));

    await waitFor(() => {
      expect(crmService.oportunidades.criarItemEscopo).toHaveBeenCalledWith(77, {
        produto_id: null,
        descricao_tecnica: 'Flange sobreposto 2" A105',
        quantidade: '4',
        valor_unitario_estimado: '250',
        observacao_tecnica: 'Com juntas',
        atualizar_valor_estimado: false,
      });
    });
    expect(await screen.findByText('Flange sobreposto 2" A105')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Aplicar soma no valor estimado' }));
    await waitFor(() => {
      expect(crmService.oportunidades.aplicarValorEscopo).toHaveBeenCalledWith(77);
    });

    fireEvent.click(screen.getByLabelText('Remover item Flange sobreposto 2" A105'));
    await waitFor(() => {
      expect(crmService.oportunidades.excluirItemEscopo).toHaveBeenCalledWith(77, 102, {
        atualizar_valor_estimado: false,
      });
    });
  });

  it('exibe link Conta 360 e gerencia Stakeholders inline sem modal', async () => {
    vi.mocked(crmService.oportunidades.getById).mockResolvedValue({
      ...oppFixture,
      stakeholders: [
        {
          id: 501,
          oportunidade_id: 77,
          nome: 'Carla Mendes',
          cargo: 'Diretora de Suprimentos',
          papel: 'DECISOR',
          papel_label: 'Decisor',
          email: 'carla@refinariasul.example.com',
          telefone: '(51) 99999-0001',
          principal: true,
          observacoes: 'Aprova pedido acima de 30k',
          criado_em: '2026-12-07T10:00:00Z',
          atualizado_em: '2026-12-07T10:00:00Z',
        },
      ],
      stakeholders_count: 1,
    });
    vi.mocked(crmService.oportunidades.criarStakeholder).mockResolvedValue({
      id: 502,
      oportunidade_id: 77,
      nome: 'Eng. Roberto Lima',
      cargo: 'Engenheiro de Processos',
      papel: 'ENGENHARIA_TECNICO',
      papel_label: 'Engenharia / Técnico',
      email: 'roberto@refinariasul.example.com',
      telefone: '(51) 98888-2222',
      principal: false,
      observacoes: 'Valida folha de dados',
      criado_em: '2026-12-07T11:00:00Z',
      atualizado_em: '2026-12-07T11:00:00Z',
    });
    vi.mocked(crmService.oportunidades.excluirStakeholder).mockResolvedValue({ deleted: true });

    renderPage('/crm/oportunidades/77');

    expect(await screen.findByText('Stakeholders / Contatos do Negócio')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Ver Conta 360°' })).toHaveAttribute('href', '/crm/contas/10');
    expect(screen.getByText('Carla Mendes')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Nome do stakeholder'), { target: { value: 'Eng. Roberto Lima' } });
    fireEvent.change(screen.getByLabelText('Papel do stakeholder'), { target: { value: 'ENGENHARIA_TECNICO' } });
    fireEvent.change(screen.getByLabelText('Cargo do stakeholder'), { target: { value: 'Engenheiro de Processos' } });
    fireEvent.change(screen.getByLabelText('E-mail do stakeholder'), { target: { value: 'roberto@refinariasul.example.com' } });
    fireEvent.change(screen.getByLabelText('Telefone do stakeholder'), { target: { value: '(51) 98888-2222' } });
    fireEvent.change(screen.getByLabelText('Observações do stakeholder'), { target: { value: 'Valida folha de dados' } });
    fireEvent.click(screen.getByRole('button', { name: 'Adicionar stakeholder' }));

    await waitFor(() => {
      expect(crmService.oportunidades.criarStakeholder).toHaveBeenCalledWith(77, {
        nome: 'Eng. Roberto Lima',
        cargo: 'Engenheiro de Processos',
        papel: 'ENGENHARIA_TECNICO',
        email: 'roberto@refinariasul.example.com',
        telefone: '(51) 98888-2222',
        principal: false,
        observacoes: 'Valida folha de dados',
      });
    });
    expect(await screen.findByText('Eng. Roberto Lima')).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText('Remover stakeholder Eng. Roberto Lima'));
    await waitFor(() => {
      expect(crmService.oportunidades.excluirStakeholder).toHaveBeenCalledWith(77, 502);
    });
  });
});
