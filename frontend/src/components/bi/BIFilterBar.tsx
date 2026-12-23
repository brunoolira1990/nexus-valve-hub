import { useEffect, useState } from 'react';
import { Filter } from 'lucide-react';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { empresasService } from '@/services/api/empresas';
import type { Empresa } from '@/types';
import type { DashboardBIFilters } from '@/hooks/useDashboardBI';

const PERIODO_OPCOES = [
  { value: 'mes_atual', label: 'Mês atual' },
  { value: 'ultimos_30_dias', label: 'Últimos 30 dias' },
  { value: 'ultimos_90_dias', label: 'Últimos 90 dias' },
  { value: 'ano_atual', label: 'Ano atual' },
  { value: 'personalizado', label: 'Personalizado' },
  { value: 'hoje', label: 'Hoje' },
  { value: 'ultimos_7_dias', label: 'Últimos 7 dias' },
  { value: 'mes_anterior', label: 'Mês anterior' },
] as const;

/** Slicers rápidos de período (padrão Power BI): um clique aplica na hora. */
const SLICER_OPCOES = [
  { value: 'hoje', label: 'Hoje' },
  { value: 'ultimos_7_dias', label: '7 dias' },
  { value: 'ultimos_30_dias', label: '30 dias' },
  { value: 'mes_atual', label: 'Mês atual' },
  { value: 'ano_atual', label: 'Ano atual' },
] as const;

type BIFilterBarProps = {
  filters: DashboardBIFilters;
  onApply: (filters: DashboardBIFilters) => void;
  onClear: () => void;
  showEmpresa?: boolean;
};

/**
 * Toolbar de filtros no padrão Odoo: uma linha de 36px, fundo transparente e
 * alinhada à direita, logo acima da barra de abas. Os `<label>` empilhados da
 * versão antiga sumiram junto com o card — o nome de cada campo passa a vir de
 * `aria-label`, que é o que leitores de tela leem num controle de toolbar.
 */
export function BIFilterBar({ filters, onApply, onClear, showEmpresa = true }: BIFilterBarProps) {
  const [draft, setDraft] = useState<DashboardBIFilters>(filters);
  const [empresas, setEmpresas] = useState<Empresa[]>([]);

  useEffect(() => {
    setDraft(filters);
  }, [filters]);

  useEffect(() => {
    if (!showEmpresa) return;
    void empresasService.getAll({ limit: 100 }).then(setEmpresas).catch(() => setEmpresas([]));
  }, [showEmpresa]);

  return (
    <div className="flex flex-col items-end gap-2">
      <div className="flex flex-wrap items-center justify-end gap-1.5" role="group" aria-label="Período rápido">
        {SLICER_OPCOES.map((o) => {
          const ativo = filters.periodo === o.value;
          return (
            <button
              key={o.value}
              type="button"
              aria-pressed={ativo}
              onClick={() =>
                onApply({ ...filters, periodo: o.value, data_inicio: undefined, data_fim: undefined })
              }
              className={
                'h-8 shrink-0 rounded-full border px-3 text-xs font-medium shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ' +
                (ativo
                  ? 'border-nexus-blue bg-nexus-blue text-white'
                  : 'border-border bg-card text-muted-foreground hover:border-nexus-blue/40 hover:text-foreground')
              }
            >
              {o.label}
            </button>
          );
        })}
      </div>
    <div className="flex flex-wrap items-center justify-end gap-2 sm:h-10 sm:flex-nowrap">
      <span className="mr-auto flex items-center gap-1.5 text-xs font-medium text-muted-foreground sm:mr-0">
        <Filter className="h-3.5 w-3.5" aria-hidden />
        Filtrar
      </span>
      <Select value={draft.periodo} onValueChange={(v) => setDraft((f) => ({ ...f, periodo: v }))}>
        <SelectTrigger
          aria-label="Período"
          className="h-9 w-auto min-w-[9.5rem] rounded-full bg-card text-sm shadow-sm transition-colors hover:border-nexus-blue/40"
        >
          <SelectValue placeholder="Período" />
        </SelectTrigger>
        <SelectContent>
          {PERIODO_OPCOES.map((o) => (
            <SelectItem key={o.value} value={o.value}>
              {o.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {draft.periodo === 'personalizado' ? (
        <>
          <input
            type="date"
            aria-label="Data inicial"
            value={draft.data_inicio || ''}
            onChange={(e) => setDraft((f) => ({ ...f, data_inicio: e.target.value || undefined }))}
            className="h-9 rounded-full border border-border bg-card px-3 text-sm text-foreground shadow-sm"
          />
          <span className="text-xs text-muted-foreground">a</span>
          <input
            type="date"
            aria-label="Data final"
            value={draft.data_fim || ''}
            onChange={(e) => setDraft((f) => ({ ...f, data_fim: e.target.value || undefined }))}
            className="h-9 rounded-full border border-border bg-card px-3 text-sm text-foreground shadow-sm"
          />
        </>
      ) : null}
      {showEmpresa ? (
        <Select
          value={draft.empresa_id || '__all__'}
          onValueChange={(v) => setDraft((f) => ({ ...f, empresa_id: v === '__all__' ? '' : v }))}
        >
          <SelectTrigger
            aria-label="Empresa"
            className="h-9 w-auto min-w-[12rem] rounded-full bg-card text-sm shadow-sm transition-colors hover:border-nexus-blue/40"
          >
            <SelectValue placeholder="Todas as empresas" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="__all__">Todas as empresas</SelectItem>
            {empresas.map((e) => (
              <SelectItem key={e.id} value={String(e.id)}>
                {e.razao_social || e.nome_fantasia || `Empresa #${e.id}`}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      ) : null}
      <button
        type="button"
        disabled={
          draft.periodo === 'personalizado' &&
          (!draft.data_inicio || !draft.data_fim || draft.data_inicio > draft.data_fim)
        }
        onClick={() =>
          onApply(
            draft.periodo === 'personalizado'
              ? draft
              : { ...draft, data_inicio: undefined, data_fim: undefined },
          )
        }
        className="h-9 shrink-0 rounded-full bg-nexus-blue px-4 text-sm font-medium text-white shadow-sm transition-colors hover:bg-nexus-blue-strong disabled:cursor-not-allowed disabled:opacity-50"
      >
        Aplicar
      </button>
      <button
        type="button"
        onClick={onClear}
        className="h-9 shrink-0 rounded-full px-3 text-sm text-muted-foreground transition-colors hover:text-foreground"
      >
        Limpar
      </button>
    </div>
    </div>
  );
}