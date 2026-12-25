import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  ClipboardCheck,
  Download,
  FileWarning,
  Files,
  History,
} from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { CadastroAvatar } from '@/components/cadastros/CadastroResumo';
import { contadorService, type PainelContador } from '@/services/api/contador';
import { KpiCard, fmtData, fmtMoeda, mensagemErroApi } from '../estoque/shared';
import {
  SeletorCompetencia,
  competenciaAnterior,
  competenciaLabel,
  rotuloTipoDoc,
} from './contadorShared';

/**
 * Painel do Contador (redesenho Onda 2): pendências do fechamento por
 * competência e empresa (seletor do cabeçalho respeitado, inclusive
 * grupo matriz+filiais e consolidado).
 */
const ContadorPainelPage = () => {
  const navigate = useNavigate();
  const inicial = competenciaAnterior();
  const [ano, setAno] = useState(inicial.ano);
  const [mes, setMes] = useState(inicial.mes);
  const [painel, setPainel] = useState<PainelContador | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState('');

  const carregar = useCallback(async () => {
    setCarregando(true);
    try {
      setPainel(await contadorService.painel(ano, mes));
      setErro('');
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível carregar o painel do contador.'));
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
      <h1 className="nexus-heading-xl">Painel do Contador</h1>
      <p className="mt-1.5 max-w-[880px] text-[15.5px] text-muted-foreground">
        Fechamento do mês por empresa: documentos, pendências, checklist e
        pacote para o contador externo. A empresa segue o seletor do
        cabeçalho — inclusive grupo (matriz + filiais) e consolidado.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Competência e ações">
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
              className="inline-flex items-center gap-2 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white"
              onClick={() => navigate('/contador/pacote-fechamento')}
            >
              <Download className="h-4 w-4" aria-hidden /> Pacote de fechamento
            </button>
            <button
              type="button"
              className="inline-flex items-center gap-2 rounded-[10px] border border-border bg-card px-4 py-2 text-[14px] font-semibold"
              onClick={() => navigate('/contador/checklist')}
            >
              <ClipboardCheck className="h-4 w-4" aria-hidden /> Checklist
            </button>
            <button
              type="button"
              className="inline-flex items-center gap-2 rounded-[10px] border border-border bg-card px-4 py-2 text-[14px] font-semibold"
              onClick={() => navigate('/contador/historico')}
            >
              <History className="h-4 w-4" aria-hidden /> Histórico de envios
            </button>
          </div>
        </div>
        <p className="mt-3 text-[13px] text-muted-foreground">
          Competência: <strong>{competenciaLabel(ano, mes)}</strong>
          {painel ? ` · escopo ${painel.modo_escopo} · ${painel.empresas.length} empresa(s)` : ''}
          {carregando ? ' · atualizando…' : ''}
        </p>
      </section>

      {kpis ? (
        <section aria-label="Indicadores do fechamento" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard
            icon={<Files className="h-4 w-4" />}
            label="Documentos com XML"
            value={String(kpis.documentos)}
            detail={`${fmtMoeda(kpis.valor_documentos)} em documentos`}
          />
          <KpiCard
            icon={<FileWarning className="h-4 w-4" />}
            label="Autorizados sem XML"
            value={String(kpis.sem_xml)}
            detail="Não entram no pacote"
            tom={kpis.sem_xml > 0 ? 'erro' : 'positivo'}
          />
          <KpiCard
            icon={<AlertTriangle className="h-4 w-4" />}
            label="Pendências"
            value={String(kpis.pendencias)}
            detail={`${kpis.pendencias_criticas} crítica(s)`}
            tom={kpis.pendencias_criticas > 0 ? 'erro' : kpis.pendencias > 0 ? 'alerta' : 'positivo'}
          />
          <KpiCard
            icon={<ClipboardCheck className="h-4 w-4" />}
            label="Checklist"
            value={`${kpis.checklist_concluidos}/${kpis.checklist_total}`}
            detail="itens concluídos"
            tom={kpis.checklist_total > 0 && kpis.checklist_concluidos === kpis.checklist_total ? 'positivo' : 'alerta'}
          />
        </section>
      ) : null}

      {painel ? (
        <section className="nexus-card mt-6 p-5" aria-label="Empresas da competência">
          <h2 className="flex items-center gap-2 text-base font-semibold text-nexus-petrol">
            <Building2 className="h-4 w-4" aria-hidden /> Empresas
          </h2>
          <div className="mt-3 overflow-x-auto">
            <DataTable className="min-w-[900px]">
              <thead>
                <tr>
                  <th>Empresa</th>
                  <th>Documentos</th>
                  <th>Sem XML</th>
                  <th>Apuração</th>
                  <th>Período contábil</th>
                  <th>Checklist</th>
                </tr>
              </thead>
              <tbody>
                {painel.empresas.map((empresa) => (
                  <tr
                    key={empresa.id}
                    className="cursor-pointer"
                    title="Abrir pacote de fechamento"
                    onClick={() => navigate('/contador/pacote-fechamento')}
                  >
                    <td>
                      <div className="flex min-w-[250px] max-w-[360px] items-center gap-3">
                        <CadastroAvatar nome={empresa.razao_social} />
                        <div className="min-w-0">
                          <div className="truncate whitespace-nowrap text-[14.5px] font-semibold text-nexus-petrol" title={empresa.razao_social}>
                            {empresa.razao_social}
                          </div>
                          <div className="truncate text-xs text-muted-foreground">
                            {empresa.cnpj_mascarado} · {empresa.eh_filial ? 'Filial' : 'Matriz'}
                            {empresa.uf ? ` · ${empresa.uf}` : ''}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td>
                      <div className="font-semibold tabular-nums">
                        {empresa.documentos.total_arquivos} XML(s)
                      </div>
                      <div className="max-w-[260px] truncate text-xs text-muted-foreground">
                        {Object.entries(empresa.documentos.por_tipo)
                          .map(([tipo, v]) => `${rotuloTipoDoc(tipo)} ${v.arquivos}`)
                          .join(' · ') || 'nenhum documento'}
                      </div>
                    </td>
                    <td className="tabular-nums">{empresa.documentos.sem_xml}</td>
                    <td>{empresa.apuracao_status || 'Sem apuração'}</td>
                    <td>{empresa.periodo_contabil === 'FECHADO' ? 'Fechado' : 'Aberto'}</td>
                    <td className="tabular-nums">
                      {empresa.checklist.concluidos}/{empresa.checklist.total}
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </div>
        </section>
      ) : null}

      {painel ? (
        <section className="nexus-card mt-6 p-5" aria-label="Pendências do fechamento">
          <h2 className="flex items-center gap-2 text-base font-semibold text-nexus-petrol">
            <AlertTriangle className="h-4 w-4" aria-hidden /> Pendências
          </h2>
          {painel.pendencias.length === 0 ? (
            <p className="mt-3 flex items-center gap-2 text-[14px] text-success">
              <CheckCircle2 className="h-4 w-4" aria-hidden />
              Nenhuma pendência na competência. Pacote pronto para o contador.
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-border">
              {painel.pendencias.map((pendencia, index) => (
                <li key={`${pendencia.tipo}-${pendencia.empresa_id}-${index}`}>
                  <button
                    type="button"
                    className="flex w-full flex-wrap items-center gap-x-3 gap-y-1 py-2.5 text-left hover:bg-muted/40"
                    onClick={() => pendencia.rota && navigate(pendencia.rota)}
                  >
                    <span
                      className={`inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                        pendencia.severidade === 'erro'
                          ? 'bg-destructive-soft text-destructive-soft-foreground'
                          : 'bg-warning-soft text-warning-soft-foreground'
                      }`}
                    >
                      {pendencia.severidade === 'erro' ? 'Crítica' : 'Atenção'}
                    </span>
                    <span className="font-medium">{pendencia.titulo}</span>
                    <span className="text-[13px] text-muted-foreground">
                      {pendencia.empresa_nome} · {pendencia.detalhe}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}

      {painel && painel.ultimos_registros.length > 0 ? (
        <section className="nexus-card mt-6 p-5" aria-label="Últimos envios e downloads">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-base font-semibold text-nexus-petrol">
              <History className="h-4 w-4" aria-hidden /> Últimos envios e downloads
            </h2>
            <button
              type="button"
              className="text-[13.5px] font-semibold text-nexus-petrol underline"
              onClick={() => navigate('/contador/historico')}
            >
              Ver histórico completo
            </button>
          </div>
          <ul className="mt-3 divide-y divide-border">
            {painel.ultimos_registros.map((registro) => (
              <li key={registro.id} className="flex flex-wrap items-baseline gap-x-3 py-2.5 text-sm">
                <span className="font-semibold">{registro.tipo_label}</span>
                <span className="text-muted-foreground">
                  {registro.empresa_nome}
                  {registro.competencia ? ` · ${registro.competencia}` : ''}
                  {registro.nome_arquivo ? ` · ${registro.nome_arquivo}` : ''}
                </span>
                <span className="tabular-nums text-muted-foreground">
                  {registro.criado_em ? fmtData(registro.criado_em.slice(0, 10)) : ''}
                  {registro.usuario_nome ? ` · ${registro.usuario_nome}` : ''}
                </span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
};

export default ContadorPainelPage;
