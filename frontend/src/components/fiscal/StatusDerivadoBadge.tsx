import {
  AlertTriangle,
  Ban,
  CheckCircle2,
  Clock,
  XCircle,
} from 'lucide-react';

import type { ItemConferenciaNFeEntrada, SituacaoDecisaoFiscal } from '@/types';

export type CodigoStatusDerivado =
  | 'PENDENTE_PRODUTO'
  | 'PENDENTE_FISCAL'
  | 'PARCIAL'
  | 'APTO_ESTOQUE'
  | 'IGNORADO';

export type StatusDerivadoResultado = {
  codigo: CodigoStatusDerivado;
  label: string;
  tooltip: string;
  cor: 'red' | 'amber' | 'blue' | 'emerald' | 'slate';
  bloqueante: boolean;
};

export type DerivarStatusItemParams = {
  produtoId?: number | null;
  situacaoFiscal: SituacaoDecisaoFiscal;
  pedidoVinculado?: boolean;
  qtdRecebida?: number;
  qtdPedido?: number | null;
  ignorado?: boolean;
};

export function derivarStatusItemConferencia({
  produtoId,
  situacaoFiscal,
  pedidoVinculado = false,
  qtdRecebida = 0,
  qtdPedido = null,
  ignorado = false,
}: DerivarStatusItemParams): StatusDerivadoResultado {
  if (ignorado) {
    return {
      codigo: 'IGNORADO',
      label: 'Ignorado',
      tooltip: 'Item marcado como ignorado na conferência',
      cor: 'slate',
      bloqueante: false,
    };
  }

  if (!produtoId) {
    return {
      codigo: 'PENDENTE_PRODUTO',
      label: 'Pendente: Falta Produto',
      tooltip: 'Vincule o produto interno',
      cor: 'red',
      bloqueante: true,
    };
  }

  if (situacaoFiscal === 'PENDENTE_DECISAO' || situacaoFiscal === 'REVISAO_NECESSARIA') {
    return {
      codigo: 'PENDENTE_FISCAL',
      label: 'Pendente: Decisão Fiscal',
      tooltip:
        situacaoFiscal === 'REVISAO_NECESSARIA'
          ? 'Revisão fiscal necessária na aba Dados Fiscais'
          : 'Confirme a decisão fiscal na aba Dados Fiscais',
      cor: 'amber',
      bloqueante: true,
    };
  }

  if (
    pedidoVinculado &&
    qtdPedido != null &&
    Number.isFinite(qtdPedido) &&
    qtdPedido > 0 &&
    qtdRecebida + 0.0001 < qtdPedido
  ) {
    return {
      codigo: 'PARCIAL',
      label: 'Parcialmente Recebido',
      tooltip: `Recebido ${qtdRecebida.toFixed(3)} de ${qtdPedido.toFixed(3)} previstos no pedido`,
      cor: 'blue',
      bloqueante: false,
    };
  }

  return {
    codigo: 'APTO_ESTOQUE',
    label: 'Apto para Estoque',
    tooltip: 'Produto vinculado e decisão fiscal concluída — apto para entrada em estoque',
    cor: 'emerald',
    bloqueante: false,
  };
}

export function extrairQtdPedidoItem(
  item: ItemConferenciaNFeEntrada,
  resumoQuantitativo?: Array<{ item_pedido_id: number; quantidade_pedido?: string | number }>,
): number | null {
  if (item.item_pedido_resumo?.quantidade != null && item.item_pedido_resumo.quantidade !== '') {
    const n = Number(String(item.item_pedido_resumo.quantidade).replace(',', '.'));
    if (Number.isFinite(n) && n > 0) return n;
  }
  if (item.item_pedido_quantidade != null && item.item_pedido_quantidade !== '') {
    const n = Number(String(item.item_pedido_quantidade).replace(',', '.'));
    if (Number.isFinite(n) && n > 0) return n;
  }
  if (item.item_pedido_compra_id && resumoQuantitativo?.length) {
    const row = resumoQuantitativo.find((r) => r.item_pedido_id === item.item_pedido_compra_id);
    if (row?.quantidade_pedido != null) {
      const n = Number(String(row.quantidade_pedido).replace(',', '.'));
      if (Number.isFinite(n) && n > 0) return n;
    }
  }
  return null;
}

