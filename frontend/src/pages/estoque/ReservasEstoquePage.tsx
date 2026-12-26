import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CalendarClock, CheckCircle2, PackageSearch, XCircle } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { estoqueAvancadoService } from '@/services/api/estoqueAvancado';
import type {
  DepositoEstoque,
  ReservaEstoque,
  ResumoReservasEstoque,
  StatusReservaEstoque,
} from '@/types/estoqueAvancado';
import type { Produto } from '@/types';
import {
  KpiCard,
  ProdutoBuscaSelect,
  fmtData,
  fmtQtd,
  inputClass,
  labelClass,
  mensagemErroApi,
} from './shared';

/**
 * Reservas de estoque (Onda 2, Modulo 7) — compromisso pre-NF-e para
 * pedido de venda: reduz o disponivel sem baixar o saldo fisico.
 * O compromisso de NF-e continua nos Atendimentos Operacionais.
 */
const ReservasEstoquePage = () => {
  const navigate = useNavigate();
  const [reservas, setReservas] = useState<ReservaEstoque[]>([]);
  const [resumo, setResumo] = useState<ResumoReservasEstoque | null>(null);
  const [depositos, setDepositos] = useState<DepositoEstoque[]>([]);
  const [busca, setBusca] = useState('');
  const [statusFiltro, setStatusFiltro] = useState<StatusReservaEstoque | ''>('');
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [salvando, setSalvando] = useState(false);

  const [produto, setProduto] = useState<Produto | null>(null);
  const [quantidade, setQuantidade] = useState('');
  const [pedidoId, setPedidoId] = useState('');
  const [corridaId, setCorridaId] = useState('');
  const [depositoId, setDepositoId] = useState('');
  const [validade, setValidade] = useState('');
  const [observacao, setObservacao] = useState('');

  const carregar = useCallback(async () => {
    try {
      const [lista, resumoAtual, deps] = await Promise.all([
        estoqueAvancadoService.listReservas({ search: busca || undefined, status: statusFiltro }),
        estoqueAvancadoService.resumoReservas(),
        estoqueAvancadoService.listDepositos(),
      ]);
      setReservas(lista);
      setResumo(resumoAtual);
      setDepositos(deps);
      setErro('');
    } catch {
      setErro('Não foi possível carregar as reservas. Tente recarregar a página.');
    }
  }, [busca, statusFiltro]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const executar = async (acao: () => Promise<void>, sucesso: string) => {
    setSalvando(true);
    setAviso('');
    try {
      await acao();
      setAviso(sucesso);
      await carregar();
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível salvar a reserva. Confira o disponível.'));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Reservas de estoque</h1>
      <p className="mt-1.5 max-w-[820px] text-[15.5px] text-muted-foreground">
        Segure saldo para um pedido de venda antes da NF-e: a reserva reduz o
        disponível sem baixar o saldo físico e expira sozinha após a validade.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}
      {aviso ? (
        <p className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-success">
          {aviso}
        </p>
      ) : null}

      {resumo ? (
        <section aria-label="Resumo de reservas" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard icon={<PackageSearch className="h-4 w-4" />} label="Reservas ativas" value={String(resumo.ativas)} detail={`${resumo.total} no total`} />
          <KpiCard icon={<CheckCircle2 className="h-4 w-4" />} label="Consumidas" value={String(resumo.consumidas)} detail="Viraram atendimento/NF-e" />
          <KpiCard icon={<XCircle className="h-4 w-4" />} label="Canceladas" value={String(resumo.canceladas)} detail="Saldo liberado manualmente" />
          <KpiCard icon={<CalendarClock className="h-4 w-4" />} label="Expiradas" value={String(resumo.expiradas)} detail="Validade vencida, saldo liberado" tom={resumo.expiradas > 0 ? 'alerta' : undefined} />
        </section>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Nova reserva">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">Nova reserva</h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-3">
          <ProdutoBuscaSelect label="Produto da reserva" valueId={produto?.id ?? null} onSelect={setProduto} />
          <label className={labelClass}>
            Quantidade reservada
            <input aria-label="Quantidade reservada" className={inputClass} inputMode="decimal" value={quantidade} onChange={(e) => setQuantidade(e.target.value)} />
          </label>
          <label className={labelClass}>
            Pedido de venda (ID)
            <input aria-label="Pedido de venda" className={inputClass} inputMode="numeric" placeholder="ID do pedido (opcional)" value={pedidoId} onChange={(e) => setPedidoId(e.target.value)} />
          </label>
          <label className={labelClass}>
            Corrida (ID)
            <input aria-label="Corrida da reserva" className={inputClass} inputMode="numeric" placeholder="ID da corrida (opcional)" value={corridaId} onChange={(e) => setCorridaId(e.target.value)} />
          </label>
          <label className={labelClass}>
            Depósito
            <select aria-label="Depósito da reserva" className={inputClass} value={depositoId} onChange={(e) => setDepositoId(e.target.value)}>
              <option value="">Sem depósito</option>
              {depositos.map((d) => (
                <option key={d.id} value={d.id}>{d.codigo} — {d.nome}</option>
              ))}
            </select>
          </label>
          <label className={labelClass}>
            Validade da reserva
            <input aria-label="Validade da reserva" type="date" className={inputClass} value={validade} onChange={(e) => setValidade(e.target.value)} />
          </label>
          <label className={`${labelClass} sm:col-span-3`}>
            Observação
            <input aria-label="Observação da reserva" className={inputClass} placeholder="Ex.: aguardando liberação do cliente…" value={observacao} onChange={(e) => setObservacao(e.target.value)} />
          </label>
        </div>
        <button
          type="button"
          disabled={salvando || !produto || !quantidade}
          className="mt-4 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
          onClick={() =>
            void executar(async () => {
              await estoqueAvancadoService.createReserva({
                produto: produto?.id,
                quantidade,
                pedido_venda: pedidoId ? Number(pedidoId) : null,
                corrida: corridaId ? Number(corridaId) : null,
                deposito: depositoId ? Number(depositoId) : null,
                validade: validade || null,
                observacao: observacao.trim(),
              });
              setQuantidade(''); setObservacao('');
            }, 'Reserva criada — o disponível do produto já reflete a reserva.')
          }
        >
          Reservar estoque
        </button>
      </section>

      <section className="nexus-card mt-6 p-5" aria-label="Reservas">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">Reservas</h2>
        <div className="mt-4 flex flex-wrap gap-3">
          <input
            aria-label="Buscar reserva"
            className={`${inputClass} max-w-[380px]`}
            placeholder="Buscar por produto, pedido ou cliente…"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
          />
          <select
            aria-label="Filtrar reservas por status"
            className={`${inputClass} max-w-[220px]`}
            value={statusFiltro}
            onChange={(e) => setStatusFiltro(e.target.value as StatusReservaEstoque | '')}
          >
            <option value="">Todos os status</option>
            <option value="ATIVA">Ativa</option>
            <option value="CONSUMIDA">Consumida</option>
            <option value="CANCELADA">Cancelada</option>
            <option value="EXPIRADA">Expirada</option>
          </select>
        </div>
        {reservas.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">Nenhuma reserva encontrada.</p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <DataTable className="min-w-[980px]">
              <thead>
                <tr>
                  <th>Produto</th>
                  <th>Pedido / cliente</th>
                  <th>Quantidade</th>
                  <th>Validade</th>
                  <th>Status</th>
                  <th><span className="sr-only">Ações</span></th>
                </tr>
              </thead>
              <tbody>
                {reservas.map((r) => (
                  <tr
                    key={r.id}
                    className="cursor-pointer"
                    title={`Ver movimentações de ${r.produto_codigo}`}
                    onClick={() => navigate(`/estoque/kardex?produto_id=${r.produto}`)}
                  >
                    <td>
                      <div className="font-semibold leading-snug">{r.produto_descricao}</div>
                      <div className="mt-0.5 font-mono text-xs text-muted-foreground">
                        {r.produto_codigo}
                        {r.corrida_numero ? ` · corrida ${r.corrida_numero}` : ''}
                        {r.deposito_nome ? ` · ${r.deposito_nome}` : ''}
                      </div>
                    </td>
                    <td>
                      <div className="font-medium">{r.cliente_nome || 'Cliente não informado'}</div>
                      <div className="text-xs text-muted-foreground">
                        {r.pedido_venda_numero ? `Pedido ${r.pedido_venda_numero}` : 'Sem pedido vinculado'}
                        {r.observacao ? ` · ${r.observacao}` : ''}
                      </div>
                    </td>
                    <td className="tabular-nums font-bold">{fmtQtd(r.quantidade)}</td>
                    <td className="tabular-nums">{fmtData(r.validade)}</td>
                    <td>
                      <span className="inline-flex whitespace-nowrap rounded-full bg-muted px-2 py-0.5 text-[11px] font-semibold text-muted-foreground">
                        {r.status_label}
                      </span>
                    </td>
                    <td>
                      {r.status === 'ATIVA' ? (
                        <div className="flex justify-end gap-1" onClick={(e) => e.stopPropagation()}>
                          <button
                            type="button"
                            disabled={salvando}
                            className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold disabled:opacity-60"
                            onClick={() =>
                              void executar(
                                async () => { await estoqueAvancadoService.consumirReserva(r.id); },
                                'Reserva consumida.',
                              )
                            }
                          >
                            Consumir
                          </button>
                          <button
                            type="button"
                            disabled={salvando}
                            className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold disabled:opacity-60"
                            onClick={() =>
                              void executar(
                                async () => { await estoqueAvancadoService.cancelarReserva(r.id); },
                                'Reserva cancelada — saldo liberado.',
                              )
                            }
                          >
                            Cancelar
                          </button>
                        </div>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </div>
        )}
      </section>
    </div>
  );
};

export default ReservasEstoquePage;
