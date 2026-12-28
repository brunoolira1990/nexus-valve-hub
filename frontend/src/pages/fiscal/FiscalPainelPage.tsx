import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowDownCircle,
  ArrowUpCircle,
  BadgeCheck,
  BookOpen,
  Calculator,
  FileWarning,
  Inbox,
  KeyRound,
  Receipt,
  ScrollText,
  Truck,
} from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import {
  fiscalRedesenhoService,
  type PainelFiscal,
} from '@/services/api/fiscalRedesenho';
import { KpiCard, fmtData, fmtMoeda, mensagemErroApi } from '../estoque/shared';
import {
  ROTULO_SITUACAO_CERTIFICADO,
  SeletorCompetencia,
  StatusFiscalBadge,
  competenciaAtual,
  competenciaLabel,
} from './fiscalShared';

const ATALHOS = [
  { rota: '/central-dfe', titulo: 'Notas recebidas', detalhe: 'Documentos recebidos e manifestação', icon: Inbox },
  { rota: '/nfe-entrada-historica-importada', titulo: 'Notas de compra', detalhe: 'Conferência, estoque e contas a pagar', icon: Inbox },
  { rota: '/nfe-saida', titulo: 'Notas fiscais de venda (NF-e)', detalhe: 'Emissão, conferência e eventos', icon: ArrowUpCircle },
  { rota: '/nfe-entrada', titulo: 'Entrada própria', detalhe: 'Devoluções e entradas emitidas', icon: ArrowDownCircle },
  { rota: '/cte-historico-importado', titulo: 'Conhecimentos de transporte (CT-e)', detalhe: 'Frete, rateio e financeiro', icon: Truck },
  { rota: '/nfe-historica-importada', titulo: 'Notas fiscais de venda (NF-e) — arquivo antigo', detalhe: 'Notas do sistema anterior, só consulta', icon: ArrowUpCircle },
  { rota: '/fiscal/mdfe', titulo: 'Manifesto de transporte (MDF-e)', detalhe: 'Manifesto de documentos fiscais', icon: ScrollText },
  { rota: '/apuracao-fiscal', titulo: 'Apuração', detalhe: 'ICMS, IPI, PIS/COFINS e fechamento', icon: Calculator },
  { rota: '/fiscal/guias-difal-fcp', titulo: 'Guias DIFAL/FCP', detalhe: 'Recolhimentos por UF de destino', icon: Receipt },
  { rota: '/fiscal/certificados-digitais', titulo: 'Certificados digitais', detalhe: 'Validade do A1 por empresa', icon: KeyRound },
  { rota: '/fiscal/livros-relatorios', titulo: 'Livros e relatórios', detalhe: 'Documentos do período e CSV', icon: BookOpen },
  { rota: '/regras-fiscais', titulo: 'Regras fiscais', detalhe: 'Cenários, reforma e simulador', icon: BadgeCheck },
];

