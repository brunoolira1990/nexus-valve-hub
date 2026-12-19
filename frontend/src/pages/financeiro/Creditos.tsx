import { useCallback, useState } from 'react';
import { Eye } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { NexusButton } from '@/components/nexus';
import { DataTable } from '@/components/nexus/DataTable';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { SearchInput } from '@/components/nexus/inputs';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { formatDateBr } from '@/lib/dateBr';
import {
  CREDITO_STATUS_LABELS,
  CREDITO_TIPO_LABELS,
  FINANCEIRO_ACTION_LABELS,
  FINANCEIRO_CREDITO_MESSAGES,
  creditosTemFiltroAtivo,
  labelCreditoOrigem,
  labelCreditoStatus,
  labelCreditoTipo,
} from '@/lib/financeiroUi';
import { formatMoneyBRL } from '@/lib/money';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { financeiroService, type CreditoFinanceiro } from '@/services/api/financeiro';

export function CreditosPage() {
  const [tipoFiltro, setTipoFiltro] = useState('');
  const [statusFiltro, setStatusFiltro] = useState('');
  const navigate = useNavigate();

  const fetchPage = useCallback(
    (params: Parameters<typeof financeiroService.listCreditos>[0]) =>
      financeiroService.listCreditos({
        ...params,
        ...(tipoFiltro ? { tipo: tipoFiltro } : {}),
        ...(statusFiltro ? { status: statusFiltro } : {}),
      }),
    [tipoFiltro, statusFiltro],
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
    loading,
    error,
    reload,
  } = usePaginatedList<CreditoFinanceiro>({ fetchPage });

  const filtroAtivo = creditosTemFiltroAtivo({ search, tipo: tipoFiltro, status: statusFiltro });
  const mostrarListagem = count > 0 || filtroAtivo;
  const estadoVazioLimpo = !loading && !error && count === 0 && !filtroAtivo;

  const abrirNovoCredito = () => navigate('/financeiro/creditos/novo');

  const limparFiltros = () => {
    setSearch('');
    setTipoFiltro('');
    setStatusFiltro('');
    setPage(1);
  };

  return (
    <ListPageShell
      title="Créditos"
      description={
        estadoVazioLimpo
          ? 'Créditos de clientes e fornecedores para aplicar em títulos futuros, sem geração automática por NF-e.'
          : 'Créditos de cliente e fornecedor — aplicação manual em títulos, sem geração automática por NF-e.'
      }
      searchValue={mostrarListagem ? search : undefined}
      onSearch={mostrarListagem ? setSearch : undefined}
      actions={
        mostrarListagem ? (
          <>
            <SearchInput value={search} onChange={setSearch} />
            <select className="erp-select erp-select-sm w-full sm:w-auto" value={tipoFiltro} onChange={(e) => setTipoFiltro(e.target.value)} aria-label="Filtrar por tipo">
              <option value="">Todos os tipos</option>
              {Object.entries(CREDITO_TIPO_LABELS).map(([k, v]) => (
                <option key={k} value={k}>{v}</option>
              ))}
            </select>
            <select className="erp-select erp-select-sm w-full sm:w-auto" value={statusFiltro} onChange={(e) => setStatusFiltro(e.target.value)} aria-label="Filtrar por status">
              <option value="">Todos os status</option>
              {Object.entries(CREDITO_STATUS_LABELS).map(([k, v]) => (
                <option key={k} value={k}>{v}</option>
              ))}
            </select>
            <NexusButton type="button" className="w-full sm:w-auto" onClick={abrirNovoCredito}>
              {FINANCEIRO_ACTION_LABELS.novoCredito}
            </NexusButton>
          </>
        ) : (
          <NexusButton type="button" className="w-full sm:w-auto" onClick={abrirNovoCredito}>
            {FINANCEIRO_ACTION_LABELS.novoCredito}
          </NexusButton>
        )
      }
      loading={loading}
      error={error ? 'Não foi possível carregar os créditos.' : null}
      onRetry={() => void reload()}
      empty={!loading && !error && (estadoVazioLimpo || (mostrarListagem && items.length === 0))}
      emptyTitle={estadoVazioLimpo ? 'Nenhum crédito registrado ainda.' : 'Nenhum crédito encontrado com os filtros atuais.'}
      emptyMessage={estadoVazioLimpo ? 'Crie um crédito quando houver devolução, pagamento a maior ou ajuste manual.' : undefined}
      emptyActionLabel={estadoVazioLimpo ? FINANCEIRO_ACTION_LABELS.novoCredito : 'Limpar filtros'}
      onEmptyAction={estadoVazioLimpo ? abrirNovoCredito : limparFiltros}
      pagination={items.length > 0 ? { page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize } : undefined}
    >
          <DataTable mobileMode="cards">
            <thead>
              <tr>
                <th>Tipo</th>
                <th>Cliente / Fornecedor</th>
                <th>Documento</th>
                <th>Origem</th>
                <th>Valor</th>
                <th>Utilizado</th>
                <th>Saldo</th>
                <th>Status</th>
                <th>Data</th>
                <th className="w-20">Ações</th>
              </tr>
            </thead>
            <tbody>
              {items.map((c) => (
                  <tr key={c.id}>
                    <td>{labelCreditoTipo(c.tipo, c.tipo_label)}</td>
                    <td className="font-medium max-w-[200px] truncate" title={c.contraparte_nome}>
                      {c.contraparte_nome || '—'}
                    </td>
                    <td className="text-xs text-muted-foreground">{c.origem_numero || '—'}</td>
                    <td className="text-xs text-muted-foreground">
                      {labelCreditoOrigem(c.origem_tipo, c.origem_tipo_label)}
                    </td>
                    <td>{formatMoneyBRL(c.valor_original)}</td>
                    <td>{formatMoneyBRL(c.valor_utilizado)}</td>
                    <td>{formatMoneyBRL(c.saldo)}</td>
                    <td>
                      <StatusBadge status={labelCreditoStatus(c.status, c.status_label)} />
                    </td>
                    <td>{formatDateBr(c.data_credito)}</td>
                    <td>
                      <button
                        type="button"
                        className="erp-btn-ghost erp-btn-sm w-full sm:w-auto"
                        title="Ver detalhes"
                        onClick={() => navigate(`/financeiro/creditos/${c.id}`)}
                      >
                        <Eye className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
              ))}
            </tbody>
          </DataTable>
    </ListPageShell>
  );
}

export default CreditosPage;
