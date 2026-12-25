import { Link } from 'react-router-dom';
import { Building2 } from 'lucide-react';
import { formatCnpjDisplay } from '@/lib/cnpj';
import { EMPRESA_CONSOLIDADO } from '@/lib/empresaAtiva';
import type { AppContextoEmpresa } from '@/services/api/appContexto';

type Props = {
  empresa: AppContextoEmpresa | null;
  /** Enquanto a sessão carrega, mostra esqueleto — nunca "não configurada". */
  loading?: boolean;
  /** Multiempresa: com mais de uma empresa acessível, vira seletor (sem modal). */
  empresas?: AppContextoEmpresa[];
  /** Id da empresa ativa como string, ou 'todas' (consolidado). */
  empresaAtivaValor?: string;
  onTrocarEmpresa?: (valor: string) => void;
};

export function EmpresaAtualBadge({
  empresa,
  loading,
  empresas,
  empresaAtivaValor,
  onTrocarEmpresa,
}: Props) {
  if (loading) {
    return (
      <span
        data-testid="empresa-badge-loading"
        aria-hidden
        className="hidden h-4 w-36 animate-pulse rounded bg-muted sm:inline-block"
      />
    );
  }
  if (!empresa) {
    return (
      <span
        className="hidden sm:inline-flex items-center gap-1.5 text-xs text-warning-soft-foreground min-w-0 truncate"
        title="Empresa não configurada"
      >
        <Building2 className="h-3.5 w-3.5 shrink-0" />
        Empresa não configurada
      </span>
    );
  }

  if (empresas && empresas.length > 1 && onTrocarEmpresa) {
    return (
      <span className="hidden sm:inline-flex items-center gap-1.5 text-xs font-medium text-foreground/90 min-w-0">
        <Building2 className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
        <select
          aria-label="Empresa ativa"
          data-testid="seletor-empresa-ativa"
          className="min-w-0 max-w-[42vw] truncate rounded-sm bg-transparent py-0.5 pr-1 font-medium hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          value={empresaAtivaValor ?? String(empresa.id)}
          onChange={(event) => onTrocarEmpresa(event.target.value)}
        >
          {empresas
            .filter((item) => !item.empresa_pai_id)
            .map((matriz) => {
              const filiais = empresas.filter((e) => e.empresa_pai_id === matriz.id);
              const rotulo = (e: AppContextoEmpresa) =>
                `${e.nome_exibicao}${e.sufixo_cnpj ? ` · /${e.sufixo_cnpj}` : ''}${e.uf ? ` · ${e.uf}` : ''}`;
              if (filiais.length === 0) {
                return (
                  <option key={matriz.id} value={String(matriz.id)}>
                    {rotulo(matriz)}
                  </option>
                );
              }
              return (
                <optgroup key={matriz.id} label={rotulo(matriz)}>
                  <option value={String(matriz.id)}>{rotulo(matriz)} (matriz)</option>
                  {filiais.map((filial) => (
                    <option key={filial.id} value={String(filial.id)}>
                      {rotulo(filial)} (filial)
                    </option>
                  ))}
                  <option value={`grupo:${matriz.id}`}>
                    {matriz.nome_exibicao} — grupo (matriz + filiais)
                  </option>
                </optgroup>
              );
            })}
          {empresas
            .filter(
              (item) =>
                item.empresa_pai_id &&
                !empresas.some((e) => e.id === item.empresa_pai_id),
            )
            .map((item) => (
              <option key={item.id} value={String(item.id)}>
                {item.nome_exibicao} (filial)
              </option>
            ))}
          <option value={EMPRESA_CONSOLIDADO}>Todas as empresas (consolidado)</option>
        </select>
      </span>
    );
  }

  const tooltip = `${empresa.razao_social} · CNPJ ${formatCnpjDisplay(empresa.cnpj)}`;

  return (
    <Link
      to="/empresas"
      className="hidden sm:inline-flex items-center gap-1.5 text-xs font-medium text-foreground/90 hover:text-primary min-w-0 max-w-[28vw] md:max-w-[36vw] lg:max-w-[42vw] xl:max-w-none transition-colors"
      title={tooltip}
      aria-label="Ver empresa atual"
    >
      <Building2 className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
      <span className="truncate">{empresa.nome_exibicao}</span>
    </Link>
  );
}
