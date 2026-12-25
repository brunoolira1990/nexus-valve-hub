import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Archive,
  Download,
  FileArchive,
  FileWarning,
  Files,
  ShieldCheck,
} from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { CadastroAvatar } from '@/components/cadastros/CadastroResumo';
import {
  contadorService,
  salvarBlob,
  type ContadorExportarXmlsParams,
  type PacoteResumo,
} from '@/services/api/contador';
import {
  KpiCard,
  fmtData,
  fmtMoeda,
  inputClass,
  labelClass,
  mensagemErroApi,
} from '../estoque/shared';
import {
  SeletorCompetencia,
  competenciaAnterior,
  competenciaLabel,
  rotuloTipoDoc,
} from './contadorShared';

/**
 * Pacote de fechamento do mês (ZIP) + exportação de XMLs por período.
 * Só documentos de produção/autorizados; cancelados em pasta separada;
 * autorizado sem XML aparece como faltante, nunca some em silêncio.
 */
const ContadorPacotePage = () => {
  const inicial = useMemo(competenciaAnterior, []);
  const [ano, setAno] = useState(inicial.ano);
  const [mes, setMes] = useState(inicial.mes);
  const [resumo, setResumo] = useState<PacoteResumo | null>(null);
  const [erro, setErro] = useState('');
  const [sucesso, setSucesso] = useState('');
  const [baixando, setBaixando] = useState(false);

  const hoje = new Date().toISOString().slice(0, 10);
  const inicioMes = `${hoje.slice(0, 8)}01`;
  const [inicio, setInicio] = useState(inicioMes);
  const [fim, setFim] = useState(hoje);
  const [tipo, setTipo] = useState<ContadorExportarXmlsParams['tipo']>('todos');
  const [exportando, setExportando] = useState(false);

  const carregar = useCallback(async () => {
    try {
      setResumo(await contadorService.pacoteResumo(ano, mes));
      setErro('');
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível carregar a prévia do pacote.'));
    }
  }, [ano, mes]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  async function baixarPacote() {
    setBaixando(true);
    setErro('');
    setSucesso('');
    try {
      const blob = await contadorService.baixarPacote(ano, mes);
      const competencia = `${ano}-${String(mes).padStart(2, '0')}`;
      salvarBlob(blob, `fechamento-${competencia}.zip`);
      setSucesso(
        'Pacote baixado e registrado no histórico. Envie ao contador e registre o envio em Histórico.',
      );
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível baixar o pacote de fechamento.'));
    } finally {
      setBaixando(false);
    }
  }

  async function exportarXmls() {
    setExportando(true);
    setErro('');
    setSucesso('');
    try {
      const blob = await contadorService.exportarXmls({ inicio, fim, tipo });
      salvarBlob(blob, `nexus-xmls-${inicio}-${fim}-${tipo}.zip`);
      setSucesso('XMLs exportados e registrados no histórico.');
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível exportar os XMLs.'));
    } finally {
      setExportando(false);
    }
  }

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Pacote de fechamento</h1>
      <p className="mt-1.5 max-w-[880px] text-[15.5px] text-muted-foreground">
        ZIP do mês para o contador: XML de NF-e saída/entrada, CT-e e NFS-e,
        guias DIFAL/FCP, relatórios CSV (documentos, apuração, balancete,
        DRE, títulos em aberto, SPED e checklist) e manifesto com os
        faltantes. Só produção/autorizado — homologação nunca entra;
        cancelados vão em pasta separada. Nada é transmitido ao Fisco.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}
      {sucesso ? (
        <p role="status" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-success">
          {sucesso}
        </p>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Baixar pacote do mês">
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
            disabled={baixando}
            className="inline-flex items-center gap-2 rounded-[10px] bg-nexus-petrol px-5 py-2.5 text-[14.5px] font-semibold text-white disabled:opacity-60"
            onClick={() => void baixarPacote()}
          >
            <FileArchive className="h-4 w-4" aria-hidden />
            {baixando ? 'Gerando pacote…' : `Baixar pacote de ${competenciaLabel(ano, mes)}`}
          </button>
        </div>
        <p className="mt-3 flex items-center gap-1.5 text-[13px] text-muted-foreground">
          <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
          Empresa pelo seletor do cabeçalho (individual, grupo matriz+filiais
          ou consolidado). Download registrado no histórico com hash SHA-256.
        </p>
      </section>

      {resumo ? (
        <>
          <section aria-label="Prévia do pacote" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-3">
            <KpiCard
              icon={<Files className="h-4 w-4" />}
              label="XMLs no pacote"
              value={String(resumo.total_arquivos_xml)}
              detail={`${resumo.empresas.length} empresa(s) · ${resumo.modo_escopo}`}
            />
            <KpiCard
              icon={<FileWarning className="h-4 w-4" />}
              label="Autorizados sem XML"
              value={String(resumo.sem_xml)}
              detail="Listados no manifesto como faltantes"
              tom={resumo.sem_xml > 0 ? 'erro' : 'positivo'}
            />
            <KpiCard
              icon={<Archive className="h-4 w-4" />}
              label="Valor dos documentos"
              value={fmtMoeda(
                resumo.empresas.reduce(
                  (total, e) => total + Number(e.valor_total || 0),
                  0,
                ),
              )}
              detail="Sem cancelados"
            />
          </section>

          <section className="nexus-card mt-6 p-5" aria-label="Documentos por empresa">
            <h2 className="text-base font-semibold text-nexus-petrol">
              O que entra no pacote
            </h2>
            <div className="mt-3 overflow-x-auto">
              <DataTable className="min-w-[820px]">
                <thead>
                  <tr>
                    <th>Empresa</th>
                    <th>Por tipo de documento</th>
                    <th>XMLs</th>
                    <th>Sem XML</th>
                    <th>Valor</th>
                  </tr>
                </thead>
                <tbody>
                  {resumo.empresas.map((item) => (
                    <tr key={item.empresa.id}>
                      <td>
                        <div className="flex min-w-[250px] max-w-[360px] items-center gap-3">
                          <CadastroAvatar nome={item.empresa.razao_social} />
                          <div className="min-w-0">
                            <div className="truncate whitespace-nowrap text-[14.5px] font-semibold text-nexus-petrol" title={item.empresa.razao_social}>
                              {item.empresa.razao_social}
                            </div>
                            <div className="truncate text-xs text-muted-foreground">
                              {item.empresa.cnpj_mascarado} · {item.empresa.eh_filial ? 'Filial' : 'Matriz'}
                            </div>
                          </div>
                        </div>
                      </td>
                      <td>
                        <div className="flex max-w-[420px] flex-wrap gap-1.5">
                          {Object.entries(item.por_tipo).map(([tipoDoc, v]) => (
                            <span
                              key={tipoDoc}
                              className="inline-flex whitespace-nowrap rounded-full bg-muted px-2 py-0.5 text-[11px] font-semibold text-muted-foreground"
                            >
                              {rotuloTipoDoc(tipoDoc)}: {v.arquivos}
                              {v.sem_xml ? ` (+${v.sem_xml} sem XML)` : ''}
                            </span>
                          ))}
                          {Object.keys(item.por_tipo).length === 0 ? (
                            <span className="text-sm text-muted-foreground">
                              Nenhum documento na competência
                            </span>
                          ) : null}
                        </div>
                      </td>
                      <td className="font-semibold tabular-nums">{item.total_arquivos}</td>
                      <td className="tabular-nums">{item.sem_xml}</td>
                      <td className="whitespace-nowrap tabular-nums">{fmtMoeda(item.valor_total)}</td>
                    </tr>
                  ))}
                </tbody>
              </DataTable>
            </div>
          </section>

          {resumo.faltantes.length > 0 ? (
            <section className="nexus-card mt-6 p-5" aria-label="Documentos sem XML">
              <h2 className="flex items-center gap-2 text-base font-semibold text-destructive">
                <FileWarning className="h-4 w-4" aria-hidden />
                Autorizados sem XML (não entram no pacote)
              </h2>
              <ul className="mt-3 divide-y divide-border">
                {resumo.faltantes.slice(0, 30).map((faltante, index) => (
                  <li
                    key={`${faltante.tipo}-${faltante.numero}-${index}`}
                    className="flex flex-wrap items-baseline gap-x-3 py-2 text-sm"
                  >
                    <span className="font-semibold">
                      {rotuloTipoDoc(faltante.tipo)} nº {faltante.numero || '—'}
                    </span>
                    <span className="text-muted-foreground">
                      {faltante.empresa_nome} · {faltante.motivo}
                      {faltante.data ? ` · ${fmtData(faltante.data)}` : ''}
                      {faltante.valor ? ` · ${fmtMoeda(faltante.valor)}` : ''}
                    </span>
                  </li>
                ))}
              </ul>
              {resumo.faltantes.length > 30 ? (
                <p className="mt-2 text-[13px] text-muted-foreground">
                  E mais {resumo.faltantes.length - 30} no manifesto do pacote.
                </p>
              ) : null}
            </section>
          ) : null}
        </>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Exportar XMLs por período">
        <h2 className="text-base font-semibold text-nexus-petrol">
          Exportar XMLs por período
        </h2>
        <p className="mt-1 text-[13.5px] text-muted-foreground">
          Para pedidos avulsos do contador fora da competência. Mesmas
          regras: só produção/autorizado, cancelados separados, escopo da
          empresa do cabeçalho e registro no histórico.
        </p>
        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-4">
          <label className={labelClass}>
            Data inicial
            <input type="date" className={inputClass} value={inicio} onChange={(e) => setInicio(e.target.value)} />
          </label>
          <label className={labelClass}>
            Data final
            <input type="date" className={inputClass} value={fim} onChange={(e) => setFim(e.target.value)} />
          </label>
          <label className={labelClass}>
            Tipo de documento
            <select
              className={inputClass}
              value={tipo}
              onChange={(e) => setTipo(e.target.value as ContadorExportarXmlsParams['tipo'])}
            >
              <option value="todos">Todos (NF-e, CT-e e NFS-e)</option>
              <option value="nfe_saida">NF-e de saída</option>
              <option value="nfe_entrada">NF-e de entrada</option>
              <option value="cte">CT-e</option>
              <option value="nfse">NFS-e</option>
            </select>
          </label>
          <div className="flex items-end">
            <button
              type="button"
              disabled={exportando || !inicio || !fim}
              className="inline-flex w-full items-center justify-center gap-2 rounded-[10px] border border-border bg-card px-4 py-2 text-[14px] font-semibold disabled:opacity-60"
              onClick={() => void exportarXmls()}
            >
              <Download className="h-4 w-4" aria-hidden />
              {exportando ? 'Exportando…' : 'Exportar XMLs (ZIP)'}
            </button>
          </div>
        </div>
      </section>
    </div>
  );
};

export default ContadorPacotePage;
