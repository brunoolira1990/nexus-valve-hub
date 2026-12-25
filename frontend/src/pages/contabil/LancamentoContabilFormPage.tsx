import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Trash2 } from 'lucide-react';
import { contabilOnda2Service } from '@/services/api/contabilOnda2';
import type { ContaPlano, TipoPartida } from '@/types/contabilOnda2';
import {
  fmtMoeda,
  inputClass,
  labelClass,
  mensagemErroApi,
} from '../estoque/shared';
import { ContaSelect, contasLancaveis } from './ContabilPainelPage';

interface PartidaForm {
  conta: string;
  tipo: TipoPartida;
  valor: string;
}

function hojeIso(): string {
  const agora = new Date();
  const mes = String(agora.getMonth() + 1).padStart(2, '0');
  const dia = String(agora.getDate()).padStart(2, '0');
  return `${agora.getFullYear()}-${mes}-${dia}`;
}

/** Aceita "1.500,00", "1500,00" e "1500.00". */
export function parseValorPartida(texto: string): number {
  const limpo = texto.trim().replace(/\s/g, '');
  if (!limpo) return 0;
  const normalizado = limpo.includes(',')
    ? limpo.replace(/\./g, '').replace(',', '.')
    : limpo;
  const numero = Number(normalizado);
  return Number.isNaN(numero) ? 0 : numero;
}

/**
 * Novo lançamento contábil manual (Módulo 11) — partidas dinâmicas com
 * total de débito x crédito ao vivo; só salva balanceado e entra como
 * rascunho (a postagem é no detalhe).
 */
