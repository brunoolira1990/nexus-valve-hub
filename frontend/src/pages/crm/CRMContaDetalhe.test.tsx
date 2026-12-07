import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import CRMContaDetalhe from './CRMContaDetalhe';
import { crmService, type CrmConta360Resumo } from '@/services/api/crm';

vi.mock('@/services/api/crm', () => ({
  crmService: {
    contas: {
      resumo: vi.fn(),
    },
  },
}));

function LocationProbe({ prefix }: { prefix: string }) {
  const location = useLocation();
  return <div>{prefix} {location.pathname}{location.search}</div>;
}

const resumoFixture: CrmConta360Resumo = {
  cliente: {
    id: 10,
    razao_social: 'Refinaria Sul S/A',
    nome_fantasia: 'Refinaria Sul',
    cnpj: '11222333000181',
    cidade: 'Canoas',
    uf: 'RS',
    telefone: '(51) 3333-2222',
    email: 'suprimentos@refinariasul.example.com',
    contato_responsavel: 'Eduardo Gestor',
    ativo: true,
    bloqueado: false,
  },
  resumo_comercial: {
    oportunidades_abertas: 1,
    oportunidades_ganhas: 1,
    oportunidades_perdidas: 0,
    valor_pipeline_aberto: 45000,
    receita_ponderada: 33750,
    valor_ganho: 20000,
    propostas_total: 1,
    pedidos_venda_total: 1,
    valor_pedidos_venda: 20000,
    atividades_pendentes: 1,
  },
  contatos_cadastro: [
    {
      id: 1,
      tipo: 'COMERCIAL',
      nome: 'Fernanda Compras',
      telefone: '(51) 99999-0000',
      celular: '',
      email: 'fernanda@refinariasul.example.com',
      principal: true,
    },
  ],
  stakeholders_oportunidades: [
    {
      id: 50,
      oportunidade_id: 77,
      oportunidade_titulo: 'Projeto Válvulas Refinaria',
      nome: 'Eng. Roberto Lima',
      cargo: 'Gerente de Engenharia',
      papel: 'ENGENHARIA_TECNICO',
      papel_label: 'Engenharia / Técnico',
      email: 'roberto@refinariasul.example.com',
      telefone: '(51) 98888-1111',
      principal: true,
      observacoes: 'Especificador',
    },
  ],
  oportunidades: [
    {
      id: 77,
      titulo: 'Projeto Válvulas Refinaria',
      status: 'ABERTA',
      etapa: 'PROPOSTA',
      responsavel_nome: 'Maria Comercial',
      valor_estimado: '45000.00',
      probabilidade: 75,
      previsao_fechamento: '2026-12-20',
      proxima_acao: '2026-12-10',
      atualizado_em: '2026-12-07T10:00:00Z',
    },
  ],
  propostas: [
    {
      id: 301,
      numero: 'PROP-20261207-0001',
      status: 'APROVADA',
      data: '2026-12-07',
      valor_total: 45000,
      oportunidade_id: 77,
      oportunidade_titulo: 'Projeto Válvulas Refinaria',
      vendedor_nome: 'Maria Comercial',
    },
  ],
  pedidos_venda: [
    {
      id: 901,
      numero: 'PV-20261207-0001',
      status: 'ABERTO',
      data: '2026-12-07',
      valor_total: 20000,
      proposta_id: 301,
      proposta_numero: 'PROP-20261207-0001',
    },
  ],
  atividades: [
    {
      id: 55,
      titulo: 'Follow-up engenharia',
      tipo: 'REUNIAO',
      status: 'PENDENTE',
      agendada_para: '2026-12-12T10:00:00Z',
      oportunidade_id: 77,
      oportunidade_titulo: 'Projeto Válvulas Refinaria',
      lead_id: null,
      lead_nome: '',
      responsavel_nome: 'Maria Comercial',
    },
  ],
  leads: [
    {
      id: 12,
      nome: 'Lead Refinaria Expansão',
      status: 'CONVERTIDO',
      origem: 'SITE',
      responsavel_nome: 'Maria Comercial',
    },
  ],
};

function renderPage(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/crm/contas/:clienteId" element={<CRMContaDetalhe />} />
        <Route path="/crm/oportunidades/nova" element={<LocationProbe prefix="NovaOpp" />} />
        <Route path="/crm/oportunidades/:id" element={<LocationProbe prefix="DetalheOpp" />} />
        <Route path="/propostas/:id" element={<LocationProbe prefix="DetalheProp" />} />
        <Route path="/pedidos-venda" element={<LocationProbe prefix="DetalhePedido" />} />
        <Route path="/crm/atividades/:id" element={<LocationProbe prefix="DetalheAtv" />} />
        <Route path="/crm/leads/:id" element={<LocationProbe prefix="DetalheLead" />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('CRMContaDetalhe (Conta 360)', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(crmService.contas.resumo).mockResolvedValue(resumoFixture);
  });

  afterEach(cleanup);

  it('bloqueia clienteId invalido sem consultar API', () => {
    renderPage('/crm/contas/abc');
    expect(screen.getByRole('alert')).toHaveTextContent(/inválido/i);
    expect(crmService.contas.resumo).not.toHaveBeenCalled();
  });

  it('exibe Conta 360 consolidada e navega para nova oportunidade com cliente_id', async () => {
    renderPage('/crm/contas/10');

    expect(await screen.findByText('Refinaria Sul S/A')).toBeInTheDocument();
    expect(screen.getByText('Eng. Roberto Lima')).toBeInTheDocument();
    expect(screen.getByText('Engenharia / Técnico')).toBeInTheDocument();
    expect(screen.getByText('Fernanda Compras')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /PROP-20261207-0001/i })).toHaveAttribute('href', '/propostas/301');
    expect(screen.getByRole('link', { name: /Pedido PV-20261207-0001/i })).toHaveAttribute('href', '/pedidos-venda?pedido=901');
    expect(screen.getByRole('link', { name: /Follow-up engenharia/i })).toHaveAttribute('href', '/crm/atividades/55');
    expect(screen.getByRole('link', { name: /Lead Refinaria Expansão/i })).toHaveAttribute('href', '/crm/leads/12');

    const botoesNovaOpp = screen.getAllByRole('button', { name: /Nova oportunidade/i });
    fireEvent.click(botoesNovaOpp[0]);
    expect(await screen.findByText('NovaOpp /crm/oportunidades/nova?cliente_id=10')).toBeInTheDocument();
  });
});
