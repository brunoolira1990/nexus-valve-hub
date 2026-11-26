import { useMemo, useState } from 'react';
import { Check, ChevronsUpDown } from 'lucide-react';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
  CommandSeparator,
} from '@/components/ui/command';
import { cn } from '@/lib/utils';
import { formatDateBr } from '@/lib/dateBr';
import { formatQuantityBR } from '@/lib/numberFields';
import type {
  CandidatoPedidoConferencia,
  CandidatosPedidoConferencia,
  ItemCompativelPedidoConferencia,
} from '@/types';

export type MotivoMatchPedido = 'produto' | 'ncm';

export interface PedidoCompraComboboxProps {
  candidatos: CandidatosPedidoConferencia | null;
  erroCandidatos?: string;
  pedidoCompraId: number | null;
  pedidoCompraNumero?: string;
  autoPreselecionado?: boolean;
  onSelect: (pedidoCompraId: number | null) => void;
  onDesvincular?: () => void;
}

/** 'alta' = casou por produto_id; 'media' = casou por NCM (8 dígitos). */
export function motivoMatchDoItem(item: ItemCompativelPedidoConferencia): MotivoMatchPedido {
  return item.confianca === 'alta' ? 'produto' : 'ncm';
}

export function rotuloMotivoMatchItem(item: ItemCompativelPedidoConferencia): string {
  return motivoMatchDoItem(item) === 'produto' ? 'casa por produto' : 'casa por NCM (8 dígitos)';
}

export function resumirMotivoMatchCandidato(candidato: CandidatoPedidoConferencia): string {
  const porProduto = candidato.itens_compativeis.filter((item) => item.confianca === 'alta').length;
  const porNcm = candidato.itens_compativeis.length - porProduto;
  if (porProduto > 0 && porNcm === 0) return 'casa por produto';
  if (porProduto === 0 && porNcm > 0) return 'casa por NCM (8 dígitos)';
  return `${porProduto} por produto · ${porNcm} por NCM`;
}

export function ordenarCandidatosPorConfianca(
  candidatos: CandidatoPedidoConferencia[],
): CandidatoPedidoConferencia[] {
  const peso: Record<CandidatoPedidoConferencia['confianca'], number> = { alta: 0, media: 1 };
  return [...candidatos].sort(
    (a, b) => peso[a.confianca] - peso[b.confianca] || a.numero.localeCompare(b.numero, 'pt-BR'),
  );
}

/** Regra definitiva: 1 candidato, selecionável, e TODOS os itens casando por produto. */
export function podePreselecionarAutomaticamente(
  candidatos: CandidatosPedidoConferencia | null,
): CandidatoPedidoConferencia | null {
  if (!candidatos || candidatos.candidatos.length !== 1) return null;
  const candidato = candidatos.candidatos[0];
  if (!candidato.pode_selecionar || candidato.motivo_bloqueio) return null;
  if (candidato.itens_compativeis.length === 0) return null;
  if (!candidato.itens_compativeis.every((item) => item.confianca === 'alta')) return null;
  return candidato;
}

function orientacaoListaVazia(candidatos: CandidatosPedidoConferencia): string {
  if (candidatos.motivo === 'FORNECEDOR_NAO_VINCULADO') {
    return 'O fornecedor desta nota não está vinculado. Vincule ou cadastre o fornecedor para ver pedidos de compra compatíveis.';
  }
  if (candidatos.motivo === 'NENHUM_PEDIDO_COMPATIVEL') {
    return 'Nenhum pedido em aberto compatível com esta NF (por produto ou por NCM).';
  }
  return 'Nenhum pedido de compra disponível para vínculo.';
}

function descreverItensCompativeis(candidato: CandidatoPedidoConferencia): string {
  return candidato.itens_compativeis
    .map(
      (item) =>
        `Item NF ${item.n_item_nf}: ${rotuloMotivoMatchItem(item)} · ${formatQuantityBR(item.quantidade_aberta)} em aberto`,
    )
    .join(' | ');
}

function valorBuscaCandidato(candidato: CandidatoPedidoConferencia): string {
  return [
    candidato.numero,
    candidato.fornecedor_nome,
    candidato.status,
    candidato.status_normalizado,
    resumirMotivoMatchCandidato(candidato),
    candidato.itens_compativeis.map((item) => `item ${item.n_item_nf}`).join(' '),
  ]
    .filter(Boolean)
    .join(' ');
}

