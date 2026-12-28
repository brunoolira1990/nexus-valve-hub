import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  Landmark,
  Scale,
  TrendingUp,
} from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { contabilOnda2Service } from '@/services/api/contabilOnda2';
import type {
  BalanceteOnda2,
  BalancoContabil,
  DreContabil,
  LinhaResultado,
} from '@/types/contabilOnda2';
import { KpiCard, fmtMoeda } from '../estoque/shared';
import { SeletorCompetencia, competenciaLabel } from './ContabilPainelPage';

function TabelaLinhasResultado({
  titulo,
  linhas,
  totalLabel,
  total,
  vazio,
}: {
  titulo: string;
  linhas: LinhaResultado[];
  totalLabel: string;
  total: string | number;
  vazio: string;
}) {
  return (
    <div>
      <h3 className="text-[13px] font-semibold text-nexus-ink">{titulo}</h3>
      {linhas.length === 0 ? (
        <p className="mt-2 text-[13.5px] text-muted-foreground">{vazio}</p>
      ) : (
        <div className="mt-2 overflow-x-auto">
          <DataTable className="min-w-[420px]">
            <thead>
              <tr>
                <th>Conta</th>
                <th>Valor</th>
              </tr>
            </thead>
            <tbody>
              {linhas.map((linha) => (
                <tr key={`${linha.codigo}-${linha.nome}`}>
                  <td>
                    <span className="font-mono font-semibold">{linha.codigo}</span>{' '}
                    — {linha.nome}
                  </td>
                  <td className="tabular-nums">{fmtMoeda(linha.valor)}</td>
                </tr>
              ))}
              <tr>
                <td className="font-bold">{totalLabel}</td>
                <td className="font-bold tabular-nums">{fmtMoeda(total)}</td>
              </tr>
            </tbody>
          </DataTable>
        </div>
      )}
    </div>
  );
}

/**
 * Relatórios contábeis (Módulo 11) — balancete, DRE e balanço patrimonial
 * da competência, só com lançamentos postados.
 */
