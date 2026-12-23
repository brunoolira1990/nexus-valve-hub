import { useEffect, useRef, useState } from 'react';

/** Verdadeiro quando o usuário prefere movimento reduzido (ou não há matchMedia). */
export function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
    return true;
  }
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/**
 * Contador animado dos KPIs (padrão Power BI): o número sobe do valor atual
 * até o alvo com ease-out cúbico em ~600ms — no carregamento e a cada troca
 * de filtro. Com prefers-reduced-motion (ou alvo inválido), salta direto.
 */
export function useAnimatedNumber(target: number, durationMs = 600): number {
  const [display, setDisplay] = useState<number>(() => (prefersReducedMotion() ? target : 0));
  const displayRef = useRef(display);
  displayRef.current = display;
  const rafRef = useRef(0);

  useEffect(() => {
    if (!Number.isFinite(target) || prefersReducedMotion() || durationMs <= 0) {
      setDisplay(target);
      return;
    }
    const from = Number.isFinite(displayRef.current) ? displayRef.current : 0;
    if (from === target) {
      setDisplay(target);
      return;
    }
    // O relógio da animação é o timestamp do próprio rAF (primeiro quadro =
    // t0), nunca performance.now(): origens diferentes (jsdom, embeds) faziam
    // t negativo e o contador disparava para valores absurdos. t é limitado
    // a [0, 1] para o número jamais passar do alvo nem inverter o sinal.
    let start: number | null = null;
    const tick = (now: number) => {
      if (start === null) start = now;
      const t = Math.min(1, Math.max(0, (now - start) / durationMs));
      const eased = 1 - Math.pow(1 - t, 3);
      setDisplay(from + (target - from) * eased);
      if (t < 1) {
        rafRef.current = requestAnimationFrame(tick);
      }
    };
    rafRef.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafRef.current);
  }, [target, durationMs]);

  return display;
}
