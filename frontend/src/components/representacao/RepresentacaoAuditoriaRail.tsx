import { useEffect, useState } from 'react';
import { History, Loader2 } from 'lucide-react';
import { Badge } from '@/components/nexus';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { auditoriaService, type RegistroAuditoria } from '@/services/api/auditoria';
import { apiErrorMessage, isApiForbidden } from '@/services/api/config';

type ModelNameRepresentacao =
  | 'empresarepresentada'
  | 'contratorepresentacao'
  | 'contratorepresentacaoversao'
  | 'pedidorepresentacao'
  | 'documentofiscalterceiro'
  | 'eventofiscaldocumentoterceiro'
  | 'eventocomercialrepresentacao'
  | 'eventofinanceirooperacaorepresentacao'
  | 'lancamentocomissao'
  | 'fechamentocomissao'
  | 'parametrotributariorepresentacao'
  | 'configuracaonfseempresa'
  | 'nfsecomissao'
  | 'contarecebercomissao';

interface RepresentacaoAuditoriaRailProps {
  modelName: ModelNameRepresentacao;
  objectId: number | null;
  reloadKey?: number;
}

const ACAO_LABELS: Record<string, string> = {
  criar_versao: 'Nova versão criada',
  ativar_versao: 'Versão ativada',
  substituir_versao: 'Versão substituída',
  encerrar_versao: 'Versão encerrada',
  ativar_contrato: 'Contrato ativado',
  adicionar_filial_autorizada: 'Filial autorizada adicionada',
  remover_filial_autorizada: 'Filial autorizada removida',
  enviar_pedido_representacao: 'Pedido enviado à representada',
  confirmar_pedido_representacao: 'Pedido confirmado',
  cancelar_pedido_representacao: 'Pedido cancelado',
  encerrar_pedido_representacao: 'Pedido encerrado',
  importar_xml_terceiro: 'XML de terceiro custodiado',
  download_xml: 'Download auditado de XML original',
  autorizar_excecao_xml: 'Exceção de XML autorizada',
  vincular_pedidos: 'Vínculo de faturamento criado',
  corrigir_vinculos: 'Vínculos de faturamento corrigidos',
  cancelamento_sefaz_110111: 'Cancelamento SEFAZ (110111)',
  vincular_devolucao_fiscal: 'Devolução fiscal vinculada',
  importar_evento_sefaz: 'Evento SEFAZ importado',
  registrar_evento_comercial: 'Evento comercial registrado',
  aprovar_evento_comercial: 'Evento comercial aprovado',
  rejeitar_evento_comercial: 'Evento comercial rejeitado',
  estornar_evento_comercial: 'Evento comercial estornado',
  registrar_liquidacao_parcela: 'Liquidação financeira registrada',
  registrar_inadimplencia_parcela: 'Inadimplência registrada',
  estornar_evento_financeiro: 'Evento financeiro estornado',
  apurar_lancamento_comissao: 'Lançamento de comissão apurado',
  aprovar_revisao_lancamento: 'Revisão manual aprovada',
  criar_fechamento: 'Fechamento criado em prévia',
  atualizar_itens_fechamento: 'Lançamentos sincronizados',
  conferir_fechamento: 'Enviado para conferência',
  aprovar_fechamento: 'Aprovado internamente',
  enviar_fechamento_representada: 'Enviado à representada',
  contestar_fechamento: 'Fechamento contestado',
  fechar_fechamento: 'Fechamento congelado',
  reabrir_fechamento: 'Fechamento reaberto',
  cancelar_fechamento: 'Fechamento cancelado',
  criar_parametro_tributario: 'Parâmetro tributário criado',
  atualizar_parametro_tributario: 'Parâmetro tributário atualizado',
  criar_config_nfse: 'Configuração de NFS-e criada',
  atualizar_config_nfse: 'Configuração de NFS-e atualizada',
  preparar_nfse: 'Rascunho de NFS-e preparado',
  editar_nfse: 'Discriminação/dados da NFS-e editados',
  gerar_rps_nfse: 'RPS/DPS estruturado e custodiado',
  registrar_nfse_externa: 'NFS-e externa registrada',
  cancelar_nfse: 'NFS-e cancelada',
  substituir_nfse: 'NFS-e substituída',
  download_xml_nfse: 'Download auditado de XML da NFS-e',
  gerar_conta_receber_comissao: 'Conta a receber de comissão gerada',
  sincronizar_financeiro_erp: 'Sincronizada com Financeiro ERP (REP_COMISSAO)',
  registrar_baixa_comissao: 'Recebimento de comissão registrado',
  estornar_baixa_comissao: 'Baixa de comissão estornada',
  cancelar_conta_receber_comissao: 'Conta a receber de comissão cancelada',
};

