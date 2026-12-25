import { useEffect, useState } from 'react';
import api from '@/services/api/config';

export type ResumoListaDados = Record<string, number | string | null | undefined>;

/** KPIs das listas redesenhadas (endpoint `resumo/`), respeitando o
 * escopo de empresa/RBAC do backend. Falha silenciosa: lista sem KPI
 * continua utilizável. */
export function useResumoLista(path: string): ResumoListaDados | null {
  const [dados, setDados] = useState<ResumoListaDados | null>(null);
  useEffect(() => {
    let ativo = true;
    api
      .get<ResumoListaDados>(`${path}resumo/`)
      .then((r) => {
        if (ativo) setDados(r.data);
      })
      .catch(() => {
        if (ativo) setDados(null);
      });
    return () => {
      ativo = false;
    };
  }, [path]);
  return dados;
}

export function KpiLista({
  rotulo,
  valor,
  detalhe,
  alerta = false,
}: {
  rotulo: string;
  valor: string;
  detalhe?: string;
  alerta?: boolean;
}) {
  return (
    <div className="rounded-2xl border border-border bg-card px-4 py-3.5 shadow-sm">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
        {rotulo}
      </p>
      <p
        className={`mt-1 text-2xl font-bold tabular-nums ${
          alerta ? 'text-destructive' : 'text-nexus-petrol'
        }`}
      >
        {valor}
      </p>
      {detalhe ? <p className="mt-0.5 text-xs text-muted-foreground">{detalhe}</p> : null}
    </div>
  );
}

export function numeroResumoLista(
  dados: ResumoListaDados | null,
  chave: string,
): string {
  const valor = dados?.[chave];
  if (valor === null || valor === undefined || valor === '') return '—';
  const n = Number(valor);
  return Number.isFinite(n) ? n.toLocaleString('pt-BR') : String(valor);
}

export function dinheiroResumoLista(
  dados: ResumoListaDados | null,
  chave: string,
): string {
  const valor = dados?.[chave];
  if (valor === null || valor === undefined || valor === '') return '—';
  const n = Number(valor);
  if (!Number.isFinite(n)) return String(valor);
  return n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

/** Nome em uma linha (trunca) + linha secundária discreta: padrão de
 * lista compacta Onda 2, sem quebra em 3 linhas. */
export function CelulaPrincipal({
  principal,
  secundario,
  titulo,
}: {
  principal: string;
  secundario?: string | null;
  titulo?: string;
}) {
  return (
    <div className="min-w-0 max-w-[340px]">
      <p className="truncate font-semibold text-nexus-petrol" title={titulo || principal}>
        {principal}
      </p>
      {secundario ? (
        <p className="truncate text-xs text-muted-foreground" title={secundario}>
          {secundario}
        </p>
      ) : null}
    </div>
  );
}