const RelatoriosContabeisPage = () => {
  const agora = new Date();
  const [ano, setAno] = useState(agora.getFullYear());
  const [mes, setMes] = useState(agora.getMonth() + 1);
  const [balancete, setBalancete] = useState<BalanceteOnda2 | null>(null);
  const [dre, setDre] = useState<DreContabil | null>(null);
  const [balanco, setBalanco] = useState<BalancoContabil | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState('');

  const carregar = useCallback(async () => {
    setCarregando(true);
    try {
      const [balanceteAtual, dreAtual, balancoAtual] = await Promise.all([
        contabilOnda2Service.balancete(ano, mes),
        contabilOnda2Service.dre(ano, mes),
        contabilOnda2Service.balanco(ano, mes),
      ]);
      setBalancete(balanceteAtual);
      setDre(dreAtual);
      setBalanco(balancoAtual);
      setErro('');
    } catch {
      setErro('Não foi possível carregar os relatórios contábeis. Tente recarregar a página.');
    } finally {
      setCarregando(false);
    }
  }, [ano, mes]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const resultado = Number(dre?.resultado ?? 0);
  const diferencaBalanco = Number(balanco?.diferenca ?? 0);

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Relatórios</h1>
      <p className="mt-1.5 max-w-[880px] text-[15.5px] text-muted-foreground">
        Balancete, DRE e balanço patrimonial de {competenciaLabel(ano, mes)},
        calculados só com lançamentos postados. Rascunho e estornado ficam de
        fora.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Competência dos relatórios">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <SeletorCompetencia
            ano={ano}
            mes={mes}
            onChange={(novoAno, novoMes) => {
              setAno(novoAno);
              setMes(novoMes);
            }}
          />
          <button
            type="button"
            disabled={carregando}
            className="rounded-[10px] border border-border bg-card px-4 py-2 text-[14px] font-semibold disabled:opacity-60"
            onClick={() => void carregar()}
          >
            {carregando ? 'Atualizando…' : 'Atualizar relatórios'}
          </button>
        </div>
      </section>

      {dre && balanco ? (
        <section aria-label="Resumo dos relatórios" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard
            icon={<TrendingUp className="h-4 w-4" />}
            label="Receitas do mês"
            value={fmtMoeda(dre.total_receitas)}
            detail="Contas de receita postadas"
          />
          <KpiCard
            icon={<BarChart3 className="h-4 w-4" />}
            label="Custos e despesas"
            value={fmtMoeda(dre.total_custos_despesas)}
            detail="Contas de custo e despesa postadas"
          />
          <KpiCard
            icon={<Scale className="h-4 w-4" />}
            label="Resultado do mês"
            value={fmtMoeda(dre.resultado)}
            detail={resultado >= 0 ? 'Lucro na competência' : 'Prejuízo na competência'}
            tom={resultado >= 0 ? 'positivo' : 'erro'}
          />
          <KpiCard
            icon={<Landmark className="h-4 w-4" />}
            label="Balanço patrimonial"
            value={balanco.confere ? 'Confere' : fmtMoeda(balanco.diferenca)}
            detail={
              balanco.confere
                ? 'Ativo igual a passivo + patrimônio'
                : 'Diferença entre ativo e passivo + patrimônio'
            }
            tom={balanco.confere ? 'positivo' : 'erro'}
          />
        </section>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Balancete">
        <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
          <Scale className="h-4 w-4" /> Balancete — {competenciaLabel(ano, mes)}
        </h2>
        {!balancete || balancete.linhas.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            {carregando
              ? 'Carregando balancete…'
              : 'Nenhum lançamento postado na competência.'}
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <DataTable className="min-w-[980px]">
              <thead>
                <tr>
                  <th>Conta</th>
                  <th>Natureza</th>
                  <th>Saldo anterior</th>
                  <th>Débitos</th>
                  <th>Créditos</th>
                  <th>Saldo atual</th>
                </tr>
              </thead>
              <tbody>
                {balancete.linhas.map((linha) => (
                  <tr key={linha.conta_id}>
                    <td>
                      <span className="font-mono font-semibold">{linha.codigo}</span>{' '}
                      — {linha.nome}
                    </td>
                    <td>
                      {linha.natureza === 'D'
                        ? 'Devedora'
                        : linha.natureza === 'C'
                          ? 'Credora'
                          : linha.natureza}
                    </td>
                    <td className="tabular-nums">{fmtMoeda(linha.saldo_anterior)}</td>
                    <td className="tabular-nums">{fmtMoeda(linha.debitos)}</td>
                    <td className="tabular-nums">{fmtMoeda(linha.creditos)}</td>
                    <td className="font-semibold tabular-nums">
                      {fmtMoeda(linha.saldo_atual)}
                    </td>
                  </tr>
                ))}
                <tr>
                  <td className="font-bold" colSpan={3}>
                    Totais do movimento
                  </td>
                  <td className="font-bold tabular-nums">
                    {fmtMoeda(balancete.totais.debitos)}
                  </td>
                  <td className="font-bold tabular-nums">
                    {fmtMoeda(balancete.totais.creditos)}
                  </td>
                  <td />
                </tr>
              </tbody>
            </DataTable>
          </div>
        )}
      </section>

      <section className="nexus-card mt-6 p-5" aria-label="DRE">
        <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
          <TrendingUp className="h-4 w-4" /> DRE — Demonstração do Resultado
        </h2>
        {!dre ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            {carregando ? 'Carregando DRE…' : 'DRE indisponível para a competência.'}
          </p>
        ) : (
          <>
            <div className="mt-4 grid gap-6 xl:grid-cols-2">
              <TabelaLinhasResultado
                titulo="Receitas"
                linhas={dre.receitas}
                totalLabel="Total de receitas"
                total={dre.total_receitas}
                vazio="Nenhuma receita postada na competência."
              />
              <TabelaLinhasResultado
                titulo="Custos e despesas"
                linhas={dre.custos_despesas}
                totalLabel="Total de custos e despesas"
                total={dre.total_custos_despesas}
                vazio="Nenhum custo ou despesa postado na competência."
              />
            </div>
            <p
              className={`mt-5 flex flex-wrap items-center gap-2 rounded-[12px] border border-border p-4 text-[15px] font-semibold ${
                resultado >= 0 ? 'bg-success-soft' : 'bg-destructive-soft'
              }`}
            >
              {resultado >= 0 ? (
                <CheckCircle2 className="h-5 w-5 text-success" />
              ) : (
                <AlertTriangle className="h-5 w-5 text-destructive" />
              )}
              Resultado do mês: {fmtMoeda(dre.resultado)}
              {resultado >= 0 ? ' (lucro)' : ' (prejuízo)'}
            </p>
          </>
        )}
      </section>

      <section className="nexus-card mt-6 p-5" aria-label="Balanço patrimonial">
        <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
          <Landmark className="h-4 w-4" /> Balanço Patrimonial
        </h2>
        {!balanco ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            {carregando
              ? 'Carregando balanço…'
              : 'Balanço indisponível para a competência.'}
          </p>
        ) : (
          <>
            <div className="mt-4 grid gap-6 xl:grid-cols-3">
              <TabelaLinhasResultado
                titulo="Ativo"
                linhas={balanco.ativo}
                totalLabel="Total do ativo"
                total={balanco.total_ativo}
                vazio="Nenhuma conta de ativo com saldo."
              />
              <TabelaLinhasResultado
                titulo="Passivo"
                linhas={balanco.passivo}
                totalLabel="Subtotal das contas listadas"
                total={balanco.passivo.reduce(
                  (soma, linha) => soma + (Number(linha.valor) || 0),
                  0,
                )}
                vazio="Nenhuma conta de passivo com saldo."
              />
              <TabelaLinhasResultado
                titulo="Patrimônio líquido"
                linhas={balanco.patrimonio}
                totalLabel="Subtotal das contas listadas"
                total={balanco.patrimonio.reduce(
                  (soma, linha) => soma + (Number(linha.valor) || 0),
                  0,
                )}
                vazio="Nenhuma conta de patrimônio com saldo."
              />
            </div>
            <div className="mt-5 grid gap-3 text-[14px] tabular-nums sm:grid-cols-3">
              <div className="rounded-[12px] border border-border p-3.5">
                Total do ativo:{' '}
                <strong>{fmtMoeda(balanco.total_ativo)}</strong>
              </div>
              <div className="rounded-[12px] border border-border p-3.5">
                Passivo + patrimônio:{' '}
                <strong>{fmtMoeda(balanco.total_passivo_pl)}</strong>
              </div>
              <div className="rounded-[12px] border border-border p-3.5">
                Resultado acumulado:{' '}
                <strong>{fmtMoeda(balanco.resultado_acumulado)}</strong>
              </div>
            </div>
            <p
              className={`mt-4 flex flex-wrap items-center gap-2 rounded-[12px] border border-border p-4 text-[15px] font-semibold ${
                balanco.confere ? 'bg-success-soft' : 'bg-destructive-soft'
              }`}
            >
              {balanco.confere ? (
                <>
                  <CheckCircle2 className="h-5 w-5 text-success" />
                  Balanço confere: ativo igual a passivo + patrimônio líquido.
                </>
              ) : (
                <>
                  <AlertTriangle className="h-5 w-5 text-destructive" />
                  Balanço não confere — diferença de{' '}
                  {fmtMoeda(Math.abs(diferencaBalanco))}. Confira lançamentos
                  postados e contas de cada operação da competência.
                </>
              )}
            </p>
          </>
        )}
      </section>
    </div>
  );
};

export default RelatoriosContabeisPage;
