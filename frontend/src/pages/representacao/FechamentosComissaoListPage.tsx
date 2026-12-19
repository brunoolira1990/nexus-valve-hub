import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Calculator,
  CheckCircle2,
  Eye,
  FileSpreadsheet,
  Loader2,
  Play,
  RefreshCw,
} from 'lucide-react';
import { toast } from 'sonner';
import { Badge, NexusButton, NexusCard } from '@/components/nexus';
import { PageHeader } from '@/components/PageHeader';
import { PaginationControls } from '@/components/list/PaginationControls';
import {
  EmpresaRepresentacaoSelect,
  RepresentadaSearchSelect,
} from '@/components/representacao/RepresentacaoEntitySelects';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { apiErrorMessage } from '@/services/api/config';
import {
  fechamentosComissaoService,
  lancamentosComissaoService,
} from '@/services/api/representacao';
import type { Empresa } from '@/types';
import type {
  EmpresaRepresentada,
  FechamentoComissao,
  LancamentoComissao,
  PreviaFechamentoComissao,
  StatusFechamentoComissao,
} from '@/types/representacao';

const STATUS_FECHAMENTO_BADGE: Record<
  StatusFechamentoComissao,
  { label: string; variant: 'default' | 'success' | 'warning' | 'danger' | 'info' | 'neutral' }
> = {
  PREVIA: { label: 'Prévia', variant: 'neutral' },
  EM_CONFERENCIA: { label: 'Em conferência', variant: 'info' },
  APROVADO_INTERNO: { label: 'Aprovado interno', variant: 'info' },
  ENVIADO_REPRESENTADA: { label: 'Enviado representada', variant: 'warning' },
  CONTESTADO: { label: 'Contestado', variant: 'danger' },
  FECHADO: { label: 'Fechado (congelado)', variant: 'success' },
  REABERTO: { label: 'Reaberto', variant: 'warning' },
  CANCELADO: { label: 'Cancelado', variant: 'danger' },
};

