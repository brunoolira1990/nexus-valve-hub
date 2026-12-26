import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  CheckCircle2,
  ClipboardList,
  Factory,
  PackageSearch,
  Play,
  XCircle,
} from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { ordemMontagemService } from '@/services/api/ordemMontagem';
import type {
  AnaliseComponenteMontagem,
  OrdemMontagem,
  RastreabilidadeOrdemMontagem,
} from '@/types/ordemMontagem';
import { StatusMontagemBadge } from './OrdensMontagemPage';
import {
  KpiCard,
  fmtData,
  fmtMoeda,
  fmtQtd,
  inputClass,
  labelClass,
  mensagemErroApi,
} from './shared';

function fmtDataHora(iso?: string | null): string {
  if (!iso) return '—';
  const data = new Date(iso);
  if (Number.isNaN(data.getTime())) return iso;
  return data.toLocaleString('pt-BR', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

/**
 * Detalhe da Ordem de Montagem (Onda 2, Modulo 9): componentes da BOM
 * com disponivel/falta, reserva, apontamentos, conclusao (total ou
 * parcial) com baixa por corrida + entrada do montado, custo e
 * rastreabilidade pedido <-> ordem <-> componentes <-> NF-e.
 */
const OrdemMontagemDetalhePage = () => {
  const navigate = useNavigate();
  const { id } = useParams();
  const ordemId = Number(id);
  const [ordem, setOrdem] = useState<OrdemMontagem | null>(null);
  const [analise, setAnalise] = useState<AnaliseComponenteMontagem[]>([]);
  const [rastreio, setRastreio] = useState<RastreabilidadeOrdemMontagem | null>(null);
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [salvando, setSalvando] = useState(false);

  const [responsavel, setResponsavel] = useState('');
  const [quantidadeProduzida, setQuantidadeProduzida] = useState('');
  const [custoMaoObra, setCustoMaoObra] = useState('');
  const [custoOutros, setCustoOutros] = useState('');
  const [observacao, setObservacao] = useState('');
  const [motivoCancelamento, setMotivoCancelamento] = useState('');

  const carregar = useCallback(async () => {
    if (!ordemId) return;
    try {
      const [dados, analiseAtual, rastreioAtual] = await Promise.all([
        ordemMontagemService.get(ordemId),
        ordemMontagemService.analiseComponentes(ordemId),
        ordemMontagemService.rastreabilidade(ordemId),
      ]);
      setOrdem(dados);
      setAnalise(analiseAtual);
      setRastreio(rastreioAtual);
      setResponsavel((atual) => atual || dados.responsavel || '');
      setErro('');
    } catch {
      setErro('Não foi possível carregar a ordem de montagem.');
    }
  }, [ordemId]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const executar = async (acao: () => Promise<OrdemMontagem>, sucesso: string) => {
    setSalvando(true);
    setAviso('');
    try {
      await acao();
      setAviso(sucesso);
      await carregar();
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível executar a ação na ordem.'));
    } finally {
      setSalvando(false);
    }
  };

  if (!ordem) {
    return (
      <div className="w-full">
        <Link to="/estoque/montagem" className="inline-flex items-center gap-1 text-[13.5px] font-semibold text-nexus-petrol">
          <ArrowLeft className="h-4 w-4" /> Ordens de Montagem
        </Link>
        {erro ? (
          <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
            {erro}
          </p>
        ) : (
          <p className="mt-4 text-[14px] text-muted-foreground">Carregando ordem…</p>
        )}
      </div>
    );
  }

  const encerrada = ordem.status === 'CONCLUIDA' || ordem.status === 'CANCELADA';
  const analisePorItem = new Map(analise.map((linha) => [linha.item_id, linha]));
  const faltas = analise.filter((linha) => !linha.atende);

  return (
    <div className="w-full">
      <Link to="/estoque/montagem" className="inline-flex items-center gap-1 text-[13.5px] font-semibold text-nexus-petrol">
        <ArrowLeft className="h-4 w-4" /> Ordens de Montagem
      </Link>
      <div className="mt-2 flex flex-wrap items-center gap-3">
        <h1 className="nexus-heading-xl">{ordem.numero}</h1>
        <StatusMontagemBadge status={ordem.status} label={ordem.status_label} />
        {ordem.atrasada ? (
          <span className="text-[13px] font-semibold text-destructive">
            Atrasada · prevista {fmtData(ordem.data_prevista)}
          </span>
        ) : null}
      </div>
      <p className="mt-1.5 max-w-[860px] text-[15.5px] text-muted-foreground">
        <span className="font-semibold text-foreground">{ordem.produto_final_descricao}</span>{' '}
        <span className="font-mono text-[13px]">{ordem.produto_final_codigo}</span> ·{' '}
        {ordem.composicao_nome} · {ordem.origem_label}
        {ordem.pedido_venda_numero ? ` · pedido ${ordem.pedido_venda_numero}` : ''}
        {ordem.cliente_nome ? ` · ${ordem.cliente_nome}` : ''}
        {ordem.cliente_cnpj_mascarado ? ` (CNPJ ${ordem.cliente_cnpj_mascarado})` : ''}
        {ordem.deposito_nome ? ` · depósito ${ordem.deposito_nome}` : ''}
        {ordem.corrida_montado_numero ? ` · corrida do montado ${ordem.corrida_montado_numero}` : ''}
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

      <section aria-label="Resumo da ordem" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          icon={<Factory className="h-4 w-4" />}
          label="Produção"
          value={`${fmtQtd(ordem.quantidade_produzida)} / ${fmtQtd(ordem.quantidade_planejada)}`}
          detail={`${Number(ordem.percentual_produzido).toLocaleString('pt-BR')}% · faltam ${fmtQtd(ordem.quantidade_restante)}`}
        />
        <KpiCard
          icon={<PackageSearch className="h-4 w-4" />}
          label="Componentes"
          value={`${ordem.componentes_reservados}/${ordem.componentes_total} reservados`}
          detail={
            faltas.length > 0
              ? `Falta saldo em ${faltas.length} componente(s)`
              : 'Disponível cobre a ordem'
          }
          tom={faltas.length > 0 && !encerrada ? 'alerta' : undefined}
        />
        <KpiCard
          icon={<ClipboardList className="h-4 w-4" />}
          label="Custo da montagem"
          value={fmtMoeda(ordem.custo_total)}
          detail={`Componentes ${fmtMoeda(ordem.custo_componentes)} · mão de obra ${fmtMoeda(ordem.custo_mao_obra)} · outros ${fmtMoeda(ordem.custo_outros)}`}
        />
        <KpiCard
          icon={<CheckCircle2 className="h-4 w-4" />}
          label="Custo unitário montado"
          value={fmtMoeda(ordem.custo_unitario_montado)}
          detail={`Cadastro do produto: ${fmtMoeda(ordem.produto_final_preco_custo)} · estimado componentes ${fmtMoeda(ordem.custo_estimado_componentes)}`}
        />
      </section>

      <section className="nexus-card mt-6 p-5" aria-label="Componentes da ordem">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">
          Componentes (composição)
        </h2>
        <div className="mt-3 overflow-x-auto">
          <DataTable className="min-w-[1020px]">
            <thead>
              <tr>
                <th>Componente</th>
                <th>Por unidade</th>
                <th>Necessário</th>
                <th>Reservado</th>
                <th>Baixado</th>
                <th>Disponível</th>
                <th>Falta</th>
                <th>Custo estimado</th>
              </tr>
            </thead>
            <tbody>
              {ordem.componentes.map((item) => {
                const linha = analisePorItem.get(item.id);
                return (
                  <tr
                    key={item.id}
                    className="cursor-pointer"
                    title={`Ver movimentações de ${item.componente_codigo}`}
                    onClick={() => navigate(`/estoque/kardex?produto_id=${item.componente_produto}`)}
                  >
                    <td>
                      <div className="font-semibold leading-snug">{item.componente_descricao}</div>
                      <div className="mt-0.5 font-mono text-xs text-muted-foreground">
                        {item.componente_codigo}
                        {item.reserva_status ? ` · reserva ${item.reserva_status.toLowerCase()}` : ''}
                        {item.perda_percentual ? ` · perda ${item.perda_percentual}%` : ''}
                      </div>
                    </td>
                    <td className="tabular-nums">{fmtQtd(item.quantidade_por_unidade)}</td>
                    <td className="tabular-nums font-bold">{fmtQtd(item.quantidade_necessaria)}</td>
                    <td className="tabular-nums">{fmtQtd(item.quantidade_reservada)}</td>
                    <td className="tabular-nums">{fmtQtd(item.quantidade_baixada)}</td>
                    <td className="tabular-nums">{linha ? fmtQtd(linha.disponivel) : '—'}</td>
                    <td className={`tabular-nums ${linha && !linha.atende ? 'font-bold text-destructive' : ''}`}>
                      {linha ? fmtQtd(linha.faltante) : '—'}
                    </td>
                    <td className="tabular-nums">{fmtMoeda(item.custo_estimado)}</td>
                  </tr>
                );
              })}
            </tbody>
          </DataTable>
        </div>
      </section>

      {!encerrada ? (
        <section className="nexus-card mt-6 p-5" aria-label="Ações da montagem">
          <h2 className="font-display text-base font-semibold text-nexus-petrol">
            Montagem
          </h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            <label className={labelClass}>
              Responsável
              <input
                aria-label="Responsável pela montagem"
                className={inputClass}
                value={responsavel}
                onChange={(e) => setResponsavel(e.target.value)}
              />
            </label>
            <label className={labelClass}>
              Quantidade produzida (conclusão)
              <input
                aria-label="Quantidade produzida"
                className={inputClass}
                inputMode="decimal"
                placeholder={`Vazio = restante (${fmtQtd(ordem.quantidade_restante)})`}
                value={quantidadeProduzida}
                onChange={(e) => setQuantidadeProduzida(e.target.value)}
              />
            </label>
            <label className={labelClass}>
              Observação do apontamento
              <input
                aria-label="Observação do apontamento"
                className={inputClass}
                value={observacao}
                onChange={(e) => setObservacao(e.target.value)}
              />
            </label>
            <label className={labelClass}>
              Custo de mão de obra (R$)
              <input
                aria-label="Custo de mão de obra"
                className={inputClass}
                inputMode="decimal"
                value={custoMaoObra}
                onChange={(e) => setCustoMaoObra(e.target.value)}
              />
            </label>
            <label className={labelClass}>
              Outros custos (R$)
              <input
                aria-label="Outros custos da montagem"
                className={inputClass}
                inputMode="decimal"
                value={custoOutros}
                onChange={(e) => setCustoOutros(e.target.value)}
              />
            </label>
            <label className={labelClass}>
              Motivo do cancelamento
              <input
                aria-label="Motivo do cancelamento"
                className={inputClass}
                value={motivoCancelamento}
                onChange={(e) => setMotivoCancelamento(e.target.value)}
              />
            </label>
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            <button
              type="button"
              disabled={salvando}
              className="inline-flex items-center gap-1.5 rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold disabled:opacity-60"
              onClick={() =>
                void executar(
                  () => ordemMontagemService.reservar(ordem.id),
                  'Componentes reservados — o disponível já reflete a reserva.',
                )
              }
            >
              <PackageSearch className="h-4 w-4" /> Reservar componentes
            </button>
            {ordem.status === 'ABERTA' ? (
              <button
                type="button"
                disabled={salvando}
                className="inline-flex items-center gap-1.5 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
                onClick={() =>
                  void executar(
                    () => ordemMontagemService.iniciar(ordem.id, { responsavel: responsavel.trim() }),
                    'Montagem iniciada.',
                  )
                }
              >
                <Play className="h-4 w-4" /> Iniciar montagem
              </button>
            ) : null}
            <button
              type="button"
              disabled={salvando}
              className="inline-flex items-center gap-1.5 rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold disabled:opacity-60"
              onClick={() =>
                void executar(
                  () =>
                    ordemMontagemService.apontar(ordem.id, {
                      responsavel: responsavel.trim(),
                      observacao: observacao.trim(),
                    }),
                  'Apontamento registrado.',
                )
              }
            >
              <ClipboardList className="h-4 w-4" /> Apontar andamento
            </button>
            {ordem.status === 'EM_MONTAGEM' ? (
              <button
                type="button"
                disabled={salvando}
                className="inline-flex items-center gap-1.5 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
                onClick={() =>
                  void executar(
                    () =>
                      ordemMontagemService.concluir(ordem.id, {
                        quantidade_produzida: quantidadeProduzida || undefined,
                        custo_mao_obra: custoMaoObra || undefined,
                        custo_outros: custoOutros || undefined,
                        responsavel: responsavel.trim(),
                        observacao: observacao.trim(),
                      }),
                    'Conclusão registrada: componentes baixados e produto montado em estoque.',
                  )
                }
              >
                <CheckCircle2 className="h-4 w-4" /> Concluir montagem
              </button>
            ) : null}
            <button
              type="button"
              disabled={salvando}
              className="inline-flex items-center gap-1.5 rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold text-destructive disabled:opacity-60"
              onClick={() =>
                void executar(
                  () => ordemMontagemService.cancelar(ordem.id, motivoCancelamento.trim()),
                  'Ordem cancelada e reservas liberadas.',
                )
              }
            >
              <XCircle className="h-4 w-4" /> Cancelar ordem
            </button>
          </div>
          <p className="mt-3 text-[13px] text-muted-foreground">
            Concluir baixa os componentes por corrida (mais antiga primeiro) e dá
            entrada no produto montado na corrida {ordem.numero}. Quantidade menor
            que o restante é conclusão parcial e a ordem segue em montagem.
          </p>
        </section>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Apontamentos da montagem">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">Apontamentos</h2>
        {ordem.apontamentos.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">Nenhum apontamento ainda.</p>
        ) : (
          <ul className="mt-3 divide-y divide-border">
            {ordem.apontamentos.map((apontamento) => (
              <li key={apontamento.id} className="py-2.5 text-[13.5px]">
                <span className="font-semibold">{apontamento.tipo_label}</span>
                <span className="text-muted-foreground">
                  {' '}· {fmtDataHora(apontamento.registrado_em)}
                  {apontamento.responsavel ? ` · ${apontamento.responsavel}` : ''}
                  {apontamento.quantidade_produzida
                    ? ` · produziu ${fmtQtd(apontamento.quantidade_produzida)}`
                    : ''}
                  {apontamento.observacao ? ` · ${apontamento.observacao}` : ''}
                </span>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-3 text-[13px] text-muted-foreground">
          Criada em {fmtDataHora(ordem.criado_em)}
          {ordem.criado_por_nome ? ` por ${ordem.criado_por_nome}` : ''}
          {ordem.iniciada_em ? ` · início ${fmtDataHora(ordem.iniciada_em)}` : ''}
          {ordem.concluida_em ? ` · conclusão ${fmtDataHora(ordem.concluida_em)}` : ''}
          {ordem.cancelada_em
            ? ` · cancelada ${fmtDataHora(ordem.cancelada_em)}${ordem.motivo_cancelamento ? ` (${ordem.motivo_cancelamento})` : ''}`
            : ''}
        </p>
      </section>

      {rastreio ? (
        <section className="nexus-card mt-6 p-5" aria-label="Rastreabilidade da ordem">
          <h2 className="font-display text-base font-semibold text-nexus-petrol">
            Rastreabilidade
          </h2>
          <p className="mt-1 text-[13.5px] text-muted-foreground">
            {rastreio.pedido_venda
              ? `Pedido ${rastreio.pedido_venda.numero} · ${rastreio.pedido_venda.cliente} → `
              : 'Ordem avulsa para estoque → '}
            {rastreio.numero} → corrida do montado{' '}
            {rastreio.produto_final.corrida_montado || '(ainda não concluída)'}
            {rastreio.nfes_pedido.length > 0
              ? ` → NF-e do pedido: ${rastreio.nfes_pedido.map((nf) => nf.numero).join(', ')}`
              : ' → sem NF-e do pedido ainda'}
          </p>
          {rastreio.movimentacoes.length === 0 ? (
            <p className="mt-3 text-[14px] text-muted-foreground">
              Nenhuma movimentação de estoque ainda — nasce na conclusão.
            </p>
          ) : (
            <div className="mt-3 overflow-x-auto">
              <DataTable className="min-w-[820px]">
                <thead>
                  <tr>
                    <th>Movimentação</th>
                    <th>Produto</th>
                    <th>Corrida</th>
                    <th>Quantidade</th>
                    <th>Quando</th>
                  </tr>
                </thead>
                <tbody>
                  {rastreio.movimentacoes.map((mov) => (
                    <tr key={mov.id}>
                      <td className="font-medium">{mov.tipo_label}</td>
                      <td>
                        {mov.produto_descricao}
                        <span className="ml-1 font-mono text-xs text-muted-foreground">
                          {mov.produto_codigo}
                        </span>
                      </td>
                      <td className="font-mono text-[13px]">{mov.corrida_numero || '—'}</td>
                      <td className="tabular-nums font-bold">{fmtQtd(mov.quantidade_assinada)}</td>
                      <td className="tabular-nums">{fmtDataHora(mov.criado_em)}</td>
                    </tr>
                  ))}
                </tbody>
              </DataTable>
            </div>
          )}
        </section>
      ) : null}
    </div>
  );
};

export default OrdemMontagemDetalhePage;
