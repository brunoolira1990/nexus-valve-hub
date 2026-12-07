import { useEffect, useState } from 'react';
import {
  Banknote,
  Briefcase,
  Check,
  FileWarning,
  Loader2,
  RotateCcw,
  Upload,
  X,
} from 'lucide-react';
import { toast } from 'sonner';
import { Badge, NexusButton, NexusCard } from '@/components/nexus';
import { PageHeader } from '@/components/PageHeader';
import { PaginationControls } from '@/components/list/PaginationControls';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { apiErrorMessage } from '@/services/api/config';
import {
  documentosTerceirosService,
  eventosComerciaisRepresentacaoService,
  eventosFinanceirosRepresentacaoService,
  eventosFiscaisRepresentacaoService,
} from '@/services/api/representacao';
import type {
  DocumentoFiscalTerceiro,
  EventoComercialRepresentacao,
  EventoFinanceiroOperacaoRepresentacao,
  EventoFiscalDocumentoTerceiro,
  TipoEventoComercialRepresentacao,
} from '@/types/representacao';

type DominioEventoTab = 'fiscais' | 'comerciais' | 'financeiros';

function formatCurrency(value?: string | number | null): string {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) return 'R$ 0,00';
  return num.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

export default function EventosRepresentacaoPage() {
  const [aba, setAba] = useState<DominioEventoTab>('fiscais');
  const [documentos, setDocumentos] = useState<DocumentoFiscalTerceiro[]>([]);

  // Domínio 1 — Fiscal
  const [arquivoEvento, setArquivoEvento] = useState<File | null>(null);
  const [importandoEvento, setImportandoEvento] = useState(false);

  // Domínio 2 — Comercial
  const [comTipo, setComTipo] = useState<TipoEventoComercialRepresentacao>('GLOSA_COMERCIAL');
  const [comDocumentoId, setComDocumentoId] = useState('');
  const [comCategoria, setComCategoria] = useState('');
  const [comJustificativa, setComJustificativa] = useState('');
  const [comValorBase, setComValorBase] = useState('0');
  const [comValorComissao, setComValorComissao] = useState('0');
  const [salvandoComercial, setSalvandoComercial] = useState(false);

  // Domínio 3 — Financeiro
  const [finDocumentoId, setFinDocumentoId] = useState('');
  const [finParcela, setFinParcela] = useState('001');
  const [finData, setFinData] = useState(() => new Date().toISOString().slice(0, 10));
  const [finValor, setFinValor] = useState('');
  const [finComprovante, setFinComprovante] = useState('');
  const [finObs, setFinObs] = useState('');
  const [salvandoFinanceiro, setSalvandoFinanceiro] = useState(false);

  const listFiscais = usePaginatedList<EventoFiscalDocumentoTerceiro>({
    fetchPage: eventosFiscaisRepresentacaoService.listPaginated,
    initialPageSize: 15,
  });

  const listComerciais = usePaginatedList<EventoComercialRepresentacao>({
    fetchPage: eventosComerciaisRepresentacaoService.listPaginated,
    initialPageSize: 15,
  });

  const listFinanceiros = usePaginatedList<EventoFinanceiroOperacaoRepresentacao>({
    fetchPage: eventosFinanceirosRepresentacaoService.listPaginated,
    initialPageSize: 15,
  });

  useEffect(() => {
    documentosTerceirosService
      .getAll({ limit: 100 })
      .then(setDocumentos)
      .catch(() => {
        // Silencioso
      });
  }, []);

  const handleImportarEventoSefaz = async () => {
    if (!arquivoEvento) {
      toast.error('Selecione o XML de evento SEFAZ (procEventoNFe) para importar.');
      return;
    }
    setImportandoEvento(true);
    try {
      const res = await eventosFiscaisRepresentacaoService.importarXmlEvento(arquivoEvento);
      toast.success(
        res.criado
          ? `Evento fiscal ${res.evento.tipo_evento_fiscal} registrado.`
          : 'Evento fiscal já constava na base (idempotente).',
      );
      setArquivoEvento(null);
      listFiscais.reload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setImportandoEvento(false);
    }
  };

  const handleCriarEventoComercial = async () => {
    if (!comJustificativa.trim()) {
      toast.error('A justificativa é obrigatória para eventos comerciais.');
      return;
    }
    setSalvandoComercial(true);
    try {
      await eventosComerciaisRepresentacaoService.create({
        documento: comDocumentoId ? Number(comDocumentoId) : null,
        tipo_evento_comercial: comTipo,
        categoria_motivo: comCategoria,
        justificativa: comJustificativa.trim(),
        valor_base_impacto: comValorBase || '0',
        valor_comissao_impacto: comValorComissao || '0',
      });
      toast.success('Evento comercial registrado com trilha auditada.');
      setComJustificativa('');
      setComCategoria('');
      setComValorBase('0');
      setComValorComissao('0');
      listComerciais.reload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSalvandoComercial(false);
    }
  };

  const handleDecisaoComercial = async (
    evento: EventoComercialRepresentacao,
    acao: 'aprovar' | 'rejeitar' | 'estornar',
  ) => {
    try {
      if (acao === 'aprovar') {
        await eventosComerciaisRepresentacaoService.aprovar(evento.id, 'Aprovado via painel');
        toast.success('Evento comercial aprovado.');
      } else if (acao === 'rejeitar') {
        await eventosComerciaisRepresentacaoService.rejeitar(evento.id, 'Rejeitado na conferência');
        toast.success('Evento comercial rejeitado.');
      } else {
        await eventosComerciaisRepresentacaoService.estornar(evento.id, 'Estornado na conferência');
        toast.success('Evento comercial estornado.');
      }
      listComerciais.reload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  const handleRegistrarLiquidacao = async () => {
    if (!finDocumentoId || !finValor || Number(finValor) <= 0) {
      toast.error('Selecione o documento fiscal e informe um valor liquidado maior que zero.');
      return;
    }
    setSalvandoFinanceiro(true);
    try {
      const res = await eventosFinanceirosRepresentacaoService.registrarLiquidacao({
        documento: Number(finDocumentoId),
        numero_parcela_duplicata: finParcela || '001',
        data_evento_financeiro: finData,
        valor_liquidado: finValor,
        referencia_comprovante: finComprovante,
        observacoes: finObs,
      });
      toast.success(
        res.criado
          ? `Liquidação registrada (${res.evento.tipo_evento_financeiro}).`
          : 'Liquidação já registrada anteriormente (idempotente).',
      );
      setFinValor('');
      setFinComprovante('');
      setFinObs('');
      listFinanceiros.reload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSalvandoFinanceiro(false);
    }
  };

  const handleRegistrarInadimplencia = async () => {
    if (!finDocumentoId) {
      toast.error('Selecione o documento fiscal de terceiro.');
      return;
    }
    setSalvandoFinanceiro(true);
    try {
      await eventosFinanceirosRepresentacaoService.registrarInadimplencia({
        documento: Number(finDocumentoId),
        numero_parcela_duplicata: finParcela || '001',
        data_evento_financeiro: finData,
        observacoes: finObs || 'Inadimplência registrada operacionalmente',
      });
      toast.success('Inadimplência registrada para a parcela.');
      setFinObs('');
      listFinanceiros.reload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSalvandoFinanceiro(false);
    }
  };

  const handleEstornarFinanceiro = async (ev: EventoFinanceiroOperacaoRepresentacao) => {
    try {
      await eventosFinanceirosRepresentacaoService.estornar(
        ev.id,
        'Estorno operacional de liquidação',
      );
      toast.success('Evento financeiro estornado.');
      listFinanceiros.reload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Eventos da Operação de Representação"
        description="Separação explícita entre os 3 domínios: Eventos Fiscais (SEFAZ/NF-e), Eventos Comerciais (glosas/ajustes/exceções) e Eventos Financeiros (liquidação/inadimplência de parcelas)."
      />

      <div className="flex flex-wrap gap-2 border-b border-border pb-3">
        <NexusButton
          variant={aba === 'fiscais' ? 'default' : 'outline'}
          onClick={() => setAba('fiscais')}
        >
          <FileWarning className="mr-2 h-4 w-4" />
          Eventos Fiscais (SEFAZ)
        </NexusButton>
        <NexusButton
          variant={aba === 'comerciais' ? 'default' : 'outline'}
          onClick={() => setAba('comerciais')}
        >
          <Briefcase className="mr-2 h-4 w-4" />
          Eventos Comerciais
        </NexusButton>
        <NexusButton
          variant={aba === 'financeiros' ? 'default' : 'outline'}
          onClick={() => setAba('financeiros')}
        >
          <Banknote className="mr-2 h-4 w-4" />
          Eventos Financeiros (Parcelas)
        </NexusButton>
      </div>

      {/* DOMÍNIO 1 — EVENTOS FISCAIS */}
      {aba === 'fiscais' && (
        <div className="space-y-4">
          <NexusCard
            title="Importar XML de Evento Oficial SEFAZ"
            subtitle="Cancelamento (110111), Carta de Correção (110110) e eventos vinculados a NF-e de terceiros."
          >
            <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
              <div className="flex-1 space-y-1">
                <Label htmlFor="xml-evento-sefaz">Arquivo XML (procEventoNFe)</Label>
                <Input
                  id="xml-evento-sefaz"
                  type="file"
                  accept=".xml,text/xml,application/xml"
                  onChange={(e) => setArquivoEvento(e.target.files?.[0] ?? null)}
                />
              </div>
              <NexusButton onClick={handleImportarEventoSefaz} disabled={importandoEvento}>
                {importandoEvento ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <Upload className="mr-2 h-4 w-4" />
                )}
                Processar Evento SEFAZ
              </NexusButton>
            </div>
          </NexusCard>

          <NexusCard title="Histórico de Eventos Fiscais" subtitle="Somente fatos fiscais oficiais (SEFAZ / NF-e correlata).">
            {listFiscais.loading ? (
              <div className="py-6 text-sm text-muted-foreground">Carregando eventos fiscais…</div>
            ) : listFiscais.items.length === 0 ? (
              <div className="py-6 text-sm text-muted-foreground">
                Nenhum evento fiscal registrado ainda.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left text-xs uppercase text-muted-foreground">
                      <th className="py-2 pr-3">NF-e</th>
                      <th className="py-2 pr-3">Tipo Fiscal</th>
                      <th className="py-2 pr-3">Protocolo / Correlata</th>
                      <th className="py-2 pr-3 text-right">Impacto</th>
                      <th className="py-2">Descrição / Justificativa SEFAZ</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {listFiscais.items.map((ev) => (
                      <tr key={ev.id}>
                        <td className="py-2.5 pr-3 font-medium">NF {ev.documento_numero}</td>
                        <td className="py-2.5 pr-3">
                          <Badge
                            variant={
                              ev.tipo_evento_fiscal === 'CANCELAMENTO_SEFAZ_110111'
                                ? 'danger'
                                : ev.tipo_evento_fiscal === 'NFE_DEVOLUCAO_VINCULADA'
                                  ? 'warning'
                                  : 'info'
                            }
                          >
                            {ev.tipo_evento_fiscal.replace(/_/g, ' ')}
                          </Badge>
                        </td>
                        <td className="py-2.5 pr-3 text-xs font-mono">
                          {ev.protocolo_evento ||
                            (ev.documento_correlato_numero
                              ? `NF ${ev.documento_correlato_numero}`
                              : '—')}
                        </td>
                        <td className="py-2.5 pr-3 text-right">
                          {formatCurrency(ev.valor_impacto_fiscal)}
                        </td>
                        <td className="py-2.5 text-xs text-muted-foreground">
                          {ev.justificativa_sefaz || ev.descricao_oficial || '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <div className="mt-4">
              <PaginationControls
                page={listFiscais.page}
                pageSize={listFiscais.pageSize}
                count={listFiscais.count}
                totalPages={listFiscais.totalPages}
                onPageChange={listFiscais.setPage}
                onPageSizeChange={listFiscais.setPageSize}
              />
            </div>
          </NexusCard>
        </div>
      )}

      {/* DOMÍNIO 2 — EVENTOS COMERCIAIS */}
      {aba === 'comerciais' && (
        <div className="space-y-4">
          <NexusCard
            title="Registrar Evento Comercial"
            subtitle="Glosas, ajustes de comissão, divergências operacionais e contestações com justificativa obrigatória."
          >
            <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
              <div className="space-y-1">
                <Label htmlFor="com-tipo">Tipo de Evento Comercial</Label>
                <select
                  id="com-tipo"
                  className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                  value={comTipo}
                  onChange={(e) => setComTipo(e.target.value as TipoEventoComercialRepresentacao)}
                >
                  <option value="GLOSA_COMERCIAL">Glosa comercial</option>
                  <option value="AJUSTE_COMISSAO_CREDITO">Ajuste de comissão (crédito)</option>
                  <option value="AJUSTE_COMISSAO_DEBITO">Ajuste de comissão (débito)</option>
                  <option value="DIVERGENCIA_OPERACIONAL">Divergência operacional</option>
                  <option value="CONTESTACAO_REPRESENTADA">Contestação junto à representada</option>
                  <option value="RESOLUCAO_DIVERGENCIA">Resolução de divergência</option>
                </select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="com-doc">Documento Fiscal (opcional)</Label>
                <select
                  id="com-doc"
                  className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                  value={comDocumentoId}
                  onChange={(e) => setComDocumentoId(e.target.value)}
                >
                  <option value="">Nenhum / Geral</option>
                  {documentos.map((d) => (
                    <option key={d.id} value={d.id}>
                      NF {d.numero}/{d.serie} — {d.representada_nome || d.razao_emitente}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="com-base">Impacto Base (R$)</Label>
                <Input
                  id="com-base"
                  value={comValorBase}
                  onChange={(e) => setComValorBase(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="com-val">Impacto Comissão (R$)</Label>
                <Input
                  id="com-val"
                  value={comValorComissao}
                  onChange={(e) => setComValorComissao(e.target.value)}
                />
              </div>
            </div>
            <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-3">
              <div className="space-y-1">
                <Label htmlFor="com-cat">Categoria / Motivo</Label>
                <Input
                  id="com-cat"
                  placeholder="Ex.: DESCONTO_COMERCIAL"
                  value={comCategoria}
                  onChange={(e) => setComCategoria(e.target.value)}
                />
              </div>
              <div className="md:col-span-2 space-y-1">
                <Label htmlFor="com-just">Justificativa obrigatória</Label>
                <Textarea
                  id="com-just"
                  rows={2}
                  value={comJustificativa}
                  onChange={(e) => setComJustificativa(e.target.value)}
                />
              </div>
            </div>
            <div className="mt-3">
              <NexusButton onClick={handleCriarEventoComercial} disabled={salvandoComercial}>
                Registrar Evento Comercial
              </NexusButton>
            </div>
          </NexusCard>

          <NexusCard title="Histórico de Eventos Comerciais">
            {listComerciais.loading ? (
              <div className="py-6 text-sm text-muted-foreground">Carregando eventos comerciais…</div>
            ) : listComerciais.items.length === 0 ? (
              <div className="py-6 text-sm text-muted-foreground">
                Nenhum evento comercial registrado ainda.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left text-xs uppercase text-muted-foreground">
                      <th className="py-2 pr-3">Tipo</th>
                      <th className="py-2 pr-3">Ref.</th>
                      <th className="py-2 pr-3">Justificativa</th>
                      <th className="py-2 pr-3 text-right">Impacto Comissão</th>
                      <th className="py-2 pr-3">Status</th>
                      <th className="py-2 text-right">Ações</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {listComerciais.items.map((ev) => (
                      <tr key={ev.id}>
                        <td className="py-2.5 pr-3 font-medium">
                          {ev.tipo_evento_comercial.replace(/_/g, ' ')}
                        </td>
                        <td className="py-2.5 pr-3 text-xs text-muted-foreground">
                          {ev.documento_numero ? `NF ${ev.documento_numero}` : ev.pedido_numero || '—'}
                        </td>
                        <td className="py-2.5 pr-3 text-xs">{ev.justificativa}</td>
                        <td className="py-2.5 pr-3 text-right">
                          {formatCurrency(ev.valor_comissao_impacto)}
                        </td>
                        <td className="py-2.5 pr-3">
                          <Badge
                            variant={
                              ev.status === 'APROVADO'
                                ? 'success'
                                : ev.status === 'PENDENTE_APROVACAO'
                                  ? 'warning'
                                  : ev.status === 'REJEITADO' || ev.status === 'ESTORNADO'
                                    ? 'danger'
                                    : 'neutral'
                            }
                          >
                            {ev.status}
                          </Badge>
                        </td>
                        <td className="py-2.5 text-right">
                          {ev.status === 'PENDENTE_APROVACAO' && (
                            <div className="flex justify-end gap-1">
                              <NexusButton
                                size="sm"
                                variant="success"
                                title="Aprovar"
                                onClick={() => handleDecisaoComercial(ev, 'aprovar')}
                              >
                                <Check className="h-3.5 w-3.5" />
                              </NexusButton>
                              <NexusButton
                                size="sm"
                                variant="destructive"
                                title="Rejeitar"
                                onClick={() => handleDecisaoComercial(ev, 'rejeitar')}
                              >
                                <X className="h-3.5 w-3.5" />
                              </NexusButton>
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <div className="mt-4">
              <PaginationControls
                page={listComerciais.page}
                pageSize={listComerciais.pageSize}
                count={listComerciais.count}
                totalPages={listComerciais.totalPages}
                onPageChange={listComerciais.setPage}
                onPageSizeChange={listComerciais.setPageSize}
              />
            </div>
          </NexusCard>
        </div>
      )}

      {/* DOMÍNIO 3 — EVENTOS FINANCEIROS */}
      {aba === 'financeiros' && (
        <div className="space-y-4">
          <NexusCard
            title="Registrar Evento Financeiro da Operação (Parcelas / Duplicatas)"
            subtitle="Liquidações parciais ou totais e inadimplência das parcelas do cliente comprador — insumo para regras de comissão na liquidação."
          >
            <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
              <div className="md:col-span-2 space-y-1">
                <Label htmlFor="fin-doc">Documento Fiscal de Terceiro</Label>
                <select
                  id="fin-doc"
                  className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                  value={finDocumentoId}
                  onChange={(e) => setFinDocumentoId(e.target.value)}
                >
                  <option value="">Selecione a NF-e…</option>
                  {documentos.map((d) => (
                    <option key={d.id} value={d.id}>
                      NF {d.numero}/{d.serie} — {formatCurrency(d.v_nf)}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="fin-parc">Parcela / Duplicata</Label>
                <Input
                  id="fin-parc"
                  value={finParcela}
                  onChange={(e) => setFinParcela(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="fin-data">Data do Evento</Label>
                <Input
                  id="fin-data"
                  type="date"
                  value={finData}
                  onChange={(e) => setFinData(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="fin-valor">Valor Liquidado (R$)</Label>
                <Input
                  id="fin-valor"
                  placeholder="0.00"
                  value={finValor}
                  onChange={(e) => setFinValor(e.target.value)}
                />
              </div>
            </div>
            <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2">
              <Input
                placeholder="Referência / Comprovante bancário (opcional)"
                value={finComprovante}
                onChange={(e) => setFinComprovante(e.target.value)}
              />
              <Input
                placeholder="Observações (opcional)"
                value={finObs}
                onChange={(e) => setFinObs(e.target.value)}
              />
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              <NexusButton onClick={handleRegistrarLiquidacao} disabled={salvandoFinanceiro}>
                Registrar Liquidação
              </NexusButton>
              <NexusButton
                variant="warning"
                onClick={handleRegistrarInadimplencia}
                disabled={salvandoFinanceiro}
              >
                Registrar Inadimplência
              </NexusButton>
            </div>
          </NexusCard>

          <NexusCard title="Histórico de Eventos Financeiros das Parcelas">
            {listFinanceiros.loading ? (
              <div className="py-6 text-sm text-muted-foreground">
                Carregando eventos financeiros…
              </div>
            ) : listFinanceiros.items.length === 0 ? (
              <div className="py-6 text-sm text-muted-foreground">
                Nenhum evento financeiro registrado ainda.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left text-xs uppercase text-muted-foreground">
                      <th className="py-2 pr-3">NF-e / Parcela</th>
                      <th className="py-2 pr-3">Tipo Financeiro</th>
                      <th className="py-2 pr-3">Data</th>
                      <th className="py-2 pr-3 text-right">Liquidado / Orig.</th>
                      <th className="py-2 pr-3">Status</th>
                      <th className="py-2 text-right">Ações</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {listFinanceiros.items.map((ev) => (
                      <tr key={ev.id}>
                        <td className="py-2.5 pr-3 font-medium">
                          NF {ev.documento_numero} · Parc. {ev.numero_parcela_duplicata}
                        </td>
                        <td className="py-2.5 pr-3">
                          <Badge
                            variant={
                              ev.tipo_evento_financeiro.startsWith('LIQUIDACAO')
                                ? 'success'
                                : ev.tipo_evento_financeiro === 'INADIMPLENCIA_REGISTRADA'
                                  ? 'warning'
                                  : 'danger'
                            }
                          >
                            {ev.tipo_evento_financeiro.replace(/_/g, ' ')}
                          </Badge>
                        </td>
                        <td className="py-2.5 pr-3 text-xs">{ev.data_evento_financeiro}</td>
                        <td className="py-2.5 pr-3 text-right">
                          {formatCurrency(ev.valor_liquidado)} /{' '}
                          <span className="text-muted-foreground">
                            {formatCurrency(ev.valor_parcela_original)}
                          </span>
                        </td>
                        <td className="py-2.5 pr-3">
                          <Badge variant={ev.estornado ? 'danger' : 'neutral'}>
                            {ev.estornado ? 'Estornado' : 'Ativo'}
                          </Badge>
                        </td>
                        <td className="py-2.5 text-right">
                          {!ev.estornado && ev.tipo_evento_financeiro !== 'ESTORNO_LIQUIDACAO' && (
                            <NexusButton
                              size="sm"
                              variant="outline"
                              onClick={() => handleEstornarFinanceiro(ev)}
                            >
                              <RotateCcw className="mr-1 h-3.5 w-3.5" />
                              Estornar
                            </NexusButton>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <div className="mt-4">
              <PaginationControls
                page={listFinanceiros.page}
                pageSize={listFinanceiros.pageSize}
                count={listFinanceiros.count}
                totalPages={listFinanceiros.totalPages}
                onPageChange={listFinanceiros.setPage}
                onPageSizeChange={listFinanceiros.setPageSize}
              />
            </div>
          </NexusCard>
        </div>
      )}
    </div>
  );
}
