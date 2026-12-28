import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  CalendarCheck2,
  CalendarPlus,
  Clock3,
  ExternalLink,
  KanbanSquare,
  Plus,
  RefreshCw,
  TrendingUp,
  UserPlus,
  UsersRound,
} from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { NexusCard } from '@/components/nexus/NexusCard';
import { colaboradoresService } from '@/services/api/colaboradores';
import { crmService, type CrmDashboardResponse } from '@/services/api/crm';
import type { Colaborador } from '@/types';

const formatBrl = (valor: number) =>
  `R$ ${Number(valor || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2 })}`;

const formatDateShort = (iso: string | null | undefined) => {
  if (!iso) return 'Sem data';
  const dt = new Date(iso.length === 10 ? `${iso}T12:00:00` : iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toLocaleDateString('pt-BR');
};

const ALERTA_LABEL: Record<string, { label: string; tone: string }> = {
  ACAO_ATRASADA: { label: 'Ação atrasada', tone: 'bg-destructive/15 text-destructive' },
  PREVISAO_VENCIDA: { label: 'Previsão vencida', tone: 'bg-destructive/15 text-destructive' },
  ESTAGNADA: { label: 'Estagnada', tone: 'bg-warning-soft text-warning-soft-foreground ' },
  ACAO_HOJE: { label: 'Ação hoje', tone: 'bg-warning-soft text-warning-soft-foreground ' },
  SEM_PROXIMA_ACAO: { label: 'Sem próx. ação', tone: 'bg-muted text-muted-foreground' },
};

const CRM = () => {
  const navigate = useNavigate();
  const [colaboradores, setColaboradores] = useState<Colaborador[]>([]);
  const [responsavelId, setResponsavelId] = useState('');
  const [dashboard, setDashboard] = useState<CrmDashboardResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback((respId: string) => {
    const fetchDash = crmService.dashboard?.get;
    if (typeof fetchDash !== 'function') return;
    setLoading(true);
    setError(null);
    fetchDash({ responsavel_id: respId || undefined })
      .then((data) => setDashboard(data))
      .catch(() => {
        setDashboard(null);
        setError('Não foi possível carregar os indicadores do relacionamento com clientes.');
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    const fetchColabs = colaboradoresService?.getAll;
    if (typeof fetchColabs !== 'function') return;
    let active = true;
    fetchColabs({ ativo: true, limit: 100 })
      .then((rows) => {
        if (active) setColaboradores(Array.isArray(rows) ? rows : []);
      })
      .catch(() => {
        if (active) setColaboradores([]);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    loadDashboard(responsavelId);
  }, [responsavelId, loadDashboard]);

  const kpis = dashboard?.kpis;
  const funil = dashboard?.funil_conversao ?? [];
  const carteira = dashboard?.carteira_responsaveis ?? [];
  const motivosPerda = dashboard?.motivos_perda ?? [];
  const filaAtividades = dashboard?.fila_prioritaria?.atividades ?? [];
  const filaOportunidades = dashboard?.fila_prioritaria?.oportunidades ?? [];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Relacionamento com clientes"
        description="Central gerencial e cadência comercial: interessados, oportunidades, retornos e conversão."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              className="erp-btn-outline inline-flex items-center gap-1.5"
              onClick={() => navigate('/crm/leads/novo')}
            >
              <UserPlus className="h-4 w-4" />
              <span>Novo interessado</span>
            </button>
            <button
              type="button"
              className="erp-btn-primary inline-flex items-center gap-1.5"
              onClick={() => navigate('/crm/oportunidades/nova')}
            >
              <Plus className="h-4 w-4" />
              <span>Nova oportunidade</span>
            </button>
            <button
              type="button"
              className="erp-btn-outline inline-flex items-center gap-1.5"
              onClick={() => navigate('/crm/atividades/nova')}
            >
              <CalendarPlus className="h-4 w-4" />
              <span>Agendar tarefa</span>
            </button>
          </div>
        }
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Link to="/crm/leads" className="group">
          <NexusCard className="h-full transition-colors group-hover:border-primary/50">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="mb-3 inline-flex rounded-lg bg-primary/10 p-2 text-primary">
                  <UsersRound className="h-5 w-5" />
                </div>
                <h2 className="text-base font-semibold">Interessados</h2>
                <p className="mt-1 text-sm text-muted-foreground">Cadastre e qualifique novos interessados comerciais.</p>
                {kpis ? (
                  <p className="mt-2 text-xs font-medium text-primary tabular-nums">
                    {kpis.leads_novos} novo(s) · {kpis.leads_qualificando} qualificando · {kpis.leads_convertidos} convertido(s)
                  </p>
                ) : null}
              </div>
              <ArrowRight className="h-5 w-5 text-muted-foreground transition-transform group-hover:translate-x-1" />
            </div>
          </NexusCard>
        </Link>

        <Link to="/crm/oportunidades" className="group">
          <NexusCard className="h-full transition-colors group-hover:border-primary/50">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="mb-3 inline-flex rounded-lg bg-primary/10 p-2 text-primary">
                  <KanbanSquare className="h-5 w-5" />
                </div>
                <h2 className="text-base font-semibold">Oportunidades</h2>
                <p className="mt-1 text-sm text-muted-foreground">Acompanhe negociações, etapas, kanban e previsão de fechamento.</p>
                {kpis ? (
                  <p className="mt-2 text-xs font-medium text-primary tabular-nums">
                    {kpis.oportunidades_abertas} aberta(s) · {formatBrl(kpis.valor_pipeline_aberto)}
                  </p>
                ) : null}
              </div>
              <ArrowRight className="h-5 w-5 text-muted-foreground transition-transform group-hover:translate-x-1" />
            </div>
          </NexusCard>
        </Link>

        <Link to="/crm/atividades" className="group">
          <NexusCard className="h-full transition-colors group-hover:border-primary/50">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="mb-3 inline-flex rounded-lg bg-primary/10 p-2 text-primary">
                  <CalendarCheck2 className="h-5 w-5" />
                </div>
                <h2 className="text-base font-semibold">Atividades</h2>
                <p className="mt-1 text-sm text-muted-foreground">Gerencie ligações, retornos, visitas e tarefas ligadas a interessados e oportunidades.</p>
                {kpis ? (
                  <p className="mt-2 text-xs font-medium text-primary tabular-nums">
                    {kpis.atividades_pendentes} pendente(s) · {kpis.atividades_vencidas} vencida(s) · {kpis.atividades_hoje} hoje
                  </p>
                ) : null}
              </div>
              <ArrowRight className="h-5 w-5 text-muted-foreground transition-transform group-hover:translate-x-1" />
            </div>
          </NexusCard>
        </Link>
      </div>

      {typeof crmService.dashboard?.get === 'function' ? (
        <>
          <NexusCard>
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-2">
                <TrendingUp className="h-4 w-4 text-primary" />
                <h2 className="text-sm font-semibold text-foreground">Painel Executivo e Cadência Comercial</h2>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  aria-label="Filtrar painel por responsável"
                  className="erp-select h-9 text-xs sm:min-w-[13rem]"
                  value={responsavelId}
                  onChange={(event) => setResponsavelId(event.target.value)}
                >
                  <option value="">Toda a equipe comercial</option>
                  {colaboradores.map((colab) => (
                    <option key={colab.id} value={String(colab.id)}>
                      {colab.nome}
                    </option>
                  ))}
                </select>
                {responsavelId ? (
                  <button
                    type="button"
                    className="text-xs font-medium text-primary hover:underline"
                    onClick={() => setResponsavelId('')}
                  >
                    Ver equipe completa
                  </button>
                ) : null}
                <button
                  type="button"
                  className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                  onClick={() => loadDashboard(responsavelId)}
                  disabled={loading}
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  <span>{loading ? 'Atualizando...' : 'Atualizar'}</span>
                </button>
              </div>
            </div>
            {error ? <p role="alert" className="mt-3 text-xs text-destructive">{error}</p> : null}
          </NexusCard>

          {kpis ? (
            <>
              <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                <NexusCard className="p-3.5">
                  <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Vendas em andamento</span>
                  <span className="mt-1 block text-lg font-bold tabular-nums text-foreground">
                    {formatBrl(kpis.valor_pipeline_aberto)}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    {kpis.oportunidades_abertas} aberta(s) · {kpis.oportunidades_ganhas} ganha(s) · {kpis.oportunidades_perdidas} perdida(s)
                  </span>
                </NexusCard>
                <NexusCard className="p-3.5">
                  <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Receita ponderada</span>
                  <span className="mt-1 block text-lg font-bold tabular-nums text-primary">
                    {formatBrl(kpis.receita_ponderada)}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    Ganho: {formatBrl(kpis.valor_ganho)} · Win rate: {kpis.taxa_conversao_ganho}%
                  </span>
                </NexusCard>
                <NexusCard className="p-3.5">
                  <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Propostas → Pedidos</span>
                  <span className="mt-1 block text-lg font-bold tabular-nums text-foreground">
                    {kpis.propostas_vinculadas} → {kpis.pedidos_derivados}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    Pedidos: {formatBrl(kpis.valor_pedidos_derivados)}
                  </span>
                </NexusCard>
                <NexusCard className="p-3.5">
                  <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Cadência & Alertas</span>
                  <div className="mt-1 flex flex-wrap items-center gap-2">
                    <span className="text-lg font-bold tabular-nums text-destructive">
                      {kpis.atividades_vencidas}
                    </span>
                    <span className="text-xs text-muted-foreground">vencida(s) · {kpis.atividades_hoje} hoje</span>
                  </div>
                  <span className="text-xs text-muted-foreground">
                    {kpis.oportunidades_estagnadas} estagnada(s) · {kpis.oportunidades_sem_proxima_acao} sem próx. ação
                  </span>
                </NexusCard>
              </div>

              <NexusCard>
                <h2 className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Funil de Conversão (Interessados → Oportunidades → Propostas → Pedidos)
                </h2>
                <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                  {funil.map((step, index) => {
                    const prev = index > 0 ? funil[index - 1] : null;
                    const taxa =
                      prev && prev.quantidade > 0
                        ? Math.round((step.quantidade / prev.quantidade) * 1000) / 10
                        : null;
                    return (
                      <div
                        key={step.etapa}
                        className="rounded-lg border border-border bg-muted/15 p-3"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-foreground">{step.label}</span>
                          {taxa !== null ? (
                            <span className="rounded bg-primary/10 px-1.5 py-0.5 text-[10px] font-semibold text-primary tabular-nums">
                              {taxa}%
                            </span>
                          ) : null}
                        </div>
                        <div className="mt-1 text-2xl font-bold tabular-nums text-foreground">
                          {step.quantidade}
                        </div>
                        <div className="mt-0.5 text-xs tabular-nums text-muted-foreground">
                          {step.valor_total !== null ? formatBrl(step.valor_total) : `${kpis.leads_convertidos} convertido(s)`}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </NexusCard>

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <NexusCard>
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <div>
                      <h2 className="text-sm font-semibold text-foreground">Meu Dia · Pendências de Agenda</h2>
                      <p className="text-xs text-muted-foreground">
                        Atividades vencidas, agendadas para hoje e próximos retornos.
                      </p>
                    </div>
                    <button
                      type="button"
                      className="text-xs font-medium text-primary hover:underline"
                      onClick={() => navigate('/crm/atividades/nova')}
                    >
                      + Agendar
                    </button>
                  </div>

                  {filaAtividades.length === 0 ? (
                    <p className="text-sm text-muted-foreground">Nenhuma atividade pendente na fila prioritária.</p>
                  ) : (
                    <ul className="space-y-2">
                      {filaAtividades.map((atv) => (
                        <li
                          key={atv.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-muted/15 px-3 py-2 text-xs"
                        >
                          <div className="space-y-0.5">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <Link
                                to={`/crm/atividades/${atv.id}`}
                                className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
                              >
                                <span>{atv.titulo}</span>
                                <ExternalLink className="h-3 w-3" />
                              </Link>
                              {atv.urgencia === 'VENCIDA' ? (
                                <span className="rounded bg-destructive/15 px-1.5 py-0.5 text-[10px] font-semibold text-destructive">
                                  Vencida
                                </span>
                              ) : atv.urgencia === 'HOJE' ? (
                                <span className="rounded bg-warning-soft px-1.5 py-0.5 text-[10px] font-semibold text-warning-soft-foreground ">
                                  Hoje
                                </span>
                              ) : null}
                            </div>
                            <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
                              {atv.oportunidade_id ? (
                                <Link
                                  to={`/crm/oportunidades/${atv.oportunidade_id}`}
                                  className="hover:text-primary hover:underline"
                                >
                                  Opp: {atv.oportunidade_titulo}
                                </Link>
                              ) : null}
                              {atv.lead_id ? (
                                <Link
                                  to={`/crm/leads/${atv.lead_id}`}
                                  className="hover:text-primary hover:underline"
                                >
                                  Interessado: {atv.lead_nome}
                                </Link>
                              ) : null}
                              {atv.responsavel_nome ? <span>· {atv.responsavel_nome}</span> : null}
                            </div>
                          </div>
                          <span className="tabular-nums text-[11px] text-muted-foreground">
                            {formatDateShort(atv.agendada_para)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </NexusCard>

                <NexusCard>
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <div>
                      <h2 className="text-sm font-semibold text-foreground">Oportunidades Prioritárias</h2>
                      <p className="text-xs text-muted-foreground">
                        Negociações abertas estagnadas, com ação atrasada ou sem próxima ação.
                      </p>
                    </div>
                    <AlertTriangle className="h-4 w-4 text-warning-soft-foreground" />
                  </div>

                  {filaOportunidades.length === 0 ? (
                    <p className="text-sm text-muted-foreground">Nenhuma oportunidade em alerta no momento.</p>
                  ) : (
                    <ul className="space-y-2">
                      {filaOportunidades.map((opp) => (
                        <li
                          key={opp.id}
                          className="rounded-md border border-border bg-muted/15 px-3 py-2 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <Link
                              to={`/crm/oportunidades/${opp.id}`}
                              className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
                            >
                              <span>{opp.titulo}</span>
                              <ExternalLink className="h-3 w-3" />
                            </Link>
                            <span className="font-semibold tabular-nums text-foreground">
                              {formatBrl(opp.valor_estimado)}
                            </span>
                          </div>
                          <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
                            {opp.cliente_id ? (
                              <Link
                                to={`/crm/contas/${opp.cliente_id}`}
                                className="text-primary hover:underline"
                              >
                                {opp.cliente_nome}
                              </Link>
                            ) : opp.lead_id ? (
                              <Link
                                to={`/crm/leads/${opp.lead_id}`}
                                className="hover:text-primary hover:underline"
                              >
                                {opp.lead_nome}
                              </Link>
                            ) : null}
                            <span>· {opp.responsavel_nome}</span>
                            <span>· {opp.etapa}</span>
                          </div>
                          <div className="mt-1.5 flex flex-wrap gap-1">
                            {opp.alertas.map((codigo) => {
                              const cfg = ALERTA_LABEL[codigo] ?? {
                                label: codigo,
                                tone: 'bg-muted text-muted-foreground',
                              };
                              return (
                                <span
                                  key={codigo}
                                  className={`inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 text-[10px] font-semibold ${cfg.tone}`}
                                >
                                  {codigo === 'ESTAGNADA' ? <Clock3 className="h-2.5 w-2.5" /> : null}
                                  <span>
                                    {codigo === 'ESTAGNADA'
                                      ? `${cfg.label} (${opp.dias_sem_movimentacao}d)`
                                      : cfg.label}
                                  </span>
                                </span>
                              );
                            })}
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </NexusCard>
              </div>

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
                <NexusCard className="lg:col-span-2">
                  <h2 className="mb-3 text-sm font-semibold text-foreground">Carteira por Responsável</h2>
                  {carteira.length === 0 ? (
                    <p className="text-sm text-muted-foreground">Nenhuma carteira comercial registrada.</p>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead className="border-b border-border text-[11px] uppercase text-muted-foreground">
                          <tr>
                            <th className="py-2 pr-3">Responsável</th>
                            <th className="py-2 pr-3 text-right">Abertas</th>
                            <th className="py-2 pr-3 text-right">Ganhas</th>
                            <th className="py-2 pr-3 text-right">Vendas em andamento</th>
                            <th className="py-2 pr-3 text-right">Ponderado</th>
                            <th className="py-2 pr-3 text-right">Estag.</th>
                            <th className="py-2 text-right">Pend. agenda</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-border">
                          {carteira.map((row) => {
                            const idStr = row.responsavel_id ? String(row.responsavel_id) : '';
                            return (
                              <tr key={idStr || 'sem-resp'} className="hover:bg-muted/20">
                                <td className="py-2 pr-3 font-medium text-foreground">
                                  {idStr ? (
                                    <button
                                      type="button"
                                      onClick={() => setResponsavelId(responsavelId === idStr ? '' : idStr)}
                                      className="text-left text-primary hover:underline"
                                    >
                                      {row.responsavel_nome}
                                    </button>
                                  ) : (
                                    row.responsavel_nome
                                  )}
                                </td>
                                <td className="py-2 pr-3 text-right tabular-nums">{row.oportunidades_abertas}</td>
                                <td className="py-2 pr-3 text-right tabular-nums">{row.oportunidades_ganhas}</td>
                                <td className="py-2 pr-3 text-right tabular-nums">{formatBrl(row.valor_pipeline_aberto)}</td>
                                <td className="py-2 pr-3 text-right font-semibold tabular-nums text-primary">
                                  {formatBrl(row.receita_ponderada)}
                                </td>
                                <td className="py-2 pr-3 text-right tabular-nums">{row.estagnadas}</td>
                                <td className="py-2 text-right tabular-nums">{row.atividades_pendentes}</td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  )}
                </NexusCard>

                <NexusCard>
                  <h2 className="mb-3 text-sm font-semibold text-foreground">Motivos de Perda</h2>
                  {motivosPerda.length === 0 ? (
                    <p className="text-sm text-muted-foreground">Nenhuma oportunidade perdida registrada no recorte.</p>
                  ) : (
                    <ul className="space-y-2">
                      {motivosPerda.map((item) => (
                        <li
                          key={item.motivo}
                          className="flex items-center justify-between gap-2 rounded-md border border-border bg-muted/15 px-3 py-2 text-xs"
                        >
                          <div className="min-w-0">
                            <span className="block truncate font-medium text-foreground">{item.motivo}</span>
                            <span className="text-[11px] tabular-nums text-muted-foreground">
                              {formatBrl(item.valor_total)}
                            </span>
                          </div>
                          <span className="rounded-full bg-background px-2 py-0.5 text-[11px] font-bold tabular-nums text-foreground">
                            {item.quantidade}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </NexusCard>
              </div>
            </>
          ) : null}
        </>
      ) : null}
    </div>
  );
};

export default CRM;
