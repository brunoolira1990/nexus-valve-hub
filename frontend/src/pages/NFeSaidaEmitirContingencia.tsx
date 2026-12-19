import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Loader2, Send } from 'lucide-react';
import { FormShell } from '@/components/layout/FormShell';
import { apiErrorMessage } from '@/services/api/config';
import {
  nfeSaidasService,
  type NFeContingenciaDadosNf,
  type NFeEmissaoContingenciaResponse,
} from '@/services/api/fiscal';

/**
 * Página dedicada de confirmação da emissão em contingência (sem modal).
 * Segue o tipo de contingência ativa registrada para a empresa:
 * SVC-AN/SVC-RS transmite e autoriza; EPEC registra o evento no Ambiente
 * Nacional e a NF completa é transmitida depois, em até 168h.
 */
const NFeSaidaEmitirContingenciaPage = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const nfeId = Number(id);

  const [dados, setDados] = useState<NFeContingenciaDadosNf | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [emitindo, setEmitindo] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [resultado, setResultado] = useState<NFeEmissaoContingenciaResponse | null>(null);
  const [justificativa, setJustificativa] = useState('');
  const [confirmouProducao, setConfirmouProducao] = useState(false);

  const voltarConferencia = () => navigate(`/nfe-saida/${nfeId}/conferencia`);

  useEffect(() => {
    if (!Number.isInteger(nfeId) || nfeId <= 0) {
      setCarregando(false);
      setErro('NF-e de saída não encontrada.');
      return;
    }
    let ativo = true;
    nfeSaidasService
      .contingenciaDadosNf(nfeId)
      .then((d) => {
        if (!ativo) return;
        setDados(d);
        setJustificativa(d.contingencia?.motivo || '');
      })
      .catch((e) => {
        if (ativo) setErro(apiErrorMessage(e));
      })
      .finally(() => {
        if (ativo) setCarregando(false);
      });
    return () => {
      ativo = false;
    };
  }, [nfeId]);

  const contingencia = dados?.contingencia ?? null;
  const ehProducao = (dados?.ambiente_emissao || '').toLowerCase() === 'producao';
  const justificativaOk = justificativa.trim().length >= 15;
  const podeConfirmar = Boolean(
    dados?.pode_emitir_contingencia &&
      contingencia?.ativa &&
      justificativaOk &&
      (!ehProducao || confirmouProducao) &&
      !emitindo &&
      !resultado,
  );

  const handleEmitir = async () => {
    setEmitindo(true);
    setErro(null);
    try {
      const res = await nfeSaidasService.emitirContingencia(nfeId);
      if (res.detail) {
        setErro(res.detail);
        return;
      }
      setResultado(res);
    } catch (e) {
      setErro(apiErrorMessage(e));
    } finally {
      setEmitindo(false);
    }
  };

  return (
    <FormShell
      titulo="Emitir NF-e em contingência"
      subtitulo={
        dados?.numero_nfe
          ? `NF-e nº ${dados.numero_nfe} · Série ${dados.serie_nfe || '—'}`
          : 'Confirmação de emissão em contingência SEFAZ'
      }
      onVoltar={voltarConferencia}
    >
      <div className="space-y-4">
        <nav aria-label="breadcrumb" className="text-xs text-muted-foreground">
          Fiscal › NF-e de saída › Conferência › Emitir em contingência
        </nav>

        {carregando ? (
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            Carregando dados da contingência…
          </div>
        ) : null}

        {erro ? (
          <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
            {erro}
          </div>
        ) : null}

        {dados && !resultado ? (
          <>
            <section className="erp-card p-4 space-y-2 text-sm">
              <h2 className="text-sm font-semibold">Nota fiscal</h2>
              <p>
                <span className="font-medium">Número/Série:</span>{' '}
                {dados.numero_nfe || '—'} / {dados.serie_nfe || '—'}
              </p>
              <p className="break-all">
                <span className="font-medium">Chave atual:</span> {dados.chave_acesso || '—'}
              </p>
              <p>
                <span className="font-medium">Ambiente:</span>{' '}
                {ehProducao ? 'Produção' : 'Homologação'}
              </p>
              <p>
                <span className="font-medium">Status de emissão:</span>{' '}
                {dados.status_emissao_sefaz || '—'}
              </p>
            </section>

            <section className="erp-card p-4 space-y-2 text-sm">
              <h2 className="text-sm font-semibold">Contingência ativa</h2>
              {contingencia?.ativa ? (
                <>
                  <p>
                    <span className="font-medium">Modo:</span>{' '}
                    {contingencia.tp_emis_label || `tpEmis ${contingencia.tp_emis}`}
                  </p>
                  <p>
                    <span className="font-medium">Motivo registrado:</span>{' '}
                    {contingencia.motivo || '—'}
                  </p>
                  {contingencia.inicio ? (
                    <p>
                      <span className="font-medium">Desde:</span>{' '}
                      {new Date(contingencia.inicio).toLocaleString('pt-BR')}
                    </p>
                  ) : null}
                  <p className="text-muted-foreground">
                    {contingencia.tp_emis === '4'
                      ? 'No EPEC, o evento é registrado no Ambiente Nacional e a mercadoria pode circular com o DANFE em contingência. A NF completa deve ser transmitida em até 168h, sem alterar o XML.'
                      : 'Na SVC, a nota é transmitida para a SEFAZ Virtual de Contingência e já sai autorizada, com validade jurídica.'}
                  </p>
                </>
              ) : (
                <p className="text-muted-foreground">
                  Nenhuma contingência ativa para a empresa emitente. Ative a contingência na
                  página Status SEFAZ antes de emitir.
                </p>
              )}
              {dados.motivo_bloqueio ? (
                <div className="rounded-md border border-warning/40 bg-warning-soft p-3 text-sm">
                  {dados.motivo_bloqueio}
                </div>
              ) : null}
            </section>

            <section className="erp-card p-4 space-y-3 text-sm">
              <h2 className="text-sm font-semibold">Justificativa</h2>
              <label className="erp-label block" htmlFor="justificativa-contingencia">
                Justificativa da contingência (mínimo 15 caracteres)
              </label>
              <textarea
                id="justificativa-contingencia"
                className="erp-input w-full"
                rows={3}
                value={justificativa}
                onChange={(e) => setJustificativa(e.target.value)}
              />
              {!justificativaOk ? (
                <p className="text-xs text-muted-foreground">
                  Informe uma justificativa com pelo menos 15 caracteres.
                </p>
              ) : null}

              {ehProducao ? (
                <div className="rounded-md border border-warning/40 bg-warning-soft p-3 space-y-2">
                  <p className="flex items-start gap-2">
                    <AlertTriangle className="h-4 w-4 mt-0.5 shrink-0" aria-hidden="true" />
                    <span>
                      Atenção: esta é uma emissão em <strong>produção</strong>, com validade
                      fiscal. A chave de acesso será recomputada com o tipo de contingência.
                    </span>
                  </p>
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={confirmouProducao}
                      onChange={(e) => setConfirmouProducao(e.target.checked)}
                    />
                    Confirmo a emissão em contingência em produção
                  </label>
                </div>
              ) : null}

              <div className="flex flex-wrap gap-2 pt-1">
                <button
                  type="button"
                  className="erp-btn-primary erp-btn-sm"
                  disabled={!podeConfirmar}
                  onClick={() => void handleEmitir()}
                >
                  {emitindo ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin mr-1.5 inline" aria-hidden="true" />
                  ) : (
                    <Send className="h-3.5 w-3.5 mr-1.5 inline" aria-hidden="true" />
                  )}
                  {emitindo ? 'Emitindo em contingência…' : 'Emitir em contingência'}
                </button>
                <button
                  type="button"
                  className="erp-btn-outline erp-btn-sm"
                  disabled={emitindo}
                  onClick={voltarConferencia}
                >
                  Voltar para a conferência
                </button>
              </div>
            </section>
          </>
        ) : null}

        {resultado ? (
          <section className="erp-card p-4 space-y-2 text-sm">
            <h2 className="text-sm font-semibold flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-success-soft-foreground" aria-hidden="true" />
              {resultado.autorizado
                ? 'NF-e autorizada em contingência'
                : 'Contingência registrada'}
            </h2>
            <p>{resultado.mensagem || 'Emissão em contingência concluída.'}</p>
            {resultado.protocolo ? (
              <p>
                <span className="font-medium">Protocolo:</span> {resultado.protocolo}
              </p>
            ) : null}
            <p className="break-all">
              <span className="font-medium">Chave de acesso:</span> {resultado.chave_acesso}
            </p>
            {resultado.pendente_transmissao ? (
              <p className="text-muted-foreground">
                Transmita a NF completa em até {resultado.prazo_horas || 168}h pela página
                Status SEFAZ (Transmitir pendentes em contingência), quando a SEFAZ de origem
                voltar.
              </p>
            ) : null}
            <button
              type="button"
              className="erp-btn-primary erp-btn-sm"
              onClick={voltarConferencia}
            >
              Voltar para a conferência
            </button>
          </section>
        ) : null}
      </div>
    </FormShell>
  );
};

export default NFeSaidaEmitirContingenciaPage;
