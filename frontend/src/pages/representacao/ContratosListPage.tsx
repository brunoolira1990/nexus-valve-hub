import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  CalendarClock,
  Eye,
  FileSignature,
  HandCoins,
  Trash2,
  Wallet,
} from 'lucide-react';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { FilterBar } from '@/components/list/FilterBar';
import { DataTable } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { RepresentadaSearchSelect } from '@/components/representacao/RepresentacaoEntitySelects';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { contratosRepresentacaoService } from '@/services/api/representacao';
import type {
  ContratoRepresentacao,
  ContratosResumoRepresentacao,
  EmpresaRepresentada,
} from '@/types/representacao';

const STATUS_OPTIONS = [
  { value: 'RASCUNHO', label: 'Rascunho' },
  { value: 'ATIVO', label: 'Vigente' },
  { value: 'SUSPENSO', label: 'Suspenso' },
  { value: 'ENCERRADO', label: 'Encerrado' },
];

function formatCurrency(val?: string | number | null): string {
  const n = Number(val ?? 0);
  if (Number.isNaN(n)) return 'R$ 0,00';
  return n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

function formatData(iso?: string | null): string {
  if (!iso) return '—';
  const [ano, mes, dia] = iso.slice(0, 10).split('-');
  return ano && mes && dia ? `${dia}/${mes}/${ano}` : iso;
}

function KpiCard({
  icon,
  label,
  value,
  detail,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  detail?: string;
}) {
  return (
    <div className="rounded-xl border border-border bg-card p-4 shadow-sm">
      <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
        {icon}
        {label}
      </div>
      <div className="mt-2 text-2xl font-bold text-foreground">{value}</div>
      {detail ? <div className="mt-1 text-xs text-muted-foreground">{detail}</div> : null}
    </div>
  );
}

const ContratosListPage = () => {
  const navigate = useNavigate();
  const [selectedRepresentada, setSelectedRepresentada] = useState<EmpresaRepresentada | null>(null);
  const [resumo, setResumo] = useState<ContratosResumoRepresentacao | null>(null);
  const {
    items,
    count,
    page,
    pageSize,
    totalPages,
    search,
    setSearch,
    filters,
    setFilter,
    setPage,
    setPageSize,
    loading,
    error,
    reload,
  } = usePaginatedList<ContratoRepresentacao>({
    fetchPage: contratosRepresentacaoService.listPaginated,
  });

  useEffect(() => {
    contratosRepresentacaoService
      .resumo()
      .then(setResumo)
      .catch(() => setResumo(null));
  }, []);

  return (
    <ListPageShell
      title="Contratos de Representação"
      description="Contratos profissionais por representada: objeto, território, exclusividade, comissão, vigência, documento assinado e rastreabilidade com comissões e NFS-e."
      onAdd={() => navigate('/representacao/contratos/novo')}
      addLabel="Novo contrato"
      searchValue={search}
      onSearch={setSearch}
      loading={loading}
      error={error ? 'Não foi possível carregar os contratos.' : null}
      onRetry={() => void reload()}
      empty={!loading && items.length === 0}
      emptyTitle="Nenhum contrato de representação cadastrado."
      emptyActionLabel="Novo contrato"
      onEmptyAction={() => navigate('/representacao/contratos/novo')}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
      summary={
        resumo ? (
          <div className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
            <KpiCard
              icon={<FileSignature className="h-4 w-4" />}
              label="Contratos vigentes"
              value={String(resumo.contratos_vigentes)}
              detail={`${resumo.contratos_total} no total · ${resumo.exclusivos} exclusivo(s)`}
            />
            <KpiCard
              icon={<HandCoins className="h-4 w-4" />}
              label={`Comissão do mês (${resumo.competencia_mes})`}
              value={formatCurrency(resumo.comissao_mes)}
              detail="Fechamentos da competência"
            />
            <KpiCard
              icon={<Wallet className="h-4 w-4" />}
              label="A receber"
              value={formatCurrency(resumo.a_receber)}
              detail={
                Number(resumo.vencido) > 0
                  ? `Vencido: ${formatCurrency(resumo.vencido)}`
                  : 'Sem valor vencido'
              }
            />
            <KpiCard
              icon={<CalendarClock className="h-4 w-4" />}
              label="Próximo pagamento"
              value={formatData(resumo.proximo_pagamento)}
              detail={
                resumo.dias_pagamento.length
                  ? `Dia(s) de pagamento: ${resumo.dias_pagamento.join(', ')}`
                  : 'Sem dia fixo nas versões vigentes'
              }
            />
            <KpiCard
              icon={<AlertTriangle className="h-4 w-4" />}
              label="Vencendo em 90 dias"
              value={String(resumo.vencendo_90_dias)}
              detail="Versões vigentes perto do fim"
            />
          </div>
        ) : undefined
      }
      filters={(
      <div className="mb-4 grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3 items-end">
        <div>
          <span className="text-xs font-medium text-muted-foreground">Filtrar por Empresa Representada</span>
          <RepresentadaSearchSelect
            valueId={selectedRepresentada?.id ?? null}
            selectedRepresentada={selectedRepresentada}
            showShortcutAction={false}
            placeholder="Buscar empresa representada..."
            onSelect={(r) => {
              setSelectedRepresentada(r);
              setFilter('representada', String(r.id));
            }}
            onClear={() => {
              setSelectedRepresentada(null);
              setFilter('representada', '');
            }}
          />
        </div>
        <div className="md:col-span-1 lg:col-span-2">
          <FilterBar
            filters={[
              {
                key: 'status',
                label: 'Status',
                value: filters.status ?? '',
                options: STATUS_OPTIONS,
              },
            ]}
            onChange={(key, value) => setFilter(key, value)}
          />
        </div>
      </div>
      )}
    >
          <DataTable>
            <thead>
              <tr>
                <th>Contrato</th>
                <th>Representada</th>
                <th>Objeto / Território</th>
                <th>Comissão</th>
                <th>Vigência</th>
                <th>Status</th>
                <th className="w-24">Ações</th>
              </tr>
            </thead>
            <tbody>
              {items.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <div className="font-mono text-xs font-medium">{c.numero}</div>
                      <div className="font-medium">{c.titulo}</div>
                      <div className="text-xs text-muted-foreground">
                        {c.empresa_nome}
                        {c.total_anexos ? ` · ${c.total_anexos} anexo(s)` : ' · sem anexo'}
                      </div>
                    </td>
                    <td>
                      <div>{c.representada_nome}</div>
                      {c.representada_cnpj ? (
                        <div className="text-xs font-mono text-muted-foreground">{c.representada_cnpj}</div>
                      ) : null}
                    </td>
                    <td>
                      <div className="max-w-xs truncate">{c.objeto || '—'}</div>
                      <div className="text-xs text-muted-foreground">
                        {c.territorio_automatico || c.territorio || 'Território não informado'}
                        {c.ufs_atendidas?.length ? ` (${c.ufs_atendidas.join(', ')})` : ''}
                        {c.exclusividade ? ' · exclusivo' : ''}
                      </div>
                    </td>
                    <td>
                      {c.versao_vigente ? (
                        <>
                          <div className="font-semibold">
                            {c.versao_vigente.aliquota_comissao_padrao
                              ? `${Number(c.versao_vigente.aliquota_comissao_padrao).toLocaleString('pt-BR')}%`
                              : 'Por faixas'}
                          </div>
                          <div className="text-xs text-muted-foreground">
                            {c.versao_vigente.dia_fixo_pagamento
                              ? `Pagamento dia ${c.versao_vigente.dia_fixo_pagamento}`
                              : 'Pagamento conforme regra'}
                          </div>
                        </>
                      ) : (
                        <span className="text-muted-foreground">Sem versão vigente</span>
                      )}
                    </td>
                    <td>
                      {c.versao_vigente ? (
                        <>
                          <div>
                            v{c.versao_vigente.versao} · {formatData(c.versao_vigente.vigencia_inicio)}
                          </div>
                          <div className="text-xs text-muted-foreground">
                            até {c.versao_vigente.vigencia_fim ? formatData(c.versao_vigente.vigencia_fim) : 'em aberto'}
                            {c.renovacao_automatica
                              ? ` · renovação ${c.renovacao_prazo_meses ?? ''}m`
                              : ''}
                          </div>
                        </>
                      ) : (
                        <span className="text-muted-foreground">
                          {c.total_versoes ?? 0} versão(ões)
                        </span>
                      )}
                    </td>
                    <td>
                      <StatusBadge status={c.status_label || c.status} />
                    </td>
                    <td>
                      <div className="flex gap-1">
                        <button
                          type="button"
                          onClick={() => navigate(`/representacao/contratos/${c.id}`)}
                          className="erp-btn-ghost erp-btn-sm"
                          title="Abrir contrato"
                          aria-label={`Abrir contrato ${c.numero}`}
                        >
                          <Eye className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => navigate(`/representacao/contratos/${c.id}/excluir`, { state: { voltar: '/representacao/contratos' } })}
                          className="erp-btn-ghost erp-btn-sm text-destructive"
                          title="Excluir"
                          aria-label={`Excluir contrato ${c.numero}`}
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

export default ContratosListPage;