export function PedidoCompraCombobox({
  candidatos,
  erroCandidatos,
  pedidoCompraId,
  pedidoCompraNumero,
  autoPreselecionado = false,
  onSelect,
  onDesvincular,
}: PedidoCompraComboboxProps) {
  const [open, setOpen] = useState(false);
  const lista = candidatos?.candidatos;
  const ordenados = useMemo(() => ordenarCandidatosPorConfianca(lista ?? []), [lista]);
  const candidatoAtual = (lista ?? []).find((c) => c.pedido_compra_id === pedidoCompraId) ?? null;
  const rotuloAtual =
    pedidoCompraId == null
      ? 'Sem pedido vinculado'
      : candidatoAtual?.numero || pedidoCompraNumero || `Pedido ${pedidoCompraId}`;
  const carregando = !candidatos && !erroCandidatos;
  const listaVazia = Boolean(candidatos) && (lista ?? []).length === 0;
  const atualForaDaLista = pedidoCompraId != null && !candidatoAtual;

  const selecionar = (pedidoId: number | null) => {
    onSelect(pedidoId);
    setOpen(false);
  };

  return (
    <div>
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger asChild>
          <button
            type="button"
            role="combobox"
            aria-expanded={open}
            aria-label="Pedido de compra vinculado"
            className="erp-select mt-1 w-full items-center justify-between text-left font-normal"
          >
            <span className="truncate">{rotuloAtual}</span>
            <ChevronsUpDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />
          </button>
        </PopoverTrigger>
        <PopoverContent align="start" className="w-[min(38rem,calc(100vw-2rem))] p-0">
          <Command>
            <CommandInput placeholder="Buscar por número, fornecedor ou status…" />
            <CommandList>
              <CommandEmpty>Nenhum pedido encontrado para a busca.</CommandEmpty>
              <CommandGroup heading="Sem pedido">
                <CommandItem value="sem pedido vinculado nenhum" onSelect={() => selecionar(null)}>
                  <div className="flex w-full items-start gap-2">
                    <Check
                      className={cn(
                        'mt-0.5 h-4 w-4 shrink-0',
                        pedidoCompraId == null ? 'opacity-100' : 'opacity-0',
                      )}
                    />
                    <div>
                      <div className="font-medium">Sem pedido vinculado</div>
                      <div className="text-xs text-muted-foreground">
                        A conferência segue sem comparação Pedido × NF.
                      </div>
                    </div>
                  </div>
                </CommandItem>
              </CommandGroup>
              {atualForaDaLista ? (
                <>
                  <CommandSeparator />
                  <CommandGroup heading="Vinculado atual">
                    <CommandItem
                      value={`${rotuloAtual} vinculado atual`}
                      onSelect={() => selecionar(pedidoCompraId)}
                    >
                      <Check className="mt-0.5 mr-2 h-4 w-4 shrink-0" />
                      <span className="truncate">
                        {rotuloAtual} <span className="text-muted-foreground">(já vinculado)</span>
                      </span>
                    </CommandItem>
                  </CommandGroup>
                </>
              ) : null}
              {ordenados.length > 0 ? (
                <>
                  <CommandSeparator />
                  <CommandGroup heading={`${ordenados.length} pedido(s) compatível(is)`}>
                    {ordenados.map((candidato) => {
                      const indisponivel =
                        !candidato.pode_selecionar || Boolean(candidato.motivo_bloqueio);
                      return (
                        <CommandItem
                          key={candidato.pedido_compra_id}
                          value={valorBuscaCandidato(candidato)}
                          disabled={indisponivel}
                          onSelect={() => selecionar(candidato.pedido_compra_id)}
                          className="items-start"
                        >
                          <Check
                            className={cn(
                              'mt-0.5 mr-2 h-4 w-4 shrink-0',
                              pedidoCompraId === candidato.pedido_compra_id
                                ? 'opacity-100'
                                : 'opacity-0',
                            )}
                          />
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
                              <span className="font-mono text-xs font-medium">{candidato.numero}</span>
                              <span className="text-muted-foreground">·</span>
                              <span>{formatDateBr(candidato.data)}</span>
                              <span className="text-muted-foreground">·</span>
                              <span>{candidato.status_normalizado}</span>
                              <span
                                className={cn(
                                  'text-[10px]',
                                  candidato.confianca === 'alta'
                                    ? 'erp-badge-success'
                                    : 'erp-badge-info',
                                )}
                              >
                                confiança {candidato.confianca === 'alta' ? 'alta' : 'média'}
                              </span>
                            </div>
                            <div className="mt-0.5 text-xs text-muted-foreground">
                              {resumirMotivoMatchCandidato(candidato)}
                            </div>
                            <div className="text-[11px] text-muted-foreground">
                              {descreverItensCompativeis(candidato)}
                            </div>
                            {candidato.fornecedor_nome ? (
                              <div className="text-[11px] text-muted-foreground">
                                {candidato.fornecedor_nome}
                              </div>
                            ) : null}
                            {indisponivel ? (
                              <div className="mt-0.5 text-[11px] text-destructive">
                                {candidato.motivo_bloqueio || 'Indisponível para seleção.'}
                              </div>
                            ) : null}
                          </div>
                        </CommandItem>
                      );
                    })}
                  </CommandGroup>
                </>
              ) : null}
            </CommandList>
          </Command>
        </PopoverContent>
      </Popover>

      {autoPreselecionado ? (
        <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px]">
          <span className="erp-badge-success text-[10px]">Vinculado automaticamente</span>
          <button
            type="button"
            className="underline underline-offset-2 hover:text-foreground"
            onClick={() => setOpen(true)}
          >
            Revisar
          </button>
          <button
            type="button"
            className="underline underline-offset-2 text-destructive hover:opacity-80"
            onClick={() => {
              setOpen(false);
              if (onDesvincular) onDesvincular();
              else onSelect(null);
            }}
          >
            Desvincular
          </button>
        </div>
      ) : null}

      {erroCandidatos ? (
        <p className="mt-2 text-xs text-destructive">
          Não foi possível carregar candidatos: {erroCandidatos}
        </p>
      ) : null}
      {carregando ? (
        <p className="mt-2 text-xs text-muted-foreground">Carregando candidatos…</p>
      ) : null}
      {!erroCandidatos && listaVazia && candidatos ? (
        <p className="mt-2 text-xs text-amber-700 dark:text-amber-300">
          {orientacaoListaVazia(candidatos)}
        </p>
      ) : null}
      {!erroCandidatos && ordenados.length > 0 ? (
        <p className="mt-2 text-xs text-muted-foreground">
          A empresa compradora não pode ser comprovada pelo pedido. Confira antes de selecionar.
        </p>
      ) : null}
      {pedidoCompraId == null ? (
        <p className="mt-2 text-xs text-muted-foreground">
          Sem pedido vinculado. A conferência segue sem comparar com pedido.
        </p>
      ) : (
        <p className="mt-2 text-xs text-muted-foreground">
          Opcional: vincule cada linha ao item do pedido para comparar quantidades.
        </p>
      )}
    </div>
  );
}
