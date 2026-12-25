import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import { AlertTriangle, ArrowRight, FileSpreadsheet, RefreshCw } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { Badge } from '@/components/nexus';
import { KpiLista } from '@/components/list/resumoLista';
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

/** Linha compacta de resumo: rótulo + valor, detalhe discreto à direita. */
function LinhaResumo({
  rotulo,
  valor,
  detalhe,
  rota,
}: {
  rotulo: string;
  valor: string;
  detalhe?: string;
  rota?: string;
}) {
  const conteudo = (
    <>
      <span className="min-w-0">
        <span className="block truncate text-sm font-medium text-foreground">{rotulo}</span>
        {detalhe ? (
          <span className="block truncate text-xs text-muted-foreground">{detalhe}</span>
        ) : null}
      </span>
      <span className="flex shrink-0 items-center gap-1.5 text-sm font-semibold tabular-nums">
        {valor}
        {rota ? <ArrowRight className="h-3.5 w-3.5 text-muted-foreground" aria-hidden /> : null}
      </span>
    </>
  );
  const classe =
    'flex items-center justify-between gap-3 border-b border-border/50 py-2 last:border-0';
  return rota ? (
    <Link to={rota} className={`${classe} hover:bg-muted/40`}>
      {conteudo}
    </Link>
  ) : (
    <div className={classe}>{conteudo}</div>
  );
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
  const comissoesMes = kpis?.comissoes_mes;
  const periodoFiltrado = Boolean(dataInicio || dataFim);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Representação Comercial"
        description="Comissões, contratos, NFS-e e recebimentos das empresas representadas — separado da venda própria."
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

      {/* Filtros compactos em uma linha */}
      <div className="flex flex-wrap items-end gap-2.5">
        <div className="min-w-[220px] flex-1 basis-56">
          <Label className="text-xs">Empresa representada</Label>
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
          <Label className="text-xs" htmlFor="rep-data-inicio">
            De
          </Label>
          <Input
            id="rep-data-inicio"
            type="date"
            className="h-9 w-auto"
            value={dataInicio}
            onChange={(e) => setDataInicio(e.target.value)}
          />
        </div>
        <div>
          <Label className="text-xs" htmlFor="rep-data-fim">
            Até
          </Label>
          <Input
            id="rep-data-fim"
            type="date"
            className="h-9 w-auto"
            value={dataFim}
            onChange={(e) => setDataFim(e.target.value)}
          />
        </div>
        <div>
          <Label className="text-xs" htmlFor="rep-dias-vencimento">
            Contratos vencendo em (dias)
          </Label>
          <Input
            id="rep-dias-vencimento"
            type="number"
            min={0}
            className="h-9 w-24"
            value={diasVencContrato}
            onChange={(e) => setDiasVencContrato(e.target.value)}
          />
        </div>
        {periodoFiltrado || repId ? (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setDataInicio('');
              setDataFim('');
              setRepId(null);
              setRepObj(null);
            }}
          >
            Limpar filtros
          </Button>
        ) : null}
      </div>

      {erro && (
        <Card className="border-destructive/50">
          <CardContent className="pt-4 text-sm text-destructive">{erro}</CardContent>
        </Card>
      )}

      {dados && dados.alertas_operacionais.length > 0 && (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-base">
              <AlertTriangle className="h-4 w-4 text-warning-soft-foreground" />
              Precisa de atenção ({dados.alertas_operacionais.length})
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
              {dados.alertas_operacionais.map((al) => (
                <Link
                  key={al.codigo}
                  to={al.rota}
                  className="flex items-center justify-between gap-2 rounded-md border p-3 text-sm transition-colors hover:bg-muted/40"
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

      {kpis && (
        <>
          {/* KPIs do dia a dia: o que tem número e pede ação */}
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Link to="/representacao/fechamentos" aria-label="Ver fechamentos de comissão">
              <KpiLista
                rotulo="Comissões do mês"
                valor={formatMoney(comissoesMes?.total ?? kpis.comissoes.total_liquido)}
                detalhe={
                  comissoesMes
                    ? `Fechado ${formatMoney(comissoesMes.fechado)} · apurado ${formatMoney(comissoesMes.apurado_disponivel)}`
                    : `Fechado ${formatMoney(kpis.comissoes.fechado)}`
                }
              />
            </Link>
            <Link to="/representacao/contratos" aria-label="Ver contratos de representação">
              <KpiLista
                rotulo="Contratos ativos"
                valor={String(kpis.contratos.contratos_vigentes)}
                detalhe={
                  kpis.contratos.versoes_proximas_vencimento > 0
                    ? `${kpis.contratos.versoes_proximas_vencimento} vencendo em ${kpis.contratos.janela_dias_vencimento} dias`
                    : `Nenhum vencendo em ${kpis.contratos.janela_dias_vencimento} dias`
                }
                alerta={kpis.contratos.versoes_proximas_vencimento > 0}
              />
            </Link>
            <Link to="/representacao/nfse" aria-label="Ver NFS-e de comissões">
              <KpiLista
                rotulo="NFS-e pendentes"
                valor={String(kpis.nfse_tributos.pendentes_emissao)}
                detalhe={`${kpis.nfse_tributos.autorizadas} autorizada(s) · líquido ${formatMoney(kpis.nfse_tributos.valor_liquido_nfse)}`}
                alerta={kpis.nfse_tributos.pendentes_emissao > 0}
              />
            </Link>
            <Link to="/representacao/representadas" aria-label="Ver empresas representadas">
              <KpiLista
                rotulo="Representadas"
                valor={String(kpis.contratos.representadas_ativas)}
                detalhe={`${kpis.pedidos.quantidade} pedido(s) intermediado(s) no período`}
              />
            </Link>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader className="pb-1">
                <CardTitle className="text-base">
                  {periodoFiltrado ? 'Operação no período filtrado' : 'Operação acumulada'}
                </CardTitle>
                <CardDescription>
                  Pedidos intermediados, faturamento das representadas e dinheiro a receber.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <LinhaResumo
                  rotulo="Faturamento das representadas (NF-e)"
                  valor={formatMoney(kpis.faturamento_terceiros.valor_total_nf)}
                  detalhe={`${kpis.faturamento_terceiros.quantidade_documentos} NF-e(s) · ${kpis.pedidos.quantidade} pedido(s) (${formatMoney(kpis.pedidos.valor_estimado)} estimado)`}
                  rota="/representacao/documentos-terceiros"
                />
                <LinhaResumo
                  rotulo="Comissões apuradas"
                  valor={formatMoney(kpis.comissoes.total_liquido)}
                  detalhe={`Fechado ${formatMoney(kpis.comissoes.fechado)} · disponível ${formatMoney(kpis.comissoes.apurado_disponivel)} · em revisão ${formatMoney(kpis.comissoes.aguardando_revisao)}`}
                  rota="/representacao/fechamentos"
                />
                <LinhaResumo
                  rotulo="Recebido de comissões"
                  valor={formatMoney(kpis.recebimentos_comissao.total_recebido)}
                  detalhe={`Em aberto ${formatMoney(kpis.recebimentos_comissao.total_aberto)} · vencido ${formatMoney(kpis.recebimentos_comissao.total_vencido)}`}
                  rota="/representacao/recebimentos"
                />
                <LinhaResumo
                  rotulo="NFS-e e tributos"
                  valor={formatMoney(kpis.nfse_tributos.valor_liquido_nfse)}
                  detalhe={`ISS ${formatMoney(kpis.nfse_tributos.valor_iss)} · retenções ${formatMoney(kpis.nfse_tributos.total_retencoes)}`}
                  rota="/representacao/nfse"
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-1">
                <CardTitle className="text-base">Eventos que afetam a comissão</CardTitle>
                <CardDescription>
                  Cancelamentos e devoluções, glosas e acordos, liquidações e inadimplência.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <LinhaResumo
                  rotulo="Fiscais — cancelamentos SEFAZ e devoluções"
                  valor={String(kpis.eventos_3_dominios.fiscais.total)}
                  detalhe={`${kpis.eventos_3_dominios.fiscais.cancelamentos_sefaz} cancelamento(s) · ${kpis.eventos_3_dominios.fiscais.devolucoes_fiscais} devolução(ões)`}
                  rota="/representacao/eventos"
                />
                <LinhaResumo
                  rotulo="Comerciais — glosas, acordos e bonificações"
                  valor={String(kpis.eventos_3_dominios.comerciais.total)}
                  detalhe={`${kpis.eventos_3_dominios.comerciais.pendentes_aprovacao} aguardando aprovação · impacto aprovado ${formatMoney(kpis.eventos_3_dominios.comerciais.impacto_aprovado)}`}
                  rota="/representacao/eventos"
                />
                <LinhaResumo
                  rotulo="Financeiros — liquidações e inadimplência"
                  valor={String(kpis.eventos_3_dominios.financeiros_operacao.total)}
                  detalhe={`Liquidado ${formatMoney(kpis.eventos_3_dominios.financeiros_operacao.valor_liquidado)} · ${kpis.eventos_3_dominios.financeiros_operacao.inadimplencias} inadimplência(s)`}
                  rota="/representacao/eventos"
                />
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-base">Por empresa representada</CardTitle>
              <CardDescription>
                Faturamento, comissão líquida, recebido e saldo em aberto de cada representada.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Representada</TableHead>
                      <TableHead className="text-right">Faturamento NF-e</TableHead>
                      <TableHead className="text-right">Comissão líquida</TableHead>
                      <TableHead className="text-right">Recebido</TableHead>
                      <TableHead className="text-right">Em aberto</TableHead>
                      <TableHead className="text-right">Vencido</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {dados.por_representada.length === 0 ? (
                      <TableRow>
                        <TableCell
                          colSpan={6}
                          className="py-6 text-center text-sm text-muted-foreground"
                        >
                          Nenhum movimento registrado no período filtrado.
                        </TableCell>
                      </TableRow>
                    ) : (
                      dados.por_representada.map((row) => (
                        <TableRow key={row.representada_id}>
                          <TableCell className="max-w-[280px] truncate py-2 font-medium" title={row.representada_nome}>
                            {row.representada_nome}
                          </TableCell>
                          <TableCell className="py-2 text-right tabular-nums">
                            {formatMoney(row.faturamento_nf)}
                          </TableCell>
                          <TableCell className="py-2 text-right font-medium tabular-nums">
                            {formatMoney(row.comissao_liquida)}
                          </TableCell>
                          <TableCell className="py-2 text-right tabular-nums text-success-soft-foreground">
                            {formatMoney(row.recebido)}
                          </TableCell>
                          <TableCell className="py-2 text-right tabular-nums">
                            {formatMoney(row.em_aberto)}
                          </TableCell>
                          <TableCell className="py-2 text-right tabular-nums text-destructive">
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
