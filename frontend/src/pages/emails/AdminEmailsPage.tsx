import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, KeyRound, Plus, Server, Trash2 } from 'lucide-react';
import {
  emailsService,
  type CaixaServidor,
  type Redirecionamento,
} from '@/services/api/emails';
import { mensagemErroApi } from '../estoque/shared';
import { botaoPrimario, botaoSecundario, fmtTamanho, inputClass, labelClass } from './emailsShared';

/** Caixas de e-mail da empresa: criar caixa, trocar senha, apagar e
 * redirecionamentos — via helper no servidor (sem painel avulso).
 * Só admin global enxerga (backend também barra). */
const AdminEmailsPage = () => {
  const [status, setStatus] = useState<{ configurado: boolean; online: boolean; dominios?: string[]; erro?: string } | null>(null);
  const [caixas, setCaixas] = useState<CaixaServidor[]>([]);
  const [redirecionamentos, setRedirecionamentos] = useState<Redirecionamento[]>([]);
  const [novoEndereco, setNovoEndereco] = useState('');
  const [novaSenha, setNovaSenha] = useState('');
  const [senhaEndereco, setSenhaEndereco] = useState('');
  const [senhaNova, setSenhaNova] = useState('');
  const [origem, setOrigem] = useState('');
  const [destinos, setDestinos] = useState('');
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');

  const carregar = useCallback(async () => {
    const statusDados = await emailsService.adminStatus();
    setStatus(statusDados);
    if (statusDados.configurado && statusDados.online) {
      const [dadosCaixas, dadosRedir] = await Promise.all([
        emailsService.adminCaixas(),
        emailsService.adminRedirecionamentos(),
      ]);
      setCaixas(dadosCaixas.caixas);
      setRedirecionamentos(dadosRedir.redirecionamentos);
    }
  }, []);

  useEffect(() => {
    void carregar().catch((e) => setErro(mensagemErroApi(e, 'Não foi possível carregar o admin de e-mails.')));
  }, [carregar]);

  const executar = async (acao: () => Promise<unknown>, mensagem: string) => {
    setErro('');
    try {
      await acao();
      setAviso(mensagem);
      await carregar();
    } catch (e) {
      setErro(mensagemErroApi(e, 'Ação não concluída no servidor de e-mail.'));
    }
  };

  return (
    <div className="w-full">
      <Link to="/emails" className={botaoSecundario}>
        <ArrowLeft className="h-4 w-4" aria-hidden /> Voltar aos e-mails
      </Link>
      <h1 className="nexus-heading-xl mt-4">Caixas de e-mail da empresa</h1>
      <p className="mt-1.5 max-w-[860px] text-[15.5px] text-muted-foreground">
        Criar caixas, trocar senhas, apagar e gerenciar redirecionamentos dos domínios
        Nexus e Vex — direto do ERP, sem painel avulso.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">{erro}</p>
      ) : null}
      {aviso ? (
        <p className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px]">{aviso}</p>
      ) : null}

      {status && !status.configurado ? (
        <section className="nexus-card mt-6 p-6" aria-label="Helper não configurado">
          <Server className="h-8 w-8 text-muted-foreground" aria-hidden />
          <h2 className="mt-3 text-[17px] font-bold">Helper do servidor ainda não configurado</h2>
          <p className="mt-2 max-w-[760px] text-[14.5px] text-muted-foreground">
            A administração de caixas do servidor usa um helper pequeno rodando no servidor
            de e-mail (código em <code>deploy/email-helper/</code>). Ele ainda não foi
            instalado/configurado neste ambiente — por isso criar/apagar caixas do servidor
            está indisponível aqui. Ler, enviar e assinaturas funcionam normalmente em
            Minhas caixas. A instalação em produção depende de autorização.
          </p>
        </section>
      ) : null}

      {status?.configurado && !status.online ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          Helper configurado, mas fora do ar{status.erro ? `: ${status.erro}` : ''}.
        </p>
      ) : null}

      {status?.online ? (
        <>
          <section className="nexus-card mt-6 p-5" aria-label="Caixas do servidor">
            <h2 className="text-[17px] font-bold">
              Caixas do servidor ({caixas.length})
              {status.dominios?.length ? (
                <span className="ml-2 text-[13px] font-semibold text-muted-foreground">
                  {status.dominios.join(' · ')}
                </span>
              ) : null}
            </h2>
            <ul className="mt-3 divide-y divide-border">
              {caixas.map((caixa) => (
                <li key={caixa.endereco} className="flex flex-wrap items-center gap-3 py-2.5">
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[14.5px] font-semibold">{caixa.endereco}</span>
                    <span className="block text-[12.5px] text-muted-foreground">
                      uso {fmtTamanho(caixa.uso_bytes)}
                    </span>
                  </span>
                  <button
                    type="button"
                    className={botaoSecundario}
                    onClick={() => setSenhaEndereco(caixa.endereco)}
                  >
                    <KeyRound className="h-4 w-4" aria-hidden /> Trocar senha
                  </button>
                  <button
                    type="button"
                    className={botaoSecundario}
                    aria-label={`Apagar ${caixa.endereco}`}
                    onClick={() => {
                      const apagarMensagens = window.confirm(
                        `Apagar a caixa ${caixa.endereco} E todas as mensagens dela? Cancelar mantém as mensagens no servidor.`,
                      );
                      void executar(
                        () => emailsService.adminApagarCaixa(caixa.endereco, apagarMensagens),
                        `Caixa ${caixa.endereco} apagada do servidor.`,
                      );
                    }}
                  >
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
          </section>

          <div className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-2">
            <section className="nexus-card space-y-4 p-5" aria-label="Criar caixa no servidor">
              <h2 className="text-[17px] font-bold">Criar caixa no servidor</h2>
              <label className={labelClass}>
                Endereço
                <input className={inputClass} value={novoEndereco} onChange={(e) => setNovoEndereco(e.target.value)} placeholder="nome@nexusvalvulas.com.br" />
              </label>
              <label className={labelClass}>
                Senha inicial
                <input type="password" className={inputClass} value={novaSenha} onChange={(e) => setNovaSenha(e.target.value)} autoComplete="new-password" />
              </label>
              <button
                type="button"
                className={botaoPrimario}
                onClick={() => void executar(
                  async () => {
                    await emailsService.adminCriarCaixa(novoEndereco.trim().toLowerCase(), novaSenha);
                    setNovoEndereco('');
                    setNovaSenha('');
                  },
                  'Caixa criada no servidor. Cadastre-a em Minhas caixas para usar no ERP.',
                )}
              >
                <Plus className="h-4 w-4" aria-hidden /> Criar caixa
              </button>
            </section>

            <section className="nexus-card space-y-4 p-5" aria-label="Trocar senha de caixa">
              <h2 className="text-[17px] font-bold">Trocar senha</h2>
              <label className={labelClass}>
                Caixa
                <input className={inputClass} value={senhaEndereco} onChange={(e) => setSenhaEndereco(e.target.value)} placeholder="nome@nexusvalvulas.com.br" />
              </label>
              <label className={labelClass}>
                Nova senha
                <input type="password" className={inputClass} value={senhaNova} onChange={(e) => setSenhaNova(e.target.value)} autoComplete="new-password" />
              </label>
              <button
                type="button"
                className={botaoPrimario}
                onClick={() => void executar(
                  async () => {
                    await emailsService.adminTrocarSenha(senhaEndereco.trim().toLowerCase(), senhaNova);
                    setSenhaNova('');
                  },
                  'Senha trocada no servidor. Atualize a senha em Minhas caixas de quem usa.',
                )}
              >
                <KeyRound className="h-4 w-4" aria-hidden /> Trocar senha
              </button>
            </section>
          </div>

          <section className="nexus-card mt-6 p-5" aria-label="Redirecionamentos">
            <h2 className="text-[17px] font-bold">Redirecionamentos</h2>
            <ul className="mt-3 divide-y divide-border">
              {redirecionamentos.map((item) => (
                <li key={item.origem} className="flex flex-wrap items-center gap-3 py-2.5">
                  <span className="min-w-0 flex-1 text-[14px]">
                    <strong>{item.origem}</strong>
                    <span className="text-muted-foreground"> → {item.destinos.join(', ')}</span>
                  </span>
                  <button
                    type="button"
                    className={botaoSecundario}
                    aria-label={`Apagar redirecionamento ${item.origem}`}
                    onClick={() => void executar(
                      () => emailsService.adminApagarRedirecionamento(item.origem),
                      'Redirecionamento apagado.',
                    )}
                  >
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
            <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
              <label className={labelClass}>
                Origem
                <input className={inputClass} value={origem} onChange={(e) => setOrigem(e.target.value)} placeholder="vendas@nexusvalvulas.com.br" />
              </label>
              <label className={labelClass}>
                Destinos (separe por vírgula)
                <input className={inputClass} value={destinos} onChange={(e) => setDestinos(e.target.value)} placeholder="comercial01@nexusvalvulas.com.br" />
              </label>
            </div>
            <button
              type="button"
              className={`${botaoPrimario} mt-4`}
              onClick={() => void executar(
                async () => {
                  await emailsService.adminSalvarRedirecionamento(origem.trim().toLowerCase(), destinos);
                  setOrigem('');
                  setDestinos('');
                },
                'Redirecionamento salvo.',
              )}
            >
              <Plus className="h-4 w-4" aria-hidden /> Salvar redirecionamento
            </button>
          </section>
        </>
      ) : null}
    </div>
  );
};

export default AdminEmailsPage;
