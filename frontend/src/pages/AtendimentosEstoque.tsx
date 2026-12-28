import { useCallback, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ExternalLink, Pencil } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { AtendimentoOperacionalBadge } from '@/components/comercial/AtendimentoOperacionalBadge';
import { SecaoEditarAtendimentoOperacional } from '@/components/comercial/SecaoEditarAtendimentoOperacional';
import { ClienteComercialField } from '@/components/comercial/ClienteComercialField';
import { ProdutoComercialField } from '@/components/comercial/ProdutoComercialField';
import { AsyncAutocomplete } from '@/components/ui/AsyncAutocomplete';
import { atendimentosOperacionaisService } from '@/services/api/atendimentosOperacionais';
import { alocacaoAtendimentoService } from '@/services/api/alocacaoAtendimento';
import type {
  AtendimentoOperacionalItem,
  PendenciaAtendimentoOperacional,
  AtendimentosOperacionaisKpis,
  ConciliacaoEntradaQuantitativaKpis,
} from '@/types/atendimentosOperacionais';
import type { OpcaoFornecedor } from '@/types/alocacaoAtendimentoOpcoes';
import { STATUS_ENTRADA_FISCAL, TIPOS_ATENDIMENTO } from '@/types/alocacaoAtendimento';
import type { Cliente, Produto } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { PaginationControls } from '@/components/list/PaginationControls';
import { ErrorState } from '@/components/list/ListStates';
import { EmptyState } from '@/components/nexus/EmptyState';
import { DataTable, DataTableShell } from '@/components/nexus/DataTable';
import { NexusCard } from '@/components/nexus/NexusCard';
import { TableSkeleton } from '@/components/nexus/Skeleton';

function fmtQty(v?: string | null): string {
  if (v == null) return '—';
  const n = Number(v);
  if (Number.isNaN(n)) return v;
  return n.toLocaleString('pt-BR', { maximumFractionDigits: 3 });
}

const ROTAS_ACAO_PENDENCIA: Record<string, string> = {
  CONSULTAR_NFE_ENTRADA: '/nfe-entrada',
  CONSULTAR_COMPRAS: '/pedidos-compra',
  CONSULTAR_CTE_ENTRADA: '/cte-entrada',
};

function AcaoPrioritariaPendencia({
  pendencia,
  onRevisar,
}: {
  pendencia?: PendenciaAtendimentoOperacional;
  onRevisar: () => void;
}) {
  if (!pendencia?.acao) return null;

  if (pendencia.acao === 'REVISAR_ATENDIMENTO') {
    return (
      <button
        type="button"
        className="erp-btn-outline erp-btn-sm inline-flex w-full items-center justify-center gap-1 sm:w-auto"
        onClick={onRevisar}
      >
        <Pencil className="h-3 w-3" />
        {pendencia.acao_label || 'Revisar atendimento'}
      </button>
    );
  }

  const destino = ROTAS_ACAO_PENDENCIA[pendencia.acao];
  if (!destino) return null;

  return (
    <Link to={destino} className="erp-btn-outline erp-btn-sm inline-flex w-full items-center justify-center gap-1 sm:w-auto">
      <ExternalLink className="h-3 w-3" />
      {pendencia.acao_label || 'Consultar'}
    </Link>
  );
}

/** Documentais (status_entrada_fiscal). Preferir bloco quantitativo para conciliação. */
const KPI_CARDS_DOCUMENTAIS: {
  key: keyof AtendimentosOperacionaisKpis;
  label: string;
  filter?: Record<string, string>;
}[] = [
  { key: 'total', label: 'Total de atendimentos' },
  { key: 'entradas_pendentes', label: 'Status documental pendente', filter: { status_entrada_fiscal: 'PENDENTE' } },
  {
    key: 'entradas_conciliadas',
    label: 'Status documental conciliada',
    filter: { status_entrada_fiscal: 'CONCILIADA' },
  },
  {
    key: 'retiradas_fornecedor',
    label: 'Retiradas fornecedor',
    filter: { tipo_atendimento: 'RETIRADA_FORNECEDOR' },
  },
  {
    key: 'entregas_diretas',
    label: 'Entregas diretas',
    filter: { tipo_atendimento: 'ENTREGA_DIRETA_FORNECEDOR_CLIENTE' },
  },
  { key: 'sem_compra_vinculada', label: 'Sem compra vinculada', filter: { somente_sem_compra: 'true' } },
  { key: 'com_cte_conferido', label: 'Com CT-e conferido', filter: { tem_cte_vinculado: 'true' } },
];

