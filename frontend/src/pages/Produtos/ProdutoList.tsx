import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Layers, Pencil, Plus, Trash2 } from 'lucide-react';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { DataTable } from '@/components/nexus/DataTable';
import { produtosService } from '@/services/api/produtos';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import type { Produto } from '@/types';
import { formatProdutoMaterial } from '@/lib/produtoMaterial';
import { ROTULO_MODO_CODIGO } from '@/lib/produtoRotulos';
import { formatMoneyBRL } from '@/lib/numberFields';
import { CadastroKpi } from '@/components/cadastros/CadastroResumo';
import { numeroResumoLista, useResumoLista } from '@/components/list/resumoLista';

const Produtos = () => {
  const navigate = useNavigate();
  const resumo = useResumoLista('produtos/');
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

  const [semNcmTotal, setSemNcmTotal] = useState<number | null>(null);
  useEffect(() => {
    let ativo = true;
    produtosService
      .listPaginated({ page: 1, page_size: 1, sem_ncm: 'true' })
      .then((r) => { if (ativo) setSemNcmTotal(r.count); })
      .catch(() => { if (ativo) setSemNcmTotal(null); });
    return () => { ativo = false; };
  }, []);

  const fetchProdutos = useCallback(
    async (searchOverride?: string) => {
      if (searchOverride !== undefined) setSearch(searchOverride);
      await reloadProdutos();
    },
    [reloadProdutos, setSearch],
  );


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
    <ListPageShell
      title="Produtos"
      description="Cadastro de produtos e informações fiscais."
      onAdd={() => navigate('/produtos/novo')}
      addLabel="Novo Produto"
      searchValue={search}
      onSearch={setSearch}
      loading={listLoading}
      error={listError}
      onRetry={() => void reloadProdutos()}
      empty={!listLoading && !listError && items.length === 0}
      emptyTitle={filtrosProdutosAtivos ? 'Nenhum produto encontrado com o filtro atual' : 'Nenhum produto cadastrado'}
      emptyMessage={filtrosProdutosAtivos ? 'Há filtros ativos. Limpe os filtros para ver todos os produtos.' : undefined}
      emptyActionLabel={filtrosProdutosAtivos ? 'Limpar filtros' : 'Novo Produto'}
      onEmptyAction={filtrosProdutosAtivos ? limparFiltrosProdutos : () => navigate('/produtos/novo')}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
      summary={
        <>
          <CadastroKpi rotulo="Produtos" valor={String(count)} detalhe="com os filtros atuais" />
          <CadastroKpi rotulo="Sem NCM efetivo" valor={semNcmTotal === null ? '—' : String(semNcmTotal)} detalhe="trava emissão de NF-e" />
          <CadastroKpi rotulo="Sem preço de venda" valor={numeroResumoLista(resumo, 'sem_preco')} detalhe="preço zerado no cadastro" />
        </>
      }
      filters={
        <>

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
          Famílias de produtos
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

        </>
      }
    >
      <DataTable mobileMode="cards">
            <thead>
              <tr>
                <th>Código</th>
                <th>Descrição</th>
                <th>Modo</th>
                <th>Material</th>
                <th>Unidade / peso</th>
                <th>NCM</th>
                <th className="text-right">Preço venda</th>
                <th className="w-24">Ações</th>
              </tr>
            </thead>
        <tbody>
          {items.map((e) => (
                  <tr
                    key={e.id}
                    className="cursor-pointer"
                    title="Abrir produto"
                    onClick={() => navigate(`/produtos/${e.id}/editar`)}
                  >
                    <td className="whitespace-nowrap font-mono text-xs">{e.codigo_completo}</td>
                    <td className="min-w-[260px] max-w-[420px] font-medium"><div className="truncate font-semibold" title={e.descricao}>{e.descricao}</div></td>
                    <td className="whitespace-nowrap text-xs text-muted-foreground">
                      {ROTULO_MODO_CODIGO[e.modo_codigo || 'LEGADO']}
                    </td>
                    <td className="max-w-[180px] truncate whitespace-nowrap" title={formatProdutoMaterial(e)}>{formatProdutoMaterial(e)}</td>
                    <td className="whitespace-nowrap">
                      <div>{e.unidade_estoque || e.unidade_efetiva || e.unidade || '—'}{e.unidade_venda_padrao && e.unidade_venda_padrao !== (e.unidade_estoque || e.unidade) ? ` → venda ${e.unidade_venda_padrao}` : ''}</div>
                      <div className="text-xs tabular-nums text-muted-foreground">
                        {e.peso_por_metro_kg ? `${e.peso_por_metro_kg} kg/m` : e.peso_por_peca_kg ? `${e.peso_por_peca_kg} kg/pç` : e.peso_por_chapa_kg ? `${e.peso_por_chapa_kg} kg/chapa` : ''}
                      </div>
                    </td>
                    <td className="whitespace-nowrap tabular-nums">{e.ncm_efetivo?.codigo || e.ncm || '—'}</td>
                    <td className="whitespace-nowrap text-right tabular-nums">{Number(e.preco_venda) > 0 ? formatMoneyBRL(e.preco_venda) : <span className="text-muted-foreground">—</span>}</td>
                    <td>
                      <div className="flex gap-1" onClick={(ev) => ev.stopPropagation()}>
                        <button
                          type="button"
                          onClick={() => navigate(`/produtos/${e.id}/editar`)}
                          className="erp-btn-ghost erp-btn-sm"
                          aria-label={`Editar produto ${e.codigo_completo}`}
                          title="Editar produto"
                        >
                          <Pencil className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => navigate(`/produtos/${e.id}/excluir`)}
                          className="erp-btn-ghost erp-btn-sm text-destructive"
                          aria-label={`Excluir produto ${e.codigo_completo}`}
                          title="Excluir produto"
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

export default Produtos;
