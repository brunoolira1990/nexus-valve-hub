import type { EnderecoEmail } from '@/services/api/emails';

export function fmtDataHora(iso: string | null): string {
  if (!iso) return '—';
  const data = new Date(iso);
  if (Number.isNaN(data.getTime())) return '—';
  const hoje = new Date();
  const mesmoDia = data.toDateString() === hoje.toDateString();
  if (mesmoDia) {
    return data.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  }
  return data.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', year: '2-digit' });
}

export function fmtTamanho(bytes: number | null | undefined): string {
  if (bytes == null) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

export function rotuloEndereco(endereco: EnderecoEmail): string {
  return endereco.nome || endereco.endereco;
}

export function iniciais(nome: string, endereco: string): string {
  const base = (nome || endereco || '?').trim();
  const partes = base.split(/\s+/).filter(Boolean);
  if (partes.length >= 2) return (partes[0][0] + partes[partes.length - 1][0]).toUpperCase();
  return base.slice(0, 2).toUpperCase();
}

export const inputClass =
  'mt-1 w-full rounded-[10px] border border-border bg-card px-3 py-2 text-[14px]';
export const labelClass = 'block text-[13px] font-semibold text-nexus-ink';
export const botaoPrimario =
  'inline-flex items-center gap-2 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60';
export const botaoSecundario =
  'inline-flex items-center gap-2 rounded-[10px] border border-border bg-card px-3 py-2 text-[13.5px] font-semibold disabled:opacity-60';
