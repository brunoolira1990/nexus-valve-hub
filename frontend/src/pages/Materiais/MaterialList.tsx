import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Pencil, Trash2 } from 'lucide-react';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { materiaisService } from '@/services/api/materiais';
import type { Material, MaterialCategoria } from '@/types/material';
import { MATERIAL_CATEGORIA_LABELS, MATERIAL_CATEGORIA_OPTIONS } from '@/types/material';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { DataTable } from '@/components/nexus/DataTable';
import { Badge } from '@/components/ui/badge';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';

/** Mapa de cores por categoria para os badges. */
const CATEGORIA_BADGE: Record<MaterialCategoria, string> = {
  ACO_CARBONO: 'bg-warning-soft text-warning-soft-foreground border-warning/30',
  ACO_INOX: 'bg-info-soft text-info-soft-foreground border-info/30',
  FERRO_FUNDIDO: 'bg-muted text-muted-foreground border-border',
  ACO_LIGA: 'bg-preparation-soft text-preparation-soft-foreground border-preparation/30',
  NAO_FERROSO: 'bg-success-soft text-success-soft-foreground border-success/30',
  POLIMERO: 'bg-destructive-soft text-destructive-soft-foreground border-destructive/30',
  OUTRO: 'bg-muted text-muted-foreground border-border',
};

const TODAS_CATEGORIAS = '__all__';
const TODOS_STATUS     = '__all__';

const MaterialList = () => {
  const navigate = useNavigate();

  // Estados locais dos selects — nunca passam string vazia para o Radix.
  // '__all__' = sem filtro (sentinela); qualquer outro valor é enviado à API.
  const [categoriaSelect, setCategoriaSelect] = useState<string>(TODAS_CATEGORIAS);
  const [ativoSelect, setAtivoSelect]         = useState<string>(TODOS_STATUS);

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
  } = usePaginatedList<Material>({
    fetchPage: materiaisService.listPaginated,
  });

  // Converte sentinela → '' para que o hook remova a chave dos params.
  const handleCategoriaChange = (v: string) => {
    setCategoriaSelect(v);
    setFilter('categoria', v === TODAS_CATEGORIAS ? '' : v);
  };

  const handleAtivoChange = (v: string) => {
    setAtivoSelect(v);
    setFilter('ativo', v === TODOS_STATUS ? '' : v);
  };


  return (
    <ListPageShell
      title="Materiais"
      description="Catálogo de materiais de engenharia (aços, polímeros, não-ferrosos…)."
      onAdd={() => navigate('/materiais/novo')}
      addLabel="Novo material"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar por nome, código ou alias…"
      loading={loading}
      error={error}
      onRetry={() => void reload()}
      empty={!loading && !error && items.length === 0}
      emptyTitle="Nenhum material encontrado"
      emptyActionLabel="Novo material"
      onEmptyAction={() => navigate('/materiais/novo')}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
      filters={
      <div className="px-0 pb-3 flex gap-3 flex-wrap">
        <div className="w-56">
          <Select
            value={categoriaSelect}
            onValueChange={handleCategoriaChange}
          >
            <SelectTrigger className="h-9 text-sm">
              <SelectValue placeholder="Todas as categorias" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={TODAS_CATEGORIAS}>Todas as categorias</SelectItem>
              {MATERIAL_CATEGORIA_OPTIONS.map((opt) => (
                <SelectItem key={opt.value} value={opt.value}>
                  {opt.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="w-44">
          <Select
            value={ativoSelect}
            onValueChange={handleAtivoChange}
          >
            <SelectTrigger className="h-9 text-sm">
              <SelectValue placeholder="Ativos e inativos" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={TODOS_STATUS}>Ativos e inativos</SelectItem>
              <SelectItem value="true">Somente ativos</SelectItem>
              <SelectItem value="false">Somente inativos</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      }
    >
      <DataTable>
            <thead>
              <tr>
                <th>Código</th>
                <th>Nome</th>
                <th>Curto</th>
                <th>Categoria</th>
                <th>Norma / Spec.</th>
                <th>NCM sugerido</th>
                <th>Aliases</th>
                <th>Ordem</th>
                <th>Status</th>
                <th className="w-24">Ações</th>
              </tr>
            </thead>
        <tbody>
          {items.map((m) => (
                  <tr key={m.id}>
                    <td className="font-mono text-xs">{m.codigo}</td>
                    <td className="font-medium">{m.nome}</td>
                    <td className="text-sm text-muted-foreground">{m.nome_curto}</td>
                    <td>
                      <span
                        className={`inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium ${CATEGORIA_BADGE[m.categoria]}`}
                      >
                        {MATERIAL_CATEGORIA_LABELS[m.categoria] ?? m.categoria}
                      </span>
                    </td>
                    <td className="text-sm text-muted-foreground max-w-[160px] truncate">
                      {m.norma_astm || '—'}
                    </td>
                    <td className="font-mono text-xs">{m.ncm_sugerido || '—'}</td>
                    <td>
                      <div className="flex flex-wrap gap-1 max-w-[200px]">
                        {m.aliases.slice(0, 3).map((a) => (
                          <Badge key={a} variant="outline" className="text-xs px-1.5 py-0">
                            {a}
                          </Badge>
                        ))}
                        {m.aliases.length > 3 && (
                          <Badge variant="outline" className="text-xs px-1.5 py-0 text-muted-foreground">
                            +{m.aliases.length - 3}
                          </Badge>
                        )}
                      </div>
                    </td>
                    <td className="text-sm tabular-nums text-muted-foreground">{m.ordem}</td>
                    <td>
                      <Badge variant={m.ativo ? 'default' : 'secondary'}>
                        {m.ativo ? 'Ativo' : 'Inativo'}
                      </Badge>
                    </td>
                    <td>
                      <div className="flex gap-1">
                        <button
                          type="button"
                          aria-label={`Editar material ${m.nome}`}
                          title="Editar"
                          onClick={() => navigate(`/materiais/${m.id}/editar`)}
                          className="erp-btn-ghost erp-btn-sm"
                        >
                          <Pencil className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          aria-label={`Excluir material ${m.nome}`}
                          title="Excluir"
                          onClick={() => navigate(`/materiais/${m.id}/excluir`)}
                          className="erp-btn-ghost erp-btn-sm text-destructive"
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

export default MaterialList;
