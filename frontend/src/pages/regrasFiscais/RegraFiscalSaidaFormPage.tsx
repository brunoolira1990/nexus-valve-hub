import { useCallback, useEffect, useState, type Dispatch, type SetStateAction } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Calculator, Calendar, History, Save, Scale } from 'lucide-react';
import { FormShell } from '@/components/layout/FormShell';
import { EditorRegraFiscalSaidaForm } from '@/components/fiscal/EditorRegraFiscalSaidaForm';
import {
  AuditoriaReformaSecao,
  type AuditoriaReformaAlvo,
} from '@/components/fiscal/reforma2027/AuditoriaReformaSecao';
import {
  ABAS_FORM_REGRA_FISCAL_SAIDA,
  type AbaFormRegraFiscalSaida,
  type FormRegraFiscalSaida,
} from '@/lib/regraFiscalSaidaForm';
import {
  buildSimuladorSaidaUrl,
  criarFormSaidaPorEscopo,
  criarFormSaidaVazio,
  mapearRegraSaidaParaForm,
  normalizarFormSaidaParaApi,
  type FormRegraFiscalSaidaView,
} from '@/pages/regrasFiscais/saidaFormMapper';
import { RegraSaidaReforma2027Section } from '@/pages/regrasFiscais/RegraSaidaReforma2027Section';
import {
  VigenciaStatusBadge,
  formatarJanelaVigencia,
} from '@/pages/regrasFiscais/VigenciaStatusBadge';
import { apiErrorMessage } from '@/services/api/config';
import { cenariosFiscaisSaidaService } from '@/services/api/cenarios-fiscais-saida';
import { regrasFiscaisSaidaService } from '@/services/api/regras-fiscais-saida';
import type { RegraFiscalSaida } from '@/types';

