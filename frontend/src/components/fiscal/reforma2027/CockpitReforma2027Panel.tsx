import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Calculator,
  Calendar,
  ExternalLink,
  FileSpreadsheet,
  History,
  Layers,
  Plus,
  RefreshCw,
  Scale,
} from 'lucide-react';
import {
  classificarStatusVigencia,
  detectarSobreposicoesVigencia,
  reforma2027Service,
  type AliquotaIbsCbsVigenciaDTO,
  type AliquotaIcmsUFDTO,
  type AliquotaImpostoSeletivoVigenciaDTO,
  type CalendarioTransicaoReformaDTO,
  type CatalogoClassificacaoTributariaDTO,
  type CatalogoCstIbsCbsDTO,
  type FaseTransicaoReforma,
  type ModalidadeCalculoIS,
  type RegraReformaTributariaDTO,
  type StatusVigencia,
  type TipoEscopoReforma,
  type TributoIbsCbs,
} from '@/services/api/reforma2027';
import {
  AuditoriaReformaDrawer,
  type AuditoriaReformaAlvo,
} from '@/components/fiscal/reforma2027/AuditoriaReformaDrawer';

export type SubAbaCockpit = 'calendario' | 'catalogos' | 'aliquotas' | 'regras';

export interface CockpitSimularParams {
  direcao?: 'SAIDA' | 'ENTRADA';
  data_operacao?: string;
  uf_origem?: string;
  uf_destino?: string;
  ncm?: string;
}

export interface CockpitReforma2027PanelProps {
  initialSubAba?: SubAbaCockpit;
  onSubAbaChange?: (aba: SubAbaCockpit) => void;
  onSimularContexto?: (params: CockpitSimularParams) => void;
  onAbrirRegraSaida?: (regraId: number) => void;
}

function VigenciaBadge({
  inicio,
  fim,
  dataRef,
  sobreposta = false,
}: {
  inicio: string | null;
  fim: string | null;
  dataRef: string;
  sobreposta?: boolean;
}) {
  const st: StatusVigencia = classificarStatusVigencia(inicio, fim, dataRef);
  const styles: Record<StatusVigencia, string> = {
    ATIVA: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400 border-emerald-500/30',
    FUTURA: 'bg-blue-500/15 text-blue-700 dark:text-blue-400 border-blue-500/30',
    EXPIRADA: 'bg-muted text-muted-foreground border-border',
    BASE_SEM_DATA: 'bg-slate-500/15 text-slate-700 dark:text-slate-300 border-slate-500/30',
  };
  const labels: Record<StatusVigencia, string> = {
    ATIVA: 'Vigente',
    FUTURA: 'Futura',
    EXPIRADA: 'Expirada',
    BASE_SEM_DATA: 'Base',
  };
  return (
    <div className="inline-flex flex-wrap items-center gap-1">
      <span className={`inline-flex rounded border px-1.5 py-0.5 text-[10px] font-semibold ${styles[st]}`}>
        {labels[st]}
      </span>
      {sobreposta ? (
        <span
          className="inline-flex items-center gap-0.5 rounded border border-red-500/40 bg-red-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-red-700 dark:text-red-400"
          data-testid="badge-sobreposicao"
        >
          <AlertTriangle className="h-2.5 w-2.5" />
          Sobreposição
        </span>
      ) : null}
    </div>
  );
}

function formatarJanela(inicio: string | null, fim: string | null): string {
  if (!inicio && !fim) return 'Sem data (base)';
  return `${inicio || '∞'} → ${fim || 'aberto'}`;
}

