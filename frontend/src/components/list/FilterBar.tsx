import { useId } from 'react';
import { X } from 'lucide-react';
import { NexusButton } from '@/components/nexus';

type FilterOption = { value: string; label: string };

type FilterBarProps = {
  filters: { key: string; label: string; value: string; options: FilterOption[] }[];
  onChange: (key: string, value: string) => void;
  onClear?: () => void;
};

export function FilterBar({ filters, onChange, onClear }: FilterBarProps) {
  const baseId = useId().replace(/:/g, '');
  if (!filters.length) return null;
  const active = filters.filter((filter) => filter.value);
  const clearAll = () => {
    if (onClear) onClear();
    else active.forEach((filter) => onChange(filter.key, ''));
  };

  return (
    <div className="mb-4 space-y-2">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:flex xl:flex-wrap xl:items-end">
        {filters.map((filter) => {
          const id = `${baseId}-${filter.key}`;
          return (
            <div key={filter.key} className="space-y-1.5">
              <label htmlFor={id} className="nexus-label">
                {filter.label}
              </label>
              <select
                id={id}
                className="erp-select w-full text-sm xl:w-auto xl:min-w-40"
                value={filter.value}
                onChange={(event) => onChange(filter.key, event.target.value)}
              >
                <option value="">Todos</option>
                {filter.options.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
          );
        })}
        {active.length > 0 ? (
          <NexusButton type="button" variant="ghost" size="sm" onClick={clearAll}>
            Limpar filtros
          </NexusButton>
        ) : null}
      </div>
      {active.length > 0 ? (
        <div className="flex flex-wrap gap-1.5" aria-label="Filtros ativos">
          {active.map((filter) => {
            const option = filter.options.find((candidate) => candidate.value === filter.value);
            return (
              <button
                key={filter.key}
                type="button"
                className="inline-flex items-center gap-1 rounded-full bg-primary/10 px-2.5 py-1 text-xs font-medium text-primary hover:bg-primary/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                onClick={() => onChange(filter.key, '')}
                aria-label={`Remover filtro ${filter.label}`}
              >
                {filter.label}: {option?.label ?? filter.value}
                <X className="h-3 w-3" aria-hidden />
              </button>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}
