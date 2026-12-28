import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Pencil, Power, Trash2 } from 'lucide-react';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { familiasProdutoService } from '@/services/api/produtos';
import type { FamiliaProduto } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { DEFAULT_PAGE_SIZE, type ListQueryParams, type PaginatedResponse } from '@/lib/apiList';
import { DataTable } from '@/components/nexus/DataTable';
import { Badge } from '@/components/ui/badge';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import {
  OPCOES_CATEGORIA_FAMILIA,
  OPCOES_TIPO_DIMENSIONAL,
  OPCOES_TIPO_REGRA,
  normalizarTipoRegra,
} from '@/lib/familiaRegra';

const TODOS = '__all__';

function resumirRotuloRegra(label: string): string {
  // Remove numeração inicial ("1) ") e exemplo longo após "—" para manter a coluna legível.
  const semNumero = label.replace(/^\d+\)\s*/, '');
  const [principal] = semNumero.split('—');
  return (principal || semNumero).trim();
}

/**
 * O endpoint de famílias devolve a coleção completa (não é paginado),
 * então a paginação e os filtros combinados acontecem no cliente.
 */
async function fetchFamiliasPaginado(
  params: ListQueryParams,
): Promise<PaginatedResponse<FamiliaProduto>> {
  const busca = typeof params.search === 'string' ? params.search.trim() : '';
  const status = typeof params.ativo === 'string' ? params.ativo : '';
  const categoria = typeof params.categoria_produto === 'string' ? params.categoria_produto : '';
  const filtroNcm = typeof params.ncm_status === 'string' ? params.ncm_status : '';

  let rows = await familiasProdutoService.getAll({ search: busca || undefined });
  if (status === 'true') rows = rows.filter((f) => f.ativo);
  if (status === 'false') rows = rows.filter((f) => !f.ativo);
  if (categoria) rows = rows.filter((f) => (f.categoria_produto || 'PRODUTO_TECNICO') === categoria);
  if (filtroNcm === 'com_ncm') {
    rows = rows.filter((f) => Boolean(f.ncm_padrao_info?.codigo || f.ncm_padrao || f.ncm_padrao_id));
  }
  if (filtroNcm === 'sem_ncm') {
    rows = rows.filter((f) => !f.ncm_padrao_info?.codigo && !f.ncm_padrao && !f.ncm_padrao_id);
  }

  const pageSize = Number(params.page_size) || DEFAULT_PAGE_SIZE;
  const page = Number(params.page) || 1;
  const start = (page - 1) * pageSize;
  return {
    count: rows.length,
    page,
    page_size: pageSize,
    total_pages: Math.ceil(rows.length / pageSize),
    next: null,
    previous: null,
    results: rows.slice(start, start + pageSize),
  };
}

