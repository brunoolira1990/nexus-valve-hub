import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, ArrowDownCircle, ArrowUpCircle, Check, Landmark, Plus, RefreshCw, ShieldCheck, Wallet, X } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState } from '@/components/list/ListStates';
import { formatMoneyBRL } from '@/lib/money';
import { formatDateBr } from '@/lib/dateBr';
import { apiErrorMessage } from '@/services/api/config';
import {
  financeiroService,
  type AprovacaoPagamento,
  type ContratoFinanceiro,
  type FinanceiroInadimplencia,
  type FinanceiroPainel,
} from '@/services/api/financeiro';

function Kpi({ titulo, valor, nota, alerta }: { titulo: string; valor: string; nota?: string; alerta?: boolean }) {
  return (
    <div className="nexus-kpi h-full">
      <div className="nexus-kpi-label">{titulo}</div>
      <div className={`nexus-kpi-value mt-2 whitespace-nowrap tabular-nums ${alerta ? 'text-destructive' : 'text-nexus-petrol'}`} style={{ fontSize: 'clamp(17px, 4.6vw, 28px)' }}>{valor}</div>
      {nota ? <p className="nexus-kpi-note mt-[5px]">{nota}</p> : null}
    </div>
  );
}

function useCarregar<T>(fn: () => Promise<T>) {
  const [dados, setDados] = useState<T | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const carregar = useCallback(() => {
    setLoading(true); setErro(null);
    void fn().then(setDados).catch((e) => setErro(apiErrorMessage(e))).finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => { carregar(); }, [carregar]);
  return { dados, erro, loading, carregar };
}

function Estado({ loading, erro, carregar }: { loading: boolean; erro: string | null; carregar: () => void }) {
  if (loading) return <p className="text-sm text-muted-foreground">Carregando…</p>;
  if (erro) return (
    <div className="flex items-center gap-3 text-sm text-destructive">
      <AlertTriangle className="h-4 w-4" /> {erro}
      <button type="button" onClick={carregar} className="font-semibold underline">Tentar de novo</button>
    </div>
  );
  return null;
}

export function FinanceiroPainelPage() {
  const { dados, erro, loading, carregar } = useCarregar<FinanceiroPainel>(() => financeiroService.getPainel());
  const maxFluxo = dados ? Math.max(1, ...dados.fluxo_30_dias.map((f) => Math.abs(Number(f.saldo_projetado)))) : 1;
  return (
    <div>
      <PageHeader title="Painel Financeiro" description="Saldo em bancos, vencimentos, inadimplência e fluxo projetado de 30 dias."
        actions={<button type="button" onClick={carregar} className="erp-btn-primary shrink-0"><RefreshCw className="h-4 w-4" /> Atualizar</button>} />
      <Estado loading={loading} erro={erro} carregar={carregar} />
      {dados && (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Kpi titulo="Saldo em bancos" valor={formatMoneyBRL(dados.saldo_bancos)} nota={`${dados.contas.length} conta(s) ativa(s)`} />
            <Kpi titulo="A receber hoje" valor={formatMoneyBRL(dados.receber.hoje.valor)} nota={`${dados.receber.hoje.quantidade} título(s)`} />
            <Kpi titulo="A pagar hoje" valor={formatMoneyBRL(dados.pagar.hoje.valor)} nota={`${dados.pagar.hoje.quantidade} título(s)`} />
            <Kpi titulo="Inadimplência" valor={`${Number(dados.inadimplencia_percentual).toLocaleString('pt-BR')}%`}
              nota={`${formatMoneyBRL(dados.receber.vencido.valor)} vencido`} alerta={Number(dados.inadimplencia_percentual) > 5} />
            <Kpi titulo="Receber em 30 dias" valor={formatMoneyBRL(dados.receber.proximos_30.valor)} />
            <Kpi titulo="Pagar em 30 dias" valor={formatMoneyBRL(dados.pagar.proximos_30.valor)} />
            <Kpi titulo="Aplicações" valor={formatMoneyBRL(dados.aplicacoes_saldo)} />
            <Kpi titulo="Empréstimos/financiamentos" valor={formatMoneyBRL(dados.emprestimos_saldo)}
              nota={dados.aprovacoes_pendentes ? `${dados.aprovacoes_pendentes} aprovação(ões) pendente(s)` : undefined} />
          </div>

          <h2 className="mb-2 mt-6 text-base font-bold text-nexus-petrol">Saldo projetado — próximos 30 dias</h2>
          <div className="overflow-x-auto rounded-2xl border border-border bg-card p-4">
            <div className="flex min-w-[720px] items-end gap-1" style={{ height: 140 }}>
              {dados.fluxo_30_dias.map((f) => (
                <div key={f.data} className="flex flex-1 flex-col items-center gap-1" title={`${formatDateBr(f.data)}: ${formatMoneyBRL(f.saldo_projetado)}`}>
                  <div className={`w-full rounded-t ${Number(f.saldo_projetado) < 0 ? 'bg-destructive' : 'bg-nexus-petrol'}`}
                    style={{ height: Math.max(3, (Math.abs(Number(f.saldo_projetado)) / maxFluxo) * 110) }} />
                  <span className="text-[9px] text-muted-foreground">{f.data.slice(8, 10)}/{f.data.slice(5, 7)}</span>
                </div>
              ))}
            </div>
          </div>

          <h2 className="mb-2 mt-6 text-base font-bold text-nexus-petrol">Contas</h2>
          {dados.contas.length === 0 ? <EmptyState title="Nenhuma conta financeira ativa" /> : (
            <div className="overflow-x-auto rounded-2xl border border-border bg-card">
              <table className="nexus-table w-full">
                <thead><tr><th>Conta</th><th>Banco</th><th className="text-right">Saldo</th></tr></thead>
                <tbody>
                  {dados.contas.map((c) => (
                    <tr key={c.id}>
                      <td className="font-semibold text-nexus-petrol">{c.nome}</td>
                      <td>{c.banco || '—'}</td>
                      <td className="text-right tabular-nums">{formatMoneyBRL(c.saldo)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="mt-5 flex flex-wrap gap-2">
            <Link to="/financeiro/inadimplencia" className="erp-btn-primary"><AlertTriangle className="h-4 w-4" /> Inadimplência e cobrança</Link>
            <Link to="/financeiro/aprovacoes" className="erp-btn-primary"><ShieldCheck className="h-4 w-4" /> Aprovações de pagamento</Link>
            <Link to="/financeiro/contratos" className="erp-btn-primary"><Landmark className="h-4 w-4" /> Aplicações e empréstimos</Link>
          </div>
        </>
      )}
    </div>
  );
}

export function FinanceiroInadimplenciaPage() {
  const { dados, erro, loading, carregar } = useCarregar<FinanceiroInadimplencia>(() => financeiroService.getInadimplencia());
  const [msg, setMsg] = useState<string | null>(null);
  const registrar = async (tituloId: number) => {
    try {
      await financeiroService.createAcaoCobranca({
        titulo: tituloId, tipo: 'COBRANCA', canal: 'EMAIL',
        data: new Date().toISOString().slice(0, 10), observacao: 'Cobrança registrada pela régua.',
      });
      setMsg('Ação de cobrança registrada.'); carregar();
    } catch (e) { setMsg(apiErrorMessage(e)); }
  };
  return (
    <div>
      <PageHeader title="Inadimplência e cobrança" description="Títulos vencidos com multa, juros, etapa da régua e última ação." />
      <Estado loading={loading} erro={erro} carregar={carregar} />
      {msg ? <p className="mb-3 text-sm font-semibold text-nexus-petrol">{msg}</p> : null}
      {dados && (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Kpi titulo="Total vencido" valor={formatMoneyBRL(dados.total_vencido)} nota={`${dados.quantidade} título(s)`} alerta />
            <Kpi titulo="Multa + juros" valor={formatMoneyBRL(dados.total_encargos)} />
            <Kpi titulo="Total atualizado" valor={formatMoneyBRL(dados.total_atualizado)} />
            <Kpi titulo="Acima de 90 dias" valor={formatMoneyBRL(dados.faixas.acima_90)} alerta={Number(dados.faixas.acima_90) > 0} />
          </div>
          {dados.top_devedores.length > 0 && (
            <>
              <h2 className="mb-2 mt-6 text-base font-bold text-nexus-petrol">Maiores devedores</h2>
              <div className="flex flex-wrap gap-2">
                {dados.top_devedores.map((d) => (
                  <span key={d.cliente} className="rounded-full border border-border bg-card px-3 py-1.5 text-[13px]">
                    <strong>{d.cliente}</strong> · <span className="tabular-nums">{formatMoneyBRL(d.valor)}</span> · {d.titulos} título(s) · até {d.maior_atraso_dias}d
                  </span>
                ))}
              </div>
            </>
          )}
          <h2 className="mb-2 mt-6 text-base font-bold text-nexus-petrol">Títulos vencidos</h2>
          {dados.itens.length === 0 ? <EmptyState title="Nenhum título vencido" description="Carteira a receber em dia." /> : (
            <div className="overflow-x-auto rounded-2xl border border-border bg-card">
              <table className="nexus-table w-full min-w-[860px]">
                <thead><tr><th>Cliente</th><th>Vencimento</th><th>Atraso</th><th className="text-right">Valor atualizado</th><th>Régua</th><th>Última ação</th><th>Ações</th></tr></thead>
                <tbody>
                  {dados.itens.map((i) => (
                    <tr key={i.titulo_id}>
                      <td><Link to={`/financeiro/titulos/${i.titulo_id}`} className="font-semibold text-nexus-petrol hover:underline">{i.cliente}</Link>
                        <div className="text-xs text-muted-foreground">Título {i.numero}</div></td>
                      <td className="tabular-nums">{formatDateBr(i.vencimento)}</td>
                      <td><span className="rounded-full bg-red-50 px-2 py-0.5 text-xs font-bold text-destructive">{i.dias_atraso}d</span></td>
                      <td className="text-right tabular-nums">{formatMoneyBRL(i.valor_atualizado)}
                        <div className="text-xs text-muted-foreground">multa {formatMoneyBRL(i.multa)} · juros {formatMoneyBRL(i.juros)}</div></td>
                      <td>{i.etapa_regua}</td>
                      <td>{i.ultima_acao ? `${i.ultima_acao.tipo} · ${formatDateBr(i.ultima_acao.data)}` : '—'}</td>
                      <td><button type="button" onClick={() => void registrar(i.titulo_id)} className="font-semibold text-nexus-orange-strong hover:underline">Registrar cobrança</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}

export function FinanceiroAprovacoesPage() {
  const { dados, erro, loading, carregar } = useCarregar<AprovacaoPagamento[]>(() => financeiroService.listAprovacoes());
  const [msg, setMsg] = useState<string | null>(null);
  const decidir = async (id: number, aprovar: boolean) => {
    try {
      if (aprovar) await financeiroService.aprovarPagamento(id); else await financeiroService.rejeitarPagamento(id);
      setMsg(aprovar ? 'Pagamento aprovado.' : 'Pagamento rejeitado.'); carregar();
    } catch (e) { setMsg(apiErrorMessage(e)); }
  };
  return (
    <div>
      <PageHeader title="Aprovações de pagamento" description="Alçadas: pagamento acima do limite da política só baixa depois de aprovado." />
      <Estado loading={loading} erro={erro} carregar={carregar} />
      {msg ? <p className="mb-3 text-sm font-semibold text-nexus-petrol">{msg}</p> : null}
      {dados && (dados.length === 0 ? <EmptyState title="Nenhuma aprovação" description="Solicitações de alçada aparecem aqui." /> : (
        <div className="overflow-x-auto rounded-2xl border border-border bg-card">
          <table className="nexus-table w-full min-w-[760px]">
            <thead><tr><th>Título</th><th>Fornecedor</th><th className="text-right">Valor</th><th>Status</th><th>Solicitado por</th><th>Ações</th></tr></thead>
            <tbody>
              {dados.map((a) => (
                <tr key={a.id}>
                  <td><Link to={`/financeiro/titulos/${a.titulo}`} className="font-semibold text-nexus-petrol hover:underline">{a.titulo_numero}</Link>
                    <div className="text-xs text-muted-foreground">{a.titulo_descricao}</div></td>
                  <td>{a.fornecedor_nome || '—'}</td>
                  <td className="text-right tabular-nums">{formatMoneyBRL(a.valor)}</td>
                  <td><span className={`rounded-full px-2 py-0.5 text-xs font-bold ${a.status === 'APROVADA' ? 'bg-green-50 text-green-700' : a.status === 'REJEITADA' ? 'bg-red-50 text-destructive' : 'bg-amber-50 text-amber-700'}`}>{a.status_label}</span></td>
                  <td>{a.solicitado_por_nome || '—'}</td>
                  <td>{a.status === 'PENDENTE' ? (
                    <span className="flex gap-3">
                      <button type="button" onClick={() => void decidir(a.id, true)} className="inline-flex items-center gap-1 font-semibold text-green-700 hover:underline"><Check className="h-4 w-4" /> Aprovar</button>
                      <button type="button" onClick={() => void decidir(a.id, false)} className="inline-flex items-center gap-1 font-semibold text-destructive hover:underline"><X className="h-4 w-4" /> Rejeitar</button>
                    </span>) : (a.decidido_por_nome || '—')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
    </div>
  );
}

export function FinanceiroContratosPage() {
  const { dados, erro, loading, carregar } = useCarregar<ContratoFinanceiro[]>(() => financeiroService.listContratos());
  const [form, setForm] = useState({ tipo: 'APLICACAO', instituicao: '', valor_principal: '', saldo_atual: '', taxa: '0', vencimento: '' });
  const [msg, setMsg] = useState<string | null>(null);
  const salvar = async () => {
    try {
      await financeiroService.createContrato({
        tipo: form.tipo, instituicao: form.instituicao,
        valor_principal: form.valor_principal || '0', saldo_atual: form.saldo_atual || form.valor_principal || '0',
        taxa_juros_mes_percentual: form.taxa || '0',
        data_inicio: new Date().toISOString().slice(0, 10),
        data_vencimento: form.vencimento || null,
      });
      setMsg('Contrato cadastrado.'); setForm({ ...form, instituicao: '', valor_principal: '', saldo_atual: '' }); carregar();
    } catch (e) { setMsg(apiErrorMessage(e)); }
  };
  const input = 'h-10 w-full rounded-xl border border-border bg-card px-3 text-sm';
  return (
    <div>
      <PageHeader title="Aplicações e empréstimos" description="Contratos financeiros, saldos e taxas — controle gerencial, sem integração bancária." />
      <Estado loading={loading} erro={erro} carregar={carregar} />
      {msg ? <p className="mb-3 text-sm font-semibold text-nexus-petrol">{msg}</p> : null}
      <div className="mb-5 grid grid-cols-2 gap-3 rounded-2xl border border-border bg-card p-4 lg:grid-cols-7">
        <select className={input} value={form.tipo} onChange={(e) => setForm({ ...form, tipo: e.target.value })}>
          <option value="APLICACAO">Aplicação</option><option value="EMPRESTIMO">Empréstimo</option><option value="FINANCIAMENTO">Financiamento</option>
        </select>
        <input className={input} placeholder="Instituição" value={form.instituicao} onChange={(e) => setForm({ ...form, instituicao: e.target.value })} />
        <input className={input} placeholder="Valor principal" inputMode="decimal" value={form.valor_principal} onChange={(e) => setForm({ ...form, valor_principal: e.target.value })} />
        <input className={input} placeholder="Saldo atual" inputMode="decimal" value={form.saldo_atual} onChange={(e) => setForm({ ...form, saldo_atual: e.target.value })} />
        <input className={input} placeholder="Taxa %/mês" inputMode="decimal" value={form.taxa} onChange={(e) => setForm({ ...form, taxa: e.target.value })} />
        <input className={input} type="date" value={form.vencimento} onChange={(e) => setForm({ ...form, vencimento: e.target.value })} />
        <button type="button" onClick={() => void salvar()} className="erp-btn-primary justify-center"><Plus className="h-4 w-4" /> Cadastrar</button>
      </div>
      {dados && (dados.length === 0 ? <EmptyState title="Nenhum contrato financeiro" /> : (
        <div className="overflow-x-auto rounded-2xl border border-border bg-card">
          <table className="nexus-table w-full min-w-[820px]">
            <thead><tr><th>Tipo</th><th>Instituição</th><th className="text-right">Principal</th><th className="text-right">Saldo atual</th><th className="text-right">Taxa %/mês</th><th>Vencimento</th><th>Status</th></tr></thead>
            <tbody>
              {dados.map((c) => (
                <tr key={c.id}>
                  <td>{c.tipo === 'APLICACAO' ? <ArrowUpCircle className="mr-1 inline h-4 w-4 text-green-700" /> : <ArrowDownCircle className="mr-1 inline h-4 w-4 text-destructive" />}{c.tipo_label}</td>
                  <td className="font-semibold text-nexus-petrol">{c.instituicao}<div className="text-xs font-normal text-muted-foreground">{c.descricao}</div></td>
                  <td className="text-right tabular-nums">{formatMoneyBRL(c.valor_principal)}</td>
                  <td className="text-right tabular-nums">{formatMoneyBRL(c.saldo_atual)}</td>
                  <td className="text-right tabular-nums">{Number(c.taxa_juros_mes_percentual).toLocaleString('pt-BR')}</td>
                  <td className="tabular-nums">{c.data_vencimento ? formatDateBr(c.data_vencimento) : '—'}</td>
                  <td><span className="rounded-full bg-green-50 px-2 py-0.5 text-xs font-bold text-green-700">{c.status_label}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
      <p className="mt-4 flex items-center gap-2 text-sm text-muted-foreground"><Wallet className="h-4 w-4" /> Saldos entram no Painel Financeiro.</p>
    </div>
  );
}
