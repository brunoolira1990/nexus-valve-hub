import { useNavigate } from 'react-router-dom';
import { Pencil } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { NexusButton } from '@/components/nexus';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { FilterBar } from '@/components/list/FilterBar';
import { CadastroBadgesResumo, CadastroIdentidade } from '@/components/cadastros/CadastroResumo';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import type { ListQueryParams } from '@/lib/apiList';
import { rhService, type VinculoRh } from '@/services/api/rh';
import { OPCOES_STATUS_VINCULO, dataBr, moeda, rotulo } from './rhShared';

const fetchVinculos = (params: ListQueryParams) => rhService.listarVinculos(params);

/** Colaboradores na folha (vínculos): lista compacta padrão novo,
 * nome em 1 linha, avatar de iniciais, documento mascarado, linha clicável. */
export default function RhColaboradoresPage() {
  const navigate = useNavigate();
  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, filters, setFilter, loading, error, reload,
  } = usePaginatedList<VinculoRh>({ fetchPage: fetchVinculos });

  const temFiltros = Boolean(search.trim() || filters.status || filters.departamento);
  const limparFiltros = () => {
    setSearch('');
    setFilter('status', '');
    setFilter('departamento', '');
  };

  return (
    <ListPageShell
      title="Vínculos de trabalho"
      description="Cargo, departamento, salário e desligamento. O cadastro da pessoa e o acesso ficam em Colaboradores, nos Cadastros."
      onAdd={() => navigate('/rh/colaboradores/novo')}
      addLabel="Novo vínculo"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar por nome, matrícula ou cargo…"
      loading={loading}
      error={error}
      empty={items.length === 0}
      emptyTitle="Nenhum vínculo encontrado."
      emptyMessage="Ajuste a busca/filtros ou admita o primeiro colaborador na folha."
      emptyActionLabel={temFiltros ? 'Limpar filtros' : 'Novo vínculo'}
      onEmptyAction={temFiltros ? limparFiltros : () => navigate('/rh/colaboradores/novo')}
      onRetry={() => void reload()}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
      filters={
        <div className="flex flex-wrap items-end gap-2">
          <FilterBar
            filters={[{ key: 'status', label: 'Status', value: filters.status || '', options: OPCOES_STATUS_VINCULO }]}
            onChange={setFilter}
            onClear={limparFiltros}
          />
          <label className="space-y-1.5">
            <span className="nexus-label">Departamento</span>
            <input
              className="erp-input h-10 w-44"
              placeholder="Ex.: Produção"
              value={filters.departamento || ''}
              onChange={(e) => setFilter('departamento', e.target.value)}
            />
          </label>
        </div>
      }
    >
      <DataTable mobileMode="cards">
        <thead>
          <tr>
            <th>Colaborador</th>
            <th>Cargo / departamento</th>
            <th>Contrato</th>
            <th>Admissão</th>
            <th className="text-right">Salário</th>
            <th>Status</th>
            <th className="w-16">Ações</th>
          </tr>
        </thead>
        <tbody>
          {items.map((vinculo) => (
            <tr
              key={vinculo.id}
              className={`cursor-pointer ${vinculo.status === 'DESLIGADO' ? 'opacity-60' : ''}`}
              title="Abrir colaborador"
              onClick={() => navigate(`/rh/colaboradores/${vinculo.id}`)}
            >
              <td>
                <CadastroIdentidade
                  nome={vinculo.colaborador_nome}
                  detalhe={[
                    vinculo.cpf_mascarado ? `CPF ${vinculo.cpf_mascarado}` : null,
                    vinculo.matricula ? `matrícula ${vinculo.matricula}` : null,
                    vinculo.empresa_nome || null,
                  ]
                    .filter(Boolean)
                    .join(' · ') || null}
                />
              </td>
              <td className="max-w-[220px]">
                <div className="truncate whitespace-nowrap" title={vinculo.cargo || undefined}>
                  {vinculo.cargo || '—'}
                </div>
                <div className="truncate text-xs text-muted-foreground">{vinculo.departamento || 'Sem departamento'}</div>
              </td>
              <td>
                <CadastroBadgesResumo rotulos={[rotulo(vinculo.tipo_contrato)]} max={1} />
              </td>
              <td className="whitespace-nowrap tabular-nums">{dataBr(vinculo.data_admissao)}</td>
              <td className="whitespace-nowrap text-right font-semibold tabular-nums">{moeda(vinculo.salario)}</td>
              <td>
                <StatusBadge status={vinculo.status} label={rotulo(vinculo.status)} />
              </td>
              <td>
                <div onClick={(e) => e.stopPropagation()}>
                  <NexusButton
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="h-9 w-9"
                    aria-label={`Editar vínculo de ${vinculo.colaborador_nome}`}
                    title="Editar vínculo"
                    onClick={() => navigate(`/rh/colaboradores/${vinculo.id}/editar`)}
                  >
                    <Pencil className="h-4 w-4" aria-hidden />
                  </NexusButton>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </DataTable>
    </ListPageShell>
  );
}
