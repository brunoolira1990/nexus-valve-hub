import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileCode2,
  History,
  Link2,
  Loader2,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Upload,
} from 'lucide-react';
import { toast } from 'sonner';
import { Badge, NexusButton, NexusCard } from '@/components/nexus';
import { PageHeader } from '@/components/PageHeader';
import { PaginationControls } from '@/components/list/PaginationControls';
import {
  EmpresaRepresentacaoSelect,
  RepresentadaSearchSelect,
} from '@/components/representacao/RepresentacaoEntitySelects';
import { RepresentacaoAuditoriaRail } from '@/components/representacao/RepresentacaoAuditoriaRail';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { apiErrorMessage } from '@/services/api/config';
import {
  documentosTerceirosService,
  pedidosRepresentacaoService,
  type VinculoFaturamentoPayloadItem,
} from '@/services/api/representacao';
import type { Empresa } from '@/types';
import type {
  DocumentoFiscalTerceiro,
  EmpresaRepresentada,
  PedidoRepresentacao,
  RespostaImportacaoXmlLote,
  StatusFiscalTerceiro,
  StatusValidacaoOperacionalXml,
  StatusVinculacaoDocumento,
  VinculoFaturamentoHistorico,
} from '@/types/representacao';

const STATUS_FISCAL_BADGE: Record<
  StatusFiscalTerceiro,
  { label: string; variant: 'success' | 'warning' | 'danger' | 'neutral' | 'info' }
> = {
  AUTORIZADA: { label: 'Autorizada', variant: 'success' },
  CANCELADA: { label: 'Cancelada SEFAZ', variant: 'danger' },
  DEVOLVIDA_PARCIAL: { label: 'Devolvida parcial', variant: 'warning' },
  DEVOLVIDA_TOTAL: { label: 'Devolvida total', variant: 'danger' },
  DENEGADA: { label: 'Denegada', variant: 'danger' },
  INVALIDADA: { label: 'Invalidada', variant: 'neutral' },
};

const STATUS_VALIDACAO_BADGE: Record<
  StatusValidacaoOperacionalXml,
  { label: string; variant: 'success' | 'warning' | 'danger' | 'info' }
> = {
  VALIDO: { label: 'Válido', variant: 'success' },
  PENDENTE_AUTORIZACAO_EXCECAO: { label: 'Pendente exceção', variant: 'warning' },
  EXCECAO_AUTORIZADA: { label: 'Exceção autorizada', variant: 'info' },
  REJEITADO_OPERACIONAL: { label: 'Rejeitado', variant: 'danger' },
};

const STATUS_VINCULACAO_BADGE: Record<
  StatusVinculacaoDocumento,
  { label: string; variant: 'success' | 'warning' | 'danger' | 'neutral' | 'info' }
> = {
  PENDENTE: { label: 'Pendente vínculo', variant: 'neutral' },
  PARCIAL: { label: 'Parcial', variant: 'warning' },
  VINCULADA: { label: 'Vinculada', variant: 'success' },
  DIVERGENTE: { label: 'Divergente', variant: 'danger' },
  IGNORADA: { label: 'Ignorada', variant: 'neutral' },
};

function formatCurrency(value?: string | number | null): string {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) return 'R$ 0,00';
  return num.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

interface LinhaVinculoForm {
  pedido: string;
  quantidade_vinculada: string;
  valor_vinculado: string;
  observacoes: string;
}