const FamiliaList = () => {
  const navigate = useNavigate();
  const [ativoSelect, setAtivoSelect] = useState<string>(TODOS);
  const [categoriaSelect, setCategoriaSelect] = useState<string>(TODOS);
  const [ncmSelect, setNcmSelect] = useState<string>(TODOS);

  const regraMap = useMemo(
    () =>
      OPCOES_TIPO_REGRA.reduce<Record<string, { curto: string; completo: string }>>((acc, r) => {
        acc[r.value] = { curto: resumirRotuloRegra(r.label), completo: r.label };
        return acc;
      }, {}),
    [],
  );

  const dimensionalMap = useMemo(
    () =>
      OPCOES_TIPO_DIMENSIONAL.reduce<Record<string, string>>((acc, t) => {
        acc[t.value] = t.label;
        return acc;
      }, {}),
    [],
  );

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
    loading,
    error,
    reload,
  } = usePaginatedList<FamiliaProduto>({ fetchPage: fetchFamiliasPaginado });

  const handleAtivoChange = (v: string) => {
    setAtivoSelect(v);
    setFilter('ativo', v === TODOS ? '' : v);
  };

  const handleCategoriaChange = (v: string) => {
    setCategoriaSelect(v);
    setFilter('categoria_produto', v === TODOS ? '' : v);
  };

  const handleNcmChange = (v: string) => {
    setNcmSelect(v);
    setFilter('ncm_status', v === TODOS ? '' : v);
  };

  const temFiltrosAtivos =
    Boolean(search.trim()) ||
    ativoSelect !== TODOS ||
    categoriaSelect !== TODOS ||
    ncmSelect !== TODOS;

  const limparFiltros = () => {
    setSearch('');
    setAtivoSelect(TODOS);
    setCategoriaSelect(TODOS);
    setNcmSelect(TODOS);
    setFilter('ativo', '');
    setFilter('categoria_produto', '');
    setFilter('ncm_status', '');
  };

  return (
    <ListPageShell
      title="Famílias de produtos"
      description="Modelos de produto: regra de código, tipo dimensional, NCM padrão e classificação herdada pelos produtos."
      onAdd={() => navigate('/familias/nova')}
      addLabel="Nova família"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar por código ou descrição…"
      loading={loading}
      error={error}
      onRetry={() => void reload()}
      empty={!loading && !error && items.length === 0}
      emptyTitle="Nenhuma família encontrada"
      emptyActionLabel={temFiltrosAtivos ? 'Limpar filtros' : 'Nova família'}
      onEmptyAction={temFiltrosAtivos ? limparFiltros : () => navigate('/familias/nova')}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
      filters={

      <div className="px-0 pb-3 flex items-center gap-3 flex-wrap">
        <div className="w-44">
          <Select value={ativoSelect} onValueChange={handleAtivoChange}>
            <SelectTrigger className="h-9 text-sm" aria-label="Filtrar por status">
              <SelectValue placeholder="Ativas e inativas" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={TODOS}>Ativas e inativas</SelectItem>
              <SelectItem value="true">Somente ativas</SelectItem>
              <SelectItem value="false">Somente inativas</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <div className="w-52">
          <Select value={categoriaSelect} onValueChange={handleCategoriaChange}>
            <SelectTrigger className="h-9 text-sm" aria-label="Filtrar por categoria">
              <SelectValue placeholder="Todas categorias" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={TODOS}>Todas categorias</SelectItem>
              {OPCOES_CATEGORIA_FAMILIA.map((c) => (
                <SelectItem key={c.value} value={c.value}>
                  {c.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="w-44">
          <Select value={ncmSelect} onValueChange={handleNcmChange}>
            <SelectTrigger className="h-9 text-sm" aria-label="Filtrar por NCM">
              <SelectValue placeholder="Todos NCM" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={TODOS}>Todos NCM</SelectItem>
              <SelectItem value="com_ncm">Com NCM padrão</SelectItem>
              <SelectItem value="sem_ncm">Sem NCM padrão</SelectItem>
            </SelectContent>
          </Select>
        </div>

        {temFiltrosAtivos && (
          <button type="button" className="erp-btn-outline erp-btn-sm" onClick={limparFiltros}>
            Limpar filtros
          </button>
        )}
      </div>

      }
    >
      <DataTable>
            <thead>
              <tr>
                <th>Código</th>
                <th>Descrição base</th>
                <th>Regra de código</th>
                <th>Tipo dimensional</th>
                <th>Material base</th>
                <th>NCM padrão</th>
                <th>Status</th>
                <th className="w-28">Ações</th>
              </tr>
            </thead>
        <tbody>
          {items.map((f) => {
                  const regraKey = normalizarTipoRegra(f.tipo_regra_codigo) || f.tipo_regra_codigo;
                  const regraInfo = regraMap[regraKey];
                  const tdLabel = f.tipo_dimensional
                    ? dimensionalMap[f.tipo_dimensional] || f.tipo_dimensional
                    : '—';
                  const ncmCodigo = f.ncm_padrao_info?.codigo;
                  return (
                    <tr key={f.id}>
                      <td className="font-mono text-xs font-medium whitespace-nowrap">
                        {f.codigo_figura}
                      </td>
                      <td className="max-w-[260px]" title={f.descricao_base}>
                        <div className="truncate font-medium">{f.descricao_base}</div>
                        {f.tipo_peca ? (
                          <div className="truncate text-xs text-muted-foreground">
                            {f.tipo_peca}
                          </div>
                        ) : null}
                      </td>
                      <td
                        className="max-w-[200px] truncate text-xs text-muted-foreground"
                        title={regraInfo?.completo || f.tipo_regra_codigo}
                      >
                        {regraInfo?.curto || f.tipo_regra_codigo || '—'}
                      </td>
                      <td
                        className="max-w-[180px] truncate text-xs text-muted-foreground"
                        title={tdLabel}
                      >
                        {tdLabel}
                      </td>
                      <td className="max-w-[150px] truncate text-sm">
                        {f.material_base_ref_detalhes?.nome ?? f.material_base ?? '—'}
                      </td>
                      <td
                        className="whitespace-nowrap"
                        title={f.ncm_padrao_info?.descricao || undefined}
                      >
                        {ncmCodigo ? (
                          <span className="font-mono text-xs">{ncmCodigo}</span>
                        ) : (
                          <Badge variant="outline" className="text-[10px] text-warning-soft-foreground border-warning/50 bg-warning-soft">
                            Sem NCM
                          </Badge>
                        )}
                      </td>
                      <td>
                        <Badge variant={f.ativo ? 'default' : 'secondary'}>
                          {f.ativo ? 'Ativa' : 'Inativa'}
                        </Badge>
                      </td>
                      <td>
                        <div className="flex gap-1">
                          <button
                            type="button"
                            aria-label={`Editar família ${f.codigo_figura}`}
                            title="Editar"
                            onClick={() => navigate(`/familias/${f.id}/editar`)}
                            className="erp-btn-ghost erp-btn-sm"
                          >
                            <Pencil className="h-4 w-4" />
                          </button>
                          <button
                            type="button"
                            aria-label={`${f.ativo ? 'Inativar' : 'Reativar'} família ${f.codigo_figura}`}
                            title={f.ativo ? 'Inativar' : 'Reativar'}
                            onClick={() => navigate(`/familias/${f.id}/${f.ativo ? 'inativar' : 'reativar'}`)}
                            className="erp-btn-ghost erp-btn-sm"
                          >
                            <Power className="h-4 w-4" />
                          </button>
                          <button
                            type="button"
                            aria-label={`Excluir família ${f.codigo_figura}`}
                            title="Excluir"
                            onClick={() => navigate(`/familias/${f.id}/excluir`)}
                            className="erp-btn-ghost erp-btn-sm text-destructive"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
          })}
        </tbody>
      </DataTable>
    </ListPageShell>
  );
};

export default FamiliaList;
