import { useNavigate } from 'react-router-dom';
import { Pencil, Trash2 } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { colaboradoresService } from '@/services/api/colaboradores';
import type { Colaborador, ColaboradorFuncao } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { NexusButton } from '@/components/nexus';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { FilterBar } from '@/components/list/FilterBar';
import { CadastroKpi, numeroResumo, useCadastroResumo } from '@/components/cadastros/CadastroResumo';
import { badgeAcessoListagem, acessoColaboradorTooltip, badgeAcessoVariant } from '@/lib/colaboradorAcesso';
import type { ListQueryParams } from '@/lib/apiList';

function badgesFuncoes(c: Colaborador): string[] {
  const FUNCAO_CAMPOS: { key: keyof Colaborador; label: string }[] = [
    { key: 'eh_vendedor', label: 'Vendedor' },
    { key: 'eh_comprador', label: 'Comprador' },
    { key: 'eh_responsavel_fiscal', label: 'Fiscal' },
    { key: 'eh_responsavel_financeiro', label: 'Financeiro' },
    { key: 'eh_responsavel_estoque', label: 'Estoque' },
    { key: 'eh_responsavel_qualidade', label: 'Qualidade' },
    { key: 'eh_administrador', label: 'Admin' },
  ];
  return FUNCAO_CAMPOS.filter((f) => Boolean(c[f.key])).map((f) => f.label);
}

const OPCOES_FUNCAO = [
  { value: 'vendedor', label: 'Vendedor' },
  { value: 'comprador', label: 'Comprador' },
  { value: 'fiscal', label: 'Fiscal' },
  { value: 'financeiro', label: 'Financeiro' },
  { value: 'estoque', label: 'Estoque' },
  { value: 'qualidade', label: 'Qualidade' },
  { value: 'administrador', label: 'Administrador' },
];

const OPCOES_STATUS = [
  { value: 'true', label: 'Ativos' },
  { value: 'false', label: 'Inativos' },
];

const fetchColaboradoresPage = (params: ListQueryParams) => {
  const { funcao, ativo, ...rest } = params;
  const listParams: import('@/services/api/colaboradores').ColaboradorListParams = { ...rest };
  if (funcao) listParams.funcao = funcao as ColaboradorFuncao;
  if (ativo === 'true') listParams.ativo = true;
  else if (ativo === 'false') listParams.ativo = false;
  else listParams.ativo = 'all';
  return colaboradoresService.listPaginated(listParams);
};

/** Lista no padrão oficial; excluir é página dedicada de confirmação. */
export default function ColaboradorList() {
  const navigate = useNavigate();
  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, filters, setFilter, loading, error, reload,
  } = usePaginatedList<Colaborador>({ fetchPage: fetchColaboradoresPage });

  const resumo = useCadastroResumo('colaboradores/');
  const temFiltros = Boolean(search.trim() || filters.funcao || filters.ativo);
  const limparFiltros = () => {
    setSearch('');
    setFilter('funcao', '');
    setFilter('ativo', '');
  };

  return (
    <ListPageShell
      title="Colaboradores"
      description="Cadastro de colaboradores, funções internas e acesso ao sistema."
      onAdd={() => navigate('/colaboradores/novo')}
      addLabel="Novo colaborador"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar colaborador…"
      loading={loading}
      error={error}
      empty={items.length === 0}
      emptyTitle="Nenhum colaborador encontrado."
      emptyMessage="Ajuste a busca/filtros ou cadastre o primeiro colaborador."
      emptyActionLabel={temFiltros ? 'Limpar filtros' : 'Novo colaborador'}
      onEmptyAction={temFiltros ? limparFiltros : () => navigate('/colaboradores/novo')}
      onRetry={() => void reload()}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
      summary={
        <>
          <CadastroKpi rotulo="Colaboradores" valor={numeroResumo(resumo, 'total')} detalhe={`${numeroResumo(resumo, 'ativos')} ativos`} />
          <CadastroKpi rotulo="Inativos" valor={numeroResumo(resumo, 'inativos')} />
          <CadastroKpi rotulo="Nesta lista" valor={String(count)} detalhe="com os filtros atuais" />
        </>
      }
      filters={
        <FilterBar
          filters={[
            { key: 'funcao', label: 'Função', value: filters.funcao || '', options: OPCOES_FUNCAO },
            { key: 'ativo', label: 'Status', value: filters.ativo || '', options: OPCOES_STATUS },
          ]}
          onChange={setFilter}
          onClear={limparFiltros}
        />
      }
    >
      <DataTable mobileMode="cards">
        <thead>
          <tr>
            <th>Nome</th>
            <th>Cargo / departamento</th>
            <th>Código</th>
            <th>E-mail</th>
            <th>Funções</th>
            <th>Acesso</th>
            <th>Status</th>
            <th className="w-28">Ações</th>
          </tr>
        </thead>
        <tbody>
          {items.map((c) => {
            const funcoes = badgesFuncoes(c);
            const acessoVariant = badgeAcessoVariant(c);
            return (
              <tr
                key={c.id}
                className={`cursor-pointer ${!c.ativo ? 'opacity-60' : ''}`}
                title="Abrir colaborador"
                onClick={() => navigate(`/colaboradores/${c.id}`)}
              >
                <td className="font-medium">{c.nome}</td>
                <td>
                  <div>{c.cargo || '—'}</div>
                  <div className="text-xs text-muted-foreground">{c.departamento || ''}</div>
                </td>
                <td className="tabular-nums">{c.codigo || '—'}</td>
                <td>{c.email || '—'}</td>
                <td>
                  <div className="flex flex-wrap gap-1 max-w-md">
                    {funcoes.length ? (
                      funcoes.map((label) => (
                        <span
                          key={label}
                          className="inline-flex rounded-full bg-primary/10 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-primary"
                        >
                          {label}
                        </span>
                      ))
                    ) : (
                      <span className="text-xs text-muted-foreground">—</span>
                    )}
                  </div>
                </td>
                <td>
                  <span
                    className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                      acessoVariant === 'destructive'
                        ? 'bg-destructive/15 text-destructive'
                        : acessoVariant === 'warning'
                          ? 'bg-warning-soft text-warning-soft-foreground'
                          : acessoVariant === 'muted'
                            ? 'bg-muted text-muted-foreground'
                            : 'bg-primary/10 text-primary'
                    }`}
                    title={acessoColaboradorTooltip(c)}
                  >
                    {badgeAcessoListagem(c)}
                  </span>
                </td>
                <td>
                  <StatusBadge status={c.ativo ? 'Ativo' : 'Inativo'} />
                </td>
                <td>
                  <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
                    <NexusButton
                      type="button"
                      variant="ghost"
                      size="icon"
                      className="h-9 w-9"
                      aria-label={`Editar ${c.nome}`}
                      title="Editar colaborador"
                      onClick={() => navigate(`/colaboradores/${c.id}`)}
                    >
                      <Pencil className="h-4 w-4" aria-hidden />
                    </NexusButton>
                    <NexusButton
                      type="button"
                      variant="ghost"
                      size="icon"
                      className="h-9 w-9 text-destructive hover:bg-destructive/10 hover:text-destructive"
                      aria-label={`Excluir ${c.nome}`}
                      title="Excluir colaborador"
                      onClick={() => navigate(`/colaboradores/${c.id}/excluir`)}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden />
                    </NexusButton>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </DataTable>
    </ListPageShell>
  );
}
