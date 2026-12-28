import { useState } from 'react';
import { NexusButton } from '@/components/nexus';
import {
  benchmarkService,
  type AlcadaCompra,
  type AprovacaoCompra,
  type AtivoFixo,
  type Orcamento,
  type OrdemCorte,
  type TabelaPreco,
  type VendaTriangular,
} from '@/services/api/benchmark';
import {
  BannerErro,
  ListaBenchmark,
  dataBr,
  mensagemErro,
  moeda,
} from './benchmarkShared';

/**
 * Telas de lista mínimas (benchmark leva 2), padrão Onda 2: sem modal,
 * sem submenu. Cadastro/edição detalhados ficam para a próxima leva;
 * as ações operacionais essenciais (aprovar compra, corte) já funcionam.
 */

const percentual = (valor: string | number | null | undefined) =>
  valor === null || valor === undefined || valor === ''
    ? '—'
    : `${Number(valor).toLocaleString('pt-BR', { maximumFractionDigits: 2 })}%`;

export function TabelasPrecoPage() {
  return (
    <ListaBenchmark<TabelaPreco>
      titulo="Tabelas de preço"
      descricao="Política comercial por empresa: vigência, itens por produto/família e desconto máximo para a proposta."
      buscar={benchmarkService.tabelasPreco}
      novoHref="/comercial/tabelas-preco/nova"
      novoLabel="Nova tabela"
      detalheHref={(t) => `/comercial/tabelas-preco/${t.id}`}
      vazioTitulo="Nenhuma tabela de preço."
      vazioMensagem="Cadastre uma tabela vigente para a consulta de preço da proposta usar."
      colunas={[
        { titulo: 'Tabela', render: (t) => <span className="font-semibold">{t.nome}</span> },
        {
          titulo: 'Vigência',
          render: (t) => `${dataBr(t.vigencia_inicio)} a ${t.vigencia_fim ? dataBr(t.vigencia_fim) : 'aberta'}`,
        },
        { titulo: 'Itens', alinhamento: 'direita', render: (t) => t.itens?.length ?? 0 },
        {
          titulo: 'Desconto máximo',
          alinhamento: 'direita',
          render: (t) => percentual(t.desconto_maximo_percentual),
        },
        { titulo: 'Ativa', render: (t) => (t.ativa ? 'Sim' : 'Não') },
      ]}
    />
  );
}

export function VendasTriangularesPage() {
  return (
    <ListaBenchmark<VendaTriangular>
      titulo="Vendas triangulares"
      descricao="Venda à ordem: fornecedor entrega direto ao cliente, com as NF de venda e de remessa referenciadas (sem emissão por aqui)."
      buscar={benchmarkService.vendasTriangulares}
      novoHref="/comercial/vendas-triangulares/nova"
      novoLabel="Nova venda triangular"
      detalheHref={(v) => `/comercial/vendas-triangulares/${v.id}`}
      vazioTitulo="Nenhuma venda triangular."
      vazioMensagem="Registre o fluxo fornecedor → cliente e referencie as duas notas."
      colunas={[
        { titulo: 'Número', render: (v) => <span className="font-semibold">{v.numero}</span> },
        { titulo: 'Data', render: (v) => dataBr(v.data) },
        { titulo: 'Fornecedor → Cliente', render: (v) => `${v.fornecedor_nome} → ${v.cliente_nome}` },
        {
          titulo: 'NF venda / remessa',
          render: (v) => `${v.nf_venda_numero || '—'} / ${v.nf_remessa_numero || '—'}`,
        },
        { titulo: 'Status', render: (v) => v.status_display },
        { titulo: 'Venda', alinhamento: 'direita', render: (v) => moeda(v.valor_venda) },
        { titulo: 'Margem', alinhamento: 'direita', render: (v) => moeda(v.margem) },
      ]}
    />
  );
}

