import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Plus, Trash2, Wifi, XCircle } from 'lucide-react';
import { emailsService, type CaixaEmail } from '@/services/api/emails';
import { empresasService } from '@/services/api/empresas';
import type { Empresa } from '@/types';
import { mensagemErroApi } from '../estoque/shared';
import { getEmpresaAtivaAtual } from '@/lib/empresaAtiva';
import { botaoPrimario, botaoSecundario, inputClass, labelClass } from './emailsShared';

type FormCaixa = {
  id: number | null;
  empresa: number;
  endereco: string;
  nome_exibicao: string;
  senha: string;
  imap_host: string;
  imap_porta: number;
  smtp_host: string;
  smtp_porta: number;
  assinatura_texto: string;
  cor: string;
  padrao: boolean;
  ativa: boolean;
};

const FORM_VAZIO: FormCaixa = {
  id: null,
  empresa: 0,
  endereco: '',
  nome_exibicao: '',
  senha: '',
  imap_host: 'mail.nexusvalvulas.com.br',
  imap_porta: 993,
  smtp_host: 'mail.nexusvalvulas.com.br',
  smtp_porta: 587,
  assinatura_texto: '',
  cor: '#1F3552',
  padrao: false,
  ativa: true,
};

/** Minhas caixas: cada usuário cadastra quantas quiser (Nexus, Vex,
 * outra empresa), com assinatura por caixa. Senha só entra — fica
 * criptografada no servidor e nunca volta para a tela. */
