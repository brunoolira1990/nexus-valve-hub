import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ExternalLink, Eye } from 'lucide-react';
import { CTeHistoricoDetalheSecao } from '@/components/fiscal/CTeHistoricoDetalheSecao';
import { DfeClassificacaoBadges } from '@/components/fiscal/DfeClassificacaoBadges';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { NexusButton } from '@/components/nexus';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { cteEntradasService } from '@/services/api/fiscal';
import type { CTeEntrada } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { DataTable } from '@/components/nexus/DataTable';
import { formatDateBr } from '@/lib/dateBr';
import {formatMoneyBRL} from '@/lib/numberFields';

const BASE_CTE_IMPORTADA_PATH = '/cte-historico-importado';

const fmtMoney = (v: unknown): string => {
  const n = Number(v ?? 0);
  return formatMoneyBRL(n);
};

const CTeEntrada = () => {
  const navigate = useNavigate();
  const [detalheId, setDetalheId] = useState<number | null>(null);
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
  } = usePaginatedList<CTeEntrada>({ fetchPage: cteEntradasService.listPaginated });

  return (
    <div>
      <ListPageShell
        title="Conhecimentos de transporte (CT-e)"
        description="Conhecimentos conferidos para uso operacional (frete, impostos e NF-es). No detalhe: rateio assistido e geração explícita de Contas a Pagar — a conferência sozinha não gera financeiro."
        searchValue={search}
        onSearch={setSearch}
        searchPlaceholder="Digite parte do número do CT-e."
        actions={
          <NexusButton type="button" variant="outline" className="w-full sm:w-auto" onClick={() => navigate(BASE_CTE_IMPORTADA_PATH)}>
            <ExternalLink className="h-4 w-4" />
            Ir para Conhecimentos de transporte (CT-e)
          </NexusButton>
        }
        loading={loading}
        error={error ? 'Não foi possível carregar os CT-es de entrada.' : null}
        onRetry={() => void reload()}
        pagination={{
          page,
          pageSize,
          count,
          totalPages,
          onPageChange: setPage,
          onPageSizeChange: setPageSize,
        }}
      >
          <DataTable mobileMode="cards">
            <thead>
              <tr>
                <th>Número</th>
                <th>Transportadora</th>
                <th>Tomador</th>
                <th>Valor Frete</th>
                <th>ICMS</th>
                <th>NF-es</th>
                <th>Data</th>
                <th>Status</th>
                <th className="w-16">Ações</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={9}>
                    <div className="py-10 px-4 text-center">
                      <p className="text-sm font-medium text-foreground">Nenhum CT-e operacional encontrado.</p>
                      <p className="text-sm text-muted-foreground mt-2 max-w-xl mx-auto">
                        Importe os arquivos em Conhecimentos de transporte (CT-e) e confira os documentos. A conferência
                        não gera contas a pagar, expedição ou rateio.
                      </p>
                      <NexusButton
                        type="button"
                        className="mt-4"
                        onClick={() => navigate(BASE_CTE_IMPORTADA_PATH)}
                      >
                        <ExternalLink className="h-4 w-4" />
                        Ir para Conhecimentos de transporte (CT-e)
                      </NexusButton>
                    </div>
                  </td>
                </tr>
              ) : (
                items.map((e) => (
                  <tr key={e.id} className="cursor-pointer" onClick={() => setDetalheId(e.cte_historico_id ?? e.id)}>
                    <td className="font-medium">
                      {e.numero}
                      {e.serie ? `/${e.serie}` : ''}
                      {e.cfop ? (
                        <div className="text-xs text-muted-foreground font-normal">CFOP {e.cfop}</div>
                      ) : null}
                    </td>
                    <td className="max-w-[220px]"><span className="block truncate" title={e.transportadora_nome}>{e.transportadora_nome}</span></td>
                    <td className="max-w-[220px]"><span className="block truncate" title={e.tomador_nome}>{e.tomador_nome}</span></td>
                    <td className="nexus-numeric">{fmtMoney(e.valor_frete)}</td>
                    <td className="text-xs tabular-nums whitespace-nowrap">
                      <div>{fmtMoney(e.impostos?.icms_valor)}</div>
                      {(e.impostos?.cbs_valor || e.impostos?.ibs_valor) ? (
                        <div className="text-muted-foreground">
                          CBS {fmtMoney(e.impostos?.cbs_valor)} · IBS {fmtMoney(e.impostos?.ibs_valor)}
                        </div>
                      ) : null}
                    </td>
                    <td className="tabular-nums">{e.qtd_nfe_referenciadas ?? 0}</td>
                    <td>{e.data ? formatDateBr(e.data) : '—'}</td>
                    <td>
                      <div className="flex flex-wrap gap-1 items-center min-w-[180px]">
                        {e.status_conferencia ? (
                          <StatusBadge status={e.status_conferencia.toLowerCase()} />
                        ) : (
                          <StatusBadge status="conferido" />
                        )}
                        <DfeClassificacaoBadges classificacao={e.classificacao_dfe} max={2} />
                      </div>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="erp-btn-ghost erp-btn-sm p-1.5"
                        title="Detalhes do CT-e"
                        aria-label="Detalhes do CT-e"
                        onClick={(event) => { event.stopPropagation(); setDetalheId(e.cte_historico_id ?? e.id); }}
                      >
                        <Eye className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </DataTable>
      </ListPageShell>

      <CTeHistoricoDetalheSecao
        open={detalheId != null}
        cteId={detalheId}
        onClose={() => setDetalheId(null)}
        onConferenciaAtualizada={() => void reload()}
      />
    </div>
  );
};

export default CTeEntrada;
