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

/**
 * Períodos do BI em um único controle (chips): antes o mesmo período
 * aparecia nos chips rápidos E num select, duplicando a escolha.
 * Um clique aplica na hora; só "Personalizado" pede as datas + Aplicar.
 */
const PERIODO_OPCOES = [
  { value: 'hoje', label: 'Hoje' },
  { value: 'ultimos_7_dias', label: '7 dias' },
  { value: 'ultimos_30_dias', label: '30 dias' },
  { value: 'ultimos_90_dias', label: '90 dias' },
  { value: 'mes_atual', label: 'Mês atual' },
  { value: 'mes_anterior', label: 'Mês anterior' },
  { value: 'ano_atual', label: 'Ano atual' },
  { value: 'personalizado', label: 'Personalizado' },
] as const;

type BIFilterBarProps = {
  filters: DashboardBIFilters;
  onApply: (filters: DashboardBIFilters) => void;
  onClear: () => void;
  showEmpresa?: boolean;
};

export function BIFilterBar({ filters, onApply, onClear, showEmpresa = true }: BIFilterBarProps) {
  const [empresas, setEmpresas] = useState<Empresa[]>([]);
  // Datas do período personalizado ficam em rascunho até "Aplicar";
  // os demais períodos aplicam no clique do chip.
  const [datas, setDatas] = useState<{ data_inicio?: string; data_fim?: string }>({
    data_inicio: filters.data_inicio,
    data_fim: filters.data_fim,
  });
  const [editandoPersonalizado, setEditandoPersonalizado] = useState(false);
  const personalizado = filters.periodo === 'personalizado' || editandoPersonalizado;

  useEffect(() => {
    setDatas({ data_inicio: filters.data_inicio, data_fim: filters.data_fim });
  }, [filters.data_inicio, filters.data_fim]);

  useEffect(() => {
    if (!showEmpresa) return;
    void empresasService.getAll({ limit: 100 }).then(setEmpresas).catch(() => setEmpresas([]));
  }, [showEmpresa]);

  const aplicarPeriodo = (periodo: string) => {
    if (periodo === 'personalizado') {
      // Entra no modo personalizado sem disparar consulta com datas vazias:
      // só aplica quando as duas datas estiverem preenchidas (botão Aplicar).
      if (datas.data_inicio && datas.data_fim && datas.data_inicio <= datas.data_fim) {
        setEditandoPersonalizado(false);
        onApply({ ...filters, periodo, data_inicio: datas.data_inicio, data_fim: datas.data_fim });
      } else {
        // Sem datas completas não consulta: só abre os campos de data.
        setEditandoPersonalizado(true);
      }
      return;
    }
    setEditandoPersonalizado(false);
    onApply({ ...filters, periodo, data_inicio: undefined, data_fim: undefined });
  };

  return (
    <div className="flex flex-col items-end gap-2">
      <div className="flex flex-wrap items-center justify-end gap-1.5" role="group" aria-label="Período">
        <span className="mr-1 flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
          <Filter className="h-3.5 w-3.5" aria-hidden />
          Período
        </span>
        {PERIODO_OPCOES.map((o) => {
          const ativo =
            o.value === 'personalizado' ? personalizado : filters.periodo === o.value && !editandoPersonalizado;
          return (
            <button
              key={o.value}
              type="button"
              aria-pressed={ativo}
              onClick={() => aplicarPeriodo(o.value)}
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
        <button
          type="button"
          onClick={onClear}
          className="h-8 shrink-0 rounded-full px-3 text-xs text-muted-foreground transition-colors hover:text-foreground"
        >
          Limpar
        </button>
      </div>
      {personalizado || showEmpresa ? (
        <div className="flex flex-wrap items-center justify-end gap-2">
          {personalizado ? (
            <>
              <input
                type="date"
                aria-label="Data inicial"
                value={datas.data_inicio || ''}
                onChange={(e) => setDatas((d) => ({ ...d, data_inicio: e.target.value || undefined }))}
                className="h-9 rounded-full border border-border bg-card px-3 text-sm text-foreground shadow-sm"
              />
              <span className="text-xs text-muted-foreground">a</span>
              <input
                type="date"
                aria-label="Data final"
                value={datas.data_fim || ''}
                onChange={(e) => setDatas((d) => ({ ...d, data_fim: e.target.value || undefined }))}
                className="h-9 rounded-full border border-border bg-card px-3 text-sm text-foreground shadow-sm"
              />
              <button
                type="button"
                disabled={
                  !datas.data_inicio || !datas.data_fim || datas.data_inicio > datas.data_fim
                }
                onClick={() => {
                  setEditandoPersonalizado(false);
                  onApply({
                    ...filters,
                    periodo: 'personalizado',
                    data_inicio: datas.data_inicio,
                    data_fim: datas.data_fim,
                  });
                }}
                className="h-9 shrink-0 rounded-full bg-nexus-blue px-4 text-sm font-medium text-white shadow-sm transition-colors hover:bg-nexus-blue-strong disabled:cursor-not-allowed disabled:opacity-50"
              >
                Aplicar
              </button>
            </>
          ) : null}
          {showEmpresa ? (
            <Select
              value={filters.empresa_id || '__all__'}
              onValueChange={(v) =>
                onApply({ ...filters, empresa_id: v === '__all__' ? '' : v })
              }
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
        </div>
      ) : null}
    </div>
  );
}
