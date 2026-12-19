import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Eye, FileText, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { FilterBar } from '@/components/list/FilterBar';
import { DataTable } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import {
  ClienteRepresentacaoSelect,
  RepresentadaSearchSelect,
} from '@/components/representacao/RepresentacaoEntitySelects';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { apiErrorMessage } from '@/services/api/config';
import { pedidosRepresentacaoService } from '@/services/api/representacao';
import type { Cliente } from '@/types';
import type { EmpresaRepresentada, PedidoRepresentacao } from '@/types/representacao';

const STATUS_OPTIONS = [
  { value: 'RASCUNHO', label: 'Rascunho' },
  { value: 'ENVIADO_REPRESENTADA', label: 'Enviado à representada' },
  { value: 'CONFIRMADO', label: 'Confirmado' },
  { value: 'PARCIALMENTE_FATURADO', label: 'Parcialmente faturado' },
  { value: 'FATURADO', label: 'Faturado' },
  { value: 'ENCERRADO', label: 'Encerrado' },
  { value: 'CANCELADO', label: 'Cancelado' },
];

function formatCurrency(val: string | number | undefined): string {
  const num = Number(val ?? 0);
  return num.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

const PedidosRepresentacaoListPage = () => {
  const navigate = useNavigate();
  const [selectedRepresentada, setSelectedRepresentada] = useState<EmpresaRepresentada | null>(null);
  const [selectedCliente, setSelectedCliente] = useState<Cliente | null>(null);

  const {
    items,
    count,
    page,
    pageSize,
    totalPages,
    search,
    setSearch,
    filters,
    setFilter,
    setPage,
    setPageSize,
    loading,
    error,
    reload,
  } = usePaginatedList<PedidoRepresentacao>({
    fetchPage: pedidosRepresentacaoService.listPaginated,
  });

  const handleOpenPdf = async (p: PedidoRepresentacao) => {
    try {
      const blob = await pedidosRepresentacaoService.downloadPdf(p.id);
      const url = URL.createObjectURL(blob);
      window.open(url, '_blank', 'noopener,noreferrer');
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  return (
    <ListPageShell
      title="Pedidos de Representação Comercial"
      description="Pedidos de intermediação comercial enviados às empresas representadas (sem movimentação de estoque próprio)."
      onAdd={() => navigate('/representacao/pedidos/novo')}
      addLabel="Novo pedido de representação"
      searchValue={search}
      onSearch={setSearch}
      loading={loading}
      error={error ? 'Não foi possível carregar os pedidos de representação.' : null}
      onRetry={() => void reload()}
      empty={!loading && items.length === 0}
      emptyTitle="Nenhum pedido de representação encontrado."
      emptyActionLabel="Novo pedido de representação"
      onEmptyAction={() => navigate('/representacao/pedidos/novo')}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
      filters={(
      <div className="mb-4 grid grid-cols-1 gap-3 md:grid-cols-3 items-end">
        <div>
          <span className="text-xs font-medium text-muted-foreground">Filtrar por Empresa Representada</span>
          <RepresentadaSearchSelect
            valueId={selectedRepresentada?.id ?? null}
            selectedRepresentada={selectedRepresentada}
            showShortcutAction={false}
            placeholder="Buscar empresa representada..."
            onSelect={(r) => {
              setSelectedRepresentada(r);
              setFilter('representada', String(r.id));
            }}
            onClear={() => {
              setSelectedRepresentada(null);
              setFilter('representada', '');
            }}
          />
        </div>
        <div>
          <span className="text-xs font-medium text-muted-foreground">Filtrar por Cliente Comprador</span>
          <ClienteRepresentacaoSelect
            valueId={selectedCliente?.id ?? null}
            selectedCliente={selectedCliente}
            showShortcutAction={false}
            placeholder="Buscar cliente comprador..."
            onSelect={(c) => {
              setSelectedCliente(c);
              setFilter('cliente', String(c.id));
            }}
            onClear={() => {
              setSelectedCliente(null);
              setFilter('cliente', '');
            }}
          />
        </div>
        <div>
          <FilterBar
            filters={[
              {
                key: 'status',
                label: 'Status',
                value: filters.status ?? '',
                options: STATUS_OPTIONS,
              },
            ]}
            onChange={(key, value) => {
              setFilter(key, value);
            }}
          />
        </div>
      </div>
      )}
    >
          <DataTable>
            <thead>
              <tr>
                <th>Número</th>
                <th>Emissão</th>
                <th>Representada</th>
                <th>Cliente Comprador</th>
                <th>Ref. Cliente / Repr.</th>
                <th>Valor Estimado</th>
                <th>Status</th>
                <th className="w-28">Ações</th>
              </tr>
            </thead>
            <tbody>
              {items.map((p) => (
                  <tr key={p.id}>
                    <td className="font-mono text-xs font-medium">{p.numero}</td>
                    <td>{p.data_emissao}</td>
                    <td>{p.representada_nome}</td>
                    <td>{p.cliente_nome}</td>
                    <td className="text-xs text-muted-foreground">
                      {[p.numero_pedido_cliente, p.numero_pedido_representada].filter(Boolean).join(' / ') || '—'}
                    </td>
                    <td className="font-medium">{formatCurrency(p.valor_total_estimado)}</td>
                    <td>
                      <StatusBadge status={p.status_label || p.status} />
                    </td>
                    <td>
                      <div className="flex gap-1">
                        <button
                          type="button"
                          onClick={() => navigate(`/representacao/pedidos/${p.id}`)}
                          className="erp-btn-ghost erp-btn-sm"
                          title="Abrir pedido"
                          aria-label={`Abrir pedido ${p.numero}`}
                        >
                          <Eye className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleOpenPdf(p)}
                          className="erp-btn-ghost erp-btn-sm"
                          title="Espelho PDF"
                          aria-label={`Espelho PDF do pedido ${p.numero}`}
                        >
                          <FileText className="h-4 w-4" />
                        </button>
                        {p.status === 'RASCUNHO' ? (
                          <button
                            type="button"
                            onClick={() => navigate(`/representacao/pedidos/${p.id}/excluir`, { state: { voltar: '/representacao/pedidos' } })}
                            className="erp-btn-ghost erp-btn-sm text-destructive"
                            title="Excluir rascunho"
                            aria-label={`Excluir pedido ${p.numero}`}
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
              ))}
            </tbody>
      </DataTable>
    </ListPageShell>
  );
};

export default PedidosRepresentacaoListPage;
