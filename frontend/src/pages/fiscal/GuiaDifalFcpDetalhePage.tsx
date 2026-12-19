import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Check, Copy, ExternalLink, Loader2 } from 'lucide-react';
import { toast } from 'sonner';
import { FormShell } from '@/components/layout/FormShell';
import { apiErrorMessage } from '@/services/api/config';
import {
  formatBRL,
  formatDataBr,
  guiasDifalService,
  type GuiaDifalFcp,
} from '@/services/api/guiasDifal';

function CampoCopiavel({ rotulo, valor }: { rotulo: string; valor: string }) {
  const [copiado, setCopiado] = useState(false);
  if (!valor) return null;
  const copiar = async () => {
    try {
      await navigator.clipboard.writeText(valor);
      setCopiado(true);
      window.setTimeout(() => setCopiado(false), 2000);
    } catch {
      toast.error('Não foi possível copiar.');
    }
  };
  return (
    <div className="flex items-start justify-between gap-3 border-b border-border/60 py-2 last:border-0">
      <div className="min-w-0">
        <dt className="text-xs font-semibold text-muted-foreground">{rotulo}</dt>
        <dd className="break-all text-sm">{valor}</dd>
      </div>
      <button
        type="button"
        className="erp-btn-ghost erp-btn-sm shrink-0"
        onClick={() => void copiar()}
        aria-label={`Copiar ${rotulo}`}
      >
        {copiado ? (
          <Check className="h-4 w-4" aria-hidden />
        ) : (
          <Copy className="h-4 w-4" aria-hidden />
        )}
      </button>
    </div>
  );
}

/**
 * Página da guia DIFAL/FCP: dados assistidos para emitir no portal da
 * UF, registro de número/linha/PDF, baixa com comprovante e
 * cancelamento — tudo em página dedicada, sem modal.
 */
export default function GuiaDifalFcpDetalhePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const guiaId = Number(id);
  const [guia, setGuia] = useState<GuiaDifalFcp | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [numeroGuia, setNumeroGuia] = useState('');
  const [linhaDigitavel, setLinhaDigitavel] = useState('');
  const [codigoBarras, setCodigoBarras] = useState('');
  const [pdfGuia, setPdfGuia] = useState<File | null>(null);
  const [pagaEm, setPagaEm] = useState('');
  const [valorPago, setValorPago] = useState('');
  const [comprovante, setComprovante] = useState<File | null>(null);
  const [motivoCancelamento, setMotivoCancelamento] = useState('');

  const aplicar = (g: GuiaDifalFcp) => {
    setGuia(g);
    setNumeroGuia(g.numero_guia);
    setLinhaDigitavel(g.linha_digitavel);
    setCodigoBarras(g.codigo_barras);
    setPagaEm(g.paga_em ?? new Date().toISOString().slice(0, 10));
    setValorPago(g.valor_pago ?? g.valor);
  };

  useEffect(() => {
    if (!Number.isInteger(guiaId) || guiaId <= 0) {
      setCarregando(false);
      setErro('Guia não encontrada.');
      return;
    }
    let ativo = true;
    guiasDifalService
      .obter(guiaId)
      .then((g) => {
        if (ativo) aplicar(g);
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
  }, [guiaId]);

  const executar = async (acao: () => Promise<GuiaDifalFcp>, sucesso: string) => {
    if (salvando) return;
    setSalvando(true);
    setErro(null);
    try {
      aplicar(await acao());
      toast.success(sucesso);
    } catch (e) {
      setErro(apiErrorMessage(e));
    } finally {
      setSalvando(false);
    }
  };

  const salvarDadosPortal = () => {
    const form = new FormData();
    form.append('numero_guia', numeroGuia);
    form.append('linha_digitavel', linhaDigitavel);
    form.append('codigo_barras', codigoBarras);
    if (pdfGuia) form.append('pdf_guia', pdfGuia);
    return executar(
      () => guiasDifalService.registrarDadosPortal(guiaId, form),
      'Dados da guia registrados.',
    );
  };

  const marcarPaga = () => {
    const form = new FormData();
    if (pagaEm) form.append('paga_em', pagaEm);
    if (valorPago) form.append('valor_pago', valorPago);
    if (comprovante) form.append('comprovante', comprovante);
    return executar(
      () => guiasDifalService.marcarPaga(guiaId, form),
      'Guia marcada como paga.',
    );
  };

  const cancelar = () =>
    executar(
      () => guiasDifalService.cancelar(guiaId, motivoCancelamento),
      'Guia cancelada (título em aberto também foi cancelado).',
    );

  const assistidos = guia?.snapshot_dados;
  const aberta = guia?.status === 'GERADA';

  return (
    <FormShell
      titulo={guia ? `Guia ${guia.tipo} #${guia.id} — ${guia.uf_destino}` : 'Guia DIFAL/FCP'}
      subtitulo={
        guia
          ? `${guia.status_label} · ${formatBRL(guia.valor)} · vencimento ${formatDataBr(guia.vencimento)}`
          : undefined
      }
      onVoltar={() => navigate('/fiscal/guias-difal-fcp')}
    >
      <div className="space-y-4">
        <nav aria-label="breadcrumb" className="text-xs text-muted-foreground">
          Fiscal › Guias DIFAL/FCP › Guia
        </nav>
        {carregando ? (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
            Carregando guia…
          </p>
        ) : null}
        {erro ? (
          <div className="rounded-md border border-destructive/40 bg-destructive-soft p-3 text-sm text-destructive-soft-foreground">
            {erro}
          </div>
        ) : null}

        {guia && !carregando ? (
          <>
            <section className="erp-card space-y-2 p-4 text-sm">
              <h2 className="text-sm font-semibold">Resumo</h2>
              <dl className="grid grid-cols-[170px_1fr] gap-x-4 gap-y-2">
                <dt className="font-semibold text-muted-foreground">NF-e de saída</dt>
                <dd>
                  <Link
                    to={`/nfe-saida/${guia.nfe_saida}`}
                    className="font-medium text-nexus-petrol underline-offset-2 hover:underline"
                  >
                    NF-e {guia.nfe_numero}
                  </Link>
                  {guia.cliente_nome ? ` · ${guia.cliente_nome}` : ''}
                </dd>
                <dt className="font-semibold text-muted-foreground">Canal / portal</dt>
                <dd>
                  {guia.portal_nome || guia.canal_label}
                  {guia.portal_url ? (
                    <>
                      {' · '}
                      <a
                        href={guia.portal_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-medium text-nexus-petrol underline-offset-2 hover:underline"
                      >
                        Abrir portal da UF
                        <ExternalLink className="h-3.5 w-3.5" aria-hidden />
                      </a>
                    </>
                  ) : null}
                </dd>
                <dt className="font-semibold text-muted-foreground">Receita</dt>
                <dd>
                  {guia.receita_codigo || 'A confirmar no portal'}
                  {!guia.receita_confirmada && guia.receita_codigo
                    ? ' (confirmar vigência no portal)'
                    : ''}
                  {' · '}
                  {guia.regime_label}
                </dd>
                <dt className="font-semibold text-muted-foreground">Título a pagar</dt>
                <dd>
                  {guia.titulo_pagar ? (
                    <Link
                      to={`/financeiro/titulos/${guia.titulo_pagar}`}
                      className="font-medium text-nexus-petrol underline-offset-2 hover:underline"
                    >
                      {guia.titulo_numero || `#${guia.titulo_pagar}`}
                    </Link>
                  ) : (
                    '—'
                  )}
                </dd>
                {guia.status === 'PAGA' ? (
                  <>
                    <dt className="font-semibold text-muted-foreground">Pagamento</dt>
                    <dd>
                      {formatDataBr(guia.paga_em)} · {formatBRL(guia.valor_pago)}
                    </dd>
                  </>
                ) : null}
                {guia.status === 'CANCELADA' ? (
                  <>
                    <dt className="font-semibold text-muted-foreground">Cancelamento</dt>
                    <dd>{guia.motivo_cancelamento || 'Sem motivo registrado'}</dd>
                  </>
                ) : null}
              </dl>
            </section>

            <section className="erp-card p-4">
              <h2 className="text-sm font-semibold">
                Dados para emitir no portal (copiar e colar)
              </h2>
              <dl>
                <CampoCopiavel rotulo="UF favorecida" valor={guia.uf_destino} />
                <CampoCopiavel
                  rotulo="Código de receita"
                  valor={guia.receita_codigo}
                />
                <CampoCopiavel rotulo="Valor" valor={Number(guia.valor).toFixed(2)} />
                <CampoCopiavel rotulo="Vencimento" valor={formatDataBr(guia.vencimento)} />
                <CampoCopiavel
                  rotulo="Chave da NF-e (documento de origem)"
                  valor={guia.nfe_chave_acesso}
                />
                <CampoCopiavel
                  rotulo="Número / série da NF-e"
                  valor={
                    assistidos?.nfe
                      ? `${assistidos.nfe.numero_nfe} / ${assistidos.nfe.serie_nfe}`
                      : guia.nfe_numero
                  }
                />
                <CampoCopiavel
                  rotulo="Contribuinte (emitente)"
                  valor={
                    assistidos?.emitente
                      ? `${assistidos.emitente.razao_social} — CNPJ ${assistidos.emitente.cnpj} — IE ${assistidos.emitente.ie || '—'}`
                      : ''
                  }
                />
                <CampoCopiavel
                  rotulo="Destinatário"
                  valor={
                    assistidos?.destinatario
                      ? `${assistidos.destinatario.razao_social} — CNPJ/CPF ${assistidos.destinatario.cnpj} — ${assistidos.destinatario.cidade}/${guia.uf_destino}`
                      : ''
                  }
                />
              </dl>
            </section>

            <section className="erp-card space-y-3 p-4 text-sm">
              <h2 className="text-sm font-semibold">Guia emitida no portal</h2>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="erp-label block" htmlFor="numero-guia">
                    Número da guia
                  </label>
                  <input
                    id="numero-guia"
                    className="erp-input w-full"
                    value={numeroGuia}
                    disabled={!aberta}
                    onChange={(e) => setNumeroGuia(e.target.value)}
                  />
                </div>
                <div>
                  <label className="erp-label block" htmlFor="pdf-guia">
                    PDF da guia
                  </label>
                  <input
                    id="pdf-guia"
                    type="file"
                    accept="application/pdf"
                    className="erp-input w-full"
                    disabled={!aberta}
                    onChange={(e) => setPdfGuia(e.target.files?.[0] ?? null)}
                  />
                  {guia.tem_pdf_guia ? (
                    <button
                      type="button"
                      className="erp-btn-ghost erp-btn-sm mt-1"
                      onClick={() =>
                        void guiasDifalService
                          .baixarPdf(guia.id)
                          .catch((e) => toast.error(apiErrorMessage(e)))
                      }
                    >
                      Baixar PDF anexado
                    </button>
                  ) : null}
                </div>
                <div>
                  <label className="erp-label block" htmlFor="linha-digitavel">
                    Linha digitável
                  </label>
                  <input
                    id="linha-digitavel"
                    className="erp-input w-full"
                    value={linhaDigitavel}
                    disabled={!aberta}
                    onChange={(e) => setLinhaDigitavel(e.target.value)}
                  />
                </div>
                <div>
                  <label className="erp-label block" htmlFor="codigo-barras">
                    Código de barras (números)
                  </label>
                  <input
                    id="codigo-barras"
                    className="erp-input w-full"
                    value={codigoBarras}
                    disabled={!aberta}
                    onChange={(e) => setCodigoBarras(e.target.value)}
                  />
                </div>
              </div>
              {aberta ? (
                <button
                  type="button"
                  className="erp-btn-primary"
                  disabled={salvando}
                  onClick={() => void salvarDadosPortal()}
                >
                  Registrar dados da guia
                </button>
              ) : null}
            </section>

            {guia.status !== 'CANCELADA' ? (
              <section className="erp-card space-y-3 p-4 text-sm">
                <h2 className="text-sm font-semibold">
                  {guia.status === 'PAGA' ? 'Pagamento registrado' : 'Marcar como paga'}
                </h2>
                <div className="grid gap-3 sm:grid-cols-3">
                  <div>
                    <label className="erp-label block" htmlFor="paga-em">
                      Data do pagamento
                    </label>
                    <input
                      id="paga-em"
                      type="date"
                      className="erp-input w-full"
                      value={pagaEm}
                      onChange={(e) => setPagaEm(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="erp-label block" htmlFor="valor-pago">
                      Valor pago (R$)
                    </label>
                    <input
                      id="valor-pago"
                      className="erp-input w-full"
                      inputMode="decimal"
                      value={valorPago}
                      onChange={(e) => setValorPago(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="erp-label block" htmlFor="comprovante">
                      Comprovante (PDF)
                    </label>
                    <input
                      id="comprovante"
                      type="file"
                      accept="application/pdf,image/*"
                      className="erp-input w-full"
                      onChange={(e) => setComprovante(e.target.files?.[0] ?? null)}
                    />
                    {guia.tem_comprovante ? (
                      <button
                        type="button"
                        className="erp-btn-ghost erp-btn-sm mt-1"
                        onClick={() =>
                          void guiasDifalService
                            .baixarComprovante(guia.id)
                            .catch((e) => toast.error(apiErrorMessage(e)))
                        }
                      >
                        Baixar comprovante anexado
                      </button>
                    ) : null}
                  </div>
                </div>
                <button
                  type="button"
                  className="erp-btn-primary"
                  disabled={salvando}
                  onClick={() => void marcarPaga()}
                >
                  {guia.status === 'PAGA' ? 'Atualizar pagamento' : 'Marcar como paga'}
                </button>
                <p className="text-xs text-muted-foreground">
                  A baixa do título a pagar segue o fluxo do financeiro
                  (conciliação), para não duplicar com o extrato bancário.
                </p>
              </section>
            ) : null}

            {aberta ? (
              <section className="erp-card space-y-3 p-4 text-sm">
                <h2 className="text-sm font-semibold">Cancelar guia</h2>
                <div>
                  <label className="erp-label block" htmlFor="motivo-cancelamento">
                    Motivo
                  </label>
                  <input
                    id="motivo-cancelamento"
                    className="erp-input w-full"
                    value={motivoCancelamento}
                    placeholder="Ex.: guia emitida com valor errado no portal"
                    onChange={(e) => setMotivoCancelamento(e.target.value)}
                  />
                </div>
                <button
                  type="button"
                  className="erp-btn-destructive"
                  disabled={salvando}
                  onClick={() => void cancelar()}
                >
                  Cancelar guia e título em aberto
                </button>
              </section>
            ) : null}
          </>
        ) : null}
      </div>
    </FormShell>
  );
}
