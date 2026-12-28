import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowDownCircle,
  ArrowRight,
  ArrowUpCircle,
  Calendar,
  BarChart3,
  Coins,
  FileText,
  List,
  Plus,
  RefreshCw,
  Scale,
  TrendingUp,
  Wallet,
} from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState } from '@/components/list/ListStates';
import { formatMoneyBRL } from '@/lib/money';
import { formatDateBr } from '@/lib/dateBr';
import {
  financeiroService,
  type FinanceiroPainel,
  type FinanceiroResumo,
  type FinanceiroResumoMetrica,
} from '@/services/api/financeiro';
import { apiErrorMessage } from '@/services/api/config';

type Periodo = 'mes' | 'hoje' | 'semana' | 'proximos_7' | 'proximos_30';

function linkListagem(modo: 'receber' | 'pagar', params: Record<string, string>) {
  const q = new URLSearchParams(params).toString();
  const base = modo === 'receber' ? '/financeiro/contas-receber' : '/financeiro/contas-pagar';
  return q ? `${base}?${q}` : base;
}

function ResumoCard({
  titulo,
  metrica,
  icon: Icon,
  tone,
  to,
  acao,
}: {
  titulo: string;
  metrica: FinanceiroResumoMetrica;
  icon: React.ElementType;
  tone: 'receber' | 'pagar' | 'neutro' | 'alerta';
  to?: string;
  acao?: string;
}) {
  const valueClass =
    tone === 'alerta' ? 'text-destructive' : tone === 'receber' ? 'text-success' : 'text-nexus-petrol';
  const inner = (
    <div className="nexus-kpi h-full">
      <div className="nexus-kpi-label flex items-center justify-between gap-2">
        <span>{titulo}</span>
        <Icon className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden />
      </div>
      <div className={`nexus-kpi-value mt-2 ${valueClass}`}>{formatMoneyBRL(metrica.valor)}</div>
      {metrica.quantidade > 0 ? (
        <p className="nexus-kpi-note mt-[5px]">{metrica.quantidade} título(s)</p>
      ) : null}
      {acao && to ? (
        <span className="mt-3 inline-flex items-center gap-1 text-[13px] font-semibold text-nexus-orange-strong">
          {acao}
          <ArrowRight className="h-3.5 w-3.5" aria-hidden />
        </span>
      ) : null}
    </div>
  );
  if (to) {
    return (
      <Link to={to} className="block transition hover:-translate-y-0.5">
        {inner}
      </Link>
    );
  }
  return inner;
}

function ValorCard({
  titulo,
  valor,
  nota,
  alerta,
}: {
  titulo: string;
  valor: string;
  nota?: string;
  alerta?: boolean;
}) {
  return (
    <div className="nexus-kpi h-full">
      <div className="nexus-kpi-label">{titulo}</div>
      <div className={`nexus-kpi-value mt-2 ${alerta ? 'text-destructive' : 'text-nexus-petrol'}`}>
        {valor}
      </div>
      {nota ? <p className="nexus-kpi-note mt-[5px]">{nota}</p> : null}
    </div>
  );
}

