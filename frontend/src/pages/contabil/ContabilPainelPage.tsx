import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  BookOpen,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  FileText,
  Gauge,
  Layers,
  RefreshCw,
  Scale,
  TrendingUp,
} from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { contabilOnda2Service } from '@/services/api/contabilOnda2';
import type {
  ContaPlano,
  LancamentoContabil,
  ObrigacaoSped,
  PainelContabil,
} from '@/types/contabilOnda2';
import {
  KpiCard,
  fmtData,
  fmtMoeda,
  inputClass,
  labelClass,
  mensagemErroApi,
} from '../estoque/shared';

/**
 * Helpers compartilhados das páginas do Módulo 11 (Contábil + SPED).
 * Ficam aqui para não criar arquivo fora da lista de entrega do módulo;
 * as demais páginas de pages/contabil importam daqui.
 */

export const MESES = [
  'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
  'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro',
];

export function competenciaLabel(ano: number, mes: number): string {
  return `${MESES[mes - 1] ?? mes} de ${ano}`;
}

/** CNPJ sempre mascarado na tela, venha mascarado ou completo da API. */
export function mascararCnpj(cnpj?: string | null): string {
  if (!cnpj) return '—';
  if (cnpj.includes('*')) return cnpj;
  // CNPJ alfanumérico: normaliza sem apagar as letras.
  const limpo = cnpj.toUpperCase().replace(/[^0-9A-Z]/g, '');
  if (limpo.length !== 14) return cnpj;
  return `${limpo.slice(0, 2)}.***.***/${limpo.slice(8, 12)}-${limpo.slice(12)}`;
}

export function StatusLancamentoBadge({
  status,
  label,
}: {
  status: string;
  label: string;
}) {
  const classe =
    status === 'POSTADO'
      ? 'bg-success-soft text-success-soft-foreground'
      : status === 'ESTORNADO'
        ? 'bg-muted text-muted-foreground'
        : 'bg-warning-soft text-warning-soft-foreground';
  return (
    <span
      className={`inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${classe}`}
    >
      {label}
    </span>
  );
}

export function StatusObrigacaoBadge({
  status,
  label,
}: {
  status: string;
  label: string;
}) {
  const normalizado = status.toUpperCase();
  const classe = normalizado.includes('ENTREG')
    ? 'bg-success-soft text-success-soft-foreground'
    : normalizado.includes('ERRO') ||
        normalizado.includes('INVALID') ||
        normalizado.includes('VENCID')
      ? 'bg-destructive-soft text-destructive-soft-foreground'
      : normalizado.includes('VALID') || normalizado.includes('GERAD')
        ? 'bg-info-soft text-info-soft-foreground'
        : 'bg-warning-soft text-warning-soft-foreground';
  return (
    <span
      className={`inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${classe}`}
    >
      {label}
    </span>
  );
}

