import { useEffect, useState } from 'react';
import { produtosService } from '@/services/api/produtos';
import type { Produto } from '@/types';

export const inputClass =
  'mt-1 w-full rounded-[10px] border border-border bg-card px-3 py-2 text-[14px]';
export const labelClass = 'block text-[13px] font-semibold text-nexus-ink';

export function fmtQtd(valor?: string | number | null): string {
  if (valor == null || valor === '') return '—';
  const n = Number(valor);
  if (Number.isNaN(n)) return '—';
  return n.toLocaleString('pt-BR', { minimumFractionDigits: 3, maximumFractionDigits: 3 });
}

export function fmtMoeda(valor?: string | number | null): string {
  const n = Number(valor ?? 0);
  if (Number.isNaN(n)) return 'R$ 0,00';
  return n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

export function fmtData(iso?: string | null): string {
  if (!iso) return '—';
  const [ano, mes, dia] = iso.slice(0, 10).split('-');
  return ano && mes && dia ? `${dia}/${mes}/${ano}` : iso;
}

export function KpiCard({
  icon,
  label,
  value,
  detail,
  tom,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  detail?: string;
  tom?: 'alerta' | 'erro' | 'positivo';
}) {
  const cor =
    tom === 'erro'
      ? 'text-destructive'
      : tom === 'alerta'
        ? 'text-warning'
        : tom === 'positivo'
          ? 'text-success'
          : 'text-foreground';
  return (
    <div className="rounded-xl border border-border bg-card p-4 shadow-sm">
      <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
        {icon}
        {label}
      </div>
      <div className={`mt-2 text-2xl font-bold tabular-nums ${cor}`}>{value}</div>
      {detail ? <div className="mt-1 text-xs text-muted-foreground">{detail}</div> : null}
    </div>
  );
}

export function SituacaoBadge({ situacao }: { situacao: string }) {
  const mapa: Record<string, { rotulo: string; classe: string }> = {
    reposicao: {
      rotulo: 'Repor',
      classe: 'bg-warning-soft text-warning-soft-foreground',
    },
    saldo_negativo: {
      rotulo: 'Saldo negativo',
      classe: 'bg-destructive-soft text-destructive-soft-foreground',
    },
    acima_maximo: { rotulo: 'Acima do máximo', classe: 'bg-info-soft text-info-soft-foreground' },
    sem_giro: { rotulo: 'Sem giro 12m', classe: 'bg-muted text-muted-foreground' },
    normal: { rotulo: 'Normal', classe: 'bg-success-soft text-success-soft-foreground' },
  };
  const item = mapa[situacao] ?? mapa.normal;
  return (
    <span
      className={`inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${item.classe}`}
    >
      {item.rotulo}
    </span>
  );
}

/** Busca de produto por codigo/descricao (sem modal). */
export function ProdutoBuscaSelect({
  label,
  valueId,
  onSelect,
}: {
  label: string;
  valueId: number | null;
  onSelect: (produto: Produto | null) => void;
}) {
  const [termo, setTermo] = useState('');
  const [opcoes, setOpcoes] = useState<Produto[]>([]);
  const [selecionado, setSelecionado] = useState<Produto | null>(null);

  useEffect(() => {
    if (!valueId) setSelecionado(null);
  }, [valueId]);

  useEffect(() => {
    if (termo.trim().length < 2) {
      setOpcoes([]);
      return;
    }
    const timer = window.setTimeout(() => {
      produtosService
        .search(termo.trim(), 12)
        .then(setOpcoes)
        .catch(() => setOpcoes([]));
    }, 300);
    return () => window.clearTimeout(timer);
  }, [termo]);

  return (
    <div>
      <label className={labelClass}>
        {label}
        <input
          aria-label={label}
          className={inputClass}
          placeholder="Buscar por código ou descrição…"
          value={
            selecionado
              ? `${selecionado.codigo_completo || ''} — ${selecionado.descricao}`
              : termo
          }
          onChange={(e) => {
            setSelecionado(null);
            onSelect(null);
            setTermo(e.target.value);
          }}
        />
      </label>
      {opcoes.length > 0 && !selecionado ? (
        <ul className="mt-1 max-h-56 overflow-auto rounded-[10px] border border-border bg-card">
          {opcoes.map((produto) => (
            <li key={produto.id}>
              <button
                type="button"
                className="w-full px-3 py-2 text-left text-[13px] hover:bg-muted/50"
                onClick={() => {
                  setSelecionado(produto);
                  setOpcoes([]);
                  onSelect(produto);
                }}
              >
                <span className="font-mono font-semibold">
                  {produto.codigo_completo || produto.id}
                </span>{' '}
                — {produto.descricao}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

export function mensagemErroApi(erro: unknown, padrao: string): string {
  const dados = (erro as { response?: { data?: unknown } })?.response?.data;
  if (dados && typeof dados === 'object') {
    const textos: string[] = [];
    for (const valor of Object.values(dados as Record<string, unknown>)) {
      if (typeof valor === 'string') textos.push(valor);
      else if (Array.isArray(valor)) textos.push(valor.map(String).join(' '));
    }
    if (textos.length) return textos.join(' ');
  }
  return padrao;
}
