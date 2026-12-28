import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRightLeft, Layers } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { contabilOnda2Service } from '@/services/api/contabilOnda2';
import {
  EVENTOS_MAPEAMENTO,
  type ContaPlano,
  type EventoMapeamentoContabil,
  type MapeamentoContabil,
} from '@/types/contabilOnda2';
import { inputClass, labelClass, mensagemErroApi } from '../estoque/shared';
import { ContaSelect, contasLancaveis } from './ContabilPainelPage';

/**
 * Mapeamentos contábeis (Módulo 11) — qual conta debita e qual credita em
 * cada evento (venda, compra, recebimento, pagamento, imposto apurado).
 * É o que alimenta a geração automática de lançamentos no painel.
 */
const MapeamentosContabeisPage = () => {
  const navigate = useNavigate();
  const [mapeamentos, setMapeamentos] = useState<MapeamentoContabil[]>([]);
  const [contas, setContas] = useState<ContaPlano[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [salvando, setSalvando] = useState(false);

  const [evento, setEvento] = useState<EventoMapeamentoContabil>('VENDA_NFE');
  const [contaDebito, setContaDebito] = useState('');
  const [contaCredito, setContaCredito] = useState('');

  const carregar = useCallback(async () => {
    setCarregando(true);
    try {
      const [listaMapeamentos, listaContas] = await Promise.all([
        contabilOnda2Service.listMapeamentos(),
        contabilOnda2Service.listContas(),
      ]);
      setMapeamentos(listaMapeamentos);
      setContas(listaContas);
      setErro('');
    } catch {
      setErro('Não foi possível carregar as contas de cada operação. Tente recarregar a página.');
    } finally {
      setCarregando(false);
    }
  }, []);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const opcoesConta = useMemo(() => contasLancaveis(contas), [contas]);
  const mesmaConta =
    contaDebito !== '' && contaCredito !== '' && contaDebito === contaCredito;
  const podeSalvar =
    !salvando && contaDebito !== '' && contaCredito !== '' && !mesmaConta;

  const eventosSemMapeamento = EVENTOS_MAPEAMENTO.filter(
    (opcao) =>
      !mapeamentos.some(
        (mapeamento) => mapeamento.evento === opcao.value && mapeamento.ativo,
      ),
  );

  const criar = async () => {
    if (!podeSalvar) return;
    setSalvando(true);
    setAviso('');
    setErro('');
    try {
      const criado = await contabilOnda2Service.createMapeamento({
        evento,
        conta_debito: Number(contaDebito),
        conta_credito: Number(contaCredito),
      });
      setAviso(
        `Conta da operação ${criado.evento_label} salva: débito ${criado.conta_debito_codigo} — ${criado.conta_debito_nome}, crédito ${criado.conta_credito_codigo} — ${criado.conta_credito_nome}.`,
      );
      setContaDebito('');
      setContaCredito('');
      await carregar();
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível salvar a conta da operação.'));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Contas de cada operação</h1>
      <p className="mt-1.5 max-w-[880px] text-[15.5px] text-muted-foreground">
        Para cada evento da operação, qual conta é debitada e qual é creditada.
        Sem conta definida para a operação, a geração automática de lançamentos ignora o evento —
        por isso o painel cobra os operações sem conta definida.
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

      {eventosSemMapeamento.length > 0 && !carregando ? (
        <p className="mt-4 rounded-[12px] border border-border bg-warning-soft p-3.5 text-[14px] font-medium">
          Eventos ainda sem conta definida:{' '}
          {eventosSemMapeamento.map((opcao) => opcao.label).join(', ')}.
        </p>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Nova conta de cada operação">
        <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
          <ArrowRightLeft className="h-4 w-4" /> Nova conta de cada operação
        </h2>
        {contas.length === 0 && !carregando ? (
          <p className="mt-3 text-[13.5px] text-warning">
            Nenhuma conta no plano de contas. Semeie o plano referencial no{' '}
            <button
              type="button"
              className="font-semibold text-nexus-petrol underline"
              onClick={() => navigate('/contabil/painel')}
            >
              painel contábil
            </button>{' '}
            antes de definir as contas.
          </p>
        ) : null}
        <div className="mt-4 grid gap-4 sm:grid-cols-3">
          <label className={labelClass}>
            Evento
            <select
              aria-label="Evento da operação"
              className={inputClass}
              value={evento}
              onChange={(e) =>
                setEvento(e.target.value as EventoMapeamentoContabil)
              }
            >
              {EVENTOS_MAPEAMENTO.map((opcao) => (
                <option key={opcao.value} value={opcao.value}>
                  {opcao.label}
                </option>
              ))}
            </select>
          </label>
          <ContaSelect
            label="Conta de débito"
            contas={opcoesConta}
            value={contaDebito}
            onChange={setContaDebito}
          />
          <ContaSelect
            label="Conta de crédito"
            contas={opcoesConta}
            value={contaCredito}
            onChange={setContaCredito}
          />
        </div>
        {mesmaConta ? (
          <p className="mt-2 text-[13px] font-medium text-destructive">
            Débito e crédito não podem ser a mesma conta.
          </p>
        ) : null}
        <button
          type="button"
          disabled={!podeSalvar}
          className="mt-4 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
          onClick={() => void criar()}
        >
          {salvando ? 'Salvando…' : 'Salvar conta da operação'}
        </button>
      </section>

      <section className="nexus-card mt-6 p-5" aria-label="Contas de cada operação cadastradas">
        <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
          <Layers className="h-4 w-4" /> Contas de cada operação cadastradas
        </h2>
        {carregando && mapeamentos.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            Carregando contas de cada operação…
          </p>
        ) : mapeamentos.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            Nenhuma conta de operação cadastrada. Crie a primeira acima para a geração
            automática de lançamentos funcionar.
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <DataTable className="min-w-[900px]">
              <thead>
                <tr>
                  <th>Evento</th>
                  <th>Conta de débito</th>
                  <th>Conta de crédito</th>
                  <th>Situação</th>
                </tr>
              </thead>
              <tbody>
                {mapeamentos.map((mapeamento) => (
                  <tr key={mapeamento.id}>
                    <td className="font-semibold">{mapeamento.evento_label}</td>
                    <td>
                      <span className="font-mono font-semibold">
                        {mapeamento.conta_debito_codigo}
                      </span>{' '}
                      — {mapeamento.conta_debito_nome}
                    </td>
                    <td>
                      <span className="font-mono font-semibold">
                        {mapeamento.conta_credito_codigo}
                      </span>{' '}
                      — {mapeamento.conta_credito_nome}
                    </td>
                    <td>
                      <span
                        className={`inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          mapeamento.ativo
                            ? 'bg-success-soft text-success-soft-foreground'
                            : 'bg-muted text-muted-foreground'
                        }`}
                      >
                        {mapeamento.ativo ? 'Ativo' : 'Inativo'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </div>
        )}
      </section>
    </div>
  );
};

export default MapeamentosContabeisPage;
