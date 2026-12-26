import { useCallback, useEffect, useState } from 'react';
import {useNavigate, useParams, Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  FileText,
  History,
  Loader2,
  Lock,
  RefreshCw,
  RotateCcw,
  Send,
  XCircle,
} from 'lucide-react';
import { toast } from 'sonner';
import { Badge, NexusButton, NexusCard } from '@/components/nexus';
import { PageHeader } from '@/components/PageHeader';
import {
  InlineConfirmationSection,
  type InlineConfirmation,
} from '@/components/pattern/InlineConfirmationSection';
import { RepresentacaoAuditoriaRail } from '@/components/representacao/RepresentacaoAuditoriaRail';
import { ConciliacaoDemonstrativo } from '@/components/representacao/ConciliacaoDemonstrativo';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { apiErrorMessage } from '@/services/api/config';
import { fechamentosComissaoService } from '@/services/api/representacao';
import type { FechamentoComissao, FechamentoComissaoItem } from '@/types/representacao';

function formatCurrency(val?: string | number | null): string {
  const n = Number(val ?? 0);
  if (Number.isNaN(n)) return 'R$ 0,00';
  return n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

export default function FechamentoComissaoDetalhePage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const fechamentoId = id ? Number(id) : null;

  const [fechamento, setFechamento] = useState<FechamentoComissao | null>(null);
  const [loading, setLoading] = useState(true);
  const [processando, setProcessando] = useState(false);
  const [aba, setAba] = useState<'itens' | 'snapshot' | 'timeline' | 'auditoria'>('itens');
  const [itemMemoria, setItemMemoria] = useState<FechamentoComissaoItem | null>(null);
  const [motivoAcao, setMotivoAcao] = useState('');
  const [auditKey, setAuditKey] = useState(0);
  const [confirmacao, setConfirmacao] = useState<InlineConfirmation | null>(null);

  const carregar = useCallback(async () => {
    if (!fechamentoId) return;
    setLoading(true);
    try {
      const data = await fechamentosComissaoService.getById(fechamentoId);
      setFechamento(data);
      setAuditKey((k) => k + 1);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  }, [fechamentoId]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const executarTransicao = async (
    acao: 'atualizar' | 'conferir' | 'aprovar' | 'enviar' | 'contestar' | 'fechar' | 'reabrir' | 'cancelar',
  ) => {
    if (!fechamento) return;
    if (['contestar', 'reabrir', 'cancelar'].includes(acao) && !motivoAcao.trim()) {
      toast.error('Informe um motivo obrigatório no campo de justificativa antes de prosseguir.');
      return;
    }
    setProcessando(true);
    try {
      if (acao === 'atualizar') {
        const res = await fechamentosComissaoService.atualizarItens(fechamento.id);
        setFechamento(res.fechamento);
        toast.success(`Sincronizado: ${res.novos_itens} novo(s) lançamento(s) incluído(s).`);
      } else if (acao === 'conferir') {
        setFechamento(await fechamentosComissaoService.conferir(fechamento.id, motivoAcao));
        toast.success('Fechamento enviado para conferência.');
      } else if (acao === 'aprovar') {
        setFechamento(await fechamentosComissaoService.aprovar(fechamento.id, motivoAcao));
        toast.success('Fechamento aprovado internamente.');
      } else if (acao === 'enviar') {
        setFechamento(
          await fechamentosComissaoService.enviarRepresentada(fechamento.id, motivoAcao),
        );
        toast.success('Fechamento marcado como enviado à representada.');
      } else if (acao === 'contestar') {
        setFechamento(await fechamentosComissaoService.contestar(fechamento.id, motivoAcao.trim()));
        toast.success('Contestação registrada.');
      } else if (acao === 'fechar') {
        setFechamento(await fechamentosComissaoService.fechar(fechamento.id, motivoAcao));
        toast.success('Fechamento encerrado e travado: não muda mais.');
      } else if (acao === 'reabrir') {
        setFechamento(await fechamentosComissaoService.reabrir(fechamento.id, motivoAcao.trim()));
        toast.success('Fechamento reaberto controladamente (nova versão).');
      } else if (acao === 'cancelar') {
        setFechamento(await fechamentosComissaoService.cancelar(fechamento.id, motivoAcao.trim()));
        toast.success('Fechamento cancelado e lançamentos liberados.');
      }
      setMotivoAcao('');
      setAuditKey((k) => k + 1);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setProcessando(false);
    }
  };

  const pedirConfirmacaoTransicao = (
    acao: 'contestar' | 'fechar' | 'reabrir' | 'cancelar',
  ) => {
    if (['contestar', 'reabrir', 'cancelar'].includes(acao) && !motivoAcao.trim()) {
      toast.error('Informe um motivo obrigatório no campo de justificativa antes de prosseguir.');
      return;
    }
    const textos = {
      contestar: {
        title: 'Contestar fechamento',
        message: 'A contestação é registrada com o motivo informado e o fechamento volta para conferência.',
        confirmLabel: 'Contestar fechamento',
        destructive: false,
      },
      fechar: {
        title: 'Fechar o fechamento (travar os valores)',
        message:
          'Ao fechar, os valores ficam travados. Mudanças futuras no contrato não recalculam este fechamento.',
        confirmLabel: 'Fechar fechamento',
        destructive: false,
      },
      reabrir: {
        title: 'Reabrir fechamento controladamente',
        message: 'O fechamento congelado é reaberto como nova versão, com o motivo registrado em auditoria.',
        confirmLabel: 'Reabrir fechamento',
        destructive: true,
      },
      cancelar: {
        title: 'Cancelar fechamento',
        message: 'O fechamento é cancelado e os lançamentos de comissão são liberados para um novo fechamento.',
        confirmLabel: 'Cancelar fechamento',
        destructive: true,
      },
    } as const;
    setConfirmacao({
      ...textos[acao],
      onConfirm: () => {
        setConfirmacao(null);
        void executarTransicao(acao);
      },
    });
  };

  const handleExportar = async (formato: 'pdf' | 'xlsx') => {
    if (!fechamento) return;
    try {
      const blob =
        formato === 'pdf'
          ? await fechamentosComissaoService.downloadPdf(fechamento.id)
          : await fechamentosComissaoService.downloadXlsx(fechamento.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `fechamento_${fechamento.numero}.${formato}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      toast.success(`Demonstrativo ${formato.toUpperCase()} gerado.`);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12 text-sm text-muted-foreground">
        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
        Carregando fechamento de comissão…
      </div>
    );
  }

  if (!fechamento) {
    return (
      <div className="space-y-4">
        <NexusButton variant="outline" onClick={() => navigate('/representacao/fechamentos')}>
          <ArrowLeft className="mr-2 h-4 w-4" />
          Voltar para Fechamentos
        </NexusButton>
        <p className="text-sm text-muted-foreground">Fechamento não encontrado.</p>
      </div>
    );
  }

  const tomador = fechamento.tomador_nfse_snapshot_json || {};

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Fechamento ${fechamento.numero} (v${fechamento.versao_fechamento})`}
        description={`${fechamento.representada_nome} · Competência ${fechamento.competencia_inicio} a ${fechamento.competencia_fim}`}
        badges={
          <Badge variant={fechamento.esta_congelado ? 'success' : 'info'}>
            {fechamento.status_label}
          </Badge>
        }
        actions={
          <div className="flex flex-wrap gap-2">
            <NexusButton variant="outline" onClick={() => navigate('/representacao/fechamentos')}>
              <ArrowLeft className="mr-1.5 h-4 w-4" />
              Voltar
            </NexusButton>
            <NexusButton variant="outline" onClick={() => handleExportar('pdf')}>
              <FileText className="mr-1.5 h-4 w-4" />
              PDF
            </NexusButton>
            <NexusButton variant="outline" onClick={() => handleExportar('xlsx')}>
              <FileSpreadsheet className="mr-1.5 h-4 w-4" />
              XLSX
            </NexusButton>
          </div>
        }
      />

      {/* Resumo Financeiro e Tomador da NFS-e */}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        <NexusCard className="p-3">
          <div className="text-xs text-muted-foreground">Base Total</div>
          <div className="text-base font-semibold">
            {formatCurrency(fechamento.total_base_calculo)}
          </div>
        </NexusCard>
        <NexusCard className="p-3">
          <div className="text-xs text-muted-foreground">Créditos</div>
          <div className="text-base font-semibold text-success-soft-foreground">
            {formatCurrency(fechamento.total_creditos)}
          </div>
        </NexusCard>
        <NexusCard className="p-3">
          <div className="text-xs text-muted-foreground">Estornos Fiscais</div>
          <div className="text-base font-semibold text-destructive">
            {formatCurrency(fechamento.total_estornos_fiscais)}
          </div>
        </NexusCard>
        <NexusCard className="p-3">
          <div className="text-xs text-muted-foreground">Ajustes Comerciais</div>
          <div className="text-base font-semibold">
            {formatCurrency(fechamento.total_ajustes_comerciais)}
          </div>
        </NexusCard>
        <NexusCard className="p-3">
          <div className="text-xs text-muted-foreground">Valor Líquido Comissão</div>
          <div className="text-lg font-bold text-primary">
            {formatCurrency(fechamento.valor_liquido_comissao)}
          </div>
        </NexusCard>
      </div>

      <NexusCard
        title="Tomador da NFS-e de Comissão (Definido no Contrato)"
        subtitle="Separado do cliente final comprador da mercadoria; congelado junto ao fechamento."
      >
        <div className="grid grid-cols-1 gap-3 text-sm md:grid-cols-3">
          <div>
            <span className="text-xs text-muted-foreground block">Razão Social</span>
            <span className="font-medium">{String(tomador.razao_social || '—')}</span>
          </div>
          <div>
            <span className="text-xs text-muted-foreground block">CNPJ / Modo</span>
            <span className="font-mono text-xs">
              {String(tomador.cnpj || '—')} · {String(tomador.modo || 'REPRESENTADA')}
            </span>
          </div>
          <div>
            <span className="text-xs text-muted-foreground block">Vencimento Previsto</span>
            <span>{fechamento.data_vencimento_prevista || 'Conforme regra de emissão NFS-e'}</span>
          </div>
        </div>
      </NexusCard>

      {/* Fluxo de Status e Ações Controladas */}
      <NexusCard
        title="Fluxo de Conferência, Congelamento e Reabertura"
        subtitle={
          fechamento.esta_congelado
            ? 'Fechamento congelado: alterações futuras em contratos não recalculam este demonstrativo.'
            : 'Execute as transições auditadas de acordo com o estágio do fechamento.'
        }
      >
        <div className="space-y-3">
          <div className="space-y-1">
            <Label htmlFor="motivo-acao-fech">
              Observação ou motivo (obrigatório para Contestar, Reabrir ou Cancelar)
            </Label>
            <Input
              id="motivo-acao-fech"
              placeholder="Descreva o motivo ou observação da transição…"
              value={motivoAcao}
              onChange={(e) => setMotivoAcao(e.target.value)}
            />
          </div>

          <div className="flex flex-wrap gap-2">
            {['PREVIA', 'EM_CONFERENCIA', 'CONTESTADO', 'REABERTO'].includes(fechamento.status) && (
              <NexusButton
                variant="outline"
                disabled={processando}
                onClick={() => executarTransicao('atualizar')}
              >
                <RefreshCw className="mr-1.5 h-4 w-4" />
                Sincronizar Lançamentos
              </NexusButton>
            )}
            {['PREVIA', 'CONTESTADO', 'REABERTO'].includes(fechamento.status) && (
              <NexusButton
                variant="outline"
                disabled={processando}
                onClick={() => executarTransicao('conferir')}
              >
                Enviar p/ Conferência
              </NexusButton>
            )}
            {['PREVIA', 'EM_CONFERENCIA', 'REABERTO'].includes(fechamento.status) && (
              <NexusButton
                variant="secondary"
                disabled={processando}
                onClick={() => executarTransicao('aprovar')}
              >
                <CheckCircle2 className="mr-1.5 h-4 w-4" />
                Aprovar Internamente
              </NexusButton>
            )}
            {['EM_CONFERENCIA', 'APROVADO_INTERNO'].includes(fechamento.status) && (
              <NexusButton
                variant="outline"
                disabled={processando}
                onClick={() => executarTransicao('enviar')}
              >
                <Send className="mr-1.5 h-4 w-4" />
                Enviar à Representada
              </NexusButton>
            )}
            {['EM_CONFERENCIA', 'APROVADO_INTERNO', 'ENVIADO_REPRESENTADA'].includes(
              fechamento.status,
            ) && (
              <>
                <NexusButton
                  variant="warning"
                  disabled={processando}
                  onClick={() => pedirConfirmacaoTransicao('contestar')}
                >
                  <AlertTriangle className="mr-1.5 h-4 w-4" />
                  Contestar
                </NexusButton>
                <NexusButton
                  variant="success"
                  disabled={processando}
                  onClick={() => pedirConfirmacaoTransicao('fechar')}
                >
                  <Lock className="mr-1.5 h-4 w-4" />
                  Fechar (Congelar Snapshot)
                </NexusButton>
              </>
            )}
            {fechamento.status === 'FECHADO' && (
              <NexusButton
                variant="warning"
                disabled={processando}
                onClick={() => pedirConfirmacaoTransicao('reabrir')}
              >
                <RotateCcw className="mr-1.5 h-4 w-4" />
                Reabrir Controladamente
              </NexusButton>
            )}
            {!['FECHADO', 'CANCELADO'].includes(fechamento.status) && (
              <NexusButton
                variant="destructive"
                disabled={processando}
                onClick={() => pedirConfirmacaoTransicao('cancelar')}
              >
                <XCircle className="mr-1.5 h-4 w-4" />
                Cancelar Fechamento
              </NexusButton>
            )}
          </div>
        </div>
      </NexusCard>

      <ConciliacaoDemonstrativo fechamentoId={fechamento.id} />

      <InlineConfirmationSection
        confirmation={confirmacao}
        onCancel={() => setConfirmacao(null)}
      />

      {/* Abas de Detalhamento */}
      <div className="flex flex-wrap gap-2 border-b border-border pb-3">
        <NexusButton
          size="sm"
          variant={aba === 'itens' ? 'default' : 'outline'}
          onClick={() => setAba('itens')}
        >
          Lançamentos & Memória ({fechamento.itens?.length ?? 0})
        </NexusButton>
        <NexusButton
          size="sm"
          variant={aba === 'snapshot' ? 'default' : 'outline'}
          onClick={() => setAba('snapshot')}
        >
          <Download className="mr-1.5 h-3.5 w-3.5" />
          Snapshot Imutável
        </NexusButton>
        <NexusButton
          size="sm"
          variant={aba === 'timeline' ? 'default' : 'outline'}
          onClick={() => setAba('timeline')}
        >
          <History className="mr-1.5 h-3.5 w-3.5" />
          Timeline ({fechamento.eventos?.length ?? 0})
        </NexusButton>
        <NexusButton
          size="sm"
          variant={aba === 'auditoria' ? 'default' : 'outline'}
          onClick={() => setAba('auditoria')}
        >
          Auditoria
        </NexusButton>
      </div>

      {aba === 'itens' && (
        <NexusCard title="Lançamentos Incluídos no Fechamento">
          {(fechamento.itens?.length ?? 0) === 0 ? (
            <p className="text-sm text-muted-foreground">Nenhum item ativo neste fechamento.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left text-xs uppercase text-muted-foreground">
                    <th className="py-2 pr-3">Data</th>
                    <th className="py-2 pr-3">Tipo</th>
                    <th className="py-2 pr-3">NF-e / Pedido</th>
                    <th className="py-2 pr-3">Cliente Comprador</th>
                    <th className="py-2 pr-3 text-right">Base</th>
                    <th className="py-2 pr-3 text-right">Alíq.</th>
                    <th className="py-2 pr-3 text-right">Comissão</th>
                    <th className="py-2 text-right">Memória</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {(fechamento.itens ?? []).map((it) => (
                    <tr key={it.id}>
                      <td className="py-2.5 pr-3 text-xs">{it.competencia_referencia}</td>
                      <td className="py-2.5 pr-3 font-medium">{it.tipo_lancamento_label}</td>
                      <td className="py-2.5 pr-3 text-xs">
                        {it.documento_numero ? `NF ${it.documento_numero}` : '—'}{' '}
                        {it.pedido_numero ? (
                          <>
                            {' · '}
                            {it.pedido_id ? (
                              <Link className="text-primary hover:underline" to={`/representacao/pedidos/${it.pedido_id}`}>
                                {it.pedido_numero}
                              </Link>
                            ) : (
                              it.pedido_numero
                            )}
                          </>
                        ) : (
                          ''
                        )}
                      </td>
                      <td className="py-2.5 pr-3 text-xs">{it.cliente_comprador_nome || '—'}</td>
                      <td className="py-2.5 pr-3 text-right">
                        {formatCurrency(it.valor_base_snapshot)}
                      </td>
                      <td className="py-2.5 pr-3 text-right">{it.aliquota_snapshot}%</td>
                      <td className="py-2.5 pr-3 text-right font-semibold">
                        <span className={it.sinal < 0 ? 'text-destructive' : 'text-success-soft-foreground'}>
                          {formatCurrency(it.valor_comissao_snapshot)}
                        </span>
                      </td>
                      <td className="py-2.5 text-right">
                        <NexusButton
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            setItemMemoria((cur) => (cur?.id === it.id ? null : it))
                          }
                        >
                          Ver Memória
                        </NexusButton>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {itemMemoria && (
            <div className="mt-4 rounded-lg border border-border bg-muted/20 p-3">
              <div className="mb-1 text-xs font-semibold">
                Memória de Cálculo — Lançamento #{itemMemoria.lancamento} ({itemMemoria.chave_idempotencia})
              </div>
              <pre className="max-h-72 overflow-auto text-xs font-mono">
                {JSON.stringify(itemMemoria.memoria_snapshot_json, null, 2)}
              </pre>
            </div>
          )}
        </NexusCard>
      )}

      {aba === 'snapshot' && (
        <NexusCard
          title="Snapshot Congelado do Fechamento"
          subtitle="Gravado no momento do encerramento para garantir imutabilidade histórica."
        >
          {fechamento.snapshot_fechamento_json &&
          Object.keys(fechamento.snapshot_fechamento_json).length > 0 ? (
            <pre className="max-h-96 overflow-auto rounded-md bg-muted/30 p-3 text-xs font-mono">
              {JSON.stringify(fechamento.snapshot_fechamento_json, null, 2)}
            </pre>
          ) : (
            <p className="text-sm text-muted-foreground">
              O demonstrativo travado aparece quando o fechamento for encerrado.
            </p>
          )}
        </NexusCard>
      )}

      {aba === 'timeline' && (
        <NexusCard title="Timeline do Fechamento">
          <ul className="space-y-2 text-xs">
            {(fechamento.eventos ?? []).map((ev) => (
              <li key={ev.id} className="rounded-md border border-border bg-muted/20 p-3">
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="info">{ev.tipo_evento_label}</Badge>
                  <span className="text-muted-foreground">
                    {new Date(ev.criado_em).toLocaleString('pt-BR')} · {ev.ator_nome || 'Sistema'}
                  </span>
                </div>
                <p className="mt-1 font-medium text-foreground">{ev.descricao}</p>
                {ev.motivo && <p className="mt-0.5 text-muted-foreground">Motivo: {ev.motivo}</p>}
              </li>
            ))}
          </ul>
        </NexusCard>
      )}

      {aba === 'auditoria' && (
        <RepresentacaoAuditoriaRail
          modelName="fechamentocomissao"
          objectId={fechamento.id}
          reloadKey={auditKey}
        />
      )}
    </div>
  );
}