export function AlcadasComprasPage() {
  const [erroAcao, setErroAcao] = useState<string | null>(null);
  const [sinal, setSinal] = useState(0);

  const decidir = async (aprovacao: AprovacaoCompra, aprovar: boolean) => {
    setErroAcao(null);
    try {
      if (aprovar) {
        await benchmarkService.aprovarCompra(aprovacao.id);
      } else {
        const motivo = window.prompt('Motivo da rejeição:') || '';
        if (!motivo.trim()) return;
        await benchmarkService.rejeitarCompra(aprovacao.id, motivo);
      }
      setSinal((s) => s + 1);
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível decidir a aprovação.'));
    }
  };

  return (
    <div>
      <BannerErro mensagem={erroAcao} />
      <ListaBenchmark<AlcadaCompra>
        titulo="Limites de aprovação de compras"
        descricao="Faixas de valor por aprovador: pedido de compra dentro da faixa exige aprovação."
        buscar={benchmarkService.alcadasCompra}
        novoHref="/compras/alcadas/nova"
        novoLabel="Nova faixa de limite de aprovação"
        detalheHref={(a) => `/compras/alcadas/${a.id}`}
        vazioTitulo="Nenhum limite de aprovação cadastrado."
        vazioMensagem="Sem faixas ativas, nenhum pedido de compra exige aprovação."
        colunas={[
          { titulo: 'Aprovador', render: (a) => <span className="font-semibold">{a.aprovador_nome}</span> },
          { titulo: 'A partir de', alinhamento: 'direita', render: (a) => moeda(a.valor_minimo) },
          {
            titulo: 'Até',
            alinhamento: 'direita',
            render: (a) => (a.valor_maximo ? moeda(a.valor_maximo) : 'sem teto'),
          },
          { titulo: 'Ativa', render: (a) => (a.ativa ? 'Sim' : 'Não') },
        ]}
      />
      <div className="mt-6">
        <ListaBenchmark<AprovacaoCompra>
          titulo="Aprovações de pedidos de compra"
          descricao="Solicitações geradas pelo limite de aprovação, com decisão do aprovador da faixa."
          buscar={benchmarkService.aprovacoesCompra}
          recarregarSinal={sinal}
          vazioTitulo="Nenhuma solicitação de aprovação."
          vazioMensagem="Pedidos acima do limite da faixa aparecem aqui para decisão."
          colunas={[
            { titulo: 'Pedido', render: (a) => <span className="font-semibold">{a.pedido_numero}</span> },
            { titulo: 'Valor', alinhamento: 'direita', render: (a) => moeda(a.valor) },
            { titulo: 'Aprovador', render: (a) => a.aprovador_nome || '—' },
            { titulo: 'Status', render: (a) => a.status_display },
            {
              titulo: 'Ação',
              render: (a) =>
                a.status === 'PENDENTE' ? (
                  <span className="flex gap-2">
                    <NexusButton type="button" size="sm" onClick={() => void decidir(a, true)}>
                      Aprovar
                    </NexusButton>
                    <NexusButton
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => void decidir(a, false)}
                    >
                      Rejeitar
                    </NexusButton>
                  </span>
                ) : (
                  '—'
                ),
            },
          ]}
        />
      </div>
    </div>
  );
}

export function AtivosFixosPage() {
  return (
    <ListaBenchmark<AtivoFixo>
      titulo="Ativo fixo / patrimônio"
      descricao="Bens da empresa com depreciação linear mensal, valor contábil atual e baixa."
      buscar={benchmarkService.ativosFixos}
      novoHref="/contabil/ativos-fixos/novo"
      novoLabel="Novo ativo fixo"
      detalheHref={(a) => `/contabil/ativos-fixos/${a.id}`}
      vazioTitulo="Nenhum ativo fixo."
      vazioMensagem="Cadastre o bem com valor, residual e vida útil para depreciar mês a mês."
      colunas={[
        { titulo: 'Código', render: (a) => <span className="font-semibold">{a.codigo}</span> },
        { titulo: 'Descrição', render: (a) => a.descricao },
        { titulo: 'Categoria', render: (a) => a.categoria || '—' },
        { titulo: 'Aquisição', render: (a) => dataBr(a.data_aquisicao) },
        { titulo: 'Valor', alinhamento: 'direita', render: (a) => moeda(a.valor_aquisicao) },
        { titulo: 'Depreciação/mês', alinhamento: 'direita', render: (a) => moeda(a.depreciacao_mensal) },
        { titulo: 'Valor contábil', alinhamento: 'direita', render: (a) => moeda(a.valor_contabil_atual) },
        { titulo: 'Status', render: (a) => a.status_display },
      ]}
    />
  );
}

