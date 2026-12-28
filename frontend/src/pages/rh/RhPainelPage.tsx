import { Link, useNavigate } from 'react-router-dom';
import {
  CalendarClock,
  ClipboardCheck,
  ClipboardList,
  FileText,
  Landmark,
  Receipt,
  Scale,
  UserPlus,
  Users,
  Wallet,
} from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { CadastroKpi } from '@/components/cadastros/CadastroResumo';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { EmptyState, ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { rhService } from '@/services/api/rh';
import { BannerErro, SecaoCard, competenciaTexto, dataBr, moeda, numero, rotulo, useDados } from './rhShared';

const ATALHOS = [
  { path: '/rh/colaboradores', label: 'Vínculos de trabalho', descricao: 'Cargos, salários e desligamento', icon: Users },
  { path: '/rh/folhas', label: 'Folhas de pagamento', descricao: 'Calcular, fechar e holerites', icon: Receipt },
  { path: '/rh/ferias', label: 'Férias', descricao: 'Programação e aprovação', icon: CalendarClock },
  { path: '/rh/ponto', label: 'Ponto', descricao: 'Registros e banco de horas', icon: ClipboardList },
  { path: '/rh/beneficios', label: 'Benefícios', descricao: 'VT, VR, plano de saúde…', icon: Wallet },
  { path: '/rh/tabelas', label: 'Tabelas legais', descricao: 'INSS, IRRF e rubricas', icon: Scale },
  { path: '/rh/obrigacoes', label: 'Obrigações', descricao: 'Prazos e provisões do mês', icon: ClipboardCheck },
  { path: '/rh/meus-holerites', label: 'Meus holerites', descricao: 'Sua visão de colaborador', icon: FileText },
];

/** Painel do Módulo 12 Folha/RH: KPIs úteis, custo por departamento,
 * férias próximas, obrigações pendentes e aniversariantes. */
export default function RhPainelPage() {
  const navigate = useNavigate();
  const { dados: painel, carregando, erro, recarregar } = useDados(() => rhService.painel(), []);

  const custoMax = Math.max(0, ...(painel?.custo_por_departamento || []).map((d) => numero(d.custo)));

  return (
    <div>
      <PageHeader
        title="Folha / RH"
        description="Colaboradores, folha de pagamento, férias, ponto e obrigações da empresa ativa."
      />
      <BannerErro mensagem={erro && painel ? erro : null} />

      {carregando && !painel ? (
        <LoadingState variant="page" message="Carregando painel de RH…" />
      ) : erro && !painel ? (
        <ErrorState message={erro} onRetry={() => void recarregar()} />
      ) : painel ? (
        <>
          <div className="mb-3.5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
            <CadastroKpi
              rotulo="Colaboradores ativos"
              valor={String(painel.colaboradores_ativos ?? 0)}
              detalhe={`${painel.admissoes_90d ?? 0} admissão(ões) e ${painel.desligamentos_90d ?? 0} desligamento(s) em 90 dias`}
            />
            <CadastroKpi
              rotulo={painel.folha_mes ? `Custo da folha · ${competenciaTexto(painel.folha_mes.competencia)}` : 'Custo da folha do mês'}
              valor={painel.folha_mes ? moeda(painel.folha_mes.custo_total) : '—'}
              detalhe={painel.folha_mes ? `status: ${rotulo(painel.folha_mes.status)}` : 'nenhuma folha criada no mês'}
            />
            <CadastroKpi
              rotulo="Líquido a pagar no mês"
              valor={painel.folha_mes ? moeda(painel.folha_mes.liquido) : '—'}
              detalhe={painel.folha_mes ? 'soma dos holerites da competência' : 'crie a folha para ver o líquido'}
            />
            <CadastroKpi
              rotulo="Provisões do mês"
              valor={moeda(typeof painel.provisao_mes === 'object' ? painel.provisao_mes?.total : painel.provisao_mes)}
              detalhe="férias e 13º acumulados"
            />
          </div>

          <div className="mb-3.5 grid gap-3.5 lg:grid-cols-2">
            <SecaoCard titulo="Custo por departamento" descricao="Folha do mês, maior para o menor.">
              {painel.custo_por_departamento?.length ? (
                <ul className="space-y-2.5">
                  {[...painel.custo_por_departamento]
                    .sort((a, b) => numero(b.custo) - numero(a.custo))
                    .map((item) => (
                      <li key={item.departamento || 'sem-departamento'}>
                        <div className="mb-1 flex items-baseline justify-between gap-3 text-sm">
                          <span className="min-w-0 truncate font-medium text-nexus-petrol">
                            {item.departamento || 'Sem departamento'}
                          </span>
                          <span className="shrink-0 font-semibold tabular-nums">{moeda(item.custo)}</span>
                        </div>
                        <div className="h-2 overflow-hidden rounded-full bg-muted" aria-hidden>
                          <div
                            className="h-full rounded-full bg-primary"
                            style={{ width: custoMax > 0 ? `${Math.max(3, (numero(item.custo) / custoMax) * 100)}%` : '0%' }}
                          />
                        </div>
                      </li>
                    ))}
                </ul>
              ) : (
                <EmptyState
                  title="Sem custo por departamento ainda."
                  message="Calcule a folha do mês para ver o custo separado por departamento."
                  actionLabel="Ir para folhas"
                  onAction={() => navigate('/rh/folhas')}
                />
              )}
            </SecaoCard>

            <SecaoCard
              titulo="Obrigações pendentes"
              descricao="Prazos próximos de conferência/entrega."
              acoes={
                <Link to="/rh/obrigacoes" className="text-sm font-semibold text-primary hover:underline">
                  Ver todas
                </Link>
              }
            >
              {painel.obrigacoes_pendentes?.length ? (
                <ul className="divide-y divide-border">
                  {painel.obrigacoes_pendentes.map((item, idx) => (
                    <li key={`${item.tipo}-${item.prazo}-${idx}`} className="flex items-center justify-between gap-3 py-2.5">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-nexus-petrol">{rotulo(item.tipo)}</p>
                        <p className="text-xs text-muted-foreground">
                          {competenciaTexto(item.competencia)} · prazo {dataBr(item.prazo)}
                        </p>
                      </div>
                      <StatusBadge status={item.status} label={rotulo(item.status)} />
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState
                  title="Nenhuma obrigação pendente."
                  message="Quando houver prazo de eSocial, Reinf ou guias, ele aparece aqui."
                  actionLabel="Ver obrigações"
                  onAction={() => navigate('/rh/obrigacoes')}
                />
              )}
            </SecaoCard>

            <SecaoCard
              titulo="Férias próximas"
              descricao="Quem sai de férias nos próximos dias."
              acoes={
                <Link to="/rh/ferias" className="text-sm font-semibold text-primary hover:underline">
                  Ver férias
                </Link>
              }
            >
              {painel.ferias_proximas?.length ? (
                <ul className="divide-y divide-border">
                  {painel.ferias_proximas.map((item, idx) => (
                    <li key={`${item.vinculo_nome}-${item.inicio}-${idx}`} className="flex items-center justify-between gap-3 py-2.5">
                      <div className="min-w-0">
                        <p className="truncate whitespace-nowrap text-sm font-semibold text-nexus-petrol" title={item.vinculo_nome}>
                          {item.vinculo_nome}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          {dataBr(item.inicio)} a {dataBr(item.fim)}
                        </p>
                      </div>
                      <span className="shrink-0 rounded-full bg-primary/10 px-2.5 py-1 text-xs font-bold text-primary">
                        {item.dias} dia(s)
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState
                  title="Nenhuma férias programada."
                  message="Programe as férias dos colaboradores para acompanhar os períodos aquisitivos."
                  actionLabel="Programar férias"
                  onAction={() => navigate('/rh/ferias')}
                />
              )}
            </SecaoCard>

            <SecaoCard titulo="Aniversariantes do mês" descricao="Colaboradores que fazem aniversário neste mês.">
              {painel.aniversariantes_mes?.length ? (
                <ul className="divide-y divide-border">
                  {painel.aniversariantes_mes.map((item, idx) => (
                    <li key={`${item.nome}-${item.data}-${idx}`} className="flex items-center justify-between gap-3 py-2.5">
                      <span className="flex min-w-0 items-center gap-2 text-sm font-semibold text-nexus-petrol">
                        <CalendarClock className="h-4 w-4 shrink-0 text-primary" aria-hidden />
                        <span className="truncate whitespace-nowrap" title={item.nome}>{item.nome}</span>
                      </span>
                      <span className="shrink-0 text-sm tabular-nums text-muted-foreground">{dataBr(item.data)}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="flex items-center gap-2 text-sm text-muted-foreground">
                  <CalendarClock className="h-4 w-4" aria-hidden />
                  Nenhum aniversariante neste mês (ou data de nascimento não cadastrada).
                </p>
              )}
            </SecaoCard>
          </div>

          <SecaoCard titulo="Atalhos do módulo" descricao="Telas dedicadas, sem submenu.">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {ATALHOS.map((atalho) => (
                <button
                  key={atalho.path}
                  type="button"
                  onClick={() => navigate(atalho.path)}
                  className="flex items-start gap-3 rounded-2xl border border-border bg-card p-4 text-left transition-colors hover:border-nexus-orange"
                >
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary/10 text-primary">
                    <atalho.icon className="h-5 w-5" aria-hidden />
                  </span>
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-semibold text-nexus-petrol">{atalho.label}</span>
                    <span className="mt-0.5 block text-xs text-muted-foreground">{atalho.descricao}</span>
                  </span>
                </button>
              ))}
              <button
                type="button"
                onClick={() => navigate('/rh/colaboradores/novo')}
                className="flex items-start gap-3 rounded-2xl border border-dashed border-primary/50 bg-primary/5 p-4 text-left transition-colors hover:border-nexus-orange"
              >
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground">
                  <UserPlus className="h-5 w-5" aria-hidden />
                </span>
                <span className="min-w-0">
                  <span className="block truncate text-sm font-semibold text-nexus-petrol">Novo vínculo</span>
                  <span className="mt-0.5 block text-xs text-muted-foreground">
                    Admitir colaborador na folha
                  </span>
                </span>
              </button>
              <div className="flex items-start gap-3 rounded-2xl border border-border bg-muted/40 p-4">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-muted text-muted-foreground">
                  <Landmark className="h-5 w-5" aria-hidden />
                </span>
                <p className="text-xs text-muted-foreground">
                  Cálculo gerencial dentro do ERP; o fechamento oficial e as transmissões continuam com o contador.
                </p>
              </div>
            </div>
          </SecaoCard>
        </>
      ) : null}
    </div>
  );
}
