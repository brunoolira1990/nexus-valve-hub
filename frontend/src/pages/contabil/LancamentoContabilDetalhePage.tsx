import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { AlertTriangle, BookOpen, CheckCircle2, RefreshCw } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { contabilOnda2Service } from '@/services/api/contabilOnda2';
import type { LancamentoContabil } from '@/types/contabilOnda2';
import {
  fmtData,
  fmtMoeda,
  inputClass,
  labelClass,
  mensagemErroApi,
} from '../estoque/shared';
import { StatusLancamentoBadge } from './ContabilPainelPage';

/**
 * Detalhe do lançamento contábil (Módulo 11) — partidas, postagem do
 * rascunho e estorno do postado com motivo, sem janela sobreposta.
 */
const LancamentoContabilDetalhePage = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const lancamentoId = id ? Number(id) : NaN;
  const [lancamento, setLancamento] = useState<LancamentoContabil | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [motivoEstorno, setMotivoEstorno] = useState('');
  const [acaoEmCurso, setAcaoEmCurso] = useState<'postar' | 'estornar' | null>(
    null,
  );

  const carregar = useCallback(async () => {
    if (!Number.isFinite(lancamentoId)) {
      setErro('Lançamento inválido.');
      setCarregando(false);
      return;
    }
    setCarregando(true);
    try {
      setLancamento(await contabilOnda2Service.getLancamento(lancamentoId));
      setErro('');
    } catch {
      setErro('Não foi possível carregar o lançamento. Tente recarregar a página.');
    } finally {
      setCarregando(false);
    }
  }, [lancamentoId]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const { totalDebito, totalCredito } = useMemo(() => {
    let debito = 0;
    let credito = 0;
    for (const partida of lancamento?.partidas ?? []) {
      if (partida.tipo === 'D') debito += Number(partida.valor) || 0;
      else credito += Number(partida.valor) || 0;
    }
    return { totalDebito: debito, totalCredito: credito };
  }, [lancamento]);

  const postar = async () => {
    if (!lancamento) return;
    setAcaoEmCurso('postar');
    setAviso('');
    setErro('');
    try {
      const atualizado = await contabilOnda2Service.postarLancamento(lancamento.id);
      setLancamento(atualizado);
      setAviso(
        `Lançamento ${atualizado.numero} postado. Já entra no balancete, na DRE e no balanço.`,
      );
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível postar o lançamento.'));
    } finally {
      setAcaoEmCurso(null);
    }
  };

  const estornar = async () => {
    if (!lancamento || !motivoEstorno.trim()) return;
    setAcaoEmCurso('estornar');
    setAviso('');
    setErro('');
    try {
      const atualizado = await contabilOnda2Service.estornarLancamento(
        lancamento.id,
        motivoEstorno.trim(),
      );
      setLancamento(atualizado);
      setMotivoEstorno('');
      setAviso(
        `Lançamento ${atualizado.numero} estornado e fora dos relatórios.`,
      );
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível estornar o lançamento.'));
    } finally {
      setAcaoEmCurso(null);
    }
  };

  if (carregando && !lancamento) {
    return (
      <div className="w-full">
        <h1 className="nexus-heading-xl">Lançamento Contábil</h1>
        <p className="mt-4 text-[14px] text-muted-foreground">
          Carregando lançamento…
        </p>
      </div>
    );
  }

  if (!lancamento) {
    return (
      <div className="w-full">
        <h1 className="nexus-heading-xl">Lançamento Contábil</h1>
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro || 'Lançamento não encontrado.'}
        </p>
        <button
          type="button"
          className="mt-4 rounded-[10px] border border-border bg-card px-4 py-2 text-[14px] font-semibold"
          onClick={() => navigate('/contabil/lancamentos')}
        >
          Voltar para a lista
        </button>
      </div>
    );
  }

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">
        Lançamento {lancamento.numero}
      </h1>
      <p className="mt-1.5 max-w-[880px] text-[15.5px] text-muted-foreground">
        {lancamento.historico}
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}
      {aviso ? (
        <p className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-success">
          {aviso}
        </p>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Dados do lançamento">
        <div className="grid gap-4 text-[14px] sm:grid-cols-3 xl:grid-cols-6">
          <div>
            <div className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Status
            </div>
            <div className="mt-1">
              <StatusLancamentoBadge
                status={lancamento.status}
                label={lancamento.status_label}
              />
            </div>
          </div>
          <div>
            <div className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Data
            </div>
            <div className="mt-1 font-semibold tabular-nums">
              {fmtData(lancamento.data)}
            </div>
          </div>
          <div>
            <div className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Origem
            </div>
            <div className="mt-1 font-semibold">{lancamento.origem_label}</div>
          </div>
          <div>
            <div className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Referência
            </div>
            <div className="mt-1 font-semibold">
              {lancamento.referencia || '—'}
            </div>
          </div>
          <div>
            <div className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Valor total
            </div>
            <div className="mt-1 font-semibold tabular-nums">
              {fmtMoeda(lancamento.valor_total)}
            </div>
          </div>
          <div>
            <div className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Criado em
            </div>
            <div className="mt-1 font-semibold tabular-nums">
              {fmtData(lancamento.criado_em)}
            </div>
          </div>
        </div>

        <h2 className="font-display mt-6 flex items-center gap-2 text-base font-semibold text-nexus-petrol">
          <BookOpen className="h-4 w-4" /> Partidas
        </h2>
        <div className="mt-3 overflow-x-auto">
          <DataTable className="min-w-[760px]">
            <thead>
              <tr>
                <th>Conta</th>
                <th>Débito</th>
                <th>Crédito</th>
              </tr>
            </thead>
            <tbody>
              {lancamento.partidas.map((partida) => (
                <tr key={partida.id}>
                  <td>
                    <span className="font-mono font-semibold">
                      {partida.conta_codigo}
                    </span>{' '}
                    — {partida.conta_nome}
                  </td>
                  <td className="tabular-nums">
                    {partida.tipo === 'D' ? fmtMoeda(partida.valor) : '—'}
                  </td>
                  <td className="tabular-nums">
                    {partida.tipo === 'C' ? fmtMoeda(partida.valor) : '—'}
                  </td>
                </tr>
              ))}
              <tr>
                <td className="font-bold">Totais</td>
                <td className="font-bold tabular-nums">{fmtMoeda(totalDebito)}</td>
                <td className="font-bold tabular-nums">{fmtMoeda(totalCredito)}</td>
              </tr>
            </tbody>
          </DataTable>
        </div>

        {lancamento.status === 'RASCUNHO' ? (
          <div className="mt-5 rounded-[12px] border border-border bg-warning-soft p-4">
            <p className="flex items-center gap-2 text-[14px] font-medium">
              <AlertTriangle className="h-4 w-4 text-warning" />
              Rascunho ainda não entra nos relatórios. Confira as partidas e
              poste para valer na contabilidade.
            </p>
            <button
              type="button"
              disabled={acaoEmCurso !== null}
              className="mt-3 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
              onClick={() => void postar()}
            >
              {acaoEmCurso === 'postar' ? 'Postando…' : 'Postar lançamento'}
            </button>
          </div>
        ) : null}

        {lancamento.status === 'POSTADO' ? (
          <div className="mt-5 rounded-[12px] border border-border p-4">
            <p className="flex items-center gap-2 text-[14px] font-medium">
              <CheckCircle2 className="h-4 w-4 text-success" />
              Lançamento postado, valendo no balancete, na DRE e no balanço.
            </p>
            <div className="mt-3 grid items-end gap-3 sm:grid-cols-[1fr_auto]">
              <label className={labelClass}>
                Motivo do estorno
                <input
                  aria-label="Motivo do estorno"
                  className={inputClass}
                  placeholder="Ex.: valor lançado em duplicidade"
                  value={motivoEstorno}
                  onChange={(e) => setMotivoEstorno(e.target.value)}
                />
              </label>
              <button
                type="button"
                disabled={acaoEmCurso !== null || !motivoEstorno.trim()}
                className="rounded-[10px] border border-border bg-card px-4 py-2 text-[14px] font-semibold text-destructive disabled:opacity-60"
                onClick={() => void estornar()}
              >
                <span className="inline-flex items-center gap-2">
                  <RefreshCw className="h-4 w-4" aria-hidden />
                  {acaoEmCurso === 'estornar' ? 'Estornando…' : 'Estornar lançamento'}
                </span>
              </button>
            </div>
            <p className="mt-2 text-[12.5px] text-muted-foreground">
              O estorno tira o lançamento dos relatórios e fica registrado com
              o motivo informado.
            </p>
          </div>
        ) : null}

        {lancamento.status === 'ESTORNADO' ? (
          <p className="mt-5 flex items-center gap-2 rounded-[12px] border border-border bg-muted p-4 text-[14px] font-medium">
            <RefreshCw className="h-4 w-4" />
            Lançamento estornado: não entra no balancete, na DRE nem no balanço.
          </p>
        ) : null}

        <button
          type="button"
          className="mt-5 rounded-[10px] border border-border bg-card px-4 py-2 text-[14px] font-semibold"
          onClick={() => navigate('/contabil/lancamentos')}
        >
          Voltar para a lista
        </button>
      </section>
    </div>
  );
};

export default LancamentoContabilDetalhePage;
