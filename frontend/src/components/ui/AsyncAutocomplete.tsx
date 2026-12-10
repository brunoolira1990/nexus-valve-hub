import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { cn } from '@/lib/utils';

type Key = number | string;

export type AsyncAutocompleteProps<T> = {
  value: Key | null;
  selectedOption?: T | null;
  placeholder?: string;
  disabled?: boolean;
  minChars?: number;
  limit?: number;
  /** Mensagem quando a busca não retorna resultados (padrão: «Nenhum resultado encontrado.»). */
  emptyMessage?: string;
  search: (term: string, limit?: number) => Promise<T[]>;
  getOptionValue: (option: T) => Key;
  getOptionLabel: (option: T) => string;
  /** Se definido, substitui o texto simples da lista (ex.: várias linhas por opção). */
  renderOption?: (option: T) => ReactNode;
  /** Rodapé fixo dentro da lista (ex.: cadastro rápido), após resultados ou mensagem. */
  renderListFooter?: (ctx: { term: string; options: T[]; loading: boolean; error: string | null }) => ReactNode;
  /** Classes extras para o painel da lista (ex.: largura mínima). */
  listBoxClassName?: string;
  inputClassName?: string;
  /** Classes do container externo (ex.: w-full). */
  wrapClassName?: string;
  onChange?: (value: Key | null, option?: T | null) => void;
  onSelect?: (option: T) => void;
  onClear?: () => void;
};

export function AsyncAutocomplete<T>({
  value,
  selectedOption = null,
  placeholder = 'Digite para buscar...',
  disabled = false,
  minChars = 2,
  limit = 20,
  emptyMessage = 'Nenhum resultado encontrado.',
  search,
  getOptionValue,
  getOptionLabel,
  renderOption,
  renderListFooter,
  listBoxClassName,
  inputClassName,
  wrapClassName,
  onChange,
  onSelect,
  onClear,
}: AsyncAutocompleteProps<T>) {
  const [open, setOpen] = useState(false);
  const [term, setTerm] = useState('');
  const [options, setOptions] = useState<T[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const reqId = useRef(0);
  const wrapRef = useRef<HTMLDivElement>(null);

  const selectedLabel = useMemo(() => {
    if (!selectedOption || value == null) return '';
    return getOptionLabel(selectedOption);
  }, [selectedOption, value, getOptionLabel]);

  const showSelected = !open && value != null && selectedLabel.length > 0;

  useEffect(() => {
    if (!open) return;
    const q = term.trim();
    if (q.length < minChars) {
      setOptions([]);
      setLoading(false);
      setError(null);
      return;
    }
    const current = ++reqId.current;
    setLoading(true);
    setError(null);
    const t = setTimeout(async () => {
      try {
        const list = await search(q, limit);
        if (reqId.current !== current) return;
        setOptions(list);
      } catch {
        if (reqId.current !== current) return;
        setOptions([]);
        setError('Falha ao buscar resultados.');
      } finally {
        if (reqId.current === current) setLoading(false);
      }
    }, 300);
    return () => clearTimeout(t);
  }, [open, term, minChars, limit, search]);

  return (
    <div ref={wrapRef} className={cn('min-w-0', wrapClassName)}>
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start">
        <div className="relative min-w-0 flex-1">
          <input
            className={cn(
              inputClassName ?? 'erp-input mt-1 w-full',
              showSelected && 'truncate',
            )}
            placeholder={placeholder}
            disabled={disabled}
            title={showSelected ? selectedLabel : undefined}
            value={open ? term : selectedLabel}
            onFocus={() => {
              setOpen(true);
              setTerm('');
            }}
            onChange={(e) => {
              setOpen(true);
              setTerm(e.target.value);
            }}
            onBlur={(e) => {
              if (e.relatedTarget instanceof Node && wrapRef.current?.contains(e.relatedTarget)) return;
              setOpen(false);
              setTerm('');
            }}
            onKeyDown={(e) => {
              if (e.key !== 'Escape') return;
              setOpen(false);
              setTerm('');
            }}
          />

          {open ? (
            <div
              className={
                listBoxClassName ??
                'absolute z-50 mt-1 max-h-64 w-full min-w-0 overflow-auto rounded-md border border-border bg-background shadow sm:min-w-[16rem]'
              }
            >
              {term.trim().length < minChars ? (
                <p className="px-3 py-2 text-xs text-muted-foreground">Digite ao menos {minChars} caracteres para buscar.</p>
              ) : loading ? (
                <p className="px-3 py-2 text-xs text-muted-foreground">Buscando...</p>
              ) : error ? (
                <p className="px-3 py-2 text-xs text-destructive">{error}</p>
              ) : options.length === 0 ? (
                <p className="px-3 py-2 text-xs text-muted-foreground">{emptyMessage}</p>
              ) : (
                <ul>
                  {options.map((opt) => {
                    const key = getOptionValue(opt);
                    return (
                      <li key={String(key)}>
                        <button
                          type="button"
                          className="min-h-11 w-full px-3 py-2 text-left text-sm hover:bg-muted whitespace-normal"
                          onMouseDown={(e) => e.preventDefault()}
                          onClick={() => {
                            onChange?.(key, opt);
                            onSelect?.(opt);
                            setOpen(false);
                            setTerm('');
                          }}
                        >
                          {renderOption ? renderOption(opt) : getOptionLabel(opt)}
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
              {renderListFooter && term.trim().length >= minChars && !loading ? (
                <div className="border-t border-border bg-muted/30">
                  {renderListFooter({ term: term.trim(), options, loading, error })}
                </div>
              ) : null}
            </div>
          ) : null}
        </div>

        {!disabled && value != null ? (
          <button
            type="button"
            className="erp-btn-outline erp-btn-sm mt-1 h-10 w-full shrink-0 px-2 sm:w-auto"
            onClick={() => {
              onChange?.(null, null);
              onClear?.();
              setTerm('');
              setOptions([]);
              setOpen(false);
            }}
            title="Limpar seleção"
          >
            Limpar
          </button>
        ) : null}
      </div>
    </div>
  );
}
