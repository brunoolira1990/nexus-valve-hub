import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, ClipboardCheck, ClipboardList, PlayCircle } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { estoqueAvancadoService } from '@/services/api/estoqueAvancado';
import type {
  DepositoEstoque,
  InventarioEstoque,
  ItemInventarioEstoque,
  ResumoInventariosEstoque,
  StatusInventarioEstoque,
} from '@/types/estoqueAvancado';
import {
  KpiCard,
  fmtData,
  fmtQtd,
  inputClass,
  labelClass,
  mensagemErroApi,
} from './shared';

/**
 * Inventario rotativo (Onda 2, Modulo 7): contagem parcial/total com
 * divergencias. Concluir nao altera saldo; aplicar ajustes e acao
 * explicita e gera movimentacao rastreavel no kardex.
 */
const InventarioEstoquePage = () => {
  const [inventarios, setInventarios] = useState<InventarioEstoque[]>([]);
  const [resumo, setResumo] = useState<ResumoInventariosEstoque | null>(null);
  const [depositos, setDepositos] = useState<DepositoEstoque[]>([]);
  const [selecionado, setSelecionado] = useState<InventarioEstoque | null>(null);
  const [itens, setItens] = useState<ItemInventarioEstoque[]>([]);
  const [contagens, setContagens] = useState<Record<number, string>>({});
  const [busca, setBusca] = useState('');
  const [buscaItem, setBuscaItem] = useState('');
  const [statusFiltro, setStatusFiltro] = useState<StatusInventarioEstoque | ''>('');
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [formularioAberto, setFormularioAberto] = useState(false);

  const [titulo, setTitulo] = useState('');
  const [depositoId, setDepositoId] = useState('');
  const [responsavel, setResponsavel] = useState('');
  const [dataContagem, setDataContagem] = useState('');

  const carregar = useCallback(async () => {
    try {
      const [lista, resumoAtual, deps] = await Promise.all([
        estoqueAvancadoService.listInventarios({ search: busca || undefined, status: statusFiltro }),
        estoqueAvancadoService.resumoInventarios(),
        estoqueAvancadoService.listDepositos(),
      ]);
      setInventarios(lista);
      setResumo(resumoAtual);
      setDepositos(deps);
      setErro('');
      if (selecionado) {
        const atualizado = lista.find((i) => i.id === selecionado.id);
        if (atualizado) setSelecionado(atualizado);
      }
    } catch {
      setErro('Não foi possível carregar os inventários. Tente recarregar a página.');
    }
    // selecionado entra só para sincronizar o detalhe após recarregar.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [busca, statusFiltro]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const abrirItens = useCallback(async (inventario: InventarioEstoque, termo = '') => {
    setSelecionado(inventario);
    try {
      const lista = await estoqueAvancadoService.listItensInventario(
        inventario.id, termo || undefined,
      );
      setItens(lista);
      setContagens(
        Object.fromEntries(
          lista.map((i) => [i.id, i.quantidade_contada ?? '']),
        ),
      );
    } catch {
      setErro('Não foi possível carregar os itens do inventário.');
    }
  }, []);

  const executar = async (acao: () => Promise<void>, sucesso: string) => {
    setSalvando(true);
    setAviso('');
    try {
      await acao();
      setAviso(sucesso);
      await carregar();
      if (selecionado) {
        const lista = await estoqueAvancadoService.listInventarios({});
        const atualizado = lista.find((i) => i.id === selecionado.id);
        if (atualizado) await abrirItens(atualizado, buscaItem);
      }
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível concluir a ação no inventário.'));
    } finally {
      setSalvando(false);
    }
  };

  const divergentes = itens.filter(
    (i) => i.divergencia != null && Number(i.divergencia) !== 0,
  ).length;

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Inventário rotativo</h1>
      <p className="mt-1.5 max-w-[820px] text-[15.5px] text-muted-foreground">
        Conte por depósito ou geral, veja as divergências contra o saldo do sistema
        e só aplique o ajuste quando conferir — o ajuste fica rastreável nas movimentações do estoque.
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
        <section aria-label="Resumo de inventários" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard icon={<ClipboardList className="h-4 w-4" />} label="Abertos" value={String(resumo.abertos)} detail={`${resumo.total} inventário(s) no total`} />
          <KpiCard icon={<PlayCircle className="h-4 w-4" />} label="Em contagem" value={String(resumo.em_contagem)} detail="Contagem em andamento" />
          <KpiCard icon={<CheckCircle2 className="h-4 w-4" />} label="Concluídos" value={String(resumo.concluidos)} detail="Aguardando ou já com ajuste aplicado" />
          <KpiCard icon={<AlertTriangle className="h-4 w-4" />} label="Cancelados" value={String(resumo.cancelados)} detail="Sem efeito no saldo" />
        </section>
      ) : null}

      <div className="mt-6">
        <button
          type="button"
          aria-expanded={formularioAberto}
          onClick={() => setFormularioAberto((aberto) => !aberto)}
          className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white"
        >
          {formularioAberto ? 'Fechar formulário' : 'Novo inventário'}
        </button>
      </div>

      <section className="nexus-card mt-6 p-5" aria-label="Inventários">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">Inventários</h2>
        <div className="mt-4 flex flex-wrap gap-3">
          <input
            aria-label="Buscar inventário"
            className={`${inputClass} max-w-[380px]`}
            placeholder="Buscar por título ou responsável…"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
          />
          <select
            aria-label="Filtrar inventários por status"
            className={`${inputClass} max-w-[220px]`}
            value={statusFiltro}
            onChange={(e) => setStatusFiltro(e.target.value as StatusInventarioEstoque | '')}
          >
            <option value="">Todos os status</option>
            <option value="ABERTO">Aberto</option>
            <option value="EM_CONTAGEM">Em contagem</option>
            <option value="CONCLUIDO">Concluído</option>
            <option value="CANCELADO">Cancelado</option>
          </select>
        </div>
        {inventarios.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">Nenhum inventário encontrado.</p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <DataTable className="min-w-[980px]">
              <thead>
                <tr>
                  <th>Inventário</th>
                  <th>Contagem</th>
                  <th>Divergências</th>
                  <th>Status</th>
                  <th><span className="sr-only">Ações</span></th>
                </tr>
              </thead>
              <tbody>
                {inventarios.map((inv) => (
                  <tr
                    key={inv.id}
                    className="cursor-pointer"
                    title={`Abrir inventário ${inv.titulo}`}
                    onClick={() => void abrirItens(inv)}
                  >
                    <td>
                      <div className="font-semibold leading-snug">{inv.titulo}</div>
                      <div className="mt-0.5 text-xs text-muted-foreground">
                        #{inv.id}
                        {inv.deposito_nome ? ` · ${inv.deposito_nome}` : ' · todos os depósitos'}
                        {inv.responsavel ? ` · ${inv.responsavel}` : ''}
                        {inv.data_contagem ? ` · ${fmtData(inv.data_contagem)}` : ''}
                        {inv.ajustes_aplicados_em ? ' · ajustes aplicados' : ''}
                      </div>
                    </td>
                    <td className="tabular-nums">
                      {inv.itens_contados}/{inv.itens_total} item(ns)
                    </td>
                    <td className="tabular-nums font-semibold">{inv.divergencias}</td>
                    <td>
                      <span className="inline-flex whitespace-nowrap rounded-full bg-muted px-2 py-0.5 text-[11px] font-semibold text-muted-foreground">
                        {inv.status_label}
                      </span>
                    </td>
                    <td>
                      <div className="flex justify-end gap-1" onClick={(e) => e.stopPropagation()}>
                        <button
                          type="button"
                          className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold"
                          onClick={() => void abrirItens(inv)}
                        >
                          Contar
                        </button>
                        {inv.status === 'ABERTO' || inv.status === 'EM_CONTAGEM' ? (
                          <button
                            type="button"
                            disabled={salvando}
                            className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold disabled:opacity-60"
                            onClick={() =>
                              void executar(
                                async () => { await estoqueAvancadoService.concluirInventario(inv.id); },
                                'Inventário concluído — saldo ainda não foi alterado.',
                              )
                            }
                          >
                            Concluir
                          </button>
                        ) : null}
                        {inv.status === 'CONCLUIDO' && !inv.ajustes_aplicados_em ? (
                          <button
                            type="button"
                            disabled={salvando}
                            className="rounded-[10px] bg-nexus-petrol px-3 py-1.5 text-[13px] font-semibold text-white disabled:opacity-60"
                            onClick={() =>
                              void executar(
                                async () => { await estoqueAvancadoService.aplicarAjustesInventario(inv.id); },
                                'Ajustes aplicados ao saldo e registrados nas movimentações do estoque.',
                              )
                            }
                          >
                            Aplicar ajustes
                          </button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </div>
        )}
      </section>

      {formularioAberto ? (
        <section id="formulario-inventario" className="nexus-card mt-6 p-5" aria-label="Novo inventário">
          <h2 className="font-display text-base font-semibold text-nexus-petrol">Novo inventário</h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-4">
            <label className={`${labelClass} sm:col-span-2`}>
              Título do inventário
              <input aria-label="Título do inventário" className={inputClass} placeholder="Ex.: Rotativo válvulas — janeiro" value={titulo} onChange={(e) => setTitulo(e.target.value)} />
            </label>
            <label className={labelClass}>
              Depósito
              <select aria-label="Depósito do inventário" className={inputClass} value={depositoId} onChange={(e) => setDepositoId(e.target.value)}>
                <option value="">Todos os depósitos</option>
                {depositos.map((d) => (
                  <option key={d.id} value={d.id}>{d.codigo} — {d.nome}</option>
                ))}
              </select>
            </label>
            <label className={labelClass}>
              Data da contagem
              <input aria-label="Data da contagem" type="date" className={inputClass} value={dataContagem} onChange={(e) => setDataContagem(e.target.value)} />
            </label>
            <label className={`${labelClass} sm:col-span-2`}>
              Responsável
              <input aria-label="Responsável pelo inventário" className={inputClass} value={responsavel} onChange={(e) => setResponsavel(e.target.value)} />
            </label>
          </div>
          <button
            type="button"
            disabled={salvando || !titulo.trim()}
            className="mt-4 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
            onClick={() =>
              void executar(async () => {
                const criado = await estoqueAvancadoService.createInventario({
                  titulo: titulo.trim(),
                  deposito: depositoId ? Number(depositoId) : null,
                  responsavel: responsavel.trim(),
                  data_contagem: dataContagem || null,
                });
                const gerado = await estoqueAvancadoService.gerarItensInventario(criado.id);
                setTitulo('');
              setFormularioAberto(false);
                await abrirItens(gerado.inventario);
              }, 'Inventário criado com os saldos atuais para contagem.')
            }
          >
            Criar e gerar itens de contagem
          </button>
        </section>
      ) : null}

      {selecionado ? (
        <section className="nexus-card mt-6 p-5" aria-label="Itens do inventário">
          <h2 className="inline-flex items-center gap-2 font-display text-base font-semibold text-nexus-petrol">
            <ClipboardCheck className="h-5 w-5" />
            Contagem — {selecionado.titulo}
          </h2>
          <p className="mt-1 text-[13px] text-muted-foreground">
            {itens.length} item(ns) · {divergentes} divergente(s) nesta lista. Informe a
            quantidade contada e salve item a item.
          </p>
          <div className="mt-4 flex flex-wrap gap-3">
            <input
              aria-label="Buscar item do inventário"
              className={`${inputClass} max-w-[380px]`}
              placeholder="Buscar por código, descrição ou corrida…"
              value={buscaItem}
              onChange={(e) => setBuscaItem(e.target.value)}
            />
            <button
              type="button"
              className="rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold"
              onClick={() => void abrirItens(selecionado, buscaItem)}
            >
              Buscar itens
            </button>
            {selecionado.status === 'ABERTO' || selecionado.status === 'EM_CONTAGEM' ? (
              <button
                type="button"
                disabled={salvando}
                className="rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold disabled:opacity-60"
                onClick={() =>
                  void executar(
                    async () => { await estoqueAvancadoService.gerarItensInventario(selecionado.id); },
                    'Itens de contagem atualizados a partir dos saldos.',
                  )
                }
              >
                Gerar itens dos saldos
              </button>
            ) : null}
          </div>
          {itens.length === 0 ? (
            <p className="mt-3 text-[14px] text-muted-foreground">
              Nenhum item de contagem. Gere os itens a partir dos saldos.
            </p>
          ) : (
            <div className="mt-3 overflow-x-auto">
              <DataTable className="min-w-[980px]">
                <thead>
                  <tr>
                    <th>Produto</th>
                    <th>Saldo do sistema</th>
                    <th>Quantidade contada</th>
                    <th>Divergência</th>
                    <th><span className="sr-only">Ações</span></th>
                  </tr>
                </thead>
                <tbody>
                  {itens.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <div className="font-semibold leading-snug">{item.produto_descricao}</div>
                        <div className="mt-0.5 font-mono text-xs text-muted-foreground">
                          {item.produto_codigo}
                          {item.corrida_numero ? ` · corrida ${item.corrida_numero}` : ''}
                          {item.localizacao_codigo ? ` · ${item.localizacao_codigo}` : ''}
                          {item.contado_por_nome ? ` · contado por ${item.contado_por_nome}` : ''}
                        </div>
                      </td>
                      <td className="tabular-nums">{fmtQtd(item.saldo_sistema)}</td>
                      <td>
                        <input
                          aria-label={`Quantidade contada de ${item.produto_codigo}`}
                          className={`${inputClass} max-w-[160px]`}
                          inputMode="decimal"
                          value={contagens[item.id] ?? ''}
                          disabled={selecionado.status === 'CONCLUIDO' || selecionado.status === 'CANCELADO'}
                          onChange={(e) =>
                            setContagens((atual) => ({ ...atual, [item.id]: e.target.value }))
                          }
                        />
                      </td>
                      <td className="tabular-nums font-semibold">
                        {item.divergencia == null ? '—' : fmtQtd(item.divergencia)}
                      </td>
                      <td>
                        <button
                          type="button"
                          disabled={
                            salvando ||
                            selecionado.status === 'CONCLUIDO' ||
                            selecionado.status === 'CANCELADO' ||
                            !(contagens[item.id] ?? '')
                          }
                          className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold disabled:opacity-60"
                          onClick={() =>
                            void executar(
                              async () => {
                                await estoqueAvancadoService.contarItemInventario(selecionado.id, {
                                  item_id: item.id,
                                  quantidade_contada: contagens[item.id],
                                });
                              },
                              'Contagem registrada.',
                            )
                          }
                        >
                          Salvar contagem
                        </button>
                      </td>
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

export default InventarioEstoquePage;
