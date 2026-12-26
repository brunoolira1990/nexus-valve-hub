import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { appContextoService, type MinhaConta } from '@/services/api/appContexto';
import { setAppContextoCache } from '@/hooks/useAppContexto';
import { getUsuarioNomeExibicao } from '@/lib/usuarioExibicao';
import { formatCnpjDisplay } from '@/lib/cnpj';

function tipoUsuarioLabel(usuario: MinhaConta['usuario']): string {
  if (usuario.is_superuser) return 'Administrador geral';
  if (usuario.is_staff) return 'Staff';
  return 'Usuário';
}

function statusLabel(ativo?: boolean): string {
  if (ativo === undefined) return '—';
  return ativo ? 'Ativo' : 'Inativo';
}

function DlRow({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <>
      <dt>{label}</dt>
      <dd className="break-words">{value ?? '—'}</dd>
    </>
  );
}

export default function MinhaConta() {
  const [data, setData] = useState<MinhaConta | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await appContextoService.getMinhaConta();
      setData(res);
      setAppContextoCache(res);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const { usuario, colaborador, empresa, avisos = [] } = data ?? {
    usuario: null,
    colaborador: null,
    empresa: null,
    avisos: [],
  };

  const nomeExibicao = getUsuarioNomeExibicao(usuario ?? undefined);

  return (
    <div>
      <Link to="/apps" className="nexus-back-btn">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Voltar para o início
      </Link>
      <PageHeader
        title="Minha conta"
        description="Também página — sem menu suspenso no canto."
      />

      {loading ? (
        <p className="text-sm text-muted-foreground">Carregando…</p>
      ) : (
        <div className="nexus-detail-grid">
          <div className="grid gap-3.5">
            {avisos.length > 0 ? (
              <div className="rounded-[12px] border border-warning/40 bg-warning-soft px-4 py-3 text-sm text-warning-soft-foreground">
                {avisos.map((msg) => (
                  <p key={msg}>{msg}</p>
                ))}
              </div>
            ) : null}

            <section className="nexus-card">
              <h2 className="card-title px-5 pt-4 font-display text-[15px] font-semibold text-nexus-petrol">Dados pessoais</h2>
              <dl className="nexus-kv-grid">
                <DlRow label="Nome" value={nomeExibicao} />
                <DlRow label="E-mail" value={usuario?.email} />
                <DlRow label="Telefone" value={colaborador?.telefone || '—'} />
                <DlRow label="Cargo" value={colaborador?.cargo || '—'} />
                <DlRow label="Departamento" value={colaborador?.departamento || '—'} />
              </dl>
            </section>

            <section className="nexus-card">
              <h2 className="px-5 pt-4 font-display text-[15px] font-semibold text-nexus-petrol">Dados de acesso</h2>
              <dl className="nexus-kv-grid">
                <DlRow label="Login" value={usuario?.username} />
                <DlRow label="Perfil" value={usuario?.perfil_label} />
                <DlRow label="Status do usuário" value={statusLabel(usuario?.is_active)} />
                <DlRow label="Tipo de usuário" value={usuario ? tipoUsuarioLabel(usuario) : '—'} />
              </dl>
            </section>

            {colaborador ? (
              <section className="nexus-card">
                <h2 className="px-5 pt-4 font-display text-[15px] font-semibold text-nexus-petrol">Colaborador vinculado</h2>
                <dl className="nexus-kv-grid">
                  <DlRow label="Nome do colaborador" value={colaborador.nome} />
                  <DlRow label="Código" value={colaborador.codigo || '—'} />
                  <DlRow
                    label="Funções internas"
                    value={colaborador.funcoes_internas.length ? colaborador.funcoes_internas.join(', ') : '—'}
                  />
                  <DlRow label="Status do colaborador" value={statusLabel(colaborador.ativo)} />
                </dl>
              </section>
            ) : null}

            {empresa ? (
              <section className="nexus-card">
                <h2 className="px-5 pt-4 font-display text-[15px] font-semibold text-nexus-petrol">Empresa atual</h2>
                <p className="px-5 pt-1 text-xs text-muted-foreground">
                  Identificação visual. Troca de empresa não disponível nesta versão.
                </p>
                <dl className="nexus-kv-grid">
                  <DlRow label="Nome" value={empresa.nome_exibicao} />
                  <DlRow label="Razão social" value={empresa.razao_social} />
                  <DlRow label="CNPJ" value={formatCnpjDisplay(empresa.cnpj)} />
                  <DlRow label="Ambiente" value={data?.ambiente_label} />
                </dl>
              </section>
            ) : null}
          </div>

          <div className="nexus-side-card">
            <h3>Ações</h3>
            <Link to="/minha-conta/editar" className="erp-btn-secondary mb-[9px] w-full justify-center">
              Editar meus dados
            </Link>
            <Link to="/minha-conta/alterar-senha" className="erp-btn-outline mb-[9px] w-full justify-center">
              Trocar senha
            </Link>
            <Link to="/minha-conta/sair" className="erp-btn-outline w-full justify-center !text-destructive">
              Sair do sistema
            </Link>
            <p className="mt-2 text-[12.5px] leading-[1.55] text-muted-foreground">
              Cada ação abre uma página própria — nada de janela por cima da tela.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
