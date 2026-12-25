import { useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Download, FileDown, Pencil, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { FilterBar } from '@/components/list/FilterBar';
import { DataTable } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { AtendimentoOperacionalInline } from '@/components/comercial/AtendimentoOperacionalInline';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { formatDateBr } from '@/lib/dateBr';
import { formatMoneyBRL } from '@/lib/numberFields';
import { MSG_PDF_PEDIDO_SEM_ID, resolvePedidoVendaId } from '@/lib/pedidoVendaId';
import { pedidosVendaService } from '@/services/api/comercial';
import type { PedidoVenda } from '@/types';
import {
  CelulaPrincipal,
  KpiLista,
  dinheiroResumoLista,
  numeroResumoLista,
  useResumoLista,
} from '@/components/list/resumoLista';

/**
 * Lista de pedidos de venda (Lote 4).
 * Criar/editar acontece na página dedicada /pedidos-venda/novo e
 * /pedidos-venda/:id; excluir, na confirmação dedicada
 * /pedidos-venda/:id/excluir. O formulário embutido antigo (modal) foi
 * removido — ele não era mais alcançável pelas rotas.
 */
const PedidosVenda = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const resumo = useResumoLista('pedidos-venda/');
  const statusUrl = searchParams.get('status') || '';
  const pedidoDeepLink = searchParams.get('pedido');
  const clienteIdUrl = searchParams.get('cliente_id') || '';

  const {
    items,
    count,
    page,
    pageSize,
    totalPages,
    search,
    setSearch,
    setPage,
    setPageSize,
    filters,
    setFilter,
    loading: loadingList,
    error: loadError,
    reload: load,
  } = usePaginatedList<PedidoVenda>({
    fetchPage: pedidosVendaService.listPaginated,
    initialFilters: {
      ...(statusUrl ? { status: statusUrl } : {}),
      ...(clienteIdUrl ? { cliente_id: clienteIdUrl } : {}),
    },
  });

  useEffect(() => {
    if (statusUrl) setFilter('status', statusUrl);
  }, [statusUrl, setFilter]);

  // Links antigos /pedidos-venda?pedido=<id> abrem o detalhe dedicado.
  useEffect(() => {
    if (pedidoDeepLink && /^[1-9]\d*$/.test(pedidoDeepLink)) {
      navigate(`/pedidos-venda/${pedidoDeepLink}`, { replace: true });
    }
  }, [pedidoDeepLink, navigate]);

  const handleVisualizarPdf = async (pedido: PedidoVenda) => {
    const id = resolvePedidoVendaId(pedido);
    if (id == null) {
      toast.error(MSG_PDF_PEDIDO_SEM_ID);
      return;
    }
    const previewTab = window.open('about:blank', '_blank');
    if (!previewTab) {
      toast.error('Não foi possível abrir uma nova aba (pop-up bloqueado).');
      return;
    }
    try {
      await pedidosVendaService.visualizarPdf(
        id,
        pedido.numero || String(id),
        previewTab,
        MSG_PDF_PEDIDO_SEM_ID,
      );
    } catch (e) {
      previewTab.close();
      toast.error(
        e instanceof Error ? e.message : 'Não foi possível visualizar o PDF do pedido de venda.',
      );
    }
  };

  const handleBaixarPdf = async (pedido: PedidoVenda) => {
    const id = resolvePedidoVendaId(pedido);
    if (id == null) {
      toast.error(MSG_PDF_PEDIDO_SEM_ID);
      return;
    }
    try {
      await pedidosVendaService.baixarPdf(id, pedido.numero || String(id), MSG_PDF_PEDIDO_SEM_ID);
    } catch (e) {
      toast.error(
        e instanceof Error ? e.message : 'Não foi possível baixar o PDF do pedido de venda.',
      );
    }
  };

  return (
    <ListPageShell
      title="Pedidos de Venda"
      description="Gestão de pedidos comerciais, status e faturamento."
      onAdd={() => navigate('/pedidos-venda/novo')}
      addLabel="Novo Pedido"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar por número ou cliente…"
      loading={loadingList}
      error={loadError ? 'Não foi possível carregar os pedidos de venda.' : null}
      onRetry={() => void load()}
      empty={!loadingList && items.length === 0}
      emptyTitle="Nenhum pedido de venda encontrado."
      emptyActionLabel="Novo pedido"
      onEmptyAction={() => navigate('/pedidos-venda/novo')}
      pagination={{
        page,
        pageSize,
        count,
        totalPages,
        onPageChange: setPage,
        onPageSizeChange: setPageSize,
      }}
      summary={(
        <>
          <KpiLista rotulo="A faturar" valor={numeroResumoLista(resumo, 'a_faturar')} detalhe={`${dinheiroResumoLista(resumo, 'valor_a_faturar')} aguardando faturamento`} />
          <KpiLista rotulo="Faturados no mês" valor={numeroResumoLista(resumo, 'faturados_mes')} detalhe={dinheiroResumoLista(resumo, 'valor_faturado_mes')} />
          <KpiLista rotulo="Pedidos no total" valor={numeroResumoLista(resumo, 'total')} detalhe="na empresa selecionada" />
        </>
      )}
      filters={
        <FilterBar
          filters={[
            {
              key: 'status',
              label: 'Status',
              value: filters.status || '',
              options: [
                { value: 'aberto', label: 'Aberto' },
                { value: 'PARCIAL', label: 'Parcialmente faturado' },
                { value: 'FATURADO', label: 'Faturado' },
                { value: 'CANCEL', label: 'Cancelado' },
              ],
            },
          ]}
          onChange={setFilter}
        />
      }
    >
      <DataTable mobileMode="cards">
        <thead>
          <tr>
            <th>Pedido</th>
            <th>Cliente</th>
            <th>Status</th>
            <th className="text-right">Valor total</th>
            <th className="w-36 text-right">Ações</th>
          </tr>
        </thead>
        <tbody>
          {items.map((e) => {
            const pedidoId = resolvePedidoVendaId(e);
            return (
              <tr key={pedidoId ?? e.numero}>
                <td data-label="Pedido">
                  <CelulaPrincipal principal={e.numero || '—'} secundario={formatDateBr(e.data)} />
                </td>
                <td data-label="Cliente">
                  <CelulaPrincipal principal={e.cliente_nome || '—'} />
                  <AtendimentoOperacionalInline
                    resumo={e.resumo_atendimento_operacional}
                    apenasComAlocacao
                    maxBadges={2}
                  />
                </td>
                <td data-label="Status">
                  <StatusBadge status={e.status} />
                </td>
                <td data-label="Valor total" className="whitespace-nowrap text-right font-semibold tabular-nums">{formatMoneyBRL(e.valor_total ?? 0)}</td>
                <td data-label="Ações" className="text-right">
                  <div className="flex items-center justify-end gap-1">
                    <button
                      type="button"
                      onClick={() => navigate(`/pedidos-venda/${pedidoId}`)}
                      className="erp-btn-ghost erp-btn-sm"
                      title="Editar"
                      aria-label={`Editar pedido ${e.numero}`}
                    >
                      <Pencil className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleVisualizarPdf(e)}
                      className="erp-btn-ghost erp-btn-sm"
                      title="Visualizar PDF"
                      aria-label={`Visualizar PDF do pedido ${e.numero}`}
                    >
                      <FileDown className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleBaixarPdf(e)}
                      className="erp-btn-ghost erp-btn-sm"
                      title="Baixar PDF"
                      aria-label={`Baixar PDF do pedido ${e.numero}`}
                    >
                      <Download className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        navigate(`/pedidos-venda/${pedidoId}/excluir`, {
                          state: { voltar: '/pedidos-venda' },
                        })
                      }
                      className="erp-btn-ghost erp-btn-sm text-destructive"
                      title="Excluir"
                      aria-label={`Excluir pedido ${e.numero}`}
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </DataTable>
    </ListPageShell>
  );
};

export default PedidosVenda;
