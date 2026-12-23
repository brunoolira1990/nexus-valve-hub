/**
 * RBAC (Onda 2, Módulo 2) — consumo do payload `rbac` do contexto.
 *
 * Sem payload (backend antigo/mocks) ou com acesso total (admin/legado
 * sem vínculo), nada é escondido: a restrição só existe para usuário
 * com vínculo, espelhando a regra de transição do backend.
 */
import type { AppContextoRbac } from '@/services/api/appContexto';

export function podeAcessarModulo(
  rbac: AppContextoRbac | undefined | null,
  moduloId: string | undefined | null,
): boolean {
  if (!moduloId) return true;
  if (!rbac || rbac.acesso_total) return true;
  return rbac.modulos.includes(moduloId);
}

export function filtrarModulosPermitidos<T extends { id: string }>(
  rbac: AppContextoRbac | undefined | null,
  modulos: T[],
): T[] {
  if (!rbac || rbac.acesso_total) return modulos;
  return modulos.filter((modulo) => rbac.modulos.includes(modulo.id));
}
