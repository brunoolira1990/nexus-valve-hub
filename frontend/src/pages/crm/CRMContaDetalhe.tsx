import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Building2,
  CalendarClock,
  ExternalLink,
  FilePlus2,
  KanbanSquare,
  Mail,
  Phone,
  Star,
  Users,
} from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { NexusCard } from '@/components/nexus/NexusCard';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { crmService, type CrmConta360Resumo } from '@/services/api/crm';
import { calcularReceitaPonderada, classificarAtividadePendente } from '@/lib/crmPipeline';

const formatBrl = (valor: number) =>
  `R$ ${Number(valor || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2 })}`;

const mascararCnpj = (cnpj: string) => {
  const digitos = (cnpj || '').replace(/\D/g, '');
  if (digitos.length !== 14) return cnpj;
  return `${digitos.slice(0, 2)}.${digitos.slice(2, 5)}.${digitos.slice(5, 8)}/${digitos.slice(8, 12)}-${digitos.slice(12)}`;
};

const CATEGORIA_LABEL: Record<string, string> = {
  CRM: 'Relacionamento com clientes',
  ATIVIDADE: 'Retorno',
  PROPOSTA: 'Proposta',
  PEDIDO: 'Pedido',
  NFE: 'NF-e',
  CONVERSAO: 'Conversão',
};

const formatDateBr = (iso: string | null | undefined) => {
  if (!iso) return '—';
  const limpa = iso.slice(0, 10);
  const dt = new Date(`${limpa}T12:00:00`);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toLocaleDateString('pt-BR');
};

