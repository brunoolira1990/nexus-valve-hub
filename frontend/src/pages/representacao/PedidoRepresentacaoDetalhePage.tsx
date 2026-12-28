import { useEffect, useMemo, useState } from 'react';
import { useFieldArray, useForm, useWatch } from 'react-hook-form';
import { useNavigate, useParams } from 'react-router-dom';
import { CheckCircle2, FileText, Percent, Plus, Save, Send, Trash2, XCircle } from 'lucide-react';
import { toast } from 'sonner';
import { Badge, NexusButton, NexusCard } from '@/components/nexus';
import { FormShell, type FormShellAction } from '@/components/layout/FormShell';
import type { StatusStep } from '@/components/layout/StatusPipeline';
import { RepresentacaoAuditoriaRail } from '@/components/representacao/RepresentacaoAuditoriaRail';
import {
  ClienteRepresentacaoSelect,
  EmpresaRepresentacaoSelect,
  RepresentadaSearchSelect,
} from '@/components/representacao/RepresentacaoEntitySelects';
import { SecaoRecolhivel } from '@/components/representacao/SecaoRecolhivel';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { apiErrorMessage } from '@/services/api/config';
import { empresasService } from '@/services/api/empresas';
import { pedidosRepresentacaoService } from '@/services/api/representacao';
import type { Cliente, Empresa } from '@/types';
import type {
  EmpresaRepresentada,
  ItemPedidoRepresentacao,
  PedidoRepresentacao,
  PedidoRepresentacaoHistorico,
  PedidoRepresentacaoStatus,
} from '@/types/representacao';

type ItemLinhaForm = {
  codigo_item_representada: string;
  descricao: string;
  ncm: string;
  unidade: string;
  quantidade: string;
  valor_unitario: string;
  desconto_percentual: string;
  aliquota_comissao_override: string;
  justificativa_override_comissao: string;
};

type PedidoFormValues = {
  empresa: string;
  representada: string;
  cliente: string;
  data_emissao: string;
  previsao_faturamento: string;
  numero_pedido_cliente: string;
  numero_pedido_representada: string;
  condicao_pagamento_texto: string;
  observacoes: string;
  itens: ItemLinhaForm[];
};

const EMPTY_ITEM: ItemLinhaForm = {
  codigo_item_representada: '',
  descricao: '',
  ncm: '',
  unidade: 'UN',
  quantidade: '1',
  valor_unitario: '0',
  desconto_percentual: '0',
  aliquota_comissao_override: '',
  justificativa_override_comissao: '',
};

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

function buildPipelineSteps(status: PedidoRepresentacaoStatus): StatusStep[] {
  if (status === 'CANCELADO') {
    return [
      { key: 'CANCELADO', label: 'Cancelado', tone: 'danger' },
      { key: 'ENVIADO_REPRESENTADA', label: 'Enviado' },
      { key: 'CONFIRMADO', label: 'Confirmado' },
      { key: 'FATURADO', label: 'Faturado' },
      { key: 'ENCERRADO', label: 'Encerrado' },
    ];
  }
  return [
    { key: 'RASCUNHO', label: 'Rascunho' },
    { key: 'ENVIADO_REPRESENTADA', label: 'Enviado' },
    { key: 'CONFIRMADO', label: 'Confirmado' },
    {
      key: status === 'PARCIALMENTE_FATURADO' ? 'PARCIALMENTE_FATURADO' : 'FATURADO',
      label: status === 'PARCIALMENTE_FATURADO' ? 'Parcial' : 'Faturado',
    },
    { key: 'ENCERRADO', label: 'Encerrado' },
  ];
}

function calcLinhaTotal(item: Partial<ItemLinhaForm>): number {
  const q = Number(item.quantidade || 0);
  const u = Number(item.valor_unitario || 0);
  const d = Number(item.desconto_percentual || 0);
  if (!Number.isFinite(q) || !Number.isFinite(u) || !Number.isFinite(d)) return 0;
  return Math.max(0, q * u * (1 - d / 100));
}

