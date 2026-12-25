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

/**
 * Valor salvo continua valido? Aceita empresa, 'todas' (consolidado) e
 * 'grupo:<matriz>' (matriz + filiais). Homologacao 25/12: sem o grupo
 * aqui, trocar para grupo voltava sozinho para a matriz ao recarregar.
 */
export function empresaAtivaValida(
  valor: string | null,
  empresas: { id: number; empresa_pai_id?: number | null }[],
): boolean {
  if (!valor) return false;
  if (valor === EMPRESA_CONSOLIDADO) return true;
  if (valor.startsWith('grupo:')) {
    const matrizId = valor.slice('grupo:'.length);
    return empresas.some(
      (item) =>
        String(item.id) === matrizId &&
        empresas.some((filial) => filial.empresa_pai_id === item.id),
    );
  }
  return empresas.some((item) => String(item.id) === valor);
}

export function setEmpresaAtiva(usuarioId: number | null, valor: string): void {
  try {
    localStorage.setItem(CHAVE_ATUAL, valor);
    if (usuarioId) localStorage.setItem(chaveUsuario(usuarioId), valor);
  } catch {
    // Sem storage (modo privado etc.): a troca vale só até recarregar.
  }
}