export type ResumoStatusDerivado = {
  faltandoProduto: number;
  faltandoFiscal: number;
  parciais: number;
  aptos: number;
  bloqueantes: number;
  resumoTexto: string;
};

export function resumirStatusDerivados(lista: StatusDerivadoResultado[]): ResumoStatusDerivado {
  let faltandoProduto = 0;
  let faltandoFiscal = 0;
  let parciais = 0;
  let aptos = 0;

  for (const s of lista) {
    if (s.codigo === 'PENDENTE_PRODUTO') faltandoProduto += 1;
    else if (s.codigo === 'PENDENTE_FISCAL') faltandoFiscal += 1;
    else if (s.codigo === 'PARCIAL') parciais += 1;
    else if (s.codigo === 'APTO_ESTOQUE') aptos += 1;
  }

  const bloqueantes = faltandoProduto + faltandoFiscal;

  let resumoTexto = 'Todos os itens aptos para estoque';
  if (bloqueantes > 0) {
    const partes: string[] = [];
    if (faltandoProduto > 0) {
      partes.push(
        faltandoProduto === 1
          ? '1 Item Pendente (Produto)'
          : `${faltandoProduto} Itens Pendentes (Produto)`,
      );
    }
    if (faltandoFiscal > 0) {
      partes.push(
        faltandoFiscal === 1
          ? '1 Item Pendente (Decisão Fiscal)'
          : `${faltandoFiscal} Itens Pendentes (Decisão Fiscal)`,
      );
    }
    resumoTexto = partes.join(' · ');
  } else if (parciais > 0) {
    resumoTexto =
      parciais === 1
        ? '1 Item Parcialmente Recebido'
        : `${parciais} Itens Parcialmente Recebidos`;
  } else if (aptos === 0) {
    resumoTexto = 'Nenhum item ativo na conferência';
  }

  return {
    faltandoProduto,
    faltandoFiscal,
    parciais,
    aptos,
    bloqueantes,
    resumoTexto,
  };
}

function getBadgeClasses(cor: StatusDerivadoResultado['cor']): string {
  switch (cor) {
    case 'red':
      return 'border-red-300 bg-red-50 text-red-800 dark:border-red-800 dark:bg-red-950/45 dark:text-red-200';
    case 'amber':
      return 'border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950/45 dark:text-amber-200';
    case 'blue':
      return 'border-blue-300 bg-blue-50 text-blue-800 dark:border-blue-800 dark:bg-blue-950/45 dark:text-blue-200';
    case 'emerald':
      return 'border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/45 dark:text-emerald-200';
    case 'slate':
      return 'border-slate-300 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-900/50 dark:text-slate-300';
  }
}

function renderIcone(cor: StatusDerivadoResultado['cor']) {
  switch (cor) {
    case 'red':
      return <XCircle className="h-3 w-3 shrink-0" />;
    case 'amber':
      return <AlertTriangle className="h-3 w-3 shrink-0" />;
    case 'blue':
      return <Clock className="h-3 w-3 shrink-0" />;
    case 'emerald':
      return <CheckCircle2 className="h-3 w-3 shrink-0" />;
    case 'slate':
      return <Ban className="h-3 w-3 shrink-0" />;
  }
}

export type StatusDerivadoBadgeProps = {
  status: StatusDerivadoResultado;
  testId?: string;
  compact?: boolean;
};

export function StatusDerivadoBadge({
  status,
  testId,
  compact = false,
}: StatusDerivadoBadgeProps) {
  return (
    <span
      data-testid={testId}
      data-status-derivado={status.codigo}
      data-bloqueante={status.bloqueante ? 'true' : 'false'}
      title={status.tooltip}
      className={`inline-flex items-center gap-1 rounded-full border font-medium whitespace-nowrap ${
        compact ? 'px-2 py-0.5 text-[10px]' : 'px-2.5 py-0.5 text-[11px]'
      } ${getBadgeClasses(status.cor)}`}
    >
      {renderIcone(status.cor)}
      <span>{status.label}</span>
    </span>
  );
}