const KPI_CARDS_QUANTITATIVOS: {
  key: keyof ConciliacaoEntradaQuantitativaKpis;
  label: string;
  filter?: Record<string, string>;
}[] = [
  { key: 'total_origens', label: 'Origens de entrada' },
  { key: 'conciliadas', label: 'Quantidade conciliada', filter: { estado_operacional: 'CONCILIADO' } },
  { key: 'parciais', label: 'Quantidade parcial', filter: { estado_operacional: 'PARCIAL' } },
  { key: 'divergentes', label: 'Quantidade divergente', filter: { estado_operacional: 'DIVERGENTE' } },
];

/** Preferência S4B-B: bloco quantitativo quando presente; senão só documentais. */
export function resolverExibicaoKpisAtendimentos(kpis: AtendimentosOperacionaisKpis | null | undefined): {
  documentais: typeof KPI_CARDS_DOCUMENTAIS;
  quantitativos: typeof KPI_CARDS_QUANTITATIVOS | null;
  bloco: ConciliacaoEntradaQuantitativaKpis | null;
} {
  const bloco = kpis?.conciliacao_entrada_quantitativa ?? null;
  return {
    documentais: KPI_CARDS_DOCUMENTAIS,
    quantitativos: bloco ? KPI_CARDS_QUANTITATIVOS : null,
    bloco,
  };
}

