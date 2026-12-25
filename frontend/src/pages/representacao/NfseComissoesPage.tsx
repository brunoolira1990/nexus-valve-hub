import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  CheckCircle2,
  Download,
  FileCode2,
  FileText,
  Loader2,
  RefreshCw,
  RotateCcw,
  Save,
  XCircle,
} from 'lucide-react';
import { toast } from 'sonner';
import { Badge, NexusButton, NexusCard } from '@/components/nexus';
import { PageHeader } from '@/components/PageHeader';
import { PaginationControls } from '@/components/list/PaginationControls';
import { RepresentacaoAuditoriaRail } from '@/components/representacao/RepresentacaoAuditoriaRail';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { apiErrorMessage } from '@/services/api/config';
import {
  fechamentosComissaoService,
  nfseComissaoService,
} from '@/services/api/representacao';
import type {
  FechamentoComissao,
  NfseComissao,
  NfseResumoRepresentacao,
  StatusNfseComissao,
} from '@/types/representacao';

const STATUS_NFSE_BADGE: Record<
  StatusNfseComissao,
  { label: string; variant: 'default' | 'success' | 'warning' | 'danger' | 'info' | 'neutral' }
> = {
  RASCUNHO: { label: 'Rascunho', variant: 'neutral' },
  RPS_GERADO: { label: 'RPS/DPS gerado', variant: 'info' },
  AGUARDANDO_EMISSAO_EXTERNA: { label: 'Aguardando emissão externa', variant: 'warning' },
  AUTORIZADA: { label: 'Autorizada', variant: 'success' },
  SUBSTITUIDA: { label: 'Substituída', variant: 'neutral' },
  CANCELADA: { label: 'Cancelada', variant: 'danger' },
  REJEITADA: { label: 'Rejeitada', variant: 'danger' },
};

