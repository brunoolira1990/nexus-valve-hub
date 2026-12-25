import { useCallback } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Pencil, Trash2, FileDown, Download } from 'lucide-react';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { pedidosCompraService } from '@/services/api/comercial';
import type { PedidoCompra } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { EmptyState } from '@/components/list/ListStates';
import { DataTable } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { toast } from 'sonner';
import { formatMoneyBRL } from '@/lib/numberFields';
import { formatDateBr } from '@/lib/dateBr';
import {
  CelulaPrincipal,
  KpiLista,
  dinheiroResumoLista,
  numeroResumoLista,
  useResumoLista,
} from '@/components/list/resumoLista';

function numSeguro(v: unknown): number {
  const x = Number(v);
  return Number.isFinite(x) ? x : 0;
}

const PedidosCompra = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const fornecedorIdUrl = searchParams.get('fornecedor_id') || '';
  const resumo = useResumoLista('pedidos-compra/');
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
    loading: loadingList,
    error: loadError,
    reload: reloadList,
  } = usePaginatedList<PedidoCompra>({
    fetchPage: pedidosCompraService.listPaginated,
    initialFilters: fornecedorIdUrl ? { fornecedor_id: fornecedorIdUrl } : {},
  });

  const handleNovo = useCallback(() => {
    navigate('/pedidos-compra/novo');
  }, [navigate]);

  const handleEditar = useCallback((pedidoId: number | string) => {
    const pid = Number(pedidoId);
    if (!Number.isFinite(pid) || pid <= 0) {
      toast.error('Pedido sem identificador válido. Recarregue a lista ou entre em contato com o suporte.');
      return;
    }
    navigate(`/pedidos-compra/${pid}`);
  }, [navigate]);

  const handleDelete = useCallback(
    (id: number) => {
      const nid = Number(id);
      if (!Number.isFinite(nid) || nid <= 0) {
        toast.error('Pedido inválido para exclusão. Recarregue a lista.');
        return;
      }
      navigate(`/pedidos-compra/${nid}/excluir`);
    },
    [navigate],
  );

  const handleVisualizarPdf = useCallback(async (pedido: PedidoCompra) => {
    const rawId = pedido?.id;
    const id = Number(rawId);
    if (!Number.isFinite(id) || id <= 0) {
      console.error('[PedidosCompra] Visualizar PDF: id ausente ou inválido na linha da tabela', pedido);
      toast.error(
        'Não foi possível identificar o pedido para gerar o PDF (id inválido). Recarregue a lista ou contate o suporte.',
      );
      return;
    }
    const previewTab = window.open('about:blank', '_blank');
    if (!previewTab) {
      toast.error(
        'Não foi possível abrir uma nova aba (pop-up bloqueado). Permita pop-ups para este site e tente novamente.',
      );
      return;
    }
    try {
      await pedidosCompraService.visualizarPdf(id, pedido.numero || String(id), previewTab);
    } catch (e) {
      previewTab.close();
      toast.error(e instanceof Error ? e.message : 'Não foi possível gerar o PDF do pedido de compra.');
    }
  }, []);

  const handleBaixarPdf = useCallback(async (pedido: PedidoCompra) => {
    const rawId = pedido?.id;
    const id = Number(rawId);
    if (!Number.isFinite(id) || id <= 0) {
      toast.error(
        'Não foi possível identificar o pedido para baixar o PDF (id inválido). Recarregue a lista ou contate o suporte.',
      );
      return;
    }
    try {
      await pedidosCompraService.baixarPdf(id, pedido.numero || String(id));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Não foi possível baixar o PDF do pedido de compra.');
    }
  }, []);

  return (
    <div>
      <ListPageShell
        title="Pedidos de Compra"
        description="Controle de compras, fornecedores e acompanhamento de recebimento."
        onAdd={handleNovo}
        addLabel="Novo Pedido"
        searchValue={search}
        onSearch={setSearch}
        searchPlaceholder="Buscar por número ou fornecedor…"
        loading={loadingList}
        error={loadError ? 'Não foi possível carregar os pedidos de compra.' : null}
        onRetry={() => void reloadList()}
        pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
        summary={(
          <>
            <KpiLista rotulo="Aguardando recebimento" valor={numeroResumoLista(resumo, 'aguardando_recebimento')} detalhe={`${dinheiroResumoLista(resumo, 'valor_aguardando')} em pedidos abertos`} />
            <KpiLista rotulo="Entrega atrasada" valor={numeroResumoLista(resumo, 'atrasados')} detalhe={`${numeroResumoLista(resumo, 'parcialmente_recebidos')} parcialmente recebido(s)`} alerta={Number(resumo?.atrasados || 0) > 0} />
            <KpiLista rotulo="Recebidos" valor={numeroResumoLista(resumo, 'recebidos')} detalhe={`${numeroResumoLista(resumo, 'total')} pedidos no total`} />
          </>
        )}
      >
        <DataTable mobileMode="cards">
          <thead>
            <tr>
              <th>Pedido</th>
              <th>Fornecedor</th>
              <th>Status</th>
              <th className="text-right">Valor total</th>
              <th className="w-36 text-right">Ações</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={6}>
                  <EmptyState
                    message="Nenhum pedido de compra encontrado."
                    actionLabel="Novo pedido"
                    onAction={handleNovo}
                  />
                </td>
              </tr>
            ) : (
            items.map((pedido) => (
              <tr key={pedido.id}>
                <td data-label="Pedido"><CelulaPrincipal principal={pedido.numero ?? '—'} secundario={formatDateBr(pedido.data)} /></td>
                <td data-label="Fornecedor"><CelulaPrincipal principal={pedido.fornecedor_nome ?? '—'} /></td>
                <td data-label="Status">
                  <StatusBadge status={pedido.status ?? ''} />
                </td>
                <td data-label="Valor total" className="whitespace-nowrap text-right font-semibold tabular-nums">{formatMoneyBRL(numSeguro(pedido.valor_total))}</td>
                <td data-label="Ações" className="text-right">
                  <div className="flex flex-nowrap justify-end gap-1">
                    <button type="button" className="erp-btn-ghost erp-btn-sm" aria-label="Editar pedido" title="Editar" onClick={() => void handleEditar(pedido.id)}>
                      <Pencil className="h-4 w-4" />
                    </button>
                    <button type="button" className="erp-btn-ghost erp-btn-sm" aria-label="Visualizar PDF do pedido" title="Visualizar PDF" onClick={() => void handleVisualizarPdf(pedido)}>
                      <FileDown className="h-4 w-4" />
                    </button>
                    <button type="button" className="erp-btn-ghost erp-btn-sm" aria-label="Baixar PDF do pedido" title="Baixar PDF" onClick={() => void handleBaixarPdf(pedido)}>
                      <Download className="h-4 w-4" />
                    </button>
                    <button type="button" className="erp-btn-ghost erp-btn-sm text-destructive" aria-label="Excluir pedido" title="Excluir" onClick={() => handleDelete(pedido.id)}>
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </td>
              </tr>
            ))
            )}
          </tbody>
        </DataTable>
      </ListPageShell>
    </div>
  );
};

export default PedidosCompra;
