import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  FileDown,
  FileText,
  ShieldAlert,
} from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { contabilOnda2Service } from '@/services/api/contabilOnda2';
import {
  TIPOS_OBRIGACAO_SPED,
  type ObrigacaoSped,
} from '@/types/contabilOnda2';
import {
  fmtData,
  inputClass,
  labelClass,
  mensagemErroApi,
} from '../estoque/shared';
import {
  SeletorCompetencia,
  StatusObrigacaoBadge,
  competenciaLabel,
  mascararCnpj,
} from './ContabilPainelPage';

/**
 * Obrigações SPED (Módulo 11) — criar, gerar o arquivo, validar
 * internamente, baixar e marcar entregue. A transmissão ao Fisco é do
 * contador (PVA/Receita); este módulo não transmite nada.
 */
const ObrigacoesSpedPage = () => {
  const agora = new Date();
  const [searchParams] = useSearchParams();
  const empresaFiltro = searchParams.get('empresa') || undefined;
  const [obrigacoes, setObrigacoes] = useState<ObrigacaoSped[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [acaoEmCurso, setAcaoEmCurso] = useState<string | null>(null);

  const [tipo, setTipo] = useState(TIPOS_OBRIGACAO_SPED[0].value);
  const [ano, setAno] = useState(agora.getFullYear());
  const [mes, setMes] = useState(agora.getMonth() + 1);
  const [criando, setCriando] = useState(false);

  const [selecionadaId, setSelecionadaId] = useState<number | null>(null);
  const [observacaoEntrega, setObservacaoEntrega] = useState('');

  const carregar = useCallback(async () => {
    setCarregando(true);
    try {
      setObrigacoes(await contabilOnda2Service.listObrigacoes(empresaFiltro));
      setErro('');
    } catch {
      setErro('Não foi possível carregar os arquivos fiscais do governo (SPED). Tente recarregar a página.');
    } finally {
      setCarregando(false);
    }
  }, [empresaFiltro]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const atualizarNaLista = (atualizada: ObrigacaoSped) => {
    setObrigacoes((atuais) =>
      atuais.map((item) => (item.id === atualizada.id ? atualizada : item)),
    );
    setSelecionadaId(atualizada.id);
  };

  const criar = async () => {
    setCriando(true);
    setAviso('');
    setErro('');
    try {
      const criada = await contabilOnda2Service.createObrigacao({ tipo, ano, mes });
      setAviso(
        `Arquivo ${criada.tipo_label} de ${competenciaLabel(criada.ano, criada.mes)} criado. Gere o arquivo para validar e baixar.`,
      );
      await carregar();
      setSelecionadaId(criada.id);
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível criar o arquivo fiscal do governo (SPED).'));
    } finally {
      setCriando(false);
    }
  };

  const executar = async (
    obrigacao: ObrigacaoSped,
    acao: 'gerar' | 'validar' | 'baixar' | 'entregar',
  ) => {
    setAcaoEmCurso(`${obrigacao.id}:${acao}`);
    setAviso('');
    setErro('');
    try {
      if (acao === 'gerar') {
        const atualizada = await contabilOnda2Service.gerarObrigacao(obrigacao.id);
        atualizarNaLista(atualizada);
        setAviso(
          `Arquivo de ${atualizada.tipo_label} gerado: ${atualizada.arquivo_nome ?? 'sem nome'} (${atualizada.linhas} linhas). Valide antes de enviar ao contador.`,
        );
      } else if (acao === 'validar') {
        const atualizada = await contabilOnda2Service.validarObrigacao(obrigacao.id);
        atualizarNaLista(atualizada);
        setAviso(
          atualizada.validacao?.ok
            ? `Validação interna de ${atualizada.tipo_label} sem erros. O contador ainda valida no PVA antes de transmitir.`
            : `Validação interna de ${atualizada.tipo_label} encontrou problemas — veja os erros abaixo.`,
        );
      } else if (acao === 'baixar') {
        await contabilOnda2Service.baixarObrigacao(
          obrigacao.id,
          obrigacao.arquivo_nome ?? undefined,
        );
        setSelecionadaId(obrigacao.id);
        setAviso(
          `Download de ${obrigacao.arquivo_nome ?? obrigacao.tipo_label} iniciado. Envie o arquivo ao contador para transmissão.`,
        );
      } else {
        const atualizada = await contabilOnda2Service.marcarEntregue(
          obrigacao.id,
          observacaoEntrega.trim(),
        );
        atualizarNaLista(atualizada);
        setObservacaoEntrega('');
        setAviso(
          `Arquivo ${atualizada.tipo_label} de ${competenciaLabel(atualizada.ano, atualizada.mes)} marcado como entregue.`,
        );
      }
    } catch (e) {
      setErro(
        mensagemErroApi(e, 'Não foi possível concluir a ação no arquivo fiscal do governo (SPED).'),
      );
    } finally {
      setAcaoEmCurso(null);
    }
  };

  const selecionada =
    obrigacoes.find((item) => item.id === selecionadaId) ?? null;
  const jaEntregue = (obrigacao: ObrigacaoSped) =>
    obrigacao.status.toUpperCase().includes('ENTREG');

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Arquivos fiscais do governo (SPED)</h1>
      <p className="mt-1.5 max-w-[880px] text-[15.5px] text-muted-foreground">
        Gere e valide internamente os arquivos fiscais do governo (SPED) da competência, baixe e
        entregue ao contador com o prazo controlado por arquivo.
      </p>

      <p className="mt-4 flex items-start gap-2 rounded-[12px] border border-border bg-warning-soft p-3.5 text-[14px] font-medium">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
        <span>
          A geração e a validação aqui são <strong>internas</strong>: o sistema
          não transmite nada ao Fisco. A transmissão é do contador, que valida o
          arquivo no PVA/Receita antes de enviar. Depois da transmissão, marque
          o arquivo como entregue nesta tela.
        </span>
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

      <section className="nexus-card mt-6 p-5" aria-label="Novo arquivo fiscal do governo (SPED)">
        <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
          <FileText className="h-4 w-4" /> Novo arquivo
        </h2>
        <div className="mt-4 flex flex-wrap items-end gap-4">
          <label className={labelClass}>
            Tipo de arquivo
            <select
              aria-label="Tipo de arquivo fiscal do governo (SPED)"
              className={`${inputClass} w-[320px]`}
              value={tipo}
              onChange={(e) => setTipo(e.target.value)}
            >
              {TIPOS_OBRIGACAO_SPED.map((opcao) => (
                <option key={opcao.value} value={opcao.value}>
                  {opcao.label}
                </option>
              ))}
            </select>
          </label>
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
            disabled={criando}
            className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
            onClick={() => void criar()}
          >
            {criando ? 'Criando…' : 'Criar arquivo'}
          </button>
        </div>
      </section>

      <section className="nexus-card mt-6 p-5" aria-label="Arquivos fiscais do governo (SPED) cadastrados">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">
          Obrigações cadastradas
        </h2>
        {carregando && obrigacoes.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            Carregando arquivos…
          </p>
        ) : obrigacoes.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            Nenhum arquivo fiscal do governo (SPED) cadastrado. Crie o primeiro acima, gere o
            arquivo e valide antes de enviar ao contador.
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <DataTable className="min-w-[1120px]">
              <thead>
                <tr>
                  <th>Arquivo / empresa</th>
                  <th>Competência</th>
                  <th>Prazo</th>
                  <th>Arquivo</th>
                  <th>Validação interna</th>
                  <th>Status</th>
                  <th>Ações</th>
                </tr>
              </thead>
              <tbody>
                {obrigacoes.map((obrigacao) => {
                  const ocupada = acaoEmCurso?.startsWith(`${obrigacao.id}:`);
                  return (
                    <tr
                      key={obrigacao.id}
                      className={`cursor-pointer ${
                        selecionadaId === obrigacao.id ? 'bg-muted/50' : ''
                      }`}
                      title={`Selecionar ${obrigacao.tipo_label}`}
                      onClick={() => setSelecionadaId(obrigacao.id)}
                    >
                      <td>
                        <div className="font-semibold leading-snug">
                          {obrigacao.tipo_label}
                        </div>
                        <div className="mt-0.5 text-xs text-muted-foreground">
                          {obrigacao.empresa_nome}
                          {obrigacao.empresa_cnpj
                            ? ` · CNPJ ${mascararCnpj(obrigacao.empresa_cnpj)}`
                            : ''}
                        </div>
                      </td>
                      <td className="tabular-nums">
                        {obrigacao.competencia ||
                          competenciaLabel(obrigacao.ano, obrigacao.mes)}
                      </td>
                      <td className="tabular-nums">{fmtData(obrigacao.prazo)}</td>
                      <td>
                        {obrigacao.arquivo_nome ? (
                          <>
                            <div className="font-mono text-xs">
                              {obrigacao.arquivo_nome}
                            </div>
                            <div className="text-xs tabular-nums text-muted-foreground">
                              {obrigacao.linhas} linhas
                              {obrigacao.gerado_em
                                ? ` · gerado em ${fmtData(obrigacao.gerado_em)}`
                                : ''}
                            </div>
                          </>
                        ) : (
                          <span className="text-muted-foreground">
                            Ainda não gerado
                          </span>
                        )}
                      </td>
                      <td>
                        {obrigacao.validacao ? (
                          obrigacao.validacao.ok ? (
                            <span className="inline-flex items-center gap-1 font-medium text-success">
                              <CheckCircle2 className="h-3.5 w-3.5" /> Sem erros
                              {obrigacao.validacao.avisos.length > 0
                                ? ` · ${obrigacao.validacao.avisos.length} aviso(s)`
                                : ''}
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 font-medium text-destructive">
                              <AlertTriangle className="h-3.5 w-3.5" />{' '}
                              {obrigacao.validacao.erros.length} erro(s)
                            </span>
                          )
                        ) : (
                          <span className="text-muted-foreground">
                            Não validado
                          </span>
                        )}
                      </td>
                      <td>
                        <StatusObrigacaoBadge
                          status={obrigacao.status}
                          label={obrigacao.status_label}
                        />
                      </td>
                      <td>
                        <div className="flex flex-wrap gap-1.5">
                          <button
                            type="button"
                            disabled={ocupada}
                            className="rounded-[8px] border border-border bg-card px-2.5 py-1 text-[12.5px] font-semibold disabled:opacity-60"
                            onClick={(e) => {
                              e.stopPropagation();
                              void executar(obrigacao, 'gerar');
                            }}
                          >
                            {acaoEmCurso === `${obrigacao.id}:gerar`
                              ? 'Gerando…'
                              : 'Gerar arquivo'}
                          </button>
                          <button
                            type="button"
                            disabled={ocupada || !obrigacao.arquivo_nome}
                            className="rounded-[8px] border border-border bg-card px-2.5 py-1 text-[12.5px] font-semibold disabled:opacity-60"
                            onClick={(e) => {
                              e.stopPropagation();
                              void executar(obrigacao, 'validar');
                            }}
                          >
                            {acaoEmCurso === `${obrigacao.id}:validar`
                              ? 'Validando…'
                              : 'Validar'}
                          </button>
                          <button
                            type="button"
                            disabled={ocupada || !obrigacao.arquivo_nome}
                            className="rounded-[8px] border border-border bg-card px-2.5 py-1 text-[12.5px] font-semibold disabled:opacity-60"
                            onClick={(e) => {
                              e.stopPropagation();
                              void executar(obrigacao, 'baixar');
                            }}
                          >
                            <span className="inline-flex items-center gap-1">
                              <FileDown className="h-3.5 w-3.5" aria-hidden />
                              Baixar
                            </span>
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </DataTable>
          </div>
        )}
      </section>

      {selecionada ? (
        <section className="nexus-card mt-6 p-5" aria-label="Detalhe do arquivo selecionado">
          <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
            <FileText className="h-4 w-4" /> {selecionada.tipo_label} —{' '}
            {selecionada.competencia ||
              competenciaLabel(selecionada.ano, selecionada.mes)}
          </h2>
          <div className="mt-3 grid gap-3 text-[13.5px] sm:grid-cols-2 xl:grid-cols-4">
            <div>
              <span className="text-muted-foreground">Empresa: </span>
              <strong>{selecionada.empresa_nome}</strong>
              {selecionada.empresa_cnpj
                ? ` · CNPJ ${mascararCnpj(selecionada.empresa_cnpj)}`
                : ''}
            </div>
            <div>
              <span className="text-muted-foreground">Prazo: </span>
              <strong className="tabular-nums">{fmtData(selecionada.prazo)}</strong>
            </div>
            <div>
              <span className="text-muted-foreground">Arquivo: </span>
              <strong className="font-mono text-xs">
                {selecionada.arquivo_nome ?? 'ainda não gerado'}
              </strong>
            </div>
            <div>
              <span className="text-muted-foreground">Hash: </span>
              <strong className="break-all font-mono text-xs" title={selecionada.hash_arquivo ?? undefined}>
                {selecionada.hash_arquivo
                  ? `${selecionada.hash_arquivo.slice(0, 16)}…`
                  : '—'}
              </strong>
            </div>
          </div>

          {selecionada.validacao ? (
            <div className="mt-4">
              <h3 className="text-[13px] font-semibold text-nexus-ink">
                Validação interna
              </h3>
              {selecionada.validacao.ok &&
              selecionada.validacao.erros.length === 0 ? (
                <p className="mt-1 flex items-center gap-2 text-[13.5px] text-success">
                  <CheckCircle2 className="h-4 w-4" /> Sem erros na validação
                  interna. A validação oficial é no PVA, pelo contador.
                </p>
              ) : null}
              {selecionada.validacao.erros.length > 0 ? (
                <ul className="mt-2 space-y-1">
                  {selecionada.validacao.erros.map((erroValidacao, index) => (
                    <li
                      key={`erro-${index}`}
                      className="flex items-start gap-2 rounded-[8px] bg-destructive-soft px-3 py-2 text-[13.5px] text-destructive-soft-foreground"
                    >
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                      {erroValidacao}
                    </li>
                  ))}
                </ul>
              ) : null}
              {selecionada.validacao.avisos.length > 0 ? (
                <ul className="mt-2 space-y-1">
                  {selecionada.validacao.avisos.map((avisoValidacao, index) => (
                    <li
                      key={`aviso-${index}`}
                      className="flex items-start gap-2 rounded-[8px] bg-warning-soft px-3 py-2 text-[13.5px] text-warning-soft-foreground"
                    >
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                      {avisoValidacao}
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          ) : (
            <p className="mt-4 text-[13.5px] text-muted-foreground">
              Arquivo ainda não validado internamente. Gere o arquivo e clique
              em Validar.
            </p>
          )}

          {selecionada.observacao ? (
            <p className="mt-4 text-[13.5px]">
              <span className="text-muted-foreground">Observação: </span>
              {selecionada.observacao}
            </p>
          ) : null}

          {!jaEntregue(selecionada) ? (
            <div className="mt-5 grid items-end gap-3 sm:grid-cols-[1fr_auto]">
              <label className={labelClass}>
                Observação da entrega (opcional)
                <input
                  aria-label="Observação da entrega do arquivo"
                  className={inputClass}
                  placeholder="Ex.: transmitido pelo contador, recibo arquivado"
                  value={observacaoEntrega}
                  onChange={(e) => setObservacaoEntrega(e.target.value)}
                />
              </label>
              <button
                type="button"
                disabled={acaoEmCurso !== null}
                className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
                onClick={() => void executar(selecionada, 'entregar')}
              >
                {acaoEmCurso === `${selecionada.id}:entregar`
                  ? 'Marcando…'
                  : 'Marcar como entregue'}
              </button>
            </div>
          ) : (
            <p className="mt-5 flex items-center gap-2 text-[14px] font-medium text-success">
              <CheckCircle2 className="h-4 w-4" /> Arquivo marcado como
              entregue.
            </p>
          )}
        </section>
      ) : null}
    </div>
  );
};

export default ObrigacoesSpedPage;
