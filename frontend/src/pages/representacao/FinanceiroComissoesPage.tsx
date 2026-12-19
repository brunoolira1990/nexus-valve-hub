import { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import {
  ArrowRightLeft,
  Banknote,
  Ban,
  Building2,
  CheckCircle2,
  Plus,
  RotateCcw,
  Wallet,
} from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { PaginationControls } from '@/components/list/PaginationControls';
import { Badge } from '@/components/nexus';
import { RepresentacaoAuditoriaRail } from '@/components/representacao/RepresentacaoAuditoriaRail';
import { RepresentadaSearchSelect } from '@/components/representacao/RepresentacaoEntitySelects';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { apiErrorMessage } from '@/services/api/config';
import {
  contasReceberComissaoService,
  fechamentosComissaoService,
} from '@/services/api/representacao';
import type {
  ContaReceberComissao,
  EmpresaRepresentada,
  FechamentoComissao,
  OpcoesFinanceiroErpComissao,
  ResumoContasReceberComissao,
  StatusContaReceberComissao,
} from '@/types/representacao';

function formatMoney(v?: string | number | null): string {
  const n = Number(v ?? 0);
  if (Number.isNaN(n)) return 'R$ 0,00';
  return n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

function statusVariant(
  st: StatusContaReceberComissao,
): 'neutral' | 'info' | 'warning' | 'success' | 'danger' {
  switch (st) {
    case 'RECEBIDA':
      return 'success';
    case 'PARCIALMENTE_RECEBIDA':
      return 'info';
    case 'VENCIDA':
      return 'danger';
    case 'CANCELADA':
      return 'neutral';
    default:
      return 'warning';
  }
}

export default function FinanceiroComissoesPage() {
  const [filtroStatus, setFiltroStatus] = useState('');
  const [filtroSync, setFiltroSync] = useState('');
  const [filtroBusca, setFiltroBusca] = useState('');
  const [filtroRepId, setFiltroRepId] = useState<number | null>(null);
  const [filtroRepObj, setFiltroRepObj] = useState<EmpresaRepresentada | null>(null);

  const [resumo, setResumo] = useState<ResumoContasReceberComissao | null>(null);
  const [opcoesErp, setOpcoesErp] = useState<OpcoesFinanceiroErpComissao>({
    contas_financeiras: [],
    categorias: [],
    centros_custo: [],
    formas_pagamento: [],
  });
  const [fechamentosElegiveis, setFechamentosElegiveis] = useState<FechamentoComissao[]>([]);

  const [selecionada, setSelecionada] = useState<ContaReceberComissao | null>(null);
  const [auditReload, setAuditReload] = useState(0);

  // Seção dedicada: Gerar Conta a Receber
  const [gerarAberto, setGerarAberto] = useState(false);
  const [fechamentoSelId, setFechamentoSelId] = useState('');
  const [dataVencimentoManual, setDataVencimentoManual] = useState('');
  const [syncNaGeracao, setSyncNaGeracao] = useState(false);
  const [gerarContaFinId, setGerarContaFinId] = useState('');
  const [gerarCategoriaId, setGerarCategoriaId] = useState('');
  const [gerarCentroCustoId, setGerarCentroCustoId] = useState('');
  const [gerarObs, setGerarObs] = useState('');
  const [salvandoGerar, setSalvandoGerar] = useState(false);

  // Seção dedicada: Registrar Baixa
  const [baixaAberta, setBaixaAberta] = useState(false);
  const [baixaData, setBaixaData] = useState(() => new Date().toISOString().slice(0, 10));
  const [baixaValor, setBaixaValor] = useState('');
  const [baixaForma, setBaixaForma] = useState('TRANSFERENCIA_BANCARIA');
  const [baixaContaFinId, setBaixaContaFinId] = useState('');
  const [baixaReferencia, setBaixaReferencia] = useState('');
  const [baixaObs, setBaixaObs] = useState('');
  const [salvandoBaixa, setSalvandoBaixa] = useState(false);

  // Seção dedicada: Sincronizar ERP
  const [syncAberto, setSyncAberto] = useState(false);
  const [syncContaFinId, setSyncContaFinId] = useState('');
  const [syncCategoriaId, setSyncCategoriaId] = useState('');
  const [syncCentroCustoId, setSyncCentroCustoId] = useState('');
  const [salvandoSync, setSalvandoSync] = useState(false);

  // Seção dedicada: Estornar Baixa
  const [estornoBaixaId, setEstornoBaixaId] = useState<number | null>(null);
  const [estornoMotivo, setEstornoMotivo] = useState('');
  const [salvandoEstorno, setSalvandoEstorno] = useState(false);

  // Seção dedicada: Cancelar Conta
  const [cancelarAberto, setCancelarAberto] = useState(false);
  const [cancelarMotivo, setCancelarMotivo] = useState('');
  const [salvandoCancelar, setSalvandoCancelar] = useState(false);

  const fetchContas = useCallback(
    async ({ page, pageSize }: { page: number; pageSize: number }) =>
      contasReceberComissaoService.listPaginated({
        page,
        page_size: pageSize,
        status: filtroStatus || undefined,
        sincronizada_erp: filtroSync || undefined,
        representada: filtroRepId ?? undefined,
        search: filtroBusca.trim() || undefined,
      }),
    [filtroStatus, filtroSync, filtroRepId, filtroBusca],
  );

  const {
    items: contas,
    loading,
    page,
    pageSize,
    count,
    totalPages,
    setPage,
    setPageSize,
    reload,
  } = usePaginatedList<ContaReceberComissao>({ fetchPage: fetchContas });

  const carregarResumo = useCallback(async () => {
    try {
      const r = await contasReceberComissaoService.resumo({
        status: filtroStatus || undefined,
        sincronizada_erp: filtroSync || undefined,
        representada: filtroRepId ?? undefined,
        search: filtroBusca.trim() || undefined,
      });
      setResumo(r);
    } catch {
      /* resumo auxiliar */
    }
  }, [filtroStatus, filtroSync, filtroRepId, filtroBusca]);

  useEffect(() => {
    void carregarResumo();
  }, [carregarResumo]);

  useEffect(() => {
    (async () => {
      try {
        const [opc, fechs] = await Promise.all([
          contasReceberComissaoService.opcoesErp(),
          fechamentosComissaoService.listPaginated({ status: 'FECHADO', page: 1, page_size: 100 }),
        ]);
        setOpcoesErp(opc);
        setFechamentosElegiveis(fechs.results ?? []);
      } catch {
        /* silencioso se perfil sem acesso auxiliar */
      }
    })();
  }, []);

  const abrirDetalhe = async (id: number) => {
    try {
      const det = await contasReceberComissaoService.getById(id);
      setSelecionada(det);
      setAuditReload((v) => v + 1);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  const recarregarTudo = async (manterId?: number | null) => {
    await Promise.all([reload(), carregarResumo()]);
    if (manterId) {
      await abrirDetalhe(manterId);
    }
  };

  const handleGerar = async () => {
    if (!fechamentoSelId) {
      toast.error('Selecione um fechamento encerrado (FECHADO).');
      return;
    }
    setSalvandoGerar(true);
    try {
      const nova = await contasReceberComissaoService.gerar({
        fechamento: Number(fechamentoSelId),
        data_vencimento: dataVencimentoManual || null,
        sincronizar_financeiro_erp: syncNaGeracao,
        conta_financeira_prevista: gerarContaFinId ? Number(gerarContaFinId) : null,
        categoria: gerarCategoriaId ? Number(gerarCategoriaId) : null,
        centro_custo: gerarCentroCustoId ? Number(gerarCentroCustoId) : null,
        observacoes: gerarObs,
      });
      toast.success(`Conta a receber ${nova.numero} gerada com sucesso.`);
      setGerarAberto(false);
      setFechamentoSelId('');
      setDataVencimentoManual('');
      setSyncNaGeracao(false);
      setGerarObs('');
      setSelecionada(nova);
      await recarregarTudo(nova.id);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSalvandoGerar(false);
    }
  };

  const abrirSecaoBaixa = () => {
    if (!selecionada) return;
    setBaixaValor(selecionada.valor_aberto);
    setBaixaReferencia('');
    setBaixaObs('');
    setBaixaAberta(true);
  };

  const handleRegistrarBaixa = async () => {
    if (!selecionada) return;
    if (!baixaValor || Number(baixaValor) <= 0) {
      toast.error('Informe um valor recebido maior que zero.');
      return;
    }
    setSalvandoBaixa(true);
    try {
      const res = await contasReceberComissaoService.registrarBaixa(selecionada.id, {
        data_recebimento: baixaData,
        valor_recebido: baixaValor,
        forma_pagamento_codigo: baixaForma,
        conta_financeira: baixaContaFinId ? Number(baixaContaFinId) : null,
        referencia_bancaria: baixaReferencia,
        observacoes: baixaObs,
      });
      toast.success('Recebimento de comissão registrado com sucesso.');
      setBaixaAberta(false);
      setSelecionada(res.conta_receber);
      await recarregarTudo(selecionada.id);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSalvandoBaixa(false);
    }
  };

  const handleSincronizarErp = async () => {
    if (!selecionada) return;
    setSalvandoSync(true);
    try {
      const res = await contasReceberComissaoService.sincronizarErp(selecionada.id, {
        conta_financeira_prevista: syncContaFinId ? Number(syncContaFinId) : null,
        categoria: syncCategoriaId ? Number(syncCategoriaId) : null,
        centro_custo: syncCentroCustoId ? Number(syncCentroCustoId) : null,
      });
      toast.success(
        res.criado_agora
          ? `Título ${res.titulo_financeiro_erp_numero} criado no Financeiro do ERP (REP_COMISSAO).`
          : `Conta já sincronizada com o título ${res.titulo_financeiro_erp_numero}.`,
      );
      setSyncAberto(false);
      setSelecionada(res.conta_receber);
      await recarregarTudo(selecionada.id);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSalvandoSync(false);
    }
  };

  const handleEstornarBaixa = async () => {
    if (!selecionada || !estornoBaixaId) return;
    if (!estornoMotivo.trim()) {
      toast.error('Informe o motivo do estorno.');
      return;
    }
    setSalvandoEstorno(true);
    try {
      const atualizada = await contasReceberComissaoService.estornarBaixa(selecionada.id, {
        baixa_id: estornoBaixaId,
        motivo: estornoMotivo.trim(),
      });
      toast.success('Baixa estornada com sucesso.');
      setEstornoBaixaId(null);
      setEstornoMotivo('');
      setSelecionada(atualizada);
      await recarregarTudo(selecionada.id);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSalvandoEstorno(false);
    }
  };

  const handleCancelarConta = async () => {
    if (!selecionada) return;
    if (!cancelarMotivo.trim()) {
      toast.error('Informe o motivo do cancelamento.');
      return;
    }
    setSalvandoCancelar(true);
    try {
      const atualizada = await contasReceberComissaoService.cancelar(
        selecionada.id,
        cancelarMotivo.trim(),
      );
      toast.success('Conta a receber cancelada.');
      setCancelarAberto(false);
      setCancelarMotivo('');
      setSelecionada(atualizada);
      await recarregarTudo(selecionada.id);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSalvandoCancelar(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Recebimentos de Comissões"
        description="Sub-ledger de contas a receber de comissões, conciliação de baixas/estornos e ponte opcional controlada com o Financeiro do ERP (origem REP_COMISSAO)."
        actions={
          <Button onClick={() => setGerarAberto(true)}>
            <Plus className="mr-2 h-4 w-4" />
            Gerar Conta a Receber
          </Button>
        }
      />

      {/* KPIs do sub-ledger */}
      {resumo && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-6">
          <Card>
            <CardContent className="pt-4">
              <div className="text-xs text-muted-foreground">Bruto Ativo</div>
              <div className="text-base font-semibold">{formatMoney(resumo.total_bruto)}</div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-4">
              <div className="text-xs text-muted-foreground">Retenções</div>
              <div className="text-base font-semibold">{formatMoney(resumo.total_retencoes)}</div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-4">
              <div className="text-xs text-muted-foreground">Líquido a Receber</div>
              <div className="text-base font-semibold">{formatMoney(resumo.total_liquido)}</div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-4">
              <div className="text-xs text-muted-foreground">Recebido</div>
              <div className="text-base font-semibold text-success-soft-foreground">
                {formatMoney(resumo.total_recebido)}
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-4">
              <div className="text-xs text-muted-foreground">Em Aberto</div>
              <div className="text-base font-semibold text-warning-soft-foreground">
                {formatMoney(resumo.total_aberto)}
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-4">
              <div className="text-xs text-muted-foreground">Ponte ERP Ativa</div>
              <div className="text-base font-semibold">
                {resumo.quantidade_sincronizadas_erp} / {resumo.quantidade_ativas}
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Filtros */}
      <Card>
        <CardContent className="pt-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
            <div>
              <Label className="text-xs">Busca</Label>
              <Input
                placeholder="Número, fechamento, pagador, NFS-e..."
                value={filtroBusca}
                onChange={(e) => {
                  setFiltroBusca(e.target.value);
                  setPage(1);
                }}
              />
            </div>
            <div>
              <Label className="text-xs">Representada</Label>
              <RepresentadaSearchSelect
                valueId={filtroRepId}
                selectedRepresentada={filtroRepObj}
                onSelect={(r) => {
                  setFiltroRepId(r.id);
                  setFiltroRepObj(r);
                  setPage(1);
                }}
                onClear={() => {
                  setFiltroRepId(null);
                  setFiltroRepObj(null);
                  setPage(1);
                }}
              />
            </div>
            <div>
              <Label className="text-xs">Status</Label>
              <select
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                value={filtroStatus}
                onChange={(e) => {
                  setFiltroStatus(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">Todos os status</option>
                <option value="EM_ABERTO">Em aberto</option>
                <option value="VENCIDA">Vencida</option>
                <option value="PARCIALMENTE_RECEBIDA">Parcialmente recebida</option>
                <option value="RECEBIDA">Recebida</option>
                <option value="CANCELADA">Cancelada</option>
              </select>
            </div>
            <div>
              <Label className="text-xs">Ponte Financeiro ERP</Label>
              <select
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                value={filtroSync}
                onChange={(e) => {
                  setFiltroSync(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">Todas</option>
                <option value="true">Sincronizadas (REP_COMISSAO)</option>
                <option value="false">Apenas sub-ledger</option>
              </select>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Tabela principal + Painel de detalhes */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className={selecionada ? 'lg:col-span-7' : 'lg:col-span-12'}>
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-base">
                <Wallet className="h-4 w-4 text-muted-foreground" />
                Contas a Receber de Comissões
              </CardTitle>
              <CardDescription>
                Pagador sempre vinculado ao contrato (Empresa Representada ou tomador contratual
                customizado — nunca o cliente comprador da mercadoria).
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Número</TableHead>
                      <TableHead>Pagador Contratual</TableHead>
                      <TableHead>Fechamento / NFS-e</TableHead>
                      <TableHead>Vencimento</TableHead>
                      <TableHead className="text-right">Líquido</TableHead>
                      <TableHead className="text-right">Em Aberto</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>ERP</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {loading ? (
                      <TableRow>
                        <TableCell colSpan={8} className="text-center text-sm text-muted-foreground py-8">
                          Carregando contas a receber de comissões…
                        </TableCell>
                      </TableRow>
                    ) : contas.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={8} className="text-center text-sm text-muted-foreground py-8">
                          Nenhuma conta a receber de comissão encontrada.
                        </TableCell>
                      </TableRow>
                    ) : (
                      contas.map((c) => (
                        <TableRow
                          key={c.id}
                          className={`cursor-pointer ${selecionada?.id === c.id ? 'bg-muted/50' : ''}`}
                          onClick={() => void abrirDetalhe(c.id)}
                        >
                          <TableCell className="font-mono text-xs font-medium">{c.numero}</TableCell>
                          <TableCell>
                            <div className="font-medium text-sm">{c.pagador_razao_social}</div>
                            <div className="text-xs text-muted-foreground">{c.pagador_cnpj}</div>
                          </TableCell>
                          <TableCell className="text-xs">
                            <div>{c.fechamento_numero}</div>
                            {c.nfse_numero && (
                              <div className="text-muted-foreground">NFS-e {c.nfse_numero}</div>
                            )}
                          </TableCell>
                          <TableCell className="text-xs">{c.data_vencimento}</TableCell>
                          <TableCell className="text-right text-xs font-medium">
                            {formatMoney(c.valor_liquido)}
                          </TableCell>
                          <TableCell className="text-right text-xs font-medium">
                            {formatMoney(c.valor_aberto)}
                          </TableCell>
                          <TableCell>
                            <Badge variant={statusVariant(c.status)}>{c.status_label}</Badge>
                          </TableCell>
                          <TableCell>
                            {c.sincronizada_erp ? (
                              <Badge variant="info">{c.titulo_financeiro_erp_numero || 'ERP'}</Badge>
                            ) : (
                              <span className="text-xs text-muted-foreground">Sub-ledger</span>
                            )}
                          </TableCell>
                        </TableRow>
                      ))
                    )}
                  </TableBody>
                </Table>
              </div>
              <div className="mt-4">
                <PaginationControls
                  page={page}
                  pageSize={pageSize}
                  count={count}
                  totalPages={totalPages}
                  onPageChange={setPage}
                  onPageSizeChange={setPageSize}
                />
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Painel de detalhe e ações */}
        {selecionada && (
          <div className="lg:col-span-5 space-y-4">
            <Card>
              <CardHeader className="pb-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <CardTitle className="text-base">{selecionada.numero}</CardTitle>
                    <CardDescription>
                      Fechamento {selecionada.fechamento_numero}
                      {selecionada.nfse_numero ? ` • NFS-e ${selecionada.nfse_numero}` : ''}
                    </CardDescription>
                  </div>
                  <Badge variant={statusVariant(selecionada.status)}>
                    {selecionada.status_label}
                  </Badge>
                </div>
              </CardHeader>
              <CardContent className="space-y-4 text-sm">
                {/* Pagador contratual */}
                <div className="rounded-md border border-border bg-muted/20 p-3 space-y-1">
                  <div className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                    <Building2 className="h-3.5 w-3.5" />
                    Pagador Contratual da Comissão ({selecionada.pagador_modo})
                  </div>
                  <div className="font-medium">{selecionada.pagador_razao_social}</div>
                  <div className="text-xs text-muted-foreground">
                    CNPJ: {selecionada.pagador_cnpj}
                    {selecionada.pagador_cliente_erp_nome
                      ? ` • Cliente ERP: ${selecionada.pagador_cliente_erp_nome}`
                      : ''}
                  </div>
                </div>

                {/* Composição financeira */}
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div className="rounded border p-2">
                    <div className="text-muted-foreground">Valor Bruto</div>
                    <div className="font-semibold">{formatMoney(selecionada.valor_bruto)}</div>
                  </div>
                  <div className="rounded border p-2">
                    <div className="text-muted-foreground">Retenções</div>
                    <div className="font-semibold">{formatMoney(selecionada.valor_retencoes)}</div>
                  </div>
                  <div className="rounded border p-2">
                    <div className="text-muted-foreground">Líquido a Receber</div>
                    <div className="font-semibold">{formatMoney(selecionada.valor_liquido)}</div>
                  </div>
                  <div className="rounded border p-2">
                    <div className="text-muted-foreground">Recebido / Em Aberto</div>
                    <div className="font-semibold">
                      {formatMoney(selecionada.valor_recebido)} /{' '}
                      {formatMoney(selecionada.valor_aberto)}
                    </div>
                  </div>
                </div>

                <div className="text-xs text-muted-foreground space-y-0.5">
                  <div>
                    Emissão: <span className="text-foreground">{selecionada.data_emissao}</span> •
                    Vencimento:{' '}
                    <span className="text-foreground font-medium">
                      {selecionada.data_vencimento}
                    </span>
                  </div>
                  {selecionada.regra_vencimento_aplicada && (
                    <div>Regra vencimento: {selecionada.regra_vencimento_aplicada}</div>
                  )}
                </div>

                {/* Status ponte ERP */}
                <div className="rounded-md border p-3 text-xs space-y-1">
                  <div className="font-medium flex items-center gap-1.5">
                    <ArrowRightLeft className="h-3.5 w-3.5" />
                    Ponte Opcional com Financeiro do ERP
                  </div>
                  {selecionada.sincronizada_erp ? (
                    <div className="flex items-center gap-1.5 text-success-soft-foreground">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Sincronizada com Título {selecionada.titulo_financeiro_erp_numero} (
                      {selecionada.titulo_financeiro_erp_status}) • Origem REP_COMISSAO
                    </div>
                  ) : (
                    <div className="text-muted-foreground">
                      Operando apenas no sub-ledger de Representação (não enviada ao TituloFinanceiro).
                    </div>
                  )}
                </div>

                {/* Botões de ação */}
                {selecionada.status !== 'CANCELADA' && (
                  <div className="flex flex-wrap gap-2">
                    {Number(selecionada.valor_aberto) > 0.01 && (
                      <Button size="sm" onClick={abrirSecaoBaixa}>
                        <Banknote className="mr-1.5 h-3.5 w-3.5" />
                        Registrar Baixa
                      </Button>
                    )}
                    {!selecionada.sincronizada_erp && (
                      <Button size="sm" variant="outline" onClick={() => setSyncAberto(true)}>
                        <ArrowRightLeft className="mr-1.5 h-3.5 w-3.5" />
                        Sincronizar ERP
                      </Button>
                    )}
                    {Number(selecionada.valor_recebido) <= 0.01 && (
                      <Button
                        size="sm"
                        variant="outline"
                        className="text-destructive"
                        onClick={() => setCancelarAberto(true)}
                      >
                        <Ban className="mr-1.5 h-3.5 w-3.5" />
                        Cancelar Conta
                      </Button>
                    )}
                  </div>
                )}

                {/* Lista de baixas */}
                <div className="space-y-2 pt-2 border-t">
                  <div className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Baixas e Conciliação ({selecionada.baixas?.length ?? 0})
                  </div>
                  {!selecionada.baixas || selecionada.baixas.length === 0 ? (
                    <p className="text-xs text-muted-foreground">
                      Nenhum recebimento registrado ainda.
                    </p>
                  ) : (
                    <ul className="space-y-2">
                      {selecionada.baixas.map((bx) => (
                        <li
                          key={bx.id}
                          className="rounded border p-2.5 text-xs flex items-start justify-between gap-2"
                        >
                          <div className="space-y-0.5">
                            <div className="font-medium flex items-center gap-1.5">
                              <span>{formatMoney(bx.valor_recebido)}</span>
                              <span className="text-muted-foreground">em {bx.data_recebimento}</span>
                              {bx.estornada && <Badge variant="danger">Estornada</Badge>}
                              {bx.baixa_financeira_erp && (
                                <Badge variant="info">ERP #{bx.baixa_financeira_erp}</Badge>
                              )}
                            </div>
                            <div className="text-muted-foreground">
                              {bx.forma_pagamento_label}
                              {bx.conta_financeira_nome ? ` • ${bx.conta_financeira_nome}` : ''}
                              {bx.referencia_bancaria ? ` • Ref: ${bx.referencia_bancaria}` : ''}
                            </div>
                            {bx.estornada && bx.motivo_estorno && (
                              <div className="text-destructive">Motivo estorno: {bx.motivo_estorno}</div>
                            )}
                          </div>
                          {!bx.estornada && selecionada.status !== 'CANCELADA' && (
                            <Button
                              size="sm"
                              variant="ghost"
                              className="h-7 px-2 text-xs text-destructive"
                              onClick={() => {
                                setEstornoBaixaId(bx.id);
                                setEstornoMotivo('');
                              }}
                            >
                              <RotateCcw className="mr-1 h-3 w-3" />
                              Estornar
                            </Button>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </CardContent>
            </Card>

            <RepresentacaoAuditoriaRail
              modelName="contarecebercomissao"
              objectId={selecionada.id}
              reloadKey={auditReload}
            />
          </div>
        )}
      </div>

      {/* Seção dedicada: Gerar Conta a Receber */}
      {gerarAberto ? (
        <section aria-label="Gerar conta a receber de comissão" className="nexus-card space-y-4 p-[var(--card-padding)]">
          <div className="space-y-1">
            <h2 className="text-base font-semibold">Gerar Conta a Receber de Comissão</h2>
            <p className="text-sm text-muted-foreground">
              Selecione um fechamento encerrado (FECHADO). O pagador será sempre o contratual
              (Representada ou tomador customizado) e o vencimento segue a regra do contrato.
            </p>
          </div>
          <div className="space-y-3">
            <div>
              <Label>Fechamento Encerrado *</Label>
              <select
                aria-label="Fechamento Encerrado"
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                value={fechamentoSelId}
                onChange={(e) => setFechamentoSelId(e.target.value)}
              >
                <option value="">Selecione um fechamento...</option>
                {fechamentosElegiveis.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.numero} — {f.representada_nome} ({formatMoney(f.valor_liquido_comissao)})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <Label>Data de Vencimento (opcional se o contrato definir regra)</Label>
              <Input
                type="date"
                value={dataVencimentoManual}
                onChange={(e) => setDataVencimentoManual(e.target.value)}
              />
            </div>
            <label className="flex items-center gap-2 text-sm cursor-pointer">
              <input
                type="checkbox"
                checked={syncNaGeracao}
                onChange={(e) => setSyncNaGeracao(e.target.checked)}
              />
              Sincronizar imediatamente com TituloFinanceiro do ERP (origem REP_COMISSAO)
            </label>
            {syncNaGeracao && (
              <div className="grid grid-cols-1 gap-2 rounded-md border p-3 bg-muted/20">
                <div>
                  <Label className="text-xs">Conta Financeira Prevista</Label>
                  <select
                    className="flex h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                    value={gerarContaFinId}
                    onChange={(e) => setGerarContaFinId(e.target.value)}
                  >
                    <option value="">Opcional</option>
                    {opcoesErp.contas_financeiras.map((cf) => (
                      <option key={cf.id} value={cf.id}>
                        {cf.nome}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <Label className="text-xs">Categoria de Receita</Label>
                  <select
                    className="flex h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                    value={gerarCategoriaId}
                    onChange={(e) => setGerarCategoriaId(e.target.value)}
                  >
                    <option value="">Opcional</option>
                    {opcoesErp.categorias.map((cat) => (
                      <option key={cat.id} value={cat.id}>
                        {cat.nome}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <Label className="text-xs">Centro de Custo</Label>
                  <select
                    className="flex h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                    value={gerarCentroCustoId}
                    onChange={(e) => setGerarCentroCustoId(e.target.value)}
                  >
                    <option value="">Opcional</option>
                    {opcoesErp.centros_custo.map((cc) => (
                      <option key={cc.id} value={cc.id}>
                        {cc.nome}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            )}
            <div>
              <Label>Observações</Label>
              <Input
                value={gerarObs}
                onChange={(e) => setGerarObs(e.target.value)}
                placeholder="Observações opcionais..."
              />
            </div>
          </div>
          <div className="flex flex-col-reverse gap-2 border-t border-border pt-4 sm:flex-row sm:justify-between">
            <Button variant="outline" onClick={() => setGerarAberto(false)}>
              Voltar
            </Button>
            <Button onClick={() => void handleGerar()} disabled={salvandoGerar}>
              {salvandoGerar ? 'Gerando...' : 'Gerar Conta'}
            </Button>
          </div>
        </section>
      ) : null}

      {/* Seção dedicada: Registrar Baixa */}
      {baixaAberta ? (
        <section aria-label="Registrar recebimento de comissão" className="nexus-card space-y-4 p-[var(--card-padding)]">
          <div className="space-y-1">
            <h2 className="text-base font-semibold">Registrar Recebimento de Comissão</h2>
            <p className="text-sm text-muted-foreground">
              Informe o valor recebido (parcial ou total). Se a conta estiver sincronizada com o
              ERP, a baixa será espelhada automaticamente sem duplicidade.
            </p>
          </div>
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label>Data Recebimento *</Label>
                <Input
                  type="date"
                  value={baixaData}
                  onChange={(e) => setBaixaData(e.target.value)}
                />
              </div>
              <div>
                <Label>Valor Recebido *</Label>
                <Input
                  type="number"
                  step="0.01"
                  value={baixaValor}
                  onChange={(e) => setBaixaValor(e.target.value)}
                />
              </div>
            </div>
            <div>
              <Label>Forma de Pagamento</Label>
              <select
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                value={baixaForma}
                onChange={(e) => setBaixaForma(e.target.value)}
              >
                {(opcoesErp.formas_pagamento.length > 0
                  ? opcoesErp.formas_pagamento
                  : [
                      { codigo: 'TRANSFERENCIA_BANCARIA', label: 'Transferência bancária' },
                      { codigo: 'PIX', label: 'Pix' },
                      { codigo: 'BOLETO', label: 'Boleto' },
                    ]
                ).map((fp) => (
                  <option key={fp.codigo} value={fp.codigo}>
                    {fp.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <Label>Conta Financeira</Label>
              <select
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                value={baixaContaFinId}
                onChange={(e) => setBaixaContaFinId(e.target.value)}
              >
                <option value="">Selecione...</option>
                {opcoesErp.contas_financeiras.map((cf) => (
                  <option key={cf.id} value={cf.id}>
                    {cf.nome}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <Label>Referência Bancária / Comprovante</Label>
              <Input
                value={baixaReferencia}
                onChange={(e) => setBaixaReferencia(e.target.value)}
                placeholder="Ex.: PIX-E2E / TED / DOC"
              />
            </div>
            <div>
              <Label>Observações</Label>
              <Input value={baixaObs} onChange={(e) => setBaixaObs(e.target.value)} />
            </div>
          </div>
          <div className="flex flex-col-reverse gap-2 border-t border-border pt-4 sm:flex-row sm:justify-between">
            <Button variant="outline" onClick={() => setBaixaAberta(false)}>
              Voltar
            </Button>
            <Button onClick={() => void handleRegistrarBaixa()} disabled={salvandoBaixa}>
              {salvandoBaixa ? 'Registrando...' : 'Confirmar Baixa'}
            </Button>
          </div>
        </section>
      ) : null}

      {/* Seção dedicada: Sincronizar ERP */}
      {syncAberto ? (
        <section aria-label="Sincronizar com Financeiro do ERP" className="nexus-card space-y-4 p-[var(--card-padding)]">
          <div className="space-y-1">
            <h2 className="text-base font-semibold">Sincronizar com Financeiro do ERP</h2>
            <p className="text-sm text-muted-foreground">
              Cria um único TituloFinanceiro (origem REP_COMISSAO) vinculado 1:1 a esta conta a
              receber e espelha baixas existentes sem duplicidade.
            </p>
          </div>
          <div className="space-y-3">
            <div>
              <Label>Conta Financeira Prevista</Label>
              <select
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                value={syncContaFinId}
                onChange={(e) => setSyncContaFinId(e.target.value)}
              >
                <option value="">Opcional</option>
                {opcoesErp.contas_financeiras.map((cf) => (
                  <option key={cf.id} value={cf.id}>
                    {cf.nome}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <Label>Categoria de Receita</Label>
              <select
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                value={syncCategoriaId}
                onChange={(e) => setSyncCategoriaId(e.target.value)}
              >
                <option value="">Opcional</option>
                {opcoesErp.categorias.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.nome}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <Label>Centro de Custo</Label>
              <select
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                value={syncCentroCustoId}
                onChange={(e) => setSyncCentroCustoId(e.target.value)}
              >
                <option value="">Opcional</option>
                {opcoesErp.centros_custo.map((cc) => (
                  <option key={cc.id} value={cc.id}>
                    {cc.nome}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="flex flex-col-reverse gap-2 border-t border-border pt-4 sm:flex-row sm:justify-between">
            <Button variant="outline" onClick={() => setSyncAberto(false)}>
              Voltar
            </Button>
            <Button onClick={() => void handleSincronizarErp()} disabled={salvandoSync}>
              {salvandoSync ? 'Sincronizando...' : 'Confirmar Sincronização'}
            </Button>
          </div>
        </section>
      ) : null}

      {/* Seção dedicada: Estornar Baixa */}
      {estornoBaixaId !== null ? (
        <section aria-label="Estornar baixa de comissão" className="nexus-card space-y-4 p-[var(--card-padding)]">
          <div className="space-y-1">
            <h2 className="text-base font-semibold">Estornar Baixa de Comissão</h2>
            <p className="text-sm text-muted-foreground">
              O saldo será reaberto no sub-ledger e, se sincronizada, também no TituloFinanceiro do
              ERP.
            </p>
          </div>
          <div>
            <Label>Motivo do Estorno *</Label>
            <Input
              value={estornoMotivo}
              onChange={(e) => setEstornoMotivo(e.target.value)}
              placeholder="Descreva o motivo do estorno..."
            />
          </div>
          <div className="flex flex-col-reverse gap-2 border-t border-border pt-4 sm:flex-row sm:justify-between">
            <Button variant="outline" onClick={() => setEstornoBaixaId(null)}>
              Voltar
            </Button>
            <Button
              variant="destructive"
              onClick={() => void handleEstornarBaixa()}
              disabled={salvandoEstorno}
            >
              {salvandoEstorno ? 'Estornando...' : 'Confirmar Estorno'}
            </Button>
          </div>
        </section>
      ) : null}

      {/* Seção dedicada: Cancelar Conta */}
      {cancelarAberto ? (
        <section aria-label="Cancelar conta a receber" className="nexus-card space-y-4 p-[var(--card-padding)]">
          <div className="space-y-1">
            <h2 className="text-base font-semibold">Cancelar Conta a Receber</h2>
            <p className="text-sm text-muted-foreground">
              Permitido somente quando não houver baixas ativas. Se sincronizada, cancela também o
              título vinculado no Financeiro do ERP.
            </p>
          </div>
          <div>
            <Label>Motivo do Cancelamento *</Label>
            <Input
              value={cancelarMotivo}
              onChange={(e) => setCancelarMotivo(e.target.value)}
              placeholder="Descreva o motivo do cancelamento..."
            />
          </div>
          <div className="flex flex-col-reverse gap-2 border-t border-border pt-4 sm:flex-row sm:justify-between">
            <Button variant="outline" onClick={() => setCancelarAberto(false)}>
              Voltar
            </Button>
            <Button
              variant="destructive"
              onClick={() => void handleCancelarConta()}
              disabled={salvandoCancelar}
            >
              {salvandoCancelar ? 'Cancelando...' : 'Confirmar Cancelamento'}
            </Button>
          </div>
        </section>
      ) : null}
    </div>
  );
}
