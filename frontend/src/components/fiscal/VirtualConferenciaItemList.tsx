import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';

const LIMITE_VIRTUALIZACAO = 20;
const ALTURA_ESTIMADA_ITEM = 64;
const OVERSCAN = 6;

export type VirtualConferenciaItemListProps<T extends { id: number }> = {
  items: T[];
  pinnedItemIds?: number[];
  renderItem: (item: T) => ReactNode;
  containerClassName?: string;
};

/**
 * Virtualização leve (zero dependências externas) ativada acima de 20 itens.
 * Mantém itens fixados/expandidos sempre montados para preservar o estado das abas.
 */
export function VirtualConferenciaItemList<T extends { id: number }>({
  items,
  pinnedItemIds = [],
  renderItem,
  containerClassName = 'erp-card overflow-x-auto',
}: VirtualConferenciaItemListProps<T>) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [scrollTop, setScrollTop] = useState(0);
  const [viewportHeight, setViewportHeight] = useState(640);

  const virtualizado = items.length > LIMITE_VIRTUALIZACAO;

  useEffect(() => {
    if (!virtualizado) return;
    const el = containerRef.current;
    if (!el) return;
    const scroller = el.closest('[data-cockpit-scroll="true"]') as HTMLElement | null;
    if (!scroller) return;

    const atualizar = () => {
      setScrollTop(scroller.scrollTop);
      if (scroller.clientHeight > 0) setViewportHeight(scroller.clientHeight);
    };
    atualizar();
    scroller.addEventListener('scroll', atualizar, { passive: true });
    window.addEventListener('resize', atualizar, { passive: true });
    return () => {
      scroller.removeEventListener('scroll', atualizar);
      window.removeEventListener('resize', atualizar);
    };
  }, [virtualizado]);

  const janela = useMemo(() => {
    if (!virtualizado) {
      return {
        visiveis: items,
        paddingTop: 0,
        paddingBottom: 0,
      };
    }
    const visiveisPorTela = Math.max(8, Math.ceil(viewportHeight / ALTURA_ESTIMADA_ITEM));
    const inicio = Math.max(0, Math.floor(scrollTop / ALTURA_ESTIMADA_ITEM) - OVERSCAN);
    const fim = Math.min(items.length, inicio + visiveisPorTela + OVERSCAN * 2);
    const pinnedSet = new Set(pinnedItemIds);

    const selecionados: T[] = [];
    const vistos = new Set<number>();
    for (let i = inicio; i < fim; i += 1) {
      const it = items[i];
      selecionados.push(it);
      vistos.add(it.id);
    }
    // Garante que qualquer item explicitamente expandido/focado permaneça montado
    for (const it of items) {
      if (pinnedSet.has(it.id) && !vistos.has(it.id)) {
        selecionados.push(it);
      }
    }

    return {
      visiveis: selecionados,
      paddingTop: inicio * ALTURA_ESTIMADA_ITEM,
      paddingBottom: Math.max(0, (items.length - fim) * ALTURA_ESTIMADA_ITEM),
    };
  }, [virtualizado, items, scrollTop, viewportHeight, pinnedItemIds]);

  return (
    <div
      ref={containerRef}
      data-testid="virtual-item-list"
      data-virtualized={virtualizado ? 'true' : 'false'}
      className={containerClassName}
    >
      <div
        className="text-sm"
        style={
          virtualizado
            ? {
                paddingTop: `${janela.paddingTop}px`,
                paddingBottom: `${janela.paddingBottom}px`,
                contain: 'layout style',
              }
            : undefined
        }
      >
        {janela.visiveis.map((item) => renderItem(item))}
      </div>
    </div>
  );
}
