import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { BookOpen, Download, KeyRound } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { CadastroAvatar } from '@/components/cadastros/CadastroResumo';
import {
  fiscalRedesenhoService,
  type CertificadoDigital,
  type LivrosRelatorios,
} from '@/services/api/fiscalRedesenho';
import { KpiCard, fmtData, fmtMoeda, mensagemErroApi } from '../estoque/shared';
import {
  ROTULO_SITUACAO_CERTIFICADO,
  SeletorCompetencia,
  StatusFiscalBadge,
  chaveResumida,
  competenciaAtual,
  competenciaLabel,
} from './fiscalShared';

/** Certificados digitais A1 por empresa, com alerta de vencimento. */
export function CertificadosDigitaisPage() {
  const [itens, setItens] = useState<CertificadoDigital[]>([]);
  const [resumo, setResumo] = useState<{
    total: number;
    validos: number;
    vencendo_30d: number;
    vencidos: number;
    sem_certificado: number;
  } | null>(null);
  const [erro, setErro] = useState('');

  useEffect(() => {
    fiscalRedesenhoService
      .certificados()
      .then((dados) => {
        setItens(dados.itens);
        setResumo(dados.resumo);
      })
      .catch((e) =>
        setErro(mensagemErroApi(e, 'Não foi possível carregar os certificados.')),
      );
  }, []);

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Certificado digital da empresa</h1>
      <p className="mt-1.5 max-w-[760px] text-[15.5px] text-muted-foreground">
        Certificado A1 de cada empresa do escopo, com validade e alerta de
        vencimento. O arquivo e a senha nunca são exibidos aqui — o cadastro
        fica na empresa.
      </p>
      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}
      {resumo ? (
        <section aria-label="Indicadores de certificados" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard icon={<KeyRound className="h-4 w-4" />} label="Empresas" value={String(resumo.total)} detail="no escopo selecionado" />
          <KpiCard icon={<KeyRound className="h-4 w-4" />} label="Válidos" value={String(resumo.validos)} detail="mais de 30 dias" tom="positivo" />
          <KpiCard icon={<KeyRound className="h-4 w-4" />} label="Vencendo em 30 dias" value={String(resumo.vencendo_30d)} detail="renovar antes de parar a emissão" tom={resumo.vencendo_30d > 0 ? 'alerta' : undefined} />
          <KpiCard icon={<KeyRound className="h-4 w-4" />} label="Vencidos / sem certificado" value={String(resumo.vencidos + resumo.sem_certificado)} detail="emissão bloqueada" tom={resumo.vencidos + resumo.sem_certificado > 0 ? 'erro' : undefined} />
        </section>
      ) : null}
      <section className="nexus-card mt-6 p-2 sm:p-4" aria-label="Lista de certificados">
        <div className="overflow-x-auto">
          <DataTable mobileMode="cards">
            <thead>
              <tr>
                <th>Empresa</th>
                <th>UF</th>
                <th>Ambiente</th>
                <th>Validade</th>
                <th className="text-right">Dias restantes</th>
                <th>Situação</th>
              </tr>
            </thead>
            <tbody>
              {itens.map((item) => (
                <tr key={item.id}>
                  <td>
                    <span className="flex items-center gap-2.5">
                      <CadastroAvatar nome={item.razao_social} />
                      <span>
                        <b className="block text-[14.5px]">{item.razao_social}</b>
                        <span className="block text-[12.5px] tabular-nums text-muted-foreground">
                          {item.cnpj}
                          {item.eh_filial ? ' · filial' : ''}
                        </span>
                      </span>
                    </span>
                  </td>
                  <td>{item.uf || '—'}</td>
                  <td>{item.ambiente || '—'}</td>
                  <td className="whitespace-nowrap tabular-nums">{fmtData(item.validade)}</td>
                  <td className="text-right font-bold tabular-nums">
                    {item.dias_para_vencer ?? '—'}
                  </td>
                  <td>
                    <StatusFiscalBadge
                      status={item.situacao}
                      label={ROTULO_SITUACAO_CERTIFICADO[item.situacao]}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </DataTable>
        </div>
      </section>
    </div>
  );
}

/** Livro de documentos do período + atalhos de apuração/SPED/contador. */
export function LivrosRelatoriosPage() {
  const navigate = useNavigate();
  const inicial = competenciaAtual();
  const [ano, setAno] = useState(inicial.ano);
  const [mes, setMes] = useState(inicial.mes);
  const [dados, setDados] = useState<LivrosRelatorios | null>(null);
  const [erro, setErro] = useState('');
  const [baixando, setBaixando] = useState(false);

  const carregar = useCallback(async () => {
    try {
      setDados(await fiscalRedesenhoService.livros(ano, mes));
      setErro('');
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível carregar o livro de documentos.'));
    }
  }, [ano, mes]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  return (
    <div className="w-full">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="nexus-heading-xl">Livros e Relatórios</h1>
          <p className="mt-1.5 max-w-[760px] text-[15.5px] text-muted-foreground">
            Livro de documentos do período (saídas, entradas, CT-e e MDF-e)
            no escopo de empresa selecionado, com exportação para o contador.
          </p>
        </div>
        <button
          type="button"
          className="inline-flex items-center gap-2 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
          disabled={baixando}
          onClick={() => {
            setBaixando(true);
            fiscalRedesenhoService
              .baixarLivroCsv(ano, mes)
              .catch((e) => setErro(mensagemErroApi(e, 'Não foi possível baixar o CSV.')))
              .finally(() => setBaixando(false));
          }}
        >
          <Download className="h-4 w-4" aria-hidden /> Baixar CSV
        </button>
      </div>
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
          {dados ? ` · ${dados.total_documentos} documento(s)` : ''}
        </p>
      </section>

      {dados ? (
        <section aria-label="Resumo por tipo de documento" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {dados.resumo.map((linha) => (
            <KpiCard
              key={linha.tipo}
              icon={<BookOpen className="h-4 w-4" />}
              label={linha.tipo}
              value={String(linha.quantidade)}
              detail={fmtMoeda(linha.valor)}
            />
          ))}
        </section>
      ) : null}

      <section aria-label="Relatórios relacionados" className="mt-6 flex flex-wrap gap-2">
        {[
          { rota: '/apuracao-fiscal', rotulo: 'Apuração ICMS/IPI/PIS/COFINS' },
          { rota: '/contabil/sped', rotulo: 'SPED e obrigações' },
          { rota: '/contador/pacote', rotulo: 'Pacote do contador' },
          { rota: '/fiscal/guias-difal-fcp', rotulo: 'Guias DIFAL/FCP' },
        ].map((atalho) => (
          <button
            key={atalho.rota}
            type="button"
            className="rounded-full border border-border bg-card px-3.5 py-1.5 text-[13px] font-semibold"
            onClick={() => navigate(atalho.rota)}
          >
            {atalho.rotulo} ›
          </button>
        ))}
      </section>

      <section className="nexus-card mt-4 p-2 sm:p-4" aria-label="Documentos do período">
        {dados && dados.documentos.length === 0 ? (
          <p className="p-4 text-[14px] text-muted-foreground">
            Nenhum documento fiscal nesta competência.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <DataTable mobileMode="cards">
              <thead>
                <tr>
                  <th>Documento</th>
                  <th>Data</th>
                  <th>Participante</th>
                  <th>Chave</th>
                  <th className="text-right">Valor</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {dados?.documentos.map((documento, indice) => (
                  <tr key={`${documento.chave}-${indice}`}>
                    <td>
                      <b className="block text-[14.5px]">
                        {documento.tipo} {documento.numero}
                        {documento.serie ? `/${documento.serie}` : ''}
                      </b>
                      <span className="block text-[12.5px] text-muted-foreground">
                        {documento.empresa}
                      </span>
                    </td>
                    <td className="whitespace-nowrap tabular-nums">{fmtData(documento.data)}</td>
                    <td className="max-w-[260px] truncate">{documento.participante}</td>
                    <td className="tabular-nums text-muted-foreground">
                      {chaveResumida(documento.chave)}
                    </td>
                    <td className="whitespace-nowrap text-right font-bold tabular-nums">
                      {fmtMoeda(documento.valor)}
                    </td>
                    <td className="text-[13px]">{documento.status}</td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </div>
        )}
      </section>
    </div>
  );
}