const CRMContaDetalhe = () => {
  const navigate = useNavigate();
  const { clienteId } = useParams<{ clienteId: string }>();
  const idValido = Boolean(
    clienteId && /^[1-9]\d*$/.test(clienteId) && Number.isSafeInteger(Number(clienteId)),
  );

  const [resumo, setResumo] = useState<CrmConta360Resumo | null>(null);
  const [loading, setLoading] = useState(idValido);
  const [loadError, setLoadError] = useState<string | null>(
    idValido ? null : 'Identificador de conta/cliente inválido.',
  );
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!idValido || !clienteId) {
      setResumo(null);
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    setLoadError(null);
    const id = Number(clienteId);
    const historicoPromise =
      typeof crmService.contas.historico === 'function'
        ? crmService.contas.historico(id, { limite: 60 }).catch(() => null)
        : Promise.resolve(null);
    Promise.all([crmService.contas.resumo(id), historicoPromise]).then(
      ([data, historico]) => {
        if (!active) return;
        setResumo(
          historico
            ? {
                ...data,
                nfes: historico.nfes,
                conversoes: historico.conversoes,
                historico_unificado: historico.eventos,
                resumo_comercial: {
                  ...data.resumo_comercial,
                  nfes_total: historico.resumo?.nfes_total,
                  valor_nfes: historico.resumo?.valor_nfes,
                  conversoes_total: historico.resumo?.conversoes_total,
                },
              }
            : data,
        );
        setLoading(false);
      },
      () => {
        if (!active) return;
        setLoadError('Não foi possível carregar a visão 360° da conta.');
        setLoading(false);
      },
    );
    return () => {
      active = false;
    };
  }, [clienteId, idValido, attempt]);

  if (loading) {
    return <p role="status" className="p-4 text-sm text-muted-foreground">Carregando Conta 360°...</p>;
  }

  if (loadError || !resumo) {
    return (
      <div className="space-y-4 p-4">
        <p role="alert" className="text-sm text-destructive">
          {loadError || 'Conta não encontrada.'}
        </p>
        <div className="flex flex-wrap gap-2">
          {idValido ? (
            <button type="button" className="erp-btn-outline" onClick={() => setAttempt((n) => n + 1)}>
              Tentar novamente
            </button>
          ) : null}
          <Link to="/crm/oportunidades" className="erp-btn-outline">
            Voltar para oportunidades
          </Link>
        </div>
      </div>
    );
  }

  const { cliente, resumo_comercial: kpi } = resumo;

  return (
    <div className="space-y-4">
      <PageHeader
        title={cliente.razao_social}
        description={
          [
            cliente.nome_fantasia ? `Fantasia: ${cliente.nome_fantasia}` : '',
            cliente.cnpj ? `CNPJ: ${mascararCnpj(cliente.cnpj)}` : '',
            cliente.cidade || cliente.uf ? `${cliente.cidade || ''}${cliente.uf ? `/${cliente.uf}` : ''}` : '',
          ]
            .filter(Boolean)
            .join(' · ') || 'Visão 360° comercial da conta no relacionamento com clientes.'
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link to="/crm/oportunidades" className="erp-btn-outline inline-flex items-center gap-1.5">
              <ArrowLeft className="h-4 w-4" />
              <span>Oportunidades</span>
            </Link>
            <button
              type="button"
              className="erp-btn-primary inline-flex items-center gap-1.5"
              onClick={() => navigate(`/crm/oportunidades/nova?cliente_id=${cliente.id}`)}
            >
              <KanbanSquare className="h-4 w-4" />
              <span>Nova oportunidade</span>
            </button>
          </div>
        }
      />

      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-border bg-muted/15 px-4 py-2.5 text-xs">
        <span className="inline-flex items-center gap-1.5 font-semibold text-foreground">
          <Building2 className="h-3.5 w-3.5 text-primary" />
          <span>Conta #{cliente.id}</span>
        </span>
        <StatusBadge status={cliente.bloqueado ? 'Bloqueado' : cliente.ativo ? 'Ativo' : 'Inativo'} />
        {cliente.contato_responsavel ? (
          <span className="text-muted-foreground">Contato principal: {cliente.contato_responsavel}</span>
        ) : null}
        {cliente.telefone ? (
          <span className="inline-flex items-center gap-1 text-muted-foreground">
            <Phone className="h-3 w-3" />
            <span>{cliente.telefone}</span>
          </span>
        ) : null}
        {cliente.email ? (
          <span className="inline-flex items-center gap-1 text-muted-foreground">
            <Mail className="h-3 w-3" />
            <span>{cliente.email}</span>
          </span>
        ) : null}
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <NexusCard className="p-3.5">
          <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Vendas em andamento</span>
          <span className="mt-1 block text-lg font-bold tabular-nums text-foreground">
            {formatBrl(kpi.valor_pipeline_aberto)}
          </span>
          <span className="text-xs text-muted-foreground">
            {kpi.oportunidades_abertas} aberta(s) · {kpi.oportunidades_ganhas} ganha(s) · {kpi.oportunidades_perdidas} perdida(s)
          </span>
        </NexusCard>
        <NexusCard className="p-3.5">
          <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Receita ponderada</span>
          <span className="mt-1 block text-lg font-bold tabular-nums text-primary">
            {formatBrl(kpi.receita_ponderada)}
          </span>
          <span className="text-xs text-muted-foreground">
            Ganho acumulado: {formatBrl(kpi.valor_ganho)}
          </span>
        </NexusCard>
        <NexusCard className="p-3.5">
          <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Propostas & Pedidos</span>
          <span className="mt-1 block text-lg font-bold tabular-nums text-foreground">
            {kpi.propostas_total} / {kpi.pedidos_venda_total}
          </span>
          <span className="text-xs text-muted-foreground">
            Pedidos: {formatBrl(kpi.valor_pedidos_venda)}
          </span>
        </NexusCard>
        <NexusCard className="p-3.5">
          <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">Retornos pendentes</span>
          <span className="mt-1 block text-lg font-bold tabular-nums text-foreground">
            {kpi.atividades_pendentes}
          </span>
          <Link to={`/crm/atividades?cliente_id=${clienteId}`} className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline">
            <CalendarClock className="h-3.5 w-3.5" />
            <span>Ver agenda</span>
          </Link>
        </NexusCard>
      </div>

      <NexusCard>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-foreground">Oportunidades da Conta</h2>
            <p className="text-xs text-muted-foreground">
              {resumo.oportunidades.length} negociação(ões) associada(s) a este cliente.
            </p>
          </div>
          <button
            type="button"
            className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            onClick={() => navigate(`/crm/oportunidades/nova?cliente_id=${cliente.id}`)}
          >
            <KanbanSquare className="h-3.5 w-3.5" />
            <span>Nova oportunidade</span>
          </button>
        </div>

        {resumo.oportunidades.length === 0 ? (
          <p className="text-sm text-muted-foreground">Nenhuma oportunidade vinculada a esta conta.</p>
        ) : (
          <ul className="space-y-2">
            {resumo.oportunidades.map((opp) => {
              const pond = calcularReceitaPonderada(opp.valor_estimado, opp.probabilidade);
              return (
                <li
                  key={opp.id}
                  className="flex flex-col gap-2 rounded-md border border-border bg-muted/15 px-3 py-2 text-xs sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-0.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        to={`/crm/oportunidades/${opp.id}`}
                        className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
                      >
                        <span>{opp.titulo}</span>
                        <ExternalLink className="h-3 w-3" />
                      </Link>
                      <StatusBadge status={opp.status} />
                      <span className="rounded bg-background px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
                        {opp.etapa}
                      </span>
                    </div>
                    <div className="text-[11px] text-muted-foreground">
                      Resp.: {opp.responsavel_nome || 'Sem responsável'} · Previsão: {formatDateBr(opp.previsao_fechamento)}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    <div className="text-right tabular-nums">
                      <div className="font-semibold text-foreground">{formatBrl(Number(opp.valor_estimado || 0))}</div>
                      <div className="text-[11px] text-muted-foreground">
                        {opp.probabilidade}% · Pond.: {formatBrl(pond)}
                      </div>
                    </div>
                    <button
                      type="button"
                      className="erp-btn-ghost erp-btn-sm inline-flex items-center gap-1 text-primary"
                      onClick={() => navigate(`/propostas/nova?oportunidade_id=${opp.id}`)}
                    >
                      <FilePlus2 className="h-3.5 w-3.5" />
                      <span>Gerar proposta</span>
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </NexusCard>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <NexusCard>
          <h2 className="mb-3 text-sm font-semibold text-foreground">Propostas Comerciais</h2>
          {resumo.propostas.length === 0 ? (
            <p className="text-sm text-muted-foreground">Nenhuma proposta emitida para esta conta.</p>
          ) : (
            <ul className="space-y-2">
              {resumo.propostas.map((proposta) => (
                <li
                  key={proposta.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-muted/15 px-3 py-2 text-xs"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        to={`/propostas/${proposta.id}`}
                        className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
                      >
                        <span>{proposta.numero}</span>
                        <ExternalLink className="h-3 w-3" />
                      </Link>
                      <StatusBadge status={proposta.status} />
                    </div>
                    <div className="text-[11px] text-muted-foreground">
                      {formatDateBr(proposta.data)}
                      {proposta.oportunidade_id ? (
                        <>
                          {' · '}
                          <Link
                            to={`/crm/oportunidades/${proposta.oportunidade_id}`}
                            className="text-primary hover:underline"
                          >
                            {proposta.oportunidade_titulo || `Oportunidade #${proposta.oportunidade_id}`}
                          </Link>
                        </>
                      ) : null}
                    </div>
                  </div>
                  <span className="font-semibold tabular-nums text-foreground">
                    {formatBrl(proposta.valor_total)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </NexusCard>

        <NexusCard>
          <h2 className="mb-3 text-sm font-semibold text-foreground">Pedidos de Venda</h2>
          {resumo.pedidos_venda.length === 0 ? (
            <p className="text-sm text-muted-foreground">Nenhum pedido de venda registrado para esta conta.</p>
          ) : (
            <ul className="space-y-2">
              {resumo.pedidos_venda.map((pedido) => (
                <li
                  key={pedido.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-muted/15 px-3 py-2 text-xs"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        to={`/pedidos-venda?pedido=${pedido.id}`}
                        className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
                      >
                        <span>Pedido {pedido.numero}</span>
                        <ExternalLink className="h-3 w-3" />
                      </Link>
                      <StatusBadge status={pedido.status} />
                    </div>
                    <div className="text-[11px] text-muted-foreground">
                      {formatDateBr(pedido.data)}
                      {pedido.proposta_id ? ` · Origem: ${pedido.proposta_numero}` : ''}
                    </div>
                  </div>
                  <span className="font-semibold tabular-nums text-foreground">
                    {formatBrl(pedido.valor_total)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </NexusCard>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <NexusCard>
          <div className="mb-3 flex items-center gap-1.5">
            <Users className="h-4 w-4 text-primary" />
            <h2 className="text-sm font-semibold text-foreground">Contatos & Stakeholders do Negócio</h2>
          </div>

          {resumo.stakeholders_oportunidades.length === 0 && resumo.contatos_cadastro.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Nenhum stakeholder ou contato cadastrado para esta conta.
            </p>
          ) : (
            <div className="space-y-3">
              {resumo.stakeholders_oportunidades.length > 0 ? (
                <div>
                  <span className="mb-1.5 block text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                    Stakeholders nas oportunidades
                  </span>
                  <ul className="space-y-2">
                    {resumo.stakeholders_oportunidades.map((st) => (
                      <li
                        key={st.id}
                        className="rounded-md border border-border bg-muted/15 px-3 py-2 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="font-semibold text-foreground">{st.nome}</span>
                            <span className="rounded bg-primary/10 px-1.5 py-0.5 text-[10px] font-semibold text-primary">
                              {st.papel_label}
                            </span>
                            {st.principal ? (
                              <span className="inline-flex items-center gap-0.5 rounded bg-warning-soft px-1.5 py-0.5 text-[10px] font-semibold text-warning-soft-foreground ">
                                <Star className="h-2.5 w-2.5" />
                                Principal
                              </span>
                            ) : null}
                          </div>
                          <Link
                            to={`/crm/oportunidades/${st.oportunidade_id}`}
                            className="text-[11px] font-medium text-primary hover:underline"
                          >
                            {st.oportunidade_titulo}
                          </Link>
                        </div>
                        <div className="mt-1 flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-muted-foreground">
                          {st.cargo ? <span>{st.cargo}</span> : null}
                          {st.email ? <span>{st.email}</span> : null}
                          {st.telefone ? <span>{st.telefone}</span> : null}
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {resumo.contatos_cadastro.length > 0 ? (
                <div>
                  <span className="mb-1.5 block text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                    Contatos do cadastro do cliente
                  </span>
                  <ul className="space-y-1.5">
                    {resumo.contatos_cadastro.map((contato) => (
                      <li
                        key={contato.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-background px-3 py-1.5 text-xs"
                      >
                        <div>
                          <span className="font-medium text-foreground">{contato.nome || 'Contato sem nome'}</span>
                          <span className="ml-1.5 rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">
                            {contato.tipo}
                          </span>
                        </div>
                        <span className="text-[11px] text-muted-foreground">
                          {[contato.email, contato.telefone || contato.celular].filter(Boolean).join(' · ') || '—'}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </div>
          )}
        </NexusCard>

        <NexusCard>
          <h2 className="mb-3 text-sm font-semibold text-foreground">Atividades & Retornos Recentes</h2>
          {resumo.atividades.length === 0 ? (
            <p className="text-sm text-muted-foreground">Nenhuma atividade registrada para esta conta.</p>
          ) : (
            <ul className="space-y-2">
              {resumo.atividades.map((atv) => {
                const alerta = classificarAtividadePendente(atv);
                return (
                  <li
                    key={atv.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-muted/15 px-3 py-2 text-xs"
                  >
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <Link
                          to={`/crm/atividades/${atv.id}`}
                          className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
                        >
                          <span>{atv.titulo}</span>
                          <ExternalLink className="h-3 w-3" />
                        </Link>
                        <StatusBadge status={atv.status} />
                        {alerta === 'VENCIDA' ? (
                          <span className="rounded bg-destructive/15 px-1.5 py-0.5 text-[10px] font-semibold text-destructive">
                            Vencida
                          </span>
                        ) : alerta === 'HOJE' ? (
                          <span className="rounded bg-warning-soft px-1.5 py-0.5 text-[10px] font-semibold text-warning-soft-foreground ">
                            Hoje
                          </span>
                        ) : null}
                      </div>
                      <div className="text-[11px] text-muted-foreground">
                        {atv.proposta_numero
                          ? `Proposta ${atv.proposta_numero}`
                          : atv.oportunidade_titulo || atv.lead_nome || '—'}
                        {atv.responsavel_nome ? ` · ${atv.responsavel_nome}` : ''}
                      </div>
                    </div>
                    <span className="text-[11px] text-muted-foreground">
                      {atv.agendada_para ? formatDateBr(atv.agendada_para) : 'Sem data'}
                    </span>
                  </li>
                );
              })}
            </ul>
          )}

          {resumo.leads.length > 0 ? (
            <div className="mt-4 border-t border-border pt-3">
              <span className="mb-2 block text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                Interessados vinculados
              </span>
              <div className="flex flex-wrap gap-1.5">
                {resumo.leads.map((lead) => (
                  <Link
                    key={lead.id}
                    to={`/crm/leads/${lead.id}`}
                    className="inline-flex items-center gap-1 rounded-md border border-border bg-background px-2 py-1 text-xs font-medium text-primary hover:border-primary/40 hover:underline"
                  >
                    <span>{lead.nome}</span>
                    <span className="text-[10px] text-muted-foreground">
                      ({lead.status}
                      {lead.origem_label ? ` · ${lead.origem_label}` : ''})
                    </span>
                  </Link>
                ))}
              </div>
            </div>
          ) : null}
        </NexusCard>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <NexusCard>
          <h2 className="mb-3 text-sm font-semibold text-foreground">
            NF-e da conta
            {kpi.nfes_total != null ? (
              <span className="ml-2 text-xs font-normal text-muted-foreground">
                {kpi.nfes_total} nota(s) · {formatBrl(kpi.valor_nfes ?? 0)}
              </span>
            ) : null}
          </h2>
          {!resumo.nfes || resumo.nfes.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Nenhuma NF-e registrada para esta conta.
            </p>
          ) : (
            <ul className="space-y-2">
              {resumo.nfes.map((nfe) => (
                <li
                  key={nfe.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-muted/15 px-3 py-2 text-xs"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-foreground">NF-e {nfe.numero}</span>
                      <StatusBadge status={nfe.status || '—'} />
                    </div>
                    <div className="text-[11px] text-muted-foreground">
                      {formatDateBr(nfe.data)}
                      {nfe.pedido_venda_numero
                        ? ` · Pedido ${nfe.pedido_venda_numero}`
                        : ''}
                    </div>
                  </div>
                  <span className="font-semibold tabular-nums text-foreground">
                    {formatBrl(nfe.valor_total)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </NexusCard>

        <NexusCard>
          <h2 className="mb-3 text-sm font-semibold text-foreground">
            Histórico unificado do cliente
          </h2>
          {!resumo.historico_unificado || resumo.historico_unificado.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Nenhum evento de relacionamento com clientes, proposta, pedido ou NF-e para esta conta ainda.
            </p>
          ) : (
            <ol className="max-h-[480px] space-y-2 overflow-y-auto pr-1">
              {resumo.historico_unificado.map((evento, indice) => {
                const destino = evento.pedido_venda_id
                  ? `/pedidos-venda/${evento.pedido_venda_id}`
                  : evento.proposta_id
                    ? `/propostas/${evento.proposta_id}`
                    : evento.oportunidade_id
                      ? `/crm/oportunidades/${evento.oportunidade_id}`
                      : evento.atividade_id
                        ? `/crm/atividades/${evento.atividade_id}`
                        : evento.lead_id
                          ? `/crm/leads/${evento.lead_id}`
                          : null;
                const conteudo = (
                  <>
                    <span className="flex flex-wrap items-center gap-2">
                      <span className="rounded bg-primary/10 px-1.5 py-0.5 text-[10px] font-semibold text-primary">
                        {CATEGORIA_LABEL[evento.categoria] || evento.categoria}
                      </span>
                      <span className="font-medium text-foreground">{evento.titulo}</span>
                      <span className="text-[11px] text-muted-foreground">
                        {formatDateBr(evento.quando)}
                      </span>
                    </span>
                    {evento.descricao ? (
                      <span className="mt-0.5 block text-[11px] text-muted-foreground">
                        {evento.descricao}
                      </span>
                    ) : null}
                  </>
                );
                return (
                  <li
                    key={`${evento.categoria}-${evento.quando}-${indice}`}
                    className="rounded-md border border-border bg-muted/15 px-3 py-2 text-xs"
                  >
                    {destino ? (
                      <Link to={destino} className="block hover:text-primary">
                        {conteudo}
                      </Link>
                    ) : (
                      conteudo
                    )}
                  </li>
                );
              })}
            </ol>
          )}
        </NexusCard>
      </div>
    </div>
  );
};

export default CRMContaDetalhe;
