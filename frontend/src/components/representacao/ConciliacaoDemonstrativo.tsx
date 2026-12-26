import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Scale } from 'lucide-react';
import api, { apiErrorMessage } from '@/services/api/config';
import { formatMoneyBRL } from '@/lib/numberFields';

type Linha = {
  referencia: string;
  situacao: 'CONFERE' | 'VALOR_DIFERENTE' | 'SO_NO_DEMONSTRATIVO' | 'FALTA_NO_DEMONSTRATIVO';
  comissao_demonstrativo: string | null;
  comissao_apurada: string | null;
  diferenca: string;
  pedido_id?: number | null;
};
type Resultado = {
  linhas: Linha[];
  resumo: {
    total_demonstrativo: string;
    total_apurado: string;
    diferenca_total: string;
    linhas_conferem: number;
    divergencias: number;
  };
};

const ROTULO: Record<Linha['situacao'], string> = {
  CONFERE: 'Confere',
  VALOR_DIFERENTE: 'Valor diferente',
  SO_NO_DEMONSTRATIVO: 'Só no demonstrativo dela',
  FALTA_NO_DEMONSTRATIVO: 'Falta no demonstrativo dela',
};

/** Conferir o demonstrativo da representada contra a nossa apuração. */
export function ConciliacaoDemonstrativo({ fechamentoId }: { fechamentoId: number }) {
  const [texto, setTexto] = useState('');
  const [resultado, setResultado] = useState<Resultado | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState('');

  const carregar = useCallback(() => {
    api
      .get<{ conciliacao: Resultado | null }>(
        `representacao/fechamentos/${fechamentoId}/conciliar-demonstrativo/`,
      )
      .then((r) => setResultado(r.data.conciliacao))
      .catch(() => undefined);
  }, [fechamentoId]);

  useEffect(carregar, [carregar]);

  const conferir = async () => {
    setSalvando(true);
    setErro('');
    try {
      const r = await api.post<{ conciliacao: Resultado }>(
        `representacao/fechamentos/${fechamentoId}/conciliar-demonstrativo/`,
        { conteudo_csv: texto },
      );
      setResultado(r.data.conciliacao);
    } catch (e) {
      setErro(apiErrorMessage(e, { fallback: 'Não foi possível conferir o demonstrativo.' }));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <section className="erp-card space-y-4 p-4 sm:p-5" aria-label="Conciliação do demonstrativo da representada">
      <div>
        <h2 className="inline-flex items-center gap-1.5 text-sm font-semibold">
          <Scale className="h-4 w-4 text-primary" /> Demonstrativo da representada × nossa apuração
        </h2>
        <p className="text-xs text-muted-foreground">
          Cole as linhas do demonstrativo dela, uma por linha: referência do pedido/documento; base; comissão.
          Ex.: <span className="font-mono">PED-123; 10.000,00; 500,00</span>. As divergências são apontadas, nada é alterado.
        </p>
      </div>

      <textarea
        className="erp-input w-full font-mono text-xs"
        rows={5}
        value={texto}
        onChange={(e) => setTexto(e.target.value)}
        placeholder={'PED-123; 10.000,00; 500,00\nPED-124; 4.000,00; 200,00'}
        aria-label="Linhas do demonstrativo da representada"
      />
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" className="erp-btn-primary" disabled={salvando || !texto.trim()} onClick={() => void conferir()}>
          {salvando ? 'Conferindo…' : 'Importar e conferir'}
        </button>
        <label className="erp-btn-outline cursor-pointer">
          Ler arquivo CSV
          <input
            type="file"
            accept=".csv,.txt,.tsv"
            className="hidden"
            onChange={(e) => {
              const arquivo = e.target.files?.[0];
              if (arquivo) void arquivo.text().then(setTexto);
            }}
          />
        </label>
      </div>
      {erro ? <p className="text-sm text-destructive" role="alert">{erro}</p> : null}

      {resultado ? (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <div><p className="text-[11px] text-muted-foreground">Total do demonstrativo dela</p><p className="font-semibold">{formatMoneyBRL(resultado.resumo.total_demonstrativo)}</p></div>
            <div><p className="text-[11px] text-muted-foreground">Total da nossa apuração</p><p className="font-semibold">{formatMoneyBRL(resultado.resumo.total_apurado)}</p></div>
            <div><p className="text-[11px] text-muted-foreground">Diferença</p><p className="font-semibold">{formatMoneyBRL(resultado.resumo.diferenca_total)}</p></div>
            <div><p className="text-[11px] text-muted-foreground">Divergências</p><p className="font-semibold">{resultado.resumo.divergencias} ({resultado.resumo.linhas_conferem} conferem)</p></div>
          </div>
          <ul className="divide-y divide-border">
            {resultado.linhas.map((l, i) => (
              <li key={`${l.referencia}-${i}`} className="flex flex-wrap items-baseline justify-between gap-2 py-2 text-sm">
                <span className="min-w-0">
                  {l.pedido_id ? (
                    <Link className="font-medium text-primary hover:underline" to={`/representacao/pedidos/${l.pedido_id}`}>
                      {l.referencia}
                    </Link>
                  ) : (
                    <span className="font-medium">{l.referencia}</span>
                  )}{' '}
                  <span className={l.situacao === 'CONFERE' ? 'text-muted-foreground' : 'font-medium text-destructive'}>
                    {ROTULO[l.situacao]}
                  </span>
                </span>
                <span className="text-xs tabular-nums text-muted-foreground">
                  ela: {l.comissao_demonstrativo ? formatMoneyBRL(l.comissao_demonstrativo) : '—'} · nós:{' '}
                  {l.comissao_apurada ? formatMoneyBRL(l.comissao_apurada) : '—'} · diferença{' '}
                  {formatMoneyBRL(l.diferenca)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <p className="text-xs text-muted-foreground">Nenhum demonstrativo conferido neste fechamento ainda.</p>
      )}
    </section>
  );
}
