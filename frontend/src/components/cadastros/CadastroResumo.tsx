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

/**
 * Identidade da primeira coluna (correção visual 2026-12-25): avatar +
 * nome em UMA linha (trunca com reticências, nome completo no title) e
 * detalhe discreto em segunda linha. Sem isso, listas com muitas colunas
 * quebravam o nome em 3 linhas e a linha ficava gigante.
 */
export function CadastroIdentidade({
  nome,
  detalhe,
  comAvatar = true,
}: {
  nome: string;
  detalhe?: string | null;
  comAvatar?: boolean;
}) {
  return (
    <div className="flex min-w-[230px] max-w-[340px] items-center gap-3">
      {comAvatar ? <CadastroAvatar nome={nome} /> : null}
      <div className="min-w-0">
        <div
          className="truncate whitespace-nowrap text-[14.5px] font-semibold text-nexus-petrol"
          title={nome}
        >
          {nome}
        </div>
        {detalhe ? (
          <div className="truncate text-xs text-muted-foreground" title={detalhe}>
            {detalhe}
          </div>
        ) : null}
      </div>
    </div>
  );
}

/**
 * Código de colaborador pode conter documento pessoal (CPF digitado no
 * campo livre): em lista, código longo nunca aparece inteiro — só os
 * dois últimos caracteres. Código curto de matrícula aparece normal.
 */
export function mascararCodigoColaborador(codigo?: string | null): string {
  const limpo = (codigo || '').trim();
  if (!limpo) return '';
  const alfanumerico = limpo.replace(/[^0-9A-Za-z]/g, '');
  if (alfanumerico.length >= 9) return `cód. •••${alfanumerico.slice(-2)}`;
  return `cód. ${limpo}`;
}

/** Badges resumidos: no máximo `max` visíveis + "+N" (lista completa no title). */
export function CadastroBadgesResumo({
  rotulos,
  max = 2,
}: {
  rotulos: string[];
  max?: number;
}) {
  if (rotulos.length === 0) {
    return <span className="text-xs text-muted-foreground">—</span>;
  }
  const visiveis = rotulos.slice(0, max);
  const restantes = rotulos.length - visiveis.length;
  return (
    <div
      className="flex flex-nowrap items-center gap-1 whitespace-nowrap"
      title={rotulos.join(', ')}
    >
      {visiveis.map((rotulo) => (
        <span
          key={rotulo}
          className="inline-flex rounded-full bg-primary/10 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-primary"
        >
          {rotulo}
        </span>
      ))}
      {restantes > 0 ? (
        <span className="inline-flex rounded-full bg-muted px-2 py-0.5 text-[10px] font-semibold text-muted-foreground">
          +{restantes}
        </span>
      ) : null}
    </div>
  );
}
