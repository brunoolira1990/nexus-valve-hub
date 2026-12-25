import { useCallback } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Download, ExternalLink, FileDown, Pencil, ShoppingCart, Trash2 } from 'lucide-react';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { propostasService } from '@/services/api/comercial';
import type { Proposta } from '@/types';
import {
  STATUS_PROPOSTA_PARCIALMENTE_CONVERTIDA,
  STATUS_PROPOSTA_REABERTA,
} from '@/lib/comercialFormDefaults';
import {
  propostaPodeGerarPedido,
  propostaRequerRecuperacao,
  propostaTemPedidoGerado,
  statusPropostaUi,
} from '@/lib/propostaStatus';
import { formatDateBr } from '@/lib/dateBr';
import { formatMoneyBr } from '@/lib/numberFormat';
import { apiErrorMessage } from '@/services/api/config';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { FilterBar } from '@/components/list/FilterBar';
import { DataTable } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { toast } from 'sonner';
import {
  CelulaPrincipal,
  KpiLista,
  dinheiroResumoLista,
  numeroResumoLista,
  useResumoLista,
} from '@/components/list/resumoLista';

const MSG_SALVE_ANTES_PDF =
  'Salve a proposta antes de gerar ou visualizar o PDF. Se você já salvou, recarregue a lista.';

function validadeVencida(e: Proposta): boolean {
  if (!e.validade) return false;
  const status = String(e.status || '').toUpperCase();
  if (status.includes('CONVERT') || status.includes('REJEIT') || status.includes('CANCEL')) return false;
  return new Date(`${e.validade}T23:59:59`) < new Date();
}

