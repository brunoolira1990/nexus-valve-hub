import { useEffect, useState } from 'react';
import api from '@/services/api/config';

export type CadastroResumoDados = Record<string, number | string | null | undefined>;

/** Busca o resumo/KPIs de um cadastro (endpoint `resumo/` do redesenho Onda 2). */
export function useCadastroResumo(path: string): CadastroResumoDados | null {
  const [dados, setDados] = useState<CadastroResumoDados | null>(null);
  useEffect(() => {
    let ativo = true;
    api
      .get<CadastroResumoDados>(`${path}resumo/`)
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

export function CadastroKpi({
  rotulo,
  valor,
  detalhe,
}: {
  rotulo: string;
  valor: string;
  detalhe?: string;
}) {
  return (
    <div className="rounded-2xl border border-border bg-card px-4 py-3.5 shadow-sm">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
        {rotulo}
      </p>
      <p className="mt-1 text-2xl font-bold tabular-nums text-nexus-petrol">{valor}</p>
      {detalhe ? <p className="mt-0.5 text-xs text-muted-foreground">{detalhe}</p> : null}
    </div>
  );
}

export function numeroResumo(
  dados: CadastroResumoDados | null,
  chave: string,
): string {
  const valor = dados?.[chave];
  if (valor === null || valor === undefined || valor === '') return '—';
  const n = Number(valor);
  return Number.isFinite(n) ? n.toLocaleString('pt-BR') : String(valor);
}

/** Chips de filtro de status (Todos/Ativos/Inativos[/Bloqueados]). */
export function CadastroStatusFiltro({
  valor,
  onChange,
  comBloqueados = false,
}: {
  valor: string;
  onChange: (valor: string) => void;
  comBloqueados?: boolean;
}) {
  const opcoes = [
    { valor: '', rotulo: 'Todos' },
    { valor: 'true', rotulo: 'Ativos' },
    { valor: 'false', rotulo: 'Inativos' },
  ];
  return (
    <>
      {opcoes.map((opcao) => (
        <button
          key={opcao.rotulo}
          type="button"
          aria-pressed={valor === opcao.valor}
          className={valor === opcao.valor ? 'bg-primary/10 font-bold text-primary' : ''}
          onClick={() => onChange(opcao.valor)}
        >
          {opcao.rotulo}
        </button>
      ))}
      {comBloqueados ? (
        <button
          type="button"
          aria-pressed={valor === 'bloqueados'}
          className={valor === 'bloqueados' ? 'bg-destructive/10 font-bold text-destructive' : ''}
          onClick={() => onChange(valor === 'bloqueados' ? '' : 'bloqueados')}
        >
          Bloqueados
        </button>
      ) : null}
    </>
  );
}

/** Avatar de iniciais para a primeira coluna das listas de cadastro. */
export function CadastroAvatar({ nome }: { nome: string }) {
  const partes = (nome || '?').trim().split(/\s+/).filter(Boolean);
  const iniciais = (partes[0]?.[0] || '?') + (partes.length > 1 ? partes[partes.length - 1][0] : '');
  return (
    <span
      aria-hidden
      className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary/10 text-[13px] font-bold uppercase text-primary"
    >
      {iniciais}
    </span>
  );
}