const FinanceiroVisaoGeral = () => {
  const [resumo, setResumo] = useState<FinanceiroResumo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [periodo, setPeriodo] = useState<Periodo>('mes');
  const [painel, setPainel] = useState<FinanceiroPainel | null>(null);

  const carregar = useCallback(() => {
    setLoading(true);
    setError(null);
    void financeiroService
      .getResumo({ periodo })
      .then(setResumo)
      .catch((e) => setError(apiErrorMessage(e)))
      .finally(() => setLoading(false));
  }, [periodo]);

  useEffect(() => {
    carregar();
  }, [carregar]);

  // Saldo em bancos, aplicações, empréstimos e fluxo de 30 dias
  // (antes ficavam numa tela separada; agora é um painel só).
  useEffect(() => {
    if (typeof financeiroService.getPainel !== 'function') return;
    void financeiroService
      .getPainel()
      .then(setPainel)
      .catch(() => setPainel(null));
  }, []);

  const alertaLinks = (
    acao: string,
  ): { label: string; to: string }[] | undefined => {
    switch (acao) {
      case 'ver_vencidos':
        return [
          { label: 'Ver a receber', to: linkListagem('receber', { vencimento: 'vencidos' }) },
          { label: 'Ver a pagar', to: linkListagem('pagar', { vencimento: 'vencidos' }) },
        ];
      case 'ver_hoje':
        return [
          { label: 'Ver a receber', to: linkListagem('receber', { vencimento: 'hoje' }) },
          { label: 'Ver a pagar', to: linkListagem('pagar', { vencimento: 'hoje' }) },
        ];
      case 'ver_origem_cancelada':
        return [
          {
            label: 'Ver a receber',
            to: linkListagem('receber', { origem_fiscal_cancelada: '1' }),
          },
          { label: 'Ver a pagar', to: linkListagem('pagar', { origem_fiscal_cancelada: '1' }) },
        ];
      case 'ver_sem_categoria':
        return [
          { label: 'Ver a receber', to: linkListagem('receber', { sem_categoria: '1' }) },
          { label: 'Ver a pagar', to: linkListagem('pagar', { sem_categoria: '1' }) },
        ];
      case 'ver_sem_conta':
        return [
          { label: 'Ver a receber', to: linkListagem('receber', { sem_conta_prevista: '1' }) },
          { label: 'Ver a pagar', to: linkListagem('pagar', { sem_conta_prevista: '1' }) },
        ];
      case 'ver_creditos':
        return [{ label: 'Ver créditos', to: '/financeiro/creditos' }];
      default:
        return undefined;
    }
  };

  return (
    <div>
      <PageHeader
        title="Financeiro"
        description="Títulos, conciliação, relatórios e resultado — pelas abas no topo."
        actions={
          <Link to="/financeiro/contas-pagar/nova" className="erp-btn-primary shrink-0">
            <Plus className="h-4 w-4" aria-hidden />
            Novo título
          </Link>
        }
      />

      <div className="mb-3.5 flex flex-wrap items-center gap-2.5">
        <label className="text-sm flex flex-col sm:flex-row sm:items-center gap-2">
          <Calendar className="h-4 w-4 text-muted-foreground" />
          Período
          <select
            className="h-10 rounded-full border border-border bg-card px-3.5 text-[13.5px] font-semibold text-muted-foreground"
            value={periodo}
            onChange={(e) => setPeriodo(e.target.value as Periodo)}
          >
            <option value="mes">Este mês</option>
            <option value="hoje">Hoje</option>
            <option value="semana">Esta semana</option>
            <option value="proximos_7">Próximos 7 dias</option>
            <option value="proximos_30">Próximos 30 dias</option>
          </select>
        </label>
        {resumo?.referencia_data ? (
          <span className="text-xs text-muted-foreground">
            Referência: {formatDateBr(resumo.referencia_data)}
          </span>
        ) : null}
      </div>

      {error ? <p className="text-sm text-destructive mb-4">{error}</p> : null}

      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {Array.from({ length: 9 }).map((_, i) => (
            <div key={i} className="erp-card h-28 animate-pulse bg-muted/30" />
          ))}
        </div>
      ) : resumo ? (
        <div>
          <div className="mb-2 grid gap-3.5 sm:grid-cols-2 xl:grid-cols-3">
            <ResumoCard titulo="A receber vencido" metrica={resumo.receber.vencido} icon={AlertTriangle} tone="alerta" to={linkListagem('receber', { vencimento: 'vencidos' })} acao="Ver vencidos" />
            <ResumoCard titulo="A pagar vencido" metrica={resumo.pagar.vencido} icon={AlertTriangle} tone="alerta" to={linkListagem('pagar', { vencimento: 'vencidos' })} acao="Ver vencidos" />
            <ResumoCard titulo="Saldo previsto em aberto" metrica={{ valor: resumo.saldo_previsto.em_aberto, quantidade: 0 }} icon={Scale} tone="receber" />
          </div>

          {painel ? (
            <>
              <div className="nexus-section-title">
                <h2>Saldo e próximos 30 dias</h2>
              </div>
              <div className="mb-3.5 grid grid-cols-2 gap-3.5 lg:grid-cols-3 xl:grid-cols-6">
                <ValorCard
                  titulo="Saldo em bancos"
                  valor={formatMoneyBRL(painel.saldo_bancos)}
                  nota={`${painel.contas.length} conta(s) ativa(s)`}
                />
                <ValorCard titulo="Aplicações" valor={formatMoneyBRL(painel.aplicacoes_saldo)} />
                <ValorCard
                  titulo="Empréstimos"
                  valor={formatMoneyBRL(painel.emprestimos_saldo)}
                  nota={
                    painel.aprovacoes_pendentes
                      ? `${painel.aprovacoes_pendentes} aprovação(ões) pendente(s)`
                      : undefined
                  }
                />
                <ValorCard
                  titulo="Inadimplência"
                  valor={`${Number(painel.inadimplencia_percentual).toLocaleString('pt-BR')}%`}
                  nota={`${formatMoneyBRL(painel.receber.vencido.valor)} vencido`}
                  alerta={Number(painel.inadimplencia_percentual) > 5}
                />
                <ResumoCard
                  titulo="Receber em 30 dias"
                  metrica={painel.receber.proximos_30}
                  icon={ArrowDownCircle}
                  tone="receber"
                />
                <ResumoCard
                  titulo="Pagar em 30 dias"
                  metrica={painel.pagar.proximos_30}
                  icon={ArrowUpCircle}
                  tone="pagar"
                />
              </div>

              <h3 className="mb-2 text-base font-bold text-nexus-petrol">
                Saldo projetado — próximos 30 dias
              </h3>
              <div className="overflow-x-auto rounded-2xl border border-border bg-card p-4">
                <div className="flex min-w-[720px] items-end gap-1" style={{ height: 140 }}>
                  {painel.fluxo_30_dias.map((f) => {
                    const maxFluxo = Math.max(
                      1,
                      ...painel.fluxo_30_dias.map((x) => Math.abs(Number(x.saldo_projetado))),
                    );
                    return (
                      <div
                        key={f.data}
                        className="flex flex-1 flex-col items-center gap-1"
                        title={`${formatDateBr(f.data)}: ${formatMoneyBRL(f.saldo_projetado)}`}
                      >
                        <div
                          className={`w-full rounded-t ${Number(f.saldo_projetado) < 0 ? 'bg-destructive' : 'bg-nexus-petrol'}`}
                          style={{
                            height: Math.max(
                              3,
                              (Math.abs(Number(f.saldo_projetado)) / maxFluxo) * 110,
                            ),
                          }}
                        />
                        <span className="text-[9px] text-muted-foreground">
                          {f.data.slice(8, 10)}/{f.data.slice(5, 7)}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>

              {painel.contas.length > 0 ? (
                <>
                  <h3 className="mb-2 mt-6 text-base font-bold text-nexus-petrol">Contas</h3>
                  <div className="overflow-x-auto rounded-2xl border border-border bg-card">
                    <table className="nexus-table w-full" data-mobile-table-mode="cards">
                      <thead>
                        <tr>
                          <th>Conta</th>
                          <th>Banco</th>
                          <th className="text-right">Saldo</th>
                        </tr>
                      </thead>
                      <tbody>
                        {painel.contas.map((c) => (
                          <tr key={c.id}>
                            <td className="font-semibold text-nexus-petrol">{c.nome}</td>
                            <td>{c.banco || '—'}</td>
                            <td className="text-right tabular-nums">{formatMoneyBRL(c.saldo)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              ) : null}

              <div className="mt-5 flex flex-wrap gap-2">
                <Link to="/financeiro/inadimplencia" className="erp-btn-primary">
                  Inadimplência e cobrança
                </Link>
                <Link to="/financeiro/aprovacoes" className="erp-btn-primary">
                  Aprovações de pagamento
                </Link>
                <Link to="/financeiro/contratos" className="erp-btn-primary">
                  Aplicações e empréstimos
                </Link>
              </div>
            </>
          ) : null}

          <div className="nexus-section-title">
            <h2>Funções do Financeiro</h2>
            <span className="hint">as mesmas das abas no topo</span>
          </div>
          <div className="grid gap-3.5 sm:grid-cols-2 xl:grid-cols-3">
            {[
              { label: 'Títulos', desc: 'Contas a pagar e a receber, com busca e filtros.', to: '/financeiro/contas-receber', icon: List },
              { label: 'Conciliação bancária', desc: 'Importar extrato e vincular aos títulos.', to: '/financeiro/conciliacao', icon: RefreshCw },
              { label: 'Relatórios', desc: 'Fluxo de caixa, vencimentos e demonstrativos.', to: '/financeiro/relatorios', icon: BarChart3 },
              { label: 'Resultado da empresa', desc: 'DRE e margem, respeitando o rateio.', to: '/gestao-resultado', icon: TrendingUp },
              { label: 'Novo título', desc: 'Lançar uma conta a pagar ou receber.', to: '/financeiro/contas-pagar/nova', icon: FileText },
              { label: 'Cadastros financeiros', desc: 'Contas, categorias e centros de custo.', to: '/financeiro/cadastros', icon: Scale },
            ].map((fn) => (
              <Link key={fn.to + fn.label} to={fn.to} className="nexus-fn-card group">
                <span className="ic"><fn.icon className="h-[22px] w-[22px]" aria-hidden /></span>
                <b className="block text-[15.5px] text-nexus-petrol">{fn.label}</b>
                <span className="mt-1 block text-[13px] leading-[1.5] text-muted-foreground">{fn.desc}</span>
                <span className="mt-3 flex items-center gap-1 text-[13px] font-semibold text-nexus-orange-strong">
                  Abrir
                  <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden />
                </span>
              </Link>
            ))}
          </div>

          <div className="nexus-section-title">
            <h2>Resumo do período</h2>
          </div>
        <div className="space-y-8">
          <section>
            <h2 className="mb-3 font-display text-[17px] font-semibold text-nexus-petrol">
              Contas a Receber
            </h2>
            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
              <ResumoCard
                titulo="A receber hoje"
                metrica={resumo.receber.hoje}
                icon={ArrowDownCircle}
                tone="receber"
                to={linkListagem('receber', { vencimento: 'hoje' })}
                acao="Ver títulos"
              />
              <ResumoCard
                titulo="A receber vencido"
                metrica={resumo.receber.vencido}
                icon={AlertTriangle}
                tone="alerta"
                to={linkListagem('receber', { vencimento: 'vencidos' })}
                acao="Ver vencidos"
              />
              <ResumoCard
                titulo="A receber — 7 dias"
                metrica={resumo.receber.proximos_7_dias}
                icon={Calendar}
                tone="receber"
                to={linkListagem('receber', { vencimento: 'proximos_7' })}
                acao="Ver títulos"
              />
              <ResumoCard
                titulo="Total em aberto"
                metrica={resumo.receber.em_aberto}
                icon={Wallet}
                tone="receber"
                to={linkListagem('receber', { com_saldo_aberto: '1' })}
                acao="Ver títulos"
              />
              <ResumoCard
                titulo="Recebido no período"
                metrica={resumo.receber.recebido_periodo}
                icon={ArrowDownCircle}
                tone="neutro"
              />
            </div>
          </section>

          <section>
            <h2 className="mb-3 font-display text-[17px] font-semibold text-nexus-petrol">
              Contas a Pagar
            </h2>
            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
              <ResumoCard
                titulo="A pagar hoje"
                metrica={resumo.pagar.hoje}
                icon={ArrowUpCircle}
                tone="pagar"
                to={linkListagem('pagar', { vencimento: 'hoje' })}
                acao="Ver títulos"
              />
              <ResumoCard
                titulo="A pagar vencido"
                metrica={resumo.pagar.vencido}
                icon={AlertTriangle}
                tone="alerta"
                to={linkListagem('pagar', { vencimento: 'vencidos' })}
                acao="Ver vencidos"
              />
              <ResumoCard
                titulo="A pagar — 7 dias"
                metrica={resumo.pagar.proximos_7_dias}
                icon={Calendar}
                tone="pagar"
                to={linkListagem('pagar', { vencimento: 'proximos_7' })}
                acao="Ver títulos"
              />
              <ResumoCard
                titulo="Total em aberto"
                metrica={resumo.pagar.em_aberto}
                icon={Wallet}
                tone="pagar"
                to={linkListagem('pagar', { com_saldo_aberto: '1' })}
                acao="Ver títulos"
              />
              <ResumoCard
                titulo="Pago no período"
                metrica={resumo.pagar.pago_periodo}
                icon={ArrowUpCircle}
                tone="neutro"
              />
            </div>
          </section>

          <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <ResumoCard
              titulo="Saldo previsto em aberto"
              metrica={{
                valor: resumo.saldo_previsto.em_aberto,
                quantidade: 0,
              }}
              icon={Scale}
              tone="neutro"
            />
            <ResumoCard
              titulo="Saldo previsto — 7 dias"
              metrica={{
                valor: resumo.saldo_previsto.proximos_7_dias,
                quantidade: 0,
              }}
              icon={Scale}
              tone="neutro"
            />
          </section>

          {resumo.alertas.length > 0 ? (
            <section className="nexus-card p-5">
              <h2 className="mb-3 flex items-center gap-2 font-display text-[15px] font-semibold text-nexus-petrol">
                <AlertTriangle className="h-4 w-4 text-warning" />
                Alertas
              </h2>
              <ul className="space-y-2">
                {resumo.alertas.map((a) => {
                  const links = alertaLinks(a.acao);
                  return (
                    <li
                      key={a.codigo}
                      className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-sm border-b border-border/40 pb-2 last:border-0"
                    >
                      <span>
                        {a.mensagem}
                        {a.quantidade > 0 ? (
                          <span className="text-muted-foreground ml-1">({a.quantidade})</span>
                        ) : null}
                      </span>
                      {links?.length ? (
                        <span className="flex flex-col sm:flex-row flex-wrap gap-2">
                          {links.map((l) => (
                            <Link
                              key={l.to}
                              to={l.to}
                              className="text-xs text-primary whitespace-nowrap"
                            >
                              {l.label} →
                            </Link>
                          ))}
                        </span>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            </section>
          ) : null}

          <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="nexus-card p-5">
              <h2 className="mb-3 flex items-center gap-2 font-display text-[15px] font-semibold text-nexus-petrol">
                <Coins className="h-4 w-4" />
                Créditos disponíveis
              </h2>
              <dl className="text-sm space-y-2">
                <div className="flex flex-col sm:flex-row sm:justify-between gap-1">
                  <dt className="text-muted-foreground">Clientes</dt>
                  <dd>
                    {resumo.creditos.clientes.quantidade} · {formatMoneyBRL(resumo.creditos.clientes.valor_disponivel)}
                  </dd>
                </div>
                <div className="flex flex-col sm:flex-row sm:justify-between gap-1">
                  <dt className="text-muted-foreground">Fornecedores</dt>
                  <dd>
                    {resumo.creditos.fornecedores.quantidade} ·{' '}
                    {formatMoneyBRL(resumo.creditos.fornecedores.valor_disponivel)}
                  </dd>
                </div>
                <div className="flex justify-between font-medium pt-2 border-t">
                  <dt>Total</dt>
                  <dd>{formatMoneyBRL(resumo.creditos.total_disponivel)}</dd>
                </div>
              </dl>
              <Link to="/financeiro/creditos" className="erp-btn-outline erp-btn-sm mt-3 inline-block w-full sm:w-auto">
                Ver créditos
              </Link>
            </div>

            <div className="nexus-card p-5">
              <h2 className="mb-3 font-display text-[15px] font-semibold text-nexus-petrol">Acesso rápido</h2>
              <div className="flex flex-col sm:flex-row flex-wrap gap-2">
                <Link to="/financeiro/contas-receber" className="erp-btn-outline erp-btn-sm w-full sm:w-auto">
                  Contas a Receber
                </Link>
                <Link to="/financeiro/contas-pagar" className="erp-btn-outline erp-btn-sm w-full sm:w-auto">
                  Contas a Pagar
                </Link>
                <Link to="/financeiro/cadastros" className="erp-btn-outline erp-btn-sm w-full sm:w-auto">
                  Cadastros financeiros
                </Link>
              </div>
            </div>
          </section>

          {resumo.por_conta.length > 0 ? (
            <section className="nexus-card p-5">
              <h2 className="mb-3 font-display text-[15px] font-semibold text-nexus-petrol">Resumo por conta / caixa prevista</h2>
              <div className="overflow-x-auto">
                <table className="erp-table text-sm w-full" data-mobile-table-mode="cards">
                  <thead>
                    <tr>
                      <th>Conta</th>
                      <th>A receber</th>
                      <th>A pagar</th>
                      <th>Saldo previsto</th>
                    </tr>
                  </thead>
                  <tbody>
                    {resumo.por_conta.map((c) => (
                      <tr key={c.conta_id}>
                        <td>{c.conta_nome}</td>
                        <td>{formatMoneyBRL(c.a_receber_em_aberto)}</td>
                        <td>{formatMoneyBRL(c.a_pagar_em_aberto)}</td>
                        <td>{formatMoneyBRL(c.saldo_previsto)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ) : null}

          {(resumo.por_categoria.receitas.length > 0 || resumo.por_categoria.despesas.length > 0) ? (
            <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="nexus-card p-5">
                <h2 className="mb-3 font-display text-[15px] font-semibold text-nexus-petrol">Receitas por categoria</h2>
                {resumo.por_categoria.receitas.length === 0 ? (
                  <p className="text-sm text-muted-foreground">Sem dados no período.</p>
                ) : (
                  <ul className="text-sm space-y-1">
                    {resumo.por_categoria.receitas.map((c) => (
                      <li key={`r-${c.categoria_id}-${c.categoria_nome}`} className="flex flex-col sm:flex-row sm:justify-between gap-1">
                        <span>{c.categoria_nome}</span>
                        <span>{formatMoneyBRL(c.valor)}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <div className="nexus-card p-5">
                <h2 className="mb-3 font-display text-[15px] font-semibold text-nexus-petrol">Despesas por categoria</h2>
                {resumo.por_categoria.despesas.length === 0 ? (
                  <p className="text-sm text-muted-foreground">Sem dados no período.</p>
                ) : (
                  <ul className="text-sm space-y-1">
                    {resumo.por_categoria.despesas.map((c) => (
                      <li key={`d-${c.categoria_id}-${c.categoria_nome}`} className="flex flex-col sm:flex-row sm:justify-between gap-1">
                        <span>{c.categoria_nome}</span>
                        <span>{formatMoneyBRL(c.valor)}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </section>
          ) : null}
        </div>
        </div>
      ) : (
        <EmptyState message="Não foi possível carregar o resumo financeiro." onAction={carregar} actionLabel="Tentar novamente" />
      )}
    </div>
  );
};

export default FinanceiroVisaoGeral;