export function OrcamentosPage() {
  return (
    <ListaBenchmark<Orcamento>
      titulo="Orçamento (orçado x realizado)"
      descricao="Gestão orçamentária por empresa, centro de custo e conta, com o realizado dos títulos do mês."
      buscar={benchmarkService.orcamentos}
      novoHref="/financeiro/orcamentos/novo"
      novoLabel="Novo orçamento"
      detalheHref={(o) => `/financeiro/orcamentos/${o.id}`}
      vazioTitulo="Nenhum orçamento."
      vazioMensagem="Cadastre o orçado do mês por centro de custo/conta para acompanhar o realizado."
      colunas={[
        { titulo: 'Competência', render: (o) => <span className="font-semibold">{o.competencia}</span> },
        { titulo: 'Tipo', render: (o) => o.tipo_display },
        { titulo: 'Centro de custo', render: (o) => o.centro_custo_nome || 'Consolidado' },
        { titulo: 'Conta', render: (o) => o.categoria_nome || 'Consolidado' },
        { titulo: 'Orçado', alinhamento: 'direita', render: (o) => moeda(o.valor_orcado) },
        { titulo: 'Realizado', alinhamento: 'direita', render: (o) => moeda(o.valor_realizado) },
        { titulo: '% realizado', alinhamento: 'direita', render: (o) => percentual(o.percentual_realizado) },
        { titulo: 'Situação', render: (o) => (o.estourado ? 'Estourado' : 'Dentro do orçado') },
      ]}
    />
  );
}

export function OrdensCortePage() {
  const [erroAcao, setErroAcao] = useState<string | null>(null);
  const [sinal, setSinal] = useState(0);

  const agir = async (ordem: OrdemCorte, acao: 'iniciar' | 'concluir') => {
    setErroAcao(null);
    try {
      if (acao === 'iniciar') await benchmarkService.iniciarCorte(ordem.id);
      else await benchmarkService.concluirCorte(ordem.id);
      setSinal((s) => s + 1);
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível atualizar a ordem de corte.'));
    }
  };

  return (
    <div>
      <BannerErro mensagem={erroAcao} />
      <ListaBenchmark<OrdemCorte>
        titulo="Ordens de corte"
        descricao="Corte de barra/chapa a partir do pedido: medidas, peças, sobra calculada e status."
        buscar={benchmarkService.ordensCorte}
        recarregarSinal={sinal}
        novoHref="/estoque/ordens-corte/nova"
        novoLabel="Nova ordem de corte"
        detalheHref={(o) => `/estoque/ordens-corte/${o.id}`}
        vazioTitulo="Nenhuma ordem de corte."
        vazioMensagem="Crie a ordem com a medida original e as peças a cortar."
        colunas={[
          { titulo: 'Número', render: (o) => <span className="font-semibold">{o.numero}</span> },
          { titulo: 'Produto', render: (o) => o.produto_descricao },
          { titulo: 'Material', render: (o) => (o.tipo_material === 'CHAPA' ? 'Chapa' : 'Barra') },
          {
            titulo: 'Sobra',
            alinhamento: 'direita',
            render: (o) =>
              o.sobra?.sobra_mm
                ? `${Number(o.sobra.sobra_mm).toLocaleString('pt-BR')} mm`
                : o.sobra?.sobra_mm2
                  ? `${Number(o.sobra.sobra_mm2).toLocaleString('pt-BR')} mm²`
                  : '—',
          },
          {
            titulo: 'Aproveitamento',
            alinhamento: 'direita',
            render: (o) => percentual(o.sobra?.aproveitamento_percentual),
          },
          { titulo: 'Status', render: (o) => o.status_display },
          {
            titulo: 'Ação',
            render: (o) =>
              o.status === 'ABERTA' ? (
                <NexusButton type="button" size="sm" onClick={() => void agir(o, 'iniciar')}>
                  Iniciar corte
                </NexusButton>
              ) : o.status === 'EM_CORTE' ? (
                <NexusButton type="button" size="sm" onClick={() => void agir(o, 'concluir')}>
                  Concluir
                </NexusButton>
              ) : (
                '—'
              ),
          },
        ]}
      />
    </div>
  );
}
