import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Sparkles, Search } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { NexusButton } from '@/components/nexus';
import { EmptyState, ErrorState, LoadingState } from '@/components/pattern/PageStates';
import {
  consultaNaturalService,
  type ConsultaNaturalResposta,
  type ConsultaNaturalValor,
} from '@/services/api/consultaNatural';
import { apiErrorMessage } from '@/services/api/config';

function formatarValor(valor: string | number, formato: ConsultaNaturalValor['formato']) {
  const numero = Number(valor);
  if (Number.isNaN(numero)) return String(valor);
  if (formato === 'moeda') {
    return numero.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
  }
  return numero.toLocaleString('pt-BR', {
    maximumFractionDigits: formato === 'quantidade' ? 3 : 0,
  });
}

function CartaoResposta({ resposta }: { resposta: ConsultaNaturalResposta }) {
  return (
    <article className="nexus-card p-5">
      <p className="text-sm text-muted-foreground">{resposta.pergunta}</p>
      {resposta.valor_principal ? (
        <p className="mt-2 font-display text-3xl font-semibold text-nexus-petrol">
          {formatarValor(resposta.valor_principal.valor, resposta.valor_principal.formato)}
        </p>
      ) : null}
      <p className="mt-2 text-[15px] leading-relaxed">{resposta.resposta}</p>

      {resposta.detalhes && resposta.detalhes.length > 0 ? (
        <dl className="mt-4 space-y-1.5 border-t pt-3 text-sm">
          {resposta.detalhes.map((detalhe) => (
            <div key={detalhe.rotulo} className="flex items-baseline justify-between gap-4">
              <dt className="text-muted-foreground">{detalhe.rotulo}</dt>
              <dd className="font-medium">
                {formatarValor(detalhe.valor, detalhe.formato)}
              </dd>
            </div>
          ))}
        </dl>
      ) : null}

      {resposta.itens && resposta.itens.length > 0 ? (
        <ul className="mt-4 divide-y border-t text-sm">
          {resposta.itens.map((item) => (
            <li key={`${item.titulo}-${item.subtitulo}`} className="flex items-baseline justify-between gap-4 py-2">
              <span className="min-w-0">
                <span className="block truncate font-medium">{item.titulo}</span>
                <span className="block text-muted-foreground">{item.subtitulo}</span>
              </span>
              <span className="shrink-0 font-medium">
                {formatarValor(item.valor, item.formato)}
              </span>
            </li>
          ))}
        </ul>
      ) : null}

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t pt-3">
        <p className="text-xs text-muted-foreground">
          Escopo: {resposta.escopo.descricao}
          {resposta.periodo ? ` · Período: ${resposta.periodo.rotulo}` : ''}
        </p>
        {resposta.link ? (
          <Link
            to={resposta.link.url}
            className="inline-flex items-center gap-1.5 text-sm font-medium text-nexus-petrol hover:underline"
          >
            {resposta.link.rotulo}
            <ArrowRight className="h-4 w-4" aria-hidden />
          </Link>
        ) : null}
      </div>
    </article>
  );
}

/**
 * Perguntar ao ERP: consulta em linguagem natural sem LLM/custo —
 * interpretador determinístico no backend (docs/ia-erp-onda2.md).
 * As sugestões vêm da API, já filtradas pelos módulos do usuário.
 */
export default function ConsultaNaturalPage() {
  const [pergunta, setPergunta] = useState('');
  const [sugestoes, setSugestoes] = useState<ConsultaNaturalResposta['sugestoes']>([]);
  const [historico, setHistorico] = useState<ConsultaNaturalResposta[]>([]);
  const [carregandoSugestoes, setCarregandoSugestoes] = useState(true);
  const [perguntando, setPerguntando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    let ativo = true;
    void consultaNaturalService
      .sugestoes()
      .then((resposta) => {
        if (ativo) setSugestoes(resposta.sugestoes ?? []);
      })
      .catch((err) => {
        if (ativo) {
          setErro(
            apiErrorMessage(err, {
              fallback: 'Não foi possível carregar as perguntas sugeridas.',
            }),
          );
        }
      })
      .finally(() => {
        if (ativo) setCarregandoSugestoes(false);
      });
    return () => {
      ativo = false;
    };
  }, []);

  const perguntar = useCallback(async (texto: string) => {
    const termo = texto.trim();
    if (!termo || perguntando) return;
    setPerguntando(true);
    setErro(null);
    try {
      const resposta = await consultaNaturalService.perguntar(termo);
      setSugestoes(resposta.sugestoes ?? []);
      setHistorico((atual) => [resposta, ...atual]);
      setPergunta('');
    } catch (err) {
      setErro(
        apiErrorMessage(err, {
          fallback: 'Não foi possível responder agora. Tente novamente.',
        }),
      );
    } finally {
      setPerguntando(false);
    }
  }, [perguntando]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void perguntar(pergunta);
  };

  return (
    <div>
      <Link to="/apps" className="nexus-back-btn">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Voltar para o início
      </Link>
      <PageHeader
        title="Perguntar ao ERP"
        description="Pergunte em português sobre faturamento, propostas, pedidos, contas, estoque e comissões — a resposta vem dos dados da empresa ativa, com link para a tela."
      />

      <form onSubmit={submit} role="search" className="mb-3.5 flex gap-2.5">
        <label className="relative min-w-0 flex-1">
          <span className="sr-only">Sua pergunta</span>
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden
          />
          <input
            type="search"
            value={pergunta}
            onChange={(event) => setPergunta(event.target.value)}
            placeholder="Ex.: qual foi o faturamento deste mês?"
            aria-label="Sua pergunta"
            maxLength={300}
            className="erp-input h-11 w-full pl-10"
            autoFocus
          />
        </label>
        <NexusButton type="submit" variant="primary" className="h-11" disabled={perguntando}>
          {perguntando ? 'Consultando…' : 'Perguntar'}
        </NexusButton>
      </form>

      {sugestoes.length > 0 ? (
        <div className="mb-[var(--section-gap)] flex flex-wrap gap-2" aria-label="Perguntas sugeridas">
          {sugestoes.map((sugestao) => (
            <button
              key={sugestao.intencao}
              type="button"
              onClick={() => void perguntar(sugestao.pergunta)}
              disabled={perguntando}
              className="inline-flex items-center gap-1.5 rounded-full border bg-white px-3 py-1.5 text-sm text-nexus-petrol transition hover:border-nexus-petrol disabled:opacity-50"
            >
              <Sparkles className="h-4 w-4" aria-hidden />
              {sugestao.pergunta}
            </button>
          ))}
        </div>
      ) : null}

      {erro ? (
        <div className="nexus-card mb-[var(--section-gap)]">
          <ErrorState title="Não deu para consultar" message={erro} />
        </div>
      ) : null}

      {carregandoSugestoes && historico.length === 0 ? (
        <LoadingState message="Carregando perguntas sugeridas…" />
      ) : historico.length === 0 && !erro ? (
        <div className="nexus-card">
          <EmptyState
            title="O que você quer saber?"
            message="Escolha uma pergunta sugerida ou escreva a sua. Se eu ainda não souber responder, digo o que já sei."
          />
        </div>
      ) : (
        <div className="space-y-3.5">
          {historico.map((resposta, indice) => (
            <CartaoResposta
              key={`${resposta.pergunta}-${historico.length - indice}`}
              resposta={resposta}
            />
          ))}
        </div>
      )}
    </div>
  );
}