function formatarData(iso: string): string {
  try {
    return new Date(iso).toLocaleString('pt-BR');
  } catch {
    return iso;
  }
}

export function RepresentacaoAuditoriaRail({
  modelName,
  objectId,
  reloadKey = 0,
}: RepresentacaoAuditoriaRailProps) {
  const [registros, setRegistros] = useState<RegistroAuditoria[]>([]);
  const [loading, setLoading] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    if (!objectId) {
      setRegistros([]);
      setErro(null);
      return;
    }
    let cancelled = false;
    (async () => {
      setLoading(true);
      setErro(null);
      try {
        const res = await auditoriaService.historicoObjeto('representacao', modelName, objectId, {
          page: 1,
          page_size: 20,
        });
        if (!cancelled) setRegistros(res.results ?? []);
      } catch (e) {
        if (!cancelled) {
          setErro(
            isApiForbidden(e)
              ? 'Seu perfil não possui acesso ao histórico de auditoria.'
              : apiErrorMessage(e),
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [modelName, objectId, reloadKey]);

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2 text-base">
          <History className="h-4 w-4 text-muted-foreground" />
          Histórico de Auditoria
        </CardTitle>
        <CardDescription>
          Alterações e eventos registrados para este cadastro.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {!objectId ? (
          <p className="text-sm text-muted-foreground">
            Salve o registro primeiro para acompanhar o histórico de alterações.
          </p>
        ) : loading ? (
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" />
            Carregando histórico…
          </div>
        ) : erro ? (
          <p className="text-sm text-muted-foreground">{erro}</p>
        ) : registros.length === 0 ? (
          <p className="text-sm text-muted-foreground">Nenhum evento registrado ainda.</p>
        ) : (
          <ul className="space-y-3">
            {registros.map((reg) => {
              const campos = Object.entries(reg.alteracoes || {}).filter(([k]) => !k.startsWith('_'));
              const labelAcao = reg.acao ? (ACAO_LABELS[reg.acao] ?? reg.acao) : null;
              return (
                <li
                  key={reg.id}
                  className="rounded-md border border-border bg-muted/20 p-2.5 text-xs space-y-1.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <Badge variant={reg.operacao === 'CREATE' ? 'success' : 'neutral'}>
                      {labelAcao ?? (reg.operacao === 'CREATE' ? 'Criação' : 'Atualização')}
                    </Badge>
                    <span className="text-muted-foreground">{formatarData(reg.criado_em)}</span>
                  </div>
                  <div className="text-muted-foreground">
                    Por: <span className="font-medium text-foreground">{reg.ator?.nome || 'Sistema'}</span>
                  </div>
                  {campos.length > 0 && (
                    <div className="space-y-1 pt-1 border-t border-border/60">
                      {campos.slice(0, 6).map(([campo, val]) => (
                        <div key={campo} className="break-words">
                          <span className="font-medium">{campo}:</span>{' '}
                          {'sensivel' in val && val.sensivel ? (
                            <span className="italic text-muted-foreground">campo sensível alterado</span>
                          ) : (
                            <span className="text-muted-foreground">
                              {String((val as { antes?: unknown }).antes ?? '—')} →{' '}
                              <span className="text-foreground">
                                {String((val as { depois?: unknown }).depois ?? '—')}
                              </span>
                            </span>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