const Propostas = () => {
  const navigate = useNavigate();
  const resumo = useResumoLista('propostas/');
  const [searchParams] = useSearchParams();
  const statusUrl = searchParams.get('status') || '';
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
    reload: reloadList,
  } = usePaginatedList<Proposta>({
    fetchPage: propostasService.listPaginated,
    initialFilters: {
      ...(statusUrl ? { status: statusUrl } : {}),
      ...(clienteIdUrl ? { cliente_id: clienteIdUrl } : {}),
    },
  });
  const abrirPedidoPorId = useCallback((pedidoId: number) => {
    navigate(`/pedidos-venda/${pedidoId}`);
  }, [navigate]);

  const abrirPedidoDaProposta = useCallback(
    (proposta: Pick<Proposta, 'pedido_venda_id' | 'pedido_venda_numero'>) => {
      if (!proposta.pedido_venda_id) return;
      abrirPedidoPorId(proposta.pedido_venda_id);
    },
    [abrirPedidoPorId],
  );

  const openNew = useCallback(() => {
    navigate('/propostas/nova');
  }, [navigate]);

  const openEdit = useCallback((e: Proposta) => {
    navigate(`/propostas/${e.id}`);
  }, [navigate]);

  const handleVisualizarPdf = useCallback(async (proposta: Proposta) => {
    const id = Number(proposta?.id);
    if (!Number.isFinite(id) || id <= 0) {
      toast.error(MSG_SALVE_ANTES_PDF);
      return;
    }
    const previewTab = window.open('about:blank', '_blank');
    if (!previewTab) {
      toast.error('Não foi possível abrir uma nova aba (pop-up bloqueado). Permita pop-ups e tente novamente.');
      return;
    }
    try {
      await propostasService.visualizarPdf(id, proposta.numero || String(id), previewTab);
    } catch (e) {
      previewTab.close();
      toast.error(e instanceof Error ? e.message : apiErrorMessage(e, { fallback: 'Não foi possível visualizar o PDF da proposta.' }));
    }
  }, []);

  const handleBaixarPdf = useCallback(async (proposta: Proposta) => {
    const id = Number(proposta?.id);
    if (!Number.isFinite(id) || id <= 0) {
      toast.error(MSG_SALVE_ANTES_PDF);
      return;
    }
    try {
      await propostasService.baixarPdf(id, proposta.numero || String(id));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : apiErrorMessage(e, { fallback: 'Não foi possível baixar o PDF da proposta.' }));
    }
  }, []);

  return (
    <ListPageShell
      title="Propostas"
      description="Gestão de propostas comerciais e acompanhamento até conversão em pedido."
      onAdd={openNew}
      addLabel="Nova Proposta"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar por número ou cliente…"
      loading={loadingList}
      error={loadError ? 'Não foi possível carregar as propostas.' : null}
      onRetry={() => void reloadList()}
      empty={!loadingList && items.length === 0}
      emptyTitle="Nenhuma proposta encontrada para os filtros atuais."
      emptyActionLabel="Nova proposta"
      onEmptyAction={openNew}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
      summary={(
        <>
          <KpiLista rotulo="Propostas abertas" valor={numeroResumoLista(resumo, 'abertas')} detalhe={`${dinheiroResumoLista(resumo, 'valor_abertas')} em aberto`} />
          <KpiLista rotulo="Validade vencida" valor={numeroResumoLista(resumo, 'vencidas')} detalhe={`${numeroResumoLista(resumo, 'vencendo_7d')} vencem em 7 dias`} alerta={Number(resumo?.vencidas || 0) > 0} />
          <KpiLista rotulo="Convertidas no mês" valor={numeroResumoLista(resumo, 'convertidas_mes')} detalhe={`${numeroResumoLista(resumo, 'total')} propostas no total`} />
        </>
      )}
      filters={(
      <FilterBar
        filters={[
          {
            key: 'status',
            label: 'Status',
            value: filters.status || '',
            options: [
              { value: 'PENDENTE', label: 'Pendente' },
              { value: 'Aprovada', label: 'Aprovada' },
              { value: 'Rejeitada', label: 'Rejeitada' },
              { value: 'CONVERTIDA', label: 'Convertida' },
              { value: STATUS_PROPOSTA_PARCIALMENTE_CONVERTIDA, label: 'Parcialmente convertida' },
              { value: STATUS_PROPOSTA_REABERTA, label: 'Reaberta' },
            ],
          },
        ]}
        onChange={setFilter}
      />
      )}
    >
        <DataTable mobileMode="cards">
          <thead><tr><th>Proposta</th><th>Cliente</th><th>Validade</th><th>Status</th><th className="text-right">Valor total</th><th className="w-36 text-right">Ações</th></tr></thead>
          <tbody>
            {items.map(e => {
              const statusUi = statusPropostaUi(e);
              const temPedido = propostaTemPedidoGerado(e);
              const podeGerar = propostaPodeGerarPedido(e);
              return (
              <tr key={e.id}>
                <td><CelulaPrincipal principal={e.numero || '—'} secundario={formatDateBr(e.data)} /></td>
                <td><CelulaPrincipal principal={e.cliente_nome || e.cliente_avulso_nome || 'Cliente avulso'} secundario={e.vendedor_nome || e.vendedor || null} /></td>
                <td className="whitespace-nowrap">{formatDateBr(e.validade)}{validadeVencida(e) ? <span className="ml-2 rounded-full bg-destructive/10 px-2 py-0.5 text-[11px] font-bold text-destructive">vencida</span> : null}</td>
                <td><StatusBadge status={statusUi.label} /></td>
                <td className="whitespace-nowrap text-right font-semibold tabular-nums">{formatMoneyBr(e.valor_total)}</td>
                <td className="text-right">
                  <div className="flex items-center justify-end gap-1">
                    {temPedido && !podeGerar ? (
                      <button
                        type="button"
                        onClick={() => abrirPedidoDaProposta(e)}
                        className="erp-btn-ghost erp-btn-sm"
                        title="Abrir pedido de venda"
                        aria-label={`Abrir pedido de venda da proposta ${e.numero}`}
                      >
                        <ExternalLink className="h-4 w-4" />
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() =>
                          propostaRequerRecuperacao(e)
                            ? navigate(`/propostas/${e.id}`)
                            : navigate(`/propostas/${e.id}/converter-pedido`, {
                                state: { voltar: '/propostas' },
                              })
                        }
                        className="erp-btn-ghost erp-btn-sm"
                        title={podeGerar ? 'Gerar pedido de venda' : 'Converter em pedido'}
                        aria-label={`${podeGerar ? 'Gerar pedido de venda' : 'Converter em pedido'} da proposta ${e.numero}`}
                      >
                        <ShoppingCart className="h-4 w-4" />
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => openEdit(e)}
                      className="erp-btn-ghost erp-btn-sm"
                      title="Editar"
                      aria-label={`Editar proposta ${e.numero}`}
                    >
                      <Pencil className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleVisualizarPdf(e)}
                      className="erp-btn-ghost erp-btn-sm"
                      title="Visualizar PDF"
                      aria-label={`Visualizar PDF da proposta ${e.numero}`}
                    >
                      <FileDown className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleBaixarPdf(e)}
                      className="erp-btn-ghost erp-btn-sm"
                      title="Baixar PDF"
                      aria-label={`Baixar PDF da proposta ${e.numero}`}
                    >
                      <Download className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        navigate(`/propostas/${e.id}/excluir`, {
                          state: { voltar: '/propostas' },
                        })
                      }
                      className="erp-btn-ghost erp-btn-sm text-destructive"
                      title="Excluir"
                      aria-label={`Excluir proposta ${e.numero}`}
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

export default Propostas;