export default function DocumentosTerceirosPage() {
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [uploadEmpresa, setUploadEmpresa] = useState<Empresa | null>(null);
  const [uploadRepresentada, setUploadRepresentada] = useState<EmpresaRepresentada | null>(null);
  const [uploadObs, setUploadObs] = useState('');
  const [uploading, setUploading] = useState(false);
  const [ultimoLote, setUltimoLote] = useState<RespostaImportacaoXmlLote | null>(null);

  const [docSelecionado, setDocSelecionado] = useState<DocumentoFiscalTerceiro | null>(null);
  const [loadingDetalhe, setLoadingDetalhe] = useState(false);
  const [historicoVinculos, setHistoricoVinculos] = useState<VinculoFaturamentoHistorico[]>([]);
  const [abaDetalhe, setAbaDetalhe] = useState<'resumo' | 'itens' | 'vinculos' | 'auditoria'>('resumo');
  const [auditReloadKey, setAuditReloadKey] = useState(0);

  // Form de autorização de exceção
  const [excecaoCategoria, setExcecaoCategoria] = useState('EXCECAO_OPERACIONAL_AUTORIZADA');
  const [excecaoJustificativa, setExcecaoJustificativa] = useState('');
  const [excecaoRepresentada, setExcecaoRepresentada] = useState<EmpresaRepresentada | null>(null);
  const [salvandoExcecao, setSalvandoExcecao] = useState(false);

  // Form de vínculo / correção N:M
  const [pedidosDisponiveis, setPedidosDisponiveis] = useState<PedidoRepresentacao[]>([]);
  const [linhasVinculo, setLinhasVinculo] = useState<LinhaVinculoForm[]>([
    { pedido: '', quantidade_vinculada: '0', valor_vinculado: '', observacoes: '' },
  ]);
  const [motivoVinculo, setMotivoVinculo] = useState('');
  const [salvandoVinculo, setSalvandoVinculo] = useState(false);

  const list = usePaginatedList<DocumentoFiscalTerceiro>({
    fetchPage: documentosTerceirosService.listPaginated,
    initialPageSize: 20,
    initialFilters: {
      status_fiscal: '',
      status_validacao_operacional: '',
      status_vinculacao: '',
    },
  });

  useEffect(() => {
    pedidosRepresentacaoService
      .listPaginated({ page: 1, page_size: 100 })
      .then((res) => setPedidosDisponiveis(res.results ?? []))
      .catch(() => {
        // Silencioso: lista auxiliar para vínculo manual
      });
  }, []);

  const carregarDetalhe = useCallback(async (id: number) => {
    setLoadingDetalhe(true);
    try {
      const [detalhe, hist] = await Promise.all([
        documentosTerceirosService.getById(id),
        documentosTerceirosService.historicoVinculos(id),
      ]);
      setDocSelecionado(detalhe);
      setHistoricoVinculos(hist);
      setExcecaoRepresentada(null);
      if (detalhe.vinculos_ativos && detalhe.vinculos_ativos.length > 0) {
        setLinhasVinculo(
          detalhe.vinculos_ativos.map((v) => ({
            pedido: String(v.pedido),
            quantidade_vinculada: v.quantidade_vinculada,
            valor_vinculado: v.valor_vinculado,
            observacoes: v.observacoes || '',
          })),
        );
      } else {
        setLinhasVinculo([
          {
            pedido: '',
            quantidade_vinculada: '0',
            valor_vinculado: detalhe.v_prod || detalhe.v_nf || '',
            observacoes: '',
          },
        ]);
      }
      setMotivoVinculo('');
      setAuditReloadKey((k) => k + 1);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setLoadingDetalhe(false);
    }
  }, []);

  const handleImportarXmls = async () => {
    if (selectedFiles.length === 0) {
      toast.error('Selecione ao menos um arquivo XML (.xml) para importar.');
      return;
    }
    setUploading(true);
    try {
      const resp = await documentosTerceirosService.importarXmls({
        arquivos: selectedFiles,
        empresa: uploadEmpresa?.id ?? null,
        representada: uploadRepresentada?.id ?? null,
        observacoes: uploadObs,
      });
      setUltimoLote(resp);
      setSelectedFiles([]);
      setUploadObs('');
      toast.success(
        `Lote #${resp.lote.id} processado: ${resp.lote.importados} importado(s), ${resp.lote.pendentes_excecao} pendente(s) de exceção, ${resp.lote.duplicados} duplicado(s), ${resp.lote.erros} erro(s).`,
      );
      list.reload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setUploading(false);
    }
  };

  const handleDownloadXml = async (doc: DocumentoFiscalTerceiro) => {
    try {
      const blob = await documentosTerceirosService.downloadXml(doc.id, 'Consulta operacional');
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = doc.nome_arquivo_original || `nfe_${doc.numero}.xml`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      toast.success('Download auditado do XML original concluído.');
      if (docSelecionado?.id === doc.id) {
        setAuditReloadKey((k) => k + 1);
      }
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  const handleVerificarIntegridade = async (doc: DocumentoFiscalTerceiro) => {
    try {
      const res = await documentosTerceirosService.verificarIntegridade(doc.id);
      if (res.integro) {
        toast.success(`Integridade SHA-256 confirmada (${res.sha256_calculado.slice(0, 16)}…).`);
      } else {
        toast.error('Divergência de integridade detectada no SHA-256 do arquivo XML.');
      }
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  const handleAutorizarExcecao = async () => {
    if (!docSelecionado) return;
    if (!excecaoJustificativa.trim()) {
      toast.error('Informe uma justificativa obrigatória para autorizar a exceção.');
      return;
    }
    setSalvandoExcecao(true);
    try {
      await documentosTerceirosService.autorizarExcecao(docSelecionado.id, {
        categoria_excecao: excecaoCategoria,
        justificativa: excecaoJustificativa.trim(),
        representada: excecaoRepresentada?.id ?? docSelecionado.representada ?? null,
      });
      toast.success('Exceção de XML autorizada com trilha auditada.');
      setExcecaoJustificativa('');
      await carregarDetalhe(docSelecionado.id);
      list.reload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSalvandoExcecao(false);
    }
  };

  const handleSalvarVinculos = async (modoCorrecao: boolean) => {
    if (!docSelecionado) return;
    const itensPayload: VinculoFaturamentoPayloadItem[] = linhasVinculo
      .filter((l) => l.pedido && Number(l.valor_vinculado) > 0)
      .map((l) => ({
        pedido: Number(l.pedido),
        quantidade_vinculada: l.quantidade_vinculada || '0',
        valor_vinculado: l.valor_vinculado,
        observacoes: l.observacoes,
      }));

    if (!modoCorrecao && itensPayload.length === 0) {
      toast.error('Informe ao menos um pedido e valor vinculado maior que zero.');
      return;
    }
    if (modoCorrecao && !motivoVinculo.trim()) {
      toast.error('Informe o motivo obrigatório para corrigir ou desvincular o faturamento.');
      return;
    }

    setSalvandoVinculo(true);
    try {
      if (modoCorrecao) {
        await documentosTerceirosService.corrigirVinculos(docSelecionado.id, {
          itens: itensPayload,
          motivo: motivoVinculo.trim(),
        });
        toast.success('Vínculos corrigidos com histórico auditado.');
      } else {
        await documentosTerceirosService.vincularPedidos(docSelecionado.id, {
          itens: itensPayload,
          motivo: motivoVinculo.trim(),
        });
        toast.success('Vínculo(s) de faturamento registrado(s) com sucesso.');
      }
      await carregarDetalhe(docSelecionado.id);
      list.reload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSalvandoVinculo(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="XMLs e Documentos Fiscais de Terceiros"
        description="Custódia imutável (bytes originais + SHA-256), validação contextual por operação e vínculos parciais N:M com pedidos de representação."
        actions={
          <NexusButton variant="outline" onClick={() => list.reload()}>
            <RefreshCw className="mr-2 h-4 w-4" />
            Atualizar
          </NexusButton>
        }
      />

      {/* Bloco de Importação em Lote */}
      <NexusCard
        title="Importar XMLs de Terceiros ou Eventos SEFAZ"
        subtitle="Os bytes originais são custodiados sem re-serialização e validados à luz da representada (incluindo filiais autorizadas) e do cliente comprador."
      >
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-1.5">
            <Label>Empresa Representante (opcional)</Label>
            <EmpresaRepresentacaoSelect
              valueId={uploadEmpresa?.id ?? null}
              selectedEmpresa={uploadEmpresa}
              onSelect={setUploadEmpresa}
              onClear={() => setUploadEmpresa(null)}
            />
          </div>
          <div className="space-y-1.5">
            <Label>Empresa Representada (opcional)</Label>
            <RepresentadaSearchSelect
              valueId={uploadRepresentada?.id ?? null}
              selectedRepresentada={uploadRepresentada}
              onSelect={setUploadRepresentada}
              onClear={() => setUploadRepresentada(null)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="xml-terceiro-files">Arquivos XML (.xml)</Label>
            <Input
              id="xml-terceiro-files"
              type="file"
              accept=".xml,text/xml,application/xml"
              multiple
              onChange={(e) => setSelectedFiles(Array.from(e.target.files ?? []))}
            />
            {selectedFiles.length > 0 && (
              <p className="text-xs text-muted-foreground">
                {selectedFiles.length} arquivo(s) selecionado(s)
              </p>
            )}
          </div>
          <div className="flex flex-col justify-end gap-2">
            <Input
              placeholder="Observação do lote (opcional)"
              value={uploadObs}
              onChange={(e) => setUploadObs(e.target.value)}
            />
            <NexusButton onClick={handleImportarXmls} disabled={uploading}>
              {uploading ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <Upload className="mr-2 h-4 w-4" />
              )}
              Importar e Custodiar XMLs
            </NexusButton>
          </div>
        </div>

        {ultimoLote && (
          <div className="mt-4 rounded-lg border border-border bg-muted/20 p-3 text-xs space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-foreground">Lote #{ultimoLote.lote.id}</span>
              <Badge variant="success">{ultimoLote.lote.importados} importado(s)</Badge>
              <Badge variant="warning">
                {ultimoLote.lote.pendentes_excecao} pendente(s) de exceção
              </Badge>
              <Badge variant="neutral">{ultimoLote.lote.duplicados} duplicado(s)</Badge>
              {ultimoLote.lote.erros > 0 && (
                <Badge variant="danger">{ultimoLote.lote.erros} erro(s)</Badge>
              )}
            </div>
            <ul className="space-y-1">
              {ultimoLote.resultados.map((r, i) => (
                <li key={`${r.nome_arquivo}-${i}`} className="flex flex-wrap items-center gap-2">
                  <span className="font-medium text-foreground">{r.nome_arquivo}:</span>
                  <span className="text-muted-foreground">{r.mensagem}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </NexusCard>

      {/* Filtros e Listagem */}
      <NexusCard
        title="Documentos Custodiados"
        subtitle="Segregados da emissão própria de NF-e e sem impacto em estoque ou financeiro legado."
      >
        <div className="mb-4 grid grid-cols-1 gap-3 md:grid-cols-4">
          <Input
            placeholder="Buscar por chave, número, emitente ou cliente…"
            value={list.search}
            onChange={(e) => list.setSearch(e.target.value)}
          />
          <select
            aria-label="Filtrar status de validação"
            className="h-10 rounded-md border border-input bg-background px-3 text-sm"
            value={String(list.filters.status_validacao_operacional ?? '')}
            onChange={(e) => list.setFilter('status_validacao_operacional', e.target.value)}
          >
            <option value="">Validação: Todas</option>
            <option value="VALIDO">Válido</option>
            <option value="PENDENTE_AUTORIZACAO_EXCECAO">Pendente de exceção</option>
            <option value="EXCECAO_AUTORIZADA">Exceção autorizada</option>
            <option value="REJEITADO_OPERACIONAL">Rejeitado</option>
          </select>
          <select
            aria-label="Filtrar status de vinculação"
            className="h-10 rounded-md border border-input bg-background px-3 text-sm"
            value={String(list.filters.status_vinculacao ?? '')}
            onChange={(e) => list.setFilter('status_vinculacao', e.target.value)}
          >
            <option value="">Vínculo: Todos</option>
            <option value="PENDENTE">Pendente</option>
            <option value="PARCIAL">Parcial</option>
            <option value="VINCULADA">Vinculada</option>
          </select>
          <select
            aria-label="Filtrar status fiscal"
            className="h-10 rounded-md border border-input bg-background px-3 text-sm"
            value={String(list.filters.status_fiscal ?? '')}
            onChange={(e) => list.setFilter('status_fiscal', e.target.value)}
          >
            <option value="">Status Fiscal: Todos</option>
            <option value="AUTORIZADA">Autorizada</option>
            <option value="CANCELADA">Cancelada</option>
            <option value="DEVOLVIDA_PARCIAL">Devolvida parcial</option>
            <option value="DEVOLVIDA_TOTAL">Devolvida total</option>
          </select>
        </div>

        {list.loading ? (
          <div className="flex items-center justify-center py-10 text-sm text-muted-foreground">
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            Carregando documentos de terceiros…
          </div>
        ) : list.items.length === 0 ? (
          <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
            Nenhum documento fiscal de terceiro custodiado com os filtros atuais.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs uppercase text-muted-foreground">
                  <th className="py-2.5 pr-3">NF-e / Tipo</th>
                  <th className="py-2.5 pr-3">Representada / Emitente</th>
                  <th className="py-2.5 pr-3">Cliente Comprador</th>
                  <th className="py-2.5 pr-3 text-right">Valor NF / Vinculado</th>
                  <th className="py-2.5 pr-3">Status</th>
                  <th className="py-2.5 text-right">Ações</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {list.items.map((doc) => {
                  const stFiscal = STATUS_FISCAL_BADGE[doc.status_fiscal] ?? {
                    label: doc.status_fiscal,
                    variant: 'neutral' as const,
                  };
                  const stVal = STATUS_VALIDACAO_BADGE[doc.status_validacao_operacional] ?? {
                    label: doc.status_validacao_operacional,
                    variant: 'info' as const,
                  };
                  const stVinc = STATUS_VINCULACAO_BADGE[doc.status_vinculacao] ?? {
                    label: doc.status_vinculacao,
                    variant: 'neutral' as const,
                  };
                  const selecionado = docSelecionado?.id === doc.id;
                  return (
                    <tr
                      key={doc.id}
                      className={selecionado ? 'bg-primary/5' : 'hover:bg-muted/30'}
                    >
                      <td className="py-3 pr-3 align-top">
                        <div className="font-medium text-foreground">
                          NF {doc.numero}/{doc.serie}
                        </div>
                        <div className="text-xs text-muted-foreground font-mono">
                          {doc.chave_acesso.slice(0, 16)}…
                        </div>
                        <div className="text-[11px] text-muted-foreground">
                          {doc.tipo_documento.replace(/_/g, ' ')}
                        </div>
                      </td>
                      <td className="py-3 pr-3 align-top">
                        <div className="font-medium text-foreground">
                          {doc.representada_nome || doc.razao_emitente || '—'}
                        </div>
                        <div className="text-xs text-muted-foreground">{doc.cnpj_emitente}</div>
                      </td>
                      <td className="py-3 pr-3 align-top">
                        <div className="text-foreground">
                          {doc.cliente_nome || doc.razao_destinatario || '—'}
                        </div>
                        <div className="text-xs text-muted-foreground">{doc.cnpj_destinatario}</div>
                      </td>
                      <td className="py-3 pr-3 text-right align-top">
                        <div className="font-medium text-foreground">{formatCurrency(doc.v_nf)}</div>
                        <div className="text-xs text-muted-foreground">
                          Vinc.: {formatCurrency(doc.valor_vinculado_total)}
                        </div>
                      </td>
                      <td className="py-3 pr-3 align-top">
                        <div className="flex flex-wrap gap-1">
                          <Badge variant={stFiscal.variant}>{stFiscal.label}</Badge>
                          <Badge variant={stVal.variant}>{stVal.label}</Badge>
                          <Badge variant={stVinc.variant}>{stVinc.label}</Badge>
                        </div>
                      </td>
                      <td className="py-3 text-right align-top">
                        <div className="flex justify-end gap-1.5">
                          <NexusButton
                            size="sm"
                            variant="outline"
                            onClick={() => carregarDetalhe(doc.id)}
                          >
                            <FileCode2 className="mr-1.5 h-3.5 w-3.5" />
                            Inspecionar
                          </NexusButton>
                          <NexusButton
                            size="sm"
                            variant="ghost"
                            title="Baixar XML original (auditado)"
                            onClick={() => handleDownloadXml(doc)}
                          >
                            <Download className="h-3.5 w-3.5" />
                          </NexusButton>
                        </div>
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

      {/* Painel de Inspeção, Exceção, Vínculos N:M e Auditoria */}
      {docSelecionado && (
        <NexusCard
          title={`NF-e ${docSelecionado.numero}/${docSelecionado.serie} — ${docSelecionado.representada_nome || docSelecionado.razao_emitente}`}
          subtitle={`Chave: ${docSelecionado.chave_acesso} · SHA-256: ${docSelecionado.sha256.slice(0, 20)}…`}
          actions={
            <div className="flex flex-wrap gap-2">
              <NexusButton
                size="sm"
                variant="outline"
                onClick={() => handleVerificarIntegridade(docSelecionado)}
              >
                <ShieldCheck className="mr-1.5 h-4 w-4" />
                Verificar SHA-256
              </NexusButton>
              <NexusButton
                size="sm"
                variant="outline"
                onClick={() => handleDownloadXml(docSelecionado)}
              >
                <Download className="mr-1.5 h-4 w-4" />
                Baixar XML Original
              </NexusButton>
            </div>
          }
        >
          {loadingDetalhe ? (
            <div className="flex items-center gap-2 py-6 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              Carregando detalhes do documento…
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap gap-2 border-b border-border pb-3">
                {(
                  [
                    ['resumo', 'Resumo & Validação Contextual'],
                    ['itens', `Itens (${docSelecionado.itens?.length ?? 0})`],
                    ['vinculos', `Vínculos N:M & Histórico (${docSelecionado.vinculos_ativos?.length ?? 0})`],
                    ['auditoria', 'Auditoria'],
                  ] as const
                ).map(([key, label]) => (
                  <NexusButton
                    key={key}
                    size="sm"
                    variant={abaDetalhe === key ? 'default' : 'outline'}
                    onClick={() => setAbaDetalhe(key)}
                  >
                    {label}
                  </NexusButton>
                ))}
              </div>

              {abaDetalhe === 'resumo' && (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 gap-3 md:grid-cols-4 text-sm">
                    <div className="rounded-md border border-border p-3">
                      <div className="text-xs text-muted-foreground">Valor Produtos</div>
                      <div className="font-semibold">{formatCurrency(docSelecionado.v_prod)}</div>
                    </div>
                    <div className="rounded-md border border-border p-3">
                      <div className="text-xs text-muted-foreground">Valor Total NF-e</div>
                      <div className="font-semibold">{formatCurrency(docSelecionado.v_nf)}</div>
                    </div>
                    <div className="rounded-md border border-border p-3">
                      <div className="text-xs text-muted-foreground">IPI / ICMS-ST</div>
                      <div className="font-semibold">
                        {formatCurrency(docSelecionado.v_ipi)} / {formatCurrency(docSelecionado.v_icms_st)}
                      </div>
                    </div>
                    <div className="rounded-md border border-border p-3">
                      <div className="text-xs text-muted-foreground">Eventos (Fisc / Com / Fin)</div>
                      <div className="font-semibold">
                        {docSelecionado.qtd_eventos_fiscais ?? 0} /{' '}
                        {docSelecionado.qtd_eventos_comerciais ?? 0} /{' '}
                        {docSelecionado.qtd_eventos_financeiros ?? 0}
                      </div>
                    </div>
                  </div>

                  {(docSelecionado.validacoes_json?.divergencias?.length ?? 0) > 0 && (
                    <div className="rounded-lg border border-warning/40 bg-warning-soft p-4 space-y-2 text-sm">
                      <div className="flex items-center gap-2 font-semibold text-warning-soft-foreground">
                        <AlertTriangle className="h-4 w-4" />
                        Divergências Contextuais Identificadas
                      </div>
                      <ul className="list-disc pl-5 space-y-1 text-warning-soft-foreground">
                        {docSelecionado.validacoes_json?.divergencias?.map((d, i) => (
                          <li key={`${d.codigo}-${i}`}>
                            <span className="font-medium">{d.codigo}:</span> {d.mensagem}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {docSelecionado.status_validacao_operacional === 'PENDENTE_AUTORIZACAO_EXCECAO' && (
                    <div className="rounded-lg border border-border bg-muted/20 p-4 space-y-3">
                      <div className="font-semibold text-sm text-foreground">
                        Autorizar Exceção de XML (Ação Auditada)
                      </div>
                      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                        <div className="space-y-1">
                          <Label htmlFor="exc-cat">Categoria da Exceção</Label>
                          <Input
                            id="exc-cat"
                            value={excecaoCategoria}
                            onChange={(e) => setExcecaoCategoria(e.target.value)}
                          />
                        </div>
                        <div className="space-y-1">
                          <Label>Associar Representada (opcional)</Label>
                          <RepresentadaSearchSelect
                            valueId={excecaoRepresentada?.id ?? null}
                            selectedRepresentada={excecaoRepresentada}
                            onSelect={setExcecaoRepresentada}
                            onClear={() => setExcecaoRepresentada(null)}
                          />
                        </div>
                      </div>
                      <div className="space-y-1">
                        <Label htmlFor="exc-just">Justificativa obrigatória</Label>
                        <Textarea
                          id="exc-just"
                          rows={2}
                          placeholder="Descreva o motivo operacional da exceção (ex.: faturamento por unidade fabril parceira ou entrega em obra)…"
                          value={excecaoJustificativa}
                          onChange={(e) => setExcecaoJustificativa(e.target.value)}
                        />
                      </div>
                      <NexusButton onClick={handleAutorizarExcecao} disabled={salvandoExcecao}>
                        {salvandoExcecao ? (
                          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                        ) : (
                          <CheckCircle2 className="mr-2 h-4 w-4" />
                        )}
                        Autorizar Exceção e Liberar Vínculo
                      </NexusButton>
                    </div>
                  )}
                </div>
              )}

              {abaDetalhe === 'itens' && (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border text-left text-xs uppercase text-muted-foreground">
                        <th className="py-2 pr-2">#</th>
                        <th className="py-2 pr-2">Produto</th>
                        <th className="py-2 pr-2">NCM / CFOP</th>
                        <th className="py-2 pr-2 text-right">Qtd</th>
                        <th className="py-2 pr-2 text-right">Vlr. Prod</th>
                        <th className="py-2 text-right">IPI / ICMS</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {(docSelecionado.itens ?? []).map((it) => (
                        <tr key={it.id}>
                          <td className="py-2 pr-2">{it.n_item}</td>
                          <td className="py-2 pr-2">
                            <div className="font-medium">{it.x_prod}</div>
                            <div className="text-xs text-muted-foreground">{it.c_prod}</div>
                          </td>
                          <td className="py-2 pr-2 text-xs">
                            {it.ncm || '—'} / {it.cfop || '—'}
                          </td>
                          <td className="py-2 pr-2 text-right">
                            {it.q_com} {it.u_com}
                          </td>
                          <td className="py-2 pr-2 text-right">{formatCurrency(it.v_prod)}</td>
                          <td className="py-2 text-right text-xs">
                            {formatCurrency(it.v_ipi)} / {formatCurrency(it.v_icms)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {abaDetalhe === 'vinculos' && (
                <div className="space-y-4">
                  <div className="rounded-lg border border-border p-4 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 font-semibold text-sm">
                        <Link2 className="h-4 w-4 text-primary" />
                        Vínculos Parciais/Totais N:M com Pedidos de Representação
                      </div>
                      <NexusButton
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          setLinhasVinculo((prev) => [
                            ...prev,
                            {
                              pedido: '',
                              quantidade_vinculada: '0',
                              valor_vinculado: '',
                              observacoes: '',
                            },
                          ])
                        }
                      >
                        <Plus className="mr-1 h-3.5 w-3.5" />
                        Adicionar pedido
                      </NexusButton>
                    </div>

                    {!docSelecionado.apto_para_vinculacao && (
                      <p className="text-xs text-warning-soft-foreground">
                        Este documento está pendente de autorização de exceção. Autorize a exceção
                        na aba Resumo antes de vincular pedidos.
                      </p>
                    )}

                    <div className="space-y-2">
                      {linhasVinculo.map((linha, idx) => (
                        <div
                          key={idx}
                          className="grid grid-cols-1 gap-2 rounded-md border border-border/80 bg-muted/10 p-3 md:grid-cols-12"
                        >
                          <div className="md:col-span-5">
                            <Label className="text-xs">Pedido de Representação</Label>
                            <select
                              aria-label={`Pedido linha ${idx + 1}`}
                              className="mt-1 h-9 w-full rounded-md border border-input bg-background px-2 text-sm"
                              value={linha.pedido}
                              onChange={(e) => {
                                const val = e.target.value;
                                setLinhasVinculo((prev) =>
                                  prev.map((l, i) => (i === idx ? { ...l, pedido: val } : l)),
                                );
                              }}
                            >
                              <option value="">Selecione um pedido…</option>
                              {pedidosDisponiveis.map((p) => (
                                <option key={p.id} value={p.id}>
                                  {p.numero} — {p.cliente_nome} ({formatCurrency(p.valor_total_estimado)})
                                </option>
                              ))}
                            </select>
                          </div>
                          <div className="md:col-span-2">
                            <Label className="text-xs">Qtd.</Label>
                            <Input
                              className="mt-1 h-9"
                              value={linha.quantidade_vinculada}
                              onChange={(e) => {
                                const val = e.target.value;
                                setLinhasVinculo((prev) =>
                                  prev.map((l, i) =>
                                    i === idx ? { ...l, quantidade_vinculada: val } : l,
                                  ),
                                );
                              }}
                            />
                          </div>
                          <div className="md:col-span-3">
                            <Label className="text-xs">Valor vinculado (R$)</Label>
                            <Input
                              className="mt-1 h-9"
                              value={linha.valor_vinculado}
                              onChange={(e) => {
                                const val = e.target.value;
                                setLinhasVinculo((prev) =>
                                  prev.map((l, i) =>
                                    i === idx ? { ...l, valor_vinculado: val } : l,
                                  ),
                                );
                              }}
                            />
                          </div>
                          <div className="flex items-end justify-end md:col-span-2">
                            <NexusButton
                              size="sm"
                              variant="ghost"
                              onClick={() =>
                                setLinhasVinculo((prev) => prev.filter((_, i) => i !== idx))
                              }
                            >
                              <Trash2 className="h-4 w-4 text-destructive" />
                            </NexusButton>
                          </div>
                        </div>
                      ))}
                    </div>

                    <div className="space-y-1">
                      <Label htmlFor="motivo-vinculo">
                        Motivo (obrigatório ao corrigir/substituir vínculos existentes)
                      </Label>
                      <Input
                        id="motivo-vinculo"
                        placeholder="Ex.: Faturamento parcial de 40% do pedido ou correção de rateio…"
                        value={motivoVinculo}
                        onChange={(e) => setMotivoVinculo(e.target.value)}
                      />
                    </div>

                    <div className="flex flex-wrap gap-2">
                      {(docSelecionado.vinculos_ativos?.length ?? 0) === 0 ? (
                        <NexusButton
                          disabled={!docSelecionado.apto_para_vinculacao || salvandoVinculo}
                          onClick={() => handleSalvarVinculos(false)}
                        >
                          Salvar Vínculos
                        </NexusButton>
                      ) : (
                        <NexusButton
                          variant="warning"
                          disabled={!docSelecionado.apto_para_vinculacao || salvandoVinculo}
                          onClick={() => handleSalvarVinculos(true)}
                        >
                          Corrigir / Substituir Vínculos (Auditado)
                        </NexusButton>
                      )}
                    </div>
                  </div>

                  {/* Histórico Append-Only de Vínculos */}
                  <div className="rounded-lg border border-border p-4 space-y-2">
                    <div className="flex items-center gap-2 font-semibold text-sm">
                      <History className="h-4 w-4 text-muted-foreground" />
                      Histórico Imutável de Vínculos ({historicoVinculos.length})
                    </div>
                    {historicoVinculos.length === 0 ? (
                      <p className="text-xs text-muted-foreground">
                        Nenhuma movimentação de vínculo registrada ainda.
                      </p>
                    ) : (
                      <ul className="space-y-2 text-xs">
                        {historicoVinculos.map((h) => (
                          <li
                            key={h.id}
                            className="rounded-md border border-border/70 bg-muted/20 p-2.5"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <Badge variant="info">{h.acao}</Badge>
                              <span className="text-muted-foreground">
                                {new Date(h.criado_em).toLocaleString('pt-BR')} ·{' '}
                                {h.usuario_nome || 'Sistema'}
                              </span>
                            </div>
                            {h.motivo && <p className="mt-1 text-foreground">{h.motivo}</p>}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              )}

              {abaDetalhe === 'auditoria' && (
                <RepresentacaoAuditoriaRail
                  modelName="documentofiscalterceiro"
                  objectId={docSelecionado.id}
                  reloadKey={auditReloadKey}
                />
              )}
            </div>
          )}
        </NexusCard>
      )}
    </div>
  );
}
