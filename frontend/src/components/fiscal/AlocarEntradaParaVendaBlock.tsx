import { useCallback, useEffect, useState } from 'react';
import { InlineConfirmationSection } from '@/components/pattern/InlineConfirmationSection';
import { AsyncAutocomplete } from '@/components/ui/AsyncAutocomplete';
import { alocacaoAtendimentoService } from '@/services/api/alocacaoAtendimento';
import { apiErrorMessage } from '@/services/api/config';
import {
  LABEL_ESTADO_OPERACIONAL,
  type AlocacaoAtendimentoEvento,
  type OpcaoPedidoVendaItemAlocacao,
  type ResumoEntradaVenda,
} from '@/types/alocacaoEntradaVenda';
import { STATUS_ENTRADA_FISCAL } from '@/types/alocacaoAtendimento';

type Props = {
  itemConferenciaId: number;
  produtoId?: number | null;
  onAtualizado?: () => void;
};

function badgeEstado(estado: ResumoEntradaVenda['estado_operacional']): string {
  if (estado === 'CONCILIADO') return 'erp-badge-success';
  if (estado === 'PARCIAL') return 'erp-badge-warning';
  if (estado === 'DIVERGENTE') return 'erp-badge-danger';
  return 'erp-badge-secondary';
}

const LABEL_EVENTO: Record<string, string> = {
  CRIADA: 'Criada',
  ATUALIZADA: 'Atualizada',
  CONCILIADA: 'Conciliada (entrada × venda)',
  QUANTIDADE_AJUSTADA: 'Quantidade ajustada',
  DESVINCULADA: 'Desvinculada',
  EXCLUIDA: 'Excluída',
};

