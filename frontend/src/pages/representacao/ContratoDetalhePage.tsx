import { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { CheckCircle2, Lock, Plus, Save, Trash2, XCircle } from 'lucide-react';
import { toast } from 'sonner';
import { Badge, NexusButton, NexusCard } from '@/components/nexus';
import { FormShell } from '@/components/layout/FormShell';
import {
  InlineConfirmationSection,
  type InlineConfirmation,
} from '@/components/pattern/InlineConfirmationSection';
import { RepresentacaoAuditoriaRail } from '@/components/representacao/RepresentacaoAuditoriaRail';
import {
  EmpresaRepresentacaoSelect,
  RepresentadaSearchSelect,
} from '@/components/representacao/RepresentacaoEntitySelects';
import { SecaoRecolhivel } from '@/components/representacao/SecaoRecolhivel';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { apiErrorMessage } from '@/services/api/config';
import { empresasService } from '@/services/api/empresas';
import {
  contratoVersoesService,
  contratosRepresentacaoService,
  faixasComissaoService,
} from '@/services/api/representacao';
import type { Empresa } from '@/types';
import type {
  BaseCalculoComissao,
  ContratoRepresentacao,
  ContratoRepresentacaoVersao,
  EmpresaRepresentada,
  PeriodicidadeFechamento,
  ReferenciaVigencia,
  RegraCancelamentoPosFechamento,
  RegraEstornoDevolucao,
  TipoFatoGerador,
  TipoRegraVencimento,
  TomadorNfseModo,
} from '@/types/representacao';

const STATUS_BADGE_VARIANT: Record<string, 'success' | 'warning' | 'neutral' | 'danger'> = {
  VIGENTE: 'success',
  ATIVO: 'success',
  RASCUNHO: 'warning',
  SUBSTITUIDA: 'neutral',
  ENCERRADA: 'neutral',
  ENCERRADO: 'neutral',
  SUSPENSO: 'warning',
  CANCELADA: 'danger',
};

const ContratoDetalhePage = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const isNew = !id || id === 'novo';
  const contratoId = !isNew ? Number(id) : null;

  const [selectedEmpresa, setSelectedEmpresa] = useState<Empresa | null>(null);
  const [selectedRepresentada, setSelectedRepresentada] = useState<EmpresaRepresentada | null>(null);
  const [contrato, setContrato] = useState<ContratoRepresentacao | null>(null);
  const [versaoSelecionadaId, setVersaoSelecionadaId] = useState<number | null>(null);
  const [loading, setLoading] = useState(!isNew);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [auditReloadKey, setAuditReloadKey] = useState(0);
  const [confirmacao, setConfirmacao] = useState<InlineConfirmation | null>(null);

  const [headerForm, setHeaderForm] = useState({
    empresa: '',
    representada: '',
    titulo: '',
    numero: '',
    observacoes: '',
  });

  const [novaVigenciaInicio, setNovaVigenciaInicio] = useState('');
  const [novaVigenciaFim, setNovaVigenciaFim] = useState('');
  const [clonarDeVersaoId, setClonarDeVersaoId] = useState<string>('');

  const [versaoForm, setVersaoForm] = useState<Partial<ContratoRepresentacaoVersao>>({});
  const [encerrarAnteriorAuto, setEncerrarAnteriorAuto] = useState(true);

  const [novaFaixa, setNovaFaixa] = useState({
    prioridade: '100',
    descricao: '',
    desconto_min_percentual: '',
    desconto_max_percentual: '',
    ncm_prefixo: '',
    uf_destino: '',
    aliquota_comissao: '',
  });

  useEffect(() => {
    if (!isNew) return;
    empresasService
      .getAll()
      .then((list) => {
        if (list.length === 1) {
          setSelectedEmpresa((prev) => prev ?? list[0]);
          setHeaderForm((prev) => (prev.empresa ? prev : { ...prev, empresa: String(list[0].id) }));
        }
      })
      .catch(() => undefined);
  }, [isNew]);

  const carregarContrato = async (cId: number, manterVersaoId?: number | null) => {
    setLoading(true);
    setError(null);
    try {
      const data = await contratosRepresentacaoService.getById(cId);
      setContrato(data);
      setHeaderForm({
        empresa: String(data.empresa),
        representada: String(data.representada),
        titulo: data.titulo,
        numero: data.numero,
        observacoes: data.observacoes || '',
      });
      setSelectedEmpresa({
        id: data.empresa,
        razao_social: data.empresa_nome || `Empresa #${data.empresa}`,
        cnpj: '',
      } as Empresa);
      setSelectedRepresentada({
        id: data.representada,
        razao_social: data.representada_nome || `Representada #${data.representada}`,
        cnpj: data.representada_cnpj || '',
      } as EmpresaRepresentada);
      const versoes = data.versoes ?? [];
      const escolhida =
        (manterVersaoId && versoes.find((v) => v.id === manterVersaoId)) ||
        versoes[0] ||
        null;
      setVersaoSelecionadaId(escolhida ? escolhida.id : null);
      if (escolhida) {
        setVersaoForm(escolhida);
      }
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (contratoId) {
      void carregarContrato(contratoId);
    } else {
      setContrato(null);
      setVersaoSelecionadaId(null);
      setLoading(false);
    }
  }, [contratoId]);

  const versaoSelecionada = useMemo(() => {
    if (!contrato?.versoes || !versaoSelecionadaId) return null;
    return contrato.versoes.find((v) => v.id === versaoSelecionadaId) ?? null;
  }, [contrato, versaoSelecionadaId]);

  const selecionarVersao = (v: ContratoRepresentacaoVersao) => {
    setVersaoSelecionadaId(v.id);
    setVersaoForm(v);
  };

  const handleSalvarCabecalho = async () => {
    if (!headerForm.empresa || !headerForm.representada || !headerForm.titulo.trim()) {
      setError('Informe Empresa prestadora, Empresa representada e Título do contrato.');
      return;
    }
    setSaving(true);
    setError(null);
    try {
      if (contratoId) {
        await contratosRepresentacaoService.update(contratoId, {
          titulo: headerForm.titulo.trim(),
          observacoes: headerForm.observacoes,
        });
        toast.success('Contrato atualizado.');
        setAuditReloadKey((k) => k + 1);
        void carregarContrato(contratoId, versaoSelecionadaId);
      } else {
        const criado = await contratosRepresentacaoService.create({
          empresa: Number(headerForm.empresa),
          representada: Number(headerForm.representada),
          titulo: headerForm.titulo.trim(),
          numero: headerForm.numero.trim() || undefined,
          observacoes: headerForm.observacoes,
        });
        toast.success(`Contrato ${criado.numero} criado.`);
        navigate(`/representacao/contratos/${criado.id}`, { replace: true });
      }
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  const handleCriarNovaVersao = async () => {
    if (!contratoId) return;
    if (!novaVigenciaInicio) {
      toast.error('Informe a data inicial de vigência da nova versão.');
      return;
    }
    setSaving(true);
    try {
      const criada = await contratosRepresentacaoService.criarNovaVersao(contratoId, {
        vigencia_inicio: novaVigenciaInicio,
        vigencia_fim: novaVigenciaFim || null,
        clonar_de_versao_id: clonarDeVersaoId ? Number(clonarDeVersaoId) : null,
      });
      toast.success(`Versão v${criada.versao} criada em rascunho.`);
      setNovaVigenciaInicio('');
      setNovaVigenciaFim('');
      setClonarDeVersaoId('');
      setAuditReloadKey((k) => k + 1);
      await carregarContrato(contratoId, criada.id);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  const handleSalvarVersao = async () => {
    if (!contratoId || !versaoSelecionada || !versaoSelecionada.eh_editavel) return;
    setSaving(true);
    setError(null);
    try {
      await contratoVersoesService.update(versaoSelecionada.id, {
        vigencia_inicio: versaoForm.vigencia_inicio,
        vigencia_fim: versaoForm.vigencia_fim || null,
        tomador_nfse_modo: versaoForm.tomador_nfse_modo,
        tomador_custom_razao_social: versaoForm.tomador_custom_razao_social || '',
        tomador_custom_cnpj: versaoForm.tomador_custom_cnpj || '',
        tomador_custom_im: versaoForm.tomador_custom_im || '',
        tomador_custom_email_fiscal: versaoForm.tomador_custom_email_fiscal || '',
        tipo_fato_gerador: versaoForm.tipo_fato_gerador || '',
        referencia_vigencia_regra: versaoForm.referencia_vigencia_regra || 'DATA_FATURAMENTO',
        base_calculo_comissao: versaoForm.base_calculo_comissao || '',
        aliquota_comissao_padrao:
          versaoForm.aliquota_comissao_padrao === '' || versaoForm.aliquota_comissao_padrao == null
            ? null
            : String(versaoForm.aliquota_comissao_padrao),
        incluir_ipi: Boolean(versaoForm.incluir_ipi),
        incluir_icms_st: Boolean(versaoForm.incluir_icms_st),
        incluir_frete: Boolean(versaoForm.incluir_frete),
        incluir_seguro: Boolean(versaoForm.incluir_seguro),
        incluir_outras_despesas: Boolean(versaoForm.incluir_outras_despesas),
        abater_desconto: Boolean(versaoForm.abater_desconto),
        abater_icms: Boolean(versaoForm.abater_icms),
        abater_pis_cofins: Boolean(versaoForm.abater_pis_cofins),
        abater_ibs_cbs: Boolean(versaoForm.abater_ibs_cbs),
        periodicidade_fechamento: versaoForm.periodicidade_fechamento || '',
        dia_corte_fechamento: versaoForm.dia_corte_fechamento ?? null,
        dia_fechamento: versaoForm.dia_fechamento ?? null,
        tipo_regra_vencimento: versaoForm.tipo_regra_vencimento || '',
        prazo_vencimento_dias: versaoForm.prazo_vencimento_dias ?? null,
        dia_fixo_pagamento: versaoForm.dia_fixo_pagamento ?? null,
        ajustar_dia_util: Boolean(versaoForm.ajustar_dia_util),
        regra_estorno_devolucao: versaoForm.regra_estorno_devolucao || '',
        regra_cancelamento_pos_fechamento: versaoForm.regra_cancelamento_pos_fechamento || '',
        exige_nfse_para_pagamento: Boolean(versaoForm.exige_nfse_para_pagamento),
        observacoes: versaoForm.observacoes || '',
      });
      toast.success(`Versão v${versaoSelecionada.versao} salva.`);
      setAuditReloadKey((k) => k + 1);
      await carregarContrato(contratoId, versaoSelecionada.id);
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  const handleAtivarVersao = async () => {
    if (!contratoId || !versaoSelecionada) return;
    setSaving(true);
    setError(null);
    try {
      await contratoVersoesService.ativar(versaoSelecionada.id, encerrarAnteriorAuto);
      toast.success(`Versão v${versaoSelecionada.versao} ativada e congelada.`);
      setAuditReloadKey((k) => k + 1);
      await carregarContrato(contratoId, versaoSelecionada.id);
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  const handleEncerrarVersao = async () => {
    if (!contratoId || !versaoSelecionada) return;
    setSaving(true);
    try {
      await contratoVersoesService.encerrar(versaoSelecionada.id);
      toast.success(`Versão v${versaoSelecionada.versao} encerrada.`);
      setAuditReloadKey((k) => k + 1);
      await carregarContrato(contratoId, versaoSelecionada.id);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  const handleAddFaixa = async () => {
    if (!contratoId || !versaoSelecionada || !versaoSelecionada.eh_editavel) return;
    if (!novaFaixa.aliquota_comissao.trim()) {
      toast.error('Informe a alíquota da faixa de comissão.');
      return;
    }
    try {
      await faixasComissaoService.create({
        contrato_versao: versaoSelecionada.id,
        prioridade: Number(novaFaixa.prioridade) || 100,
        descricao: novaFaixa.descricao,
        desconto_min_percentual: novaFaixa.desconto_min_percentual || null,
        desconto_max_percentual: novaFaixa.desconto_max_percentual || null,
        valor_minimo: null,
        valor_maximo: null,
        familia_produto: null,
        ncm_prefixo: novaFaixa.ncm_prefixo,
        uf_destino: novaFaixa.uf_destino,
        cliente_especifico: null,
        aliquota_comissao: novaFaixa.aliquota_comissao,
        ativo: true,
      });
      toast.success('Faixa de comissão adicionada.');
      setNovaFaixa({
        prioridade: '100',
        descricao: '',
        desconto_min_percentual: '',
        desconto_max_percentual: '',
        ncm_prefixo: '',
        uf_destino: '',
        aliquota_comissao: '',
      });
      await carregarContrato(contratoId, versaoSelecionada.id);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  const handleDeleteFaixa = async (faixaId: number) => {
    if (!contratoId || !versaoSelecionada) return;
    try {
      await faixasComissaoService.delete(faixaId);
      toast.success('Faixa removida.');
      await carregarContrato(contratoId, versaoSelecionada.id);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  const titulo = contrato
    ? `${contrato.numero} — ${contrato.titulo}`
    : 'Novo contrato de representação';

  const versaoEditavel = Boolean(versaoSelecionada?.eh_editavel);

  const resumoFlagsAtivas = useMemo(() => {
    const labels: [keyof ContratoRepresentacaoVersao, string][] = [
      ['incluir_ipi', 'IPI'],
      ['incluir_icms_st', 'ICMS-ST'],
      ['incluir_frete', 'Frete'],
      ['incluir_seguro', 'Seguro'],
      ['incluir_outras_despesas', 'Outras desp.'],
      ['abater_desconto', '-Desconto'],
      ['abater_icms', '-ICMS'],
      ['abater_pis_cofins', '-PIS/COFINS'],
      ['abater_ibs_cbs', '-IBS/CBS'],
    ];
    const ativos = labels.filter(([k]) => Boolean(versaoForm[k])).map(([, l]) => l);
    return ativos.length ? `Ativos: ${ativos.join(', ')}` : 'Nenhuma flag adicional marcada';
  }, [versaoForm]);

  const resumoCalendario = [
    versaoForm.periodicidade_fechamento || null,
    versaoForm.dia_corte_fechamento ? `Corte dia ${versaoForm.dia_corte_fechamento}` : null,
    versaoForm.prazo_vencimento_dias != null ? `Prazo ${versaoForm.prazo_vencimento_dias}d` : null,
    versaoForm.dia_fixo_pagamento ? `Pagto dia ${versaoForm.dia_fixo_pagamento}` : null,
  ]
    .filter(Boolean)
    .join(' · ');

  return (
    <FormShell
      titulo={titulo}
      meta={
        contrato ? (
          <Badge variant={STATUS_BADGE_VARIANT[contrato.status] ?? 'neutral'}>
            {contrato.status_label || contrato.status}
          </Badge>
        ) : undefined
      }
      acoesPrincipais={[
        {
          label: contratoId ? 'Salvar cabeçalho' : 'Criar contrato',
          icon: <Save className="h-4 w-4 mr-2" />,
          variant: 'primary',
          loading: saving,
          onClick: () => void handleSalvarCabecalho(),
        },
      ]}
      onVoltar={() => navigate('/representacao/contratos')}
      rail={
        <RepresentacaoAuditoriaRail
          modelName={versaoSelecionada ? 'contratorepresentacaoversao' : 'contratorepresentacao'}
          objectId={versaoSelecionada ? versaoSelecionada.id : contratoId}
          reloadKey={auditReloadKey}
        />
      }
    >
      {error && !loading ? (
        <div className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </div>
      ) : null}

      <div className="mb-4">
        <InlineConfirmationSection
          confirmation={confirmacao}
          onCancel={() => setConfirmacao(null)}
        />
      </div>

      {loading ? (
        <p className="text-muted-foreground">Carregando…</p>
      ) : (
        <div className="space-y-4">
          <NexusCard title="Dados Gerais do Contrato">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="space-y-1.5">
                <Label>Empresa Prestadora (Emissora NFS-e) *</Label>
                <EmpresaRepresentacaoSelect
                  valueId={headerForm.empresa ? Number(headerForm.empresa) : null}
                  selectedEmpresa={selectedEmpresa}
                  disabled={Boolean(contratoId)}
                  placeholder="Buscar empresa prestadora por razão social ou CNPJ..."
                  onSelect={(emp) => {
                    setSelectedEmpresa(emp);
                    setHeaderForm((prev) => ({ ...prev, empresa: String(emp.id) }));
                  }}
                  onClear={() => {
                    setSelectedEmpresa(null);
                    setHeaderForm((prev) => ({ ...prev, empresa: '' }));
                  }}
                />
              </div>
              <div className="space-y-1.5">
                <Label>Empresa Representada *</Label>
                <RepresentadaSearchSelect
                  valueId={headerForm.representada ? Number(headerForm.representada) : null}
                  selectedRepresentada={selectedRepresentada}
                  disabled={Boolean(contratoId)}
                  onSelect={(r) => {
                    setSelectedRepresentada(r);
                    setHeaderForm((prev) => ({ ...prev, representada: String(r.id) }));
                  }}
                  onClear={() => {
                    setSelectedRepresentada(null);
                    setHeaderForm((prev) => ({ ...prev, representada: '' }));
                  }}
                />
              </div>
              <div className="space-y-1.5 md:col-span-2">
                <Label htmlFor="ctr-titulo">Título / Referência *</Label>
                <Input
                  id="ctr-titulo"
                  value={headerForm.titulo}
                  onChange={(e) => setHeaderForm({ ...headerForm, titulo: e.target.value })}
                  placeholder="Ex.: Contrato de Representação Comercial"
                />
              </div>
            </div>
            <div className="mt-4">
              <SecaoRecolhivel
                title="Número manual e observações do contrato (opcional)"
                summary={headerForm.numero ? `Número ${headerForm.numero}` : 'Número gerado automaticamente (CTR-...)'}
              >
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="ctr-numero">Número (automático se vazio)</Label>
                    <Input
                      id="ctr-numero"
                      disabled={Boolean(contratoId)}
                      value={headerForm.numero}
                      onChange={(e) => setHeaderForm({ ...headerForm, numero: e.target.value })}
                      placeholder="Gerado automaticamente (CTR-...)"
                    />
                  </div>
                  <div className="space-y-1.5 md:col-span-2">
                    <Label htmlFor="ctr-obs">Observações</Label>
                    <Textarea
                      id="ctr-obs"
                      rows={2}
                      value={headerForm.observacoes}
                      onChange={(e) => setHeaderForm({ ...headerForm, observacoes: e.target.value })}
                    />
                  </div>
                </div>
              </SecaoRecolhivel>
            </div>
          </NexusCard>

          {contrato ? (
            <>
              <NexusCard
                title="Versões Contratuais (Vigência e Imutabilidade)"
                subtitle="Cada versão vigora em uma janela de datas sem sobreposição. Versões ativadas são imutáveis."
              >
                <div className="flex flex-wrap gap-2 mb-4">
                  {(contrato.versoes ?? []).length === 0 ? (
                    <p className="text-sm text-muted-foreground">
                      Nenhuma versão cadastrada ainda. Crie a primeira versão abaixo.
                    </p>
                  ) : (
                    (contrato.versoes ?? []).map((v) => (
                      <button
                        key={v.id}
                        type="button"
                        onClick={() => selecionarVersao(v)}
                        className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-sm transition-colors ${
                          versaoSelecionadaId === v.id
                            ? 'border-primary bg-primary/10 font-medium'
                            : 'border-border hover:bg-muted/40'
                        }`}
                      >
                        {!v.eh_editavel ? <Lock className="h-3.5 w-3.5 text-muted-foreground" /> : null}
                        <span>v{v.versao}</span>
                        <span className="text-xs text-muted-foreground">
                          {v.vigencia_inicio} → {v.vigencia_fim || 'em aberto'}
                        </span>
                        <Badge variant={STATUS_BADGE_VARIANT[v.status] ?? 'neutral'}>
                          {v.status_label || v.status}
                        </Badge>
                      </button>
                    ))
                  )}
                </div>

                <div className="grid grid-cols-1 gap-3 rounded-lg border border-dashed border-border p-3 md:grid-cols-4">
                  <div className="space-y-1">
                    <Label htmlFor="nova-vig-ini" className="text-xs">Vigência início *</Label>
                    <Input
                      id="nova-vig-ini"
                      type="date"
                      value={novaVigenciaInicio}
                      onChange={(e) => setNovaVigenciaInicio(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="nova-vig-fim" className="text-xs">Vigência fim (opcional)</Label>
                    <Input
                      id="nova-vig-fim"
                      type="date"
                      value={novaVigenciaFim}
                      onChange={(e) => setNovaVigenciaFim(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="clonar-versao" className="text-xs">Clonar regras de</Label>
                    <select
                      id="clonar-versao"
                      value={clonarDeVersaoId}
                      onChange={(e) => setClonarDeVersaoId(e.target.value)}
                      className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                    >
                      <option value="">Em branco</option>
                      {(contrato.versoes ?? []).map((v) => (
                        <option key={v.id} value={v.id}>
                          Versão v{v.versao} ({v.status_label || v.status})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="flex items-end">
                    <NexusButton
                      type="button"
                      variant="outline"
                      loading={saving}
                      onClick={() => void handleCriarNovaVersao()}
                      className="w-full"
                    >
                      <Plus className="h-4 w-4 mr-1" /> Nova versão
                    </NexusButton>
                  </div>
                </div>
              </NexusCard>

              {versaoSelecionada ? (
                <NexusCard
                  title={`Configuração da Versão v${versaoSelecionada.versao}`}
                  subtitle={
                    versaoEditavel
                      ? 'Rascunho editável. Preencha as regras essenciais e expanda as opções complementares se necessário.'
                      : 'Versão congelada (somente leitura). Para alterar condições comerciais, crie uma nova versão.'
                  }
                >
                  <div className="space-y-4">
                    {/* Essencial 1: Vigência e Tomador explícito da NFS-e */}
                    <div className="rounded-lg border border-border bg-muted/20 p-4 space-y-3">
                      <h4 className="text-sm font-semibold">
                        Tomador do Serviço na NFS-e de Comissão (Configuração Explícita)
                      </h4>
                      <p className="text-xs text-muted-foreground">
                        O cliente final comprador da mercadoria nunca é inferido automaticamente como tomador da NFS-e.
                      </p>
                      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                        <div className="space-y-1.5">
                          <Label htmlFor="v-vig-ini">Vigência início</Label>
                          <Input
                            id="v-vig-ini"
                            type="date"
                            disabled={!versaoEditavel}
                            value={versaoForm.vigencia_inicio || ''}
                            onChange={(e) =>
                              setVersaoForm({ ...versaoForm, vigencia_inicio: e.target.value })
                            }
                          />
                        </div>
                        <div className="space-y-1.5">
                          <Label htmlFor="v-vig-fim">Vigência fim</Label>
                          <Input
                            id="v-vig-fim"
                            type="date"
                            disabled={!versaoEditavel}
                            value={versaoForm.vigencia_fim || ''}
                            onChange={(e) =>
                              setVersaoForm({ ...versaoForm, vigencia_fim: e.target.value || null })
                            }
                          />
                        </div>
                        <div className="space-y-1.5">
                          <Label htmlFor="v-tomador-modo">Tomador da NFS-e *</Label>
                          <select
                            id="v-tomador-modo"
                            disabled={!versaoEditavel}
                            value={versaoForm.tomador_nfse_modo || 'REPRESENTADA'}
                            onChange={(e) =>
                              setVersaoForm({
                                ...versaoForm,
                                tomador_nfse_modo: e.target.value as TomadorNfseModo,
                              })
                            }
                            className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm disabled:opacity-60"
                          >
                            <option value="REPRESENTADA">Empresa Representada contratante</option>
                            <option value="TOMADOR_CONTRATUAL_CUSTOMIZADO">
                              Tomador contratual customizado
                            </option>
                          </select>
                        </div>
                      </div>

                      {versaoForm.tomador_nfse_modo === 'TOMADOR_CONTRATUAL_CUSTOMIZADO' ? (
                        <div className="grid grid-cols-1 gap-3 pt-2 md:grid-cols-2">
                          <div className="space-y-1.5">
                            <Label htmlFor="v-tom-razao">Razão Social do Tomador *</Label>
                            <Input
                              id="v-tom-razao"
                              disabled={!versaoEditavel}
                              value={versaoForm.tomador_custom_razao_social || ''}
                              onChange={(e) =>
                                setVersaoForm({
                                  ...versaoForm,
                                  tomador_custom_razao_social: e.target.value,
                                })
                              }
                            />
                          </div>
                          <div className="space-y-1.5">
                            <Label htmlFor="v-tom-cnpj">CNPJ do Tomador *</Label>
                            <Input
                              id="v-tom-cnpj"
                              disabled={!versaoEditavel}
                              value={versaoForm.tomador_custom_cnpj || ''}
                              onChange={(e) =>
                                setVersaoForm({ ...versaoForm, tomador_custom_cnpj: e.target.value })
                              }
                            />
                          </div>
                          <div className="space-y-1.5">
                            <Label htmlFor="v-tom-im">Inscrição Municipal</Label>
                            <Input
                              id="v-tom-im"
                              disabled={!versaoEditavel}
                              value={versaoForm.tomador_custom_im || ''}
                              onChange={(e) =>
                                setVersaoForm({ ...versaoForm, tomador_custom_im: e.target.value })
                              }
                            />
                          </div>
                          <div className="space-y-1.5">
                            <Label htmlFor="v-tom-email">E-mail Fiscal do Tomador</Label>
                            <Input
                              id="v-tom-email"
                              type="email"
                              disabled={!versaoEditavel}
                              value={versaoForm.tomador_custom_email_fiscal || ''}
                              onChange={(e) =>
                                setVersaoForm({
                                  ...versaoForm,
                                  tomador_custom_email_fiscal: e.target.value,
                                })
                              }
                            />
                          </div>
                        </div>
                      ) : versaoSelecionada.tomador_nfse_resolvido ? (
                        <div className="text-xs text-muted-foreground pt-1">
                          Tomador efetivo resolvido:{' '}
                          <span className="font-medium text-foreground">
                            {versaoSelecionada.tomador_nfse_resolvido.razao_social}
                          </span>{' '}
                          (CNPJ {versaoSelecionada.tomador_nfse_resolvido.cnpj})
                        </div>
                      ) : null}
                    </div>

                    {/* Essencial 2: Fato gerador, Base e Alíquota */}
                    <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                      <div className="space-y-1.5">
                        <Label htmlFor="v-fato">Fato Gerador *</Label>
                        <select
                          id="v-fato"
                          disabled={!versaoEditavel}
                          value={versaoForm.tipo_fato_gerador || ''}
                          onChange={(e) =>
                            setVersaoForm({
                              ...versaoForm,
                              tipo_fato_gerador: e.target.value as TipoFatoGerador,
                            })
                          }
                          className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm disabled:opacity-60"
                        >
                          <option value="">Selecione…</option>
                          <option value="FATURAMENTO">Faturamento (NF-e da representada)</option>
                          <option value="LIQUIDACAO_CLIENTE">Liquidação pelo cliente</option>
                          <option value="MISTO">Misto</option>
                        </select>
                      </div>
                      <div className="space-y-1.5">
                        <Label htmlFor="v-base">Base de Cálculo *</Label>
                        <select
                          id="v-base"
                          disabled={!versaoEditavel}
                          value={versaoForm.base_calculo_comissao || ''}
                          onChange={(e) =>
                            setVersaoForm({
                              ...versaoForm,
                              base_calculo_comissao: e.target.value as BaseCalculoComissao,
                            })
                          }
                          className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm disabled:opacity-60"
                        >
                          <option value="">Selecione…</option>
                          <option value="VALOR_PRODUTOS">Valor dos produtos</option>
                          <option value="VALOR_TOTAL_NF">Valor total da NF-e</option>
                          <option value="VALOR_LIQUIDO_SEM_IPI">Valor líquido sem IPI</option>
                          <option value="VALOR_LIQUIDO_SEM_IMPOSTOS">Valor líquido sem impostos</option>
                          <option value="FORMULA_CUSTOMIZADA">Composição customizada por flags</option>
                        </select>
                      </div>
                      <div className="space-y-1.5">
                        <Label htmlFor="v-aliquota">Alíquota Padrão (%)</Label>
                        <Input
                          id="v-aliquota"
                          type="number"
                          step="0.0001"
                          disabled={!versaoEditavel}
                          value={versaoForm.aliquota_comissao_padrao ?? ''}
                          onChange={(e) =>
                            setVersaoForm({
                              ...versaoForm,
                              aliquota_comissao_padrao: e.target.value === '' ? null : e.target.value,
                            })
                          }
                          placeholder="Opcional se usar faixas"
                        />
                      </div>
                    </div>

                    {/* Seção recolhível 1: Composição da base */}
                    <SecaoRecolhivel
                      title="Composição da Base de Cálculo (impostos, fretes e abatimentos)"
                      summary={resumoFlagsAtivas}
                      defaultOpen={versaoForm.base_calculo_comissao === 'FORMULA_CUSTOMIZADA'}
                    >
                      <div className="grid grid-cols-2 gap-2.5 md:grid-cols-3 text-sm">
                        {(
                          [
                            ['incluir_ipi', 'Incluir IPI'],
                            ['incluir_icms_st', 'Incluir ICMS-ST'],
                            ['incluir_frete', 'Incluir Frete'],
                            ['incluir_seguro', 'Incluir Seguro'],
                            ['incluir_outras_despesas', 'Incluir Outras Despesas'],
                            ['abater_desconto', 'Abater Desconto'],
                            ['abater_icms', 'Abater ICMS'],
                            ['abater_pis_cofins', 'Abater PIS/COFINS'],
                            ['abater_ibs_cbs', 'Abater IBS/CBS'],
                          ] as const
                        ).map(([campo, rotulo]) => (
                          <label key={campo} className="flex items-center gap-2">
                            <input
                              type="checkbox"
                              disabled={!versaoEditavel}
                              checked={Boolean(versaoForm[campo])}
                              onChange={(e) =>
                                setVersaoForm({ ...versaoForm, [campo]: e.target.checked })
                              }
                            />
                            {rotulo}
                          </label>
                        ))}
                      </div>
                    </SecaoRecolhivel>

                    {/* Seção recolhível 2: Calendário, vencimento e estornos */}
                    <SecaoRecolhivel
                      title="Calendário de fechamento, vencimento e regras de estorno"
                      summary={resumoCalendario || 'Periodicidade, corte, vencimento, devolução e cancelamento'}
                    >
                      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                        <div className="space-y-1.5">
                          <Label htmlFor="v-ref-vig">Referência de Vigência</Label>
                          <select
                            id="v-ref-vig"
                            disabled={!versaoEditavel}
                            value={versaoForm.referencia_vigencia_regra || 'DATA_FATURAMENTO'}
                            onChange={(e) =>
                              setVersaoForm({
                                ...versaoForm,
                                referencia_vigencia_regra: e.target.value as ReferenciaVigencia,
                              })
                            }
                            className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm disabled:opacity-60"
                          >
                            <option value="DATA_FATURAMENTO">Data de faturamento (NF-e)</option>
                            <option value="DATA_PEDIDO">Data do pedido de representação</option>
                          </select>
                        </div>
                        <div className="space-y-1.5">
                          <Label htmlFor="v-period">Periodicidade de Fechamento</Label>
                          <select
                            id="v-period"
                            disabled={!versaoEditavel}
                            value={versaoForm.periodicidade_fechamento || ''}
                            onChange={(e) =>
                              setVersaoForm({
                                ...versaoForm,
                                periodicidade_fechamento: e.target.value as PeriodicidadeFechamento,
                              })
                            }
                            className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm disabled:opacity-60"
                          >
                            <option value="">Não definido</option>
                            <option value="MENSAL">Mensal</option>
                            <option value="QUINZENAL">Quinzenal</option>
                            <option value="SEMANAL">Semanal</option>
                            <option value="PERSONALIZADA">Personalizada</option>
                          </select>
                        </div>
                        <div className="space-y-1.5">
                          <Label htmlFor="v-corte">Dia de Corte</Label>
                          <Input
                            id="v-corte"
                            type="number"
                            min={1}
                            max={31}
                            disabled={!versaoEditavel}
                            value={versaoForm.dia_corte_fechamento ?? ''}
                            onChange={(e) =>
                              setVersaoForm({
                                ...versaoForm,
                                dia_corte_fechamento: e.target.value ? Number(e.target.value) : null,
                              })
                            }
                          />
                        </div>
                        <div className="space-y-1.5">
                          <Label htmlFor="v-regra-venc">Regra de Vencimento</Label>
                          <select
                            id="v-regra-venc"
                            disabled={!versaoEditavel}
                            value={versaoForm.tipo_regra_vencimento || ''}
                            onChange={(e) =>
                              setVersaoForm({
                                ...versaoForm,
                                tipo_regra_vencimento: e.target.value as TipoRegraVencimento,
                              })
                            }
                            className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm disabled:opacity-60"
                          >
                            <option value="">Não definido</option>
                            <option value="DIAS_APOS_FECHAMENTO">Dias após fechamento</option>
                            <option value="DIAS_APOS_NFSE">Dias após NFS-e</option>
                            <option value="DIA_FIXO_MES_SEGUINTE">Dia fixo no mês seguinte</option>
                            <option value="DIA_FIXO_MES_ATUAL">Dia fixo no mês atual</option>
                            <option value="PERSONALIZADO">Personalizado</option>
                          </select>
                        </div>
                        <div className="space-y-1.5">
                          <Label htmlFor="v-prazo-dias">Prazo em dias</Label>
                          <Input
                            id="v-prazo-dias"
                            type="number"
                            min={0}
                            disabled={!versaoEditavel}
                            value={versaoForm.prazo_vencimento_dias ?? ''}
                            onChange={(e) =>
                              setVersaoForm({
                                ...versaoForm,
                                prazo_vencimento_dias: e.target.value ? Number(e.target.value) : null,
                              })
                            }
                          />
                        </div>
                        <div className="space-y-1.5">
                          <Label htmlFor="v-dia-pag">Dia fixo de pagamento</Label>
                          <Input
                            id="v-dia-pag"
                            type="number"
                            min={1}
                            max={31}
                            disabled={!versaoEditavel}
                            value={versaoForm.dia_fixo_pagamento ?? ''}
                            onChange={(e) =>
                              setVersaoForm({
                                ...versaoForm,
                                dia_fixo_pagamento: e.target.value ? Number(e.target.value) : null,
                              })
                            }
                          />
                        </div>
                        <div className="space-y-1.5">
                          <Label htmlFor="v-estorno">Estorno por Devolução</Label>
                          <select
                            id="v-estorno"
                            disabled={!versaoEditavel}
                            value={versaoForm.regra_estorno_devolucao || ''}
                            onChange={(e) =>
                              setVersaoForm({
                                ...versaoForm,
                                regra_estorno_devolucao: e.target.value as RegraEstornoDevolucao,
                              })
                            }
                            className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm disabled:opacity-60"
                          >
                            <option value="">Selecione…</option>
                            <option value="INTEGRAL">Estorno integral</option>
                            <option value="PROPORCIONAL">Estorno proporcional</option>
                            <option value="MANUAL_REVISAO">Revisão manual obrigatória</option>
                          </select>
                        </div>
                        <div className="space-y-1.5">
                          <Label htmlFor="v-cancel-pos">Cancelamento Pós-Fechamento</Label>
                          <select
                            id="v-cancel-pos"
                            disabled={!versaoEditavel}
                            value={versaoForm.regra_cancelamento_pos_fechamento || ''}
                            onChange={(e) =>
                              setVersaoForm({
                                ...versaoForm,
                                regra_cancelamento_pos_fechamento:
                                  e.target.value as RegraCancelamentoPosFechamento,
                              })
                            }
                            className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm disabled:opacity-60"
                          >
                            <option value="">Selecione…</option>
                            <option value="COMPENSAR_PROXIMO_FECHAMENTO">
                              Compensar no próximo fechamento
                            </option>
                            <option value="GERAR_DEBITO_AVULSO">Gerar débito avulso</option>
                            <option value="MANUAL">Tratamento manual</option>
                          </select>
                        </div>
                        <div className="flex items-end gap-4 pb-2 text-sm">
                          <label className="flex items-center gap-2">
                            <input
                              type="checkbox"
                              disabled={!versaoEditavel}
                              checked={Boolean(versaoForm.exige_nfse_para_pagamento)}
                              onChange={(e) =>
                                setVersaoForm({
                                  ...versaoForm,
                                  exige_nfse_para_pagamento: e.target.checked,
                                })
                              }
                            />
                            Exige NFS-e
                          </label>
                          <label className="flex items-center gap-2">
                            <input
                              type="checkbox"
                              disabled={!versaoEditavel}
                              checked={Boolean(versaoForm.ajustar_dia_util)}
                              onChange={(e) =>
                                setVersaoForm({ ...versaoForm, ajustar_dia_util: e.target.checked })
                              }
                            />
                            Ajustar dia útil
                          </label>
                        </div>
                      </div>
                    </SecaoRecolhivel>

                    {/* Seção recolhível 3: Faixas de comissão */}
                    <SecaoRecolhivel
                      title={`Regras / Faixas de Comissão (${versaoSelecionada.faixas_comissao?.length ?? 0})`}
                      summary="Alíquotas diferenciadas por faixa de desconto, NCM, UF ou cliente"
                      defaultOpen={(versaoSelecionada.faixas_comissao?.length ?? 0) > 0}
                    >
                      <div className="space-y-3">
                        {versaoEditavel ? (
                          <div className="grid grid-cols-1 gap-2 md:grid-cols-6">
                            <Input
                              placeholder="Prioridade"
                              type="number"
                              value={novaFaixa.prioridade}
                              onChange={(e) => setNovaFaixa({ ...novaFaixa, prioridade: e.target.value })}
                            />
                            <Input
                              placeholder="Descrição"
                              value={novaFaixa.descricao}
                              onChange={(e) => setNovaFaixa({ ...novaFaixa, descricao: e.target.value })}
                            />
                            <Input
                              placeholder="Desc. mín %"
                              type="number"
                              step="0.01"
                              value={novaFaixa.desconto_min_percentual}
                              onChange={(e) =>
                                setNovaFaixa({ ...novaFaixa, desconto_min_percentual: e.target.value })
                              }
                            />
                            <Input
                              placeholder="Desc. máx %"
                              type="number"
                              step="0.01"
                              value={novaFaixa.desconto_max_percentual}
                              onChange={(e) =>
                                setNovaFaixa({ ...novaFaixa, desconto_max_percentual: e.target.value })
                              }
                            />
                            <Input
                              placeholder="Alíquota % *"
                              type="number"
                              step="0.0001"
                              value={novaFaixa.aliquota_comissao}
                              onChange={(e) =>
                                setNovaFaixa({ ...novaFaixa, aliquota_comissao: e.target.value })
                              }
                            />
                            <NexusButton type="button" variant="outline" onClick={() => void handleAddFaixa()}>
                              <Plus className="h-4 w-4 mr-1" /> Faixa
                            </NexusButton>
                          </div>
                        ) : null}

                        {(versaoSelecionada.faixas_comissao ?? []).length === 0 ? (
                          <p className="text-xs text-muted-foreground">
                            Nenhuma faixa específica cadastrada nesta versão.
                          </p>
                        ) : (
                          <ul className="divide-y divide-border rounded-md border border-border">
                            {(versaoSelecionada.faixas_comissao ?? []).map((fx) => (
                              <li
                                key={fx.id}
                                className="flex items-center justify-between px-3 py-2 text-sm"
                              >
                                <div>
                                  <span className="font-mono text-xs text-muted-foreground mr-2">
                                    P{fx.prioridade}
                                  </span>
                                  <span className="font-medium">{fx.descricao || 'Faixa'}</span>
                                  <span className="ml-2 text-xs text-muted-foreground">
                                    {fx.desconto_min_percentual != null || fx.desconto_max_percentual != null
                                      ? `Desc.: ${fx.desconto_min_percentual ?? '0'}% a ${fx.desconto_max_percentual ?? '∞'}%`
                                      : ''}
                                    {fx.uf_destino ? ` · UF ${fx.uf_destino}` : ''}
                                    {fx.ncm_prefixo ? ` · NCM ${fx.ncm_prefixo}` : ''}
                                  </span>
                                </div>
                                <div className="flex items-center gap-3">
                                  <Badge variant="success">{fx.aliquota_comissao}%</Badge>
                                  {versaoEditavel ? (
                                    <button
                                      type="button"
                                      onClick={() =>
                                        setConfirmacao({
                                          title: 'Remover faixa de comissão',
                                          message: `A faixa "${fx.descricao || 'Faixa'}" (${fx.aliquota_comissao}%) é removida desta versão em rascunho.`,
                                          confirmLabel: 'Remover faixa de comissão',
                                          destructive: true,
                                          onConfirm: () => {
                                            setConfirmacao(null);
                                            void handleDeleteFaixa(fx.id);
                                          },
                                        })
                                      }
                                      className="erp-btn-ghost erp-btn-sm text-destructive"
                                      title="Remover faixa"
                                      aria-label="Remover faixa de comissão"
                                    >
                                      <Trash2 className="h-4 w-4" />
                                    </button>
                                  ) : null}
                                </div>
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    </SecaoRecolhivel>

                    {/* Ações da versão */}
                    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4">
                      {versaoEditavel ? (
                        <>
                          <label className="flex items-center gap-2 text-xs text-muted-foreground">
                            <input
                              type="checkbox"
                              checked={encerrarAnteriorAuto}
                              onChange={(e) => setEncerrarAnteriorAuto(e.target.checked)}
                            />
                            Encerrar versão vigente anterior em aberto na véspera ao ativar
                          </label>
                          <div className="flex gap-2">
                            <NexusButton
                              type="button"
                              variant="outline"
                              loading={saving}
                              onClick={() => void handleSalvarVersao()}
                            >
                              <Save className="h-4 w-4 mr-1" /> Salvar rascunho
                            </NexusButton>
                            <NexusButton
                              type="button"
                              variant="default"
                              loading={saving}
                              onClick={() =>
                                setConfirmacao({
                                  title: `Ativar versão v${versaoSelecionada.versao}`,
                                  message:
                                    'Após a ativação, esta versão se torna imutável e passa a valer para as regras de comissão. Alterações futuras exigem uma nova versão.',
                                  confirmLabel: `Ativar versão v${versaoSelecionada.versao}`,
                                  onConfirm: () => {
                                    setConfirmacao(null);
                                    void handleAtivarVersao();
                                  },
                                })
                              }
                            >
                              <CheckCircle2 className="h-4 w-4 mr-1" /> Ativar versão
                            </NexusButton>
                          </div>
                        </>
                      ) : versaoSelecionada.status === 'VIGENTE' ? (
                        <div className="flex w-full justify-end">
                          <NexusButton
                            type="button"
                            variant="outline"
                            loading={saving}
                            onClick={() =>
                            setConfirmacao({
                              title: `Encerrar versão vigente v${versaoSelecionada.versao}`,
                              message:
                                'A vigência desta versão é encerrada. Fechamentos já congelados não são recalculados.',
                              confirmLabel: `Encerrar versão v${versaoSelecionada.versao}`,
                              destructive: true,
                              onConfirm: () => {
                                setConfirmacao(null);
                                void handleEncerrarVersao();
                              },
                            })
                          }
                          >
                            <XCircle className="h-4 w-4 mr-1" /> Encerrar vigência
                          </NexusButton>
                        </div>
                      ) : null}
                    </div>
                  </div>
                </NexusCard>
              ) : null}
            </>
          ) : null}
        </div>
      )}
    </FormShell>
  );
};

export default ContratoDetalhePage;
