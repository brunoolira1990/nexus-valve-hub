import { ConfirmacaoRegistroPage } from '@/pages/confirmacao/ConfirmacaoRegistroPage';
import { pedidosCompraService } from '@/services/api/comercial';
import { formatMoneyBRL } from '@/lib/numberFields';

/** Confirmação dedicada de exclusão de pedido de compra (Lote 1). */
export default function PedidoCompraExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir pedido de compra"
      confirmLabel="Excluir pedido de compra"
      backPath="/pedidos-compra"
      successMessage="Pedido de compra excluído."
      loadErrorFallback="Não foi possível carregar o pedido de compra."
      confirmErrorFallback="Não foi possível excluir o pedido de compra."
      consequences={[
        'O pedido de compra sai da lista de compras.',
        'Se houver recebimentos ou vínculos que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const pedido = await pedidosCompraService.getById(id);
        return {
          titulo: `Pedido de compra ${pedido.numero || `#${pedido.id}`}`,
          descricao: (
            <dl className="grid gap-1 sm:grid-cols-3">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Fornecedor</dt>
                <dd>{pedido.fornecedor_nome || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Status</dt>
                <dd>{pedido.status || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Valor total</dt>
                <dd className="tabular-nums">{formatMoneyBRL(pedido.valor_total)}</dd>
              </div>
            </dl>
          ),
        };
      }}
      onConfirm={(id) => pedidosCompraService.delete(id)}
    />
  );
}