/** Painel Fiscal (redesenho Onda 2): KPIs do mês e pendências acionáveis. */
const FiscalPainelPage = () => {
  const navigate = useNavigate();
  const inicial = competenciaAtual();
  const [ano, setAno] = useState(inicial.ano);
  const [mes, setMes] = useState(inicial.mes);
  const [painel, setPainel] = useState<PainelFiscal | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState('');

  const carregar = useCallback(async () => {
    setCarregando(true);
    try {
      setPainel(await fiscalRedesenhoService.painel(ano, mes));
      setErro('');
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível carregar o painel fiscal.'));
    } finally {
      setCarregando(false);
    }
  }, [ano, mes]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const kpis = painel?.kpis;

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Painel Fiscal</h1>
      <p className="mt-1.5 max-w-[880px] text-[15.5px] text-muted-foreground">
        Documentos, pendências e vencimentos do mês. A empresa segue o
        seletor do cabeçalho — inclusive grupo (matriz + filiais) e
        consolidado.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Competência">
        <SeletorCompetencia
          ano={ano}
          mes={mes}
          onChange={(novoAno, novoMes) => {
            setAno(novoAno);
            setMes(novoMes);
          }}
        />
        <p className="mt-3 text-[13px] text-muted-foreground">
          Competência: <strong>{competenciaLabel(ano, mes)}</strong>
          {painel ? ` · escopo ${painel.modo_escopo} · ${painel.empresas.length} empresa(s)` : ''}
          {carregando ? ' · atualizando…' : ''}
        </p>
      </section>

      {kpis ? (
        <section aria-label="Indicadores fiscais do mês" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard
            icon={<ArrowUpCircle className="h-4 w-4" />}
            label="Notas de venda autorizadas"
            value={String(kpis.nfe_saida_autorizadas)}
            detail={fmtMoeda(kpis.valor_saidas_autorizadas)}
          />
          <KpiCard
            icon={<FileWarning className="h-4 w-4" />}
            label="Notas de venda rejeitadas/erro"
            value={String(kpis.nfe_saida_rejeitadas)}
            detail="no mês, precisam de correção"
            tom={kpis.nfe_saida_rejeitadas > 0 ? 'erro' : undefined}
          />
          <KpiCard
            icon={<ArrowDownCircle className="h-4 w-4" />}
            label="Notas de compra"
            value={String(kpis.nfe_entrada_mes)}
            detail={fmtMoeda(kpis.valor_entradas_mes)}
          />
          <KpiCard
            icon={<Inbox className="h-4 w-4" />}
            label="Documentos aguardando manifestação"
            value={String(kpis.dfe_aguardando_manifestacao)}
            detail="fila de Notas recebidas"
            tom={kpis.dfe_aguardando_manifestacao > 0 ? 'alerta' : undefined}
          />
          <KpiCard
            icon={<Truck className="h-4 w-4" />}
            label="Conhecimentos de transporte do mês"
            value={String(kpis.cte_mes)}
            detail={`${fmtMoeda(kpis.valor_frete_cte_mes)} em frete`}
          />
          <KpiCard
            icon={<Receipt className="h-4 w-4" />}
            label="Guias DIFAL/FCP abertas"
            value={String(kpis.guias_abertas)}
            detail={fmtMoeda(kpis.valor_guias_abertas)}
            tom={kpis.guias_abertas > 0 ? 'alerta' : undefined}
          />
          <KpiCard
            icon={<ScrollText className="h-4 w-4" />}
            label="Manifestos de transporte abertos"
            value={String(kpis.mdfe_abertos)}
            detail="autorizados sem encerramento"
          />
          <KpiCard
            icon={<KeyRound className="h-4 w-4" />}
            label="Certificados em alerta"
            value={String(kpis.certificados_em_alerta)}
            detail="vencendo, vencido ou ausente"
            tom={kpis.certificados_em_alerta > 0 ? 'erro' : 'positivo'}
          />
        </section>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Pendências fiscais">
        <h2 className="flex items-center gap-2 text-[16px] font-bold">
          <AlertTriangle className="h-4 w-4" aria-hidden /> Pendências
        </h2>
        {painel && painel.pendencias.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            Nenhuma pendência fiscal no escopo selecionado.
          </p>
        ) : (
          <div className="mt-3 divide-y divide-border">
            {painel?.pendencias.map((pendencia) => (
              <button
                key={pendencia.codigo}
                type="button"
                className="flex w-full items-center justify-between gap-3 py-3 text-left hover:bg-muted/40"
                onClick={() => navigate(pendencia.rota)}
              >
                <span className="flex items-center gap-2 text-[14.5px] font-medium">
                  <StatusFiscalBadge
                    status={pendencia.severidade === 'alta' ? 'VENCIDO' : 'VENCENDO'}
                    label={pendencia.severidade === 'alta' ? 'Urgente' : 'Atenção'}
                  />
                  {pendencia.titulo}
                </span>
                <span className="whitespace-nowrap text-[14px] tabular-nums text-muted-foreground">
                  {pendencia.quantidade}
                  {pendencia.valor ? ` · ${fmtMoeda(pendencia.valor)}` : ''} ›
                </span>
              </button>
            ))}
          </div>
        )}
        {painel?.apuracao ? (
          <p className="mt-3 text-[13px] text-muted-foreground">
            Apuração {fmtData(painel.apuracao.data_inicio)} a{' '}
            {fmtData(painel.apuracao.data_fim)}: {painel.apuracao.status} ·
            saldo ICMS {fmtMoeda(painel.apuracao.saldo_icms)}
          </p>
        ) : null}
      </section>

      <section aria-label="Áreas do módulo fiscal" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {ATALHOS.map((atalho) => (
          <button
            key={atalho.rota}
            type="button"
            className="nexus-card p-4 text-left transition hover:border-nexus-petrol/40"
            onClick={() => navigate(atalho.rota)}
          >
            <atalho.icon className="h-5 w-5 text-nexus-petrol" aria-hidden />
            <span className="mt-2 block text-[15px] font-bold">{atalho.titulo}</span>
            <span className="mt-0.5 block text-[13px] text-muted-foreground">
              {atalho.detalhe}
            </span>
          </button>
        ))}
      </section>

      {painel && painel.numeracoes.length > 0 ? (
        <section className="nexus-card mt-6 p-5" aria-label="Numeração fiscal">
          <h2 className="text-[16px] font-bold">Numeração por empresa e série</h2>
          <div className="mt-3 overflow-x-auto">
            <DataTable mobileMode="cards">
              <thead>
                <tr>
                  <th>Modelo</th>
                  <th>Série</th>
                  <th>Ambiente</th>
                  <th>Operação</th>
                  <th className="text-right">Próximo número</th>
                  <th className="text-right">Último autorizado</th>
                </tr>
              </thead>
              <tbody>
                {painel.numeracoes.map((numeracao) => (
                  <tr key={numeracao.id}>
                    <td className="font-medium">{numeracao.modelo}</td>
                    <td className="tabular-nums">{numeracao.serie}</td>
                    <td>{numeracao.ambiente}</td>
                    <td>{numeracao.tipo_operacao}</td>
                    <td className="text-right tabular-nums">{numeracao.proximo_numero}</td>
                    <td className="text-right tabular-nums">
                      {numeracao.ultimo_autorizado ?? '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </div>
        </section>
      ) : null}

      {painel && painel.certificados.length > 0 ? (
        <section className="nexus-card mt-6 p-5" aria-label="Certificados digitais">
          <h2 className="text-[16px] font-bold">Certificados digitais (A1)</h2>
          <div className="mt-3 divide-y divide-border">
            {painel.certificados.map((certificado) => (
              <div
                key={certificado.id}
                className="flex flex-wrap items-center justify-between gap-2 py-2.5"
              >
                <span className="text-[14px]">
                  <strong>{certificado.razao_social}</strong>{' '}
                  <span className="text-muted-foreground">
                    {certificado.cnpj} · {certificado.uf || 'UF —'}
                  </span>
                </span>
                <span className="flex items-center gap-2 text-[13px] text-muted-foreground">
                  {certificado.validade
                    ? `vence ${fmtData(certificado.validade)}`
                    : 'sem validade'}
                  <StatusFiscalBadge
                    status={certificado.situacao}
                    label={ROTULO_SITUACAO_CERTIFICADO[certificado.situacao]}
                  />
                </span>
              </div>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
};

export default FiscalPainelPage;
