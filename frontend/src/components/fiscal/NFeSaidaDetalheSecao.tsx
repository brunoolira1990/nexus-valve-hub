import { useEffect, useMemo, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { DedicatedSection } from '@/components/pattern/DedicatedSection';
import { AtendimentoOperacionalResumo } from '@/components/comercial/AtendimentoOperacionalResumo';
import { NFeChecklistHomologacaoSecao } from '@/components/fiscal/NFeChecklistHomologacaoSecao';
import { NFeReformaTributariaResumo } from '@/components/fiscal/NFeReformaTributariaResumo';
import { formatDateBr } from '@/lib/dateBr';
import {
  formatAmbienteNfe,
  formatCurrencyBRL,
  formatNfeTituloListagem,
  formatStatusNfe,
} from '@/lib/nfeSaidaApresentacaoFormat';
import { getNfeFiscalSummaryBadge } from '@/lib/nfeSaidaListagemCompacta';
import { formatDateTimeBr, nfePodeDescartarRascunho } from '@/lib/nfeSaidaUi';
import { GerarContasReceberNfeSecao } from '@/components/fiscal/GerarContasReceberNfeSecao';
import { NFeSaidaGuiasDifalSecao } from '@/components/fiscal/NFeSaidaGuiasDifalSecao';
import { NFeConsultaSefazSecao } from '@/components/fiscal/NFeConsultaSefazSecao';
import { NFeCartaCorrecaoSecao } from '@/components/fiscal/NFeCartaCorrecaoSecao';
import { NFeCancelamentoSecao } from '@/components/fiscal/NFeCancelamentoModal';
import { NFeInutilizacaoPanel } from '@/components/fiscal/NFeInutilizacaoModal';
import { NFeEnvioDanfeXmlSecao } from '@/components/fiscal/NFeEnvioDanfeXmlSecao';
import { buildCartaCorrecaoContextoFromNfe } from '@/lib/nfeCartaCorrecaoPreview';
import { NFeFinanceiroAcoes } from '@/components/fiscal/NFeFinanceiroAcoes';
import { NFeSaidaAcoesGruposPanel } from '@/components/fiscal/NFeSaidaAcoesGruposPanel';
import { toast } from 'sonner';
import { PopupBlockedError } from '@/lib/downloadBlobFile';
import {
  obterMatrizAcoesNfeSaida,
  resolverContextoNfeSaida,
  deveUsarDanfeAutorizado,
} from '@/lib/nfeSaidaAcoesMatriz';
import { isCanceladaNfe } from '@/lib/nfeSaidaAcoesMatriz';
import { nfeSaidasService, type NFeChecklistHomologacaoResponse } from '@/services/api/fiscal';
import { apiErrorMessage } from '@/services/api/config';
import type { NFeSaida } from '@/types';

type Props = {
  nfeId: number | null;
  open: boolean;
  onClose: () => void;
  onOpenConferencia?: (nfe: NFeSaida) => void;
};

export function NFeSaidaDetalheSecao({ nfeId, open, onClose, onOpenConferencia }: Props) {
  const navigate = useNavigate();
  const [nfe, setNfe] = useState<NFeSaida | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [danfeLoading, setDanfeLoading] = useState(false);
  const [baixarDanfeLoading, setBaixarDanfeLoading] = useState(false);
  const [checklistOpen, setChecklistOpen] = useState(false);
  const [checklistBadge, setChecklistBadge] = useState<
    'aprovado' | 'aprovado_com_alertas' | 'bloqueado' | null
  >(null);
  const [gerarCrOpen, setGerarCrOpen] = useState(false);
  const [consultaSefazOpen, setConsultaSefazOpen] = useState(false);
  const [cartaCorrecaoOpen, setCartaCorrecaoOpen] = useState(false);
  const [cancelamentoOpen, setCancelamentoOpen] = useState(false);
  const [inutilizacaoOpen, setInutilizacaoOpen] = useState(false);
  const [envioEmailOpen, setEnvioEmailOpen] = useState(false);

  useEffect(() => {
    if (!open || !nfeId) {
      setChecklistBadge(null);
    }
  }, [open, nfeId]);

  useEffect(() => {
    if (!open || !nfeId) {
      setNfe(null);
      setError(null);
      return;
    }
    setLoading(true);
    setError(null);
    void nfeSaidasService
      .getById(nfeId)
      .then(setNfe)
      .catch((e) => {
        setNfe(null);
        setError(apiErrorMessage(e));
      })
      .finally(() => setLoading(false));
  }, [open, nfeId]);

  const visualizarDanfe = async () => {
    if (!nfe?.id || danfeLoading || baixarDanfeLoading) return;
    setDanfeLoading(true);
    try {
      if (deveUsarDanfeAutorizado(contextoAcao)) {
        await nfeSaidasService.visualizarDanfeAutorizado(nfe.id);
        return;
      }
      await nfeSaidasService.visualizarDanfePreview(nfe.id);
    } catch (e) {
      if (e instanceof PopupBlockedError) {
        toast.error(e.message);
        return;
      }
      toast.error(apiErrorMessage(e, { fallback: 'Não foi possível visualizar o DANFE.' }));
    } finally {
      setDanfeLoading(false);
    }
  };

  const baixarDanfe = async () => {
    if (!nfe?.id || danfeLoading || baixarDanfeLoading) return;
    setBaixarDanfeLoading(true);
    try {
      if (deveUsarDanfeAutorizado(contextoAcao)) {
        await nfeSaidasService.baixarDanfeAutorizado(nfe.id);
        return;
      }
      await nfeSaidasService.baixarDanfePreview(nfe.id);
    } catch (e) {
      toast.error(apiErrorMessage(e, { fallback: 'Não foi possível baixar o DANFE.' }));
    } finally {
      setBaixarDanfeLoading(false);
    }
  };

  const baixarXml = async () => {
    if (!nfe?.id) return;
    const cancelada = isCanceladaNfe(nfe.status);
    const temXmlAutorizado = Boolean(
      contextoAcao.temXmlAutorizado || nfe.resumo_emissao_sefaz?.tem_xml_autorizado,
    );
    if (
      temXmlAutorizado &&
      (contextoAcao.autorizadaHomolog || contextoAcao.autorizadaProducao || cancelada)
    ) {
      try {
        await nfeSaidasService.downloadXmlAutorizado(nfe.id);
      } catch (e) {
        toast.error(apiErrorMessage(e, { fallback: 'Não foi possível baixar o XML autorizado.' }));
      }
      return;
    }
    try {
      const data = await nfeSaidasService.previewXmlPreliminar(nfe.id);
      const blob = new Blob([data.xml || ''], { type: 'application/xml' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `nfe-${nfe.id}-preliminar.xml`;
      a.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (e) {
      toast.error(apiErrorMessage(e, { fallback: 'Não foi possível baixar o XML.' }));
    }
  };

  const abrirConferencia = () => {
    if (!nfe) return;
    if (onOpenConferencia) onOpenConferencia(nfe);
    else navigate(`/nfe-saida?nfe=${nfe.id}`);
  };

  const ap = nfe?.apresentacao;
  const sefaz = nfe?.resumo_emissao_sefaz;
  const detalheTitulo =
    (nfe?.listagem_resumo?.titulo && formatNfeTituloListagem(nfe)) ||
    ap?.titulo_exibicao ||
    (nfe ? formatNfeTituloListagem(nfe) : 'NF-e Saída');
  const detalheSubtitulo = ap?.subtitulo_exibicao || nfe?.listagem_resumo?.subtitulo || '';
  const fiscalResumo = nfe
    ? getNfeFiscalSummaryBadge(nfe.listagem_resumo, {
        status: nfe.status,
        status_emissao_sefaz:
          nfe.status_emissao_sefaz || nfe.resumo_emissao_sefaz?.status_emissao_sefaz,
      })
    : null;

  const descartePerm = nfe
    ? nfePodeDescartarRascunho({
        status: nfe.status,
        status_emissao_sefaz: nfe.status_emissao_sefaz || nfe.resumo_emissao_sefaz?.status_emissao_sefaz,
        protocolo_autorizacao: ap?.protocolo_autorizacao || sefaz?.nfe?.protocolo,
        cstat_autorizacao: sefaz?.nfe?.cstat,
      })
    : { pode: false, motivo: '' };

  const contextoAcao = useMemo(() => {
    if (!nfe) {
      return resolverContextoNfeSaida({});
    }
    return resolverContextoNfeSaida(
      {
        status: nfe.status,
        status_emissao_sefaz: nfe.status_emissao_sefaz,
        resumo_emissao_sefaz: nfe.resumo_emissao_sefaz,
        ambiente_emissao: ap?.ambiente_emissao || sefaz?.ambiente_emissao,
        chave_acesso: ap?.chave_acesso,
        tem_xml_autorizado: sefaz?.tem_xml_autorizado,
      },
      sefaz ?? undefined,
    );
  }, [nfe, ap, sefaz]);

  const matrizAcoes = useMemo(
    () =>
      obterMatrizAcoesNfeSaida(contextoAcao, {
        podeDescartar: descartePerm.pode,
        podeValidar: !contextoAcao.autorizadaHomolog && !contextoAcao.autorizadaProducao,
        podeEmitirProducao: false,
      }),
    [contextoAcao, descartePerm.pode],
  );

  const handleChecklistResult = (res: NFeChecklistHomologacaoResponse) => {
    if (res.status === 'bloqueado') {
      setChecklistBadge('bloqueado');
    } else if (res.status === 'aprovado_com_alertas' || res.status === 'alerta') {
      setChecklistBadge('aprovado_com_alertas');
    } else {
      setChecklistBadge('aprovado');
    }
  };

  const checklistBadgeLabel =
    checklistBadge === 'bloqueado'
      ? 'Pré-homologação bloqueada'
      : checklistBadge === 'aprovado_com_alertas'
        ? 'Pré-homologação validada'
        : checklistBadge === 'aprovado'
          ? 'Checklist aprovado'
          : null;

  const checklistBadgeClass =
    checklistBadge === 'bloqueado'
      ? 'erp-badge-danger'
      : checklistBadge === 'aprovado_com_alertas'
        ? 'erp-badge-warning'
        : 'erp-badge-success';

  if (!open) return null;

  const subPaginaAberta =
    cartaCorrecaoOpen || cancelamentoOpen || checklistOpen || gerarCrOpen ||
    consultaSefazOpen || inutilizacaoOpen || envioEmailOpen;
  return (
    <div>
      {!subPaginaAberta ? (
      <DedicatedSection title={detalheTitulo} closeLabel="Voltar para NF-e de saída" onClose={onClose}>
          <div>
            <div>
              {detalheSubtitulo ? (
                <p className="text-xs text-muted-foreground mt-1">{detalheSubtitulo}</p>
              ) : null}
              {fiscalResumo?.hasData ? (
                <div className="flex flex-col gap-0.5 items-start mt-2">
                  <span className={fiscalResumo.className}>{fiscalResumo.label}</span>
                  {fiscalResumo.subtexto ? (
                    <span className="text-xs text-muted-foreground">{fiscalResumo.subtexto}</span>
                  ) : null}
                </div>
              ) : null}
              {checklistBadgeLabel ? (
                <span className={`${checklistBadgeClass} text-[10px] mt-2`}>{checklistBadgeLabel}</span>
              ) : null}
            </div>
          </div>

        <div className="space-y-4">
          {loading ? (
            <div className="flex items-center gap-2 text-sm text-muted-foreground py-8 justify-center">
              <Loader2 className="h-4 w-4 animate-spin" />
              Carregando detalhes…
            </div>
          ) : null}
          {error ? <p className="text-sm text-destructive">{error}</p> : null}
          {nfe && !loading ? (
            <>
              <section className="space-y-3 border-t border-border pt-4 first:border-0 first:pt-0">
                <h3 className="font-display text-[15px] font-semibold text-nexus-petrol">
                  Identidade fiscal
                </h3>
                <dl className="grid grid-cols-[150px_1fr] gap-x-4 gap-y-3">
                  <dt className="text-[13.5px] font-semibold text-muted-foreground">Número fiscal</dt>
                  <dd>{ap?.numero_fiscal || '—'}</dd>
                  <dt className="text-[13.5px] font-semibold text-muted-foreground">Série</dt>
                  <dd>{ap?.serie_fiscal || '—'}</dd>
                  <dt className="text-[13.5px] font-semibold text-muted-foreground">Ambiente</dt>
                  <dd>{formatAmbienteNfe(ap?.ambiente_emissao || sefaz?.ambiente_emissao)}</dd>
                  <dt className="text-[13.5px] font-semibold text-muted-foreground">Status</dt>
                  <dd title={nfe.status}>{formatStatusNfe(nfe.status)}</dd>
                  <dt className="text-[13.5px] font-semibold text-muted-foreground">cStat</dt>
                  <dd>{sefaz?.nfe?.cstat || nfe.resumo_emissao_sefaz?.cstat_autorizacao || '—'}</dd>
                  <dt className="text-[13.5px] font-semibold text-muted-foreground">Chave</dt>
                  <dd className="break-all font-mono text-xs">
                    {ap?.chave_acesso || '—'}
                  </dd>
                  <dt className="text-[13.5px] font-semibold text-muted-foreground">Protocolo</dt>
                  <dd>{ap?.protocolo_autorizacao || sefaz?.nfe?.protocolo || '—'}</dd>
                  <dt className="text-[13.5px] font-semibold text-muted-foreground">Autorização</dt>
                  <dd>
                    {formatDateTimeBr(
                      sefaz?.nfe?.dh_autorizacao ||
                        sefaz?.nfe?.data_autorizacao ||
                        ap?.data_autorizacao ||
                        null,
                    )}
                  </dd>
                </dl>
              </section>

              <section className="space-y-3 border-t border-border pt-4 first:border-0 first:pt-0">
                <h3 className="font-display text-[15px] font-semibold text-nexus-petrol">Comercial</h3>
                <dl className="grid grid-cols-[150px_1fr] gap-x-4 gap-y-3">
                  <dt className="text-[13.5px] font-semibold text-muted-foreground">Cliente</dt>
                  <dd className="font-medium">
                    {nfe.cliente_id ? (
                      <Link className="text-primary hover:underline" to={`/clientes/${nfe.cliente_id}/edit`}>
                        {nfe.cliente_nome}
                      </Link>
                    ) : (
                      nfe.cliente_nome
                    )}
                  </dd>
                  <dt className="text-[13.5px] font-semibold text-muted-foreground">Pedido</dt>
                  <dd>
                    {nfe.pedido_venda_id ? (
                      <Link className="text-primary hover:underline" to={`/pedidos-venda/${nfe.pedido_venda_id}`}>
                        {nfe.pedido_venda_numero || `#${nfe.pedido_venda_id}`}
                      </Link>
                    ) : (
                      '—'
                    )}
                  </dd>
                  <dt className="text-[13.5px] font-semibold text-muted-foreground">Faturamento</dt>
                  <dd>
                    {ap?.numero_faturamento ||
                      (nfe.faturamento_pedido_venda_id ? `#${nfe.faturamento_pedido_venda_id}` : '—')}
                  </dd>
                  <dt className="text-[13.5px] font-semibold text-muted-foreground">Valor</dt>
                  <dd>{formatCurrencyBRL(nfe.valor_total)}</dd>
                  <dt className="text-[13.5px] font-semibold text-muted-foreground">Emissão</dt>
                  <dd>{formatDateBr(nfe.data)}</dd>
                </dl>
              </section>

              <section className="space-y-3 border-t border-border pt-4 first:border-0 first:pt-0">
                <h3 className="font-display text-[15px] font-semibold text-nexus-petrol">
                  Duplicatas da NF-e
                </h3>
                <p className="text-xs text-muted-foreground">
                  As duplicatas representam a cobrança informada na NF-e. Nesta fase, não geram contas a
                  receber automaticamente.
                </p>
                {(nfe.duplicatas_nfe?.length ?? 0) > 0 ? (
                  <table className="w-full text-xs" data-mobile-table-mode="cards">
                    <thead>
                      <tr className="text-muted-foreground border-b">
                        <th className="text-left py-1">Nº</th>
                        <th className="text-left py-1">Vencimento</th>
                        <th className="text-right py-1">Valor</th>
                      </tr>
                    </thead>
                    <tbody>
                      {nfe.duplicatas_nfe!.map((d) => (
                        <tr key={d.numero} className="border-b border-border/60">
                          <td className="py-1">{d.numero}</td>
                          <td className="py-1">{d.vencimento_formatado}</td>
                          <td className="py-1 text-right">{d.valor_formatado}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <p className="text-xs text-muted-foreground">Sem duplicatas nesta NF-e.</p>
                )}
              </section>

              <section className="space-y-3 border-t border-border pt-4 first:border-0 first:pt-0">
                <h3 className="font-display text-[15px] font-semibold text-nexus-petrol">
                  Atendimento operacional
                </h3>
                <AtendimentoOperacionalResumo resumo={nfe.resumo_atendimento_operacional} />
              </section>

              <NFeSaidaGuiasDifalSecao nfeId={nfe.id} />

              <section className="space-y-3 border-t border-border pt-4 first:border-0 first:pt-0">
                <h3 className="font-display text-[15px] font-semibold text-nexus-petrol">
                  Reforma Tributária
                </h3>
                <NFeReformaTributariaResumo payload={nfe.reforma_tributaria} />
              </section>
            </>
          ) : null}
        </div>

        <div className="border-t border-border pt-3">
          {nfe ? (
            <NFeSaidaAcoesGruposPanel
              compact
              contexto={contextoAcao}
              acoes={matrizAcoes}
              danfeLoading={danfeLoading}
              baixarDanfeLoading={baixarDanfeLoading}
              onValidar={() => setChecklistOpen(true)}
              onAbrirNfe={abrirConferencia}
              onHistorico={abrirConferencia}
              onDanfe={() => void visualizarDanfe()}
              onBaixarDanfe={() => void baixarDanfe()}
              onXml={() => void baixarXml()}
              onXmlAutorizado={() => void baixarXml()}
              onDescartar={() => nfeId && navigate(`/nfe-saida/${nfeId}/descartar-rascunho`, { state: { voltar: `/nfe-saida/${nfeId}` } })}
              onConsultaSefaz={() => setConsultaSefazOpen(true)}
              onCartaCorrecao={() => setCartaCorrecaoOpen(true)}
              onGerarEntradaDevolucao={() => nfeId && navigate(`/nfe-saida/${nfeId}/gerar-entrada-devolucao`, { state: { voltar: `/nfe-saida/${nfeId}` } })}
              gerarEntradaDevolucaoLoading={false}
              onCancelamento={() => setCancelamentoOpen(true)}
              onInutilizacao={() => setInutilizacaoOpen(true)}
              onEnvioDanfeXml={() => setEnvioEmailOpen(true)}
              financeiroSlot={
                <NFeFinanceiroAcoes
                  nfeId={nfe.id}
                  status={nfe.status}
                  statusEmissaoSefaz={nfe.status_emissao_sefaz}
                  resumoEmissaoSefaz={nfe.resumo_emissao_sefaz}
                  financeiro={{
                    financeiro_gerado: nfe.financeiro_gerado,
                    pode_gerar_contas_receber: nfe.pode_gerar_contas_receber,
                    motivo_bloqueio_financeiro: nfe.motivo_bloqueio_financeiro,
                    contas_receber_vinculadas: nfe.contas_receber_vinculadas,
                    nfe_cancelada_com_financeiro: nfe.nfe_cancelada_com_financeiro,
                  }}
                  onGerar={() => setGerarCrOpen(true)}
                />
              }
            />
          ) : null}
          {!descartePerm.pode && nfe && (nfe.status || '').toUpperCase() !== 'DESCARTADA_INTERNA' ? (
            <p className="text-xs text-muted-foreground w-full mt-2">
              {descartePerm.motivo ||
                'Estorno interno não disponível. NF-e autorizada exige cancelamento ou carta de correção na SEFAZ.'}
            </p>
          ) : null}
        </div>
      </DedicatedSection>
      ) : null}

      <NFeChecklistHomologacaoSecao
        open={checklistOpen}
        onClose={() => setChecklistOpen(false)}
        nfeSaidaId={nfeId}
        onResult={handleChecklistResult}
      />

      <GerarContasReceberNfeSecao
        open={gerarCrOpen}
        nfeId={nfeId}
        onClose={() => setGerarCrOpen(false)}
        onGenerated={({ titulo }) => {
          toast.success('Contas a receber geradas com sucesso.');
          if (nfeId) {
            void nfeSaidasService.getById(nfeId).then(setNfe).catch(() => undefined);
          }
          if (titulo?.id) {
            navigate(`/financeiro/contas-receber?titulo=${titulo.id}`);
          }
        }}
      />

      <NFeConsultaSefazSecao
        open={consultaSefazOpen}
        nfeId={nfeId}
        onClose={() => setConsultaSefazOpen(false)}
        onConsultaConcluida={() => {
          if (nfeId) {
            void nfeSaidasService.getById(nfeId).then(setNfe).catch(() => undefined);
          }
        }}
      />

      <NFeCartaCorrecaoSecao
        open={cartaCorrecaoOpen}
        nfeId={nfeId}
        homologacao={contextoAcao.autorizadaHomolog}
        contextoInicial={
          nfe ? buildCartaCorrecaoContextoFromNfe(nfe, { homologacao: contextoAcao.autorizadaHomolog }) : null
        }
        onClose={() => setCartaCorrecaoOpen(false)}
        onEmitida={() => {
          if (nfeId) {
            void nfeSaidasService.getById(nfeId).then(setNfe).catch(() => undefined);
          }
        }}
      />

      <NFeCancelamentoSecao
        open={cancelamentoOpen}
        nfeId={nfeId}
        onClose={() => setCancelamentoOpen(false)}
        onCancelada={() => {
          if (nfeId) {
            void nfeSaidasService.getById(nfeId).then(setNfe).catch(() => undefined);
          }
        }}
      />

      {inutilizacaoOpen && nfeId ? (
        <NFeInutilizacaoPanel
          mode="nfe"
          nfeId={nfeId}
          onClose={() => setInutilizacaoOpen(false)}
          onInutilizada={() => {
            void nfeSaidasService.getById(nfeId).then(setNfe).catch(() => undefined);
          }}
        />
      ) : null}


      <NFeEnvioDanfeXmlSecao
        open={envioEmailOpen}
        nfeId={nfeId}
        onClose={() => setEnvioEmailOpen(false)}
        onEnviado={() => {
          if (nfeId) {
            void nfeSaidasService.getById(nfeId).then(setNfe).catch(() => undefined);
          }
        }}
      />
    </div>
  );
}
