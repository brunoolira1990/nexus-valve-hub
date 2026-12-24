import { useNavigate } from 'react-router-dom';
import { Pencil, Trash2 } from 'lucide-react';
import { empresasService } from '@/services/api/empresas';
import type { Empresa } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { DataTable } from '@/components/nexus/DataTable';
import { NexusButton } from '@/components/nexus';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { formatCnpj } from '@/lib/masks';

/** Lista de empresas no padrão oficial; criar/editar/excluir são páginas dedicadas. */
const Empresas = () => {
  const navigate = useNavigate();
  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, loading, error, reload,
  } = usePaginatedList<Empresa>({ fetchPage: empresasService.listPaginated });

  return (
    <ListPageShell
      title="Empresas"
      description="Cadastro de empresas, certificados digitais e numeração de NF-e."
      onAdd={() => navigate('/empresas/nova')}
      addLabel="Nova empresa"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar empresa…"
      loading={loading}
      error={error}
      empty={items.length === 0}
      emptyTitle="Nenhuma empresa encontrada."
      emptyMessage="Ajuste a busca ou cadastre a primeira empresa."
      emptyActionLabel="Nova empresa"
      onEmptyAction={() => navigate('/empresas/nova')}
      onRetry={() => void reload()}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
    >
      <DataTable mobileMode="cards">
        <thead>
          <tr>
            <th>Razão Social</th>
            <th>CNPJ</th>
            <th>Telefone</th>
            <th>Cidade/UF</th>
            <th className="w-24">Ações</th>
          </tr>
        </thead>
        <tbody>
          {items.map((empresa) => (
            <tr
              key={empresa.id}
              className="cursor-pointer"
              title="Abrir empresa"
              onClick={() => navigate(`/empresas/${empresa.id}/editar`)}
            >
              <td className="font-medium">{empresa.razao_social}</td>
              <td className="tabular-nums">{formatCnpj(empresa.cnpj ?? '') || '—'}</td>
              <td>{empresa.telefone || '—'}</td>
              <td>{[empresa.cidade, empresa.uf].filter(Boolean).join('/') || '—'}</td>
              <td>
                <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
                  <NexusButton
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="h-9 w-9"
                    aria-label={`Editar ${empresa.razao_social}`}
                    title="Editar empresa"
                    onClick={() => navigate(`/empresas/${empresa.id}/editar`)}
                  >
                    <Pencil className="h-4 w-4" aria-hidden />
                  </NexusButton>
                  <NexusButton
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="h-9 w-9 text-destructive hover:bg-destructive/10 hover:text-destructive"
                    aria-label={`Excluir ${empresa.razao_social}`}
                    title="Excluir empresa"
                    onClick={() => navigate(`/empresas/${empresa.id}/excluir`)}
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

export default Empresas;
