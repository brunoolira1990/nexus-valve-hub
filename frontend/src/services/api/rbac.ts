import api from './config';

/** Gestão de acessos RBAC (Onda 2, Módulo 2) — só admin global. */

export type RbacAcesso = {
  id: number;
  usuario: number;
  usuario_username: string;
  usuario_nome: string;
  empresa: number;
  empresa_nome: string;
  papel: string;
  papel_label: string;
  modulos: string[];
  ativo: boolean;
};

export type RbacUsuario = {
  id: number;
  username: string;
  nome: string;
  email: string;
  is_active: boolean;
  is_superuser: boolean;
  grupos: string[];
  acessos: RbacAcesso[];
};

export type RbacCatalogo = {
  modulos: { id: string; label: string }[];
  papeis: { id: string; label: string }[];
  empresas: { id: number; nome: string; cnpj: string }[];
};

export type RbacAcessoPayload = {
  usuario: number;
  empresa: number;
  papel: string;
  modulos: string[];
  ativo?: boolean;
};

export const rbacService = {
  getCatalogo: async () => (await api.get<RbacCatalogo>('rbac/acessos/catalogo/')).data,
  getUsuarios: async () =>
    (await api.get<{ usuarios: RbacUsuario[] }>('rbac/acessos/usuarios/')).data.usuarios,
  criarAcesso: async (payload: RbacAcessoPayload) =>
    (await api.post<RbacAcesso>('rbac/acessos/', payload)).data,
  atualizarAcesso: async (id: number, payload: Partial<RbacAcessoPayload>) =>
    (await api.patch<RbacAcesso>(`rbac/acessos/${id}/`, payload)).data,
  removerAcesso: async (id: number) => {
    await api.delete(`rbac/acessos/${id}/`);
  },
};
