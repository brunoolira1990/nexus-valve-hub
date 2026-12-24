import { useNavigate } from 'react-router-dom';
import { Pencil, Trash2 } from 'lucide-react';
import { fornecedoresService } from '@/services/api/fornecedores';
import type { Fornecedor } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { DataTable } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { NexusButton } from '@/components/nexus';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { formatCnpj, formatTelefone } from '@/components/masks';

/** Lista no padrão oficial; excluir é página dedicada de confirmação. */
const FornecedorList = () => {
  const navigate = useNavigate();
  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, loading, error, reload,
  } = usePaginatedList<Fornecedor>({ fetchPage: fornecedoresService.listPaginated });

  return (
    <ListPageShell
      title="Fornecedores"
      description="Cadastro de fornecedores e dados comerciais/fiscais para compras e entradas."
      onAdd={() => navigate('/fornecedores/novo')}
      addLabel="Novo fornecedor"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar fornecedor…"
      loading={loading}
      error={error}
      empty={items.length === 0}
      emptyTitle="Nenhum fornecedor encontrado."
      emptyMessage="Ajuste a busca ou cadastre o primeiro fornecedor."
      emptyActionLabel="Novo fornecedor"
      onEmptyAction={() => navigate('/fornecedores/novo')}
      onRetry={() => void reload()}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
    >
      <DataTable>
        <thead>
          <tr>
            <th>Razão Social</th>
            <th>CNPJ</th>
            <th>Cidade/UF</th>
            <th>Telefone</th>
            <th>E-mail</th>
            <th>Status</th>
            <th className="w-24">Ações</th>
          </tr>
        </thead>
        <tbody>
          {items.map((fornecedor) => (
            <tr
              key={fornecedor.id}
              className="cursor-pointer"
              title="Abrir fornecedor"
              onClick={() => navigate(`/fornecedores/${fornecedor.id}/edit`)}
            >
              <td className="font-medium">{fornecedor.razao_social}</td>
              <td className="tabular-nums">{formatCnpj(fornecedor.cnpj) || '—'}</td>
              <td>{[fornecedor.cidade, fornecedor.uf].filter(Boolean).join('/') || '—'}</td>
              <td className="tabular-nums">{formatTelefone(fornecedor.telefone) || '—'}</td>
              <td>{fornecedor.email || '—'}</td>
              <td>
                <StatusBadge status={fornecedor.ativo ? 'Ativo' : 'Inativo'} />
              </td>
              <td>
                <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
                  <NexusButton
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="h-9 w-9"
                    aria-label={`Editar ${fornecedor.razao_social}`}
                    title="Editar fornecedor"
                    onClick={() => navigate(`/fornecedores/${fornecedor.id}/edit`)}
                  >
                    <Pencil className="h-4 w-4" aria-hidden />
                  </NexusButton>
                  <NexusButton
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="h-9 w-9 text-destructive hover:bg-destructive/10 hover:text-destructive"
                    aria-label={`Excluir ${fornecedor.razao_social}`}
                    title="Excluir fornecedor"
                    onClick={() => navigate(`/fornecedores/${fornecedor.id}/excluir`)}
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

export default FornecedorList;
