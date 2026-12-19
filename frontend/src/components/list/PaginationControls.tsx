import { NexusButton } from '@/components/nexus';
import { formatPageRange, PAGE_SIZE_OPTIONS } from '@/lib/apiList';

type PaginationControlsProps = {
  page: number;
  pageSize: number;
  count: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (size: number) => void;
};

export function PaginationControls({
  page,
  pageSize,
  count,
  totalPages,
  onPageChange,
  onPageSizeChange,
}: PaginationControlsProps) {
  const canPrev = page > 1;
  const canNext = totalPages > 0 && page < totalPages;

  return (
    <div className="flex flex-col gap-3 border-t border-border px-[18px] py-3.5 text-sm sm:flex-row sm:items-center sm:justify-between">
      <span className="text-muted-foreground" aria-live="polite">
        {formatPageRange(page, pageSize, count)}
      </span>
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-muted-foreground">
          Por página
          <select
            aria-label="Registros por página"
            className="erp-select h-10 w-auto rounded-full py-0 text-sm"
            value={pageSize}
            onChange={(event) => onPageSizeChange(Number(event.target.value))}
          >
            {PAGE_SIZE_OPTIONS.map((size) => (
              <option key={size} value={size}>
                {size}
              </option>
            ))}
          </select>
        </label>
        <div className="flex gap-1">
          <NexusButton
            type="button"
            variant="outline"
            size="sm"
            disabled={!canPrev}
            onClick={() => onPageChange(page - 1)}
          >
            Anterior
          </NexusButton>
          <NexusButton
            type="button"
            variant="outline"
            size="sm"
            disabled={!canNext}
            onClick={() => onPageChange(page + 1)}
          >
            Próxima
          </NexusButton>
        </div>
      </div>
    </div>
  );
}
