import { X } from 'lucide-react';

interface InheritedBadgeProps {
  /** Rótulo humano do campo (ex.: "Norma técnica") — sai no título de acessibilidade. */
  campo: string;
  /** Valor que a família fornece; aparece no título ao passar o mouse. */
  valor: string;
  /** Zera o campo para o usuário digitar um override próprio. */
  onLimpar: () => void;
}

/**
 * Tag de herança família -> produto. Some sozinha quando o valor do produto
 * deixa de ser igual ao da família (override).
 */
export function InheritedBadge({ campo, valor, onLimpar }: InheritedBadgeProps) {
  return (
    <span
      className="inline-flex items-center gap-1 rounded-full border border-info/40 bg-info-soft px-2 py-0.5 text-[11px] font-medium text-info-soft-foreground "
      title={`${campo}: ${valor || '—'} (herdado da Família/Figura)`}
    >
      Herdado da Família
      <button
        type="button"
        onClick={onLimpar}
        aria-label={`Remover herança de ${campo} e digitar outro valor`}
        className="rounded-full p-0.5 text-info-soft-foreground transition-colors hover:bg-info-soft hover:text-info-soft-foreground "
      >
        <X className="h-3 w-3" />
      </button>
    </span>
  );
}