export function CockpitReforma2027Panel({
  initialSubAba = 'calendario',
  onSubAbaChange,
  onSimularContexto,
  onAbrirRegraSaida,
}: CockpitReforma2027PanelProps = {}) {
  const [subAba, setSubAba] = useState<SubAbaCockpit>(initialSubAba);

  useEffect(() => {
    setSubAba(initialSubAba);
  }, [initialSubAba]);

  const selecionarSubAba = (aba: SubAbaCockpit) => {
    setSubAba(aba);
    onSubAbaChange?.(aba);
  };
  const [dataRef, setDataRef] = useState(() => new Date().toISOString().slice(0, 10));
  const [filtrarVigentesNaData, setFiltrarVigentesNaData] = useState(false);

  const [calendarios, setCalendarios] = useState<CalendarioTransicaoReformaDTO[]>([]);
  const [csts, setCsts] = useState<CatalogoCstIbsCbsDTO[]>([]);
  const [classificacoes, setClassificacoes] = useState<CatalogoClassificacaoTributariaDTO[]>([]);
  const [aliquotasIbsCbs, setAliquotasIbsCbs] = useState<AliquotaIbsCbsVigenciaDTO[]>([]);
  const [aliquotasIS, setAliquotasIS] = useState<AliquotaImpostoSeletivoVigenciaDTO[]>([]);
  const [aliquotasIcmsUf, setAliquotasIcmsUf] = useState<AliquotaIcmsUFDTO[]>([]);
  const [regrasReforma, setRegrasReforma] = useState<RegraReformaTributariaDTO[]>([]);

  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [sucesso, setSucesso] = useState<string | null>(null);
  const [auditoriaAlvo, setAuditoriaAlvo] = useState<AuditoriaReformaAlvo | null>(null);

  // Formulários enxutos de cadastro (sem valores/alíquotas hardcoded)
  const [showNovoCal, setShowNovoCal] = useState(false);
  const [calForm, setCalForm] = useState({
    nome: '',
    fase: 'TRANSICAO_FEDERAL' as FaseTransicaoReforma,
    vigencia_inicio: '',
    vigencia_fim: '',
    fator_pis_cofins: '',
    fator_icms: '',
    fator_cbs: '',
    fator_ibs_uf: '',
    fator_ibs_municipal: '',
    cbs_ativa: false,
    ibs_ativo: false,
    is_ativo: false,
    compensavel_com_tributos_atuais: false,
    fundamento_legal: '',
  });

  const [showNovoCst, setShowNovoCst] = useState(false);
  const [cstForm, setCstForm] = useState({
    codigo: '',
    descricao: '',
    vigencia_inicio: '',
    vigencia_fim: '',
    tributado_integralmente: false,
    permite_reducao_aliquota: false,
    permite_diferimento: false,
    permite_credito_presumido: false,
    isento_ou_imune: false,
    exige_classificacao_tributaria: true,
    fundamento_legal: '',
  });

  const [showNovaAliq, setShowNovaAliq] = useState(false);
  const [aliqForm, setAliqForm] = useState({
    tributo: 'CBS' as TributoIbsCbs,
    uf: '',
    codigo_municipio_ibge: '',
    nome_localidade: '',
    aliquota: '',
    vigencia_inicio: '',
    vigencia_fim: '',
    fundamento_legal: '',
  });

  const [showNovoIS, setShowNovoIS] = useState(false);
  const [isForm, setIsForm] = useState({
    descricao: '',
    tipo_escopo: 'NCM' as TipoEscopoReforma,
    ncm: '',
    modalidade_calculo: 'AD_VALOREM' as ModalidadeCalculoIS,
    aliquota_ad_valorem: '',
    valor_especifico_unidade: '',
    unidade_tributavel: '',
    vigencia_inicio: '',
    vigencia_fim: '',
    fundamento_legal: '',
  });

  const carregarDados = useCallback(async () => {
    setCarregando(true);
    setErro(null);
    const vigParam = filtrarVigentesNaData ? { vigente_em: dataRef } : undefined;
    try {
      const [cals, cstList, cclassList, ibsCbsList, isList, icmsList, regrasList] = await Promise.all([
        reforma2027Service.listarCalendarios(vigParam),
        reforma2027Service.listarCsts(vigParam),
        reforma2027Service.listarClassificacoes(vigParam),
        reforma2027Service.listarAliquotasIbsCbs(vigParam),
        reforma2027Service.listarAliquotasIS(vigParam),
        reforma2027Service.listarAliquotasIcmsUf(vigParam),
        reforma2027Service.listarRegrasReforma(vigParam),
      ]);
      setCalendarios(cals);
      setCsts(cstList);
      setClassificacoes(cclassList);
      setAliquotasIbsCbs(ibsCbsList);
      setAliquotasIS(isList);
      setAliquotasIcmsUf(icmsList);
      setRegrasReforma(regrasList);
    } catch {
      setErro('Erro ao carregar dados do Cockpit Reforma Tributária 2027+.');
    } finally {
      setCarregando(false);
    }
  }, [dataRef, filtrarVigentesNaData]);

  useEffect(() => {
    void carregarDados();
  }, [carregarDados]);

  const conflitosCal = useMemo(
    () => detectarSobreposicoesVigencia(calendarios, (c) => String(c.empresa ?? 'NACIONAL')),
    [calendarios],
  );
  const conflitosCst = useMemo(
    () => detectarSobreposicoesVigencia(csts, (c) => c.codigo),
    [csts],
  );
  const conflitosAliq = useMemo(
    () =>
      detectarSobreposicoesVigencia(
        aliquotasIbsCbs,
        (a) => `${a.tributo}:${a.uf}:${a.codigo_municipio_ibge}`,
      ),
    [aliquotasIbsCbs],
  );
  const conflitosIcms = useMemo(
    () => detectarSobreposicoesVigencia(aliquotasIcmsUf, (a) => a.uf),
    [aliquotasIcmsUf],
  );

  const salvarCalendario = async () => {
    setErro(null);
    setSucesso(null);
    try {
      await reforma2027Service.criarCalendario({
        nome: calForm.nome.trim(),
        fase: calForm.fase,
        vigencia_inicio: calForm.vigencia_inicio,
        vigencia_fim: calForm.vigencia_fim || null,
        fator_pis_cofins: calForm.fator_pis_cofins || null,
        fator_icms: calForm.fator_icms || null,
        fator_cbs: calForm.fator_cbs || null,
        fator_ibs_uf: calForm.fator_ibs_uf || null,
        fator_ibs_municipal: calForm.fator_ibs_municipal || null,
        cbs_ativa: calForm.cbs_ativa,
        ibs_ativo: calForm.ibs_ativo,
        is_ativo: calForm.is_ativo,
        compensavel_com_tributos_atuais: calForm.compensavel_com_tributos_atuais,
        fundamento_legal: calForm.fundamento_legal.trim(),
      });
      setShowNovoCal(false);
      setSucesso('Período do calendário de transição cadastrado com sucesso.');
      await carregarDados();
    } catch (e: unknown) {
      const resp = (e as { response?: { data?: Record<string, unknown> } })?.response?.data;
      setErro(resp ? JSON.stringify(resp) : 'Erro ao cadastrar calendário.');
    }
  };

  const salvarCst = async () => {
    setErro(null);
    setSucesso(null);
    try {
      await reforma2027Service.criarCst({
        codigo: cstForm.codigo.trim(),
        descricao: cstForm.descricao.trim(),
        vigencia_inicio: cstForm.vigencia_inicio,
        vigencia_fim: cstForm.vigencia_fim || null,
        tributado_integralmente: cstForm.tributado_integralmente,
        permite_reducao_aliquota: cstForm.permite_reducao_aliquota,
        permite_diferimento: cstForm.permite_diferimento,
        permite_credito_presumido: cstForm.permite_credito_presumido,
        isento_ou_imune: cstForm.isento_ou_imune,
        exige_classificacao_tributaria: cstForm.exige_classificacao_tributaria,
        fundamento_legal: cstForm.fundamento_legal.trim(),
      });
      setShowNovoCst(false);
      setSucesso('CST IBS/CBS cadastrado no catálogo.');
      await carregarDados();
    } catch (e: unknown) {
      const resp = (e as { response?: { data?: Record<string, unknown> } })?.response?.data;
      setErro(resp ? JSON.stringify(resp) : 'Erro ao cadastrar CST.');
    }
  };

  const salvarAliquotaIbsCbs = async () => {
    setErro(null);
    setSucesso(null);
    try {
      await reforma2027Service.criarAliquotaIbsCbs({
        tributo: aliqForm.tributo,
        uf: aliqForm.uf.trim().toUpperCase(),
        codigo_municipio_ibge: aliqForm.codigo_municipio_ibge.replace(/\D/g, ''),
        nome_localidade: aliqForm.nome_localidade.trim(),
        aliquota: aliqForm.aliquota,
        vigencia_inicio: aliqForm.vigencia_inicio,
        vigencia_fim: aliqForm.vigencia_fim || null,
        fundamento_legal: aliqForm.fundamento_legal.trim(),
      });
      setShowNovaAliq(false);
      setSucesso('Alíquota IBS/CBS por vigência cadastrada.');
      await carregarDados();
    } catch (e: unknown) {
      const resp = (e as { response?: { data?: Record<string, unknown> } })?.response?.data;
      setErro(resp ? JSON.stringify(resp) : 'Erro ao cadastrar alíquota IBS/CBS.');
    }
  };

  const salvarAliquotaIS = async () => {
    setErro(null);
    setSucesso(null);
    try {
      await reforma2027Service.criarAliquotaIS({
        descricao: isForm.descricao.trim(),
        tipo_escopo: isForm.tipo_escopo,
        ncm: isForm.ncm.replace(/\D/g, ''),
        modalidade_calculo: isForm.modalidade_calculo,
        aliquota_ad_valorem: isForm.aliquota_ad_valorem || null,
        valor_especifico_unidade: isForm.valor_especifico_unidade || null,
        unidade_tributavel: isForm.unidade_tributavel.trim(),
        vigencia_inicio: isForm.vigencia_inicio,
        vigencia_fim: isForm.vigencia_fim || null,
        fundamento_legal: isForm.fundamento_legal.trim(),
      });
      setShowNovoIS(false);
      setSucesso('Alíquota de Imposto Seletivo (IS) cadastrada.');
      await carregarDados();
    } catch (e: unknown) {
      const resp = (e as { response?: { data?: Record<string, unknown> } })?.response?.data;
      setErro(resp ? JSON.stringify(resp) : 'Erro ao cadastrar alíquota IS.');
    }
  };

  return (
    <div className="space-y-4" data-testid="cockpit-reforma-2027-panel">
      {/* Barra de controle de data de referência e sub-abas */}
      <div className="rounded-lg border border-border bg-card p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold">
              Cockpit Fiscal — Vigências, Catálogos Oficiais, Alíquotas e Calendário (2027+)
            </h2>
            <p className="text-xs text-muted-foreground">
              Todas as vigências, fatores e alíquotas são versionados no banco com trilha de auditoria.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <label className="erp-label" htmlFor="cockpit-data-ref">
              Data de referência:
            </label>
            <input
              id="cockpit-data-ref"
              type="date"
              className="erp-input w-36"
              value={dataRef}
              onChange={(e) => setDataRef(e.target.value)}
            />
            <label className="inline-flex items-center gap-1.5 text-muted-foreground">
              <input
                type="checkbox"
                checked={filtrarVigentesNaData}
                onChange={(e) => setFiltrarVigentesNaData(e.target.checked)}
              />
              Somente vigentes na data
            </label>
            <button
              type="button"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
              onClick={() => void carregarDados()}
              disabled={carregando}
            >
              <RefreshCw className={`h-3.5 w-3.5 ${carregando ? 'animate-spin' : ''}`} />
              Atualizar
            </button>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 border-t border-border pt-3">
          {(
            [
              { id: 'calendario', label: `Calendário (${calendarios.length})`, icon: Calendar },
              {
                id: 'catalogos',
                label: `CST & cClassTrib (${csts.length}/${classificacoes.length})`,
                icon: Layers,
              },
              {
                id: 'aliquotas',
                label: `Alíquotas CBS/IBS/IS/ICMS (${aliquotasIbsCbs.length + aliquotasIS.length + aliquotasIcmsUf.length})`,
                icon: FileSpreadsheet,
              },
              { id: 'regras', label: `Regras Reforma (${regrasReforma.length})`, icon: Scale },
            ] as const
          ).map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              data-testid={`cockpit-tab-${id}`}
              onClick={() => selecionarSubAba(id)}
              className={`inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium ${
                subAba === id
                  ? 'border-primary bg-primary/10 text-primary'
                  : 'border-border bg-background text-muted-foreground hover:text-foreground'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </button>
          ))}
        </div>

        {erro ? (
          <p className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-xs text-destructive">
            {erro}
          </p>
        ) : null}
        {sucesso ? (
          <p className="rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-700 dark:text-emerald-400">
            {sucesso}
          </p>
        ) : null}
      </div>

      {/* Sub-aba 1: Calendário de Transição */}
      {subAba === 'calendario' ? (
        <div className="rounded-lg border border-border bg-card p-4 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold">Calendário de Transição Tributária</h3>
            <button
              type="button"
              className="erp-btn-primary erp-btn-sm inline-flex items-center gap-1"
              onClick={() => setShowNovoCal((v) => !v)}
            >
              <Plus className="h-3.5 w-3.5" />
              Nova vigência
            </button>
          </div>

          {showNovoCal ? (
            <div className="rounded-md border border-border bg-muted/20 p-3 space-y-3 text-xs">
              <div className="grid grid-cols-1 md:grid-cols-4 gap-2">
                <input
                  className="erp-input"
                  placeholder="Nome do período"
                  value={calForm.nome}
                  onChange={(e) => setCalForm({ ...calForm, nome: e.target.value })}
                />
                <select
                  className="erp-select"
                  value={calForm.fase}
                  onChange={(e) => setCalForm({ ...calForm, fase: e.target.value as FaseTransicaoReforma })}
                >
                  <option value="TESTE">Fase de teste</option>
                  <option value="TRANSICAO_FEDERAL">Transição federal</option>
                  <option value="TRANSICAO_GRADUAL">Transição gradual</option>
                  <option value="REGIME_PLENO">Regime pleno</option>
                  <option value="PERSONALIZADA">Personalizada</option>
                </select>
                <input
                  type="date"
                  className="erp-input"
                  value={calForm.vigencia_inicio}
                  onChange={(e) => setCalForm({ ...calForm, vigencia_inicio: e.target.value })}
                />
                <input
                  type="date"
                  className="erp-input"
                  value={calForm.vigencia_fim}
                  onChange={(e) => setCalForm({ ...calForm, vigencia_fim: e.target.value })}
                />
              </div>
              <div className="grid grid-cols-2 md:grid-cols-5 gap-2">
                <input
                  className="erp-input"
                  placeholder="Fator PIS/COFINS %"
                  value={calForm.fator_pis_cofins}
                  onChange={(e) => setCalForm({ ...calForm, fator_pis_cofins: e.target.value })}
                />
                <input
                  className="erp-input"
                  placeholder="Fator ICMS %"
                  value={calForm.fator_icms}
                  onChange={(e) => setCalForm({ ...calForm, fator_icms: e.target.value })}
                />
                <input
                  className="erp-input"
                  placeholder="Fator CBS %"
                  value={calForm.fator_cbs}
                  onChange={(e) => setCalForm({ ...calForm, fator_cbs: e.target.value })}
                />
                <input
                  className="erp-input"
                  placeholder="Fator IBS UF %"
                  value={calForm.fator_ibs_uf}
                  onChange={(e) => setCalForm({ ...calForm, fator_ibs_uf: e.target.value })}
                />
                <input
                  className="erp-input"
                  placeholder="Fator IBS Mun %"
                  value={calForm.fator_ibs_municipal}
                  onChange={(e) => setCalForm({ ...calForm, fator_ibs_municipal: e.target.value })}
                />
              </div>
              <div className="flex flex-wrap items-center gap-4">
                <label className="inline-flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={calForm.cbs_ativa}
                    onChange={(e) => setCalForm({ ...calForm, cbs_ativa: e.target.checked })}
                  />
                  CBS ativa
                </label>
                <label className="inline-flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={calForm.ibs_ativo}
                    onChange={(e) => setCalForm({ ...calForm, ibs_ativo: e.target.checked })}
                  />
                  IBS ativo
                </label>
                <label className="inline-flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={calForm.is_ativo}
                    onChange={(e) => setCalForm({ ...calForm, is_ativo: e.target.checked })}
                  />
                  IS ativo
                </label>
                <label className="inline-flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={calForm.compensavel_com_tributos_atuais}
                    onChange={(e) =>
                      setCalForm({ ...calForm, compensavel_com_tributos_atuais: e.target.checked })
                    }
                  />
                  Compensável com tributos atuais
                </label>
                <input
                  className="erp-input flex-1 min-w-[180px]"
                  placeholder="Fundamento legal"
                  value={calForm.fundamento_legal}
                  onChange={(e) => setCalForm({ ...calForm, fundamento_legal: e.target.value })}
                />
                <button type="button" className="erp-btn-primary erp-btn-sm" onClick={() => void salvarCalendario()}>
                  Salvar
                </button>
              </div>
            </div>
          ) : null}

          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="py-2 pr-2">Período / Nome</th>
                  <th className="py-2 pr-2">Fase</th>
                  <th className="py-2 pr-2">Vigência</th>
                  <th className="py-2 pr-2">Status</th>
                  <th className="py-2 pr-2">PIS/COFINS</th>
                  <th className="py-2 pr-2">ICMS</th>
                  <th className="py-2 pr-2">CBS</th>
                  <th className="py-2 pr-2">IBS UF/Mun</th>
                  <th className="py-2 pr-2">Ativação</th>
                  <th className="py-2 text-right">Auditoria</th>
                </tr>
              </thead>
              <tbody>
                {calendarios.length === 0 ? (
                  <tr>
                    <td colSpan={10} className="py-4 text-center text-muted-foreground">
                      Nenhum período de transição cadastrado para o filtro atual.
                    </td>
                  </tr>
                ) : (
                  calendarios.map((cal) => (
                    <tr key={cal.id} className="border-b border-border/60">
                      <td className="py-2 pr-2 font-medium">{cal.nome}</td>
                      <td className="py-2 pr-2 font-mono text-[11px]">{cal.fase}</td>
                      <td className="py-2 pr-2 font-mono text-[11px]">
                        {formatarJanela(cal.vigencia_inicio, cal.vigencia_fim)}
                      </td>
                      <td className="py-2 pr-2">
                        <VigenciaBadge
                          inicio={cal.vigencia_inicio}
                          fim={cal.vigencia_fim}
                          dataRef={dataRef}
                          sobreposta={conflitosCal.has(cal.id)}
                        />
                      </td>
                      <td className="py-2 pr-2 font-mono">{cal.fator_pis_cofins ?? '—'}%</td>
                      <td className="py-2 pr-2 font-mono">{cal.fator_icms ?? '—'}%</td>
                      <td className="py-2 pr-2 font-mono">{cal.fator_cbs ?? '—'}%</td>
                      <td className="py-2 pr-2 font-mono">
                        {cal.fator_ibs_uf ?? '—'}% / {cal.fator_ibs_municipal ?? '—'}%
                      </td>
                      <td className="py-2 pr-2 text-[11px]">
                        {[
                          cal.cbs_ativa ? 'CBS' : null,
                          cal.ibs_ativo ? 'IBS' : null,
                          cal.is_ativo ? 'IS' : null,
                          cal.compensavel_com_tributos_atuais ? 'Compensável' : null,
                        ]
                          .filter(Boolean)
                          .join(' · ') || '—'}
                      </td>
                      <td className="py-2 text-right">
                        <div className="inline-flex items-center justify-end gap-1.5">
                          {onSimularContexto ? (
                            <button
                              type="button"
                              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                              data-testid={`btn-simular-calendario-${cal.id}`}
                              onClick={() =>
                                onSimularContexto({
                                  direcao: 'SAIDA',
                                  data_operacao: cal.vigencia_inicio || undefined,
                                })
                              }
                            >
                              <Calculator className="h-3 w-3" />
                              Simular
                            </button>
                          ) : null}
                          <button
                            type="button"
                            className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                            onClick={() =>
                              setAuditoriaAlvo({
                                modelName: 'calendariotransicaoreforma',
                                objectId: cal.id,
                                titulo: cal.nome,
                              })
                            }
                          >
                            <History className="h-3 w-3" />
                            Auditoria
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}

      {/* Sub-aba 2: Catálogos CST & cClassTrib */}
      {subAba === 'catalogos' ? (
        <div className="space-y-4">
          <div className="rounded-lg border border-border bg-card p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold">Catálogo Oficial CST IBS/CBS</h3>
              <button
                type="button"
                className="erp-btn-primary erp-btn-sm inline-flex items-center gap-1"
                onClick={() => setShowNovoCst((v) => !v)}
              >
                <Plus className="h-3.5 w-3.5" />
                Novo CST
              </button>
            </div>
            {showNovoCst ? (
              <div className="rounded-md border border-border bg-muted/20 p-3 space-y-2 text-xs">
                <div className="grid grid-cols-1 md:grid-cols-4 gap-2">
                  <input
                    className="erp-input font-mono"
                    placeholder="Código CST (ex.: 000)"
                    value={cstForm.codigo}
                    onChange={(e) => setCstForm({ ...cstForm, codigo: e.target.value })}
                  />
                  <input
                    className="erp-input"
                    placeholder="Descrição"
                    value={cstForm.descricao}
                    onChange={(e) => setCstForm({ ...cstForm, descricao: e.target.value })}
                  />
                  <input
                    type="date"
                    className="erp-input"
                    value={cstForm.vigencia_inicio}
                    onChange={(e) => setCstForm({ ...cstForm, vigencia_inicio: e.target.value })}
                  />
                  <input
                    type="date"
                    className="erp-input"
                    value={cstForm.vigencia_fim}
                    onChange={(e) => setCstForm({ ...cstForm, vigencia_fim: e.target.value })}
                  />
                </div>
                <div className="flex flex-wrap items-center gap-3">
                  <label className="inline-flex items-center gap-1">
                    <input
                      type="checkbox"
                      checked={cstForm.permite_reducao_aliquota}
                      onChange={(e) => setCstForm({ ...cstForm, permite_reducao_aliquota: e.target.checked })}
                    />
                    Permite redução
                  </label>
                  <label className="inline-flex items-center gap-1">
                    <input
                      type="checkbox"
                      checked={cstForm.permite_diferimento}
                      onChange={(e) => setCstForm({ ...cstForm, permite_diferimento: e.target.checked })}
                    />
                    Permite diferimento
                  </label>
                  <label className="inline-flex items-center gap-1">
                    <input
                      type="checkbox"
                      checked={cstForm.permite_credito_presumido}
                      onChange={(e) => setCstForm({ ...cstForm, permite_credito_presumido: e.target.checked })}
                    />
                    Permite créd. presumido
                  </label>
                  <label className="inline-flex items-center gap-1">
                    <input
                      type="checkbox"
                      checked={cstForm.isento_ou_imune}
                      onChange={(e) => setCstForm({ ...cstForm, isento_ou_imune: e.target.checked })}
                    />
                    Isento/Imune
                  </label>
                  <button type="button" className="erp-btn-primary erp-btn-sm" onClick={() => void salvarCst()}>
                    Salvar CST
                  </button>
                </div>
              </div>
            ) : null}
            <div className="overflow-x-auto">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="border-b border-border text-left text-muted-foreground">
                    <th className="py-2 pr-2">CST</th>
                    <th className="py-2 pr-2">Descrição</th>
                    <th className="py-2 pr-2">Vigência</th>
                    <th className="py-2 pr-2">Status</th>
                    <th className="py-2 pr-2">Elegibilidade</th>
                    <th className="py-2 text-right">Auditoria</th>
                  </tr>
                </thead>
                <tbody>
                  {csts.map((c) => (
                    <tr key={c.id} className="border-b border-border/60">
                      <td className="py-2 pr-2 font-mono font-semibold">{c.codigo}</td>
                      <td className="py-2 pr-2">{c.descricao}</td>
                      <td className="py-2 pr-2 font-mono text-[11px]">
                        {formatarJanela(c.vigencia_inicio, c.vigencia_fim)}
                      </td>
                      <td className="py-2 pr-2">
                        <VigenciaBadge
                          inicio={c.vigencia_inicio}
                          fim={c.vigencia_fim}
                          dataRef={dataRef}
                          sobreposta={conflitosCst.has(c.id)}
                        />
                      </td>
                      <td className="py-2 pr-2 text-[11px]">
                        {[
                          c.tributado_integralmente ? 'Integral' : null,
                          c.permite_reducao_aliquota ? 'Redução' : null,
                          c.permite_diferimento ? 'Diferimento' : null,
                          c.permite_credito_presumido ? 'Créd. Pres.' : null,
                          c.isento_ou_imune ? 'Isento/Imune' : null,
                        ]
                          .filter(Boolean)
                          .join(' · ') || '—'}
                      </td>
                      <td className="py-2 text-right">
                        <button
                          type="button"
                          className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                          onClick={() =>
                            setAuditoriaAlvo({
                              modelName: 'catalogocstibscbs',
                              objectId: c.id,
                              titulo: `CST ${c.codigo}`,
                            })
                          }
                        >
                          <History className="h-3 w-3" />
                          Auditoria
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-lg border border-border bg-card p-4 space-y-3">
            <h3 className="text-sm font-semibold">Classificações Tributárias (cClassTrib)</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="border-b border-border text-left text-muted-foreground">
                    <th className="py-2 pr-2">cClassTrib</th>
                    <th className="py-2 pr-2">CST</th>
                    <th className="py-2 pr-2">Descrição</th>
                    <th className="py-2 pr-2">Red. CBS / IBS</th>
                    <th className="py-2 pr-2">Vigência</th>
                    <th className="py-2 pr-2">Status</th>
                    <th className="py-2 text-right">Auditoria</th>
                  </tr>
                </thead>
                <tbody>
                  {classificacoes.map((cc) => (
                    <tr key={cc.id} className="border-b border-border/60">
                      <td className="py-2 pr-2 font-mono font-semibold">{cc.codigo}</td>
                      <td className="py-2 pr-2 font-mono">{cc.cst_codigo || cc.cst}</td>
                      <td className="py-2 pr-2">{cc.descricao}</td>
                      <td className="py-2 pr-2 font-mono">
                        {cc.percentual_reducao_cbs ?? '0'}% / {cc.percentual_reducao_ibs ?? '0'}%
                      </td>
                      <td className="py-2 pr-2 font-mono text-[11px]">
                        {formatarJanela(cc.vigencia_inicio, cc.vigencia_fim)}
                      </td>
                      <td className="py-2 pr-2">
                        <VigenciaBadge inicio={cc.vigencia_inicio} fim={cc.vigencia_fim} dataRef={dataRef} />
                      </td>
                      <td className="py-2 text-right">
                        <button
                          type="button"
                          className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                          onClick={() =>
                            setAuditoriaAlvo({
                              modelName: 'catalogoclassificacaotributaria',
                              objectId: cc.id,
                              titulo: `cClassTrib ${cc.codigo}`,
                            })
                          }
                        >
                          <History className="h-3 w-3" />
                          Auditoria
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ) : null}

      {/* Sub-aba 3: Alíquotas CBS/IBS, IS e ICMS UF */}
      {subAba === 'aliquotas' ? (
        <div className="space-y-4">
          <div className="rounded-lg border border-border bg-card p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold">Alíquotas de Referência CBS / IBS UF / IBS Municipal</h3>
              <button
                type="button"
                className="erp-btn-primary erp-btn-sm inline-flex items-center gap-1"
                onClick={() => setShowNovaAliq((v) => !v)}
              >
                <Plus className="h-3.5 w-3.5" />
                Nova alíquota IBS/CBS
              </button>
            </div>
            {showNovaAliq ? (
              <div className="rounded-md border border-border bg-muted/20 p-3 grid grid-cols-1 md:grid-cols-4 gap-2 text-xs">
                <select
                  className="erp-select"
                  value={aliqForm.tributo}
                  onChange={(e) => setAliqForm({ ...aliqForm, tributo: e.target.value as TributoIbsCbs })}
                >
                  <option value="CBS">CBS (Federal)</option>
                  <option value="IBS_UF">IBS Estadual (UF)</option>
                  <option value="IBS_MUNICIPAL">IBS Municipal (IBGE)</option>
                </select>
                <input
                  className="erp-input"
                  placeholder="UF (ex.: SP)"
                  maxLength={2}
                  value={aliqForm.uf}
                  onChange={(e) => setAliqForm({ ...aliqForm, uf: e.target.value.toUpperCase() })}
                />
                <input
                  className="erp-input font-mono"
                  placeholder="IBGE 7 díg. (se municipal)"
                  maxLength={7}
                  value={aliqForm.codigo_municipio_ibge}
                  onChange={(e) => setAliqForm({ ...aliqForm, codigo_municipio_ibge: e.target.value })}
                />
                <input
                  className="erp-input font-mono"
                  placeholder="Alíquota %"
                  value={aliqForm.aliquota}
                  onChange={(e) => setAliqForm({ ...aliqForm, aliquota: e.target.value })}
                />
                <input
                  type="date"
                  className="erp-input"
                  value={aliqForm.vigencia_inicio}
                  onChange={(e) => setAliqForm({ ...aliqForm, vigencia_inicio: e.target.value })}
                />
                <input
                  type="date"
                  className="erp-input"
                  value={aliqForm.vigencia_fim}
                  onChange={(e) => setAliqForm({ ...aliqForm, vigencia_fim: e.target.value })}
                />
                <input
                  className="erp-input"
                  placeholder="Fundamento legal"
                  value={aliqForm.fundamento_legal}
                  onChange={(e) => setAliqForm({ ...aliqForm, fundamento_legal: e.target.value })}
                />
                <button
                  type="button"
                  className="erp-btn-primary erp-btn-sm"
                  onClick={() => void salvarAliquotaIbsCbs()}
                >
                  Salvar Alíquota
                </button>
              </div>
            ) : null}
            <div className="overflow-x-auto">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="border-b border-border text-left text-muted-foreground">
                    <th className="py-2 pr-2">Tributo</th>
                    <th className="py-2 pr-2">Localidade</th>
                    <th className="py-2 pr-2 text-right">Alíquota</th>
                    <th className="py-2 pr-2">Vigência</th>
                    <th className="py-2 pr-2">Status</th>
                    <th className="py-2 text-right">Auditoria</th>
                  </tr>
                </thead>
                <tbody>
                  {aliquotasIbsCbs.map((a) => (
                    <tr key={a.id} className="border-b border-border/60">
                      <td className="py-2 pr-2 font-mono font-semibold">{a.tributo}</td>
                      <td className="py-2 pr-2">
                        {a.codigo_municipio_ibge
                          ? `${a.uf} / ${a.codigo_municipio_ibge} ${a.nome_localidade}`
                          : a.uf || 'Nacional (BR)'}
                      </td>
                      <td className="py-2 pr-2 text-right font-mono">{a.aliquota}%</td>
                      <td className="py-2 pr-2 font-mono text-[11px]">
                        {formatarJanela(a.vigencia_inicio, a.vigencia_fim)}
                      </td>
                      <td className="py-2 pr-2">
                        <VigenciaBadge
                          inicio={a.vigencia_inicio}
                          fim={a.vigencia_fim}
                          dataRef={dataRef}
                          sobreposta={conflitosAliq.has(a.id)}
                        />
                      </td>
                      <td className="py-2 text-right">
                        <button
                          type="button"
                          className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                          onClick={() =>
                            setAuditoriaAlvo({
                              modelName: 'aliquotaibscbsvigencia',
                              objectId: a.id,
                              titulo: `${a.tributo} ${a.uf || 'BR'}`,
                            })
                          }
                        >
                          <History className="h-3 w-3" />
                          Auditoria
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-lg border border-border bg-card p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold">Imposto Seletivo (IS) por Vigência</h3>
              <button
                type="button"
                className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                onClick={() => setShowNovoIS((v) => !v)}
              >
                <Plus className="h-3.5 w-3.5" />
                Nova regra IS
              </button>
            </div>
            {showNovoIS ? (
              <div className="rounded-md border border-border bg-muted/20 p-3 grid grid-cols-1 md:grid-cols-4 gap-2 text-xs">
                <input
                  className="erp-input"
                  placeholder="Descrição"
                  value={isForm.descricao}
                  onChange={(e) => setIsForm({ ...isForm, descricao: e.target.value })}
                />
                <select
                  className="erp-select"
                  value={isForm.tipo_escopo}
                  onChange={(e) => setIsForm({ ...isForm, tipo_escopo: e.target.value as TipoEscopoReforma })}
                >
                  <option value="NCM">NCM exato</option>
                  <option value="NCM_PREFIXO">NCM prefixo</option>
                  <option value="GERAL">Geral</option>
                </select>
                <input
                  className="erp-input font-mono"
                  placeholder="NCM"
                  value={isForm.ncm}
                  onChange={(e) => setIsForm({ ...isForm, ncm: e.target.value })}
                />
                <select
                  className="erp-select"
                  value={isForm.modalidade_calculo}
                  onChange={(e) => setIsForm({ ...isForm, modalidade_calculo: e.target.value as ModalidadeCalculoIS })}
                >
                  <option value="AD_VALOREM">Ad valorem (%)</option>
                  <option value="ESPECIFICA">Específica (R$/un)</option>
                  <option value="MISTA">Mista</option>
                </select>
                <input
                  className="erp-input font-mono"
                  placeholder="Alíquota ad valorem %"
                  value={isForm.aliquota_ad_valorem}
                  onChange={(e) => setIsForm({ ...isForm, aliquota_ad_valorem: e.target.value })}
                />
                <input
                  className="erp-input font-mono"
                  placeholder="Valor específico (R$/un)"
                  value={isForm.valor_especifico_unidade}
                  onChange={(e) => setIsForm({ ...isForm, valor_especifico_unidade: e.target.value })}
                />
                <input
                  type="date"
                  className="erp-input"
                  value={isForm.vigencia_inicio}
                  onChange={(e) => setIsForm({ ...isForm, vigencia_inicio: e.target.value })}
                />
                <button type="button" className="erp-btn-primary erp-btn-sm" onClick={() => void salvarAliquotaIS()}>
                  Salvar IS
                </button>
              </div>
            ) : null}
            <div className="overflow-x-auto">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="border-b border-border text-left text-muted-foreground">
                    <th className="py-2 pr-2">Descrição</th>
                    <th className="py-2 pr-2">Escopo / NCM</th>
                    <th className="py-2 pr-2">Modalidade</th>
                    <th className="py-2 pr-2 text-right">Alíq. / Espec.</th>
                    <th className="py-2 pr-2">Vigência</th>
                    <th className="py-2 pr-2">Status</th>
                    <th className="py-2 text-right">Auditoria</th>
                  </tr>
                </thead>
                <tbody>
                  {aliquotasIS.map((item) => (
                    <tr key={item.id} className="border-b border-border/60">
                      <td className="py-2 pr-2 font-medium">{item.descricao}</td>
                      <td className="py-2 pr-2 font-mono text-[11px]">
                        {item.tipo_escopo} {item.ncm ? `· ${item.ncm}` : ''}
                      </td>
                      <td className="py-2 pr-2 font-mono text-[11px]">{item.modalidade_calculo}</td>
                      <td className="py-2 pr-2 text-right font-mono">
                        {item.aliquota_ad_valorem ? `${item.aliquota_ad_valorem}%` : '—'} /{' '}
                        {item.valor_especifico_unidade ? `R$ ${item.valor_especifico_unidade}` : '—'}
                      </td>
                      <td className="py-2 pr-2 font-mono text-[11px]">
                        {formatarJanela(item.vigencia_inicio, item.vigencia_fim)}
                      </td>
                      <td className="py-2 pr-2">
                        <VigenciaBadge inicio={item.vigencia_inicio} fim={item.vigencia_fim} dataRef={dataRef} />
                      </td>
                      <td className="py-2 text-right">
                        <button
                          type="button"
                          className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                          onClick={() =>
                            setAuditoriaAlvo({
                              modelName: 'aliquotaimpostoseletivovigencia',
                              objectId: item.id,
                              titulo: item.descricao,
                            })
                          }
                        >
                          <History className="h-3 w-3" />
                          Auditoria
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-lg border border-border bg-card p-4 space-y-3">
            <h3 className="text-sm font-semibold">Alíquotas ICMS por UF (Versionadas por Vigência)</h3>
            <div className="overflow-x-auto max-h-72 overflow-y-auto">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="border-b border-border text-left text-muted-foreground">
                    <th className="py-2 pr-2">UF</th>
                    <th className="py-2 pr-2 text-right">Interna</th>
                    <th className="py-2 pr-2 text-right">Interestadual</th>
                    <th className="py-2 pr-2 text-right">FCP</th>
                    <th className="py-2 pr-2">Base Dupla</th>
                    <th className="py-2 pr-2">Vigência</th>
                    <th className="py-2 pr-2">Status</th>
                    <th className="py-2 text-right">Auditoria</th>
                  </tr>
                </thead>
                <tbody>
                  {aliquotasIcmsUf.map((uf) => (
                    <tr key={uf.id} className="border-b border-border/60">
                      <td className="py-2 pr-2 font-mono font-semibold">{uf.uf}</td>
                      <td className="py-2 pr-2 text-right font-mono">{uf.aliquota_interna}%</td>
                      <td className="py-2 pr-2 text-right font-mono">{uf.aliquota_interestadual}%</td>
                      <td className="py-2 pr-2 text-right font-mono">{uf.aliquota_fcp ?? '—'}</td>
                      <td className="py-2 pr-2">{uf.usa_base_dupla ? 'Sim' : 'Não'}</td>
                      <td className="py-2 pr-2 font-mono text-[11px]">
                        {formatarJanela(uf.vigencia_inicio, uf.vigencia_fim)}
                      </td>
                      <td className="py-2 pr-2">
                        <VigenciaBadge
                          inicio={uf.vigencia_inicio}
                          fim={uf.vigencia_fim}
                          dataRef={dataRef}
                          sobreposta={conflitosIcms.has(uf.id)}
                        />
                      </td>
                      <td className="py-2 text-right">
                        <button
                          type="button"
                          className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                          onClick={() =>
                            setAuditoriaAlvo({
                              modelName: 'aliquotaicmsuf',
                              objectId: uf.id,
                              titulo: `ICMS UF ${uf.uf}`,
                            })
                          }
                        >
                          <History className="h-3 w-3" />
                          Auditoria
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ) : null}

      {/* Sub-aba 4: Regras Estruturadas da Reforma */}
      {subAba === 'regras' ? (
        <div className="rounded-lg border border-border bg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold">Regras Estruturadas da Reforma Tributária (IBS/CBS/IS)</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="py-2 pr-2">Nome</th>
                  <th className="py-2 pr-2">Direção</th>
                  <th className="py-2 pr-2">Escopo / UF / IBGE</th>
                  <th className="py-2 pr-2">CST / cClassTrib</th>
                  <th className="py-2 pr-2">Vigência</th>
                  <th className="py-2 pr-2">Status</th>
                  <th className="py-2 text-right">Auditoria</th>
                </tr>
              </thead>
              <tbody>
                {regrasReforma.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-4 text-center text-muted-foreground">
                      Nenhuma regra estruturada cadastrada para o filtro atual.
                    </td>
                  </tr>
                ) : (
                  regrasReforma.map((r) => (
                    <tr key={r.id} className="border-b border-border/60">
                      <td className="py-2 pr-2 font-medium">{r.nome}</td>
                      <td className="py-2 pr-2 font-mono text-[11px]">{r.direcao}</td>
                      <td className="py-2 pr-2 font-mono text-[11px]">
                        {r.tipo_escopo}
                        {r.ncm ? ` · ${r.ncm}` : ''}
                        {r.uf_destino ? ` · UF ${r.uf_destino}` : ''}
                        {r.codigo_municipio_destino_ibge ? ` · IBGE ${r.codigo_municipio_destino_ibge}` : ''}
                      </td>
                      <td className="py-2 pr-2 font-mono">
                        {r.cst_codigo || r.cst}
                        {r.classificacao_codigo ? ` / ${r.classificacao_codigo}` : ''}
                      </td>
                      <td className="py-2 pr-2 font-mono text-[11px]">
                        {formatarJanela(r.vigencia_inicio, r.vigencia_fim)}
                      </td>
                      <td className="py-2 pr-2">
                        <VigenciaBadge inicio={r.vigencia_inicio} fim={r.vigencia_fim} dataRef={dataRef} />
                      </td>
                      <td className="py-2 text-right">
                        <div className="inline-flex flex-wrap items-center justify-end gap-1.5">
                          {onAbrirRegraSaida && r.regra_saida ? (
                            <button
                              type="button"
                              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                              data-testid={`btn-abrir-regra-saida-${r.id}`}
                              onClick={() => onAbrirRegraSaida(r.regra_saida!)}
                            >
                              <ExternalLink className="h-3 w-3" />
                              Saída #{r.regra_saida}
                            </button>
                          ) : null}
                          {onSimularContexto ? (
                            <button
                              type="button"
                              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                              data-testid={`btn-simular-regra-reforma-${r.id}`}
                              onClick={() =>
                                onSimularContexto({
                                  direcao: r.direcao === 'ENTRADA' ? 'ENTRADA' : 'SAIDA',
                                  data_operacao: r.vigencia_inicio || undefined,
                                  uf_origem: r.uf_origem || undefined,
                                  uf_destino: r.uf_destino || undefined,
                                  ncm: r.ncm || undefined,
                                })
                              }
                            >
                              <Calculator className="h-3 w-3" />
                              Simular
                            </button>
                          ) : null}
                          <button
                            type="button"
                            className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                            onClick={() =>
                              setAuditoriaAlvo({
                                modelName: 'regrareformatributaria',
                                objectId: r.id,
                                titulo: r.nome,
                              })
                            }
                          >
                            <History className="h-3 w-3" />
                            Auditoria
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}

      <AuditoriaReformaDrawer alvo={auditoriaAlvo} onClose={() => setAuditoriaAlvo(null)} />
    </div>
  );
}
