import { useNavigate } from 'react-router-dom';
import { Pencil, Trash2 } from 'lucide-react';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { DataTable } from '@/components/nexus/DataTable';
import { corridasService } from '@/services/api/corridas';
import type { Corrida } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';

/** Lista de corridas/lotes no padrão oficial (Lote 1), sem janela sobreposta. */
const Corridas = () => {
  const navigate = useNavigate();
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
            <th>Número</th>
            <th>Produto</th>
            <th>Fornecedor</th>
            <th>Data receb.</th>
            <th>NF entrada</th>
            <th className="w-24">Ações</th>
          </tr>
        </thead>
        <tbody>
          {items.map((corrida) => (
            <tr key={corrida.id}>
              <td className="font-mono font-medium">{corrida.numero}</td>
              <td>{corrida.produto_nome}</td>
              <td>{corrida.fornecedor_nome}</td>
              <td>{corrida.data_recebimento}</td>
              <td>{corrida.nf_entrada}</td>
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
