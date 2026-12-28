import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRightLeft,
  Boxes,
  CalendarClock,
  ClipboardCheck,
  PackageSearch,
  PiggyBank,
  TrendingDown,
  Warehouse,
} from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { estoqueAvancadoService } from '@/services/api/estoqueAvancado';
import type {
  DepositoEstoque,
  LocalizacaoEstoque,
  MovimentacaoEstoqueManual,
  PainelEstoqueAvancado,
  ParametroEstoqueProduto,
  ProdutoEstoqueAvancado,
} from '@/types/estoqueAvancado';
import type { Produto } from '@/types';
import {
  KpiCard,
  ProdutoBuscaSelect,
  SituacaoBadge,
  fmtData,
  fmtMoeda,
  fmtQtd,
  inputClass,
  labelClass,
  mensagemErroApi,
} from './shared';

/**
 * Estoque avancado (Onda 2, Modulo 7) — pagina dedicada com breadcrumb
 * (via shell), sem modal: KPIs no padrao BI, alertas de reposicao
 * (minimo/maximo/ponto de pedido), curva ABC, giro/idade, saldos por
 * deposito/localizacao, parametros por produto, depositos/localizacoes
 * e movimentacoes manuais rastreaveis (tambem no kardex).
 */
const EstoqueAvancadoPage = () => {
  const navigate = useNavigate();
  const [painel, setPainel] = useState<PainelEstoqueAvancado | null>(null);
  const [depositos, setDepositos] = useState<DepositoEstoque[]>([]);
  const [localizacoes, setLocalizacoes] = useState<LocalizacaoEstoque[]>([]);
  const [parametros, setParametros] = useState<ParametroEstoqueProduto[]>([]);
  const [movimentacoes, setMovimentacoes] = useState<MovimentacaoEstoqueManual[]>([]);
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [salvando, setSalvando] = useState(false);

  const [depCodigo, setDepCodigo] = useState('');
  const [depNome, setDepNome] = useState('');
  const [locDeposito, setLocDeposito] = useState('');
  const [locCodigo, setLocCodigo] = useState('');
  const [locDescricao, setLocDescricao] = useState('');

  const [paramProduto, setParamProduto] = useState<Produto | null>(null);
  const [paramMinimo, setParamMinimo] = useState('');
  const [paramMaximo, setParamMaximo] = useState('');
  const [paramPonto, setParamPonto] = useState('');
  const [paramLead, setParamLead] = useState('');
  const [paramLote, setParamLote] = useState('');
  const [paramDeposito, setParamDeposito] = useState('');
  const [paramLocalizacao, setParamLocalizacao] = useState('');

  const [movProduto, setMovProduto] = useState<Produto | null>(null);
  const [movCorrida, setMovCorrida] = useState('');
  const [movTipo, setMovTipo] = useState('ENTRADA_MANUAL');
  const [movQuantidade, setMovQuantidade] = useState('');
  const [movDeposito, setMovDeposito] = useState('');
  const [movLocalizacao, setMovLocalizacao] = useState('');
  const [movMotivo, setMovMotivo] = useState('');

  const carregar = useCallback(async () => {
    try {
      const [painelAtual, deps, locs, params, movs] = await Promise.all([
        estoqueAvancadoService.painel(),
        estoqueAvancadoService.listDepositos(),
        estoqueAvancadoService.listLocalizacoes(),
        estoqueAvancadoService.listParametros(),
        estoqueAvancadoService.listMovimentacoes(),
      ]);
      setPainel(painelAtual);
      setDepositos(deps);
      setLocalizacoes(locs);
      setParametros(params);
      setMovimentacoes(movs);
      setErro('');
    } catch {
      setErro('Não foi possível carregar o estoque avançado. Tente recarregar a página.');
    }
  }, []);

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
      setErro(mensagemErroApi(e, 'Não foi possível salvar. Confira os dados e tente de novo.'));
    } finally {
      setSalvando(false);
    }
  };

  const abrirKardex = (produto: ProdutoEstoqueAvancado) =>
    navigate(`/estoque/kardex?produto_id=${produto.produto_id}`);

  const kpis = painel?.kpis;

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Reposição e depósitos</h1>
      <p className="mt-1.5 max-w-[820px] text-[15.5px] text-muted-foreground">
        Reposição por mínimo, máximo e ponto de pedido, curva ABC, giro e idade do
        estoque, saldos por depósito e localização e movimentações manuais com
        rastreabilidade. O saldo físico continua sendo o de produto + corrida.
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
        <section aria-label="Indicadores de estoque" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
          <KpiCard
            icon={<PiggyBank className="h-4 w-4" />}
            label="Valor em estoque (custo)"
            value={fmtMoeda(kpis.valor_estoque_custo)}
            detail={`Venda: ${fmtMoeda(kpis.valor_estoque_venda)} · ${kpis.produtos_com_saldo} produto(s) com saldo`}
          />
          <KpiCard
            icon={<AlertTriangle className="h-4 w-4" />}
            label="Abaixo do ponto de pedido"
            value={String(kpis.abaixo_ponto_pedido)}
            detail={`${kpis.acima_maximo} acima do máximo · ${kpis.saldo_negativo} com saldo negativo`}
            tom={kpis.abaixo_ponto_pedido > 0 ? 'alerta' : undefined}
          />
          <KpiCard
            icon={<TrendingDown className="h-4 w-4" />}
            label="Sem giro em 12 meses"
            value={String(kpis.sem_giro_365_dias)}
            detail={
              kpis.idade_media_ponderada_dias != null
                ? `Idade média ponderada: ${kpis.idade_media_ponderada_dias} dia(s)`
                : 'Sem data de recebimento para idade média'
            }
            tom={kpis.sem_giro_365_dias > 0 ? 'alerta' : undefined}
          />
          <KpiCard
            icon={<PackageSearch className="h-4 w-4" />}
            label="Reservas ativas"
            value={String(kpis.reservas_ativas)}
            detail={`${fmtMoeda(kpis.valor_reservado_custo)} reservado (custo)`}
          />
          <KpiCard
            icon={<ClipboardCheck className="h-4 w-4" />}
            label="Inventários abertos"
            value={String(kpis.inventarios_abertos)}
            detail={`${kpis.divergencias_pendentes} divergência(s) pendente(s) de ajuste`}
            tom={kpis.divergencias_pendentes > 0 ? 'alerta' : undefined}
          />
        </section>
      ) : null}

      {painel ? (
        <section className="nexus-card mt-6 p-5" aria-label="Alertas de reposição">
          <h2 className="font-display text-base font-semibold text-nexus-petrol">
            Alertas de reposição
          </h2>
          <p className="mt-1 text-[13px] text-muted-foreground">
            Disponível = saldo físico − reservas − compromissos de NF-e. Clique numa
            linha para ver as movimentações do produto.
          </p>
          {painel.alertas_reposicao.length === 0 ? (
            <p className="mt-3 text-[14px] text-muted-foreground">
              Nenhum produto abaixo do ponto de pedido, acima do máximo ou com saldo negativo.
            </p>
          ) : (
            <div className="mt-3 overflow-x-auto">
              <DataTable className="min-w-[980px]">
                <thead>
                  <tr>
                    <th>Produto</th>
                    <th>Disponível</th>
                    <th>Mín / Ponto / Máx</th>
                    <th>Sugestão de compra</th>
                    <th>Prazo de entrega do fornecedor</th>
                    <th>Situação</th>
                  </tr>
                </thead>
                <tbody>
                  {painel.alertas_reposicao.map((p) => (
                    <tr
                      key={p.produto_id}
                      className="cursor-pointer"
                      title={`Ver movimentações de ${p.codigo}`}
                      onClick={() => abrirKardex(p)}
                    >
                      <td>
                        <div className="font-semibold leading-snug">{p.descricao}</div>
                        <div className="mt-0.5 font-mono text-xs text-muted-foreground">
                          {p.codigo} · classe {p.classe_abc}
                          {p.deposito_padrao ? ` · ${p.deposito_padrao}` : ''}
                          {p.localizacao_padrao ? ` / ${p.localizacao_padrao}` : ''}
                        </div>
                      </td>
                      <td className="tabular-nums">
                        <strong>{fmtQtd(p.disponivel)} {p.unidade}</strong>
                        <div className="text-xs text-muted-foreground">
                          saldo {fmtQtd(p.saldo_fisico)} · reservado {fmtQtd(p.reservado)}
                        </div>
                      </td>
                      <td className="tabular-nums">
                        {fmtQtd(p.estoque_minimo)} / {fmtQtd(p.ponto_pedido)} / {fmtQtd(p.estoque_maximo)}
                      </td>
                      <td className="tabular-nums font-semibold">
                        {Number(p.sugestao_compra) > 0 ? `${fmtQtd(p.sugestao_compra)} ${p.unidade}` : '—'}
                      </td>
                      <td className="tabular-nums">{p.lead_time_dias ? `${p.lead_time_dias} dia(s)` : '—'}</td>
                      <td><SituacaoBadge situacao={p.situacao} /></td>
                    </tr>
                  ))}
                </tbody>
              </DataTable>
            </div>
          )}
        </section>
      ) : null}

      {painel ? (
        <div className="mt-6 grid grid-cols-1 gap-6 xl:grid-cols-2">
          <section className="nexus-card p-5" aria-label="Curva ABC">
            <h2 className="font-display text-base font-semibold text-nexus-petrol">
              Curva ABC por valor em estoque
            </h2>
            <div className="mt-3 flex flex-wrap gap-4 text-[13px]">
              {painel.curva_abc_resumo.map((r) => (
                <span key={r.classe}>
                  <strong>Classe {r.classe}:</strong> {r.produtos} produto(s) ·{' '}
                  {fmtMoeda(r.valor_custo)} ({Number(r.participacao_pct).toLocaleString('pt-BR')}%)
                </span>
              ))}
            </div>
            <ul className="mt-3 divide-y divide-border">
              {painel.curva_abc.slice(0, 12).map((p) => (
                <li key={p.produto_id}>
                  <button
                    type="button"
                    className="flex w-full items-center gap-3 py-2.5 text-left"
                    onClick={() => abrirKardex(p)}
                    title={`Ver movimentações de ${p.codigo}`}
                  >
                    <span className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary/10 text-[12px] font-bold text-primary">
                      {p.classe_abc}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-[14px] font-semibold">{p.descricao}</span>
                      <span className="block text-xs text-muted-foreground">
                        {p.codigo} · saldo {fmtQtd(p.saldo_fisico)} {p.unidade} · giro{' '}
                        {p.giro_anual ? `${Number(p.giro_anual).toLocaleString('pt-BR')}x/ano` : '—'}
                        {p.cobertura_dias != null ? ` · cobertura ${p.cobertura_dias} dia(s)` : ''}
                      </span>
                    </span>
                    <span className="shrink-0 text-right">
                      <span className="block text-[14px] font-bold tabular-nums">{fmtMoeda(p.valor_custo)}</span>
                      <span className="block text-xs tabular-nums text-muted-foreground">
                        {Number(p.participacao_acumulada_pct).toLocaleString('pt-BR')}% acumulado
                      </span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </section>

          <section className="nexus-card p-5" aria-label="Idade e depósitos">
            <h2 className="font-display text-base font-semibold text-nexus-petrol">
              Idade do estoque e saldos por depósito
            </h2>
            <ul className="mt-3 divide-y divide-border">
              {painel.idade_estoque.map((f) => (
                <li key={f.faixa} className="flex items-center justify-between gap-3 py-2 text-[14px]">
                  <span className="inline-flex items-center gap-2">
                    <CalendarClock className="h-4 w-4 text-muted-foreground" />
                    {f.rotulo}
                    <span className="text-xs text-muted-foreground">{f.produtos} produto(s)</span>
                  </span>
                  <strong className="tabular-nums">{fmtMoeda(f.valor_custo)}</strong>
                </li>
              ))}
            </ul>
            <ul className="mt-4 divide-y divide-border">
              {painel.saldos_por_deposito.map((d) => (
                <li key={`${d.deposito}-${d.empresa}`} className="flex items-center justify-between gap-3 py-2 text-[14px]">
                  <span className="min-w-0">
                    <span className="inline-flex items-center gap-2 font-semibold">
                      <Warehouse className="h-4 w-4 shrink-0 text-muted-foreground" />
                      {d.deposito}
                    </span>
                    <span className="block truncate text-xs text-muted-foreground">
                      {d.empresa} · {d.produtos} produto(s) · {d.linhas_saldo} saldo(s) de corrida
                      {d.localizacoes.length ? ` · ${d.localizacoes.join(', ')}` : ''}
                    </span>
                  </span>
                  <strong className="shrink-0 tabular-nums">{fmtMoeda(d.valor_custo)}</strong>
                </li>
              ))}
            </ul>
            {painel.sem_giro.length > 0 ? (
              <>
                <h3 className="mt-5 text-[13px] font-semibold uppercase tracking-wide text-muted-foreground">
                  Maiores valores sem giro em 12 meses
                </h3>
                <ul className="mt-2 divide-y divide-border">
                  {painel.sem_giro.slice(0, 6).map((p) => (
                    <li key={p.produto_id}>
                      <button
                        type="button"
                        className="flex w-full items-center justify-between gap-3 py-2 text-left text-[14px]"
                        onClick={() => abrirKardex(p)}
                      >
                        <span className="min-w-0">
                          <span className="block truncate font-semibold">{p.descricao}</span>
                          <span className="block text-xs text-muted-foreground">
                            {p.codigo} · último recebimento {fmtData(p.ultimo_recebimento)}
                          </span>
                        </span>
                        <strong className="shrink-0 tabular-nums">{fmtMoeda(p.valor_custo)}</strong>
                      </button>
                    </li>
                  ))}
                </ul>
              </>
            ) : null}
          </section>
        </div>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Parâmetros de reposição">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">
          Parâmetros de reposição por produto
        </h2>
        <p className="mt-1 text-[13px] text-muted-foreground">
          Mínimo vazio herda o estoque mínimo do cadastro do produto. Ponto de pedido
          vazio usa o mínimo como gatilho do alerta.
        </p>
        {parametros.length > 0 ? (
          <ul className="mt-4 divide-y divide-border">
            {parametros.map((p) => (
              <li key={p.id} className="flex flex-wrap items-center gap-3 py-2.5 text-[14px]">
                <span className="min-w-[240px] flex-1">
                  <strong>{p.produto_descricao}</strong>
                  <span className="block text-xs text-muted-foreground">
                    {p.produto_codigo}
                    {p.deposito_padrao_nome ? ` · ${p.deposito_padrao_nome}` : ''}
                    {p.localizacao_padrao_codigo ? ` / ${p.localizacao_padrao_codigo}` : ''}
                  </span>
                </span>
                <span className="tabular-nums text-[13px]">
                  mín {fmtQtd(p.estoque_minimo ?? p.produto_estoque_minimo_legado)} · ponto{' '}
                  {fmtQtd(p.ponto_pedido)} · máx {fmtQtd(p.estoque_maximo)} · disponível{' '}
                  <strong>{fmtQtd(p.disponivel.disponivel)}</strong>
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-3 text-[14px] text-muted-foreground">
            Nenhum parâmetro cadastrado ainda — os alertas usam o estoque mínimo do produto.
          </p>
        )}
        <details className="mt-4">
          <summary className="cursor-pointer text-[14px] font-semibold text-nexus-petrol">
            Novo parâmetro ou editar parâmetro de um produto
          </summary>
        <div className="mt-4 grid gap-4 sm:grid-cols-3">
          <ProdutoBuscaSelect label="Produto do parâmetro" valueId={paramProduto?.id ?? null} onSelect={setParamProduto} />
          <label className={labelClass}>
            Estoque mínimo
            <input aria-label="Estoque mínimo" className={inputClass} inputMode="decimal" value={paramMinimo} onChange={(e) => setParamMinimo(e.target.value)} />
          </label>
          <label className={labelClass}>
            Estoque máximo
            <input aria-label="Estoque máximo" className={inputClass} inputMode="decimal" value={paramMaximo} onChange={(e) => setParamMaximo(e.target.value)} />
          </label>
          <label className={labelClass}>
            Ponto de pedido
            <input aria-label="Ponto de pedido" className={inputClass} inputMode="decimal" value={paramPonto} onChange={(e) => setParamPonto(e.target.value)} />
          </label>
          <label className={labelClass}>
            Prazo de reposição (dias)
            <input aria-label="Prazo de reposição em dias" className={inputClass} inputMode="numeric" value={paramLead} onChange={(e) => setParamLead(e.target.value)} />
          </label>
          <label className={labelClass}>
            Lote de compra
            <input aria-label="Lote de compra" className={inputClass} inputMode="decimal" value={paramLote} onChange={(e) => setParamLote(e.target.value)} />
          </label>
          <label className={labelClass}>
            Depósito padrão
            <select aria-label="Depósito padrão" className={inputClass} value={paramDeposito} onChange={(e) => setParamDeposito(e.target.value)}>
              <option value="">Sem depósito padrão</option>
              {depositos.map((d) => (
                <option key={d.id} value={d.id}>{d.codigo} — {d.nome}</option>
              ))}
            </select>
          </label>
          <label className={labelClass}>
            Localização padrão
            <select aria-label="Localização padrão" className={inputClass} value={paramLocalizacao} onChange={(e) => setParamLocalizacao(e.target.value)}>
              <option value="">Sem localização padrão</option>
              {localizacoes
                .filter((l) => !paramDeposito || l.deposito === Number(paramDeposito))
                .map((l) => (
                  <option key={l.id} value={l.id}>{l.deposito_codigo}/{l.codigo}</option>
                ))}
            </select>
          </label>
        </div>
        <button
          type="button"
          disabled={salvando || !paramProduto}
          className="mt-4 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
          onClick={() =>
            void executar(async () => {
              const existente = parametros.find((p) => p.produto === paramProduto?.id);
              const dados = {
                produto: paramProduto?.id,
                estoque_minimo: paramMinimo || null,
                estoque_maximo: paramMaximo || null,
                ponto_pedido: paramPonto || null,
                lead_time_dias: paramLead ? Number(paramLead) : 0,
                lote_compra: paramLote || null,
                deposito_padrao: paramDeposito ? Number(paramDeposito) : null,
                localizacao_padrao: paramLocalizacao ? Number(paramLocalizacao) : null,
              };
              if (existente) await estoqueAvancadoService.updateParametro(existente.id, dados);
              else await estoqueAvancadoService.createParametro(dados);
            }, 'Parâmetro de reposição salvo.')
          }
        >
          Salvar parâmetro
        </button>
        </details>
      </section>

      <div className="mt-6 grid grid-cols-1 gap-6 xl:grid-cols-2">
        <section className="nexus-card p-5" aria-label="Depósitos e localizações">
          <h2 className="font-display text-base font-semibold text-nexus-petrol">
            Depósitos e localizações
          </h2>
          <ul className="mt-4 divide-y divide-border">
            {depositos.map((d) => (
              <li key={d.id} className="py-2.5 text-[14px]">
                <strong>{d.codigo} — {d.nome}</strong>
                <span className="block text-xs text-muted-foreground">
                  {d.empresa_nome} · {d.localizacoes_count} localização(ões)
                  {localizacoes.filter((l) => l.deposito === d.id).length
                    ? ` · ${localizacoes.filter((l) => l.deposito === d.id).map((l) => l.codigo).join(', ')}`
                    : ''}
                </span>
              </li>
            ))}
          </ul>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <label className={labelClass}>
              Código do depósito
              <input aria-label="Código do depósito" className={inputClass} placeholder="Ex.: MAT" value={depCodigo} onChange={(e) => setDepCodigo(e.target.value)} />
            </label>
            <label className={labelClass}>
              Nome do depósito
              <input aria-label="Nome do depósito" className={inputClass} placeholder="Ex.: Matriz Itaquera" value={depNome} onChange={(e) => setDepNome(e.target.value)} />
            </label>
          </div>
          <button
            type="button"
            disabled={salvando || !depCodigo.trim() || !depNome.trim()}
            className="mt-3 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
            onClick={() =>
              void executar(async () => {
                await estoqueAvancadoService.createDeposito({
                  codigo: depCodigo.trim(), nome: depNome.trim(),
                });
                setDepCodigo(''); setDepNome('');
              }, 'Depósito criado.')
            }
          >
            Criar depósito
          </button>
          <div className="mt-5 grid gap-4 sm:grid-cols-3">
            <label className={labelClass}>
              Depósito da localização
              <select aria-label="Depósito da localização" className={inputClass} value={locDeposito} onChange={(e) => setLocDeposito(e.target.value)}>
                <option value="">Selecione…</option>
                {depositos.map((d) => (
                  <option key={d.id} value={d.id}>{d.codigo} — {d.nome}</option>
                ))}
              </select>
            </label>
            <label className={labelClass}>
              Código da localização
              <input aria-label="Código da localização" className={inputClass} placeholder="Ex.: R1-P2-N3" value={locCodigo} onChange={(e) => setLocCodigo(e.target.value)} />
            </label>
            <label className={labelClass}>
              Descrição da localização
              <input aria-label="Descrição da localização" className={inputClass} value={locDescricao} onChange={(e) => setLocDescricao(e.target.value)} />
            </label>
          </div>
          <button
            type="button"
            disabled={salvando || !locDeposito || !locCodigo.trim()}
            className="mt-3 rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold disabled:opacity-60"
            onClick={() =>
              void executar(async () => {
                await estoqueAvancadoService.createLocalizacao({
                  deposito: Number(locDeposito), codigo: locCodigo.trim(),
                  descricao: locDescricao.trim(),
                });
                setLocCodigo(''); setLocDescricao('');
              }, 'Localização criada.')
            }
          >
            Criar localização
          </button>
        </section>

        <section className="nexus-card p-5" aria-label="Movimentações manuais">
          <h2 className="font-display text-base font-semibold text-nexus-petrol">
            Movimentação manual e transferência
          </h2>
          <p className="mt-1 text-[13px] text-muted-foreground">
            Entrada/saída manual ajusta o saldo da corrida com trilha nas movimentações do estoque.
            Transferência só muda depósito/localização do saldo.
          </p>
          {movimentacoes.length > 0 ? (
            <ul className="mt-4 divide-y divide-border">
              {movimentacoes.slice(0, 8).map((m) => (
                <li key={m.id} className="py-2.5 text-[14px]">
                  <strong>{m.tipo_label}</strong> · {m.produto_descricao}
                  <span className="block text-xs text-muted-foreground">
                    {m.produto_codigo}
                    {m.corrida_numero ? ` · corrida ${m.corrida_numero}` : ''} ·{' '}
                    {fmtQtd(m.quantidade_assinada)} (saldo {fmtQtd(m.saldo_antes)} →{' '}
                    {fmtQtd(m.saldo_depois)})
                    {m.deposito_nome ? ` · ${m.deposito_nome}` : ''}
                    {m.motivo ? ` · ${m.motivo}` : ''}
                    {m.criado_por_nome ? ` · ${m.criado_por_nome}` : ''}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 inline-flex items-center gap-2 text-[14px] text-muted-foreground">
              <Boxes className="h-4 w-4" /> Nenhuma movimentação manual registrada.
            </p>
          )}
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <ProdutoBuscaSelect label="Produto da movimentação" valueId={movProduto?.id ?? null} onSelect={setMovProduto} />
            <label className={labelClass}>
              Código da corrida
              <input aria-label="Corrida da movimentação" className={inputClass} inputMode="numeric" placeholder="Ex.: 123" value={movCorrida} onChange={(e) => setMovCorrida(e.target.value)} />
            </label>
            <label className={labelClass}>
              Tipo
              <select aria-label="Tipo de movimentação" className={inputClass} value={movTipo} onChange={(e) => setMovTipo(e.target.value)}>
                <option value="ENTRADA_MANUAL">Entrada manual</option>
                <option value="SAIDA_MANUAL">Saída manual</option>
                <option value="TRANSFERENCIA">Transferência de depósito/localização</option>
              </select>
            </label>
            <label className={labelClass}>
              Quantidade
              <input aria-label="Quantidade da movimentação" className={inputClass} inputMode="decimal" value={movQuantidade} onChange={(e) => setMovQuantidade(e.target.value)} />
            </label>
            <label className={labelClass}>
              Depósito destino
              <select aria-label="Depósito destino" className={inputClass} value={movDeposito} onChange={(e) => setMovDeposito(e.target.value)}>
                <option value="">Manter atual</option>
                {depositos.map((d) => (
                  <option key={d.id} value={d.id}>{d.codigo} — {d.nome}</option>
                ))}
              </select>
            </label>
            <label className={labelClass}>
              Localização destino
              <select aria-label="Localização destino" className={inputClass} value={movLocalizacao} onChange={(e) => setMovLocalizacao(e.target.value)}>
                <option value="">Manter atual</option>
                {localizacoes
                  .filter((l) => !movDeposito || l.deposito === Number(movDeposito))
                  .map((l) => (
                    <option key={l.id} value={l.id}>{l.deposito_codigo}/{l.codigo}</option>
                  ))}
              </select>
            </label>
            <label className={`${labelClass} sm:col-span-2`}>
              Motivo
              <input aria-label="Motivo da movimentação" className={inputClass} placeholder="Ex.: sobra de obra, avaria, mudança de galpão…" value={movMotivo} onChange={(e) => setMovMotivo(e.target.value)} />
            </label>
          </div>
          <button
            type="button"
            disabled={salvando || !movProduto || !movCorrida}
            className="mt-3 inline-flex items-center gap-2 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
            onClick={() =>
              void executar(async () => {
                await estoqueAvancadoService.createMovimentacao({
                  produto: movProduto?.id,
                  corrida: Number(movCorrida),
                  tipo: movTipo,
                  quantidade: movQuantidade || '0',
                  deposito: movDeposito ? Number(movDeposito) : null,
                  localizacao: movLocalizacao ? Number(movLocalizacao) : null,
                  motivo: movMotivo.trim(),
                });
              }, 'Movimentação registrada e rastreável nas movimentações do estoque.')
            }
          >
            <ArrowRightLeft className="h-4 w-4" /> Registrar movimentação
          </button>
        </section>
      </div>
    </div>
  );
};

export default EstoqueAvancadoPage;
