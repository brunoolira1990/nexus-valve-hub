import { useNavigate } from 'react-router-dom';
import { Pencil, Trash2 } from 'lucide-react';
import { transportadorasService } from '@/services/api/transportadoras';
import type { Transportadora } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { DataTable } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { NexusButton } from '@/components/nexus';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { formatCnpj, formatTelefone } from '@/components/masks';

/** Lista no padrão oficial; excluir é página dedicada de confirmação. */
const TransportadoraList = () => {
  const navigate = useNavigate();
  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, loading, error, reload,
  } = usePaginatedList<Transportadora>({ fetchPage: transportadorasService.listPaginated });

  const placaExibicao = (t: Transportadora) =>
    [t.placa_padrao, t.uf_placa].filter(Boolean).join('/') || '—';

  return (
    <ListPageShell
      title="Transportadoras"
      description="Cadastro de transportadoras utilizadas em NF-e, expedição e logística."
      onAdd={() => navigate('/transportadoras/novo')}
      addLabel="Nova transportadora"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar transportadora…"
      loading={loading}
      error={error}
      empty={items.length === 0}
      emptyTitle="Nenhuma transportadora encontrada."
      emptyMessage="Ajuste a busca ou cadastre a primeira transportadora."
      emptyActionLabel="Nova transportadora"
      onEmptyAction={() => navigate('/transportadoras/novo')}
      onRetry={() => void reload()}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
    >
      <DataTable mobileMode="cards">
        <thead>
          <tr>
            <th>Razão Social</th>
            <th>CNPJ</th>
            <th>Cidade/UF</th>
            <th>Placa</th>
            <th>Telefone</th>
            <th>Status</th>
            <th className="w-24">Ações</th>
          </tr>
        </thead>
        <tbody>
          {items.map((transportadora) => (
            <tr
              key={transportadora.id}
              className="cursor-pointer"
              title="Abrir transportadora"
              onClick={() => navigate(`/transportadoras/${transportadora.id}/edit`)}
            >
              <td className="font-medium">{transportadora.razao_social}</td>
              <td className="tabular-nums">{formatCnpj(transportadora.cnpj) || '—'}</td>
              <td>{[transportadora.cidade, transportadora.uf].filter(Boolean).join('/') || '—'}</td>
              <td>{placaExibicao(transportadora)}</td>
              <td className="tabular-nums">{formatTelefone(transportadora.telefone) || '—'}</td>
              <td>
                <StatusBadge status={transportadora.ativo ? 'Ativo' : 'Inativo'} />
              </td>
              <td>
                <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
                  <NexusButton
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="h-9 w-9"
                    aria-label={`Editar ${transportadora.razao_social}`}
                    title="Editar transportadora"
                    onClick={() => navigate(`/transportadoras/${transportadora.id}/edit`)}
                  >
                    <Pencil className="h-4 w-4" aria-hidden />
                  </NexusButton>
                  <NexusButton
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="h-9 w-9 text-destructive hover:bg-destructive/10 hover:text-destructive"
                    aria-label={`Excluir ${transportadora.razao_social}`}
                    title="Excluir transportadora"
                    onClick={() => navigate(`/transportadoras/${transportadora.id}/excluir`)}
                  >
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </NexusButton>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </DataTable>
    </ListPageShell>
  );
};

export default TransportadoraList;
