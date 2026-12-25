import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Paperclip, Save, Send } from 'lucide-react';
import { emailsService, type CaixaEmail } from '@/services/api/emails';
import { mensagemErroApi } from '../estoque/shared';
import { botaoPrimario, botaoSecundario, inputClass, labelClass } from './emailsShared';

/** Novo e-mail / responder / encaminhar, enviando como a caixa escolhida
 * (com a assinatura dela). Rascunho salva no servidor (pasta Rascunhos). */
const ComporEmailPage = () => {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const modo = params.get('modo') || 'novo';
  const [caixas, setCaixas] = useState<CaixaEmail[]>([]);
  const [caixaId, setCaixaId] = useState<number>(Number(params.get('caixa')) || 0);
  const [para, setPara] = useState('');
  const [cc, setCc] = useState('');
  const [assunto, setAssunto] = useState('');
  const [corpo, setCorpo] = useState('');
  const [anexos, setAnexos] = useState<File[]>([]);
  const [emRespostaA, setEmRespostaA] = useState('');
  const [referencias, setReferencias] = useState('');
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');

  useEffect(() => {
    void (async () => {
      try {
        const lista = await emailsService.minhasCaixas();
        setCaixas(lista);
        const inicial = Number(params.get('caixa')) || lista.find((c) => c.padrao)?.id || lista[0]?.id || 0;
        setCaixaId(inicial);
        const uid = params.get('uid');
        if (uid && inicial && modo !== 'novo') {
          const original = await emailsService.mensagem(
            inicial, uid, params.get('pasta') || 'INBOX',
          );
          const citado = (original.texto || '')
            .split('\n')
            .map((linha) => `> ${linha}`)
            .join('\n');
          if (modo === 'responder') {
            const destino = original.responder_para[0] || original.remetente;
            setPara(destino.endereco);
            setAssunto(original.assunto.toLowerCase().startsWith('re:')
              ? original.assunto
              : `Re: ${original.assunto}`);
            setCorpo(`\n\nEm ${original.data || ''}, ${original.remetente.endereco} escreveu:\n${citado}`);
            setEmRespostaA(original.message_id);
            setReferencias(original.referencias || '');
          } else {
            setAssunto(original.assunto.toLowerCase().startsWith('fwd:')
              ? original.assunto
              : `Fwd: ${original.assunto}`);
            setCorpo(
              `\n\n---------- Mensagem encaminhada ----------\nDe: ${original.remetente.endereco}\nAssunto: ${original.assunto}\n\n${original.texto || ''}`,
            );
          }
        }
      } catch (e) {
        setErro(mensagemErroApi(e, 'Não foi possível preparar o e-mail.'));
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const caixaAtual = caixas.find((c) => c.id === caixaId);

  const enviar = async () => {
    if (!caixaId || !para.trim()) {
      setErro('Escolha a caixa de envio e informe o destinatário.');
      return;
    }
    setEnviando(true);
    setErro('');
    try {
      const resultado = await emailsService.enviar({
        caixa_id: caixaId,
        para,
        cc,
        assunto,
        corpo_texto: corpo,
        em_resposta_a: emRespostaA,
        referencias,
        anexos,
      });
      setAviso(
        resultado.salvo_enviados
          ? 'E-mail enviado e salvo em Enviados.'
          : 'E-mail enviado (não foi possível salvar em Enviados).',
      );
      window.setTimeout(() => navigate('/emails'), 900);
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível enviar o e-mail.'));
    } finally {
      setEnviando(false);
    }
  };

  const salvarRascunho = async () => {
    if (!caixaId) return;
    setEnviando(true);
    setErro('');
    try {
      await emailsService.salvarRascunho({
        caixa_id: caixaId, para, cc, assunto, corpo_texto: corpo, anexos,
      });
      setAviso('Rascunho salvo na pasta Rascunhos da caixa.');
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível salvar o rascunho.'));
    } finally {
      setEnviando(false);
    }
  };

  const titulo = modo === 'responder' ? 'Responder e-mail' : modo === 'encaminhar' ? 'Encaminhar e-mail' : 'Novo e-mail';

  return (
    <div className="w-full">
      <button type="button" className={botaoSecundario} onClick={() => navigate('/emails')}>
        <ArrowLeft className="h-4 w-4" aria-hidden /> Voltar
      </button>
      <h1 className="nexus-heading-xl mt-4">{titulo}</h1>
      <p className="mt-1.5 text-[15.5px] text-muted-foreground">
        Envie como qualquer uma das suas caixas — a assinatura dela entra automaticamente.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">{erro}</p>
      ) : null}
      {aviso ? (
        <p className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px]">{aviso}</p>
      ) : null}

      <section className="nexus-card mt-6 space-y-4 p-5" aria-label="Compor e-mail">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <label className={labelClass}>
            Enviar como
            <select
              className={inputClass}
              value={caixaId || ''}
              onChange={(e) => setCaixaId(Number(e.target.value))}
              aria-label="Caixa de envio"
            >
              {caixas.map((caixa) => (
                <option key={caixa.id} value={caixa.id}>
                  {caixa.nome_exibicao ? `${caixa.nome_exibicao} <${caixa.endereco}>` : caixa.endereco}
                  {` · ${caixa.empresa_nome}`}
                </option>
              ))}
            </select>
          </label>
          <label className={labelClass}>
            Para
            <input className={inputClass} value={para} onChange={(e) => setPara(e.target.value)} placeholder="cliente@empresa.com.br" />
          </label>
          <label className={labelClass}>
            Cc
            <input className={inputClass} value={cc} onChange={(e) => setCc(e.target.value)} placeholder="opcional, separe por vírgula" />
          </label>
          <label className={labelClass}>
            Assunto
            <input className={inputClass} value={assunto} onChange={(e) => setAssunto(e.target.value)} />
          </label>
        </div>

        <label className={labelClass}>
          Mensagem
          <textarea
            className={`${inputClass} min-h-[260px] leading-relaxed`}
            value={corpo}
            onChange={(e) => setCorpo(e.target.value)}
          />
        </label>

        {caixaAtual?.assinatura_texto ? (
          <div className="rounded-[12px] border border-dashed border-border p-4">
            <p className="text-[12px] font-bold uppercase tracking-wide text-muted-foreground">
              Assinatura de {caixaAtual.endereco}
            </p>
            <pre className="mt-2 whitespace-pre-wrap font-sans text-[13.5px] text-muted-foreground">
              {caixaAtual.assinatura_texto}
            </pre>
          </div>
        ) : null}

        <div className="flex flex-wrap items-center gap-3">
          <label className={`${botaoSecundario} cursor-pointer`}>
            <Paperclip className="h-4 w-4" aria-hidden /> Anexar arquivos
            <input
              type="file"
              multiple
              className="hidden"
              onChange={(e) => setAnexos(Array.from(e.target.files || []))}
            />
          </label>
          {anexos.map((arquivo) => (
            <span key={arquivo.name} className="rounded-full bg-muted px-3 py-1 text-[12.5px] font-semibold">
              {arquivo.name}
            </span>
          ))}
        </div>

        <div className="flex flex-wrap gap-2 pt-2">
          <button type="button" className={botaoPrimario} disabled={enviando} onClick={() => void enviar()}>
            <Send className="h-4 w-4" aria-hidden /> {enviando ? 'Enviando…' : 'Enviar'}
          </button>
          <button type="button" className={botaoSecundario} disabled={enviando} onClick={() => void salvarRascunho()}>
            <Save className="h-4 w-4" aria-hidden /> Salvar rascunho
          </button>
        </div>
      </section>
    </div>
  );
};

export default ComporEmailPage;
