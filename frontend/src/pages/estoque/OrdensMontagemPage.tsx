import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  Factory,
  PackageSearch,
  Wrench,
} from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { estoqueAvancadoService } from '@/services/api/estoqueAvancado';
import { ordemMontagemService } from '@/services/api/ordemMontagem';
import type { DepositoEstoque } from '@/types/estoqueAvancado';
import type {
  OrdemMontagem,
  PainelMontagem,
  StatusOrdemMontagem,
} from '@/types/ordemMontagem';
import type { Produto } from '@/types';
import {
  KpiCard,
  ProdutoBuscaSelect,
  fmtData,
  fmtMoeda,
  fmtQtd,
  inputClass,
  labelClass,
  mensagemErroApi,
} from './shared';

export function StatusMontagemBadge({ status, label }: { status: string; label: string }) {
  const classe =
    status === 'CONCLUIDA'
      ? 'bg-success-soft text-success-soft-foreground'
      : status === 'EM_MONTAGEM'
        ? 'bg-info-soft text-info-soft-foreground'
        : status === 'CANCELADA'
          ? 'bg-muted text-muted-foreground'
          : 'bg-warning-soft text-warning-soft-foreground';
  return (
    <span
      className={`inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${classe}`}
    >
      {label}
    </span>
  );
}

/**
 * Ordens de Montagem (Onda 2, Modulo 9) — montar conjuntos a partir da
 * composicao (BOM) do produto: reserva componentes, aponta a montagem,
 * baixa o estoque por corrida e entra o produto montado com custo.
 */
