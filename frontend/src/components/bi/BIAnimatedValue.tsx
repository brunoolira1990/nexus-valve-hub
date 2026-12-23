import type { BIKpi } from '@/services/api/dashboard';
import { useAnimatedNumber } from '@/hooks/useAnimatedNumber';
import { formatKpiNumeroAnimado, formatKpiValor } from './biFormat';

/**
 * Valor de KPI com contador animado: formata cada quadro intermediário no
 * formato do próprio KPI (moeda/número/percentual). Valores não numéricos
 * são exibidos como vieram, sem animação.
 */
export function BIAnimatedValue({ kpi }: { kpi: BIKpi }) {
  const target = Number(kpi.valor);
  const animated = useAnimatedNumber(Number.isFinite(target) ? target : 0);
  if (!Number.isFinite(target)) {
    return <>{formatKpiValor(kpi)}</>;
  }
  return <>{formatKpiNumeroAnimado(kpi, animated)}</>;
}
