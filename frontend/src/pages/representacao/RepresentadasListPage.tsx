import { useNavigate } from 'react-router-dom';
import { Pencil, Trash2 } from 'lucide-react';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { DataTable } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { representadasService } from '@/services/api/representacao';
import type { EmpresaRepresentada } from '@/types/representacao';

const RepresentadasListPage = () => {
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
  } = usePaginatedList<EmpresaRepresentada>({
    fetchPage: representadasService.listPaginated,
  });

  return (
    <ListPageShell
      title="Empresas Representadas"
      description="Cadastro de empresas representadas, filiais autorizadas e contatos para representação comercial."
      onAdd={() => navigate('/representacao/representadas/nova')}
      addLabel="Nova representada"
      searchValue={search}
      onSearch={setSearch}
      loading={loading}
      error={error ? 'Não foi possível carregar as empresas representadas.' : null}
      onRetry={() => void reload()}
      empty={!loading && items.length === 0}
      emptyTitle="Nenhuma empresa representada cadastrada."
      emptyActionLabel="Nova representada"
      onEmptyAction={() => navigate('/representacao/representadas/nova')}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
    >
          <DataTable>
            <thead>
              <tr>
                <th>Razão Social</th>
                <th>CNPJ</th>
                <th>Cidade/UF</th>
                <th>Filiais</th>
                <th>Contratos</th>
                <th>Status</th>
                <th className="w-24">Ações</th>
              </tr>
            </thead>
            <tbody>
              {items.map((rep) => (
                  <tr key={rep.id}>
                    <td>
                      <div className="font-medium">{rep.razao_social}</div>
                      {rep.nome_fantasia ? (
                        <div className="text-xs text-muted-foreground">{rep.nome_fantasia}</div>
                      ) : null}
                    </td>
                    <td className="font-mono text-xs">{rep.cnpj}</td>
                    <td>{rep.cidade && rep.uf ? `${rep.cidade}/${rep.uf}` : rep.cidade || rep.uf || '—'}</td>
                    <td>{rep.total_filiais_autorizadas ?? 0}</td>
                    <td>{rep.total_contratos ?? 0}</td>
                    <td>
                      <StatusBadge status={rep.ativo ? 'Ativo' : 'Inativo'} />
                    </td>
                    <td>
                      <div className="flex gap-1">
                        <button
                          type="button"
                          onClick={() => navigate(`/representacao/representadas/${rep.id}`)}
                          className="erp-btn-ghost erp-btn-sm"
                          title="Editar"
                          aria-label={`Editar ${rep.razao_social}`}
                        >
                          <Pencil className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => navigate(`/representacao/representadas/${rep.id}/excluir`, { state: { voltar: '/representacao/representadas' } })}
                          className="erp-btn-ghost erp-btn-sm text-destructive"
                          title="Excluir"
                          aria-label={`Excluir ${rep.razao_social}`}
                        >
                          <Trash2 className="h-4 w-4" />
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

export default RepresentadasListPage;
