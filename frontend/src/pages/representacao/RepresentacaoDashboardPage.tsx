import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Briefcase,
  FileSpreadsheet,
  FileText,
  Receipt,
  RefreshCw,
  Wallet,
} from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { Badge } from '@/components/nexus';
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
import { apiErrorMessage } from '@/services/api/config';
import { relatoriosRepresentacaoService } from '@/services/api/representacao';
import type { DashboardRepresentacaoData, EmpresaRepresentada } from '@/types/representacao';

function formatMoney(v?: string | number | null): string {
  const n = Number(v ?? 0);
  if (Number.isNaN(n)) return 'R$ 0,00';
  return n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

export default function RepresentacaoDashboardPage() {
  const [dataInicio, setDataInicio] = useState('');
  const [dataFim, setDataFim] = useState('');
  const [diasVencContrato, setDiasVencContrato] = useState('30');
  const [repId, setRepId] = useState<number | null>(null);
  const [repObj, setRepObj] = useState<EmpresaRepresentada | null>(null);

  const [dados, setDados] = useState<DashboardRepresentacaoData | null>(null);
  const [loading, setLoading] = useState(true);
  const [erro, setErro] = useState<string | null>(null);

  const carregar = useCallback(async () => {
    setLoading(true);
    setErro(null);
    try {
      const res = await relatoriosRepresentacaoService.dashboard({
        representada: repId ?? undefined,
        data_inicio: dataInicio || undefined,
        data_fim: dataFim || undefined,
        dias_vencimento_contrato: diasVencContrato ? Number(diasVencContrato) : 30,
      });
      setDados(res);
    } catch (e) {
      const msg = apiErrorMessage(e);
      setErro(msg);
      toast.error(msg);
    } finally {
      setLoading(false);
    }
  }, [repId, dataInicio, dataFim, diasVencContrato]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const kpis = dados?.kpis;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Painel Gerencial — Representação Comercial"
        description="Visão executiva consolidada de pedidos intermediados, faturamento de terceiros, eventos (3 domínios), comissões, NFS-e e recebimentos — isolada de venda própria."
        actions={
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={() => void carregar()} disabled={loading}>
              <RefreshCw className={`mr-2 h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              Atualizar
            </Button>
            <Button asChild>
              <Link to="/representacao/relatorios">
                <FileSpreadsheet className="mr-2 h-4 w-4" />
                Relatórios PDF / XLSX
              </Link>
            </Button>
          </div>
        }
      />

      {/* Filtros */}
      <Card>
        <CardContent className="pt-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
            <div>
              <Label className="text-xs">Empresa Representada</Label>
              <RepresentadaSearchSelect
                valueId={repId}
                selectedRepresentada={repObj}
                showShortcutAction={false}
                onSelect={(r) => {
                  setRepId(r.id);
                  setRepObj(r);
                }}
                onClear={() => {
                  setRepId(null);
                  setRepObj(null);
                }}
              />
            </div>
            <div>
              <Label className="text-xs">Data Início</Label>
              <Input
                type="date"
                value={dataInicio}
                onChange={(e) => setDataInicio(e.target.value)}
              />
            </div>
            <div>
              <Label className="text-xs">Data Fim</Label>
              <Input type="date" value={dataFim} onChange={(e) => setDataFim(e.target.value)} />
            </div>
            <div>
              <Label className="text-xs">Janela Alerta Contratos (dias)</Label>
              <Input
                type="number"
                min={0}
                value={diasVencContrato}
                onChange={(e) => setDiasVencContrato(e.target.value)}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      {erro && (
        <Card className="border-destructive/50">
          <CardContent className="pt-4 text-sm text-destructive">{erro}</CardContent>
        </Card>
      )}

      {/* Alertas Operacionais */}
      {dados && dados.alertas_operacionais.length > 0 && (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-base">
              <AlertTriangle className="h-4 w-4 text-warning-soft-foreground" />
              Alertas Operacionais ({dados.alertas_operacionais.length})
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
              {dados.alertas_operacionais.map((al) => (
                <Link
                  key={al.codigo}
                  to={al.rota}
                  className="flex items-center justify-between gap-2 rounded-md border p-3 text-sm hover:bg-muted/40 transition-colors"
                >
                  <div className="flex items-center gap-2">
                    <Badge
                      variant={
                        al.severidade === 'danger'
                          ? 'danger'
                          : al.severidade === 'warning'
                            ? 'warning'
                            : 'info'
                      }
                    >
                      {al.quantidade}
                    </Badge>
                    <span>{al.mensagem}</span>
                  </div>
                  <ArrowRight className="h-4 w-4 shrink-0 text-muted-foreground" />
                </Link>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Cards KPI principais */}
      {kpis && (
        <>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Briefcase className="h-3.5 w-3.5" />
                  Pedidos & Faturamento Terceiros
                </CardDescription>
                <CardTitle className="text-xl">
                  {formatMoney(kpis.faturamento_terceiros.valor_total_nf)}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground space-y-1">
                <div>
                  Pedidos ativos: <strong className="text-foreground">{kpis.pedidos.quantidade}</strong>{' '}
                  ({formatMoney(kpis.pedidos.valor_estimado)})
                </div>
                <div>
                  NF-es custodiadas:{' '}
                  <strong className="text-foreground">
                    {kpis.faturamento_terceiros.quantidade_documentos}
                  </strong>{' '}
                  • Pendentes exceção: {kpis.faturamento_terceiros.pendentes_excecao}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <BarChart3 className="h-3.5 w-3.5" />
                  Comissões Apuradas e Fechadas
                </CardDescription>
                <CardTitle className="text-xl">
                  {formatMoney(kpis.comissoes.total_liquido)}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground space-y-1">
                <div>
                  Fechado: <strong className="text-foreground">{formatMoney(kpis.comissoes.fechado)}</strong>{' '}
                  ({kpis.comissoes.fechamentos_fechados} fechamento(s))
                </div>
                <div>
                  Disponível: {formatMoney(kpis.comissoes.apurado_disponivel)} • Em revisão:{' '}
                  {formatMoney(kpis.comissoes.aguardando_revisao)}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Receipt className="h-3.5 w-3.5" />
                  NFS-e de Comissões & Tributos
                </CardDescription>
                <CardTitle className="text-xl">
                  {formatMoney(kpis.nfse_tributos.valor_liquido_nfse)}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground space-y-1">
                <div>
                  Autorizadas:{' '}
                  <strong className="text-foreground">{kpis.nfse_tributos.autorizadas}</strong> •
                  Pendentes: {kpis.nfse_tributos.pendentes_emissao}
                </div>
                <div>
                  ISS: {formatMoney(kpis.nfse_tributos.valor_iss)} • Retenções:{' '}
                  {formatMoney(kpis.nfse_tributos.total_retencoes)}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Wallet className="h-3.5 w-3.5" />
                  Recebimentos de Comissões
                </CardDescription>
                <CardTitle className="text-xl text-success-soft-foreground">
                  {formatMoney(kpis.recebimentos_comissao.total_recebido)}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground space-y-1">
                <div>
                  Em aberto:{' '}
                  <strong className="text-warning-soft-foreground">
                    {formatMoney(kpis.recebimentos_comissao.total_aberto)}
                  </strong>{' '}
                  • Vencido: {formatMoney(kpis.recebimentos_comissao.total_vencido)}
                </div>
                <div>
                  Ponte ERP (REP_COMISSAO): {kpis.recebimentos_comissao.quantidade_sincronizadas_erp}{' '}
                  / {kpis.recebimentos_comissao.quantidade_ativas}
                </div>
              </CardContent>
            </Card>
          </div>

          {/* 3 Domínios de Eventos + Contratos */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">Domínio 1 — Eventos Fiscais</CardTitle>
                <CardDescription className="text-xs">SEFAZ / Devoluções fiscais</CardDescription>
              </CardHeader>
              <CardContent className="text-xs space-y-1">
                <div>Total: <strong>{kpis.eventos_3_dominios.fiscais.total}</strong></div>
                <div>Cancelamentos SEFAZ: {kpis.eventos_3_dominios.fiscais.cancelamentos_sefaz}</div>
                <div>Devoluções fiscais: {kpis.eventos_3_dominios.fiscais.devolucoes_fiscais}</div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">Domínio 2 — Eventos Comerciais</CardTitle>
                <CardDescription className="text-xs">Glosas / Acordos / Bonificações</CardDescription>
              </CardHeader>
              <CardContent className="text-xs space-y-1">
                <div>Total: <strong>{kpis.eventos_3_dominios.comerciais.total}</strong></div>
                <div>
                  Pendentes aprovação: {kpis.eventos_3_dominios.comerciais.pendentes_aprovacao}
                </div>
                <div>
                  Impacto aprovado: {formatMoney(kpis.eventos_3_dominios.comerciais.impacto_aprovado)}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">Domínio 3 — Eventos Financeiros</CardTitle>
                <CardDescription className="text-xs">Liquidações / Inadimplência cliente</CardDescription>
              </CardHeader>
              <CardContent className="text-xs space-y-1">
                <div>Total: <strong>{kpis.eventos_3_dominios.financeiros_operacao.total}</strong></div>
                <div>
                  Liquidado:{' '}
                  {formatMoney(kpis.eventos_3_dominios.financeiros_operacao.valor_liquidado)}
                </div>
                <div>
                  Inadimplências: {kpis.eventos_3_dominios.financeiros_operacao.inadimplencias}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm flex items-center gap-1.5">
                  <FileText className="h-3.5 w-3.5" />
                  Contratos e Representadas
                </CardTitle>
                <CardDescription className="text-xs">Governança contratual</CardDescription>
              </CardHeader>
              <CardContent className="text-xs space-y-1">
                <div>Representadas ativas: <strong>{kpis.contratos.representadas_ativas}</strong></div>
                <div>Contratos vigentes: <strong>{kpis.contratos.contratos_vigentes}</strong></div>
                <div>
                  A vencer ({kpis.contratos.janela_dias_vencimento}d):{' '}
                  {kpis.contratos.versoes_proximas_vencimento}
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Consolidado por Representada */}
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Consolidado por Empresa Representada</CardTitle>
              <CardDescription>
                Comparativo de faturamento de terceiros, comissão líquida apurada, valores recebidos
                e saldo em aberto.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Representada</TableHead>
                      <TableHead className="text-right">Faturamento NF-e</TableHead>
                      <TableHead className="text-right">Comissão Líquida</TableHead>
                      <TableHead className="text-right">Recebido</TableHead>
                      <TableHead className="text-right">Em Aberto</TableHead>
                      <TableHead className="text-right">Vencido</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {dados.por_representada.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={6} className="text-center text-sm text-muted-foreground py-6">
                          Nenhum movimento registrado no período filtrado.
                        </TableCell>
                      </TableRow>
                    ) : (
                      dados.por_representada.map((row) => (
                        <TableRow key={row.representada_id}>
                          <TableCell className="font-medium">{row.representada_nome}</TableCell>
                          <TableCell className="text-right">{formatMoney(row.faturamento_nf)}</TableCell>
                          <TableCell className="text-right font-medium">
                            {formatMoney(row.comissao_liquida)}
                          </TableCell>
                          <TableCell className="text-right text-success-soft-foreground">
                            {formatMoney(row.recebido)}
                          </TableCell>
                          <TableCell className="text-right">{formatMoney(row.em_aberto)}</TableCell>
                          <TableCell className="text-right text-destructive">
                            {formatMoney(row.vencido)}
                          </TableCell>
                        </TableRow>
                      ))
                    )}
                  </TableBody>
                </Table>
              </div>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
