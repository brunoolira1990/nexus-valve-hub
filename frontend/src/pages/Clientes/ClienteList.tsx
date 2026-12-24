import { useNavigate } from 'react-router-dom';
import { Pencil, Trash2 } from 'lucide-react';
import { clientesService } from '@/services/api/clientes';
import type { Cliente } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { formatCnpj, formatTelefone } from '@/components/masks';
import { DataTable } from '@/components/nexus/DataTable';
import { NexusButton } from '@/components/nexus';
import { ListPageShell } from '@/components/pattern/ListPageShell';

/** Lista de referência do padrão: ListPageShell + ações com nome acessível. */
const ClienteList = () => {
  const navigate = useNavigate();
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
    loading,
    error,
    reload,
  } = usePaginatedList<Cliente>({ fetchPage: clientesService.listPaginated });

  return (
    <ListPageShell
      title="Clientes"
      description="Cadastro de clientes e dados comerciais."
      onAdd={() => navigate('/clientes/novo')}
      addLabel="Novo cliente"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar cliente…"
      loading={loading}
      error={error}
      empty={items.length === 0}
      emptyTitle="Nenhum cliente encontrado"
      emptyMessage="Ajuste a busca ou cadastre o primeiro cliente."
      emptyActionLabel="Novo cliente"
      onEmptyAction={() => navigate('/clientes/novo')}
      onRetry={() => void reload()}
      pagination={{
        page,
        pageSize,
        count,
        totalPages,
        onPageChange: setPage,
        onPageSizeChange: setPageSize,
      }}
    >
      <DataTable>
        <thead>
          <tr>
            <th>Razão Social</th>
            <th>CNPJ</th>
            <th>Telefone</th>
            <th>Contato</th>
            <th className="w-24">Ações</th>
          </tr>
        </thead>
        <tbody>
          {items.map((cliente) => (
            <tr
              key={cliente.id}
              className="cursor-pointer"
              title="Abrir cliente"
              onClick={() => navigate(`/clientes/${cliente.id}/edit`)}
            >
              <td className="text-[14.5px] font-semibold text-nexus-petrol">{cliente.razao_social}</td>
              <td className="tabular-nums">{formatCnpj(cliente.cnpj) || '—'}</td>
              <td className="tabular-nums">{formatTelefone(cliente.telefone) || '—'}</td>
              <td>{cliente.contato_responsavel || '—'}</td>
              <td>
                <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
                  <NexusButton
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="h-9 w-9"
                    aria-label={`Editar ${cliente.razao_social}`}
                    title="Editar cliente"
                    onClick={() => navigate(`/clientes/${cliente.id}/edit`)}
                  >
                    <Pencil className="h-4 w-4" aria-hidden />
                  </NexusButton>
                  <NexusButton
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="h-9 w-9 text-destructive hover:bg-destructive/10 hover:text-destructive"
                    aria-label={`Excluir ${cliente.razao_social}`}
                    title="Excluir cliente"
                    onClick={() => navigate(`/clientes/${cliente.id}/excluir`)}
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

export default ClienteList;