const LancamentoContabilFormPage = () => {
  const navigate = useNavigate();
  const [contas, setContas] = useState<ContaPlano[]>([]);
  const [data, setData] = useState(hojeIso());
  const [historico, setHistorico] = useState('');
  const [partidas, setPartidas] = useState<PartidaForm[]>([
    { conta: '', tipo: 'D', valor: '' },
    { conta: '', tipo: 'C', valor: '' },
  ]);
  const [erro, setErro] = useState('');
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    contabilOnda2Service
      .listContas()
      .then(setContas)
      .catch(() =>
        setErro('Não foi possível carregar o plano de contas para as partidas.'),
      );
  }, []);

  const opcoesConta = useMemo(() => contasLancaveis(contas), [contas]);

  const { totalDebito, totalCredito, diferenca, balanceado } = useMemo(() => {
    let debito = 0;
    let credito = 0;
    for (const partida of partidas) {
      const valor = parseValorPartida(partida.valor);
      if (partida.tipo === 'D') debito += valor;
      else credito += valor;
    }
    const diff = debito - credito;
    return {
      totalDebito: debito,
      totalCredito: credito,
      diferenca: diff,
      balanceado: debito > 0 && Math.abs(diff) < 0.005,
    };
  }, [partidas]);

  const partidasValidas =
    partidas.length >= 2 &&
    partidas.every(
      (partida) => partida.conta !== '' && parseValorPartida(partida.valor) > 0,
    );

  const podeSalvar =
    !salvando &&
    balanceado &&
    partidasValidas &&
    historico.trim() !== '' &&
    data !== '';

  const atualizarPartida = (index: number, mudanca: Partial<PartidaForm>) => {
    setPartidas((atuais) =>
      atuais.map((partida, i) =>
        i === index ? { ...partida, ...mudanca } : partida,
      ),
    );
  };

  const adicionarPartida = () => {
    setPartidas((atuais) => [...atuais, { conta: '', tipo: 'D', valor: '' }]);
  };

  const removerPartida = (index: number) => {
    setPartidas((atuais) =>
      atuais.length <= 2 ? atuais : atuais.filter((_, i) => i !== index),
    );
  };

  const salvar = async () => {
    if (!podeSalvar) return;
    setSalvando(true);
    setErro('');
    try {
      const lancamento = await contabilOnda2Service.createLancamento({
        data,
        historico: historico.trim(),
        partidas: partidas.map((partida) => ({
          conta: Number(partida.conta),
          tipo: partida.tipo,
          valor: parseValorPartida(partida.valor).toFixed(2),
        })),
      });
      navigate(`/contabil/lancamentos/${lancamento.id}`);
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível salvar o lançamento.'));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Novo Lançamento Contábil</h1>
      <p className="mt-1.5 max-w-[880px] text-[15.5px] text-muted-foreground">
        Informe o histórico e as partidas de débito e crédito. O lançamento só
        salva balanceado (débito igual a crédito) e entra como rascunho para
        conferência antes da postagem.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Dados do lançamento">
        <div className="grid gap-4 sm:grid-cols-3">
          <label className={labelClass}>
            Data
            <input
              aria-label="Data do lançamento"
              type="date"
              className={inputClass}
              value={data}
              onChange={(e) => setData(e.target.value)}
            />
          </label>
          <label className={`${labelClass} sm:col-span-2`}>
            Histórico
            <input
              aria-label="Histórico do lançamento"
              className={inputClass}
              placeholder="Ex.: Pagamento de aluguel do galpão"
              value={historico}
              onChange={(e) => setHistorico(e.target.value)}
            />
          </label>
        </div>

        {contas.length === 0 ? (
          <p className="mt-4 text-[13.5px] text-warning">
            Nenhuma conta no plano de contas. Semeie o plano referencial no
            painel contábil ou cadastre contas no Plano de Contas.
          </p>
        ) : null}

        <h2 className="font-display mt-6 text-base font-semibold text-nexus-petrol">
          Partidas
        </h2>
        <div className="mt-3 space-y-3">
          {partidas.map((partida, index) => (
            <div
              key={index}
              className="grid items-end gap-3 sm:grid-cols-[1fr_170px_180px_auto]"
            >
              <ContaSelect
                label={`Conta da partida ${index + 1}`}
                contas={opcoesConta}
                value={partida.conta}
                onChange={(conta) => atualizarPartida(index, { conta })}
              />
              <label className={labelClass}>
                Débito / Crédito
                <select
                  aria-label={`Tipo da partida ${index + 1}`}
                  className={inputClass}
                  value={partida.tipo}
                  onChange={(e) =>
                    atualizarPartida(index, {
                      tipo: e.target.value as TipoPartida,
                    })
                  }
                >
                  <option value="D">Débito</option>
                  <option value="C">Crédito</option>
                </select>
              </label>
              <label className={labelClass}>
                Valor
                <input
                  aria-label={`Valor da partida ${index + 1}`}
                  className={`${inputClass} tabular-nums`}
                  inputMode="decimal"
                  placeholder="0,00"
                  value={partida.valor}
                  onChange={(e) =>
                    atualizarPartida(index, { valor: e.target.value })
                  }
                />
              </label>
              <button
                type="button"
                aria-label={`Remover partida ${index + 1}`}
                title="Remover partida"
                disabled={partidas.length <= 2}
                className="rounded-[10px] border border-border bg-card px-3 py-2 text-destructive disabled:opacity-40"
                onClick={() => removerPartida(index)}
              >
                <Trash2 className="h-4 w-4" aria-hidden />
              </button>
            </div>
          ))}
        </div>

        <button
          type="button"
          className="mt-4 rounded-[10px] border border-border bg-card px-4 py-2 text-[14px] font-semibold"
          onClick={adicionarPartida}
        >
          Adicionar partida
        </button>

        <div
          className={`mt-5 rounded-[12px] border border-border p-4 ${
            balanceado ? 'bg-success-soft' : 'bg-warning-soft'
          }`}
          aria-label="Totais do lançamento"
        >
          <div className="flex flex-wrap gap-x-8 gap-y-1 text-[14px] tabular-nums">
            <span>
              Total débito: <strong>{fmtMoeda(totalDebito)}</strong>
            </span>
            <span>
              Total crédito: <strong>{fmtMoeda(totalCredito)}</strong>
            </span>
            <span>
              Diferença:{' '}
              <strong className={balanceado ? 'text-success' : 'text-destructive'}>
                {fmtMoeda(Math.abs(diferenca))}
              </strong>
            </span>
          </div>
          <p className="mt-2 flex items-center gap-2 text-[13.5px] font-medium">
            {balanceado ? (
              <>
                <CheckCircle2 className="h-4 w-4 text-success" />
                Lançamento balanceado: débito igual a crédito.
              </>
            ) : (
              <>
                <AlertTriangle className="h-4 w-4 text-warning" />
                {totalDebito === 0 && totalCredito === 0
                  ? 'Informe os valores das partidas para balancear o lançamento.'
                  : diferenca > 0
                    ? `Falta crédito de ${fmtMoeda(diferenca)} para balancear.`
                    : `Falta débito de ${fmtMoeda(Math.abs(diferenca))} para balancear.`}
              </>
            )}
          </p>
        </div>

        <div className="mt-5 flex flex-wrap gap-2">
          <button
            type="button"
            disabled={!podeSalvar}
            className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
            onClick={() => void salvar()}
          >
            {salvando ? 'Salvando…' : 'Salvar lançamento'}
          </button>
          <button
            type="button"
            className="rounded-[10px] border border-border bg-card px-4 py-2 text-[14px] font-semibold"
            onClick={() => navigate('/contabil/lancamentos')}
          >
            Voltar para a lista
          </button>
        </div>
        {!balanceado ? (
          <p className="mt-2 text-[12.5px] text-muted-foreground">
            O botão de salvar libera quando débito e crédito estiverem iguais,
            com conta e valor em todas as partidas.
          </p>
        ) : null}
      </section>
    </div>
  );
};

export default LancamentoContabilFormPage;
