import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Plus, RefreshCw } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState, ErrorState } from '@/components/list/ListStates';
import { DataTable, DataTableShell } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { formatDateBr } from '@/lib/dateBr';
import { apiErrorMessage } from '@/services/api/config';
import { cotacoesFornecedoresService } from '@/services/api/comercial';
import {
  filtrarCotacoes,
  labelOrigemCotacao,
  labelStatusCotacao,
  type CotacaoOrigemFiltro,
} from '@/lib/cotacaoFornecedores';
import type { CotacaoFornecedor, CotacaoFornecedorStatus } from '@/types';
import {
  CelulaPrincipal,
  KpiLista,
  numeroResumoLista,
  useResumoLista,
} from '@/components/list/resumoLista';

type FiltrosCotacao = {
  busca: string;
  status: CotacaoFornecedorStatus | 'TODOS';
  origem: CotacaoOrigemFiltro;
};

function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return formatDateBr(value) || '—';
  return date.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
}

export default function CotacoesFornecedores() {
  const navigate = useNavigate();
  const [cotacoes, setCotacoes] = useState<CotacaoFornecedor[]>([]);
  const resumo = useResumoLista('cotacoes-fornecedores/');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [filtros, setFiltros] = useState<FiltrosCotacao>({
    busca: '',
    status: 'TODOS',
    origem: 'TODAS',
  });

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      // Sem carregar propostas: o numero vem no payload (proposta_numero).
      const cotacoesRows = await cotacoesFornecedoresService.list({ limit: 200 });
      setCotacoes(cotacoesRows);
    } catch (err) {
      setError(apiErrorMessage(err, { fallback: 'Não foi possível carregar as cotações.' }));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const cotacoesFiltradas = useMemo(
    () => filtrarCotacoes(cotacoes, filtros),
    [cotacoes, filtros],
  );

  return (
    <div className="min-w-0">
      <PageHeader
        title="Cotações com Fornecedores"
        description="Listagem de cotações de compra criadas para consulta de mercado."
        breadcrumbs={[
          { label: 'Compras' },
          { label: 'Cotações com Fornecedores' },
        ]}
        actions={
          <button
            type="button"
            className="erp-btn-primary"
            onClick={() => navigate('/cotacoes-fornecedores/nova')}
          >
            <Plus className="mr-2 h-4 w-4" />
            Nova cotação
          </button>
        }
      />

      {error ? <div className="erp-alert erp-alert-error mb-4">{error}</div> : null}

      <div className="mb-3.5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
        <KpiLista rotulo="Cotações abertas" valor={numeroResumoLista(resumo, 'abertas')} detalhe={`${numeroResumoLista(resumo, 'total')} no total`} />
        <KpiLista rotulo="Prazo de resposta vencido" valor={numeroResumoLista(resumo, 'prazo_vencido')} detalhe="aguardando fornecedor" alerta={Number(resumo?.prazo_vencido || 0) > 0} />
        <KpiLista rotulo="Concluídas no mês" valor={numeroResumoLista(resumo, 'concluidas_mes')} detalhe="comparativo fechado" />
      </div>

      <div className="space-y-4">
        {/* Filtros */}
        <div className="flex flex-wrap gap-3">
          <input
            className="erp-input w-auto flex-1 basis-60"
            placeholder="Buscar por número, Proposta ou responsável..."
            aria-label="Buscar cotação"
            value={filtros.busca}
            onChange={(event) =>
              setFiltros((prev) => ({ ...prev, busca: event.target.value }))
            }
          />

          <select
            className="erp-input w-auto min-w-[180px] flex-none"
            aria-label="Filtrar por status"
            value={filtros.status}
            onChange={(event) =>
              setFiltros((prev) => ({
                ...prev,
                status: event.target.value as CotacaoFornecedorStatus | 'TODOS',
              }))
            }
          >
            <option value="TODOS">Todos os status</option>
            <option value="RASCUNHO">Rascunho</option>
            <option value="EM_COTACAO">Em cotação</option>
            <option value="PARCIAL">Parcial</option>
            <option value="CONCLUIDA">Concluída</option>
            <option value="CANCELADA">Cancelada</option>
          </select>

          <select
            className="erp-input w-auto min-w-[180px] flex-none"
            aria-label="Filtrar por origem"
            value={filtros.origem}
            onChange={(event) =>
              setFiltros((prev) => ({
                ...prev,
                origem: event.target.value as CotacaoOrigemFiltro,
              }))
            }
          >
            <option value="TODAS">Todas as origens</option>
            <option value="MANUAL">Manual</option>
            <option value="PROPOSTA">Vinculada à Proposta</option>
          </select>

          <button
            type="button"
            className="erp-btn-outline"
            onClick={() => void load()}
          >
            <RefreshCw className="mr-2 h-4 w-4" />
            Atualizar
          </button>
        </div>

        {/* Tabela */}
        <DataTableShell>
          {loading ? (
            <div className="py-12 text-center text-sm text-muted-foreground">
              Carregando cotações…
            </div>
          ) : error ? (
            <ErrorState message={error} onRetry={() => void load()} />
          ) : cotacoesFiltradas.length === 0 ? (
            <EmptyState
              message="Nenhuma cotação criada ainda."
              actionLabel="Criar primeira cotação"
              onAction={() => navigate('/cotacoes-fornecedores/nova')}
            />
          ) : (
            <DataTable>
              <thead>
                <tr>
                  <th>Cotação</th>
                  <th>Origem</th>
                  <th>Proposta</th>
                  <th>Status</th>
                  <th>Atualização</th>
                  <th className="w-24">Ação</th>
                </tr>
              </thead>
              <tbody>
                {cotacoesFiltradas.map((cotacao) => (
                  <tr key={cotacao.id}>
                    <td><CelulaPrincipal principal={cotacao.numero} secundario={`${cotacao.itens.length} item(ns) · ${cotacao.participantes.length} fornecedor(es)`} /></td>
                    <td>{labelOrigemCotacao(cotacao)}</td>
                    <td>
                      {cotacao.proposta_id == null ? (
                        '—'
                      ) : (
                        <Link
                          className="text-primary hover:underline"
                          to={`/propostas/${cotacao.proposta_id}`}
                        >
                          {cotacao.proposta_numero || `#${cotacao.proposta_id}`}
                        </Link>
                      )}
                    </td>
                    <td>
                      <StatusBadge
                        status={cotacao.status}
                        label={labelStatusCotacao(cotacao.status)}
                      />
                    </td>
                    <td className="whitespace-nowrap text-sm">{formatDateTime(cotacao.atualizado_em)}</td>
                    <td>
                      <button
                        type="button"
                        className="erp-btn-ghost erp-btn-sm"
                        onClick={() => navigate(`/cotacoes-fornecedores/${cotacao.id}`)}
                      >
                        Abrir
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          )}
        </DataTableShell>
      </div>
    </div>
  );
}
