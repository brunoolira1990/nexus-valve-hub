import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { AlertTriangle, ExternalLink, Loader2 } from 'lucide-react';
import { toast } from 'sonner';
import { FormShell } from '@/components/layout/FormShell';
import { apiErrorMessage } from '@/services/api/config';
import {
  formatBRL,
  guiasDifalService,
  type GuiaDifalRegime,
  type GuiaDifalTipo,
  type PropostaGuias,
} from '@/services/api/guiasDifal';

/**
 * Página dedicada de geração das guias DIFAL/FCP da NF-e (sem modal):
 * conferir UF/canal/receitas/valores/vencimento → gerar registro +
 * título a pagar. A emissão da guia em si é no portal da UF.
 */
export default function NFeSaidaGuiasDifalGerarPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const nfeId = Number(id);
  const [regime, setRegime] = useState<GuiaDifalRegime>('OPERACAO');
  const [proposta, setProposta] = useState<PropostaGuias | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [gerando, setGerando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [vencimento, setVencimento] = useState('');
  const [valores, setValores] = useState<Partial<Record<GuiaDifalTipo, string>>>({});
  const [receitas, setReceitas] = useState<Partial<Record<GuiaDifalTipo, string>>>({});

  useEffect(() => {
    if (!Number.isInteger(nfeId) || nfeId <= 0) {
      setCarregando(false);
      setErro('NF-e de saída não encontrada.');
      return;
    }
    let ativo = true;
    setCarregando(true);
    guiasDifalService
      .proposta(nfeId, regime)
      .then((p) => {
        if (!ativo) return;
        setProposta(p);
        setVencimento(p.guias_propostas[0]?.vencimento ?? '');
        setValores(
          Object.fromEntries(p.guias_propostas.map((g) => [g.tipo, g.valor])),
        );
        setReceitas(
          Object.fromEntries(p.guias_propostas.map((g) => [g.tipo, g.receita_codigo])),
        );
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
  }, [nfeId, regime]);

  const gerar = async () => {
    if (!proposta?.pode_gerar || gerando) return;
    setGerando(true);
    setErro(null);
    try {
      const { guias } = await guiasDifalService.gerar({
        nfe_saida: nfeId,
        regime,
        vencimento: vencimento || undefined,
        valores,
        receitas,
      });
      const novas = guias.filter((g) => g.criada_agora).length;
      toast.success(
        novas > 0
          ? `${novas} guia(s) gerada(s) com título a pagar.`
          : 'Guias já existiam — nada duplicado.',
      );
      if (guias.length === 1) {
        navigate(`/fiscal/guias-difal-fcp/${guias[0].id}`);
      } else {
        navigate(`/nfe-saida/${nfeId}`);
      }
    } catch (e) {
      setErro(apiErrorMessage(e));
    } finally {
      setGerando(false);
    }
  };

  const config = proposta?.config;
  const assistidos = proposta?.dados_assistidos;

  return (
    <FormShell
      titulo="Gerar guias DIFAL/FCP"
      subtitulo={
        assistidos?.nfe
          ? `NF-e nº ${assistidos.nfe.numero_nfe || assistidos.nfe.numero_interno} · Série ${assistidos.nfe.serie_nfe || '—'}`
          : 'Recolhimento do DIFAL/FCP para a UF de destino'
      }
      onVoltar={() => navigate(`/nfe-saida/${nfeId}`)}
    >
      <div className="space-y-4">
        <nav aria-label="breadcrumb" className="text-xs text-muted-foreground">
          Fiscal › NF-e de saída › NF-e › Guias DIFAL/FCP › Gerar
        </nav>

        {carregando ? (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
            Lendo DIFAL/FCP da nota…
          </p>
        ) : null}
        {erro ? (
          <div className="rounded-md border border-destructive/40 bg-destructive-soft p-3 text-sm text-destructive-soft-foreground">
            {erro}
          </div>
        ) : null}

        {proposta && !carregando ? (
          <>
            {proposta.bloqueios.map((bloqueio) => (
              <div
                key={bloqueio}
                className="rounded-md border border-destructive/40 bg-destructive-soft p-3 text-sm text-destructive-soft-foreground"
              >
                {bloqueio}
              </div>
            ))}
            {proposta.alertas.map((alerta) => (
              <div
                key={alerta}
                className="flex items-start gap-2 rounded-md border border-warning/40 bg-warning-soft p-3 text-sm text-warning-soft-foreground"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                <span>{alerta}</span>
              </div>
            ))}

            <section className="erp-card space-y-2 p-4 text-sm">
              <h2 className="text-sm font-semibold">Nota e destino</h2>
              <dl className="grid grid-cols-[170px_1fr] gap-x-4 gap-y-2">
                <dt className="font-semibold text-muted-foreground">Destinatário</dt>
                <dd>
                  {assistidos?.destinatario?.razao_social || '—'} ·{' '}
                  {assistidos?.destinatario?.cidade || ''}/{proposta.uf_destino || '—'}
                </dd>
                <dt className="font-semibold text-muted-foreground">Chave de acesso</dt>
                <dd className="break-all font-mono text-xs">
                  {assistidos?.nfe?.chave_acesso || '—'}
                </dd>
                <dt className="font-semibold text-muted-foreground">Tipo de comprador na nota</dt>
                <dd>
                  {assistidos?.nfe?.ind_final || '—'} / {assistidos?.nfe?.ind_ie_dest || '—'}
                </dd>
                <dt className="font-semibold text-muted-foreground">DIFAL (vICMSUFDest)</dt>
                <dd>{formatBRL(proposta.valores.v_icms_uf_dest)}</dd>
                <dt className="font-semibold text-muted-foreground">FCP (vFCPUFDest)</dt>
                <dd>{formatBRL(proposta.valores.v_fcp_uf_dest)}</dd>
                <dt className="font-semibold text-muted-foreground">Origem dos valores</dt>
                <dd>
                  {proposta.valores.fonte === 'XML_AUTORIZADO'
                    ? 'XML autorizado (totais ICMSTot)'
                    : proposta.valores.fonte === 'SNAPSHOT_ITENS'
                      ? 'Valores fiscais guardados dos itens'
                      : 'Sem DIFAL/FCP na nota'}
                </dd>
              </dl>
            </section>

            {config ? (
              <section className="erp-card space-y-2 p-4 text-sm">
                <h2 className="text-sm font-semibold">
                  Canal de recolhimento — {config.uf}
                </h2>
                <p>
                  <span className="font-medium">{config.portal_nome}</span>
                  {config.portal_url ? (
                    <>
                      {' · '}
                      <a
                        href={config.portal_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-medium text-nexus-petrol underline-offset-2 hover:underline"
                      >
                        Abrir portal
                        <ExternalLink className="h-3.5 w-3.5" aria-hidden />
                      </a>
                    </>
                  ) : null}
                </p>
                <p className="text-muted-foreground">{config.observacoes}</p>
                <div>
                  <label className="erp-label block" htmlFor="regime-guia">
                    Regime de recolhimento
                  </label>
                  <select
                    id="regime-guia"
                    className="erp-input"
                    value={regime}
                    onChange={(e) => setRegime(e.target.value as GuiaDifalRegime)}
                  >
                    <option value="OPERACAO">Por operação (sem inscrição na UF destino)</option>
                    <option value="APURACAO">Por apuração (com inscrição na UF destino)</option>
                  </select>
                </div>
              </section>
            ) : null}

            {proposta.guias_propostas.length > 0 ? (
              <section className="erp-card space-y-3 p-4 text-sm">
                <h2 className="text-sm font-semibold">Guias propostas</h2>
                {proposta.guias_propostas.map((guia) => (
                  <div
                    key={guia.tipo}
                    className="grid gap-3 border-t border-border pt-3 first:border-0 first:pt-0 sm:grid-cols-3"
                  >
                    <div>
                      <span className="erp-label block">{guia.tipo}</span>
                      {guia.ja_existe ? (
                        <p className="text-xs text-muted-foreground">
                          Já gerada:{' '}
                          <Link
                            to={`/fiscal/guias-difal-fcp/${guia.guia_existente_id}`}
                            className="font-medium text-nexus-petrol underline-offset-2 hover:underline"
                          >
                            guia #{guia.guia_existente_id}
                          </Link>{' '}
                          (não duplica)
                        </p>
                      ) : (
                        <p className="text-xs text-muted-foreground">
                          Valor da nota: {formatBRL(guia.valor)}
                        </p>
                      )}
                    </div>
                    <div>
                      <label className="erp-label block" htmlFor={`receita-${guia.tipo}`}>
                        Código de receita
                      </label>
                      <input
                        id={`receita-${guia.tipo}`}
                        className="erp-input w-full"
                        value={receitas[guia.tipo] ?? ''}
                        placeholder="A confirmar no portal"
                        disabled={guia.ja_existe}
                        onChange={(e) =>
                          setReceitas((atual) => ({ ...atual, [guia.tipo]: e.target.value }))
                        }
                      />
                    </div>
                    <div>
                      <label className="erp-label block" htmlFor={`valor-${guia.tipo}`}>
                        Valor (R$)
                      </label>
                      <input
                        id={`valor-${guia.tipo}`}
                        className="erp-input w-full"
                        inputMode="decimal"
                        value={valores[guia.tipo] ?? ''}
                        disabled={guia.ja_existe}
                        onChange={(e) =>
                          setValores((atual) => ({ ...atual, [guia.tipo]: e.target.value }))
                        }
                      />
                    </div>
                  </div>
                ))}
                <div className="max-w-xs">
                  <label className="erp-label block" htmlFor="vencimento-guias">
                    Vencimento
                  </label>
                  <input
                    id="vencimento-guias"
                    type="date"
                    className="erp-input w-full"
                    value={vencimento}
                    onChange={(e) => setVencimento(e.target.value)}
                  />
                  <p className="mt-1 text-xs text-muted-foreground">
                    Padrão: data da nota (recolhimento por operação é na
                    saída da mercadoria). Ajuste se o portal indicar outro.
                  </p>
                </div>
              </section>
            ) : null}

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                className="erp-btn-primary"
                disabled={!proposta.pode_gerar || gerando}
                onClick={() => void gerar()}
              >
                {gerando ? 'Gerando…' : 'Gerar registro + título a pagar'}
              </button>
              <button
                type="button"
                className="erp-btn-outline"
                onClick={() => navigate(`/nfe-saida/${nfeId}`)}
              >
                Voltar para a NF-e
              </button>
            </div>
            <p className="text-xs text-muted-foreground">
              Gerar aqui cria o registro e o título a pagar no ERP. A guia
              em si é emitida no portal da UF (link acima) e depois
              registrada na página da guia com número, linha digitável e PDF.
            </p>
          </>
        ) : null}
      </div>
    </FormShell>
  );
}
