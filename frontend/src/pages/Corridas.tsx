import { useNavigate } from 'react-router-dom';
import { Pencil, Trash2 } from 'lucide-react';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { DataTable } from '@/components/nexus/DataTable';
import { corridasService } from '@/services/api/corridas';
import type { Corrida } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { formatDateBr } from '@/lib/dateBr';
import { CelulaPrincipal, KpiLista, numeroResumoLista, useResumoLista } from '@/components/list/resumoLista';

/** Lista de corridas/lotes no padrão oficial (Lote 1), sem janela sobreposta. */
const Corridas = () => {
  const navigate = useNavigate();
  const resumo = useResumoLista('corridas/');
  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, loading, error, reload,
  } = usePaginatedList<Corrida>({ fetchPage: corridasService.listPaginated });

  return (
    <ListPageShell
      title="Corridas / Lotes Técnicos"
      description="Controle de corridas, lotes técnicos, materiais e rastreabilidade para qualidade."
      onAdd={() => navigate('/corridas/nova')}
      addLabel="Nova corrida"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar por corrida, produto, fornecedor ou NF…"
      summary={(
        <>
          <KpiLista rotulo="Corridas / lotes" valor={numeroResumoLista(resumo, 'total')} detalhe={`${numeroResumoLista(resumo, 'recebidas_mes')} recebida(s) no mês`} />
          <KpiLista rotulo="Sem rastreabilidade" valor={numeroResumoLista(resumo, 'sem_rastreabilidade')} detalhe="lotes SEM-RAST, sem certificado de origem" alerta={Number(resumo?.sem_rastreabilidade || 0) > 0} />
          <KpiLista rotulo="Recebidas no mês" valor={numeroResumoLista(resumo, 'recebidas_mes')} detalhe="entradas recentes" />
        </>
      )}
      loading={loading}
      error={error}
      onRetry={() => void reload()}
      empty={!loading && !error && items.length === 0}
      emptyTitle="Nenhuma corrida encontrada"
      emptyMessage="Nenhuma corrida ou lote técnico encontrado."
      emptyActionLabel="Nova corrida"
      onEmptyAction={() => navigate('/corridas/nova')}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
    >
      <DataTable mobileMode="cards">
        <thead>
          <tr>
            <th>Corrida</th>
            <th>Produto</th>
            <th>Fornecedor</th>
            <th>Recebimento</th>
            <th className="w-24">Ações</th>
          </tr>
        </thead>
        <tbody>
          {items.map((corrida) => (
            <tr key={corrida.id}>
              <td><CelulaPrincipal principal={corrida.numero} /></td>
              <td><CelulaPrincipal principal={corrida.produto_nome || '—'} /></td>
              <td><CelulaPrincipal principal={corrida.fornecedor_nome || '—'} /></td>
              <td className="whitespace-nowrap"><CelulaPrincipal principal={formatDateBr(corrida.data_recebimento)} secundario={corrida.nf_entrada ? `NF ${corrida.nf_entrada}` : null} /></td>
              <td>
                <div className="flex gap-1">
                  <button
                    type="button"
                    aria-label={`Editar corrida ${corrida.numero}`}
                    title="Editar corrida"
                    onClick={() => navigate(`/corridas/${corrida.id}/editar`)}
                    className="erp-btn-ghost erp-btn-sm"
                  >
                    <Pencil className="h-4 w-4" aria-hidden />
                  </button>
                  <button
                    type="button"
                    aria-label={`Excluir corrida ${corrida.numero}`}
                    title="Excluir corrida"
                    onClick={() => navigate(`/corridas/${corrida.id}/excluir`)}
                    className="erp-btn-ghost erp-btn-sm text-destructive"
                  >
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </DataTable>
    </ListPageShell>
  );
};

export default Corridas;
