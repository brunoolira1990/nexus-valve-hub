import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Archive,
  ArrowLeft,
  CornerUpLeft,
  CornerUpRight,
  Inbox,
  Mail,
  MailOpen,
  Paperclip,
  SquarePen,
  RefreshCw,
  Search,
  Settings2,
  Star,
  Trash2,
} from 'lucide-react';
import {
  emailsService,
  type CaixaEmail,
  type MensagemDetalhe,
  type MensagemResumo,
  type PastaEmail,
  type ResumoEmails,
} from '@/services/api/emails';
import { mensagemErroApi } from '../estoque/shared';
import { botaoPrimario, botaoSecundario, fmtDataHora, fmtTamanho, iniciais, rotuloEndereco } from './emailsShared';

/**
 * E-mails (Onda 2, tipo Outlook): caixa de entrada unificada ou por
 * conta, pastas, busca, leitura, responder/encaminhar, estrela, mover,
 * arquivar e excluir. Cada usuário só vê as próprias caixas; o seletor
 * de empresa do cabeçalho filtra as caixas pela empresa.
 */
const EmailsPage = () => {
  const navigate = useNavigate();
  const [caixas, setCaixas] = useState<CaixaEmail[]>([]);
  const [resumo, setResumo] = useState<ResumoEmails | null>(null);
  const [caixaSel, setCaixaSel] = useState<number | 'todas'>('todas');
  const [pasta, setPasta] = useState('INBOX');
  const [pastas, setPastas] = useState<PastaEmail[]>([
    { nome: 'INBOX', rotulo: 'Caixa de entrada', nao_lidas: null },
    { nome: 'INBOX.Sent', rotulo: 'Enviados', nao_lidas: null },
    { nome: 'INBOX.Drafts', rotulo: 'Rascunhos', nao_lidas: null },
    { nome: 'INBOX.Trash', rotulo: 'Lixeira', nao_lidas: null },
  ]);
  const [mensagens, setMensagens] = useState<MensagemResumo[]>([]);
  const [total, setTotal] = useState(0);
  const [errosCaixas, setErrosCaixas] = useState<{ endereco: string; erro: string }[]>([]);
  const [busca, setBusca] = useState('');
  const [buscaAplicada, setBuscaAplicada] = useState('');
  const [aberta, setAberta] = useState<MensagemDetalhe | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');

  const carregarCaixas = useCallback(async () => {
    const [lista, resumoDados] = await Promise.all([
      emailsService.minhasCaixas(),
      emailsService.resumo().catch(() => null),
    ]);
    setCaixas(lista);
    setResumo(resumoDados);
    return lista;
  }, []);

  const carregarMensagens = useCallback(
    async (caixa: number | 'todas', pastaAtual: string, termo: string) => {
      setCarregando(true);
      try {
        const resultado = await emailsService.mensagens({
          caixa,
          pasta: pastaAtual,
          busca: termo,
          limite: 50,
        });
        setMensagens(resultado.mensagens);
        setTotal(resultado.total);
        setErrosCaixas(resultado.erros || []);
        setErro('');
      } catch (e) {
        setErro(mensagemErroApi(e, 'Não foi possível carregar as mensagens.'));
      } finally {
        setCarregando(false);
      }
    },
    [],
  );

  useEffect(() => {
    void (async () => {
      try {
        const lista = await carregarCaixas();
        if (lista.length) {
          await carregarMensagens('todas', 'INBOX', '');
        } else {
          setCarregando(false);
        }
      } catch (e) {
        setErro(mensagemErroApi(e, 'Não foi possível carregar suas caixas.'));
        setCarregando(false);
      }
    })();
  }, [carregarCaixas, carregarMensagens]);

  useEffect(() => {
    if (caixaSel === 'todas') return;
    emailsService
      .pastas(caixaSel)
      .then(setPastas)
      .catch(() => undefined);
  }, [caixaSel]);

  const selecionarCaixa = (caixa: number | 'todas') => {
    setCaixaSel(caixa);
    setPasta('INBOX');
    setAberta(null);
    void carregarMensagens(caixa, 'INBOX', buscaAplicada);
  };

  const selecionarPasta = (nome: string) => {
    setPasta(nome);
    setAberta(null);
    void carregarMensagens(caixaSel, nome, buscaAplicada);
  };

  const abrirMensagem = async (mensagem: MensagemResumo) => {
    try {
      const detalhe = await emailsService.mensagem(mensagem.caixa_id, mensagem.uid, mensagem.pasta);
      setAberta(detalhe);
      setMensagens((atuais) =>
        atuais.map((m) =>
          m.caixa_id === mensagem.caixa_id && m.uid === mensagem.uid ? { ...m, lida: true } : m,
        ),
      );
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível abrir a mensagem.'));
    }
  };

  const acao = async (mensagem: MensagemResumo, nomeAcao: string) => {
    try {
      await emailsService.acaoMensagem(mensagem.caixa_id, mensagem.uid, nomeAcao, mensagem.pasta);
      if (nomeAcao === 'excluir' || nomeAcao === 'arquivar') {
        setMensagens((atuais) =>
          atuais.filter((m) => !(m.caixa_id === mensagem.caixa_id && m.uid === mensagem.uid)),
        );
        if (aberta?.uid === mensagem.uid && aberta?.caixa_id === mensagem.caixa_id) setAberta(null);
        setAviso(nomeAcao === 'excluir' ? 'Mensagem movida para a lixeira.' : 'Mensagem arquivada.');
      } else {
        setMensagens((atuais) =>
          atuais.map((m) => {
            if (m.caixa_id !== mensagem.caixa_id || m.uid !== mensagem.uid) return m;
            if (nomeAcao === 'marcar_lida') return { ...m, lida: true };
            if (nomeAcao === 'marcar_nao_lida') return { ...m, lida: false };
            if (nomeAcao === 'estrelar') return { ...m, estrela: true };
            if (nomeAcao === 'desestrelar') return { ...m, estrela: false };
            return m;
          }),
        );
      }
    } catch (e) {
      setErro(mensagemErroApi(e, 'Ação não concluída.'));
    }
  };

  const compor = (modo: 'novo' | 'responder' | 'encaminhar', mensagem?: MensagemDetalhe) => {
    const params = new URLSearchParams({ modo });
    if (mensagem) {
      params.set('caixa', String(mensagem.caixa_id));
      params.set('uid', mensagem.uid);
      params.set('pasta', mensagem.pasta);
    } else if (caixaSel !== 'todas') {
      params.set('caixa', String(caixaSel));
    }
    navigate(`/emails/compor?${params.toString()}`);
  };

  if (!carregando && caixas.length === 0) {
    return (
      <div className="w-full">
        <h1 className="nexus-heading-xl">E-mails</h1>
        <section className="nexus-card mt-6 p-8 text-center" aria-label="Sem caixas cadastradas">
          <Inbox className="mx-auto h-10 w-10 text-muted-foreground" aria-hidden />
          <h2 className="mt-3 text-[18px] font-bold">Nenhuma caixa cadastrada ainda</h2>
          <p className="mx-auto mt-2 max-w-[560px] text-[14.5px] text-muted-foreground">
            Cadastre suas caixas (Nexus, Vex ou de outra empresa) com a senha de cada uma e
            assinatura própria. Você pode ter quantas quiser — ninguém vê a caixa de outro usuário.
          </p>
          <Link to="/emails/caixas" className={`${botaoPrimario} mt-5`}>
            <Settings2 className="h-4 w-4" aria-hidden /> Cadastrar minha primeira caixa
          </Link>
        </section>
      </div>
    );
  }

  return (
    <div className="w-full">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="nexus-heading-xl">E-mails</h1>
          <p className="mt-1.5 max-w-[820px] text-[15.5px] text-muted-foreground">
            Caixa de entrada unificada das suas contas ou por conta, com pastas, busca e
            assinatura por caixa. A empresa segue o seletor do cabeçalho.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" className={botaoPrimario} onClick={() => compor('novo')}>
            <SquarePen className="h-4 w-4" aria-hidden /> Novo e-mail
          </button>
          <Link to="/emails/caixas" className={botaoSecundario}>
            <Settings2 className="h-4 w-4" aria-hidden /> Minhas caixas
          </Link>
          {resumo?.admin_servidor ? (
            <Link to="/emails/admin" className={botaoSecundario}>
              Admin do servidor
            </Link>
          ) : null}
        </div>
      </div>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}
      {aviso ? (
        <p className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px]">{aviso}</p>
      ) : null}
      {errosCaixas.map((item) => (
        <p key={item.endereco} className="mt-3 rounded-[12px] border border-border bg-card p-3.5 text-[13.5px] text-destructive">
          {item.endereco}: {item.erro}
        </p>
      ))}

      <div className="mt-6 grid grid-cols-1 gap-4 xl:grid-cols-[280px_minmax(0,1fr)]">
        <aside className="nexus-card h-fit p-4" aria-label="Contas e pastas">
          <h2 className="text-[13px] font-bold uppercase tracking-wide text-muted-foreground">Contas</h2>
          <div className="mt-2 space-y-1">
            <button
              type="button"
              onClick={() => selecionarCaixa('todas')}
              className={`flex w-full items-center gap-2 rounded-[10px] px-3 py-2 text-left text-[14px] font-semibold ${
                caixaSel === 'todas' ? 'bg-nexus-petrol text-white' : 'hover:bg-muted'
              }`}
            >
              <Inbox className="h-4 w-4" aria-hidden /> Todas as contas
            </button>
            {caixas.map((caixa) => (
              <button
                key={caixa.id}
                type="button"
                onClick={() => selecionarCaixa(caixa.id)}
                className={`flex w-full items-center gap-2 rounded-[10px] px-3 py-2 text-left text-[14px] ${
                  caixaSel === caixa.id ? 'bg-nexus-petrol font-semibold text-white' : 'hover:bg-muted'
                }`}
              >
                <span
                  className="h-2.5 w-2.5 shrink-0 rounded-full"
                  style={{ backgroundColor: caixa.cor }}
                  aria-hidden
                />
                <span className="min-w-0">
                  <span className="block truncate font-semibold">{caixa.endereco}</span>
                  <span className="block truncate text-[12px] opacity-75">{caixa.empresa_nome}</span>
                </span>
              </button>
            ))}
          </div>

          <h2 className="mt-5 text-[13px] font-bold uppercase tracking-wide text-muted-foreground">Pastas</h2>
          <div className="mt-2 space-y-1">
            {pastas.map((item) => (
              <button
                key={item.nome}
                type="button"
                onClick={() => selecionarPasta(item.nome)}
                className={`flex w-full items-center justify-between gap-2 rounded-[10px] px-3 py-2 text-left text-[14px] ${
                  pasta === item.nome ? 'bg-muted font-semibold' : 'hover:bg-muted'
                }`}
              >
                <span>{item.rotulo}</span>
                {item.nao_lidas ? (
                  <span className="rounded-full bg-nexus-orange px-2 py-0.5 text-[11.5px] font-bold text-white">
                    {item.nao_lidas}
                  </span>
                ) : null}
              </button>
            ))}
          </div>
        </aside>

        <section className="nexus-card min-w-0 p-4" aria-label="Mensagens">
          {aberta ? (
            <article>
              <button type="button" className={botaoSecundario} onClick={() => setAberta(null)}>
                <ArrowLeft className="h-4 w-4" aria-hidden /> Voltar à lista
              </button>
              <h2 className="mt-4 text-[20px] font-bold leading-snug">{aberta.assunto}</h2>
              <p className="mt-2 text-[13.5px] text-muted-foreground">
                De <strong>{rotuloEndereco(aberta.remetente)}</strong>
                {aberta.remetente.nome ? ` <${aberta.remetente.endereco}>` : ''} · para{' '}
                {aberta.destinatarios.map((d) => d.endereco).join(', ') || aberta.caixa_endereco} ·{' '}
                {fmtDataHora(aberta.data)} · via {aberta.caixa_endereco}
              </p>
              <div className="mt-4 flex flex-wrap gap-2">
                <button type="button" className={botaoPrimario} onClick={() => compor('responder', aberta)}>
                  <CornerUpLeft className="h-4 w-4" aria-hidden /> Responder
                </button>
                <button type="button" className={botaoSecundario} onClick={() => compor('encaminhar', aberta)}>
                  <CornerUpRight className="h-4 w-4" aria-hidden /> Encaminhar
                </button>
                <button type="button" className={botaoSecundario} onClick={() => void acao(aberta, 'arquivar')}>
                  <Archive className="h-4 w-4" aria-hidden /> Arquivar
                </button>
                <button type="button" className={botaoSecundario} onClick={() => void acao(aberta, 'excluir')}>
                  <Trash2 className="h-4 w-4" aria-hidden /> Excluir
                </button>
              </div>

              {aberta.anexos_lista.length ? (
                <div className="mt-4 flex flex-wrap gap-2">
                  {aberta.anexos_lista.map((anexo) => (
                    <button
                      key={anexo.indice}
                      type="button"
                      className={botaoSecundario}
                      onClick={() =>
                        void emailsService.baixarAnexo(
                          aberta.caixa_id, aberta.uid, aberta.pasta, anexo.indice, anexo.nome,
                        )
                      }
                    >
                      <Paperclip className="h-4 w-4" aria-hidden /> {anexo.nome} ({fmtTamanho(anexo.tamanho)})
                    </button>
                  ))}
                </div>
              ) : null}

              {aberta.html ? (
                <iframe
                  title="Conteúdo do e-mail"
                  sandbox=""
                  srcDoc={aberta.html}
                  className="mt-5 h-[560px] w-full rounded-[12px] border border-border bg-white"
                />
              ) : (
                <pre className="mt-5 whitespace-pre-wrap rounded-[12px] border border-border bg-card p-4 font-sans text-[14.5px] leading-relaxed">
                  {aberta.texto || '(sem conteúdo)'}
                </pre>
              )}
            </article>
          ) : (
            <>
              <form
                className="flex flex-wrap gap-2"
                onSubmit={(evento) => {
                  evento.preventDefault();
                  setBuscaAplicada(busca.trim());
                  void carregarMensagens(caixaSel, pasta, busca.trim());
                }}
              >
                <label className="relative min-w-[220px] flex-1">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
                  <input
                    value={busca}
                    onChange={(e) => setBusca(e.target.value)}
                    placeholder="Buscar por assunto, remetente ou texto…"
                    className="w-full rounded-[10px] border border-border bg-card py-2 pl-9 pr-3 text-[14px]"
                    aria-label="Buscar mensagens"
                  />
                </label>
                <button type="submit" className={botaoSecundario}>Buscar</button>
                <button
                  type="button"
                  className={botaoSecundario}
                  onClick={() => void carregarMensagens(caixaSel, pasta, buscaAplicada)}
                >
                  <RefreshCw className="h-4 w-4" aria-hidden /> Atualizar
                </button>
              </form>

              <p className="mt-3 text-[13px] text-muted-foreground">
                {carregando ? 'Carregando…' : `${total} mensagem(ns) nesta pasta`}
                {caixaSel === 'todas' ? ' · caixa de entrada unificada' : ''}
              </p>

              <ul className="mt-2 divide-y divide-border">
                {mensagens.map((mensagem) => (
                  <li key={`${mensagem.caixa_id}-${mensagem.pasta}-${mensagem.uid}`}>
                    <div
                      className={`flex items-start gap-3 rounded-[10px] px-2 py-3 hover:bg-muted/60 ${
                        mensagem.lida ? '' : 'bg-muted/30'
                      }`}
                    >
                      <span
                        className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-[13px] font-bold text-white"
                        style={{ backgroundColor: mensagem.caixa_cor || '#1F3552' }}
                        aria-hidden
                      >
                        {iniciais(mensagem.remetente.nome, mensagem.remetente.endereco)}
                      </span>
                      <button
                        type="button"
                        className="min-w-0 flex-1 text-left"
                        onClick={() => void abrirMensagem(mensagem)}
                      >
                        <span className="flex items-baseline justify-between gap-3">
                          <span className={`truncate text-[14.5px] ${mensagem.lida ? '' : 'font-bold'}`}>
                            {rotuloEndereco(mensagem.remetente)}
                          </span>
                          <span className="shrink-0 text-[12.5px] tabular-nums text-muted-foreground">
                            {fmtDataHora(mensagem.data)}
                          </span>
                        </span>
                        <span className={`block truncate text-[14px] ${mensagem.lida ? '' : 'font-semibold'}`}>
                          {mensagem.assunto}
                        </span>
                        <span className="block truncate text-[13px] text-muted-foreground">
                          {mensagem.trecho || mensagem.caixa_endereco}
                        </span>
                        {caixaSel === 'todas' ? (
                          <span className="mt-1 inline-block rounded-full bg-muted px-2 py-0.5 text-[11.5px] font-semibold">
                            {mensagem.caixa_endereco}
                          </span>
                        ) : null}
                      </button>
                      <span className="flex shrink-0 items-center gap-1">
                        {mensagem.anexos ? <Paperclip className="h-4 w-4 text-muted-foreground" aria-hidden /> : null}
                        <button
                          type="button"
                          aria-label={mensagem.estrela ? 'Remover estrela' : 'Estrelar'}
                          className="rounded-[8px] p-1.5 hover:bg-muted"
                          onClick={() => void acao(mensagem, mensagem.estrela ? 'desestrelar' : 'estrelar')}
                        >
                          <Star className={`h-4 w-4 ${mensagem.estrela ? 'fill-amber-400 text-amber-500' : 'text-muted-foreground'}`} aria-hidden />
                        </button>
                        <button
                          type="button"
                          aria-label={mensagem.lida ? 'Marcar como não lida' : 'Marcar como lida'}
                          className="rounded-[8px] p-1.5 hover:bg-muted"
                          onClick={() => void acao(mensagem, mensagem.lida ? 'marcar_nao_lida' : 'marcar_lida')}
                        >
                          {mensagem.lida ? (
                            <Mail className="h-4 w-4 text-muted-foreground" aria-hidden />
                          ) : (
                            <MailOpen className="h-4 w-4 text-muted-foreground" aria-hidden />
                          )}
                        </button>
                        <button
                          type="button"
                          aria-label="Arquivar"
                          className="rounded-[8px] p-1.5 hover:bg-muted"
                          onClick={() => void acao(mensagem, 'arquivar')}
                        >
                          <Archive className="h-4 w-4 text-muted-foreground" aria-hidden />
                        </button>
                        <button
                          type="button"
                          aria-label="Excluir"
                          className="rounded-[8px] p-1.5 hover:bg-muted"
                          onClick={() => void acao(mensagem, 'excluir')}
                        >
                          <Trash2 className="h-4 w-4 text-muted-foreground" aria-hidden />
                        </button>
                      </span>
                    </div>
                  </li>
                ))}
              </ul>
              {!carregando && mensagens.length === 0 ? (
                <p className="py-10 text-center text-[14.5px] text-muted-foreground">
                  Nenhuma mensagem aqui.
                </p>
              ) : null}
            </>
          )}
        </section>
      </div>
    </div>
  );
};

export default EmailsPage;
