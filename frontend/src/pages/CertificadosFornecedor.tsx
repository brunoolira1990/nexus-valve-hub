import { useCallback, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AxiosError } from 'axios';
import { Pencil } from 'lucide-react';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { certificadosFornecedorService } from '@/services/api/certificadosFornecedor';
import type { CertificadoFornecedorEntrada } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { DataTable } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import type { ListQueryParams } from '@/lib/apiList';

/**
 * Lista de Certificados de Fornecedor (Lote 3: ListPageShell, sem modal).
 * O formulário antigo embutido nesta página era código morto (nunca
 * renderizado; criar/editar já são páginas dedicadas do workspace) e foi
 * removido junto com o confirmação nativa de cancelamento que ele carregava.
 * Permissões são do backend; «Novo» some apenas se o GET retornar 403.
 */
const CertificadosFornecedor = () => {
  const navigate = useNavigate();
  const [listForbidden, setListForbidden] = useState(false);
  const fetchCertificadosPage = useCallback(async (params: ListQueryParams) => {
    try {
      const result = await certificadosFornecedorService.listPaginated(params);
      setListForbidden(false);
      return result;
    } catch (e) {
      if ((e as AxiosError).response?.status === 403) setListForbidden(true);
      throw e;
    }
  }, []);
  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, loading: listLoading, error: listError, reload: reloadList,
  } = usePaginatedList<CertificadoFornecedorEntrada>({ fetchPage: fetchCertificadosPage });

  const openNew = () => navigate('/certificados-fornecedor/novo');
  const openEdit = (row: CertificadoFornecedorEntrada) => navigate(`/certificados-fornecedor/${row.id}`);

  return (
    <ListPageShell
      title="Certificados de Fornecedor"
      description="Controle de certificados recebidos de fornecedores e vínculos com produtos, lotes e entradas."
      onAdd={listForbidden ? undefined : openNew}
      addLabel="Novo certificado"
      searchValue={search}
      onSearch={setSearch}
      loading={listLoading}
      error={listError ? 'Não foi possível carregar os certificados de fornecedor.' : null}
      onRetry={() => void reloadList()}
      empty={!listLoading && items.length === 0}
      emptyTitle="Nenhum certificado de fornecedor encontrado."
      emptyActionLabel={listForbidden ? undefined : 'Novo certificado'}
      onEmptyAction={listForbidden ? undefined : openNew}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
    >
      <DataTable className="text-sm" mobileMode="cards">
        <thead>
          <tr>
            <th>Fornecedor</th>
            <th className="whitespace-nowrap">NF entrada</th>
            <th className="whitespace-nowrap">Data</th>
            <th>Certificado</th>
            <th className="whitespace-nowrap text-right">Itens</th>
            <th className="whitespace-nowrap">Status</th>
            <th className="w-20 text-right whitespace-nowrap">Ações</th>
          </tr>
        </thead>
        <tbody>
          {items.map((c) => (
            <tr key={c.id}>
              <td>{c.fornecedor_nome_snapshot || '—'}</td>
              <td>{c.numero_nf_entrada || '—'}</td>
              <td>{c.data_nf_entrada || '—'}</td>
              <td className="font-mono text-xs">{c.numero_certificado_fornecedor || '—'}</td>
              <td className="text-right tabular-nums">{c.quantidade_itens ?? c.itens.length}</td>
              <td><StatusBadge status={c.status || 'pendente'} /></td>
              <td className="text-right">
                <button
                  type="button"
                  className="erp-btn-ghost erp-btn-sm"
                  onClick={() => openEdit(c)}
                  aria-label={`Abrir certificado de fornecedor ${c.numero_certificado_fornecedor || c.id}`}
                  title="Abrir cadastro do certificado de fornecedor"
                >
                  <Pencil className="h-4 w-4" />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </DataTable>
    </ListPageShell>
  );
};

export default CertificadosFornecedor;