function formatCurrency(val?: string | number | null): string {
  const n = Number(val ?? 0);
  if (Number.isNaN(n)) return 'R$ 0,00';
  return n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

export default function NfseComissoesPage() {
  // Resumo por competência/empresa (Onda 2, Módulo 6)
  const [competenciaResumo, setCompetenciaResumo] = useState(() =>
    new Date().toISOString().slice(0, 7),
  );
  const [resumo, setResumo] = useState<NfseResumoRepresentacao | null>(null);

  const carregarResumo = useCallback(async (competencia: string) => {
    try {
      setResumo(await nfseComissaoService.resumo(competencia || undefined));
    } catch {
      setResumo(null);
    }
  }, []);

  useEffect(() => {
    void carregarResumo(competenciaResumo);
  }, [carregarResumo, competenciaResumo]);

  const [fechamentosFechados, setFechamentosFechados] = useState<FechamentoComissao[]>([]);
  const [fechamentoIdPrep, setFechamentoIdPrep] = useState('');
  const [preparando, setPreparando] = useState(false);

  const [nfseSel, setNfseSel] = useState<NfseComissao | null>(null);
  const [loadingDetalhe, setLoadingDetalhe] = useState(false);
  const [abaDetalhe, setAbaDetalhe] = useState<'dados' | 'rps' | 'auditoria'>('dados');
  const [auditKey, setAuditKey] = useState(0);

  // Edição de discriminação
  const [discriminacaoEdit, setDiscriminacaoEdit] = useState('');
  const [salvandoEdit, setSalvandoEdit] = useState(false);

  // Registro externo MANUAL_EXTERNO
  const [numNfseExt, setNumNfseExt] = useState('');
  const [codVerifExt, setCodVerifExt] = useState('');
  const [chaveNacExt, setChaveNacExt] = useState('');
  const [xmlAutFile, setXmlAutFile] = useState<File | null>(null);
  const [registrandoExt, setRegistrandoExt] = useState(false);

  // Cancelamento / Substituição
  const [motivoCancSub, setMotivoCancSub] = useState('');
  const [processandoAcao, setProcessandoAcao] = useState(false);

  const list = usePaginatedList<NfseComissao>({
    fetchPage: nfseComissaoService.listPaginated,
    initialPageSize: 20,
    initialFilters: { status: '' },
  });

  useEffect(() => {
    fechamentosComissaoService
      .listPaginated({ page: 1, page_size: 100, status: 'FECHADO' })
      .then((res) => setFechamentosFechados(res.results ?? []))
      .catch(() => {
        // Silencioso
      });
  }, []);

  const carregarDetalhe = useCallback(async (id: number) => {
    setLoadingDetalhe(true);
    try {
      const det = await nfseComissaoService.getById(id);
      setNfseSel(det);
      setDiscriminacaoEdit(det.discriminacao_servicos || '');
      setNumNfseExt(det.numero_nfse || '');
      setCodVerifExt(det.codigo_verificacao || '');
      setChaveNacExt(det.chave_nfse_nacional || '');
      setXmlAutFile(null);
      setMotivoCancSub('');
      setAuditKey((k) => k + 1);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setLoadingDetalhe(false);
    }
  }, []);

  // Link vindo do contrato (tudo ligado): ?nfse=<id> abre aquela NFS-e.
  const [searchParams] = useSearchParams();
  const nfseDeepLink = searchParams.get('nfse');
  useEffect(() => {
    const id = Number(nfseDeepLink);
    if (Number.isInteger(id) && id > 0) void carregarDetalhe(id);
  }, [nfseDeepLink, carregarDetalhe]);

  const handlePreparar = async () => {
    if (!fechamentoIdPrep) {
      toast.error('Selecione um fechamento encerrado (FECHADO) para preparar a NFS-e.');
      return;
    }
    setPreparando(true);
    try {
      const nova = await nfseComissaoService.preparar({
        fechamento: Number(fechamentoIdPrep),
      });
      toast.success(`Rascunho de NFS-e #${nova.id} preparado com tomador contratual.`);
      setFechamentoIdPrep('');
      list.reload();
      await carregarDetalhe(nova.id);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setPreparando(false);
    }
  };

  const handleSalvarDiscriminacao = async () => {
    if (!nfseSel) return;
    setSalvandoEdit(true);
    try {
      const atualizada = await nfseComissaoService.editarRascunho(nfseSel.id, {
        discriminacao_servicos: discriminacaoEdit,
      });
      setNfseSel(atualizada);
      toast.success('Discriminação dos serviços atualizada.');
      setAuditKey((k) => k + 1);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSalvandoEdit(false);
    }
  };

  const handleGerarRps = async () => {
    if (!nfseSel) return;
    setProcessandoAcao(true);
    try {
      const atualizada = await nfseComissaoService.gerarRps(nfseSel.id);
      setNfseSel(atualizada);
      toast.success(`RPS/DPS #${atualizada.numero_rps} estruturado e XML custodiado.`);
      list.reload();
      setAuditKey((k) => k + 1);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setProcessandoAcao(false);
    }
  };

  const handleRegistrarExterna = async () => {
    if (!nfseSel || !numNfseExt.trim()) {
      toast.error('Informe o número oficial da NFS-e emitida externamente.');
      return;
    }
    setRegistrandoExt(true);
    try {
      const atualizada = await nfseComissaoService.registrarExterna(nfseSel.id, {
        numero_nfse: numNfseExt.trim(),
        codigo_verificacao: codVerifExt.trim(),
        chave_nfse_nacional: chaveNacExt.trim(),
        xml_autorizado: xmlAutFile,
      });
      setNfseSel(atualizada);
      toast.success(`NFS-e ${atualizada.numero_nfse} registrada como AUTORIZADA.`);
      list.reload();
      setAuditKey((k) => k + 1);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setRegistrandoExt(false);
    }
  };

  const handleCancelarOuSubstituir = async (modo: 'cancelar' | 'substituir') => {
    if (!nfseSel) return;
    if (!motivoCancSub.trim()) {
      toast.error('Informe o motivo obrigatório.');
      return;
    }
    setProcessandoAcao(true);
    try {
      if (modo === 'cancelar') {
        const atualizada = await nfseComissaoService.cancelar(nfseSel.id, motivoCancSub.trim());
        setNfseSel(atualizada);
        toast.success('NFS-e cancelada e fechamento liberado.');
      } else {
        const res = await nfseComissaoService.substituir(nfseSel.id, {
          motivo: motivoCancSub.trim(),
        });
        toast.success(`NFS-e substituída. Nova substituta #${res.nova_nfse.id} preparada.`);
        await carregarDetalhe(res.nova_nfse.id);
      }
      list.reload();
      setAuditKey((k) => k + 1);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setProcessandoAcao(false);
    }
  };

  const handleDownloadXml = async (tipo: 'rps' | 'autorizado' | 'cancelamento') => {
    if (!nfseSel) return;
    try {
      const blob = await nfseComissaoService.downloadXml(nfseSel.id, tipo);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `nfse_${nfseSel.numero_nfse || nfseSel.numero_rps || nfseSel.id}_${tipo}.xml`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      toast.success('Download auditado do XML concluído.');
      setAuditKey((k) => k + 1);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="NFS-e de Comissões (Representação Comercial)"
        description="Estruturação de RPS/DPS e registro de NFS-e emitida externamente (MANUAL_EXTERNO) com arquitetura de adapters plugáveis, custódia imutável de XML e tomador estritamente contratual."
        actions={
          <NexusButton
            variant="outline"
            onClick={() => {
              list.reload();
              void carregarResumo(competenciaResumo);
            }}
          >
            <RefreshCw className="mr-2 h-4 w-4" />
            Atualizar
          </NexusButton>
        }
      />

      {/* Resumo por competência/empresa (escopo da empresa ativa) */}
      <NexusCard
        title="Resumo por Competência e Empresa"
        subtitle="Totais das NFS-e de comissão no escopo da empresa selecionada no cabeçalho (consolidado soma as empresas permitidas)."
      >
        <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="space-y-1">
            <Label htmlFor="competencia-resumo-nfse">Competência</Label>
            <Input
              id="competencia-resumo-nfse"
              type="month"
              value={competenciaResumo}
              onChange={(e) => setCompetenciaResumo(e.target.value)}
            />
          </div>
          {resumo && (
            <div className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
              <span>
                NFS-e: <strong>{resumo.totais.total}</strong>
              </span>
              <span>
                Autorizadas: <strong>{resumo.autorizadas}</strong>
              </span>
              <span>
                Pendentes de emissão: <strong>{resumo.pendentes_emissao}</strong>
              </span>
              <span>
                Canceladas: <strong>{resumo.canceladas}</strong>
              </span>
              <span>
                Serviços: <strong>{formatCurrency(resumo.totais.valor_servicos)}</strong>
              </span>
              <span>
                ISS: <strong>{formatCurrency(resumo.totais.valor_iss)}</strong>
              </span>
              <span>
                Retenções: <strong>{formatCurrency(resumo.totais.total_retencoes)}</strong>
              </span>
              <span>
                Líquido: <strong>{formatCurrency(resumo.totais.valor_liquido_nfse)}</strong>
              </span>
            </div>
          )}
        </div>
        {resumo && resumo.por_empresa_competencia.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs uppercase text-muted-foreground">
                  <th className="py-2 pr-3">Competência</th>
                  <th className="py-2 pr-3">Empresa emissora</th>
                  <th className="py-2 pr-3 text-right">NFS-e</th>
                  <th className="py-2 pr-3 text-right">Serviços</th>
                  <th className="py-2 pr-3 text-right">Base ISS</th>
                  <th className="py-2 pr-3 text-right">ISS</th>
                  <th className="py-2 pr-3 text-right">Retenções</th>
                  <th className="py-2 text-right">Líquido</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {resumo.por_empresa_competencia.map((linha) => (
                  <tr key={`${linha.competencia}-${linha.empresa}`}>
                    <td className="py-2.5 pr-3">{linha.competencia}</td>
                    <td className="py-2.5 pr-3">{linha.empresa_nome}</td>
                    <td className="py-2.5 pr-3 text-right">{linha.total}</td>
                    <td className="py-2.5 pr-3 text-right">
                      {formatCurrency(linha.valor_servicos)}
                    </td>
                    <td className="py-2.5 pr-3 text-right">
                      {formatCurrency(linha.base_calculo_iss)}
                    </td>
                    <td className="py-2.5 pr-3 text-right">{formatCurrency(linha.valor_iss)}</td>
                    <td className="py-2.5 pr-3 text-right">
                      {formatCurrency(linha.total_retencoes)}
                    </td>
                    <td className="py-2.5 text-right">
                      {formatCurrency(linha.valor_liquido_nfse)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="rounded-lg border border-dashed border-border p-6 text-center text-sm text-muted-foreground">
            Nenhuma NFS-e nesta competência no escopo selecionado.
          </div>
        )}
      </NexusCard>

      {/* Preparar NFS-e a partir de Fechamento Encerrado */}
      <NexusCard
        title="Preparar Nova NFS-e a partir de Fechamento Encerrado"
        subtitle="Apenas fechamentos no status FECHADO (congelados) podem gerar NFS-e. O tomador será a Empresa Representada contratante (ou tomador contratual customizado), nunca o cliente comprador da mercadoria."
      >
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="flex-1 space-y-1">
            <Label htmlFor="sel-fechamento-nfse">Fechamento Encerrado (FECHADO)</Label>
            <select
              id="sel-fechamento-nfse"
              className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              value={fechamentoIdPrep}
              onChange={(e) => setFechamentoIdPrep(e.target.value)}
            >
              <option value="">Selecione um fechamento congelado…</option>
              {fechamentosFechados.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.numero} — {f.representada_nome} ({formatCurrency(f.valor_liquido_comissao)})
                </option>
              ))}
            </select>
          </div>
          <NexusButton onClick={handlePreparar} disabled={preparando}>
            {preparando ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <FileText className="mr-2 h-4 w-4" />
            )}
            Preparar Rascunho de NFS-e
          </NexusButton>
        </div>
      </NexusCard>

      {/* Lista de NFS-e */}
      <NexusCard title="NFS-e de Comissões Registradas">
        <div className="mb-4 grid grid-cols-1 gap-3 md:grid-cols-3">
          <Input
            placeholder="Buscar por número NFS-e, RPS, fechamento ou tomador…"
            value={list.search}
            onChange={(e) => list.setSearch(e.target.value)}
          />
          <select
            aria-label="Filtrar status NFS-e"
            className="h-10 rounded-md border border-input bg-background px-3 text-sm"
            value={String(list.filters.status ?? '')}
            onChange={(e) => list.setFilter('status', e.target.value)}
          >
            <option value="">Status: Todos</option>
            <option value="RASCUNHO">Rascunho</option>
            <option value="AGUARDANDO_EMISSAO_EXTERNA">Aguardando emissão externa</option>
            <option value="AUTORIZADA">Autorizada</option>
            <option value="SUBSTITUIDA">Substituída</option>
            <option value="CANCELADA">Cancelada</option>
          </select>
        </div>

        {list.loading ? (
          <div className="py-8 text-center text-sm text-muted-foreground">Carregando NFS-e…</div>
        ) : list.items.length === 0 ? (
          <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
            Nenhuma NFS-e de comissão registrada ainda.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs uppercase text-muted-foreground">
                  <th className="py-2 pr-3">NFS-e / RPS</th>
                  <th className="py-2 pr-3">Fechamento</th>
                  <th className="py-2 pr-3">Tomador Contratual</th>
                  <th className="py-2 pr-3 text-right">Bruto / Líquido</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 text-right">Ações</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {list.items.map((n) => {
                  const st = STATUS_NFSE_BADGE[n.status] ?? {
                    label: n.status,
                    variant: 'neutral' as const,
                  };
                  return (
                    <tr key={n.id} className={nfseSel?.id === n.id ? 'bg-primary/5' : ''}>
                      <td className="py-2.5 pr-3">
                        <div className="font-medium">
                          {n.numero_nfse ? `NFS-e ${n.numero_nfse}` : `Rascunho #${n.id}`}
                        </div>
                        <div className="text-xs text-muted-foreground">
                          {n.numero_rps ? `RPS ${n.numero_rps}/${n.serie_rps}` : 'Sem RPS'} ·{' '}
                          {n.provedor_utilizado}
                        </div>
                        <div className="text-xs text-muted-foreground">
                          {n.empresa_nome} · competência {n.competencia?.slice(0, 7)}
                          {n.vendedor_nome ? ` · vendedor ${n.vendedor_nome}` : ''}
                        </div>
                      </td>
                      <td className="py-2.5 pr-3 text-xs">{n.fechamento_numero}</td>
                      <td className="py-2.5 pr-3">
                        <div className="font-medium">{n.tomador_razao_social}</div>
                        <div className="text-xs text-muted-foreground font-mono">
                          {n.tomador_cnpj} ({n.tomador_modo})
                        </div>
                      </td>
                      <td className="py-2.5 pr-3 text-right">
                        <div className="font-semibold">{formatCurrency(n.valor_servicos)}</div>
                        <div className="text-xs text-muted-foreground">
                          Líq.: {formatCurrency(n.valor_liquido_nfse)}
                        </div>
                      </td>
                      <td className="py-2.5 pr-3">
                        <Badge variant={st.variant}>{st.label}</Badge>
                      </td>
                      <td className="py-2.5 text-right">
                        <NexusButton
                          size="sm"
                          variant="outline"
                          onClick={() => carregarDetalhe(n.id)}
                        >
                          <FileCode2 className="mr-1.5 h-3.5 w-3.5" />
                          Gerenciar
                        </NexusButton>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        <div className="mt-4">
          <PaginationControls
            page={list.page}
            pageSize={list.pageSize}
            count={list.count}
            totalPages={list.totalPages}
            onPageChange={list.setPage}
            onPageSizeChange={list.setPageSize}
          />
        </div>
      </NexusCard>

      {/* Painel de Gestão da NFS-e Selecionada */}
      {nfseSel && (
        <NexusCard
          title={`NFS-e ${nfseSel.numero_nfse || `#${nfseSel.id}`} — Fechamento ${nfseSel.fechamento_numero}`}
          subtitle={`Tomador Contratual: ${nfseSel.tomador_razao_social} (CNPJ ${nfseSel.tomador_cnpj}) · Modo: ${nfseSel.provedor_utilizado}`}
          actions={
            <div className="flex flex-wrap gap-2">
              {(nfseSel.possui_xml_rps || nfseSel.tem_xml_rps) && (
                <NexusButton size="sm" variant="outline" onClick={() => handleDownloadXml('rps')}>
                  <Download className="mr-1.5 h-3.5 w-3.5" />
                  XML RPS/DPS
                </NexusButton>
              )}
              {(nfseSel.possui_xml_autorizado || nfseSel.tem_xml_autorizado) && (
                <NexusButton
                  size="sm"
                  variant="outline"
                  onClick={() => handleDownloadXml('autorizado')}
                >
                  <Download className="mr-1.5 h-3.5 w-3.5" />
                  XML Autorizado
                </NexusButton>
              )}
            </div>
          }
        >
          {loadingDetalhe ? (
            <div className="py-6 text-sm text-muted-foreground">Carregando detalhes…</div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap gap-2 border-b border-border pb-3">
                <NexusButton
                  size="sm"
                  variant={abaDetalhe === 'dados' ? 'default' : 'outline'}
                  onClick={() => setAbaDetalhe('dados')}
                >
                  Discriminação, RPS & Registro Externo
                </NexusButton>
                <NexusButton
                  size="sm"
                  variant={abaDetalhe === 'rps' ? 'default' : 'outline'}
                  onClick={() => setAbaDetalhe('rps')}
                >
                  Payload RPS/DPS & Cálculo Tributário
                </NexusButton>
                <NexusButton
                  size="sm"
                  variant={abaDetalhe === 'auditoria' ? 'default' : 'outline'}
                  onClick={() => setAbaDetalhe('auditoria')}
                >
                  Auditoria
                </NexusButton>
              </div>

              {abaDetalhe === 'dados' && (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 gap-3 md:grid-cols-5 text-xs">
                    <div className="rounded border border-border p-2.5">
                      <div className="text-muted-foreground">Valor Serviços</div>
                      <div className="font-semibold text-sm">
                        {formatCurrency(nfseSel.valor_servicos)}
                      </div>
                    </div>
                    <div className="rounded border border-border p-2.5">
                      <div className="text-muted-foreground">ISS ({nfseSel.aliquota_iss ?? 0}%)</div>
                      <div className="font-semibold text-sm">{formatCurrency(nfseSel.valor_iss)}</div>
                    </div>
                    <div className="rounded border border-border p-2.5">
                      <div className="text-muted-foreground">Total Retenções</div>
                      <div className="font-semibold text-sm text-destructive">
                        {formatCurrency(nfseSel.total_retencoes)}
                      </div>
                    </div>
                    <div className="rounded border border-border p-2.5">
                      <div className="text-muted-foreground">IBS / CBS Est.</div>
                      <div className="font-semibold text-sm">
                        {formatCurrency(nfseSel.valor_ibs_estimado)} /{' '}
                        {formatCurrency(nfseSel.valor_cbs_estimado)}
                      </div>
                    </div>
                    <div className="rounded border border-border p-2.5">
                      <div className="text-muted-foreground">Líquido NFS-e</div>
                      <div className="font-bold text-sm text-primary">
                        {formatCurrency(nfseSel.valor_liquido_nfse)}
                      </div>
                    </div>
                  </div>

                  {/* Discriminação editável enquanto aberta */}
                  <div className="space-y-2">
                    <Label htmlFor="disc-nfse">Discriminação dos Serviços</Label>
                    <Textarea
                      id="disc-nfse"
                      rows={3}
                      disabled={!nfseSel.eh_editavel}
                      value={discriminacaoEdit}
                      onChange={(e) => setDiscriminacaoEdit(e.target.value)}
                    />
                    {nfseSel.eh_editavel && (
                      <div className="flex flex-wrap gap-2">
                        <NexusButton
                          size="sm"
                          variant="outline"
                          disabled={salvandoEdit}
                          onClick={handleSalvarDiscriminacao}
                        >
                          <Save className="mr-1.5 h-3.5 w-3.5" />
                          Salvar Discriminação
                        </NexusButton>
                        <NexusButton
                          size="sm"
                          disabled={processandoAcao}
                          onClick={handleGerarRps}
                        >
                          <FileCode2 className="mr-1.5 h-3.5 w-3.5" />
                          Gerar RPS/DPS Estruturado
                        </NexusButton>
                      </div>
                    )}
                  </div>

                  {/* Registro de emissão externa MANUAL_EXTERNO */}
                  {nfseSel.eh_editavel && (
                    <div className="rounded-lg border border-border bg-muted/20 p-4 space-y-3">
                      <div className="text-sm font-semibold">
                        Registrar NFS-e Emitida Externamente (MANUAL_EXTERNO)
                      </div>
                      <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
                        <div className="space-y-1">
                          <Label htmlFor="num-nfse-ext">Número oficial NFS-e</Label>
                          <Input
                            id="num-nfse-ext"
                            value={numNfseExt}
                            onChange={(e) => setNumNfseExt(e.target.value)}
                          />
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor="cod-verif-ext">Código de verificação</Label>
                          <Input
                            id="cod-verif-ext"
                            value={codVerifExt}
                            onChange={(e) => setCodVerifExt(e.target.value)}
                          />
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor="chave-nac-ext">Chave Nacional (opcional)</Label>
                          <Input
                            id="chave-nac-ext"
                            value={chaveNacExt}
                            onChange={(e) => setChaveNacExt(e.target.value)}
                          />
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor="xml-aut-ext">XML Autorizado (custódia imutável)</Label>
                          <Input
                            id="xml-aut-ext"
                            type="file"
                            accept=".xml,text/xml,application/xml"
                            onChange={(e) => setXmlAutFile(e.target.files?.[0] ?? null)}
                          />
                        </div>
                      </div>
                      <NexusButton
                        variant="success"
                        disabled={registrandoExt}
                        onClick={handleRegistrarExterna}
                      >
                        <CheckCircle2 className="mr-1.5 h-4 w-4" />
                        Confirmar Registro da NFS-e Autorizada
                      </NexusButton>
                    </div>
                  )}

                  {/* Cancelamento / Substituição */}
                  {!['CANCELADA', 'SUBSTITUIDA'].includes(nfseSel.status) && (
                    <div className="rounded-lg border border-border p-4 space-y-2">
                      <Label htmlFor="motivo-canc-sub">
                        Motivo (obrigatório para Cancelar ou Substituir)
                      </Label>
                      <Input
                        id="motivo-canc-sub"
                        value={motivoCancSub}
                        onChange={(e) => setMotivoCancSub(e.target.value)}
                      />
                      <div className="flex flex-wrap gap-2 pt-1">
                        {nfseSel.status === 'AUTORIZADA' && (
                          <NexusButton
                            size="sm"
                            variant="warning"
                            disabled={processandoAcao}
                            onClick={() => handleCancelarOuSubstituir('substituir')}
                          >
                            <RotateCcw className="mr-1.5 h-3.5 w-3.5" />
                            Substituir NFS-e
                          </NexusButton>
                        )}
                        <NexusButton
                          size="sm"
                          variant="destructive"
                          disabled={processandoAcao}
                          onClick={() => handleCancelarOuSubstituir('cancelar')}
                        >
                          <XCircle className="mr-1.5 h-3.5 w-3.5" />
                          Cancelar NFS-e
                        </NexusButton>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {abaDetalhe === 'rps' && (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div>
                    <div className="mb-1 text-xs font-semibold">Payload Canônico RPS/DPS</div>
                    <pre className="max-h-80 overflow-auto rounded-md bg-muted/30 p-3 text-xs font-mono">
                      {JSON.stringify(nfseSel.payload_rps_json || {}, null, 2)}
                    </pre>
                  </div>
                  <div>
                    <div className="mb-1 text-xs font-semibold">Memória de Cálculo Tributário</div>
                    <pre className="max-h-80 overflow-auto rounded-md bg-muted/30 p-3 text-xs font-mono">
                      {JSON.stringify(nfseSel.calculo_tributario_json || {}, null, 2)}
                    </pre>
                  </div>
                </div>
              )}

              {abaDetalhe === 'auditoria' && (
                <RepresentacaoAuditoriaRail
                  modelName="nfsecomissao"
                  objectId={nfseSel.id}
                  reloadKey={auditKey}
                />
              )}
            </div>
          )}
        </NexusCard>
      )}
    </div>
  );
}