function fmtEventoQuando(iso: string): string {
  try {
    return new Date(iso).toLocaleString('pt-BR', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

export function AlocarEntradaParaVendaBlock({ itemConferenciaId, produtoId, onAtualizado }: Props) {
  const [resumo, setResumo] = useState<ResumoEntradaVenda | null>(null);
  const [erro, setErro] = useState('');
  const [busy, setBusy] = useState(false);
  // Fechado por padrão: evita formulário alto em cada linha e montagem desnecessária do autocomplete.
  const [aberto, setAberto] = useState(false);
  const [opcaoPv, setOpcaoPv] = useState<OpcaoPedidoVendaItemAlocacao | null>(null);
  const [quantidade, setQuantidade] = useState('');
  const [editId, setEditId] = useState<number | null>(null);
  const [editQty, setEditQty] = useState('');
  const [resumoCarregado, setResumoCarregado] = useState(false);
  const [desvincularId, setDesvincularId] = useState<number | null>(null);
  const [sugestoesPv, setSugestoesPv] = useState<OpcaoPedidoVendaItemAlocacao[]>([]);
  const [sugestoesBusy, setSugestoesBusy] = useState(false);
  const [eventos, setEventos] = useState<AlocacaoAtendimentoEvento[]>([]);

  const load = useCallback(async (): Promise<ResumoEntradaVenda | null> => {
    try {
      const data = await alocacaoAtendimentoService.resumoEntradaVenda({
        item_conferencia_id: itemConferenciaId,
      });
      setResumo(data);
      setErro('');
      setResumoCarregado(true);
      if (data.nf_entrada_historica_item_id) {
        try {
          const ev = await alocacaoAtendimentoService.listEventos({
            nf_entrada_historica_item_id: data.nf_entrada_historica_item_id,
            page_size: 15,
          });
          setEventos(ev.results || []);
        } catch {
          setEventos([]);
        }
      } else {
        setEventos([]);
      }
      return data;
    } catch (e) {
      setErro(apiErrorMessage(e));
      setResumoCarregado(true);
      // Mantém o bloco visível; não limpa o título/ação.
      return null;
    }
  }, [itemConferenciaId]);

  // Resumo sempre no mount: Desvincular precisa aparecer sem depender de «Abrir».
  useEffect(() => {
    setResumo(null);
    setResumoCarregado(false);
    setErro('');
    setAberto(false);
    setOpcaoPv(null);
    setSugestoesPv([]);
    setEventos([]);
    void load().then((data) => {
      if (data) setQuantidade(data.saldo_entrada || '');
    });
  }, [itemConferenciaId, load]);

  // Se já há alocação, abre o bloco para o Desvincular ficar visível.
  useEffect(() => {
    if (resumo && (resumo.alocacoes?.length ?? 0) > 0) {
      setAberto(true);
    }
  }, [resumo]);

  // Produto já vinculado na conferência → listar PVs desse produto sem digitar código de novo.
  useEffect(() => {
    if (!aberto || !produtoId) {
      setSugestoesPv([]);
      return;
    }
    let cancelled = false;
    setSugestoesBusy(true);
    void alocacaoAtendimentoService
      .opcoesPedidosVendaItens('', { limit: 20, produto_id: produtoId })
      .then((list) => {
        if (!cancelled) setSugestoesPv(list);
      })
      .catch(() => {
        if (!cancelled) setSugestoesPv([]);
      })
      .finally(() => {
        if (!cancelled) setSugestoesBusy(false);
      });
    return () => {
      cancelled = true;
    };
  }, [aberto, produtoId]);

  const buscarPvItens = useCallback(
    (term: string, limit?: number) =>
      alocacaoAtendimentoService.opcoesPedidosVendaItens(term, {
        limit: limit ?? 20,
        produto_id: produtoId ?? undefined,
      }),
    [produtoId],
  );

  const selecionarPv = (option: OpcaoPedidoVendaItemAlocacao) => {
    setOpcaoPv(option);
    const saldoDest = Number(option.saldo_destino || 0);
    const saldoEnt = Number(resumo?.saldo_entrada || 0);
    const sugerido = Math.min(saldoDest, saldoEnt);
    if (sugerido > 0) setQuantidade(sugerido.toFixed(3));
  };

  const alocar = async () => {
    if (!opcaoPv) {
      setErro('Selecione um item de Pedido de Venda.');
      return;
    }
    setBusy(true);
    setErro('');
    try {
      await alocacaoAtendimentoService.alocarEntradaVenda({
        item_conferencia_id: itemConferenciaId,
        pedido_venda_item_id: opcaoPv.id,
        quantidade,
      });
      setOpcaoPv(null);
      const data = await load();
      if (data) setQuantidade(data.saldo_entrada || '');
      onAtualizado?.();
    } catch (e) {
      setErro(apiErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const salvarEdicao = async (id: number) => {
    setBusy(true);
    setErro('');
    try {
      await alocacaoAtendimentoService.atualizarQuantidadeEntradaVenda(id, editQty);
      setEditId(null);
      const data = await load();
      if (data) setQuantidade(data.saldo_entrada || '');
      onAtualizado?.();
    } catch (e) {
      setErro(apiErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const desvincular = async (id: number) => {
    setBusy(true);
    setErro('');
    try {
      await alocacaoAtendimentoService.desvincularEntradaVenda(id);
      const data = await load();
      if (data) setQuantidade(data.saldo_entrada || '');
      onAtualizado?.();
    } catch (e) {
      setErro(apiErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mt-2 rounded-md border border-primary/30 bg-primary/5 p-2 space-y-1.5">
      <div className="flex flex-wrap items-center gap-1">
        <p className="text-xs font-semibold text-foreground">Alocar para venda</p>
        {resumo ? (
          <span className={`${badgeEstado(resumo.estado_operacional)} text-[10px]`}>
            {LABEL_ESTADO_OPERACIONAL[resumo.estado_operacional]}
          </span>
        ) : null}
        <button
          type="button"
          className="erp-btn-outline erp-btn-sm text-[10px] py-0 ml-auto"
          onClick={() => setAberto((v) => !v)}
        >
          {aberto ? 'Fechar' : 'Abrir'}
        </button>
      </div>

      {resumo ? (
        <p className="text-[10px] text-muted-foreground">
          Disponível: {resumo.quantidade_disponivel} {resumo.unidade_estoque_calculada} · Alocado:{' '}
          {resumo.total_alocado} · Saldo: {resumo.saldo_entrada}
        </p>
      ) : null}

      <p className="text-[10px] text-warning-soft-foreground ">
        Alocação operacional: não movimenta estoque, não baixa Pedido de Compra e não gera financeiro.
      </p>
      {resumo?.aviso_estoque ? (
        <p className="text-[10px] text-warning-soft-foreground ">{resumo.aviso_estoque}</p>
      ) : null}

      <InlineConfirmationSection
        confirmation={desvincularId !== null ? {
          title: 'Desvincular alocação operacional?',
          message: 'Desvincular esta alocação operacional? Estoque, PC e NF-e não serão alterados.',
          confirmLabel: 'Desvincular alocação',
          destructive: true,
          loading: busy,
          onConfirm: () => { const id = desvincularId; setDesvincularId(null); if (id !== null) void desvincular(id); },
        } : null}
        onCancel={() => setDesvincularId(null)}
      />
      {(resumo?.alocacoes ?? []).map((a) => (
        <div key={a.id} className="rounded border border-border/50 p-1.5 space-y-1 text-[9px]">
          <div className="text-muted-foreground">
            {a.pedido_venda_numero} · {a.cliente_nome || '—'} · {a.produto_codigo} · qty {a.quantidade_alocada}
            {a.status_entrada_fiscal
              ? ` · ${STATUS_ENTRADA_FISCAL.find((s) => s.value === a.status_entrada_fiscal)?.label || a.status_entrada_fiscal}`
              : ''}
          </div>
          {(a.faturamento_numero || a.nfe_saida_numero) && (
            <div className="text-muted-foreground">
              {a.faturamento_numero ? `Fat. ${a.faturamento_numero}` : ''}
              {a.faturamento_numero && a.nfe_saida_numero ? ' · ' : ''}
              {a.nfe_saida_numero ? `NF-e ${a.nfe_saida_numero}` : ''}
            </div>
          )}
          {editId === a.id ? (
            <div className="flex flex-wrap items-center gap-1">
              <input
                className="erp-input h-6 w-20 text-[9px]"
                value={editQty}
                onChange={(e) => setEditQty(e.target.value)}
              />
              <button
                type="button"
                className="erp-btn-outline erp-btn-sm text-[9px] py-0"
                disabled={busy}
                onClick={() => void salvarEdicao(a.id)}
              >
                Salvar
              </button>
              <button
                type="button"
                className="erp-btn-ghost erp-btn-sm text-[9px] py-0"
                disabled={busy}
                onClick={() => setEditId(null)}
              >
                Cancelar
              </button>
            </div>
          ) : (
            <div className="flex flex-wrap gap-1">
              <button
                type="button"
                className="erp-btn-outline erp-btn-sm text-[9px] py-0"
                disabled={busy}
                onClick={() => {
                  setEditId(a.id);
                  setEditQty(a.quantidade_alocada);
                }}
              >
                Editar qty
              </button>
              <button
                type="button"
                className="erp-btn-outline erp-btn-sm text-[9px] py-0 text-destructive"
                disabled={busy}
                onClick={() => setDesvincularId(a.id)}
              >
                Desvincular
              </button>
            </div>
          )}
        </div>
      ))}

      {aberto ? (
        <div className="space-y-1.5 pt-1">
          {produtoId ? (
            <div className="space-y-1">
              <p className="text-[9px] text-muted-foreground">
                Pedidos de Venda do mesmo produto (já vinculado na conferência):
              </p>
              {sugestoesBusy ? (
                <p className="text-[9px] text-muted-foreground">Carregando pedidos…</p>
              ) : sugestoesPv.length === 0 ? (
                <p className="text-[9px] text-muted-foreground">
                  Nenhum Pedido de Venda aberto para este produto.
                </p>
              ) : (
                <div className="flex flex-col gap-1 max-h-36 overflow-auto">
                  {sugestoesPv.map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      className={`text-left rounded border px-1.5 py-1 text-[9px] hover:bg-background ${
                        opcaoPv?.id === opt.id
                          ? 'border-primary bg-background'
                          : 'border-border/60 bg-background/50'
                      }`}
                      disabled={busy}
                      onClick={() => selecionarPv(opt)}
                    >
                      <div className="font-medium text-foreground line-clamp-1">{opt.label}</div>
                      <div className="text-muted-foreground">
                        Necessidade {opt.quantidade_necessaria}
                        {opt.unidade_necessidade ? ` ${opt.unidade_necessidade}` : ''} · Saldo{' '}
                        {opt.saldo_destino}
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : null}
          <AsyncAutocomplete<OpcaoPedidoVendaItemAlocacao>
            value={opcaoPv?.id ?? null}
            selectedOption={opcaoPv}
            placeholder={
              produtoId
                ? 'Filtrar por nº do PV ou cliente…'
                : 'Buscar item de Pedido de Venda…'
            }
            minChars={produtoId ? 0 : 2}
            search={buscarPvItens}
            getOptionValue={(o) => o.id}
            getOptionLabel={(o) => o.label}
            onChange={(_v, option) => {
              if (option) selecionarPv(option);
              else setOpcaoPv(null);
            }}
            inputClassName="h-7 text-[10px]"
            emptyMessage="Nenhum Pedido de Venda encontrado para este produto."
          />
          {opcaoPv ? (
            <div className="text-[9px] text-muted-foreground space-y-0.5">
              <div>
                Necessidade: {opcaoPv.quantidade_necessaria}
                {opcaoPv.unidade_necessidade ? ` ${opcaoPv.unidade_necessidade}` : ''} · Já alocado:{' '}
                {opcaoPv.quantidade_ja_alocada} · Saldo destino: {opcaoPv.saldo_destino}
              </div>
              {opcaoPv.documentos_relacionados?.cadeia_ambigua ? (
                <div>
                  Vários faturamentos/NF-e ligados a este item — exibidos só como informação; o destino
                  canônico é o item do PV.
                </div>
              ) : (
                (opcaoPv.faturamento_numero || opcaoPv.nfe_saida_numero) && (
                  <div>
                    {opcaoPv.faturamento_numero ? `Fat. ${opcaoPv.faturamento_numero}` : 'Sem faturamento'}
                    {' · '}
                    {opcaoPv.nfe_saida_numero ? `NF-e ${opcaoPv.nfe_saida_numero}` : 'Sem NF-e saída'}
                  </div>
                )
              )}
            </div>
          ) : null}
          <div className="flex flex-wrap items-center gap-1">
            <input
              className="erp-input h-6 w-20 text-[9px]"
              value={quantidade}
              onChange={(e) => setQuantidade(e.target.value)}
              placeholder="Qtd"
            />
            <button
              type="button"
              className="erp-btn-outline erp-btn-sm text-[9px] py-0"
              disabled={busy || !opcaoPv}
              onClick={() => void alocar()}
            >
              Salvar alocação
            </button>
          </div>
        </div>
      ) : null}

      {aberto && eventos.length > 0 ? (
        <div className="border-t border-border/40 pt-1.5 space-y-1" data-testid="alocacao-eventos-timeline">
          <p className="text-[10px] font-medium text-foreground">Histórico da alocação</p>
          <ul className="space-y-0.5 max-h-28 overflow-y-auto">
            {eventos.map((ev) => (
              <li key={ev.id} className="text-[9px] text-muted-foreground leading-snug">
                <span className="text-foreground">{LABEL_EVENTO[ev.evento] || ev.evento}</span>
                {' · '}
                {fmtEventoQuando(ev.criado_em)}
                {ev.ator_rotulo_snapshot ? ` · ${ev.ator_rotulo_snapshot}` : ''}
                {ev.motivo ? ` — ${ev.motivo}` : ''}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {erro ? <p className="text-[9px] text-destructive">{erro}</p> : null}
    </div>
  );
}