const RegraFiscalSaidaFormPage = () => {
  const { cenarioId, escopoId, regraId } = useParams<{
    cenarioId?: string;
    escopoId?: string;
    regraId?: string;
  }>();
  const navigate = useNavigate();

  const isEdicao = Boolean(regraId);
  const regraNum = regraId ? Number(regraId) : null;
  const cenarioParam = cenarioId ? Number(cenarioId) : null;
  const escopoParam = escopoId ? Number(escopoId) : null;

  const [regraCarregada, setRegraCarregada] = useState<RegraFiscalSaida | null>(null);
  const [ncmEscopo, setNcmEscopo] = useState('');
  const [form, setForm] = useState<FormRegraFiscalSaidaView>(() =>
    cenarioParam && escopoParam
      ? criarFormSaidaPorEscopo(escopoParam, cenarioParam)
      : criarFormSaidaVazio(),
  );
  const [abaForm, setAbaForm] = useState<AbaFormRegraFiscalSaida>('cfop');
  const [loading, setLoading] = useState(isEdicao);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState('');
  const [totalRegrasReforma2027, setTotalRegrasReforma2027] = useState(0);
  const [auditoriaAlvo, setAuditoriaAlvo] = useState<AuditoriaReformaAlvo | null>(null);

  const carregarRegra = useCallback(async () => {
    if (!regraNum || !Number.isFinite(regraNum)) return;
    setLoading(true);
    setErro('');
    try {
      const regra = await regrasFiscaisSaidaService.getById(regraNum);
      setRegraCarregada(regra);
      setForm(mapearRegraSaidaParaForm(regra));
    } catch (e) {
      setErro(
        apiErrorMessage(e, {
          fallback: 'Não foi possível carregar a regra fiscal de saída.',
        }),
      );
    } finally {
      setLoading(false);
    }
  }, [regraNum]);

  useEffect(() => {
    if (isEdicao) {
      void carregarRegra();
    } else if (cenarioParam && escopoParam) {
      setForm(criarFormSaidaPorEscopo(escopoParam, cenarioParam));
    }
  }, [isEdicao, carregarRegra, cenarioParam, escopoParam]);

  const cenarioDestino = regraCarregada?.cenario_id ?? cenarioParam;
  const escopoDestino = regraCarregada?.escopo_id ?? escopoParam;

  useEffect(() => {
    if (!cenarioDestino || !escopoDestino) return;
    let ativo = true;
    cenariosFiscaisSaidaService
      .getEscopos(cenarioDestino)
      .then((lista) => {
        if (!ativo) return;
        const encontrado = lista.find((e) => e.id === escopoDestino);
        setNcmEscopo(encontrado?.ncm || '');
      })
      .catch(() => {
        // Silencioso: apenas metadado auxiliar para pré-preenchimento do simulador/vínculo.
      });
    return () => {
      ativo = false;
    };
  }, [cenarioDestino, escopoDestino]);

  const voltarParaLista = () => {
    if (cenarioDestino && escopoDestino) {
      navigate(`/regras-fiscais/saida/cenarios/${cenarioDestino}/escopos/${escopoDestino}`);
    } else if (cenarioDestino) {
      navigate(`/regras-fiscais/saida/cenarios/${cenarioDestino}`);
    } else {
      navigate('/regras-fiscais/saida');
    }
  };

  const handleSave = async () => {
    setErro('');
    const cfop = (form.cfop_venda || '').trim();
    if (!cfop && !form.uf_origem && !form.uf_destino) {
      setErro('Informe ao menos CFOP de venda ou UF origem/destino.');
      return;
    }
    if (form.vigencia_inicio && form.vigencia_fim && form.vigencia_fim < form.vigencia_inicio) {
      setErro('A data final de vigência não pode ser anterior à data inicial.');
      return;
    }
    setSalvando(true);
    try {
      const payload = normalizarFormSaidaParaApi(form, {
        escopoId: escopoDestino,
        cenarioId: cenarioDestino,
      });
      if (isEdicao && regraNum) {
        await regrasFiscaisSaidaService.update(regraNum, payload);
      } else {
        await regrasFiscaisSaidaService.create(payload);
      }
      voltarParaLista();
    } catch (e) {
      setErro(
        apiErrorMessage(e, {
          fallback: 'Não foi possível salvar. Verifique os campos obrigatórios.',
        }),
      );
    } finally {
      setSalvando(false);
    }
  };

  const f = <K extends keyof FormRegraFiscalSaidaView>(k: K, v: FormRegraFiscalSaidaView[K]) =>
    setForm((p) => ({ ...p, [k]: v }));

  const urlSimulador = buildSimuladorSaidaUrl({
    uf_origem: form.uf_origem,
    uf_destino: form.uf_destino,
    ncm: ncmEscopo,
  });

  return (
    <>
      <FormShell
        titulo={
          isEdicao
            ? `Regra Fiscal de Saída #${regraId}`
            : 'Nova Regra Fiscal de Saída'
        }
        subtitulo={
          isEdicao
            ? regraCarregada?.nome || 'Configuração de saída vinculada ao cenário e escopo.'
            : 'Cadastre critérios de UF/CFOP, vigência, tributos atuais e integração Reforma 2027+.'
        }
        onVoltar={voltarParaLista}
        acoesPrincipais={[
          {
            label: salvando ? 'Salvando…' : 'Salvar regra',
            onClick: () => void handleSave(),
            variant: 'primary',
            loading: salvando,
            icon: <Save className="h-4 w-4" />,
          },
        ]}
        acoesSecundarias={[
          {
            label: 'Cancelar',
            onClick: voltarParaLista,
            variant: 'outline',
          },
        ]}
        meta={
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span
              className={
                form.ativo ? 'erp-badge-success text-[10px]' : 'erp-badge-secondary text-[10px]'
              }
            >
              {form.ativo ? 'Ativa' : 'Inativa'}
            </span>
            <VigenciaStatusBadge
              inicio={form.vigencia_inicio || null}
              fim={form.vigencia_fim || null}
              mostrarJanela
            />
            {cenarioDestino ? (
              <Link
                to={`/regras-fiscais/saida/cenarios/${cenarioDestino}`}
                className="erp-badge-secondary text-[10px] hover:underline"
              >
                Cenário #{cenarioDestino}
              </Link>
            ) : null}
            {cenarioDestino && escopoDestino ? (
              <Link
                to={`/regras-fiscais/saida/cenarios/${cenarioDestino}/escopos/${escopoDestino}`}
                className="erp-badge-secondary text-[10px] hover:underline"
              >
                Escopo #{escopoDestino}
                {ncmEscopo ? ` (${ncmEscopo})` : ''}
              </Link>
            ) : null}
          </div>
        }
        rail={
          <div className="space-y-3 text-xs">
            <div className="erp-card p-3 space-y-2">
              <h3 className="text-sm font-semibold">Resumo da Regra</h3>
              <dl className="space-y-1.5 text-muted-foreground">
                <div className="flex justify-between gap-2">
                  <dt>UF Origem → Destino:</dt>
                  <dd className="font-mono text-foreground">
                    {form.uf_origem || '*'} → {form.uf_destino || '*'}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>CFOP venda / ST:</dt>
                  <dd className="font-mono text-foreground">
                    {form.cfop_venda || '—'}
                    {form.cfop_venda_st ? ` / ${form.cfop_venda_st}` : ''}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>Vigência:</dt>
                  <dd className="font-mono text-foreground text-right">
                    {formatarJanelaVigencia(form.vigencia_inicio, form.vigencia_fim)}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>ICMS / CST:</dt>
                  <dd className="font-mono text-foreground">
                    {form.cst_icms || form.csosn || '—'}
                    {form.aliquota_icms ? ` · ${form.aliquota_icms}%` : ''}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>PIS / COFINS:</dt>
                  <dd className="font-mono text-foreground">
                    {form.aliquota_pis ? `${form.aliquota_pis}%` : '—'} /{' '}
                    {form.aliquota_cofins ? `${form.aliquota_cofins}%` : '—'}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>Reforma 2027+ vinculadas:</dt>
                  <dd className="font-mono text-foreground">{totalRegrasReforma2027}</dd>
                </div>
              </dl>
            </div>

            <div className="erp-card p-3 space-y-2">
              <h3 className="text-sm font-semibold">Simulação & Governança</h3>
              <Link
                to={urlSimulador}
                className="erp-btn-outline erp-btn-sm w-full inline-flex items-center justify-center gap-1.5"
                data-testid="btn-simular-regra-form"
              >
                <Calculator className="h-3.5 w-3.5" />
                Simular esta regra (2026–2033)
              </Link>
              <Link
                to="/regras-fiscais/reforma-2027"
                className="erp-btn-outline erp-btn-sm w-full inline-flex items-center justify-center gap-1.5"
              >
                <Scale className="h-3.5 w-3.5" />
                Painel da reforma tributária (2027 em diante)
              </Link>
              {isEdicao && regraNum ? (
                <button
                  type="button"
                  className="erp-btn-outline erp-btn-sm w-full inline-flex items-center justify-center gap-1.5"
                  onClick={() =>
                    setAuditoriaAlvo({
                      modelName: 'regrafiscalsaida',
                      objectId: regraNum,
                      titulo: regraCarregada?.nome || `Regra Saída #${regraNum}`,
                    })
                  }
                >
                  <History className="h-3.5 w-3.5" />
                  Ver Trilha de Auditoria
                </button>
              ) : null}
            </div>
          </div>
        }
      >
        {loading ? (
          <p className="text-sm text-muted-foreground py-6">Carregando configuração da regra…</p>
        ) : (
          <div className="space-y-4">
            {erro ? (
              <p className="rounded border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {erro}
              </p>
            ) : null}

            {/* Bloco dedicado de Identificação & Vigência Temporal (sempre acessível em tela cheia) */}
            <section
              className="erp-card p-4 space-y-3"
              data-testid="bloco-vigencia-identificacao-saida"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-2">
                <div className="flex items-center gap-2">
                  <Calendar className="h-4 w-4 text-primary" />
                  <h2 className="text-sm font-semibold">Identificação e Vigência Temporal</h2>
                </div>
                <VigenciaStatusBadge
                  inicio={form.vigencia_inicio || null}
                  fim={form.vigencia_fim || null}
                />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-sm">
                <div>
                  <label className="erp-label" htmlFor="regra-saida-nome">
                    Nome interno
                  </label>
                  <input
                    id="regra-saida-nome"
                    className="erp-input mt-1 w-full"
                    placeholder="Ex.: Venda SP contribuinte"
                    value={form.nome}
                    onChange={(e) => f('nome', e.target.value)}
                  />
                </div>
                <div>
                  <label className="erp-label" htmlFor="regra-saida-codigo">
                    Código
                  </label>
                  <input
                    id="regra-saida-codigo"
                    className="erp-input mt-1 w-full"
                    placeholder="Opcional"
                    value={form.codigo}
                    onChange={(e) => f('codigo', e.target.value)}
                  />
                </div>
                <div>
                  <label className="erp-label" htmlFor="regra-saida-vig-inicio">
                    Vigência início
                  </label>
                  <input
                    id="regra-saida-vig-inicio"
                    type="date"
                    className="erp-input mt-1 w-full"
                    value={form.vigencia_inicio}
                    onChange={(e) => f('vigencia_inicio', e.target.value)}
                  />
                </div>
                <div>
                  <label className="erp-label" htmlFor="regra-saida-vig-fim">
                    Vigência fim (opcional)
                  </label>
                  <input
                    id="regra-saida-vig-fim"
                    type="date"
                    className="erp-input mt-1 w-full"
                    value={form.vigencia_fim}
                    onChange={(e) => f('vigencia_fim', e.target.value)}
                  />
                </div>
              </div>
              <p className="text-[11px] text-muted-foreground">
                Deixe as datas em branco para regra base permanente (fluxo vigente 2026) ou informe
                a janela temporal para versionamento sem sobreposição.
              </p>
            </section>

            {/* Editor completo em layout de página (sem max-h de modal) */}
            <section className="erp-card p-4 space-y-4">
              <div className="flex flex-wrap gap-1.5 border-b border-border pb-3">
                {ABAS_FORM_REGRA_FISCAL_SAIDA.map((aba) => (
                  <button
                    key={aba.id}
                    type="button"
                    data-testid={`aba-editor-saida-${aba.id}`}
                    className={
                      abaForm === aba.id
                        ? 'erp-btn-primary erp-btn-sm'
                        : 'erp-btn-outline erp-btn-sm'
                    }
                    onClick={() => setAbaForm(aba.id)}
                  >
                    {aba.label}
                  </button>
                ))}
              </div>

              <EditorRegraFiscalSaidaForm
                abaForm={abaForm}
                form={form as unknown as FormRegraFiscalSaida}
                setForm={setForm as unknown as Dispatch<SetStateAction<FormRegraFiscalSaida>>}
                layoutMode="page"
                reforma2027Slot={
                  <RegraSaidaReforma2027Section
                    regraSaidaId={regraNum}
                    ufOrigem={form.uf_origem}
                    ufDestino={form.uf_destino}
                    ncmEscopo={ncmEscopo}
                    onAbrirAuditoria={setAuditoriaAlvo}
                    onCountChange={setTotalRegrasReforma2027}
                  />
                }
              />
            </section>
          </div>
        )}
      </FormShell>

      <AuditoriaReformaSecao alvo={auditoriaAlvo} onClose={() => setAuditoriaAlvo(null)} />
    </>
  );
};

export default RegraFiscalSaidaFormPage;
