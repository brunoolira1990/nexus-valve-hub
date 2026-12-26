import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useAppContexto } from '@/hooks/useAppContexto';
import {
  rbacService,
  type RbacAcesso,
  type RbacCatalogo,
  type RbacUsuario,
} from '@/services/api/rbac';
import { AcessoNegado } from '@/pages/AcessoNegado';
import { KpiLista } from '@/components/list/resumoLista';

/**
 * Gestão de acessos RBAC (Onda 2, Módulo 2) — página dedicada com
 * breadcrumb (via shell), sem modal: formulário inline + lista de
 * vínculos por usuário. Só admin global gerencia.
 *
 * Regra de transição: usuário sem nenhum vínculo tem acesso legado
 * total; criar o primeiro vínculo passa a restringi-lo. Remover o
 * último vínculo devolve o acesso total — os avisos abaixo dizem isso.
 */
export const AcessosPage = () => {
  const { contexto, loading } = useAppContexto();
  const podeGerenciar = contexto.rbac?.pode_gerenciar_acessos ?? false;

  const [catalogo, setCatalogo] = useState<RbacCatalogo | null>(null);
  const [usuarios, setUsuarios] = useState<RbacUsuario[]>([]);
  const [erro, setErro] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [formularioAberto, setFormularioAberto] = useState(false);
  const [confirmandoRemocao, setConfirmandoRemocao] = useState<number | null>(null);

  const [editandoId, setEditandoId] = useState<number | null>(null);
  const [searchParams] = useSearchParams();
  const empresaFiltro = searchParams.get('empresa') || '';
  const usuarioFiltro = searchParams.get('usuario') || '';
  const [usuarioId, setUsuarioId] = useState(usuarioFiltro);
  const [empresaId, setEmpresaId] = useState(empresaFiltro);
  const [papel, setPapel] = useState('operador');
  const [modulos, setModulos] = useState<string[]>([]);

  const carregar = useCallback(async () => {
    try {
      const [cat, users] = await Promise.all([
        rbacService.getCatalogo(),
        rbacService.getUsuarios(),
      ]);
      setCatalogo(cat);
      setUsuarios(users);
      setErro('');
    } catch {
      setErro('Não foi possível carregar os acessos. Tente recarregar a página.');
    }
  }, []);

  useEffect(() => {
    if (podeGerenciar) void carregar();
  }, [podeGerenciar, carregar]);

  if (!loading && !podeGerenciar) {
    return <AcessoNegado moduloLabel="Administração de acessos" />;
  }

  const usuariosFiltrados = usuarios.filter(
    (u) =>
      (!usuarioFiltro || String(u.id) === usuarioFiltro) &&
      (!empresaFiltro || u.acessos.some((a) => String(a.empresa) === empresaFiltro)),
  );

  const limparFormulario = () => {
    setFormularioAberto(false);
    setEditandoId(null);
    setUsuarioId('');
    setEmpresaId('');
    setPapel('operador');
    setModulos([]);
  };

  const editar = (acesso: RbacAcesso) => {
    setFormularioAberto(true);
    window.setTimeout(() => document.getElementById('formulario-vinculo')?.scrollIntoView({ behavior: 'smooth' }), 50);
    setEditandoId(acesso.id);
    setUsuarioId(String(acesso.usuario));
    setEmpresaId(String(acesso.empresa));
    setPapel(acesso.papel);
    setModulos(acesso.modulos);
    setErro('');
  };

  const alternarModulo = (moduloId: string) => {
    setModulos((atuais) =>
      atuais.includes(moduloId)
        ? atuais.filter((m) => m !== moduloId)
        : [...atuais, moduloId],
    );
  };

  const salvar = async () => {
    if (!usuarioId || !empresaId) {
      setErro('Selecione o usuário e a empresa do vínculo.');
      return;
    }
    setSalvando(true);
    try {
      const payload = {
        usuario: Number(usuarioId),
        empresa: Number(empresaId),
        papel,
        modulos,
      };
      if (editandoId) {
        await rbacService.atualizarAcesso(editandoId, payload);
      } else {
        await rbacService.criarAcesso(payload);
      }
      limparFormulario();
      await carregar();
    } catch {
      setErro(
        'Não foi possível salvar. Confira se já existe vínculo desse usuário nessa empresa.',
      );
    } finally {
      setSalvando(false);
    }
  };

  const remover = async (acesso: RbacAcesso) => {
    try {
      await rbacService.removerAcesso(acesso.id);
      setConfirmandoRemocao(null);
      if (editandoId === acesso.id) limparFormulario();
      await carregar();
    } catch {
      setErro('Não foi possível remover o vínculo.');
    }
  };

  const rotuloModulo = (moduloId: string) =>
    catalogo?.modulos.find((m) => m.id === moduloId)?.label ?? moduloId;

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Acessos por empresa e módulo</h1>
      <p className="mt-1.5 max-w-[760px] text-[15.5px] text-muted-foreground">
        Cada vínculo libera uma empresa para o usuário, com um papel e os
        módulos permitidos. Usuário sem nenhum vínculo mantém o acesso total
        atual; ao criar o primeiro vínculo, ele passa a enxergar só o que
        estiver liberado aqui.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}

      <div className="mt-6 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
        <KpiLista rotulo="Usuários" valor={String(usuarios.length)} detalhe={`${usuarios.filter((u) => u.is_active).length} ativo(s)`} />
        <KpiLista rotulo="Com vínculo restrito" valor={String(usuarios.filter((u) => u.acessos.length > 0).length)} detalhe="enxergam só o liberado" />
        <KpiLista rotulo="Acesso total (legado)" valor={String(usuarios.filter((u) => u.acessos.length === 0).length)} detalhe="sem vínculo: veem tudo" alerta={usuarios.some((u) => u.acessos.length === 0 && !u.is_superuser)} />
      </div>

      <div className="mt-6">
        <button
          type="button"
          aria-expanded={formularioAberto}
          onClick={() => setFormularioAberto((aberto) => !aberto)}
          className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white"
        >
          {formularioAberto ? 'Fechar formulário' : 'Novo vínculo'}
        </button>
      </div>

      <section className="mt-8" aria-label="Usuários e vínculos">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">
          Usuários
        </h2>
        <div className="mt-3 grid gap-3">
          {usuariosFiltrados.map((usuario) => (
            <article key={usuario.id} className="nexus-card p-4">
              <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                <b className="text-[15px] text-nexus-ink">{usuario.nome}</b>
                <span className="text-[13px] text-muted-foreground">
                  {usuario.username}
                  {usuario.grupos.length > 0 ? ` · ${usuario.grupos.join(', ')}` : ''}
                  {usuario.is_superuser ? ' · administrador geral' : ''}
                  {!usuario.is_active ? ' · inativo' : ''}
                </span>
              </div>
              {usuario.acessos.length === 0 ? (
                <p className="mt-2 text-[13.5px] text-muted-foreground">
                  Sem vínculo — acesso total atual (legado).
                </p>
              ) : (
                <ul className="mt-3 grid gap-2">
                  {usuario.acessos.map((acesso) => (
                    <li
                      key={acesso.id}
                      className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-[10px] border border-border bg-card px-3 py-2.5"
                    >
                      <span className="text-[14px] font-semibold">{acesso.empresa_nome}</span>
                      <span className="text-[13px] text-muted-foreground">
                        {acesso.papel_label}
                        {acesso.modulos.length > 0
                          ? ` · ${acesso.modulos.map(rotuloModulo).join(', ')}`
                          : ' · módulos do perfil'}
                      </span>
                      <span className="ml-auto flex gap-2">
                        <button
                          type="button"
                          onClick={() => editar(acesso)}
                          className="rounded-md border border-border px-3 py-1 text-[13px] font-semibold"
                        >
                          Editar
                        </button>
                        {confirmandoRemocao === acesso.id ? (
                          <>
                            <button
                              type="button"
                              onClick={() => void remover(acesso)}
                              className="rounded-md bg-destructive px-3 py-1 text-[13px] font-semibold text-white"
                            >
                              Confirmar remoção
                            </button>
                            <button
                              type="button"
                              onClick={() => setConfirmandoRemocao(null)}
                              className="rounded-md border border-border px-3 py-1 text-[13px] font-semibold"
                            >
                              Voltar
                            </button>
                          </>
                        ) : (
                          <button
                            type="button"
                            onClick={() => setConfirmandoRemocao(acesso.id)}
                            className="rounded-md border border-border px-3 py-1 text-[13px] font-semibold"
                          >
                            Remover
                          </button>
                        )}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </article>
          ))}
        </div>
      </section>

      {formularioAberto ? (
        <section id="formulario-vinculo" className="nexus-card mt-6 p-5" aria-label="Formulário de vínculo">
          <h2 className="font-display text-base font-semibold text-nexus-petrol">
            {editandoId ? 'Editar vínculo' : 'Novo vínculo'}
          </h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            <label className="block text-[13px] font-semibold text-nexus-ink">
              Usuário
              <select
                aria-label="Usuário"
                className="mt-1 w-full rounded-[10px] border border-border bg-card px-3 py-2 text-[14px]"
                value={usuarioId}
                onChange={(event) => setUsuarioId(event.target.value)}
              >
                <option value="">Selecione…</option>
                {usuariosFiltrados.map((usuario) => (
                  <option key={usuario.id} value={usuario.id}>
                    {usuario.nome} ({usuario.username})
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-[13px] font-semibold text-nexus-ink">
              Empresa
              <select
                aria-label="Empresa"
                className="mt-1 w-full rounded-[10px] border border-border bg-card px-3 py-2 text-[14px]"
                value={empresaId}
                onChange={(event) => setEmpresaId(event.target.value)}
              >
                <option value="">Selecione…</option>
                {(catalogo?.empresas ?? []).map((empresa) => (
                  <option key={empresa.id} value={empresa.id}>
                    {empresa.nome}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-[13px] font-semibold text-nexus-ink">
              Papel
              <select
                aria-label="Papel"
                className="mt-1 w-full rounded-[10px] border border-border bg-card px-3 py-2 text-[14px]"
                value={papel}
                onChange={(event) => setPapel(event.target.value)}
              >
                {(catalogo?.papeis ?? []).map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <fieldset className="mt-5">
            <legend className="text-[13px] font-semibold text-nexus-ink">
              Módulos permitidos
            </legend>
            <p className="mt-1 text-[13px] text-muted-foreground">
              Nenhum marcado = módulos do grupo/perfil atual do usuário. Papel
              administrador da empresa libera todos os módulos nela.
            </p>
            <div className="mt-3 grid gap-2 sm:grid-cols-3 lg:grid-cols-4">
              {(catalogo?.modulos ?? []).map((modulo) => (
                <label
                  key={modulo.id}
                  className="flex items-center gap-2 rounded-[10px] border border-border bg-card px-3 py-2 text-[13.5px]"
                >
                  <input
                    type="checkbox"
                    checked={modulos.includes(modulo.id)}
                    onChange={() => alternarModulo(modulo.id)}
                  />
                  {modulo.label}
                </label>
              ))}
            </div>
          </fieldset>

          <div className="mt-5 flex gap-3">
            <button
              type="button"
              onClick={() => void salvar()}
              disabled={salvando}
              className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
            >
              {editandoId ? 'Salvar alterações' : 'Criar vínculo'}
            </button>
            {editandoId ? (
              <button
                type="button"
                onClick={limparFormulario}
                className="rounded-[10px] border border-border bg-card px-4 py-2 text-[14px] font-semibold"
              >
                Cancelar edição
              </button>
            ) : null}
          </div>
        </section>
      ) : null}
    </div>
  );
};

export default AcessosPage;
