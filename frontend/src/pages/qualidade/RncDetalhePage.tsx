import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, ClipboardList, PackageCheck } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { rncRmaService } from '@/services/api/rncRma';
import type { RegistroNaoConformidade } from '@/types/rncRma';
import {
  fmtData,
  fmtQtd,
  inputClass,
  labelClass,
  mensagemErroApi,
} from '../estoque/shared';
import { SeveridadeBadge, StatusQualidadeBadge } from './RncRmaPage';

const RncDetalhePage = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const [rnc, setRnc] = useState<RegistroNaoConformidade | null>(null);
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [salvando, setSalvando] = useState(false);

  const [novoStatus, setNovoStatus] = useState('EM_ANALISE');
  const [disposicao, setDisposicao] = useState('TROCA');
  const [causaRaiz, setCausaRaiz] = useState('');
  const [acaoTipo, setAcaoTipo] = useState('CORRETIVA');
  const [acaoDescricao, setAcaoDescricao] = useState('');
  const [acaoResponsavel, setAcaoResponsavel] = useState('');
  const [acaoPrazo, setAcaoPrazo] = useState('');
  const [rmaTipo, setRmaTipo] = useState('TROCA_CLIENTE');
  const [rmaValidade, setRmaValidade] = useState('');

  const carregar = useCallback(async () => {
    if (!id) return;
    try {
      setRnc(await rncRmaService.getRnc(Number(id)));
      setErro('');
    } catch {
      setErro('Não foi possível carregar o problema de qualidade.');
    }
  }, [id]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const executar = async (fn: () => Promise<RegistroNaoConformidade>, mensagem: string) => {
    setSalvando(true);
    setAviso('');
    try {
      setRnc(await fn());
      setAviso(mensagem);
      setErro('');
    } catch (e) {
      setErro(mensagemErroApi(e, 'Operação recusada. Confira os dados.'));
    } finally {
      setSalvando(false);
    }
  };

  if (!rnc) {
    return (
      <div className="w-full">
        <Link to="/qualidade/rnc" className="inline-flex items-center gap-1 text-[13px] font-semibold text-nexus-petrol">
          <ArrowLeft className="h-4 w-4" /> Voltar para Problemas de qualidade e devoluções
        </Link>
        {erro ? (
          <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
            {erro}
          </p>
        ) : (
          <p className="mt-4 text-[14px] text-muted-foreground">Carregando problema de qualidade…</p>
        )}
      </div>
    );
  }

  const encerrado = rnc.status === 'CONCLUIDA' || rnc.status === 'CANCELADA';
  const vinculos = [
    rnc.pedido_venda_numero ? `Pedido ${rnc.pedido_venda_numero}` : '',
    rnc.nfe_saida_numero ? `NF-e saída ${rnc.nfe_saida_numero}` : '',
    rnc.nfe_entrada_numero ? `NF-e entrada ${rnc.nfe_entrada_numero}` : '',
    rnc.expedicao_codigo ? `Expedição ${rnc.expedicao_codigo}` : '',
    rnc.canhoto ? `Canhoto #${rnc.canhoto}` : '',
    rnc.certificado_numero ? `Certificado ${rnc.certificado_numero}` : '',
    rnc.corrida_numero ? `Corrida ${rnc.corrida_numero}` : '',
  ].filter(Boolean);

  return (
    <div className="w-full">
      <Link to="/qualidade/rnc" className="inline-flex items-center gap-1 text-[13px] font-semibold text-nexus-petrol">
        <ArrowLeft className="h-4 w-4" /> Voltar para Problemas de qualidade e devoluções
      </Link>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <h1 className="nexus-heading-xl">
          {rnc.numero} — {rnc.titulo}
        </h1>
        <StatusQualidadeBadge status={rnc.status} label={rnc.status_label} />
        <SeveridadeBadge severidade={rnc.severidade} label={rnc.severidade_label} />
      </div>
      <p className="mt-1.5 max-w-[880px] text-[15px] text-muted-foreground">
        {rnc.origem_label}
        {rnc.cliente_nome || rnc.fornecedor_nome
          ? `: ${rnc.cliente_nome || rnc.fornecedor_nome}`
          : ''}{' '}
        · {rnc.produto_codigo} — {rnc.produto_descricao} ·{' '}
        {fmtQtd(rnc.quantidade_afetada)} afetadas · {rnc.motivo_label} · disposição:{' '}
        {rnc.disposicao_label}
        {rnc.prazo_resolucao ? ` · prazo ${fmtData(rnc.prazo_resolucao)}` : ''}
        {rnc.atrasado ? ' (atrasado)' : ''}
      </p>
      {vinculos.length > 0 ? (
        <p className="mt-1 text-[13px] text-muted-foreground">
          Rastreabilidade: {vinculos.join(' · ')}
        </p>
      ) : null}
      {rnc.descricao ? (
        <p className="mt-3 max-w-[880px] text-[14px]">{rnc.descricao}</p>
      ) : null}
      {rnc.causa_raiz ? (
        <p className="mt-2 max-w-[880px] text-[14px]">
          <span className="font-semibold">Causa raiz:</span> {rnc.causa_raiz}
        </p>
      ) : null}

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

      {!encerrado ? (
        <section className="nexus-card mt-6 p-5" aria-label="Tratativa do problema de qualidade">
          <h2 className="font-display text-base font-semibold text-nexus-petrol">
            Tratativa
          </h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            <label className={labelClass}>
              Mudar status
              <select
                aria-label="Novo status do problema de qualidade"
                className={inputClass}
                value={novoStatus}
                onChange={(e) => setNovoStatus(e.target.value)}
              >
                <option value="EM_ANALISE">Em análise</option>
                <option value="AGUARDANDO_CLIENTE">Aguardando cliente</option>
                <option value="AGUARDANDO_FORNECEDOR">Aguardando fornecedor</option>
                <option value="EM_CORRECAO">Em correção</option>
              </select>
            </label>
            <label className={labelClass}>
              Disposição para concluir
              <select
                aria-label="Disposição do problema de qualidade"
                className={inputClass}
                value={disposicao}
                onChange={(e) => setDisposicao(e.target.value)}
              >
                <option value="RETRABALHO">Retrabalho</option>
                <option value="DEVOLUCAO">Devolução</option>
                <option value="TROCA">Troca</option>
                <option value="ACEITE_CONCESSAO">Aceite com concessão</option>
                <option value="DESCARTE">Descarte</option>
                <option value="SEM_ACAO">Sem ação (improcedente)</option>
              </select>
            </label>
            <label className={labelClass}>
              Causa raiz
              <input
                aria-label="Causa raiz do problema de qualidade"
                className={inputClass}
                value={causaRaiz}
                onChange={(e) => setCausaRaiz(e.target.value)}
              />
            </label>
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            <button
              type="button"
              disabled={salvando}
              className="rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold disabled:opacity-60"
              onClick={() =>
                void executar(
                  () => rncRmaService.mudarStatusRnc(rnc.id, novoStatus),
                  'Status atualizado.',
                )
              }
            >
              Atualizar status
            </button>
            <button
              type="button"
              disabled={salvando}
              className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
              onClick={() =>
                void executar(
                  () =>
                    rncRmaService.concluirRnc(rnc.id, {
                      disposicao,
                      causa_raiz: causaRaiz.trim() || undefined,
                    }),
                  'Problema de qualidade concluído.',
                )
              }
            >
              Concluir problema de qualidade
            </button>
            <button
              type="button"
              disabled={salvando}
              className="rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold text-destructive disabled:opacity-60"
              onClick={() =>
                void executar(
                  () => rncRmaService.cancelarRnc(rnc.id, 'Cancelado na tela do problema de qualidade'),
                  'Problema de qualidade cancelado.',
                )
              }
            >
              Cancelar problema de qualidade
            </button>
          </div>
          <p className="mt-3 text-[13px] text-muted-foreground">
            Concluir exige disposição definida, plano de ação sem itens abertos e
            nenhuma ação não eficaz sem uma nova ação eficaz depois dela.
          </p>
        </section>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Plano de ação">
        <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
          <ClipboardList className="h-4 w-4" /> Plano de ação
        </h2>
        {rnc.acoes.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            Nenhuma ação registrada ainda.
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <DataTable className="min-w-[900px]">
              <thead>
                <tr>
                  <th>Ação</th>
                  <th>Responsável / prazo</th>
                  <th>Status</th>
                  <th>Eficácia</th>
                  <th>Operações</th>
                </tr>
              </thead>
              <tbody>
                {rnc.acoes.map((acao) => (
                  <tr key={acao.id}>
                    <td>
                      <div className="font-medium">{acao.descricao}</div>
                      <div className="text-xs text-muted-foreground">{acao.tipo_label}</div>
                    </td>
                    <td className="tabular-nums">
                      {acao.responsavel || '—'}
                      <div className={`text-xs ${acao.vencida ? 'font-semibold text-destructive' : 'text-muted-foreground'}`}>
                        {fmtData(acao.prazo)}
                        {acao.vencida ? ' · vencida' : ''}
                      </div>
                    </td>
                    <td>
                      <StatusQualidadeBadge status={acao.status} label={acao.status_label} />
                    </td>
                    <td>
                      <div className="font-medium">{acao.eficacia_label}</div>
                      {acao.verificada_por_nome ? (
                        <div className="text-xs text-muted-foreground">
                          por {acao.verificada_por_nome}
                        </div>
                      ) : null}
                    </td>
                    <td>
                      <div className="flex flex-wrap gap-1.5">
                        {acao.status === 'ABERTA' || acao.status === 'EM_ANDAMENTO' ? (
                          <>
                            <button
                              type="button"
                              disabled={salvando}
                              className="rounded-[8px] border border-border px-2.5 py-1 text-[12.5px] font-semibold disabled:opacity-60"
                              onClick={() =>
                                void executar(async () => {
                                  await rncRmaService.concluirAcao(acao.id);
                                  return rncRmaService.getRnc(rnc.id);
                                }, 'Ação concluída.')
                              }
                            >
                              Concluir
                            </button>
                            <button
                              type="button"
                              disabled={salvando}
                              className="rounded-[8px] border border-border px-2.5 py-1 text-[12.5px] font-semibold text-destructive disabled:opacity-60"
                              onClick={() =>
                                void executar(async () => {
                                  await rncRmaService.cancelarAcao(acao.id);
                                  return rncRmaService.getRnc(rnc.id);
                                }, 'Ação cancelada.')
                              }
                            >
                              Cancelar
                            </button>
                          </>
                        ) : null}
                        {acao.status === 'CONCLUIDA' && acao.eficacia === 'PENDENTE' ? (
                          <>
                            <button
                              type="button"
                              disabled={salvando}
                              className="rounded-[8px] border border-border px-2.5 py-1 text-[12.5px] font-semibold disabled:opacity-60"
                              onClick={() =>
                                void executar(async () => {
                                  await rncRmaService.verificarEficacia(acao.id, 'EFICAZ');
                                  return rncRmaService.getRnc(rnc.id);
                                }, 'Eficácia registrada: eficaz.')
                              }
                            >
                              Eficaz
                            </button>
                            <button
                              type="button"
                              disabled={salvando}
                              className="rounded-[8px] border border-border px-2.5 py-1 text-[12.5px] font-semibold text-destructive disabled:opacity-60"
                              onClick={() =>
                                void executar(async () => {
                                  await rncRmaService.verificarEficacia(acao.id, 'NAO_EFICAZ');
                                  return rncRmaService.getRnc(rnc.id);
                                }, 'Eficácia registrada: não eficaz. Abra nova ação.')
                              }
                            >
                              Não eficaz
                            </button>
                          </>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </div>
        )}
        {!encerrado ? (
          <div className="mt-4 grid gap-4 sm:grid-cols-4">
            <label className={labelClass}>
              Tipo da ação
              <select
                aria-label="Tipo da ação corretiva"
                className={inputClass}
                value={acaoTipo}
                onChange={(e) => setAcaoTipo(e.target.value)}
              >
                <option value="CONTENCAO">Contenção</option>
                <option value="CORRETIVA">Corretiva</option>
                <option value="PREVENTIVA">Preventiva</option>
              </select>
            </label>
            <label className={`${labelClass} sm:col-span-2`}>
              Descrição da ação
              <input
                aria-label="Descrição da ação corretiva"
                className={inputClass}
                value={acaoDescricao}
                onChange={(e) => setAcaoDescricao(e.target.value)}
              />
            </label>
            <label className={labelClass}>
              Prazo da ação
              <input
                aria-label="Prazo da ação corretiva"
                type="date"
                className={inputClass}
                value={acaoPrazo}
                onChange={(e) => setAcaoPrazo(e.target.value)}
              />
            </label>
            <label className={labelClass}>
              Responsável da ação
              <input
                aria-label="Responsável da ação corretiva"
                className={inputClass}
                value={acaoResponsavel}
                onChange={(e) => setAcaoResponsavel(e.target.value)}
              />
            </label>
            <div className="flex items-end">
              <button
                type="button"
                disabled={salvando || !acaoDescricao.trim()}
                className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
                onClick={() =>
                  void executar(
                    () =>
                      rncRmaService.criarAcao(rnc.id, {
                        tipo: acaoTipo,
                        descricao: acaoDescricao.trim(),
                        responsavel: acaoResponsavel.trim(),
                        prazo: acaoPrazo || null,
                      }),
                    'Ação registrada no plano.',
                  ).then(() => setAcaoDescricao(''))
                }
              >
                Adicionar ação
              </button>
            </div>
          </div>
        ) : null}
      </section>

      {!encerrado ? (
        <section className="nexus-card mt-6 p-5" aria-label="Autorizar devolução">
          <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
            <PackageCheck className="h-4 w-4" /> Autorizar devolução/troca
          </h2>
          <p className="mt-1 text-[13px] text-muted-foreground">
            A devolução/troca herda cliente, fornecedor, pedido e a quantidade afetada deste problema de qualidade.
            O material recebido entra em quarentena e só sai após inspeção.
          </p>
          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            <label className={labelClass}>
              Tipo de devolução/troca
              <select
                aria-label="Tipo de devolução/troca"
                className={inputClass}
                value={rmaTipo}
                onChange={(e) => setRmaTipo(e.target.value)}
              >
                <option value="DEVOLUCAO_CLIENTE">Devolução do cliente</option>
                <option value="TROCA_CLIENTE">Troca para o cliente</option>
                <option value="GARANTIA_FORNECEDOR">Garantia do fornecedor</option>
                <option value="DEVOLUCAO_FORNECEDOR">Devolução ao fornecedor</option>
              </select>
            </label>
            <label className={labelClass}>
              Validade da autorização
              <input
                aria-label="Validade da autorização da devolução/troca"
                type="date"
                className={inputClass}
                value={rmaValidade}
                onChange={(e) => setRmaValidade(e.target.value)}
              />
            </label>
            <div className="flex items-end">
              <button
                type="button"
                disabled={salvando}
                className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
                onClick={async () => {
                  setSalvando(true);
                  try {
                    const rma = await rncRmaService.autorizarRmaDeRnc(rnc.id, {
                      tipo: rmaTipo,
                      validade_autorizacao: rmaValidade || null,
                    });
                    navigate(`/qualidade/rma/${rma.id}`);
                  } catch (e) {
                    setErro(mensagemErroApi(e, 'Não foi possível autorizar a devolução/troca.'));
                  } finally {
                    setSalvando(false);
                  }
                }}
              >
                Autorizar devolução/troca
              </button>
            </div>
          </div>
        </section>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Histórico do problema de qualidade">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">
          Histórico (auditoria)
        </h2>
        {rnc.eventos.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">Sem eventos.</p>
        ) : (
          <ul className="mt-3 divide-y divide-border">
            {rnc.eventos.map((evento) => (
              <li key={evento.id} className="py-2.5 text-[13.5px]">
                <span className="font-mono font-semibold">{evento.tipo}</span>{' '}
                <span>{evento.descricao}</span>
                <span className="text-muted-foreground">
                  {' '}
                  · {evento.registrado_por_nome || 'sistema'} ·{' '}
                  {fmtData(evento.registrado_em)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
};

export default RncDetalhePage;
