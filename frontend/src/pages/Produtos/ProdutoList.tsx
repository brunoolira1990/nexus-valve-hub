import { useCallback, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Layers, Pencil, Plus, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { PageHeader } from '@/components/PageHeader';
import { produtosService } from '@/services/api/produtos';
import { apiErrorMessage } from '@/services/api/config';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { PaginationControls } from '@/components/list/PaginationControls';
import { ErrorState, LoadingState } from '@/components/list/ListStates';
import type { Produto } from '@/types';
import { formatProdutoMaterial } from '@/lib/produtoMaterial';
import { ROTULO_MODO_CODIGO } from '@/lib/produtoRotulos';
import { formatMoneyBRL } from '@/lib/numberFields';

const Produtos = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const semNcmUrl = searchParams.get('sem_ncm') || '';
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
    setFilter,
    loading: listLoading,
    error: listError,
    reload: reloadProdutos,
  } = usePaginatedList<Produto>({
    fetchPage: produtosService.listPaginated,
    enabled: true,
    initialFilters: semNcmUrl ? { sem_ncm: semNcmUrl } : {},
  });

  useEffect(() => {
    setFilter('sem_ncm', semNcmUrl);
  }, [semNcmUrl, setFilter]);

  const fetchProdutos = useCallback(
    async (searchOverride?: string) => {
      if (searchOverride !== undefined) setSearch(searchOverride);
      await reloadProdutos();
    },
    [reloadProdutos, setSearch],
  );

  const handleDelete = async (id: number) => {
    if (!confirm('Excluir este produto?')) return;
    try {
      await produtosService.delete(id);
      toast.success('Produto excluído com sucesso.');
      await fetchProdutos();
    } catch (e) {
      toast.error(apiErrorMessage(e, { fallback: 'Não foi possível excluir o produto.' }));
    }
  };

  const filtrosProdutosAtivos = !!search.trim() || !!semNcmUrl;
  const limparFiltrosProdutos = () => {
    setSearch('');
    if (semNcmUrl) {
      const next = new URLSearchParams(searchParams);
      next.delete('sem_ncm');
      setSearchParams(next, { replace: true });
    }
    setFilter('sem_ncm', '');
    void fetchProdutos('');
  };

  return (
    <div>
      <PageHeader
        title="Produtos"
        description="Cadastro de produtos e informações fiscais."
        onAdd={() => navigate('/produtos/novo')}
        addLabel="Novo Produto"
        searchValue={search}
        onSearch={setSearch}
      />

      <div className="mb-3 flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => navigate('/familias/nova')}
          className="erp-btn-outline text-sm w-full sm:w-auto inline-flex items-center justify-center gap-1.5"
        >
          <Plus className="h-4 w-4" />
          Nova família / figura
        </button>
        <button
          type="button"
          onClick={() => navigate('/familias')}
          className="erp-btn-outline text-sm w-full sm:w-auto inline-flex items-center justify-center gap-1.5"
        >
          <Layers className="h-4 w-4" />
          Famílias / Figuras
        </button>
        <p className="text-xs text-muted-foreground">
          Família/Figura define a base técnica, regra de código e padrões herdados. Para cadastrar
          medida, rosca ou variação, use <span className="font-medium">Novo Produto</span>.
        </p>
      </div>

      {filtrosProdutosAtivos ? (
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
          <span>
            {semNcmUrl
              ? 'Filtrando produtos sem NCM efetivo.'
              : 'Há filtros ativos na lista de produtos. Limpe os filtros para ver todos os produtos.'}
          </span>
          <button type="button" className="erp-btn-outline erp-btn-sm shrink-0" onClick={limparFiltrosProdutos}>
            Limpar filtros
          </button>
        </div>
      ) : null}

      <div className="erp-card overflow-x-auto">
        {listError ? <ErrorState onRetry={() => void reloadProdutos()} /> : null}
        {listLoading ? <LoadingState /> : null}
        {!listLoading && !listError ? (
          <table className="erp-table" data-mobile-table-mode="cards">
            <thead>
              <tr>
                <th>Código</th>
                <th>Descrição</th>
                <th>Modo</th>
                <th>Material</th>
                <th>NCM</th>
                <th>Preço Venda</th>
                <th className="w-24">Ações</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={7} className="text-sm text-muted-foreground py-6 px-3">
                    {filtrosProdutosAtivos ? (
                      <div className="space-y-2">
                        <p>Nenhum produto encontrado com o filtro atual.</p>
                        <p>Há filtros ativos. Limpe os filtros para ver todos os produtos.</p>
                        <button type="button" className="erp-btn-outline erp-btn-sm" onClick={limparFiltrosProdutos}>
                          Limpar filtros
                        </button>
                      </div>
                    ) : (
                      'Nenhum produto cadastrado.'
                    )}
                  </td>
                </tr>
              ) : (
                items.map((e) => (
                  <tr key={e.id}>
                    <td className="font-mono text-xs">{e.codigo_completo}</td>
                    <td className="font-medium">{e.descricao}</td>
                    <td className="text-xs text-muted-foreground">
                      {ROTULO_MODO_CODIGO[e.modo_codigo || 'LEGADO']}
                    </td>
                    <td>{formatProdutoMaterial(e)}</td>
                    <td>{e.ncm_efetivo?.codigo || e.ncm || '—'}</td>
                    <td>{formatMoneyBRL(e.preco_venda)}</td>
                    <td>
                      <div className="flex gap-1">
                        <button
                          type="button"
                          onClick={() => navigate(`/produtos/${e.id}/editar`)}
                          className="erp-btn-ghost erp-btn-sm"
                          title="Editar produto"
                        >
                          <Pencil className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDelete(e.id)}
                          className="erp-btn-ghost erp-btn-sm text-destructive"
                          title="Excluir produto"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        ) : null}
        {!listLoading && !listError && count > 0 ? (
          <PaginationControls
            page={page}
            pageSize={pageSize}
            count={count}
            totalPages={totalPages}
            onPageChange={setPage}
            onPageSizeChange={setPageSize}
          />
        ) : null}
      </div>
    </div>
  );
};

export default Produtos;
