import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { vendedoresService } from '@/services/api/vendedores';
import type { FaixaComissao, PainelComissoes, Vendedor } from '@/types';

/**
 * Comissões e metas dos vendedores (Onda 2, fila 2026-12-25).
 *
 * Comissão cai no faturamento (NF-e gerada), base sem frete; meta
 * mensal individual e da equipe por empresa; faixa de atingimento
 * sobe o percentual; fechamento gera título a pagar no Financeiro.
 * Vendedor vinculado vê só a própria linha (backend recorta); gestor
 * vê o ranking inteiro e cadastra metas/faixas. Sem modal/submenu.
 */
const moeda = (valor: string | null | undefined) =>
  Number(valor || 0).toLocaleString('pt-BR', {
    style: 'currency',
    currency: 'BRL',
  });

const competenciaAtual = () => {
  const hoje = new Date();
  return `${hoje.getFullYear()}-${String(hoje.getMonth() + 1).padStart(2, '0')}`;
};

const iniciais = (nome: string) =>
  nome
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((parte) => parte[0]?.toUpperCase())
    .join('');

export const ComissoesMetasPage = () => {
  const [competencia, setCompetencia] = useState(competenciaAtual());
  const [tipo, setTipo] = useState<'INTERNO' | 'EXTERNO' | 'TODOS'>('INTERNO');
  const [painel, setPainel] = useState<PainelComissoes | null>(null);
  const [vendedores, setVendedores] = useState<Vendedor[]>([]);
  const [faixas, setFaixas] = useState<FaixaComissao[]>([]);
  const [expandido, setExpandido] = useState<string | null>(null);
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [salvando, setSalvando] = useState(false);

  const [metaVendedorId, setMetaVendedorId] = useState('');
  const [metaValor, setMetaValor] = useState('');
  const [metaEquipeValor, setMetaEquipeValor] = useState('');
  const [faixaVendedorId, setFaixaVendedorId] = useState('');
  const [faixaAtingimento, setFaixaAtingimento] = useState('100');
  const [faixaPercentual, setFaixaPercentual] = useState('');
  const [ajusteVendedorId, setAjusteVendedorId] = useState('');
  const [ajusteValor, setAjusteValor] = useState('');
  const [ajusteDescricao, setAjusteDescricao] = useState('');

  const carregar = useCallback(async () => {
    try {
      const [dados, lista, listaFaixas] = await Promise.all([
        vendedoresService.getPainelComissoes({ competencia, tipo }),
        vendedoresService.list(),
        vendedoresService.getFaixas(),
      ]);
      setPainel(dados);
      setVendedores(lista.filter((v) => v.ativo));
      setFaixas(listaFaixas);
      setErro('');
    } catch {
      setErro('Não foi possível carregar comissões e metas. Tente recarregar.');
    }
  }, [competencia, tipo]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const executar = async (acao: () => Promise<string>) => {
    setSalvando(true);
    setErro('');
    setAviso('');
    try {
      setAviso(await acao());
      await carregar();
    } catch {
      setErro('Não foi possível concluir. Confira os valores e tente de novo.');
    } finally {
      setSalvando(false);
    }
  };

  const salvarMeta = () =>
    executar(async () => {
      if (!metaVendedorId || !metaValor) throw new Error('meta');
      await vendedoresService.salvarMeta({
        vendedor_id: Number(metaVendedorId),
        competencia,
        valor_meta: metaValor.replace(',', '.'),
      });
      setMetaValor('');
      return 'Meta individual salva.';
    });

  const salvarMetaEquipe = () =>
    executar(async () => {
      if (!metaEquipeValor) throw new Error('meta equipe');
      await vendedoresService.salvarMeta({
        vendedor_id: null,
        competencia,
        valor_meta: metaEquipeValor.replace(',', '.'),
      });
      setMetaEquipeValor('');
      return 'Meta da equipe salva.';
    });

  const salvarFaixa = () =>
    executar(async () => {
      if (!faixaVendedorId || !faixaPercentual) throw new Error('faixa');
      await vendedoresService.criarFaixa({
        vendedor_id: Number(faixaVendedorId),
        atingimento_minimo_percentual: faixaAtingimento.replace(',', '.'),
        comissao_percentual: faixaPercentual.replace(',', '.'),
      });
      setFaixaPercentual('');
      return 'Faixa de comissão salva.';
    });

  const registrarAjuste = () =>
    executar(async () => {
      if (!ajusteVendedorId || !ajusteValor) throw new Error('ajuste');
      await vendedoresService.registrarAjuste({
        vendedor_id: Number(ajusteVendedorId),
        competencia,
        tipo: 'ESTORNO_DEVOLUCAO',
        valor: ajusteValor.replace(',', '.'),
        descricao: ajusteDescricao,
      });
      setAjusteValor('');
      setAjusteDescricao('');
      return 'Estorno registrado na competência.';
    });

  const fechar = (vendedorId: number, empresaId: number | null, nome: string) =>
    executar(async () => {
      if (!empresaId) throw new Error('empresa');
      const fechamento = await vendedoresService.fecharComissao({
        vendedor_id: vendedorId,
        empresa_id: empresaId,
        competencia,
      });
      return `Comissão de ${nome} fechada: ${moeda(fechamento.comissao_liquida)}${
        fechamento.titulo_financeiro_id
          ? ` (título a pagar #${fechamento.titulo_financeiro_id} no Financeiro)`
          : ''
      }.`;
    });

  const inputClass =
    'mt-1 w-full rounded-[10px] border border-border bg-card px-3 py-2 text-[14px]';
  const labelClass = 'block text-[13px] font-semibold text-nexus-ink';
  const botaoClass =
    'rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60';

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Comissões e metas</h1>
      <p className="mt-1.5 max-w-[760px] text-[15.5px] text-muted-foreground">
        Comissão sobre o valor faturado com NF-e gerada, sem o frete —
        cai no faturamento, não no recebimento. Bateu a meta, a faixa
        sobe o percentual. O fechamento do mês gera o título a pagar
        no Financeiro.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}
      {aviso ? (
        <p role="status" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-nexus-ink">
          {aviso}
        </p>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Filtros">
        <div className="grid gap-4 sm:grid-cols-3">
          <label className={labelClass}>
            Competência
            <input aria-label="Competência" type="month" className={inputClass}
              value={competencia} onChange={(e) => setCompetencia(e.target.value)} />
          </label>
          <label className={labelClass}>
            Vendedores
            <select aria-label="Vendedores" className={inputClass} value={tipo}
              onChange={(e) => setTipo(e.target.value as typeof tipo)}>
              <option value="INTERNO">Internos</option>
              <option value="EXTERNO">Externos</option>
              <option value="TODOS">Todos</option>
            </select>
          </label>
        </div>
      </section>

      {painel ? (
        <>
          <section className="mt-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Indicadores">
            <article className="nexus-card p-4">
              <p className="text-[12px] font-semibold uppercase tracking-wide text-muted-foreground">
                Faturado no mês (sem frete)
              </p>
              <p className="mt-1 text-[22px] font-bold tabular-nums text-nexus-petrol">
                {moeda(painel.total_base_faturada)}
              </p>
            </article>
            <article className="nexus-card p-4">
              <p className="text-[12px] font-semibold uppercase tracking-wide text-muted-foreground">
                Comissão líquida do mês
              </p>
              <p className="mt-1 text-[22px] font-bold tabular-nums text-nexus-petrol">
                {moeda(painel.total_comissao_liquida)}
              </p>
            </article>
            <article className="nexus-card p-4">
              <p className="text-[12px] font-semibold uppercase tracking-wide text-muted-foreground">
                Bateram a meta
              </p>
              <p className="mt-1 text-[22px] font-bold tabular-nums text-nexus-petrol">
                {painel.vendedores_bateram_meta} de {painel.vendedores_com_meta}
              </p>
            </article>
            <article className="nexus-card p-4">
              <p className="text-[12px] font-semibold uppercase tracking-wide text-muted-foreground">
                Meta da empresa
              </p>
              {(painel.metas_empresa ?? painel.metas_equipe).length === 0 ? (
                <p className="mt-1 text-[13px] text-muted-foreground">
                  Sem meta da empresa neste mês. Cadastre abaixo em Metas do mês.
                </p>
              ) : null}
              {(painel.metas_empresa ?? painel.metas_equipe).map((meta) => {
                const pct = meta.atingimento_percentual
                  ? Number(meta.atingimento_percentual)
                  : null;
                return (
                  <div key={meta.empresa_id} className="mt-2">
                    <p className="text-[13px] tabular-nums text-nexus-ink">
                      {meta.empresa_nome}: <b>{moeda(meta.base_faturada)}</b>
                      {meta.meta_valor ? ` de ${moeda(meta.meta_valor)}` : ' · sem meta'}
                      {pct !== null ? ` · ${pct.toLocaleString('pt-BR')}%` : ''}
                    </p>
                    {meta.meta_valor ? (
                      <>
                        <div className="mt-1 h-2 overflow-hidden rounded-full bg-muted">
                          <div
                            className={`h-full rounded-full ${pct !== null && pct >= 100 ? 'bg-emerald-500' : 'bg-nexus-orange'}`}
                            style={{ width: `${Math.min(pct ?? 0, 100)}%` }}
                          />
                        </div>
                        <p className="mt-1 text-[12px] tabular-nums text-muted-foreground">
                          {meta.falta_para_meta && Number(meta.falta_para_meta) > 0
                            ? `Faltam ${moeda(meta.falta_para_meta)} para a meta da empresa`
                            : 'Meta da empresa batida'}
                        </p>
                      </>
                    ) : null}
                  </div>
                );
              })}
            </article>
          </section>

          <section className="nexus-card mt-6 p-5" aria-label="Ranking de vendedores">
            <h2 className="font-display text-base font-semibold text-nexus-petrol">
              Ranking do mês
            </h2>
            {painel.linhas.length === 0 ? (
              <p className="mt-3 text-[14px] text-muted-foreground">
                Nenhum vendedor ativo neste recorte. Cadastre o vendedor e
                a meta para acompanhar o mês aqui.
              </p>
            ) : (
              <ul className="mt-3 divide-y divide-border">
                {painel.linhas.map((linha) => {
                  const chave = `${linha.vendedor_id}-${linha.empresa_id ?? 0}`;
                  const atingimento = linha.atingimento_percentual
                    ? Number(linha.atingimento_percentual)
                    : null;
                  const aberto = expandido === chave;
                  return (
                    <li key={chave} className="py-3">
                      <div className="flex flex-wrap items-center gap-3">
                        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-nexus-petrol text-[13px] font-bold text-white">
                          {iniciais(linha.vendedor_nome)}
                        </span>
                        <div className="min-w-[200px] flex-1">
                          <p className="truncate text-[14.5px] font-semibold text-nexus-ink">
                            {linha.posicao}º · {linha.vendedor_nome}
                            <span className="ml-2 rounded-full border border-border px-2 py-0.5 text-[12px] font-semibold">
                              {linha.tipo === 'EXTERNO' ? 'Externo' : 'Interno'}
                            </span>
                            {linha.fechamento_status ? (
                              <span className="ml-2 rounded-full bg-emerald-100 px-2 py-0.5 text-[12px] font-semibold text-emerald-800">
                                Fechado
                              </span>
                            ) : null}
                          </p>
                          <p className="truncate text-[13px] text-muted-foreground">
                            {linha.empresa_nome} · {linha.pedidos_faturados} pedido(s)
                            faturado(s) · comissão {linha.comissao_percentual_aplicado}%
                            {linha.comissao_percentual_aplicado !== linha.comissao_percentual_base
                              ? ` (base ${linha.comissao_percentual_base}%)`
                              : ''}
                          </p>
                          {linha.meta_valor ? (
                            <div className="mt-2 max-w-[420px]">
                              <div className="h-2 overflow-hidden rounded-full bg-muted">
                                <div
                                  className={`h-full rounded-full ${atingimento !== null && atingimento >= 100 ? 'bg-emerald-500' : 'bg-nexus-orange'}`}
                                  style={{ width: `${Math.min(atingimento ?? 0, 100)}%` }}
                                />
                              </div>
                              <p className="mt-1 text-[12.5px] tabular-nums text-muted-foreground">
                                {moeda(linha.base_faturada)} de {moeda(linha.meta_valor)}
                                {atingimento !== null
                                  ? ` · ${atingimento.toLocaleString('pt-BR')}%`
                                  : ''}
                                {linha.falta_para_meta && Number(linha.falta_para_meta) > 0
                                  ? ` · faltam ${moeda(linha.falta_para_meta)}`
                                  : ' · meta batida'}
                              </p>
                            </div>
                          ) : (
                            <p className="mt-1 text-[12.5px] text-muted-foreground">
                              Sem meta neste mês · faturado {moeda(linha.base_faturada)}
                            </p>
                          )}
                        </div>
                        <div className="text-right">
                          <p className="text-[16px] font-bold tabular-nums text-nexus-petrol">
                            {moeda(linha.comissao_liquida)}
                          </p>
                          <p className="text-[12.5px] tabular-nums text-muted-foreground">
                            bruta {moeda(linha.comissao_bruta)}
                            {Number(linha.total_estornos) !== 0
                              ? ` · estornos ${moeda(linha.total_estornos)}`
                              : ''}
                          </p>
                        </div>
                        <div className="flex gap-2">
                          <button type="button"
                            className="rounded-[10px] border border-border px-3 py-2 text-[13px] font-semibold"
                            onClick={() => setExpandido(aberto ? null : chave)}>
                            {aberto ? 'Fechar extrato' : 'Extrato'}
                          </button>
                          {!linha.fechamento_status ? (
                            <button type="button" disabled={salvando}
                              className={botaoClass}
                              onClick={() => void fechar(linha.vendedor_id, linha.empresa_id, linha.vendedor_nome)}>
                              Fechar mês
                            </button>
                          ) : null}
                        </div>
                      </div>
                      {aberto ? (
                        <div className="mt-3 rounded-[12px] border border-border p-3.5">
                          {linha.detalhe.length === 0 ? (
                            <p className="text-[13px] text-muted-foreground">
                              Nenhum faturamento com NF-e nesta competência.
                            </p>
                          ) : (
                            <ul className="divide-y divide-border">
                              {linha.detalhe.map((item) => (
                                <li key={item.faturamento_id}
                                  className="flex flex-wrap items-center gap-2 py-2 text-[13px]">
                                  <span className="min-w-[180px] flex-1 truncate font-semibold text-nexus-ink">
                                    {item.pedido_id ? (
                                      <Link className="text-primary hover:underline" to={`/pedidos-venda/${item.pedido_id}`}>
                                        {item.pedido_numero}
                                      </Link>
                                    ) : (
                                      item.pedido_numero
                                    )}{' '}
                                    · {item.cliente_nome}
                                  </span>
                                  <span className="text-muted-foreground">
                                    {item.data.split('-').reverse().join('/')}
                                  </span>
                                  <span className="tabular-nums font-semibold">
                                    {moeda(item.base)}
                                  </span>
                                </li>
                              ))}
                            </ul>
                          )}
                          {linha.ajustes.length > 0 ? (
                            <ul className="mt-2 divide-y divide-border">
                              {linha.ajustes.map((ajuste) => (
                                <li key={ajuste.id}
                                  className="flex flex-wrap items-center gap-2 py-2 text-[13px]">
                                  <span className="min-w-[180px] flex-1 truncate text-nexus-ink">
                                    {ajuste.tipo_display}
                                    {ajuste.descricao ? ` · ${ajuste.descricao}` : ''}
                                  </span>
                                  <span className="tabular-nums font-semibold text-destructive">
                                    {moeda(ajuste.valor)}
                                  </span>
                                </li>
                              ))}
                            </ul>
                          ) : null}
                        </div>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            )}
          </section>
        </>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Metas do mês">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">
          Metas do mês
        </h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-3">
          <label className={labelClass}>
            Vendedor
            <select aria-label="Vendedor da meta" className={inputClass}
              value={metaVendedorId} onChange={(e) => setMetaVendedorId(e.target.value)}>
              <option value="">Selecione</option>
              {vendedores.map((v) => (
                <option key={v.id} value={v.id}>{v.nome}</option>
              ))}
            </select>
          </label>
          <label className={labelClass}>
            Meta individual (R$)
            <input aria-label="Meta individual (R$)" className={inputClass}
              inputMode="decimal" value={metaValor}
              onChange={(e) => setMetaValor(e.target.value)} />
          </label>
          <div className="flex items-end">
            <button type="button" disabled={salvando} className={botaoClass}
              onClick={() => void salvarMeta()}>
              Salvar meta
            </button>
          </div>
          <label className={labelClass}>
            Meta da equipe (R$)
            <input aria-label="Meta da equipe (R$)" className={inputClass}
              inputMode="decimal" value={metaEquipeValor}
              onChange={(e) => setMetaEquipeValor(e.target.value)} />
          </label>
          <div className="flex items-end">
            <button type="button" disabled={salvando} className={botaoClass}
              onClick={() => void salvarMetaEquipe()}>
              Salvar meta da equipe
            </button>
          </div>
        </div>
      </section>

      <section className="nexus-card mt-6 p-5" aria-label="Faixas de comissão">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">
          Faixas de comissão
        </h2>
        <p className="mt-1 text-[13.5px] text-muted-foreground">
          A partir do atingimento informado, o percentual da faixa vale
          para o mês inteiro. Sem faixa atingida, vale o percentual do
          cadastro do vendedor.
        </p>
        {faixas.length > 0 ? (
          <ul className="mt-3 divide-y divide-border">
            {faixas.map((faixa) => (
              <li key={faixa.id} className="flex flex-wrap items-center gap-3 py-2.5 text-[13.5px]">
                <span className="min-w-[200px] flex-1 truncate font-semibold text-nexus-ink">
                  {faixa.vendedor_nome ?? `Vendedor ${faixa.vendedor_id}`}
                </span>
                <span className="tabular-nums text-muted-foreground">
                  a partir de {faixa.atingimento_minimo_percentual}% da meta
                </span>
                <span className="tabular-nums font-bold text-nexus-petrol">
                  {faixa.comissao_percentual}%
                </span>
                <button type="button" disabled={salvando}
                  className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold"
                  onClick={() => void executar(async () => {
                    await vendedoresService.removerFaixa(faixa.id);
                    return 'Faixa desativada.';
                  })}>
                  Desativar
                </button>
              </li>
            ))}
          </ul>
        ) : null}
        <div className="mt-4 grid gap-4 sm:grid-cols-4">
          <label className={labelClass}>
            Vendedor
            <select aria-label="Vendedor da faixa" className={inputClass}
              value={faixaVendedorId} onChange={(e) => setFaixaVendedorId(e.target.value)}>
              <option value="">Selecione</option>
              {vendedores.map((v) => (
                <option key={v.id} value={v.id}>{v.nome}</option>
              ))}
            </select>
          </label>
          <label className={labelClass}>
            A partir de (% da meta)
            <input aria-label="A partir de (% da meta)" className={inputClass}
              inputMode="decimal" value={faixaAtingimento}
              onChange={(e) => setFaixaAtingimento(e.target.value)} />
          </label>
          <label className={labelClass}>
            Comissão da faixa (%)
            <input aria-label="Comissão da faixa (%)" className={inputClass}
              inputMode="decimal" value={faixaPercentual}
              onChange={(e) => setFaixaPercentual(e.target.value)} />
          </label>
          <div className="flex items-end">
            <button type="button" disabled={salvando} className={botaoClass}
              onClick={() => void salvarFaixa()}>
              Salvar faixa
            </button>
          </div>
        </div>
      </section>

      <section className="nexus-card mt-6 p-5" aria-label="Estorno de devolução">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">
          Estorno de devolução
        </h2>
        <p className="mt-1 text-[13.5px] text-muted-foreground">
          NF-e cancelada estorna sozinha na competência do cancelamento.
          Devolução de venda você registra aqui com valor negativo.
        </p>
        <div className="mt-4 grid gap-4 sm:grid-cols-4">
          <label className={labelClass}>
            Vendedor
            <select aria-label="Vendedor do estorno" className={inputClass}
              value={ajusteVendedorId} onChange={(e) => setAjusteVendedorId(e.target.value)}>
              <option value="">Selecione</option>
              {vendedores.map((v) => (
                <option key={v.id} value={v.id}>{v.nome}</option>
              ))}
            </select>
          </label>
          <label className={labelClass}>
            Valor do estorno (R$, negativo)
            <input aria-label="Valor do estorno (R$, negativo)" className={inputClass}
              inputMode="decimal" value={ajusteValor} placeholder="-150,00"
              onChange={(e) => setAjusteValor(e.target.value)} />
          </label>
          <label className={labelClass}>
            Descrição
            <input aria-label="Descrição do estorno" className={inputClass}
              value={ajusteDescricao}
              onChange={(e) => setAjusteDescricao(e.target.value)} />
          </label>
          <div className="flex items-end">
            <button type="button" disabled={salvando} className={botaoClass}
              onClick={() => void registrarAjuste()}>
              Registrar estorno
            </button>
          </div>
        </div>
      </section>
    </div>
  );
};

export default ComissoesMetasPage;
