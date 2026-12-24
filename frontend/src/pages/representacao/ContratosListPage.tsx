import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  CalendarClock,
  Eye,
  FileSignature,
  HandCoins,
  Paperclip,
  Trash2,
  Wallet,
} from 'lucide-react';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { FilterBar } from '@/components/list/FilterBar';
import { DataTable } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { RepresentadaSearchSelect } from '@/components/representacao/RepresentacaoEntitySelects';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { formatCnpjDisplay } from '@/lib/cnpj';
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

const REGIOES_BRASIL: Record<string, string[]> = {
  Norte: ['AC', 'AM', 'AP', 'PA', 'RO', 'RR', 'TO'],
  Nordeste: ['AL', 'BA', 'CE', 'MA', 'PB', 'PE', 'PI', 'RN', 'SE'],
  'Centro-Oeste': ['DF', 'GO', 'MS', 'MT'],
  Sudeste: ['ES', 'MG', 'RJ', 'SP'],
  Sul: ['PR', 'RS', 'SC'],
};

/**
 * Resumo curto do território para a lista: país inteiro, região ou
 * poucas UFs nomeadas — nunca a lista gigante de siglas.
 */
export function resumoTerritorioContrato(
  contrato: Pick<
    ContratoRepresentacao,
    | 'estados_detalhe'
    | 'ufs_atendidas'
    | 'territorio_nacional'
    | 'pais_nome'
    | 'territorio_automatico'
    | 'territorio'
  >,
): string {
  const siglas = Array.from(
    new Set(
      (contrato.estados_detalhe?.map((e) => e.sigla) ??
        contrato.ufs_atendidas ??
        [])
        .map((s) => String(s || '').trim().toUpperCase())
        .filter(Boolean),
    ),
  ).sort();
  const pais = (contrato.pais_nome || '').trim();

  if (contrato.territorio_nacional || siglas.length >= 27) {
    return `${pais || 'Brasil'} · ${siglas.length || 27} UFs`;
  }
  if (siglas.length === 0) {
    return (
      (contrato.territorio_automatico || '').trim() ||
      (contrato.territorio || '').trim() ||
      'Território não informado'
    );
  }
  const regiao = Object.entries(REGIOES_BRASIL).find(
    ([, ufs]) =>
      ufs.length === siglas.length && ufs.every((uf) => siglas.includes(uf)),
  );
  if (regiao) return `Região ${regiao[0]} · ${siglas.length} UFs`;
  if (siglas.length <= 5) {
    const base = siglas.join(', ');
    return pais && pais !== 'Brasil' ? `${base} · ${pais}` : base;
  }
  return `${siglas.length} UFs · ${siglas.slice(0, 3).join(', ')}…`;
}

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
      <div className="mt-2 text-2xl font-bold tabular-nums text-foreground">{value}</div>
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
          <div className="col-span-full grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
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
      <div className="grid w-full grid-cols-1 items-end gap-3 md:grid-cols-2 lg:grid-cols-3">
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
          <DataTable className="min-w-[1080px] table-fixed">
            <colgroup>
              <col className="w-[29%]" />
              <col className="w-[19%]" />
              <col className="w-[17%]" />
              <col className="w-[10%]" />
              <col className="w-[14%]" />
              <col className="w-[11%]" />
              <col className="w-[72px]" />
            </colgroup>
            <thead>
              <tr>
                <th>Contrato</th>
                <th>Representada</th>
                <th>Território e objeto</th>
                <th>Comissão</th>
                <th>Vigência</th>
                <th>Status</th>
                <th>
                  <span className="sr-only">Ações</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {items.map((c) => (
                  <tr
                    key={c.id}
                    className="cursor-pointer"
                    title={`Abrir contrato ${c.numero}`}
                    onClick={() => navigate(`/representacao/contratos/${c.id}`)}
                  >
                    <td>
                      <div
                        className="line-clamp-2 font-semibold leading-snug text-foreground"
                        title={c.titulo}
                      >
                        {c.titulo}
                      </div>
                      <div className="mt-1 flex min-w-0 items-center gap-2 text-xs text-muted-foreground">
                        <span className="shrink-0 font-mono tabular-nums">{c.numero}</span>
                        {c.empresa_nome ? (
                          <span className="truncate" title={c.empresa_nome}>
                            · {c.empresa_nome}
                          </span>
                        ) : null}
                        {c.total_anexos ? (
                          <span
                            className="inline-flex shrink-0 items-center gap-1"
                            title={`${c.total_anexos} anexo(s)`}
                          >
                            <Paperclip className="h-3.5 w-3.5" />
                            {c.total_anexos}
                          </span>
                        ) : null}
                      </div>
                    </td>
                    <td>
                      <div className="line-clamp-2 font-medium leading-snug" title={c.representada_nome}>
                        {c.representada_nome}
                      </div>
                      {c.representada_cnpj ? (
                        <div className="mt-1 font-mono text-xs tabular-nums text-muted-foreground">
                          {formatCnpjDisplay(c.representada_cnpj)}
                        </div>
                      ) : null}
                    </td>
                    <td>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-medium">{resumoTerritorioContrato(c)}</span>
                        {c.exclusividade ? (
                          <span className="inline-flex items-center rounded-full bg-primary/10 px-2 py-0.5 text-[11px] font-semibold text-primary">
                            Exclusivo
                          </span>
                        ) : null}
                      </div>
                      {c.objeto ? (
                        <div
                          className="mt-1 line-clamp-1 text-xs text-muted-foreground"
                          title={c.objeto}
                        >
                          {c.objeto}
                        </div>
                      ) : null}
                    </td>
                    <td>
                      {c.versao_vigente ? (
                        <>
                          <div className="text-base font-bold tabular-nums text-foreground">
                            {c.versao_vigente.aliquota_comissao_padrao
                              ? `${Number(c.versao_vigente.aliquota_comissao_padrao).toLocaleString('pt-BR')}%`
                              : 'Por faixas'}
                          </div>
                          <div className="mt-0.5 text-xs text-muted-foreground">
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
                          <div className="whitespace-nowrap text-[13px] font-medium tabular-nums">
                            {formatData(c.versao_vigente.vigencia_inicio)}
                            {' → '}
                            {c.versao_vigente.vigencia_fim
                              ? formatData(c.versao_vigente.vigencia_fim)
                              : 'em aberto'}
                          </div>
                          <div className="mt-0.5 text-xs text-muted-foreground">
                            Versão {c.versao_vigente.versao}
                            {c.renovacao_automatica
                              ? ` · renovação automática${c.renovacao_prazo_meses ? ` (${c.renovacao_prazo_meses} meses)` : ''}`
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
                      <StatusBadge status={c.status_label || c.status} className="whitespace-nowrap" />
                    </td>
                    <td>
                      <div
                        className="flex justify-end gap-1"
                        onClick={(e) => e.stopPropagation()}
                      >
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
