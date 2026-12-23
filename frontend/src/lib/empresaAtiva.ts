/**
 * Multiempresa (Onda 2, Módulo 1) — empresa ativa do cabeçalho.
 *
 * A escolha é persistida por usuário no navegador e espelhada numa chave
 * "atual" que o interceptor da API lê para enviar o header X-Empresa-Id.
 * O valor 'todas' é a visão consolidada (backend não filtra).
 */

export const EMPRESA_CONSOLIDADO = 'todas';

const CHAVE_ATUAL = 'nexus_empresa_ativa';

function chaveUsuario(usuarioId: number): string {
  return `nexus_empresa_ativa_usuario_${usuarioId}`;
}

export function getEmpresaAtivaAtual(): string | null {
  try {
    return localStorage.getItem(CHAVE_ATUAL);
  } catch {
    return null;
  }
}

export function getEmpresaAtivaDoUsuario(usuarioId: number): string | null {
  try {
    return localStorage.getItem(chaveUsuario(usuarioId));
  } catch {
    return null;
  }
}

export function setEmpresaAtiva(usuarioId: number | null, valor: string): void {
  try {
    localStorage.setItem(CHAVE_ATUAL, valor);
    if (usuarioId) localStorage.setItem(chaveUsuario(usuarioId), valor);
  } catch {
    // Sem storage (modo privado etc.): a troca vale só até recarregar.
  }
}