const MinhasCaixasPage = () => {
  const [caixas, setCaixas] = useState<CaixaEmail[]>([]);
  const [empresas, setEmpresas] = useState<Empresa[]>([]);
  const [form, setForm] = useState<FormCaixa>(FORM_VAZIO);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');

  const carregar = useCallback(async () => {
    const [lista, listaEmpresas] = await Promise.all([
      emailsService.minhasCaixas(),
      empresasService.getAll().catch(() => [] as Empresa[]),
    ]);
    setCaixas(lista);
    setEmpresas(listaEmpresas);
    const ativa = Number(getEmpresaAtivaAtual());
    const padrao =
      listaEmpresas.find((e) => e.id === ativa)?.id || listaEmpresas[0]?.id || 0;
    setForm((atual) => ({
      ...atual,
      empresa: atual.empresa || padrao,
    }));
  }, []);

  useEffect(() => {
    void carregar().catch((e) => setErro(mensagemErroApi(e, 'Não foi possível carregar as caixas.')));
  }, [carregar]);

  const editar = (caixa: CaixaEmail) => {
    setForm({
      id: caixa.id,
      empresa: caixa.empresa,
      endereco: caixa.endereco,
      nome_exibicao: caixa.nome_exibicao,
      senha: '',
      imap_host: caixa.imap_host,
      imap_porta: caixa.imap_porta,
      smtp_host: caixa.smtp_host,
      smtp_porta: caixa.smtp_porta,
      assinatura_texto: caixa.assinatura_texto,
      cor: caixa.cor,
      padrao: caixa.padrao,
      ativa: caixa.ativa,
    });
    setAviso('');
    setErro('');
  };

  const salvar = async () => {
    if (!form.empresa || !form.endereco.includes('@')) {
      setErro('Escolha a empresa e informe o endereço da caixa.');
      return;
    }
    if (!form.id && !form.senha) {
      setErro('Informe a senha da caixa (a mesma do webmail/Outlook).');
      return;
    }
    setSalvando(true);
    setErro('');
    try {
      const payload = {
        empresa: form.empresa,
        endereco: form.endereco.trim().toLowerCase(),
        nome_exibicao: form.nome_exibicao,
        imap_host: form.imap_host,
        imap_porta: Number(form.imap_porta),
        smtp_host: form.smtp_host,
        smtp_porta: Number(form.smtp_porta),
        assinatura_texto: form.assinatura_texto,
        cor: form.cor,
        padrao: form.padrao,
        ativa: form.ativa,
        ...(form.senha ? { senha: form.senha } : {}),
      };
      if (form.id) {
        await emailsService.atualizarCaixa(form.id, payload);
        setAviso('Caixa atualizada.');
      } else {
        await emailsService.criarCaixa(payload);
        setAviso('Caixa cadastrada. Use “Testar” para conferir se recebe e envia.');
      }
      setForm({ ...FORM_VAZIO, empresa: form.empresa });
      await carregar();
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível salvar a caixa.'));
    } finally {
      setSalvando(false);
    }
  };

  const testar = async (caixa: CaixaEmail) => {
    setAviso(`Testando ${caixa.endereco}…`);
    try {
      const resultado = await emailsService.testarCaixa(caixa.id);
      setAviso(`${caixa.endereco}: ${resultado.mensagem}`);
      await carregar();
    } catch (e) {
      setErro(mensagemErroApi(e, 'Teste de conexão falhou.'));
    }
  };

  const apagar = async (caixa: CaixaEmail) => {
    if (!window.confirm(`Remover a caixa ${caixa.endereco} do seu ERP? As mensagens continuam no servidor.`)) return;
    try {
      await emailsService.apagarCaixa(caixa.id);
      setAviso('Caixa removida do seu ERP (mensagens intactas no servidor).');
      await carregar();
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível remover a caixa.'));
    }
  };

  return (
    <div className="w-full">
      <Link to="/emails" className={botaoSecundario}>
        <ArrowLeft className="h-4 w-4" aria-hidden /> Voltar aos e-mails
      </Link>
      <h1 className="nexus-heading-xl mt-4">Minhas caixas de e-mail</h1>
      <p className="mt-1.5 max-w-[860px] text-[15.5px] text-muted-foreground">
        Cadastre quantas caixas quiser — Nexus, Vex ou de outra empresa — cada uma com
        assinatura própria. A senha fica guardada com segurança e ninguém vê a caixa de outro usuário.
        Para caixa da Vex, troque os servidores para <strong>mail.vexsteel.com.br</strong>.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">{erro}</p>
      ) : null}
      {aviso ? (
        <p className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px]">{aviso}</p>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Caixas cadastradas">
        {caixas.length === 0 ? (
          <p className="text-[14.5px] text-muted-foreground">Nenhuma caixa cadastrada ainda. Use o formulário abaixo.</p>
        ) : (
          <ul className="divide-y divide-border">
            {caixas.map((caixa) => (
              <li key={caixa.id} className="flex flex-wrap items-center gap-3 py-3">
                <span className="h-3 w-3 rounded-full" style={{ backgroundColor: caixa.cor }} aria-hidden />
                <button type="button" className="min-w-0 flex-1 text-left" onClick={() => editar(caixa)}>
                  <span className="block truncate text-[15px] font-semibold">
                    {caixa.endereco}
                    {caixa.padrao ? <span className="ml-2 rounded-full bg-muted px-2 py-0.5 text-[11.5px] font-bold">padrão</span> : null}
                    {!caixa.ativa ? <span className="ml-2 rounded-full bg-muted px-2 py-0.5 text-[11.5px] font-bold">inativa</span> : null}
                  </span>
                  <span className="block truncate text-[13px] text-muted-foreground">
                    {caixa.empresa_nome} · {caixa.tem_senha ? 'senha cadastrada' : 'sem senha'}
                    {caixa.assinatura_texto ? ' · com assinatura' : ' · sem assinatura'}
                  </span>
                </button>
                {caixa.ultimo_teste_ok === true ? (
                  <span className="inline-flex items-center gap-1 text-[12.5px] font-semibold text-success">
                    <CheckCircle2 className="h-4 w-4" aria-hidden /> conexão ok
                  </span>
                ) : caixa.ultimo_teste_ok === false ? (
                  <span className="inline-flex items-center gap-1 text-[12.5px] font-semibold text-destructive">
                    <XCircle className="h-4 w-4" aria-hidden /> teste falhou
                  </span>
                ) : null}
                <button type="button" className={botaoSecundario} onClick={() => void testar(caixa)}>
                  <Wifi className="h-4 w-4" aria-hidden /> Testar
                </button>
                <button type="button" className={botaoSecundario} onClick={() => void apagar(caixa)} aria-label={`Remover ${caixa.endereco}`}>
                  <Trash2 className="h-4 w-4" aria-hidden />
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="nexus-card mt-6 space-y-4 p-5" aria-label={form.id ? 'Editar caixa' : 'Nova caixa'}>
        <h2 className="text-[17px] font-bold">{form.id ? 'Editar caixa' : 'Nova caixa'}</h2>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <label className={labelClass}>
            Empresa
            <select
              className={inputClass}
              value={form.empresa || ''}
              onChange={(e) => setForm({ ...form, empresa: Number(e.target.value) })}
              aria-label="Empresa da caixa"
            >
              {empresas.map((empresa) => (
                <option key={empresa.id} value={empresa.id}>
                  {empresa.nome_fantasia || empresa.razao_social}
                </option>
              ))}
            </select>
          </label>
          <label className={labelClass}>
            Endereço da caixa
            <input
              className={inputClass}
              value={form.endereco}
              onChange={(e) => setForm({ ...form, endereco: e.target.value })}
              placeholder="nome@nexusvalvulas.com.br"
            />
          </label>
          <label className={labelClass}>
            Nome de exibição
            <input
              className={inputClass}
              value={form.nome_exibicao}
              onChange={(e) => setForm({ ...form, nome_exibicao: e.target.value })}
              placeholder="Bruno Prado de Lira"
            />
          </label>
          <label className={labelClass}>
            Senha da caixa {form.id ? '(deixe vazio para manter)' : ''}
            <input
              type="password"
              className={inputClass}
              value={form.senha}
              onChange={(e) => setForm({ ...form, senha: e.target.value })}
              autoComplete="new-password"
            />
          </label>
          <label className={labelClass}>
            Servidor de recebimento (IMAP)
            <input className={inputClass} value={form.imap_host} onChange={(e) => setForm({ ...form, imap_host: e.target.value })} />
          </label>
          <label className={labelClass}>
            Porta de recebimento
            <input type="number" className={inputClass} value={form.imap_porta} onChange={(e) => setForm({ ...form, imap_porta: Number(e.target.value) })} />
          </label>
          <label className={labelClass}>
            Servidor de envio (SMTP)
            <input className={inputClass} value={form.smtp_host} onChange={(e) => setForm({ ...form, smtp_host: e.target.value })} />
          </label>
          <label className={labelClass}>
            Porta de envio
            <input type="number" className={inputClass} value={form.smtp_porta} onChange={(e) => setForm({ ...form, smtp_porta: Number(e.target.value) })} />
          </label>
        </div>

        <label className={labelClass}>
          Assinatura desta caixa
          <textarea
            className={`${inputClass} min-h-[110px]`}
            value={form.assinatura_texto}
            onChange={(e) => setForm({ ...form, assinatura_texto: e.target.value })}
            placeholder={'Bruno Prado de Lira\nNexus Válvulas · (11) 4240-8832'}
          />
        </label>

        <div className="flex flex-wrap items-center gap-5">
          <label className="inline-flex items-center gap-2 text-[14px] font-semibold">
            Cor da conta
            <input type="color" value={form.cor} onChange={(e) => setForm({ ...form, cor: e.target.value })} aria-label="Cor da conta" />
          </label>
          <label className="inline-flex items-center gap-2 text-[14px] font-semibold">
            <input type="checkbox" checked={form.padrao} onChange={(e) => setForm({ ...form, padrao: e.target.checked })} />
            Caixa padrão para enviar
          </label>
          <label className="inline-flex items-center gap-2 text-[14px] font-semibold">
            <input type="checkbox" checked={form.ativa} onChange={(e) => setForm({ ...form, ativa: e.target.checked })} />
            Ativa na caixa unificada
          </label>
        </div>

        <div className="flex flex-wrap gap-2">
          <button type="button" className={botaoPrimario} disabled={salvando} onClick={() => void salvar()}>
            <Plus className="h-4 w-4" aria-hidden /> {salvando ? 'Salvando…' : form.id ? 'Salvar alterações' : 'Cadastrar caixa'}
          </button>
          {form.id ? (
            <button type="button" className={botaoSecundario} onClick={() => setForm({ ...FORM_VAZIO, empresa: form.empresa })}>
              Cancelar edição
            </button>
          ) : null}
        </div>
      </section>
    </div>
  );
};

export default MinhasCaixasPage;