const OrdensMontagemPage = () => {
  const navigate = useNavigate();
  const [ordens, setOrdens] = useState<OrdemMontagem[]>([]);
  const [painel, setPainel] = useState<PainelMontagem | null>(null);
  const [depositos, setDepositos] = useState<DepositoEstoque[]>([]);
  const [busca, setBusca] = useState('');
  const [statusFiltro, setStatusFiltro] = useState<StatusOrdemMontagem | ''>('');
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [salvando, setSalvando] = useState(false);

  const [produto, setProduto] = useState<Produto | null>(null);
  const [quantidade, setQuantidade] = useState('');
  const [itemPedidoId, setItemPedidoId] = useState('');
  const [depositoId, setDepositoId] = useState('');
  const [responsavel, setResponsavel] = useState('');
  const [dataPrevista, setDataPrevista] = useState('');
  const [observacao, setObservacao] = useState('');

  const carregar = useCallback(async () => {
    try {
      const [lista, painelAtual, deps] = await Promise.all([
        ordemMontagemService.list({ search: busca || undefined, status: statusFiltro }),
        ordemMontagemService.painel(),
        estoqueAvancadoService.listDepositos(),
      ]);
      setOrdens(lista);
      setPainel(painelAtual);
      setDepositos(deps);
      setErro('');
    } catch {
      setErro('Não foi possível carregar as ordens de montagem. Tente recarregar a página.');
    }
  }, [busca, statusFiltro]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const criar = async (dePedido: boolean) => {
    setSalvando(true);
    setAviso('');
    try {
      const ordem = dePedido
        ? await ordemMontagemService.criarDePedido({
            item_pedido_venda: Number(itemPedidoId),
            quantidade: quantidade || undefined,
            deposito: depositoId ? Number(depositoId) : null,
            responsavel: responsavel.trim(),
            data_prevista: dataPrevista || null,
          })
        : await ordemMontagemService.create({
            produto_final: produto?.id,
            quantidade_planejada: quantidade,
            deposito: depositoId ? Number(depositoId) : null,
            responsavel: responsavel.trim(),
            data_prevista: dataPrevista || null,
            observacao: observacao.trim(),
          });
      setAviso(`Ordem ${ordem.numero} criada com ${ordem.componentes_total} componentes da composição.`);
      setQuantidade('');
      setObservacao('');
      await carregar();
      navigate(`/estoque/montagem/${ordem.id}`);
    } catch (e) {
      setErro(
        mensagemErroApi(
          e,
          'Não foi possível criar a ordem. Confira se o produto tem composição (BOM) ativa.',
        ),
      );
    } finally {
      setSalvando(false);
    }
  };

  const kpis = painel?.kpis;

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Ordens de Montagem</h1>
      <p className="mt-1.5 max-w-[860px] text-[15.5px] text-muted-foreground">
        Monte conjuntos de válvulas, conexões e flanges a partir da composição do
        produto: a ordem reserva os componentes, baixa o estoque por corrida e
        entra o produto montado com o custo real da montagem.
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

      {kpis ? (
        <section aria-label="Resumo de montagem" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard
            icon={<Wrench className="h-4 w-4" />}
            label="Em montagem"
            value={String(kpis.em_montagem)}
            detail={`${kpis.abertas} abertas aguardando início`}
          />
          <KpiCard
            icon={<CalendarClock className="h-4 w-4" />}
            label="Atrasadas"
            value={String(kpis.atrasadas)}
            detail="Data prevista vencida e ordem aberta"
            tom={kpis.atrasadas > 0 ? 'erro' : undefined}
          />
          <KpiCard
            icon={<PackageSearch className="h-4 w-4" />}
            label="Falta de componente"
            value={String(kpis.ordens_com_falta_componente)}
            detail={`Valor em montagem: ${fmtMoeda(kpis.valor_em_montagem)}`}
            tom={kpis.ordens_com_falta_componente > 0 ? 'alerta' : undefined}
          />
          <KpiCard
            icon={<CheckCircle2 className="h-4 w-4" />}
            label="Concluídas no mês"
            value={String(kpis.concluidas_mes)}
            detail={`${fmtQtd(kpis.produzido_mes)} produzidas · custo ${fmtMoeda(kpis.custo_montagem_mes)}`}
            tom="positivo"
          />
        </section>
      ) : null}

      {painel && painel.proximas_entregas.length > 0 ? (
        <section className="nexus-card mt-6 p-5" aria-label="Próximas entregas de montagem">
          <h2 className="font-display text-base font-semibold text-nexus-petrol">
            Próximas entregas
          </h2>
          <ul className="mt-3 divide-y divide-border">
            {painel.proximas_entregas.map((entrega) => (
              <li key={entrega.id}>
                <button
                  type="button"
                  className="flex w-full flex-wrap items-center gap-x-3 gap-y-1 py-2.5 text-left text-[13.5px] hover:bg-muted/40"
                  onClick={() => navigate(`/estoque/montagem/${entrega.id}`)}
                >
                  <span className="font-mono font-semibold">{entrega.numero}</span>
                  <span className="font-medium">{entrega.produto_descricao}</span>
                  <span className="text-muted-foreground">
                    {entrega.cliente_nome || 'Estoque'}
                    {entrega.pedido_numero ? ` · pedido ${entrega.pedido_numero}` : ''}
                  </span>
                  <span className="tabular-nums text-muted-foreground">
                    faltam {fmtQtd(entrega.quantidade_restante)}
                  </span>
                  <span className={entrega.atrasada ? 'font-semibold text-destructive' : 'text-muted-foreground'}>
                    {entrega.atrasada ? (
                      <span className="inline-flex items-center gap-1">
                        <AlertTriangle className="h-3.5 w-3.5" /> atrasada ·{' '}
                      </span>
                    ) : null}
                    {fmtData(entrega.data_prevista)}
                  </span>
                  <StatusMontagemBadge status={entrega.status} label={entrega.status_label} />
                </button>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Nova ordem de montagem">
        <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
          <Factory className="h-4 w-4" /> Nova ordem de montagem
        </h2>
        <p className="mt-1 text-[13px] text-muted-foreground">
          Avulsa para estoque (produto com composição cadastrada) ou direto de um
          item de pedido de venda — neste caso produto, quantidade, cliente e
          empresa vêm do pedido.
        </p>
        <div className="mt-4 grid gap-4 sm:grid-cols-3">
          <ProdutoBuscaSelect
            label="Produto final (conjunto)"
            valueId={produto?.id ?? null}
            onSelect={setProduto}
          />
          <label className={labelClass}>
            Quantidade a montar
            <input
              aria-label="Quantidade a montar"
              className={inputClass}
              inputMode="decimal"
              value={quantidade}
              onChange={(e) => setQuantidade(e.target.value)}
            />
          </label>
          <label className={labelClass}>
            Item do pedido de venda (ID)
            <input
              aria-label="Item do pedido de venda"
              className={inputClass}
              inputMode="numeric"
              placeholder="ID do item (para ordem do pedido)"
              value={itemPedidoId}
              onChange={(e) => setItemPedidoId(e.target.value)}
            />
          </label>
          <label className={labelClass}>
            Depósito do produto montado
            <select
              aria-label="Depósito do produto montado"
              className={inputClass}
              value={depositoId}
              onChange={(e) => setDepositoId(e.target.value)}
            >
              <option value="">Sem depósito</option>
              {depositos.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.codigo} — {d.nome}
                </option>
              ))}
            </select>
          </label>
          <label className={labelClass}>
            Responsável pela montagem
            <input
              aria-label="Responsável pela montagem"
              className={inputClass}
              value={responsavel}
              onChange={(e) => setResponsavel(e.target.value)}
            />
          </label>
          <label className={labelClass}>
            Data prevista
            <input
              aria-label="Data prevista da montagem"
              type="date"
              className={inputClass}
              value={dataPrevista}
              onChange={(e) => setDataPrevista(e.target.value)}
            />
          </label>
          <label className={`${labelClass} sm:col-span-3`}>
            Observação
            <input
              aria-label="Observação da ordem"
              className={inputClass}
              placeholder="Ex.: montar com rosca NPT, conferir certificado…"
              value={observacao}
              onChange={(e) => setObservacao(e.target.value)}
            />
          </label>
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <button
            type="button"
            disabled={salvando || !produto || !quantidade}
            className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
            onClick={() => void criar(false)}
          >
            Criar ordem avulsa
          </button>
          <button
            type="button"
            disabled={salvando || !itemPedidoId}
            className="rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold disabled:opacity-60"
            onClick={() => void criar(true)}
          >
            Criar do item do pedido
          </button>
        </div>
      </section>

      <section className="nexus-card mt-6 p-5" aria-label="Ordens de montagem">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">Ordens</h2>
        <div className="mt-4 flex flex-wrap gap-3">
          <input
            aria-label="Buscar ordem de montagem"
            className={`${inputClass} max-w-[380px]`}
            placeholder="Buscar por número, produto, pedido ou cliente…"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
          />
          <select
            aria-label="Filtrar ordens por status"
            className={`${inputClass} max-w-[220px]`}
            value={statusFiltro}
            onChange={(e) => setStatusFiltro(e.target.value as StatusOrdemMontagem | '')}
          >
            <option value="">Todos os status</option>
            <option value="ABERTA">Aberta</option>
            <option value="EM_MONTAGEM">Em montagem</option>
            <option value="CONCLUIDA">Concluída</option>
            <option value="CANCELADA">Cancelada</option>
          </select>
        </div>
        {ordens.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            Nenhuma ordem de montagem encontrada.
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <DataTable className="min-w-[1080px]">
              <thead>
                <tr>
                  <th>Ordem / produto final</th>
                  <th>Pedido / cliente</th>
                  <th>Produção</th>
                  <th>Componentes</th>
                  <th>Custo</th>
                  <th>Prevista</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {ordens.map((ordem) => (
                  <tr
                    key={ordem.id}
                    className="cursor-pointer"
                    title={`Abrir ${ordem.numero}`}
                    onClick={() => navigate(`/estoque/montagem/${ordem.id}`)}
                  >
                    <td>
                      <div className="font-semibold leading-snug">
                        {ordem.produto_final_descricao}
                      </div>
                      <div className="mt-0.5 font-mono text-xs text-muted-foreground">
                        {ordem.numero} · {ordem.produto_final_codigo} · {ordem.origem_label}
                        {ordem.responsavel ? ` · ${ordem.responsavel}` : ''}
                      </div>
                    </td>
                    <td>
                      <div className="font-medium">
                        {ordem.cliente_nome || 'Estoque (avulsa)'}
                      </div>
                      <div className="text-xs text-muted-foreground">
                        {ordem.pedido_venda_numero
                          ? `Pedido ${ordem.pedido_venda_numero}`
                          : 'Sem pedido vinculado'}
                        {ordem.cliente_cnpj_mascarado
                          ? ` · CNPJ ${ordem.cliente_cnpj_mascarado}`
                          : ''}
                      </div>
                    </td>
                    <td className="tabular-nums">
                      <div className="font-bold">
                        {fmtQtd(ordem.quantidade_produzida)} / {fmtQtd(ordem.quantidade_planejada)}
                      </div>
                      <div className="mt-1 h-1.5 w-28 rounded-full bg-muted">
                        <div
                          className="h-1.5 rounded-full bg-nexus-petrol"
                          style={{
                            width: `${Math.min(Number(ordem.percentual_produzido) || 0, 100)}%`,
                          }}
                        />
                      </div>
                    </td>
                    <td className="tabular-nums">
                      {ordem.componentes_reservados}/{ordem.componentes_total} reservados
                    </td>
                    <td className="tabular-nums">
                      <div className="font-bold">{fmtMoeda(ordem.custo_total)}</div>
                      <div className="text-xs text-muted-foreground">
                        estimado {fmtMoeda(ordem.custo_estimado_componentes)}
                      </div>
                    </td>
                    <td className={`tabular-nums ${ordem.atrasada ? 'font-semibold text-destructive' : ''}`}>
                      {fmtData(ordem.data_prevista)}
                      {ordem.atrasada ? ' · atrasada' : ''}
                    </td>
                    <td>
                      <StatusMontagemBadge status={ordem.status} label={ordem.status_label} />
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

export default OrdensMontagemPage;
