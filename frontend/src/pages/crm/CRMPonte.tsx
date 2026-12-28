import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  CalendarClock,
  FileText,
  Filter,
  KanbanSquare,
  RefreshCw,
  ShoppingCart,
  Target,
  TrendingUp,
  UserPlus,
  UsersRound,
} from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { NexusCard } from '@/components/nexus/NexusCard';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { crmService, type CrmConversao,
  CrmDashboardResponse } from '@/services/api/crm';

const formatBrl = (valor: number) =>
  `R$ ${Number(valor || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2 })}`;

const formatPct = (valor: number | undefined) =>
  `${Number(valor || 0).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;

const formatDataHora = (iso: string | null | undefined) => {
  if (!iso) return 'Sem data';
  const dt = new Date(iso.length === 10 ? `${iso}T12:00:00` : iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
};

function Kpi({
  icon,
  label,
  value,
  detail,
  tone,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  detail?: string;
  tone?: 'erro' | 'alerta' | 'positivo';
}) {
  const cor =
    tone === 'erro'
      ? 'text-destructive'
      : tone === 'alerta'
        ? 'text-warning'
        : tone === 'positivo'
          ? 'text-success'
          : 'text-foreground';
  return (
    <NexusCard className="p-4">
      <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
        {icon}
        {label}
      </div>
      <div className={`mt-2 text-2xl font-bold tabular-nums ${cor}`}>{value}</div>
      {detail ? <div className="mt-1 text-xs text-muted-foreground">{detail}</div> : null}
    </NexusCard>
  );
}

/**
 * Ponte CRM↔Comercial (Onda 2, Módulo 8) — página dedicada (breadcrumb
 * via shell, sem modal): funil com taxas de conversão, origem do lead
 * reportável, follow-ups ligados à proposta e conversões recentes
 * clicáveis (lead → oportunidade → proposta → pedido).
 */
const CRMPonte = () => {
  const navigate = useNavigate();
  const [dashboard, setDashboard] = useState<CrmDashboardResponse | null>(null);
  const [conversoes, setConversoes] = useState<CrmConversao[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const carregar = useCallback(() => {
    setLoading(true);
    setError(null);
    if (typeof crmService.conversoes?.listPaginated === 'function') {
      crmService.conversoes
        .listPaginated({ page_size: 15 })
        .then((data) => setConversoes(data.results ?? []))
        .catch(() => setConversoes([]));
    }
    crmService.dashboard
      .get()
      .then((data) => setDashboard(data))
      .catch(() => {
        setDashboard(null);
        setError('Não foi possível carregar os indicadores da ponte entre relacionamento com clientes e comercial.');
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    carregar();
  }, [carregar]);

  const kpis = dashboard?.kpis;
  const funil = dashboard?.funil_conversao ?? [];
  const taxas = dashboard?.taxas_conversao;
  const porOrigem = dashboard?.por_origem ?? [];
  const followups = dashboard?.followups_proposta;
  const maxFunil = Math.max(1, ...funil.map((step) => step.quantidade));
  const maxOrigemPedidos = Math.max(1, ...porOrigem.map((o) => o.valor_pedidos));

  return (
    <div className="space-y-4">
      <PageHeader
        title="Interessados que viraram proposta"
        description="Conversão do interessado ao pedido: funil, origem, retorno de proposta e rastreabilidade."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              className="erp-btn-outline inline-flex items-center gap-1.5"
              onClick={() => navigate('/crm/leads')}
            >
              <UserPlus className="h-4 w-4" />
              <span>Interessados</span>
            </button>
            <button
              type="button"
              className="erp-btn-outline inline-flex items-center gap-1.5"
              onClick={() => navigate('/crm/oportunidades')}
            >
              <KanbanSquare className="h-4 w-4" />
              <span>Oportunidades</span>
            </button>
            <button
              type="button"
              className="erp-btn-outline inline-flex items-center gap-1.5"
              onClick={carregar}
              disabled={loading}
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              <span>Atualizar</span>
            </button>
          </div>
        }
      />

      {error ? (
        <NexusCard className="p-4">
          <p role="alert" className="text-sm text-destructive">{error}</p>
          <button type="button" className="erp-btn-outline mt-3" onClick={carregar}>
            Tentar novamente
          </button>
        </NexusCard>
      ) : null}

      {loading && !dashboard ? (
        <p role="status" className="p-4 text-sm text-muted-foreground">
          Carregando ponte entre relacionamento com clientes e comercial...
        </p>
      ) : null}

      {dashboard && kpis ? (
        <>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Kpi
              icon={<UsersRound className="h-4 w-4" />}
              label="Interessados → Oportunidade"
              value={formatPct(taxas?.lead_oportunidade)}
              detail={`${taxas?.leads_com_oportunidade ?? 0} de ${kpis.leads_total} interessados viraram oportunidade`}
            />
            <Kpi
              icon={<Target className="h-4 w-4" />}
              label="Oportunidade → Proposta"
              value={formatPct(taxas?.oportunidade_proposta)}
              detail={`${taxas?.oportunidades_com_proposta ?? 0} de ${kpis.oportunidades_total} oportunidades com proposta · ${formatBrl(kpis.valor_propostas_vinculadas)}`}
            />
            <Kpi
              icon={<ShoppingCart className="h-4 w-4" />}
              label="Proposta → Pedido"
              value={formatPct(taxas?.proposta_pedido)}
              detail={`${kpis.pedidos_derivados} pedidos derivados · ${formatBrl(kpis.valor_pedidos_derivados)}`}
              tone="positivo"
            />
            <Kpi
              icon={<CalendarClock className="h-4 w-4" />}
              label="Retorno de proposta"
              value={String(followups?.pendentes ?? 0)}
              detail={`${followups?.vencidos ?? 0} vencido(s) · ${followups?.hoje ?? 0} para hoje`}
              tone={(followups?.vencidos ?? 0) > 0 ? 'erro' : undefined}
            />
          </div>

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            <NexusCard className="p-4">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-foreground">
                <Filter className="h-4 w-4 text-primary" />
                Funil de conversão
              </h2>
              <div className="mt-4 space-y-3">
                {funil.map((step, index) => {
                  const anterior = index > 0 ? funil[index - 1] : null;
                  const taxaEtapa =
                    anterior && anterior.quantidade > 0
                      ? (step.quantidade / anterior.quantidade) * 100
                      : null;
                  return (
                    <div key={step.etapa}>
                      <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
                        <span className="font-medium text-foreground">{step.label}</span>
                        <span className="tabular-nums text-muted-foreground">
                          {step.quantidade}
                          {step.valor_total != null ? ` · ${formatBrl(step.valor_total)}` : ''}
                          {taxaEtapa != null ? ` · ${formatPct(taxaEtapa)} da etapa anterior` : ''}
                        </span>
                      </div>
                      <div className="mt-1 h-3 overflow-hidden rounded-full bg-muted">
                        <div
                          className="h-full rounded-full bg-primary transition-all"
                          style={{ width: `${Math.max(2, (step.quantidade / maxFunil) * 100)}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
              <p className="mt-4 text-xs text-muted-foreground">
                Valor em aberto no funil de vendas: {formatBrl(kpis.valor_pipeline_aberto)} ·
                receita ponderada {formatBrl(kpis.receita_ponderada)} · win rate{' '}
                {formatPct(kpis.taxa_conversao_ganho)}.
              </p>
            </NexusCard>

            <NexusCard className="p-4">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-foreground">
                <TrendingUp className="h-4 w-4 text-primary" />
                Origem do interessado
              </h2>
              {porOrigem.length === 0 ? (
                <p className="mt-4 text-sm text-muted-foreground">
                  Nenhum interessado com origem registrada ainda.
                </p>
              ) : (
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full min-w-[520px] text-sm">
                    <thead>
                      <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                        <th className="py-2 pr-3 font-medium">Origem</th>
                        <th className="py-2 pr-3 font-medium">Interessados</th>
                        <th className="py-2 pr-3 font-medium">Oportun.</th>
                        <th className="py-2 pr-3 font-medium">Propostas</th>
                        <th className="py-2 pr-3 font-medium">Pedidos</th>
                        <th className="py-2 font-medium">Valor em pedidos</th>
                      </tr>
                    </thead>
                    <tbody>
                      {porOrigem.map((origem) => (
                        <tr
                          key={origem.origem || 'sem-origem'}
                          className="cursor-pointer border-b border-border/60 last:border-0 hover:bg-muted/40"
                          onClick={() =>
                            navigate(
                              origem.origem
                                ? `/crm/leads?origem=${encodeURIComponent(origem.origem)}`
                                : '/crm/leads',
                            )
                          }
                          title="Ver interessados desta origem"
                        >
                          <td className="py-2.5 pr-3 font-medium text-foreground">
                            {origem.label}
                            <span className="mt-1 block h-1.5 w-full max-w-[140px] overflow-hidden rounded-full bg-muted">
                              <span
                                className="block h-full rounded-full bg-primary"
                                style={{
                                  width: `${Math.max(2, (origem.valor_pedidos / maxOrigemPedidos) * 100)}%`,
                                }}
                              />
                            </span>
                          </td>
                          <td className="py-2.5 pr-3 tabular-nums">{origem.leads}</td>
                          <td className="py-2.5 pr-3 tabular-nums">{origem.oportunidades}</td>
                          <td className="py-2.5 pr-3 tabular-nums">{origem.propostas}</td>
                          <td className="py-2.5 pr-3 tabular-nums">
                            {origem.pedidos}
                            <span className="block text-xs text-muted-foreground">
                              {formatPct(origem.taxa_lead_pedido)} dos interessados
                            </span>
                          </td>
                          <td className="py-2.5 tabular-nums">{formatBrl(origem.valor_pedidos)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </NexusCard>
          </div>

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            <NexusCard className="p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="flex items-center gap-2 text-sm font-semibold text-foreground">
                  <CalendarClock className="h-4 w-4 text-primary" />
                  Retornos de proposta
                </h2>
                <Link
                  to="/crm/atividades?somente_proposta=1"
                  className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                >
                  Ver atividades <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
              {!followups || followups.proximos.length === 0 ? (
                <p className="mt-4 text-sm text-muted-foreground">
                  Nenhum retorno pendente ligado a proposta. Crie um em Atividades
                  informando a proposta, ou direto na tela da proposta.
                </p>
              ) : (
                <ul className="mt-3 divide-y divide-border/60">
                  {followups.proximos.map((item) => (
                    <li key={item.id}>
                      <Link
                        to={`/crm/atividades/${item.id}`}
                        className="flex flex-wrap items-center justify-between gap-2 py-2.5 hover:bg-muted/40"
                      >
                        <span className="min-w-0">
                          <span className="block truncate text-sm font-medium text-foreground">
                            {item.titulo}
                          </span>
                          <span className="block text-xs text-muted-foreground">
                            {item.proposta_numero ? `Proposta ${item.proposta_numero} · ` : ''}
                            {item.responsavel_nome || 'Sem responsável'} ·{' '}
                            {formatDataHora(item.agendada_para)}
                          </span>
                        </span>
                        <StatusBadge status={item.vencida ? 'Vencida' : 'Pendente'} />
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </NexusCard>

            <NexusCard className="p-4">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-foreground">
                <FileText className="h-4 w-4 text-primary" />
                Conversões recentes
              </h2>
              {conversoes.length === 0 ? (
                <p className="mt-4 text-sm text-muted-foreground">
                  Nenhuma conversão registrada ainda. Converta um interessado ou gere uma
                  proposta a partir de uma oportunidade.
                </p>
              ) : (
                <ul className="mt-3 divide-y divide-border/60">
                  {conversoes.map((conversao) => {
                    const destino = conversao.pedido_venda_id
                      ? `/pedidos-venda/${conversao.pedido_venda_id}`
                      : conversao.proposta_id
                        ? `/propostas/${conversao.proposta_id}`
                        : conversao.oportunidade_id
                          ? `/crm/oportunidades/${conversao.oportunidade_id}`
                          : conversao.lead_id
                            ? `/crm/leads/${conversao.lead_id}`
                            : '/crm/ponte';
                    const rotulo =
                      conversao.pedido_venda_numero ||
                      conversao.proposta_numero ||
                      conversao.oportunidade_titulo ||
                      conversao.lead_nome;
                    return (
                      <li key={conversao.id}>
                        <Link
                          to={destino}
                          className="flex flex-wrap items-center justify-between gap-2 py-2.5 hover:bg-muted/40"
                        >
                          <span className="min-w-0">
                            <span className="block truncate text-sm font-medium text-foreground">
                              {conversao.tipo_label}
                              {rotulo ? ` · ${rotulo}` : ''}
                            </span>
                            <span className="block text-xs text-muted-foreground">
                              {conversao.origem_lead_label
                                ? `Origem: ${conversao.origem_lead_label} · `
                                : ''}
                              {conversao.usuario_nome ? `Por ${conversao.usuario_nome} · ` : ''}
                              {formatDataHora(conversao.criado_em)}
                            </span>
                          </span>
                          <span className="tabular-nums text-sm text-muted-foreground">
                            {Number(conversao.valor || 0) > 0
                              ? formatBrl(Number(conversao.valor))
                              : ''}
                          </span>
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              )}
            </NexusCard>
          </div>
        </>
      ) : null}
    </div>
  );
};

export default CRMPonte;
