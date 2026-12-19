import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { History, Plus, Scale, Trash2 } from 'lucide-react';
import {
  reforma2027Service,
  type AliquotaImpostoSeletivoVigenciaDTO,
  type CatalogoClassificacaoTributariaDTO,
  type CatalogoCstIbsCbsDTO,
  type RegraReformaTributariaDTO,
} from '@/services/api/reforma2027';
import { apiErrorMessage } from '@/services/api/config';
import {
  VigenciaStatusBadge,
  formatarJanelaVigencia,
} from '@/pages/regrasFiscais/VigenciaStatusBadge';
import type { AuditoriaReformaAlvo } from '@/components/fiscal/reforma2027/AuditoriaReformaSecao';
import { InlineConfirmationSection } from '@/components/pattern/InlineConfirmationSection';

type Props = {
  regraSaidaId: number | null;
  ufOrigem: string;
  ufDestino: string;
  ncmEscopo?: string;
  onAbrirAuditoria: (alvo: AuditoriaReformaAlvo) => void;
  onCountChange?: (total: number) => void;
};

export function RegraSaidaReforma2027Section({
  regraSaidaId,
  ufOrigem,
  ufDestino,
  ncmEscopo = '',
  onAbrirAuditoria,
  onCountChange,
}: Props) {
  const [regrasVinculadas, setRegrasVinculadas] = useState<RegraReformaTributariaDTO[]>([]);
  const [csts, setCsts] = useState<CatalogoCstIbsCbsDTO[]>([]);
  const [classificacoes, setClassificacoes] = useState<CatalogoClassificacaoTributariaDTO[]>([]);
  const [aliquotasIS, setAliquotasIS] = useState<AliquotaImpostoSeletivoVigenciaDTO[]>([]);
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState('');
  const [sucesso, setSucesso] = useState('');
  const [excluirPendente, setExcluirPendente] = useState<{ id: number; label: string } | null>(null);

  const [mostrarForm, setMostrarForm] = useState(false);
  const [salvando, setSalvando] = useState(false);
  const [novoForm, setNovoForm] = useState({
    nome: '',
    cst: '',
    classificacao_tributaria: '',
    aliquota_is: '',
    vigencia_inicio: '',
    vigencia_fim: '',
    aliquota_cbs_override: '',
    aliquota_ibs_uf_override: '',
    aliquota_ibs_municipal_override: '',
    reducao_cbs_override: '',
    reducao_ibs_override: '',
    diferimento_cbs: '',
    diferimento_ibs: '',
    credito_presumido_cbs: '',
    credito_presumido_ibs: '',
    fundamento_legal: '',
  });

  const carregar = useCallback(async () => {
    setCarregando(true);
    setErro('');
    try {
      const [cstList, cclassList, isList, regrasList] = await Promise.all([
        reforma2027Service.listarCsts({ ativo: 'true' }),
        reforma2027Service.listarClassificacoes({ ativo: 'true' }),
        reforma2027Service.listarAliquotasIS({ ativo: 'true' }),
        regraSaidaId
          ? reforma2027Service.listarRegrasReforma({ regra_saida_id: regraSaidaId })
          : Promise.resolve([]),
      ]);
      setCsts(cstList);
      setClassificacoes(cclassList);
      setAliquotasIS(isList);
      setRegrasVinculadas(regrasList);
      onCountChange?.(regrasList.length);
    } catch (e) {
      setErro(
        apiErrorMessage(e, {
          fallback: 'Não foi possível carregar os parâmetros estruturados da Reforma 2027+.',
        }),
      );
    } finally {
      setCarregando(false);
    }
  }, [regraSaidaId, onCountChange]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const cstSelecionadoId = Number(novoForm.cst) || null;
  const classificacoesDoCst = useMemo(() => {
    if (!cstSelecionadoId) return classificacoes;
    return classificacoes.filter((c) => c.cst === cstSelecionadoId);
  }, [classificacoes, cstSelecionadoId]);

  const handleCriarVinculo = async () => {
    if (!regraSaidaId) return;
    setErro('');
    setSucesso('');
    if (!novoForm.cst) {
      setErro('Selecione um CST IBS/CBS cadastrado no catálogo.');
      return;
    }
    if (!novoForm.vigencia_inicio) {
      setErro('Informe a data de início de vigência da regra 2027+.');
      return;
    }
    if (novoForm.vigencia_fim && novoForm.vigencia_fim < novoForm.vigencia_inicio) {
      setErro('A data final de vigência não pode ser anterior à data inicial.');
      return;
    }
    setSalvando(true);
    try {
      const ncmLimpo = ncmEscopo.replace(/\D/g, '');
      await reforma2027Service.criarRegraReforma({
        nome:
          novoForm.nome.trim() ||
          `Reforma Saída #${regraSaidaId} (${ufOrigem || '*'}→${ufDestino || '*'})`,
        direcao: 'SAIDA',
        regra_saida: regraSaidaId,
        tipo_escopo: ncmLimpo ? 'NCM' : 'GERAL',
        ncm: ncmLimpo,
        uf_origem: ufOrigem.trim().toUpperCase(),
        uf_destino: ufDestino.trim().toUpperCase(),
        cst: Number(novoForm.cst),
        classificacao_tributaria: novoForm.classificacao_tributaria
          ? Number(novoForm.classificacao_tributaria)
          : null,
        aliquota_is: novoForm.aliquota_is ? Number(novoForm.aliquota_is) : null,
        vigencia_inicio: novoForm.vigencia_inicio,
        vigencia_fim: novoForm.vigencia_fim || null,
        aliquota_cbs_override: novoForm.aliquota_cbs_override.trim() || null,
        aliquota_ibs_uf_override: novoForm.aliquota_ibs_uf_override.trim() || null,
        aliquota_ibs_municipal_override: novoForm.aliquota_ibs_municipal_override.trim() || null,
        reducao_cbs_override: novoForm.reducao_cbs_override.trim() || null,
        reducao_ibs_override: novoForm.reducao_ibs_override.trim() || null,
        diferimento_cbs: novoForm.diferimento_cbs.trim() || null,
        diferimento_ibs: novoForm.diferimento_ibs.trim() || null,
        credito_presumido_cbs: novoForm.credito_presumido_cbs.trim() || null,
        credito_presumido_ibs: novoForm.credito_presumido_ibs.trim() || null,
        fundamento_legal: novoForm.fundamento_legal.trim(),
        ativo: true,
      });
      setMostrarForm(false);
      setNovoForm({
        nome: '',
        cst: '',
        classificacao_tributaria: '',
        aliquota_is: '',
        vigencia_inicio: '',
        vigencia_fim: '',
        aliquota_cbs_override: '',
        aliquota_ibs_uf_override: '',
        aliquota_ibs_municipal_override: '',
        reducao_cbs_override: '',
        reducao_ibs_override: '',
        diferimento_cbs: '',
        diferimento_ibs: '',
        credito_presumido_cbs: '',
        credito_presumido_ibs: '',
        fundamento_legal: '',
      });
      setSucesso('Regra estruturada da Reforma 2027+ vinculada com sucesso.');
      await carregar();
    } catch (e) {
      setErro(
        apiErrorMessage(e, {
          fallback: 'Não foi possível vincular a regra da Reforma 2027+.',
        }),
      );
    } finally {
      setSalvando(false);
    }
  };

  const executarExclusao = async () => {
    if (!excluirPendente) return;
    try {
      await reforma2027Service.excluirRegraReforma(excluirPendente.id);
      setExcluirPendente(null);
      await carregar();
    } catch (e) {
      setErro(apiErrorMessage(e, { fallback: 'Não foi possível excluir o vínculo.' }));
    }
  };

  return (
    <section
      className="rounded-lg border border-primary/25 bg-primary/5 p-4 space-y-3"
      data-testid="secao-reforma-2027-estruturada"
    >
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-border/70 pb-3">
        <div className="flex items-start gap-2">
          <Scale className="h-4 w-4 text-primary mt-0.5 shrink-0" />
          <div>
            <h3 className="text-sm font-semibold">
              Integração Reforma Tributária 2027+ (IBS / CBS / IS — Catálogo Versionado)
            </h3>
            <p className="text-xs text-muted-foreground">
              Vínculos relacionais em banco (`RegraReformaTributaria`) consumidos pelo Motor Dual-Tax
              e pelo XML/DANFE NT 2025.002-RTC. Nenhuma alíquota é fixa em código.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            to="/regras-fiscais/reforma-2027"
            className="erp-btn-outline erp-btn-sm"
          >
            Gerenciar Catálogos 2027+
          </Link>
          {regraSaidaId ? (
            <button
              type="button"
              className="erp-btn-primary erp-btn-sm inline-flex items-center gap-1"
              onClick={() => {
                setErro('');
                setSucesso('');
                setMostrarForm((v) => !v);
              }}
              data-testid="btn-vincular-reforma-2027"
            >
              <Plus className="h-3.5 w-3.5" />
              {mostrarForm ? 'Fechar formulário' : 'Vincular regra 2027+'}
            </button>
          ) : null}
        </div>
      </div>


      <InlineConfirmationSection
        confirmation={excluirPendente ? {
          title: 'Excluir vínculo da Reforma 2027+',
          message: <>{excluirPendente.label} — o vínculo estruturado deixa de valer para esta regra.</>,
          confirmLabel: 'Excluir vínculo',
          destructive: true,
          onConfirm: () => void executarExclusao(),
        } : null}
        onCancel={() => setExcluirPendente(null)}
      />
      {!regraSaidaId ? (
        <p className="text-xs text-muted-foreground">
          Salve esta regra fiscal de saída primeiro para vincular parâmetros estruturados de CST,
          cClassTrib e IBS/CBS/IS por vigência.
        </p>
      ) : null}

      {erro ? (
        <p className="rounded border border-destructive/40 bg-destructive/10 px-3 py-2 text-xs text-destructive">
          {erro}
        </p>
      ) : null}
      {sucesso ? (
        <p className="rounded border border-success/40 bg-success-soft px-3 py-2 text-xs text-success-soft-foreground ">
          {sucesso}
        </p>
      ) : null}

      {mostrarForm && regraSaidaId ? (
        <div
          className="rounded-md border border-border bg-background p-3 space-y-3 text-xs"
          data-testid="form-vinculo-reforma-2027"
        >
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div className="md:col-span-3">
              <label className="erp-label">Nome da regra 2027+</label>
              <input
                className="erp-input mt-1 w-full"
                placeholder="Ex.: Tributação IBS/CBS saída SP 2027+"
                value={novoForm.nome}
                onChange={(e) => setNovoForm((p) => ({ ...p, nome: e.target.value }))}
              />
            </div>

            <div>
              <label className="erp-label">CST IBS/CBS (catálogo) *</label>
              <select
                className="erp-select mt-1 w-full"
                value={novoForm.cst}
                onChange={(e) =>
                  setNovoForm((p) => ({
                    ...p,
                    cst: e.target.value,
                    classificacao_tributaria: '',
                  }))
                }
                data-testid="select-reforma-cst"
              >
                <option value="">— Selecione o CST —</option>
                {csts.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.codigo} — {c.descricao}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="erp-label">Classificação (cClassTrib)</label>
              <select
                className="erp-select mt-1 w-full"
                value={novoForm.classificacao_tributaria}
                onChange={(e) =>
                  setNovoForm((p) => ({ ...p, classificacao_tributaria: e.target.value }))
                }
                data-testid="select-reforma-cclasstrib"
              >
                <option value="">— Nenhuma / opcional —</option>
                {classificacoesDoCst.map((cl) => (
                  <option key={cl.id} value={cl.id}>
                    {cl.codigo} — {cl.descricao}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="erp-label">Imposto Seletivo (IS)</label>
              <select
                className="erp-select mt-1 w-full"
                value={novoForm.aliquota_is}
                onChange={(e) => setNovoForm((p) => ({ ...p, aliquota_is: e.target.value }))}
                data-testid="select-reforma-is"
              >
                <option value="">— Resolver automaticamente por escopo —</option>
                {aliquotasIS.map((ais) => (
                  <option key={ais.id} value={ais.id}>
                    {ais.descricao} ({ais.tipo_escopo}
                    {ais.ncm ? ` ${ais.ncm}` : ''})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="erp-label">Vigência início *</label>
              <input
                type="date"
                className="erp-input mt-1 w-full"
                value={novoForm.vigencia_inicio}
                onChange={(e) =>
                  setNovoForm((p) => ({ ...p, vigencia_inicio: e.target.value }))
                }
                data-testid="input-reforma-vigencia-inicio"
              />
            </div>

            <div>
              <label className="erp-label">Vigência fim (opcional)</label>
              <input
                type="date"
                className="erp-input mt-1 w-full"
                value={novoForm.vigencia_fim}
                onChange={(e) => setNovoForm((p) => ({ ...p, vigencia_fim: e.target.value }))}
              />
            </div>

            <div>
              <label className="erp-label">Fundamento legal</label>
              <input
                className="erp-input mt-1 w-full"
                placeholder="Ex.: LC 214/2025"
                value={novoForm.fundamento_legal}
                onChange={(e) =>
                  setNovoForm((p) => ({ ...p, fundamento_legal: e.target.value }))
                }
              />
            </div>
          </div>

          <div className="border-t border-border/60 pt-3">
            <p className="text-[11px] font-medium text-muted-foreground mb-2">
              Overrides opcionais (%) — deixe em branco para resolver automaticamente pelas tabelas
              de alíquotas vigentes (CBS / IBS UF / IBS Municipal):
            </p>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
              <div>
                <label className="erp-label">CBS override (%)</label>
                <input
                  className="erp-input mt-1 w-full"
                  placeholder="Tabela vigente"
                  value={novoForm.aliquota_cbs_override}
                  onChange={(e) =>
                    setNovoForm((p) => ({ ...p, aliquota_cbs_override: e.target.value }))
                  }
                />
              </div>
              <div>
                <label className="erp-label">IBS UF override (%)</label>
                <input
                  className="erp-input mt-1 w-full"
                  placeholder="Tabela vigente"
                  value={novoForm.aliquota_ibs_uf_override}
                  onChange={(e) =>
                    setNovoForm((p) => ({ ...p, aliquota_ibs_uf_override: e.target.value }))
                  }
                />
              </div>
              <div>
                <label className="erp-label">IBS Mun. override (%)</label>
                <input
                  className="erp-input mt-1 w-full"
                  placeholder="Tabela vigente"
                  value={novoForm.aliquota_ibs_municipal_override}
                  onChange={(e) =>
                    setNovoForm((p) => ({
                      ...p,
                      aliquota_ibs_municipal_override: e.target.value,
                    }))
                  }
                />
              </div>
              <div>
                <label className="erp-label">Redução CBS (%)</label>
                <input
                  className="erp-input mt-1 w-full"
                  placeholder="Catálogo cClassTrib"
                  value={novoForm.reducao_cbs_override}
                  onChange={(e) =>
                    setNovoForm((p) => ({ ...p, reducao_cbs_override: e.target.value }))
                  }
                />
              </div>
              <div>
                <label className="erp-label">Redução IBS (%)</label>
                <input
                  className="erp-input mt-1 w-full"
                  placeholder="Catálogo cClassTrib"
                  value={novoForm.reducao_ibs_override}
                  onChange={(e) =>
                    setNovoForm((p) => ({ ...p, reducao_ibs_override: e.target.value }))
                  }
                />
              </div>
              <div>
                <label className="erp-label">Diferimento CBS (%)</label>
                <input
                  className="erp-input mt-1 w-full"
                  value={novoForm.diferimento_cbs}
                  onChange={(e) =>
                    setNovoForm((p) => ({ ...p, diferimento_cbs: e.target.value }))
                  }
                />
              </div>
              <div>
                <label className="erp-label">Diferimento IBS (%)</label>
                <input
                  className="erp-input mt-1 w-full"
                  value={novoForm.diferimento_ibs}
                  onChange={(e) =>
                    setNovoForm((p) => ({ ...p, diferimento_ibs: e.target.value }))
                  }
                />
              </div>
              <div>
                <label className="erp-label">Créd. presumido CBS (%)</label>
                <input
                  className="erp-input mt-1 w-full"
                  value={novoForm.credito_presumido_cbs}
                  onChange={(e) =>
                    setNovoForm((p) => ({ ...p, credito_presumido_cbs: e.target.value }))
                  }
                />
              </div>
              <div>
                <label className="erp-label">Créd. presumido IBS (%)</label>
                <input
                  className="erp-input mt-1 w-full"
                  value={novoForm.credito_presumido_ibs}
                  onChange={(e) =>
                    setNovoForm((p) => ({ ...p, credito_presumido_ibs: e.target.value }))
                  }
                />
              </div>
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              className="erp-btn-outline erp-btn-sm"
              onClick={() => setMostrarForm(false)}
            >
              Cancelar
            </button>
            <button
              type="button"
              className="erp-btn-primary erp-btn-sm"
              disabled={salvando}
              onClick={() => void handleCriarVinculo()}
              data-testid="btn-salvar-vinculo-reforma-2027"
            >
              {salvando ? 'Vinculando…' : 'Salvar vínculo 2027+'}
            </button>
          </div>
        </div>
      ) : null}

      {regraSaidaId ? (
        carregando ? (
          <p className="text-xs text-muted-foreground">Carregando regras 2027+ vinculadas…</p>
        ) : regrasVinculadas.length === 0 ? (
          <p className="text-xs text-muted-foreground">
            Nenhuma regra estruturada 2027+ vinculada diretamente a esta regra de saída. O motor
            Dual-Tax continuará resolvendo por escopo/NCM ou pelo bloco JSON de compatibilidade
            abaixo.
          </p>
        ) : (
          <div className="overflow-x-auto rounded border border-border bg-background">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="py-2 px-2">Regra</th>
                  <th className="py-2 px-2">CST / cClassTrib</th>
                  <th className="py-2 px-2">Overrides CBS / IBS / IS</th>
                  <th className="py-2 px-2">Vigência</th>
                  <th className="py-2 px-2 text-right">Ações</th>
                </tr>
              </thead>
              <tbody>
                {regrasVinculadas.map((r) => (
                  <tr key={r.id} className="border-b border-border/60">
                    <td className="py-2 px-2 font-medium">{r.nome}</td>
                    <td className="py-2 px-2 font-mono">
                      CST {r.cst_codigo || r.cst}
                      {r.classificacao_codigo ? ` / ${r.classificacao_codigo}` : ''}
                    </td>
                    <td className="py-2 px-2 font-mono text-[11px] text-muted-foreground">
                      {[
                        r.aliquota_cbs_override ? `CBS ${r.aliquota_cbs_override}%` : null,
                        r.aliquota_ibs_uf_override ? `IBS UF ${r.aliquota_ibs_uf_override}%` : null,
                        r.aliquota_ibs_municipal_override
                          ? `IBS Mun ${r.aliquota_ibs_municipal_override}%`
                          : null,
                        r.aliquota_is ? `IS #${r.aliquota_is}` : null,
                      ]
                        .filter(Boolean)
                        .join(' · ') || 'Tabelas vigentes'}
                    </td>
                    <td className="py-2 px-2">
                      <div className="flex flex-col gap-0.5">
                        <VigenciaStatusBadge inicio={r.vigencia_inicio} fim={r.vigencia_fim} />
                        <span className="font-mono text-[10px] text-muted-foreground">
                          {formatarJanelaVigencia(r.vigencia_inicio, r.vigencia_fim)}
                        </span>
                      </div>
                    </td>
                    <td className="py-2 px-2 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                          onClick={() =>
                            onAbrirAuditoria({
                              modelName: 'regrareformatributaria',
                              objectId: r.id,
                              titulo: r.nome,
                            })
                          }
                        >
                          <History className="h-3 w-3" />
                          Auditoria
                        </button>
                        <button
                          type="button"
                          className="erp-btn-ghost erp-btn-sm text-destructive"
                          title="Excluir vínculo 2027+"
                          onClick={() => setExcluirPendente({ id: r.id, label: `Vínculo Reforma 2027+ #${r.id}` })}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : null}
    </section>
  );
}