export function SeletorCompetencia({
  ano,
  mes,
  onChange,
}: {
  ano: number;
  mes: number;
  onChange: (ano: number, mes: number) => void;
}) {
  const anoAtual = new Date().getFullYear();
  const anos = Array.from({ length: 7 }, (_, index) => anoAtual - index);
  if (!anos.includes(ano)) anos.push(ano);
  return (
    <div className="flex flex-wrap items-end gap-3">
      <label className={labelClass}>
        Mês
        <select
          aria-label="Mês da competência"
          className={`${inputClass} w-[170px]`}
          value={mes}
          onChange={(e) => onChange(ano, Number(e.target.value))}
        >
          {MESES.map((nome, index) => (
            <option key={nome} value={index + 1}>
              {nome}
            </option>
          ))}
        </select>
      </label>
      <label className={labelClass}>
        Ano
        <select
          aria-label="Ano da competência"
          className={`${inputClass} w-[120px]`}
          value={ano}
          onChange={(e) => onChange(Number(e.target.value), mes)}
        >
          {anos.map((valor) => (
            <option key={valor} value={valor}>
              {valor}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}

/** Só contas analíticas recebem lançamento; sem marcação, mostra todas. */
export function contasLancaveis(contas: ContaPlano[]): ContaPlano[] {
  const analiticas = contas.filter(
    (conta) =>
      conta.analitica === true || conta.tipo.toLowerCase().includes('anal'),
  );
  return analiticas.length > 0 ? analiticas : contas;
}

export function ContaSelect({
  label,
  contas,
  value,
  onChange,
}: {
  label: string;
  contas: ContaPlano[];
  value: string;
  onChange: (contaId: string) => void;
}) {
  return (
    <label className={labelClass}>
      {label}
      <select
        aria-label={label}
        className={inputClass}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        <option value="">Selecione a conta…</option>
        {contas.map((conta) => (
          <option key={conta.id} value={conta.id}>
            {conta.codigo} — {conta.nome}
          </option>
        ))}
      </select>
    </label>
  );
}

export function LinhaLancamento({
  lancamento,
  onAbrir,
}: {
  lancamento: LancamentoContabil;
  onAbrir: (id: number) => void;
}) {
  return (
    <tr
      className="cursor-pointer"
      title={`Abrir lançamento ${lancamento.numero}`}
      onClick={() => onAbrir(lancamento.id)}
    >
      <td>
        <div className="font-semibold leading-snug">{lancamento.historico}</div>
        <div className="mt-0.5 font-mono text-xs text-muted-foreground">
          {lancamento.numero}
          {lancamento.referencia ? ` · ${lancamento.referencia}` : ''}
        </div>
      </td>
      <td className="tabular-nums">{fmtData(lancamento.data)}</td>
      <td>{lancamento.origem_label}</td>
      <td className="tabular-nums font-semibold">
        {fmtMoeda(lancamento.valor_total)}
      </td>
      <td>
        <StatusLancamentoBadge
          status={lancamento.status}
          label={lancamento.status_label}
        />
      </td>
    </tr>
  );
}

/**
 * Painel Contábil (Onda 2, Módulo 11) — KPIs da competência, pendências,
 * últimos lançamentos e obrigações SPED, com geração automática a partir
 * dos mapeamentos e semeadura do plano referencial.
 */
const ContabilPainelPage = () => {
  const navigate = useNavigate();
  const agora = new Date();
  const [ano, setAno] = useState(agora.getFullYear());
  const [mes, setMes] = useState(agora.getMonth() + 1);
  const [painel, setPainel] = useState<PainelContabil | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [acaoEmCurso, setAcaoEmCurso] = useState<'gerar' | 'seed' | null>(null);

  const carregar = useCallback(async () => {
    setCarregando(true);
    try {
      setPainel(await contabilOnda2Service.painel(ano, mes));
      setErro('');
    } catch {
      setErro('Não foi possível carregar o painel contábil. Tente recarregar a página.');
    } finally {
      setCarregando(false);
    }
  }, [ano, mes]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const gerarAutomaticos = async () => {
    setAcaoEmCurso('gerar');
    setAviso('');
    setErro('');
    try {
      const resultado = await contabilOnda2Service.gerarAutomaticos(ano, mes);
      const base =
        `Lançamentos automáticos de ${competenciaLabel(ano, mes)}: ` +
        `${resultado.criados} criado(s), ${resultado.existentes} já existente(s), ` +
        `${resultado.ignorados} ignorado(s).`;
      setAviso(
        resultado.mensagens.length > 0
          ? `${base} ${resultado.mensagens.join(' ')}`
          : base,
      );
      await carregar();
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível gerar os lançamentos automáticos.'));
    } finally {
      setAcaoEmCurso(null);
    }
  };

  const semearPlano = async () => {
    setAcaoEmCurso('seed');
    setAviso('');
    setErro('');
    try {
      const resultado = await contabilOnda2Service.seedPlano();
      setAviso(
        `Plano referencial: ${resultado.criadas} conta(s) criada(s), ` +
          `${resultado.existentes} já existente(s).`,
      );
      await carregar();
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível semear o plano referencial.'));
    } finally {
      setAcaoEmCurso(null);
    }
  };

  const kpis = painel?.kpis;
  const resultadoMes = Number(kpis?.resultado_mes ?? 0);

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Painel Contábil</h1>
      <p className="mt-1.5 max-w-[880px] text-[15.5px] text-muted-foreground">
        Lançamentos, resultado do mês e arquivos fiscais do governo (SPED) da competência. Os
        lançamentos automáticos nascem das contas de cada operação (venda, compra,
        recebimento, pagamento e imposto apurado) e entram como rascunho para
        conferência antes da postagem.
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

      <section className="nexus-card mt-6 p-5" aria-label="Competência e ações contábeis">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <SeletorCompetencia
            ano={ano}
            mes={mes}
            onChange={(novoAno, novoMes) => {
              setAno(novoAno);
              setMes(novoMes);
            }}
          />
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={acaoEmCurso !== null}
              className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
              onClick={() => void gerarAutomaticos()}
            >
              {acaoEmCurso === 'gerar'
                ? 'Gerando…'
                : 'Gerar lançamentos automáticos'}
            </button>
            <button
              type="button"
              disabled={acaoEmCurso !== null}
              className="rounded-[10px] border border-border bg-card px-4 py-2 text-[14px] font-semibold disabled:opacity-60"
              onClick={() => void semearPlano()}
            >
              {acaoEmCurso === 'seed' ? 'Semeando…' : 'Semear plano referencial'}
            </button>
            <button
              type="button"
              className="rounded-[10px] border border-border bg-card px-4 py-2 text-[14px] font-semibold"
              onClick={() => navigate('/contabil/lancamentos/novo')}
            >
              Novo lançamento
            </button>
          </div>
        </div>
        <p className="mt-3 text-[13px] text-muted-foreground">
          Competência selecionada: <strong>{competenciaLabel(ano, mes)}</strong>
          {painel?.competencia ? ` (${painel.competencia})` : ''}
          {carregando ? ' · atualizando…' : ''}
        </p>
      </section>

      {kpis ? (
        <section aria-label="Indicadores contábeis" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard
            icon={<ClipboardList className="h-4 w-4" />}
            label="Lançamentos no mês"
            value={String(kpis.lancamentos_mes)}
            detail={`${kpis.postados} postados · ${kpis.rascunhos} rascunhos`}
          />
          <KpiCard
            icon={<BookOpen className="h-4 w-4" />}
            label="Valor postado"
            value={fmtMoeda(kpis.valor_postado)}
            detail="Soma dos lançamentos postados na competência"
          />
          <KpiCard
            icon={<TrendingUp className="h-4 w-4" />}
            label="Resultado do mês"
            value={fmtMoeda(kpis.resultado_mes)}
            detail={resultadoMes >= 0 ? 'Receitas acima dos custos e despesas' : 'Custos e despesas acima das receitas'}
            tom={resultadoMes >= 0 ? 'positivo' : 'erro'}
          />
          <KpiCard
            icon={<FileText className="h-4 w-4" />}
            label="Arquivos fiscais do governo (SPED) pendentes"
            value={String(kpis.obrigacoes_pendentes)}
            detail={`${kpis.obrigacoes_vencidas} vencidas`}
            tom={kpis.obrigacoes_vencidas > 0 ? 'erro' : kpis.obrigacoes_pendentes > 0 ? 'alerta' : undefined}
          />
          <KpiCard
            icon={<CheckCircle2 className="h-4 w-4" />}
            label="Postados"
            value={String(kpis.postados)}
            detail="Entram no balancete, DRE e balanço"
            tom="positivo"
          />
          <KpiCard
            icon={<Gauge className="h-4 w-4" />}
            label="Rascunhos"
            value={String(kpis.rascunhos)}
            detail="Aguardando conferência e postagem"
            tom={kpis.rascunhos > 0 ? 'alerta' : undefined}
          />
          <KpiCard
            icon={<CalendarClock className="h-4 w-4" />}
            label="Obrigações vencidas"
            value={String(kpis.obrigacoes_vencidas)}
            detail="Prazo de entrega já passou"
            tom={kpis.obrigacoes_vencidas > 0 ? 'erro' : undefined}
          />
          <KpiCard
            icon={<Layers className="h-4 w-4" />}
            label="Operações sem conta definida"
            value={String(kpis.mapeamentos_faltantes)}
            detail="Eventos sem conta de débito/crédito definida"
            tom={kpis.mapeamentos_faltantes > 0 ? 'alerta' : undefined}
          />
        </section>
      ) : null}

      {painel ? (
        <section className="nexus-card mt-6 p-5" aria-label="Pendências contábeis">
          <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
            <AlertTriangle className="h-4 w-4" /> Pendências
          </h2>
          {painel.pendencias.length === 0 ? (
            <p className="mt-3 flex items-center gap-2 text-[14px] text-success">
              <CheckCircle2 className="h-4 w-4" /> Nenhuma pendência na competência.
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-border">
              {painel.pendencias.map((pendencia, index) => (
                <li key={`${pendencia.tipo}-${index}`} className="py-2.5">
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <span className="inline-flex whitespace-nowrap rounded-full bg-warning-soft px-2 py-0.5 text-[11px] font-semibold text-warning-soft-foreground">
                      {pendencia.tipo}
                    </span>
                    <span className="font-medium">{pendencia.titulo}</span>
                  </div>
                  {pendencia.detalhe ? (
                    <p className="mt-0.5 text-[13px] text-muted-foreground">
                      {pendencia.detalhe}
                    </p>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
          {kpis && kpis.mapeamentos_faltantes > 0 ? (
            <button
              type="button"
              className="mt-3 text-[13.5px] font-semibold text-nexus-petrol underline"
              onClick={() => navigate('/contabil/mapeamentos')}
            >
              Abrir contas de cada operação
            </button>
          ) : null}
        </section>
      ) : null}

      {painel ? (
        <section className="nexus-card mt-6 p-5" aria-label="Últimos lançamentos">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
              <BookOpen className="h-4 w-4" /> Últimos lançamentos
            </h2>
            <button
              type="button"
              className="text-[13.5px] font-semibold text-nexus-petrol underline"
              onClick={() => navigate('/contabil/lancamentos')}
            >
              Ver todos os lançamentos
            </button>
          </div>
          {painel.ultimos_lancamentos.length === 0 ? (
            <p className="mt-3 text-[14px] text-muted-foreground">
              Nenhum lançamento na competência. Gere os automáticos ou crie um
              lançamento manual.
            </p>
          ) : (
            <div className="mt-3 overflow-x-auto">
              <DataTable className="min-w-[860px]">
                <thead>
                  <tr>
                    <th>Histórico</th>
                    <th>Data</th>
                    <th>Origem</th>
                    <th>Valor total</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {painel.ultimos_lancamentos.map((lancamento) => (
                    <LinhaLancamento
                      key={lancamento.id}
                      lancamento={lancamento}
                      onAbrir={(id) => navigate(`/contabil/lancamentos/${id}`)}
                    />
                  ))}
                </tbody>
              </DataTable>
            </div>
          )}
        </section>
      ) : null}

      {painel ? (
        <section className="nexus-card mt-6 p-5" aria-label="Arquivos fiscais do governo (SPED) da competência">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
              <Scale className="h-4 w-4" /> Arquivos fiscais do governo (SPED)
            </h2>
            <button
              type="button"
              className="text-[13.5px] font-semibold text-nexus-petrol underline"
              onClick={() => navigate('/contabil/sped')}
            >
              Abrir arquivos fiscais do governo (SPED)
            </button>
          </div>
          {painel.obrigacoes.length === 0 ? (
            <p className="mt-3 text-[14px] text-muted-foreground">
              Nenhum arquivo fiscal do governo (SPED) cadastrado para a competência.
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-border">
              {painel.obrigacoes.map((obrigacao: ObrigacaoSped) => (
                <li key={obrigacao.id}>
                  <button
                    type="button"
                    className="flex w-full flex-wrap items-center gap-x-3 gap-y-1 py-2.5 text-left text-[13.5px] hover:bg-muted/40"
                    onClick={() => navigate('/contabil/sped')}
                  >
                    <span className="font-semibold">{obrigacao.tipo_label}</span>
                    <span className="text-muted-foreground">
                      {obrigacao.competencia || competenciaLabel(obrigacao.ano, obrigacao.mes)}
                    </span>
                    <span className="text-muted-foreground">
                      prazo {fmtData(obrigacao.prazo)}
                    </span>
                    <span className="tabular-nums text-muted-foreground">
                      {obrigacao.linhas} linha(s)
                    </span>
                    <StatusObrigacaoBadge
                      status={obrigacao.status}
                      label={obrigacao.status_label}
                    />
                  </button>
                </li>
              ))}
            </ul>
          )}
          <p className="mt-3 flex items-center gap-2 text-[12.5px] text-muted-foreground">
            <RefreshCw className="h-3.5 w-3.5" />
            A geração e a validação do arquivo são internas; a transmissão ao
            Fisco é feita pelo contador.
          </p>
        </section>
      ) : null}
    </div>
  );
};

export default ContabilPainelPage;