function formatCurrency(val?: string | number | null): string {
  const n = Number(val ?? 0);
  if (Number.isNaN(n)) return 'R$ 0,00';
  return n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

export default function FechamentosComissaoListPage() {
  const navigate = useNavigate();
  const [aba, setAba] = useState<'fechamentos' | 'lancamentos'>('fechamentos');

  const hoje = new Date();
  const inicioMes = new Date(hoje.getFullYear(), hoje.getMonth(), 1).toISOString().slice(0, 10);
  const fimMes = new Date(hoje.getFullYear(), hoje.getMonth() + 1, 0).toISOString().slice(0, 10);

  const [empresaSel, setEmpresaSel] = useState<Empresa | null>(null);
  const [representadaSel, setRepresentadaSel] = useState<EmpresaRepresentada | null>(null);
  const [compInicio, setCompInicio] = useState(inicioMes);
  const [compFim, setCompFim] = useState(fimMes);
  const [simulando, setSimulando] = useState(false);
  const [criando, setCriando] = useState(false);
  const [apurando, setApurando] = useState(false);
  const [previa, setPrevia] = useState<PreviaFechamentoComissao | null>(null);
  const [memoriaAbertaId, setMemoriaAbertaId] = useState<number | null>(null);

  const listFechamentos = usePaginatedList<FechamentoComissao>({
    fetchPage: fechamentosComissaoService.listPaginated,
    initialPageSize: 20,
    initialFilters: { status: '' },
  });

  const listLancamentos = usePaginatedList<LancamentoComissao>({
    fetchPage: lancamentosComissaoService.listPaginated,
    initialPageSize: 20,
    initialFilters: { status: '', tipo_lancamento: '' },
  });

  const handleSimularPrevia = async () => {
    if (!representadaSel) {
      toast.error('Selecione uma empresa representada para simular a prévia.');
      return;
    }
    setSimulando(true);
    try {
      const res = await fechamentosComissaoService.previa({
        empresa: empresaSel?.id ?? null,
        representada: representadaSel.id,
        competencia_inicio: compInicio,
        competencia_fim: compFim,
      });
      setPrevia(res);
      toast.success(
        `Prévia calculada: ${res.totais.quantidade_itens} item(ns), líquido ${formatCurrency(res.totais.valor_liquido_comissao)}.`,
      );
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSimulando(false);
    }
  };

  const handleCriarFechamento = async () => {
    if (!representadaSel) {
      toast.error('Selecione uma empresa representada para gerar o fechamento.');
      return;
    }
    setCriando(true);
    try {
      const fech = await fechamentosComissaoService.create({
        empresa: empresaSel?.id ?? null,
        representada: representadaSel.id,
        competencia_inicio: compInicio,
        competencia_fim: compFim,
      });
      toast.success(`Fechamento ${fech.numero} criado em prévia.`);
      setPrevia(null);
      navigate(`/representacao/fechamentos/${fech.id}`);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setCriando(false);
    }
  };

  const handleApurarPeriodo = async () => {
    if (!representadaSel) {
      toast.error('Selecione uma empresa representada para apurar lançamentos.');
      return;
    }
    setApurando(true);
    try {
      const res = await lancamentosComissaoService.apurarPeriodo({
        empresa: empresaSel?.id ?? null,
        representada: representadaSel.id,
        competencia_inicio: compInicio,
        competencia_fim: compFim,
      });
      toast.success(
        `Apuração concluída: ${res.criados_count} novo(s), ${res.existentes_count} já apurado(s) (idempotente).`,
      );
      listLancamentos.reload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setApurando(false);
    }
  };

  const handleAprovarRevisao = async (lanc: LancamentoComissao) => {
    try {
      await lancamentosComissaoService.aprovarRevisao(lanc.id, 'Aprovado na conferência');
      toast.success(`Lançamento #${lanc.id} liberado para fechamento.`);
      listLancamentos.reload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Comissões e Fechamentos Periódicos"
        description="Apuração idempotente de comissões por regras contratuais vigentes, prévia auditável, fechamento com snapshot imutável e exportação PDF/XLSX."
        actions={
          <NexusButton
            variant="outline"
            onClick={() => {
              listFechamentos.reload();
              listLancamentos.reload();
            }}
          >
            <RefreshCw className="mr-2 h-4 w-4" />
            Atualizar
          </NexusButton>
        }
      />

      {/* Bloco de Apuração / Prévia / Novo Fechamento */}
      <NexusCard
        title="Apuração e Novo Fechamento por Competência"
        subtitle="Aplica as regras da versão contratual vigente (base, flags, faixas e fato gerador) sem recalcular fechamentos encerrados."
      >
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-1.5">
            <Label>Empresa Representante (opcional)</Label>
            <EmpresaRepresentacaoSelect
              valueId={empresaSel?.id ?? null}
              selectedEmpresa={empresaSel}
              onSelect={setEmpresaSel}
              onClear={() => setEmpresaSel(null)}
            />
          </div>
          <div className="space-y-1.5">
            <Label>Empresa Representada</Label>
            <RepresentadaSearchSelect
              valueId={representadaSel?.id ?? null}
              selectedRepresentada={representadaSel}
              onSelect={setRepresentadaSel}
              onClear={() => setRepresentadaSel(null)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="comp-inicio">Competência Início</Label>
            <Input
              id="comp-inicio"
              type="date"
              value={compInicio}
              onChange={(e) => setCompInicio(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="comp-fim">Competência Fim</Label>
            <Input
              id="comp-fim"
              type="date"
              value={compFim}
              onChange={(e) => setCompFim(e.target.value)}
            />
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          <NexusButton variant="outline" onClick={handleSimularPrevia} disabled={simulando}>
            {simulando ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <Calculator className="mr-2 h-4 w-4" />
            )}
            Simular Prévia
          </NexusButton>
          <NexusButton onClick={handleCriarFechamento} disabled={criando}>
            {criando ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <FileSpreadsheet className="mr-2 h-4 w-4" />
            )}
            Criar Fechamento
          </NexusButton>
          <NexusButton variant="secondary" onClick={handleApurarPeriodo} disabled={apurando}>
            {apurando ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <Play className="mr-2 h-4 w-4" />
            )}
            Apenas Apurar Lançamentos
          </NexusButton>
        </div>

        {previa && (
          <div className="mt-4 rounded-lg border border-primary/30 bg-primary/5 p-4 space-y-3 text-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="font-semibold text-foreground">
                  Prévia — {previa.representada_nome} ({previa.competencia_inicio} a{' '}
                  {previa.competencia_fim})
                </div>
                <div className="text-xs text-muted-foreground">
                  Tomador NFS-e (contratual):{' '}
                  <span className="font-medium text-foreground">
                    {String(previa.tomador_nfse?.razao_social || '—')}
                  </span>
                  {previa.data_vencimento_prevista
                    ? ` · Vencimento previsto: ${previa.data_vencimento_prevista}`
                    : ''}
                </div>
              </div>
              <Badge variant="info">{previa.totais.quantidade_itens} item(ns)</Badge>
            </div>
            <div className="grid grid-cols-2 gap-2 md:grid-cols-5 text-xs">
              <div className="rounded border border-border bg-card p-2">
                <div className="text-muted-foreground">Base Total</div>
                <div className="font-semibold">{formatCurrency(previa.totais.total_base_calculo)}</div>
              </div>
              <div className="rounded border border-border bg-card p-2">
                <div className="text-muted-foreground">Créditos</div>
                <div className="font-semibold text-success-soft-foreground">
                  {formatCurrency(previa.totais.total_creditos)}
                </div>
              </div>
              <div className="rounded border border-border bg-card p-2">
                <div className="text-muted-foreground">Estornos Fiscais</div>
                <div className="font-semibold text-destructive">
                  {formatCurrency(previa.totais.total_estornos_fiscais)}
                </div>
              </div>
              <div className="rounded border border-border bg-card p-2">
                <div className="text-muted-foreground">Ajustes Comerciais</div>
                <div className="font-semibold">
                  {formatCurrency(previa.totais.total_ajustes_comerciais)}
                </div>
              </div>
              <div className="rounded border border-border bg-card p-2">
                <div className="text-muted-foreground">Líquido Comissão</div>
                <div className="font-bold text-foreground">
                  {formatCurrency(previa.totais.valor_liquido_comissao)}
                </div>
              </div>
            </div>
          </div>
        )}
      </NexusCard>

      {/* Alternador Fechamentos vs Lançamentos */}
      <div className="flex flex-wrap gap-2 border-b border-border pb-3">
        <NexusButton
          variant={aba === 'fechamentos' ? 'default' : 'outline'}
          onClick={() => setAba('fechamentos')}
        >
          Fechamentos Periódicos ({listFechamentos.count})
        </NexusButton>
        <NexusButton
          variant={aba === 'lancamentos' ? 'default' : 'outline'}
          onClick={() => setAba('lancamentos')}
        >
          Lançamentos de Comissão ({listLancamentos.count})
        </NexusButton>
      </div>

      {aba === 'fechamentos' && (
        <NexusCard title="Fechamentos Registrados">
          <div className="mb-4 grid grid-cols-1 gap-3 md:grid-cols-3">
            <Input
              placeholder="Buscar por número FC-… ou representada…"
              value={listFechamentos.search}
              onChange={(e) => listFechamentos.setSearch(e.target.value)}
            />
            <select
              aria-label="Filtrar status do fechamento"
              className="h-10 rounded-md border border-input bg-background px-3 text-sm"
              value={String(listFechamentos.filters.status ?? '')}
              onChange={(e) => listFechamentos.setFilter('status', e.target.value)}
            >
              <option value="">Status: Todos</option>
              <option value="PREVIA">Prévia</option>
              <option value="EM_CONFERENCIA">Em conferência</option>
              <option value="APROVADO_INTERNO">Aprovado interno</option>
              <option value="ENVIADO_REPRESENTADA">Enviado à representada</option>
              <option value="CONTESTADO">Contestado</option>
              <option value="FECHADO">Fechado (congelado)</option>
              <option value="REABERTO">Reaberto</option>
              <option value="CANCELADO">Cancelado</option>
            </select>
          </div>

          {listFechamentos.loading ? (
            <div className="py-8 text-center text-sm text-muted-foreground">
              Carregando fechamentos…
            </div>
          ) : listFechamentos.items.length === 0 ? (
            <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
              Nenhum fechamento periódico encontrado.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left text-xs uppercase text-muted-foreground">
                    <th className="py-2 pr-3">Fechamento</th>
                    <th className="py-2 pr-3">Representada</th>
                    <th className="py-2 pr-3">Competência</th>
                    <th className="py-2 pr-3 text-right">Itens / Líquido</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 text-right">Ações</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {listFechamentos.items.map((f) => {
                    const st = STATUS_FECHAMENTO_BADGE[f.status] ?? {
                      label: f.status,
                      variant: 'neutral' as const,
                    };
                    return (
                      <tr key={f.id} className="hover:bg-muted/30">
                        <td className="py-3 pr-3 font-medium">
                          {f.numero}{' '}
                          <span className="text-xs text-muted-foreground">v{f.versao_fechamento}</span>
                        </td>
                        <td className="py-3 pr-3">{f.representada_nome}</td>
                        <td className="py-3 pr-3 text-xs">
                          {f.competencia_inicio} a {f.competencia_fim}
                        </td>
                        <td className="py-3 pr-3 text-right">
                          <div className="font-semibold">
                            {formatCurrency(f.valor_liquido_comissao)}
                          </div>
                          <div className="text-xs text-muted-foreground">
                            {f.quantidade_itens} item(ns)
                          </div>
                        </td>
                        <td className="py-3 pr-3">
                          <Badge variant={st.variant}>{st.label}</Badge>
                        </td>
                        <td className="py-3 text-right">
                          <NexusButton
                            size="sm"
                            variant="outline"
                            onClick={() => navigate(`/representacao/fechamentos/${f.id}`)}
                          >
                            <Eye className="mr-1.5 h-3.5 w-3.5" />
                            Abrir
                          </NexusButton>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          <div className="mt-4">
            <PaginationControls
              page={listFechamentos.page}
              pageSize={listFechamentos.pageSize}
              count={listFechamentos.count}
              totalPages={listFechamentos.totalPages}
              onPageChange={listFechamentos.setPage}
              onPageSizeChange={listFechamentos.setPageSize}
            />
          </div>
        </NexusCard>
      )}

      {aba === 'lancamentos' && (
        <NexusCard
          title="Lançamentos Individuais de Comissão"
          subtitle="Clique em Memória para auditar a fórmula, flags contratuais, faixas e chave de idempotência."
        >
          {listLancamentos.loading ? (
            <div className="py-8 text-center text-sm text-muted-foreground">
              Carregando lançamentos…
            </div>
          ) : listLancamentos.items.length === 0 ? (
            <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
              Nenhum lançamento de comissão apurado ainda.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left text-xs uppercase text-muted-foreground">
                    <th className="py-2 pr-3">Data / Tipo</th>
                    <th className="py-2 pr-3">Representada / Ref.</th>
                    <th className="py-2 pr-3 text-right">Base / Alíq.</th>
                    <th className="py-2 pr-3 text-right">Comissão</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 text-right">Ações</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {listLancamentos.items.map((l) => (
                    <tr key={l.id}>
                      <td className="py-2.5 pr-3">
                        <div className="font-medium">{l.tipo_lancamento_label}</div>
                        <div className="text-xs text-muted-foreground">
                          {l.competencia_referencia} · #{l.id}
                        </div>
                      </td>
                      <td className="py-2.5 pr-3 text-xs">
                        <div className="font-medium text-foreground">{l.representada_nome}</div>
                        <div className="text-muted-foreground">
                          {l.documento_numero ? `NF ${l.documento_numero}` : '—'}{' '}
                          {l.pedido_numero ? `· ${l.pedido_numero}` : ''}
                        </div>
                      </td>
                      <td className="py-2.5 pr-3 text-right text-xs">
                        <div>{formatCurrency(l.valor_base_calculo)}</div>
                        <div className="text-muted-foreground">{l.aliquota_aplicada}%</div>
                      </td>
                      <td className="py-2.5 pr-3 text-right font-semibold">
                        <span className={l.sinal < 0 ? 'text-destructive' : 'text-success-soft-foreground'}>
                          {formatCurrency(l.valor_comissao)}
                        </span>
                      </td>
                      <td className="py-2.5 pr-3">
                        <Badge
                          variant={
                            l.status === 'FECHADO'
                              ? 'success'
                              : l.status === 'AGUARDANDO_REVISAO'
                                ? 'warning'
                                : 'neutral'
                          }
                        >
                          {l.status_label}
                        </Badge>
                      </td>
                      <td className="py-2.5 text-right">
                        <div className="flex justify-end gap-1">
                          {l.status === 'AGUARDANDO_REVISAO' && (
                            <NexusButton
                              size="sm"
                              variant="success"
                              onClick={() => handleAprovarRevisao(l)}
                            >
                              <CheckCircle2 className="mr-1 h-3.5 w-3.5" />
                              Liberar
                            </NexusButton>
                          )}
                          <NexusButton
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              setMemoriaAbertaId((cur) => (cur === l.id ? null : l.id))
                            }
                          >
                            Memória
                          </NexusButton>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {memoriaAbertaId && (
            <div className="mt-4 rounded-lg border border-border bg-muted/20 p-3">
              <div className="mb-1 text-xs font-semibold">
                Memória de Cálculo — Lançamento #{memoriaAbertaId}
              </div>
              <pre className="max-h-64 overflow-auto text-xs font-mono">
                {JSON.stringify(
                  listLancamentos.items.find((x) => x.id === memoriaAbertaId)?.memoria_calculo_json ?? {},
                  null,
                  2,
                )}
              </pre>
            </div>
          )}

          <div className="mt-4">
            <PaginationControls
              page={listLancamentos.page}
              pageSize={listLancamentos.pageSize}
              count={listLancamentos.count}
              totalPages={listLancamentos.totalPages}
              onPageChange={listLancamentos.setPage}
              onPageSizeChange={listLancamentos.setPageSize}
            />
          </div>
        </NexusCard>
      )}
    </div>
  );
}