const AtendimentosEstoque = () => {
  const [kpis, setKpis] = useState<AtendimentosOperacionaisKpis | null>(null);
  const [selCliente, setSelCliente] = useState<Cliente | null>(null);
  const [selProduto, setSelProduto] = useState<Produto | null>(null);
  const [selFornecedor, setSelFornecedor] = useState<OpcaoFornecedor | null>(null);
  const [editId, setEditId] = useState<number | null>(null);

  const {
    items,
    count,
    page,
    pageSize,
    totalPages,
    setPage,
    setPageSize,
    filters,
    setFilter,
    setFilters,
    loading,
    error,
    reload: reloadList,
  } = usePaginatedList<AtendimentoOperacionalItem>({
    fetchPage: async (params) => {
      const data = await atendimentosOperacionaisService.listPaginated(params);
      if (data.kpis) setKpis(data.kpis);
      return data;
    },
    initialFilters: { somente_pendentes: 'true' },
  });

  const reload = useCallback(() => {
    void reloadList();
  }, [reloadList]);

  const applyKpiFilter = (filter?: Record<string, string>) => {
    if (!filter) {
      setFilters({ somente_pendentes: '' });
      return;
    }
    setFilters({
      somente_pendentes: '',
      tipo_atendimento: '',
      status_entrada_fiscal: '',
      estado_operacional: '',
      somente_sem_compra: '',
      tem_nfe_entrada_vinculada: '',
      tem_cte_vinculado: '',
      ...filter,
    });
  };

  const buscarFornecedor = useCallback(
    (term: string, limit?: number) => alocacaoAtendimentoService.opcoesFornecedores(term, { limit: limit ?? 25 }),
    [],
  );

  const filterParams = useMemo(
    () => ({
      search: filters.search || '',
      tipo_atendimento: filters.tipo_atendimento || '',
      status_entrada_fiscal: filters.status_entrada_fiscal || '',
      estado_operacional: filters.estado_operacional || '',
      cliente_id: filters.cliente_id || '',
      produto_id: filters.produto_id || '',
      fornecedor_id: filters.fornecedor_id || '',
      somente_pendentes: filters.somente_pendentes || '',
      somente_sem_compra: filters.somente_sem_compra || '',
      tem_nfe_entrada_vinculada: filters.tem_nfe_entrada_vinculada || '',
      tem_cte_vinculado: filters.tem_cte_vinculado || '',
      data_inicio: filters.data_inicio || '',
      data_fim: filters.data_fim || '',
    }),
    [filters],
  );

  const limparFiltros = () => {
    setSelCliente(null);
    setSelProduto(null);
    setSelFornecedor(null);
    setFilters({});
  };

  return (
    <div>
      <PageHeader
        title="Separação e atendimento de pedidos"
        description="Atendimento operacional de itens por pedido, faturamento e NF-e. Acompanhe retiradas no fornecedor, entregas diretas, entradas pendentes, entradas conciliadas e vínculos com compras, NF-e entrada e CT-e. Esta tela não movimenta estoque nem gera financeiro automaticamente."
      />

      {kpis ? (
        <div className="space-y-3 mb-4">
          {(() => {
            const exibicao = resolverExibicaoKpisAtendimentos(kpis);
            return (
              <>
                {exibicao.quantitativos && exibicao.bloco ? (
                  <div data-testid="kpis-conciliacao-quantitativa">
                    <p className="text-xs text-muted-foreground mb-1.5">
                      Conferência de quantidades (por item de entrada)
                    </p>
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
                      {exibicao.quantitativos.map((card) => (
                        <button
                          key={card.key}
                          type="button"
                          className="rounded-lg border border-border bg-card px-3 py-2 text-left hover:border-primary/40 transition-colors"
                          data-testid={`kpi-qty-${card.key}`}
                          onClick={() => applyKpiFilter(card.filter)}
                          disabled={!card.filter}
                        >
                          <div className="text-2xl font-semibold tabular-nums">
                            {exibicao.bloco![card.key]}
                          </div>
                          <div className="text-xs text-muted-foreground leading-snug">{card.label}</div>
                        </button>
                      ))}
                    </div>
                  </div>
                ) : null}
                <div data-testid="kpis-documentais">
                  {exibicao.bloco ? (
                    <p className="text-xs text-muted-foreground mb-1.5">Indicadores documentais e operacionais</p>
                  ) : null}
                  <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-2">
                    {exibicao.documentais.map((card) => {
                      // Extraído para variável local: o narrowing de
                      // `typeof ... === 'number'` não funciona direto sobre
                      // acesso indexado com chave de união.
                      const valor = kpis[card.key];
                      return (
                        <button
                          key={card.key}
                          type="button"
                          className="text-left rounded-lg border border-border bg-card px-3 py-2 hover:bg-muted/50 transition-colors"
                          onClick={() => applyKpiFilter(card.filter)}
                        >
                          <div className="text-2xl font-semibold tabular-nums">
                            {typeof valor === 'number' ? valor : '—'}
                          </div>
                          <div className="text-xs text-muted-foreground leading-snug">{card.label}</div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              </>
            );
          })()}
        </div>
      ) : null}

      <NexusCard className="p-4 mb-4 space-y-4">
        <div>
          <label className="erp-label">Busca</label>
          <input
            className="erp-input mt-1 w-full"
            placeholder="Buscar por PV, cliente, produto, fornecedor, NF-e, FAT ou PC..."
            value={filterParams.search}
            onChange={(e) => setFilter('search', e.target.value)}
          />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
          <div>
            <label className="erp-label">Tipo de atendimento</label>
            <select
              className="erp-select mt-1 w-full"
              value={filterParams.tipo_atendimento}
              onChange={(e) => setFilter('tipo_atendimento', e.target.value)}
            >
              <option value="">Todos</option>
              {TIPOS_ATENDIMENTO.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="erp-label">Status fiscal</label>
            <select
              className="erp-select mt-1 w-full"
              value={filterParams.status_entrada_fiscal}
              onChange={(e) => setFilter('status_entrada_fiscal', e.target.value)}
            >
              <option value="">Todos</option>
              {STATUS_ENTRADA_FISCAL.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="erp-label">Quantidade (situação da reserva/separação)</label>
            <select
              className="erp-select mt-1 w-full"
              value={filterParams.estado_operacional}
              onChange={(e) => setFilter('estado_operacional', e.target.value)}
            >
              <option value="">Todos</option>
              <option value="SEM_ALOCACAO">Quantidade: sem reserva/separação</option>
              <option value="PARCIAL">Quantidade: parcial</option>
              <option value="CONCILIADO">Quantidade: conciliada</option>
              <option value="DIVERGENTE">Quantidade: divergente</option>
            </select>
          </div>
          <div>
            <label className="erp-label">Data inicial</label>
            <input
              type="date"
              className="erp-input mt-1 w-full"
              value={filterParams.data_inicio}
              onChange={(e) => setFilter('data_inicio', e.target.value)}
            />
          </div>
          <div>
            <label className="erp-label">Data final</label>
            <input
              type="date"
              className="erp-input mt-1 w-full"
              value={filterParams.data_fim}
              onChange={(e) => setFilter('data_fim', e.target.value)}
            />
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="erp-label">Cliente</label>
            <ClienteComercialField
              valueId={selCliente?.id ?? null}
              selectedCliente={selCliente}
              onSelect={(c) => {
                setSelCliente(c);
                setFilter('cliente_id', String(c.id));
              }}
              onClear={() => {
                setSelCliente(null);
                setFilter('cliente_id', '');
              }}
            />
          </div>
          <div>
            <label className="erp-label">Produto</label>
            <ProdutoComercialField
              valueId={selProduto?.id ?? null}
              selectedProduto={selProduto}
              onSelect={(p) => {
                setSelProduto(p);
                setFilter('produto_id', String(p.id));
              }}
              onClear={() => {
                setSelProduto(null);
                setFilter('produto_id', '');
              }}
            />
          </div>
          <div>
            <label className="erp-label">Fornecedor</label>
            <AsyncAutocomplete<OpcaoFornecedor>
              wrapClassName="w-full"
              value={selFornecedor?.id ?? null}
              selectedOption={selFornecedor}
              placeholder="Buscar fornecedor..."
              minChars={2}
              limit={25}
              search={buscarFornecedor}
              getOptionValue={(f) => f.id}
              getOptionLabel={(f) => f.label}
              renderOption={(f) => <span>{f.label}</span>}
              onChange={(_value, option) => {
                setSelFornecedor(option ?? null);
                setFilter('fornecedor_id', option ? String(option.id) : '');
              }}
            />
          </div>
        </div>
        <div className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2 xl:flex xl:flex-wrap xl:gap-4">
          <label className="inline-flex items-center gap-2">
            <input
              type="checkbox"
              checked={filterParams.somente_pendentes === 'true'}
              onChange={(e) => setFilter('somente_pendentes', e.target.checked ? 'true' : '')}
            />
            Somente pendentes
          </label>
          <label className="inline-flex items-center gap-2">
            <input
              type="checkbox"
              checked={filterParams.somente_sem_compra === 'true'}
              onChange={(e) => setFilter('somente_sem_compra', e.target.checked ? 'true' : '')}
            />
            Sem compra vinculada
          </label>
          <label className="inline-flex items-center gap-2">
            <input
              type="checkbox"
              checked={filterParams.tem_nfe_entrada_vinculada === 'true'}
              onChange={(e) => setFilter('tem_nfe_entrada_vinculada', e.target.checked ? 'true' : '')}
            />
            Com NF-e entrada
          </label>
          <label className="inline-flex items-center gap-2">
            <input
              type="checkbox"
              checked={filterParams.tem_cte_vinculado === 'true'}
              onChange={(e) => setFilter('tem_cte_vinculado', e.target.checked ? 'true' : '')}
            />
            Com CT-e conferido
          </label>
        </div>
      </NexusCard>

      {error ? <ErrorState onRetry={() => void reload()} /> : null}
      {loading ? <TableSkeleton rows={6} cols={8} /> : null}
      {!loading && !error ? (
        <DataTableShell>
          <DataTable mobileMode="cards">
            <thead>
              <tr>
                <th>Documento</th>
                <th>Cliente</th>
                <th>Produto</th>
                <th>Quantidades</th>
                <th>Atendimento</th>
                <th>Vínculos</th>
                <th>Pendências</th>
                <th className="w-36">Ações</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={8}>
                    <EmptyState
                      title="Nenhum atendimento encontrado."
                      message="Crie reservas/separações a partir de um Pedido de Venda, Faturamento ou NF-e Saída para acompanhar retirada no fornecedor, entrega direta, entrada pendente ou entrada conciliada."
                      actionLabel="Limpar filtros"
                      onAction={limparFiltros}
                    />
                    <div className="text-center -mt-6 pb-6">
                      <Link to="/pedidos-venda" className="erp-btn-outline erp-btn-sm inline-flex">
                        Ir para Pedidos de Venda
                      </Link>
                    </div>
                  </td>
                </tr>
              ) : (
                items.map((row) => (
                  <tr key={row.id}>
                    <td data-label="Documento" className="text-sm">
                      {row.pedido_venda ? (
                        <div className="font-medium">{row.pedido_venda.numero}</div>
                      ) : (
                        <span className="text-muted-foreground">—</span>
                      )}
                      {(row.faturamento?.numero_faturamento || row.nfe_saida?.titulo) && (
                        <div className="text-xs text-muted-foreground mt-0.5">
                          {[row.faturamento?.numero_faturamento, row.nfe_saida?.titulo].filter(Boolean).join(' · ')}
                        </div>
                      )}
                    </td>
                    <td data-label="Cliente">{row.cliente?.nome || '—'}</td>
                    <td data-label="Produto">
                      <div className="font-medium">{row.produto.codigo}</div>
                      <div className="text-xs text-muted-foreground truncate max-w-[200px]" title={row.produto.descricao}>
                        {row.produto.descricao}
                      </div>
                    </td>
                    <td data-label="Quantidades" className="text-xs tabular-nums whitespace-nowrap">
                      <div>Necessário: {fmtQty(row.quantidade_necessaria)}</div>
                      <div>Atendido: {fmtQty(row.quantidade_atendida)}</div>
                      <div>Pendente: {fmtQty(row.quantidade_pendente)}</div>
                    </td>
                    <td data-label="Atendimento">
                      <div className="flex max-w-[200px] flex-wrap justify-end gap-1 sm:justify-start">
                        {(row.badges ?? []).slice(0, 4).map((b) => (
                          <AtendimentoOperacionalBadge key={`${row.id}-${b.status}`} badge={b} />
                        ))}
                      </div>
                    </td>
                    <td data-label="Vínculos" className="space-y-0.5 text-xs text-muted-foreground">
                      {row.fornecedor?.nome ? <div>Forn.: {row.fornecedor.nome}</div> : null}
                      {row.pedido_compra?.numero ? <div>PC: {row.pedido_compra.numero}</div> : null}
                      {row.nfe_entrada?.numero ? (
                        <div>
                          NF-e Ent.: {row.nfe_entrada.numero}
                          {row.nfe_entrada.status_conferencia
                            ? ` (${row.nfe_entrada.status_conferencia})`
                            : ''}
                        </div>
                      ) : null}
                      {row.cte?.numero ? (
                        <div>
                          CT-e: {row.cte.numero}
                          {row.cte.status_conferencia ? ` (${row.cte.status_conferencia})` : ''}
                        </div>
                      ) : null}
                      {!row.fornecedor && !row.pedido_compra && !row.nfe_entrada && !row.cte ? '—' : null}
                    </td>
                    <td data-label="Pendências" className="min-w-[260px]">
                      {(row.pendencias ?? []).length > 0 ? (
                        <div className="space-y-1">
                          {(row.pendencias ?? []).slice(0, 2).map((pendencia) => (
                            <p
                              key={`${row.id}-${pendencia.codigo}`}
                              className="text-xs leading-snug text-warning-soft-foreground "
                              title={pendencia.descricao}
                            >
                              {pendencia.descricao}
                            </p>
                          ))}
                          {(row.pendencias ?? []).length > 2 ? (
                            <span
                              className="inline-flex items-center rounded-full bg-warning-soft text-warning-soft-foreground px-2 py-0.5 text-[10px] font-medium"
                              title={(row.pendencias ?? []).slice(2).map((p) => p.descricao).join('\n')}
                            >
                              +{(row.pendencias ?? []).length - 2} pendência(s)
                            </span>
                          ) : null}
                        </div>
                      ) : (
                        <span className="text-xs text-muted-foreground">Sem pendências</span>
                      )}
                    </td>
                    <td data-label="Ações">
                      <div className="flex w-full flex-col gap-2 sm:w-auto sm:gap-1">
                        <AcaoPrioritariaPendencia
                          pendencia={row.pendencias?.[0]}
                          onRevisar={() => setEditId(row.id)}
                        />
                        <button
                          type="button"
                          className="erp-btn-outline erp-btn-sm inline-flex w-full items-center justify-center gap-1 sm:w-auto"
                          onClick={() => setEditId(row.id)}
                        >
                          <Pencil className="h-3 w-3" />
                          Editar
                        </button>
                        {row.pedido_venda ? (
                          <Link
                            to={`/pedidos-venda/${row.pedido_venda.id}`}
                            className="erp-btn-outline erp-btn-sm inline-flex w-full items-center justify-center gap-1 sm:w-auto"
                          >
                            <ExternalLink className="h-3 w-3" />
                            PV
                          </Link>
                        ) : null}
                        {row.nfe_saida ? (
                          <Link
                            to={`/nfe-saida/${row.nfe_saida.id}`}
                            className="erp-btn-outline erp-btn-sm inline-flex w-full items-center justify-center gap-1 sm:w-auto"
                          >
                            <ExternalLink className="h-3 w-3" />
                            NF-e
                          </Link>
                        ) : null}
                        <Link
                          to={`/expedicao/nova?alocacao_atendimento_id=${row.id}`}
                          className="erp-btn-outline erp-btn-sm inline-flex w-full items-center justify-center gap-1 sm:w-auto text-primary"
                          title="Gerar expedição a partir desta reserva/separação"
                        >
                          <ExternalLink className="h-3 w-3" />
                          Expedição
                        </Link>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </DataTable>
          {!loading && !error && count > 0 ? (
            <PaginationControls
              page={page}
              pageSize={pageSize}
              count={count}
              totalPages={totalPages}
              onPageChange={setPage}
              onPageSizeChange={setPageSize}
            />
          ) : null}
        </DataTableShell>
      ) : null}

      <SecaoEditarAtendimentoOperacional
        open={editId != null}
        alocacaoId={editId}
        onClose={() => setEditId(null)}
        onSaved={() => void reload()}
      />
    </div>
  );
};

export default AtendimentosEstoque;
