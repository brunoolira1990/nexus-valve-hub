import { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Download, FileSpreadsheet, FileText, RefreshCw } from 'lucide-react';
import { ReportShell } from '@/components/pattern/ReportShell';
import {
  ClienteRepresentacaoSelect,
  RepresentadaSearchSelect,
} from '@/components/representacao/RepresentacaoEntitySelects';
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
import {
  contratosRepresentacaoService,
  relatoriosRepresentacaoService,
} from '@/services/api/representacao';
import type { Cliente } from '@/types';
import type {
  CatalogoRelatorioRepresentacao,
  ContratoRepresentacao,
  EmpresaRepresentada,
  RelatorioRepresentacaoDados,
  TipoRelatorioRepresentacao,
} from '@/types/representacao';

const CATALOGO_PADRAO: CatalogoRelatorioRepresentacao[] = [
  {
    tipo: 'faturamento-pedidos',
    titulo: 'Faturamento e Pedidos de Representação',
    descricao: 'Pedidos intermediados, faturamento vinculado de terceiros e saldos.',
  },
  {
    tipo: 'comissoes',
    titulo: 'Comissões por Representada, Contrato e Situação',
    descricao: 'Lançamentos de comissão, base, alíquota, líquido e agrupamentos.',
  },
  {
    tipo: 'xmls-eventos',
    titulo: 'Notas de terceiros, diferenças e eventos',
    descricao: 'Documentos de terceiros, exceções e eventos fiscais, comerciais e financeiros.',
  },
  {
    tipo: 'contratos',
    titulo: 'Contratos Vigentes e Próximos do Vencimento',
    descricao: 'Contratos valendo hoje, vencimentos e quem recebe a nota de serviço.',
  },
  {
    tipo: 'recebimentos',
    titulo: 'Recebimentos de Comissões e Inadimplência',
    descricao: 'Comissões a receber de quem paga, baixas e atrasos.',
  },
  {
    tipo: 'nfse-tributos',
    titulo: 'Notas de serviço das comissões e impostos',
    descricao: 'Notas emitidas e pendentes, ISS, retenções e novos impostos (IBS/CBS).',
  },
];

/** Título simples na tela, mesmo se o servidor mandar o nome técnico antigo. */
function tituloSimples(texto?: string | null): string {
  return (texto ?? '')
    .replace(/\s*\(3 Domínios\)/gi, '')
    .replace(/XMLs custodiados/gi, 'Notas de terceiros guardadas')
    .replace(/custodiados/gi, 'guardados')
    .replace(/custodiado/gi, 'guardado')
    .replace(/custódia/gi, 'arquivo guardado');
}

function baixarBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export default function RelatoriosRepresentacaoPage() {
  const [catalogo, setCatalogo] = useState<CatalogoRelatorioRepresentacao[]>(CATALOGO_PADRAO);
  const [tipoSelecionado, setTipoSelecionado] =
    useState<TipoRelatorioRepresentacao>('comissoes');

  const [repId, setRepId] = useState<number | null>(null);
  const [repObj, setRepObj] = useState<EmpresaRepresentada | null>(null);
  const [cliId, setCliId] = useState<number | null>(null);
  const [cliObj, setCliObj] = useState<Cliente | null>(null);
  const [contratoId, setContratoId] = useState('');
  const [contratos, setContratos] = useState<ContratoRepresentacao[]>([]);
  const [situacao, setSituacao] = useState('');
  const [dataInicio, setDataInicio] = useState('');
  const [dataFim, setDataFim] = useState('');

  const [relatorio, setRelatorio] = useState<RelatorioRepresentacaoDados | null>(null);
  const [loading, setLoading] = useState(false);
  const [exportando, setExportando] = useState<'pdf' | 'xlsx' | null>(null);

  useEffect(() => {
    (async () => {
      try {
        const [cat, ctrs] = await Promise.all([
          relatoriosRepresentacaoService.catalogo(),
          contratosRepresentacaoService.listPaginated({ page: 1, page_size: 100 }),
        ]);
        if (cat.relatorios?.length) setCatalogo(cat.relatorios);
        setContratos(ctrs.results ?? []);
      } catch {
        /* mantém catálogo padrão */
      }
    })();
  }, []);

  const filtrosAtuais = useCallback(
    () => ({
      representada: repId ?? undefined,
      cliente: cliId ?? undefined,
      contrato: contratoId ? Number(contratoId) : undefined,
      situacao: situacao.trim() || undefined,
      data_inicio: dataInicio || undefined,
      data_fim: dataFim || undefined,
    }),
    [repId, cliId, contratoId, situacao, dataInicio, dataFim],
  );

  const gerarVisualizacao = useCallback(async () => {
    setLoading(true);
    try {
      const dados = await relatoriosRepresentacaoService.relatorioJson(
        tipoSelecionado,
        filtrosAtuais(),
      );
      setRelatorio(dados);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  }, [tipoSelecionado, filtrosAtuais]);

  useEffect(() => {
    void gerarVisualizacao();
  }, [gerarVisualizacao]);

  const handleExportar = async (formato: 'pdf' | 'xlsx') => {
    setExportando(formato);
    try {
      const blob =
        formato === 'pdf'
          ? await relatoriosRepresentacaoService.downloadPdf(tipoSelecionado, filtrosAtuais())
          : await relatoriosRepresentacaoService.downloadXlsx(tipoSelecionado, filtrosAtuais());
      baixarBlob(blob, `relatorio_rep_${tipoSelecionado}.${formato}`);
      toast.success(`Relatório exportado em ${formato.toUpperCase()}.`);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setExportando(null);
    }
  };

  return (
    <ReportShell
      className="space-y-6"
      title="Relatórios da representação"
      description="Pedidos, comissões e recebimentos da representação, com filtros e exportação em PDF e planilha."
      periodLabel={
        dataInicio || dataFim ? `${dataInicio || 'início'} a ${dataFim || 'hoje'}` : undefined
      }
      exportActions={
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              onClick={() => void handleExportar('pdf')}
              disabled={exportando !== null}
            >
              <FileText className="mr-2 h-4 w-4" />
              {exportando === 'pdf' ? 'Gerando PDF...' : 'Exportar PDF'}
            </Button>
            <Button
              onClick={() => void handleExportar('xlsx')}
              disabled={exportando !== null}
            >
              <FileSpreadsheet className="mr-2 h-4 w-4" />
              {exportando === 'xlsx' ? 'Gerando XLSX...' : 'Exportar XLSX'}
            </Button>
          </div>
        }
    >
      {/* Seletor de relatório */}
      <div className="grid grid-cols-1 gap-2 md:grid-cols-3">
        {catalogo.map((item) => {
          const ativo = item.tipo === tipoSelecionado;
          return (
            <button
              key={item.tipo}
              type="button"
              onClick={() => setTipoSelecionado(item.tipo)}
              className={`rounded-lg border p-3 text-left transition-colors ${
                ativo
                  ? 'border-primary bg-primary/5 ring-1 ring-primary/30'
                  : 'border-border bg-card hover:bg-muted/40'
              }`}
            >
              <div className="text-sm font-semibold">{tituloSimples(item.titulo)}</div>
              <div className="mt-0.5 text-xs text-muted-foreground">{tituloSimples(item.descricao)}</div>
            </button>
          );
        })}
      </div>

      {/* Filtros */}
      <Card>
        <CardContent className="pt-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3 lg:grid-cols-6">
            <div>
              <Label className="text-xs">Representada</Label>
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
              <Label className="text-xs">Cliente Comprador</Label>
              <ClienteRepresentacaoSelect
                valueId={cliId}
                selectedCliente={cliObj}
                showShortcutAction={false}
                onSelect={(c) => {
                  setCliId(c.id);
                  setCliObj(c);
                }}
                onClear={() => {
                  setCliId(null);
                  setCliObj(null);
                }}
              />
            </div>
            <div>
              <Label className="text-xs">Contrato</Label>
              <select
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                value={contratoId}
                onChange={(e) => setContratoId(e.target.value)}
              >
                <option value="">Todos</option>
                {contratos.map((ctr) => (
                  <option key={ctr.id} value={ctr.id}>
                    {ctr.numero} — {ctr.representada_nome}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <Label className="text-xs">Situação / Status</Label>
              <Input
                placeholder="Ex.: FECHADO, AUTORIZADA..."
                value={situacao}
                onChange={(e) => setSituacao(e.target.value)}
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
          </div>
          <div className="mt-3 flex justify-end">
            <Button size="sm" variant="outline" onClick={() => void gerarVisualizacao()} disabled={loading}>
              <RefreshCw className={`mr-1.5 h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Aplicar Filtros
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Resultado do Relatório */}
      {relatorio && (
        <Card>
          <CardHeader className="pb-3">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <CardTitle className="text-base">{tituloSimples(relatorio.titulo)}</CardTitle>
                <CardDescription>{tituloSimples(relatorio.subtitulo)}</CardDescription>
              </div>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => void handleExportar('pdf')}
                  disabled={exportando !== null}
                >
                  <Download className="mr-1 h-3.5 w-3.5" />
                  PDF
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => void handleExportar('xlsx')}
                  disabled={exportando !== null}
                >
                  <Download className="mr-1 h-3.5 w-3.5" />
                  XLSX
                </Button>
              </div>
            </div>

            {/* Cards de resumo do relatório */}
            <div className="mt-3 grid grid-cols-2 gap-2 md:grid-cols-3 lg:grid-cols-6">
              {Object.entries(relatorio.resumo).map(([k, v]) => (
                <div key={k} className="rounded border bg-muted/20 p-2">
                  <div className="text-[11px] text-muted-foreground capitalize">
                    {k.replace(/_/g, ' ')}
                  </div>
                  <div className="text-sm font-semibold">{String(v)}</div>
                </div>
              ))}
            </div>
          </CardHeader>

          <CardContent className="space-y-4">
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    {relatorio.colunas.map((col) => (
                      <TableHead key={col.key}>{col.label}</TableHead>
                    ))}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {loading ? (
                    <TableRow>
                      <TableCell
                        colSpan={relatorio.colunas.length}
                        className="text-center text-sm text-muted-foreground py-8"
                      >
                        Gerando relatório…
                      </TableCell>
                    </TableRow>
                  ) : relatorio.linhas.length === 0 ? (
                    <TableRow>
                      <TableCell
                        colSpan={relatorio.colunas.length}
                        className="text-center text-sm text-muted-foreground py-8"
                      >
                        Nenhum registro encontrado para os filtros selecionados.
                      </TableCell>
                    </TableRow>
                  ) : (
                    relatorio.linhas.map((ln, idx) => (
                      <TableRow key={idx}>
                        {relatorio.colunas.map((col) => (
                          <TableCell key={col.key} className="text-xs">
                            {String(ln[col.key] ?? '—')}
                          </TableCell>
                        ))}
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </div>

            {relatorio.grupos && relatorio.grupos.length > 0 && (
              <div className="space-y-2 border-t pt-3">
                <div className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Agrupamentos Consolidados
                </div>
                <div className="grid grid-cols-1 gap-2 md:grid-cols-3">
                  {relatorio.grupos.map((g, i) => (
                    <div key={i} className="rounded border p-2.5 text-xs space-y-0.5">
                      {Object.entries(g).map(([gk, gv]) => (
                        <div key={gk}>
                          <span className="text-muted-foreground capitalize">
                            {gk.replace(/_/g, ' ')}:
                          </span>{' '}
                          <span className="font-medium">{String(gv)}</span>
                        </div>
                      ))}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </ReportShell>
  );
}