function formatBRL(v: number): string {
  return v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

const PedidoRepresentacaoDetalhePage = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const isNew = !id || id === 'novo';
  const pedidoId = !isNew ? Number(id) : null;

  const [selectedEmpresa, setSelectedEmpresa] = useState<Empresa | null>(null);
  const [selectedRepresentada, setSelectedRepresentada] = useState<EmpresaRepresentada | null>(null);
  const [selectedCliente, setSelectedCliente] = useState<Cliente | null>(null);
  const [pedido, setPedido] = useState<PedidoRepresentacao | null>(null);
  const [timeline, setTimeline] = useState<PedidoRepresentacaoHistorico[]>([]);
  const [expandedOverrides, setExpandedOverrides] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState(!isNew);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [auditReloadKey, setAuditReloadKey] = useState(0);
  const [acaoCiclo, setAcaoCiclo] = useState<'confirmar' | 'cancelar' | 'encerrar' | null>(null);
  const [numeroRepresentadaAcao, setNumeroRepresentadaAcao] = useState('');
  const [motivoCancelamento, setMotivoCancelamento] = useState('');

  const methods = useForm<PedidoFormValues>({
    defaultValues: {
      empresa: '',
      representada: '',
      cliente: '',
      data_emissao: todayIso(),
      previsao_faturamento: '',
      numero_pedido_cliente: '',
      numero_pedido_representada: '',
      condicao_pagamento_texto: '',
      observacoes: '',
      itens: [{ ...EMPTY_ITEM }],
    },
  });

  const { fields, append, remove } = useFieldArray({
    control: methods.control,
    name: 'itens',
  });

  const watchedItens = useWatch({ control: methods.control, name: 'itens' }) ?? [];
  const watchedEmpresa = useWatch({ control: methods.control, name: 'empresa' });
  const watchedRepresentada = useWatch({ control: methods.control, name: 'representada' });
  const watchedCliente = useWatch({ control: methods.control, name: 'cliente' });
  const watchedPrevisao = useWatch({ control: methods.control, name: 'previsao_faturamento' });
  const watchedNumRep = useWatch({ control: methods.control, name: 'numero_pedido_representada' });
  const watchedCondicao = useWatch({ control: methods.control, name: 'condicao_pagamento_texto' });

  const totalEstimadoCalculado = useMemo(
    () => watchedItens.reduce((acc, it) => acc + calcLinhaTotal(it), 0),
    [watchedItens],
  );

  useEffect(() => {
    if (!isNew) return;
    empresasService
      .getAll()
      .then((list) => {
        if (list.length === 1 && !methods.getValues('empresa')) {
          setSelectedEmpresa(list[0]);
          methods.setValue('empresa', String(list[0].id));
        }
      })
      .catch(() => undefined);
  }, [isNew, methods]);

  const carregarPedido = async (pId: number) => {
    setLoading(true);
    setError(null);
    try {
      const [data, tl] = await Promise.all([
        pedidosRepresentacaoService.getById(pId),
        pedidosRepresentacaoService.timeline(pId).catch(() => []),
      ]);
      setPedido(data);
      setTimeline(tl);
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
      setSelectedCliente({
        id: data.cliente,
        razao_social: data.cliente_nome || `Cliente #${data.cliente}`,
        cnpj: data.cliente_cnpj || '',
      } as Cliente);
      methods.reset({
        empresa: String(data.empresa),
        representada: String(data.representada),
        cliente: String(data.cliente),
        data_emissao: data.data_emissao || todayIso(),
        previsao_faturamento: data.previsao_faturamento || '',
        numero_pedido_cliente: data.numero_pedido_cliente || '',
        numero_pedido_representada: data.numero_pedido_representada || '',
        condicao_pagamento_texto: data.condicao_pagamento_texto || '',
        observacoes: data.observacoes || '',
        itens:
          (data.itens ?? []).length > 0
            ? (data.itens ?? []).map((it) => ({
                codigo_item_representada: it.codigo_item_representada || '',
                descricao: it.descricao || '',
                ncm: it.ncm || '',
                unidade: it.unidade || 'UN',
                quantidade: String(it.quantidade ?? '1'),
                valor_unitario: String(it.valor_unitario ?? '0'),
                desconto_percentual: String(it.desconto_percentual ?? '0'),
                aliquota_comissao_override:
                  it.aliquota_comissao_override != null ? String(it.aliquota_comissao_override) : '',
                justificativa_override_comissao: it.justificativa_override_comissao || '',
              }))
            : [{ ...EMPTY_ITEM }],
      });
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (pedidoId) {
      void carregarPedido(pedidoId);
    } else {
      setPedido(null);
      setTimeline([]);
      setLoading(false);
    }
  }, [pedidoId]);

  const podeEditar = isNew || Boolean(pedido?.pode_editar);

  const handleSave = methods.handleSubmit(async (values) => {
    if (!values.empresa || !values.representada || !values.cliente) {
      setError('Informe Empresa representante, Empresa representada e Cliente comprador.');
      return;
    }
    const itensValidos: ItemPedidoRepresentacao[] = (values.itens ?? [])
      .filter((it) => it.descricao.trim() !== '')
      .map((it, idx) => ({
        ordem: idx + 1,
        codigo_item_representada: it.codigo_item_representada.trim(),
        descricao: it.descricao.trim(),
        ncm: it.ncm.trim(),
        unidade: it.unidade.trim() || 'UN',
        quantidade: it.quantidade || '1',
        valor_unitario: it.valor_unitario || '0',
        desconto_percentual: it.desconto_percentual || '0',
        aliquota_comissao_override:
          it.aliquota_comissao_override.trim() !== '' ? it.aliquota_comissao_override.trim() : null,
        justificativa_override_comissao: it.justificativa_override_comissao.trim(),
        observacoes: '',
      }));

    for (const item of itensValidos) {
      if (item.aliquota_comissao_override !== null && !item.justificativa_override_comissao) {
        setError(
          `Item #${item.ordem} (${item.descricao}): informe a justificativa para o override de alíquota de comissão.`,
        );
        return;
      }
    }

    setSaving(true);
    setError(null);
    const payload = {
      empresa: Number(values.empresa),
      representada: Number(values.representada),
      cliente: Number(values.cliente),
      data_emissao: values.data_emissao || todayIso(),
      previsao_faturamento: values.previsao_faturamento || null,
      numero_pedido_cliente: values.numero_pedido_cliente.trim(),
      numero_pedido_representada: values.numero_pedido_representada.trim(),
      condicao_pagamento_texto: values.condicao_pagamento_texto.trim(),
      observacoes: values.observacoes.trim(),
      itens: itensValidos,
    };

    try {
      if (pedidoId) {
        await pedidosRepresentacaoService.update(pedidoId, payload);
        toast.success('Pedido de representação atualizado.');
        setAuditReloadKey((k) => k + 1);
        await carregarPedido(pedidoId);
      } else {
        const criado = await pedidosRepresentacaoService.create(payload);
        toast.success(`Pedido de representação ${criado.numero} criado.`);
        navigate(`/representacao/pedidos/${criado.id}`, { replace: true });
      }
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setSaving(false);
    }
  });

  const handleEnviar = async () => {
    if (!pedidoId) return;
    setSaving(true);
    setError(null);
    try {
      await pedidosRepresentacaoService.enviar(pedidoId);
      toast.success('Pedido enviado à empresa representada.');
      setAuditReloadKey((k) => k + 1);
      await carregarPedido(pedidoId);
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  const handleConfirmar = async () => {
    if (!pedidoId) return;
    const numRep = numeroRepresentadaAcao;
    setSaving(true);
    setError(null);
    try {
      await pedidosRepresentacaoService.confirmar(pedidoId, {
        numero_pedido_representada: numRep.trim(),
      });
      setAcaoCiclo(null);
      toast.success('Pedido confirmado pela representada.');
      setAuditReloadKey((k) => k + 1);
      await carregarPedido(pedidoId);
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  const handleCancelar = async () => {
    if (!pedidoId) return;
    const motivo = motivoCancelamento;
    if (!motivo.trim()) {
      toast.error('Informe o motivo obrigatório do cancelamento.');
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await pedidosRepresentacaoService.cancelar(pedidoId, motivo.trim());
      setAcaoCiclo(null);
      setMotivoCancelamento('');
      toast.success('Pedido cancelado.');
      setAuditReloadKey((k) => k + 1);
      await carregarPedido(pedidoId);
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  const handleEncerrar = async () => {
    if (!pedidoId) return;
    setSaving(true);
    setError(null);
    try {
      await pedidosRepresentacaoService.encerrar(pedidoId);
      setAcaoCiclo(null);
      toast.success('Pedido encerrado.');
      setAuditReloadKey((k) => k + 1);
      await carregarPedido(pedidoId);
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  const handlePdf = async () => {
    if (!pedidoId) return;
    try {
      const blob = await pedidosRepresentacaoService.downloadPdf(pedidoId);
      const url = URL.createObjectURL(blob);
      window.open(url, '_blank', 'noopener,noreferrer');
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  const acoesPrincipais: FormShellAction[] = [];
  if (podeEditar) {
    acoesPrincipais.push({
      label: pedidoId ? 'Salvar pedido' : 'Criar pedido',
      icon: <Save className="h-4 w-4 mr-2" />,
      variant: 'primary',
      loading: saving,
      onClick: () => void handleSave(),
    });
  }
  const acoesSecundarias: FormShellAction[] = [];
  if (pedidoId) {
    acoesSecundarias.push({
      label: 'Espelho PDF',
      icon: <FileText className="h-4 w-4 mr-2" />,
      onClick: () => void handlePdf(),
    });
  }

  const titulo = pedido ? `${pedido.numero} — Pedido de Representação` : 'Novo Pedido de Representação';

  const resumoDetalhesComerciais = [
    watchedPrevisao ? `Prev. ${watchedPrevisao}` : null,
    watchedNumRep ? `Repr. ${watchedNumRep}` : null,
    watchedCondicao || null,
  ]
    .filter(Boolean)
    .join(' · ');

  return (
    <FormShell
      titulo={titulo}
      somenteLeitura={!podeEditar}
      pipeline={
        pedido
          ? {
              steps: buildPipelineSteps(pedido.status),
              currentKey: pedido.status,
              somenteLeitura: true,
            }
          : undefined
      }
      meta={
        pedido ? (
          <Badge variant={pedido.status === 'CANCELADO' ? 'danger' : 'info'}>
            {pedido.status_label || pedido.status}
          </Badge>
        ) : undefined
      }
      acoesPrincipais={acoesPrincipais}
      acoesSecundarias={acoesSecundarias}
      onVoltar={() => navigate('/representacao/pedidos')}
      rail={
        <RepresentacaoAuditoriaRail
          modelName="pedidorepresentacao"
          objectId={pedidoId}
          reloadKey={auditReloadKey}
        />
      }
    >
      {error && !loading ? (
        <div className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </div>
      ) : null}

      {loading ? (
        <p className="text-muted-foreground">Carregando…</p>
      ) : (
        <form onSubmit={handleSave} className="space-y-4">
          <NexusCard
            title="Partes e Dados Essenciais"
            subtitle="Intermediação comercial segregada — não gera Pedido de Venda nem movimenta estoque próprio."
          >
            <div className="space-y-4">
              <div className="space-y-1.5">
                <Label>Empresa Representante *</Label>
                <EmpresaRepresentacaoSelect
                  valueId={watchedEmpresa ? Number(watchedEmpresa) : null}
                  selectedEmpresa={selectedEmpresa}
                  disabled={Boolean(pedidoId)}
                  placeholder="Buscar empresa por nome ou CNPJ..."
                  onSelect={(emp) => {
                    setSelectedEmpresa(emp);
                    methods.setValue('empresa', String(emp.id));
                  }}
                  onClear={() => {
                    setSelectedEmpresa(null);
                    methods.setValue('empresa', '');
                  }}
                />
              </div>

              <div className="space-y-1.5">
                <Label>Empresa Representada *</Label>
                <RepresentadaSearchSelect
                  valueId={watchedRepresentada ? Number(watchedRepresentada) : null}
                  selectedRepresentada={selectedRepresentada}
                  disabled={Boolean(pedidoId)}
                  placeholder="Buscar representada por nome ou CNPJ..."
                  onSelect={(r) => {
                    setSelectedRepresentada(r);
                    methods.setValue('representada', String(r.id));
                  }}
                  onClear={() => {
                    setSelectedRepresentada(null);
                    methods.setValue('representada', '');
                  }}
                />
              </div>

              <div className="space-y-1.5">
                <Label>Cliente Final Comprador da Mercadoria *</Label>
                <ClienteRepresentacaoSelect
                  valueId={watchedCliente ? Number(watchedCliente) : null}
                  selectedCliente={selectedCliente}
                  disabled={!podeEditar}
                  placeholder="Buscar cliente comprador por nome ou CNPJ..."
                  onSelect={(c) => {
                    setSelectedCliente(c);
                    methods.setValue('cliente', String(c.id));
                  }}
                  onClear={() => {
                    setSelectedCliente(null);
                    methods.setValue('cliente', '');
                  }}
                />
              </div>

              <div className="grid grid-cols-1 gap-4 border-t border-border/60 pt-4 sm:grid-cols-3">
                <div className="space-y-1.5">
                  <Label htmlFor="ped-emissao">Data de Emissão *</Label>
                  <Input
                    id="ped-emissao"
                    type="date"
                    disabled={!podeEditar}
                    {...methods.register('data_emissao')}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="ped-num-cli">Nº Pedido do Cliente</Label>
                  <Input
                    id="ped-num-cli"
                    disabled={!podeEditar}
                    placeholder="Opcional"
                    {...methods.register('numero_pedido_cliente')}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>Valor Estimado</Label>
                  <div className="flex h-10 items-center rounded-md border border-border bg-muted/30 px-3 text-sm font-semibold tabular-nums">
                    {formatBRL(totalEstimadoCalculado)}
                  </div>
                </div>
              </div>
            </div>

            {pedido?.tomador_nfse_contrato ? (
              <div className="mt-4 rounded-md border border-border bg-muted/20 px-3 py-2 text-xs text-muted-foreground">
                Contrato vinculado:{' '}
                <span className="font-medium text-foreground">
                  {pedido.contrato_numero} (v{pedido.contrato_versao_numero})
                </span>{' '}
                · Tomador da NFS-e de comissão:{' '}
                <span className="font-medium text-foreground">
                  {pedido.tomador_nfse_contrato.razao_social}
                </span>{' '}
                (CNPJ {pedido.tomador_nfse_contrato.cnpj}) — distinto do cliente final comprador.
              </div>
            ) : null}
          </NexusCard>

          <SecaoRecolhivel
            title="Detalhes comerciais e observações (opcional)"
            defaultOpen={false}
            summary={
              resumoDetalhesComerciais ||
              'Previsão de faturamento, nº pedido na representada, condição de pagamento e observações'
            }
          >
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <div className="space-y-1.5">
                <Label htmlFor="ped-prev">Previsão de Faturamento</Label>
                <Input
                  id="ped-prev"
                  type="date"
                  disabled={!podeEditar}
                  {...methods.register('previsao_faturamento')}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="ped-num-rep">Nº Pedido na Representada</Label>
                <Input
                  id="ped-num-rep"
                  disabled={!podeEditar}
                  {...methods.register('numero_pedido_representada')}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="ped-cond">Condição de Pagamento</Label>
                <Input
                  id="ped-cond"
                  disabled={!podeEditar}
                  {...methods.register('condicao_pagamento_texto')}
                  placeholder="Conforme negociação"
                />
              </div>
              <div className="space-y-1.5 md:col-span-3">
                <Label htmlFor="ped-obs">Observações</Label>
                <Textarea id="ped-obs" rows={2} disabled={!podeEditar} {...methods.register('observacoes')} />
              </div>
            </div>
          </SecaoRecolhivel>

          <NexusCard
            title="Itens do Pedido de Representação"
            subtitle="Preencha os itens intermediados. Quando houver comissão diferenciada no item, abra a comissão diferenciada para informar percentual e justificativa."
          >
            {fields.length === 0 ? (
              <div className="rounded-lg border border-dashed border-border px-4 py-6 text-center text-sm text-muted-foreground">
                Nenhum item informado.
              </div>
            ) : (
              <div className="space-y-3">
                {fields.map((field, index) => {
                  const linha = watchedItens[index] ?? EMPTY_ITEM;
                  const subtotal = calcLinhaTotal(linha);
                  const temOverride = (linha.aliquota_comissao_override || '').trim() !== '';
                  const overrideAberto = Boolean(expandedOverrides[field.id]) || temOverride;

                  return (
                    <div
                      key={field.id}
                      className="rounded-lg border border-border bg-card p-3.5 space-y-3"
                    >
                      {/* Cabeçalho compacto da linha + ações */}
                      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/60 pb-2">
                        <div className="flex items-center gap-2">
                          <span className="inline-flex h-6 min-w-6 items-center justify-center rounded-md bg-muted px-1.5 text-xs font-semibold text-muted-foreground">
                            #{index + 1}
                          </span>
                          <span className="text-xs font-medium text-muted-foreground">
                            Item do pedido
                          </span>
                          {temOverride ? (
                            <Badge variant="info">
                              Comissão diferenciada {linha.aliquota_comissao_override}%
                            </Badge>
                          ) : null}
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() =>
                              setExpandedOverrides((prev) => ({
                                ...prev,
                                [field.id]: !overrideAberto,
                              }))
                            }
                            className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors ${
                              overrideAberto || temOverride
                                ? 'border-primary/40 bg-primary/10 text-primary'
                                : 'border-border bg-background text-muted-foreground hover:bg-muted/40 hover:text-foreground'
                            }`}
                            title="Definir/visualizar NCM e override de comissão"
                            aria-label={`Comissão diferenciada do item ${index + 1}`}
                          >
                            <Percent className="h-3.5 w-3.5" />
                            <span>{overrideAberto ? 'Ocultar override' : 'Override / NCM'}</span>
                          </button>
                          {podeEditar ? (
                            <button
                              type="button"
                              onClick={() => remove(index)}
                              className="inline-flex items-center gap-1 rounded-md border border-border px-2 py-1 text-xs text-destructive hover:bg-destructive/10"
                              title="Remover item"
                              aria-label={`Remover item ${index + 1}`}
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                              <span className="hidden sm:inline">Remover</span>
                            </button>
                          ) : null}
                        </div>
                      </div>

                      {/* Linha 1: Código e Descrição com largura ampla */}
                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-12">
                        <div className="space-y-1 sm:col-span-4 lg:col-span-3">
                          <Label className="text-xs">Cód. Repr.</Label>
                          <Input
                            disabled={!podeEditar}
                            {...methods.register(`itens.${index}.codigo_item_representada`)}
                            placeholder="Cód. fabricante"
                          />
                        </div>
                        <div className="space-y-1 sm:col-span-8 lg:col-span-9">
                          <Label className="text-xs">Descrição *</Label>
                          <Input
                            disabled={!podeEditar}
                            {...methods.register(`itens.${index}.descricao`)}
                            placeholder="Descrição completa do item"
                          />
                        </div>
                      </div>

                      {/* Linha 2: Unidade, Quantidade, Valor Unitário, Desconto e Subtotal */}
                      <div className="grid grid-cols-2 gap-3 sm:grid-cols-12">
                        <div className="space-y-1 sm:col-span-2">
                          <Label className="text-xs">Un.</Label>
                          <Input
                            disabled={!podeEditar}
                            {...methods.register(`itens.${index}.unidade`)}
                          />
                        </div>
                        <div className="space-y-1 sm:col-span-2">
                          <Label className="text-xs">Qtd.</Label>
                          <Input
                            type="number"
                            step="0.0001"
                            className="text-right tabular-nums"
                            disabled={!podeEditar}
                            {...methods.register(`itens.${index}.quantidade`)}
                          />
                        </div>
                        <div className="space-y-1 sm:col-span-3">
                          <Label className="text-xs">Vl. Unit. (R$)</Label>
                          <Input
                            type="number"
                            step="0.0001"
                            className="text-right tabular-nums"
                            disabled={!podeEditar}
                            {...methods.register(`itens.${index}.valor_unitario`)}
                          />
                        </div>
                        <div className="space-y-1 sm:col-span-2">
                          <Label className="text-xs">Desc. (%)</Label>
                          <Input
                            type="number"
                            step="0.01"
                            className="text-right tabular-nums"
                            disabled={!podeEditar}
                            {...methods.register(`itens.${index}.desconto_percentual`)}
                          />
                        </div>
                        <div className="space-y-1 col-span-2 sm:col-span-3">
                          <Label className="text-xs">Subtotal</Label>
                          <div className="flex h-10 items-center justify-end rounded-md border border-border bg-muted/30 px-3 text-sm font-semibold tabular-nums">
                            {formatBRL(subtotal)}
                          </div>
                        </div>
                      </div>

                      {/* Linha auxiliar expansível: NCM + Override de Comissão */}
                      {overrideAberto ? (
                        <div className="grid grid-cols-1 gap-3 rounded-md border border-border/70 bg-muted/25 p-3 sm:grid-cols-12">
                          <div className="space-y-1 sm:col-span-3">
                            <Label className="text-xs">NCM (opcional)</Label>
                            <Input
                              disabled={!podeEditar}
                              placeholder="8 dígitos"
                              {...methods.register(`itens.${index}.ncm`)}
                            />
                          </div>
                          <div className="space-y-1 sm:col-span-3">
                            <Label className="text-xs">Comissão diferenciada (%)</Label>
                            <Input
                              type="number"
                              step="0.0001"
                              disabled={!podeEditar}
                              placeholder="Opcional"
                              {...methods.register(`itens.${index}.aliquota_comissao_override`)}
                            />
                          </div>
                          <div className="space-y-1 sm:col-span-6">
                            <Label className="text-xs">
                              Justificativa da comissão diferenciada (obrigatória se informar %)
                            </Label>
                            <Input
                              disabled={!podeEditar}
                              placeholder="Ex.: acordo comercial específico aprovado"
                              {...methods.register(`itens.${index}.justificativa_override_comissao`)}
                            />
                          </div>
                        </div>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            )}

            {podeEditar ? (
              <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                <NexusButton
                  type="button"
                  variant="outline"
                  onClick={() => append({ ...EMPTY_ITEM })}
                >
                  <Plus className="h-4 w-4 mr-1" /> Adicionar item
                </NexusButton>
                <div className="text-sm font-semibold tabular-nums">
                  Total estimado: {formatBRL(totalEstimadoCalculado)}
                </div>
              </div>
            ) : null}
          </NexusCard>

          {pedido ? (
            <NexusCard title="Ações de Ciclo de Vida">
              <div className="flex flex-wrap gap-2">
                {pedido.status === 'RASCUNHO' ? (
                  <NexusButton type="button" loading={saving} onClick={() => void handleEnviar()}>
                    <Send className="h-4 w-4 mr-1" /> Enviar à representada
                  </NexusButton>
                ) : null}
                {pedido.status === 'RASCUNHO' || pedido.status === 'ENVIADO_REPRESENTADA' ? (
                  <NexusButton
                    type="button"
                    variant="outline"
                    loading={saving}
                    onClick={() => {
                      setNumeroRepresentadaAcao(pedido.numero_pedido_representada || '');
                      setAcaoCiclo('confirmar');
                    }}
                  >
                    <CheckCircle2 className="h-4 w-4 mr-1" /> Confirmar pedido
                  </NexusButton>
                ) : null}
                {pedido.status === 'CONFIRMADO' ||
                pedido.status === 'PARCIALMENTE_FATURADO' ||
                pedido.status === 'FATURADO' ? (
                  <NexusButton
                    type="button"
                    variant="outline"
                    loading={saving}
                    onClick={() => setAcaoCiclo('encerrar')}
                  >
                    <CheckCircle2 className="h-4 w-4 mr-1" /> Encerrar pedido
                  </NexusButton>
                ) : null}
                {(pedido.status === 'RASCUNHO' ||
                  pedido.status === 'ENVIADO_REPRESENTADA' ||
                  pedido.status === 'CONFIRMADO') &&
                Number(pedido.valor_faturado_acumulado || 0) <= 0 ? (
                  <NexusButton
                    type="button"
                    variant="destructive"
                    loading={saving}
                    onClick={() => setAcaoCiclo('cancelar')}
                  >
                    <XCircle className="h-4 w-4 mr-1" /> Cancelar pedido
                  </NexusButton>
                ) : null}
              </div>
              {acaoCiclo ? (
                <section
                  aria-label="Confirmar ação do pedido"
                  className="mt-4 space-y-3 rounded-md border border-warning/50 bg-muted/20 p-4"
                >
                  <h3 className="text-sm font-semibold">
                    {acaoCiclo === 'confirmar'
                      ? 'Confirmar pedido pela representada'
                      : acaoCiclo === 'cancelar'
                        ? 'Cancelar pedido de representação'
                        : 'Encerrar pedido de representação'}
                  </h3>
                  <p className="text-sm text-muted-foreground">
                    {acaoCiclo === 'confirmar'
                      ? 'O pedido passa a confirmado pela empresa representada. Informe o número do pedido na representada, se houver.'
                      : acaoCiclo === 'cancelar'
                        ? 'O pedido é cancelado e o motivo fica registrado no histórico. Esta ação não apaga documentos já guardados.'
                        : 'O pedido é encerrado e sai do fluxo operacional. Comissões e documentos já registrados não são alterados.'}
                  </p>
                  {acaoCiclo === 'confirmar' ? (
                    <div className="space-y-1.5">
                      <Label htmlFor="numero-pedido-representada-acao">
                        Número do pedido na representada (opcional)
                      </Label>
                      <Input
                        id="numero-pedido-representada-acao"
                        value={numeroRepresentadaAcao}
                        onChange={(e) => setNumeroRepresentadaAcao(e.target.value)}
                      />
                    </div>
                  ) : null}
                  {acaoCiclo === 'cancelar' ? (
                    <div className="space-y-1.5">
                      <Label htmlFor="motivo-cancelamento-pedido-rep">
                        Motivo do cancelamento *
                      </Label>
                      <Textarea
                        id="motivo-cancelamento-pedido-rep"
                        value={motivoCancelamento}
                        onChange={(e) => setMotivoCancelamento(e.target.value)}
                        placeholder="Descreva o motivo do cancelamento"
                      />
                    </div>
                  ) : null}
                  <div className="flex flex-col-reverse gap-2 border-t border-border pt-3 sm:flex-row sm:justify-between">
                    <NexusButton
                      type="button"
                      variant="outline"
                      disabled={saving}
                      onClick={() => setAcaoCiclo(null)}
                    >
                      Voltar
                    </NexusButton>
                    <NexusButton
                      type="button"
                      variant={acaoCiclo === 'cancelar' ? 'destructive' : 'primary'}
                      loading={saving}
                      disabled={acaoCiclo === 'cancelar' && !motivoCancelamento.trim()}
                      onClick={() =>
                        void (acaoCiclo === 'confirmar'
                          ? handleConfirmar()
                          : acaoCiclo === 'cancelar'
                            ? handleCancelar()
                            : handleEncerrar())
                      }
                    >
                      {acaoCiclo === 'confirmar'
                        ? 'Confirmar pedido'
                        : acaoCiclo === 'cancelar'
                          ? 'Cancelar pedido'
                          : 'Encerrar pedido'}
                    </NexusButton>
                  </div>
                </section>
              ) : null}
            </NexusCard>
          ) : null}

          {timeline.length > 0 ? (
            <SecaoRecolhivel title={`Timeline do Pedido (${timeline.length})`}>
              <ul className="space-y-2 text-xs">
                {timeline.map((ev) => (
                  <li
                    key={ev.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-muted/20 px-3 py-2"
                  >
                    <div>
                      <span className="font-semibold">{ev.tipo_evento_label}</span> — {ev.descricao}
                      {ev.motivo ? (
                        <div className="text-muted-foreground">Motivo: {ev.motivo}</div>
                      ) : null}
                    </div>
                    <div className="text-muted-foreground">
                      {ev.ator_nome} · {new Date(ev.criado_em).toLocaleString('pt-BR')}
                    </div>
                  </li>
                ))}
              </ul>
            </SecaoRecolhivel>
          ) : null}
        </form>
      )}
    </FormShell>
  );
};

export default PedidoRepresentacaoDetalhePage;
