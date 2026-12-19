import { useEffect, useState } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { ConfirmationPage } from '@/components/pattern/ConfirmationPage';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { NFeEntradaReabrirSecao } from '@/components/fiscal/NFeEntradaReabrirModal';
import { nfeSaidasService } from '@/services/api/fiscal';
import { apiErrorMessage } from '@/services/api/config';
import type { NFeSaida } from '@/types';

/**
 * Confirmações da NF-e em páginas dedicadas (padrão pages/confirmacao/):
 * cada ação que só depende do id da nota sai da seção inline da
 * conferência/detalhe e ganha rota própria, com Voltar para a origem
 * (`state.voltar`) ou para a conferência.
 */

function useNFeSaidaConfirmacao() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const nfeId = Number(id);
  const voltarState = (location.state as { voltar?: unknown } | null)?.voltar;
  const voltar =
    typeof voltarState === 'string' && voltarState.startsWith('/')
      ? voltarState
      : `/nfe-saida/${nfeId}/conferencia`;

  const [nfe, setNfe] = useState<NFeSaida | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    if (!Number.isInteger(nfeId) || nfeId <= 0) {
      setLoadError('NF-e de saída inválida.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError(null);
    void nfeSaidasService
      .getById(nfeId)
      .then((data) => {
        if (active) setNfe(data);
      })
      .catch((err) => {
        if (active) setLoadError(apiErrorMessage(err, { fallback: 'Não foi possível carregar a NF-e de saída.' }));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [nfeId]);

  const executar = async (
    acao: () => Promise<string | void>,
    fallback: string,
  ) => {
    setConfirming(true);
    setConfirmError(null);
    try {
      const destino = await acao();
      navigate(typeof destino === 'string' && destino ? destino : voltar);
    } catch (err) {
      setConfirmError(apiErrorMessage(err, { fallback }));
    } finally {
      setConfirming(false);
    }
  };

  return { nfeId, nfe, loading, loadError, confirming, confirmError, voltar, navigate, executar };
}

function tituloNFe(nfe: NFeSaida): string {
  return `NF-e ${nfe.numero} · ${nfe.cliente_nome || 'cliente não informado'}`;
}

function Base({
  ctx,
  children,
}: {
  ctx: ReturnType<typeof useNFeSaidaConfirmacao>;
  children: (nfe: NFeSaida) => React.ReactNode;
}) {
  if (ctx.loading) return <LoadingState variant="page" message="Carregando NF-e…" />;
  if (ctx.loadError || !ctx.nfe) {
    return (
      <ErrorState
        title="NF-e não carregada"
        message={ctx.loadError ?? 'NF-e de saída não encontrada.'}
        onRetry={() => ctx.navigate(ctx.voltar)}
      />
    );
  }
  return <>{children(ctx.nfe)}</>;
}

export function NFeSaidaGerarEntradaDevolucaoPage() {
  const ctx = useNFeSaidaConfirmacao();
  return (
    <Base ctx={ctx}>
      {(nfe) => (
        <ConfirmationPage
          title="Gerar entrada de devolução"
          description="Será criado um rascunho de NF-e de entrada própria (devolução) a partir desta NF-e de saída."
          recordTitle={tituloNFe(nfe)}
          consequences={['Nenhum evento é transmitido à SEFAZ nesta etapa.']}
          confirmLabel="Gerar entrada de devolução"
          loading={ctx.confirming}
          error={ctx.confirmError}
          onCancel={() => ctx.navigate(ctx.voltar)}
          onConfirm={() =>
            ctx.executar(async () => {
              const res = await nfeSaidasService.gerarEntradaDevolucao(ctx.nfeId);
              if (!res.ok && !res.nf_entrada_id) {
                throw new Error(res.mensagem || res.detail || 'Não foi possível gerar a entrada própria.');
              }
              toast.success(res.mensagem || 'Rascunho de entrada própria criado.');
              return `/nfe-entrada?detalhe=${res.nf_entrada_id}`;
            }, 'Não foi possível gerar a entrada própria.')
          }
        />
      )}
    </Base>
  );
}

export function NFeSaidaAutorizacaoInternaPage() {
  const ctx = useNFeSaidaConfirmacao();
  return (
    <Base ctx={ctx}>
      {(nfe) => (
        <ConfirmationPage
          title="Aplicar autorização interna (simulação)"
          description="Simulação operacional pré-SEFAZ dos efeitos da autorização."
          recordTitle={tituloNFe(nfe)}
          consequences={[
            'Não transmite para a SEFAZ.',
            'Não gera protocolo fiscal real.',
          ]}
          confirmLabel="Aplicar autorização interna"
          loading={ctx.confirming}
          error={ctx.confirmError}
          onCancel={() => ctx.navigate(ctx.voltar)}
          onConfirm={() =>
            ctx.executar(async () => {
              await nfeSaidasService.aplicarEfeitosAutorizacaoInterna(
                ctx.nfeId,
                'Simulação interna dos efeitos da autorização.',
              );
              toast.success('Efeitos de autorização interna aplicados.');
            }, 'Não foi possível aplicar autorização interna.')
          }
        />
      )}
    </Base>
  );
}

export function NFeSaidaEmitirHomologacaoPage() {
  const ctx = useNFeSaidaConfirmacao();
  return (
    <Base ctx={ctx}>
      {(nfe) => (
        <ConfirmationPage
          title="Confirmar emissão em homologação SEFAZ"
          description="Confira cliente, itens e valores antes de transmitir."
          recordTitle={tituloNFe(nfe)}
          consequences={[
            'A NF-e será transmitida ao ambiente de homologação da SEFAZ.',
            'Sem valor fiscal e sem efeito na apuração.',
          ]}
          confirmLabel={ctx.confirming ? 'Transmitindo...' : 'Emitir homologação'}
          loading={ctx.confirming}
          error={ctx.confirmError}
          onCancel={() => ctx.navigate(ctx.voltar)}
          onConfirm={() =>
            ctx.executar(async () => {
              const res = await nfeSaidasService.emitirHomologacao(ctx.nfeId);
              toast.success(res.mensagem || res.nfe?.xmotivo || 'Retorno SEFAZ recebido.');
            }, 'Não foi possível emitir em homologação.')
          }
        />
      )}
    </Base>
  );
}

export function NFeSaidaDescartarRascunhoPage() {
  const ctx = useNFeSaidaConfirmacao();
  const [motivo, setMotivo] = useState('');
  return (
    <Base ctx={ctx}>
      {(nfe) => (
        <ConfirmationPage
          title="Descartar NF-e rascunho"
          description="O rascunho sai da operação e fica apenas para rastreabilidade interna."
          recordTitle={tituloNFe(nfe)}
          consequences={[
            'Nenhum evento será enviado à SEFAZ porque a NF-e não está autorizada.',
          ]}
          justification={{
            label: 'Motivo do descarte',
            value: motivo,
            onChange: setMotivo,
            required: true,
            placeholder: 'Informe o motivo do descarte do rascunho',
          }}
          confirmLabel="Descartar rascunho"
          destructive
          loading={ctx.confirming}
          error={ctx.confirmError}
          onCancel={() => ctx.navigate(ctx.voltar)}
          onConfirm={() =>
            ctx.executar(async () => {
              const res = await nfeSaidasService.descartarRascunho(ctx.nfeId, {
                motivo: motivo.trim(),
              });
              toast.success(res.mensagem || 'NF-e rascunho descartada internamente.');
              return '/nfe-saida';
            }, 'Não foi possível descartar o rascunho.')
          }
        />
      )}
    </Base>
  );
}

export function NFeSaidaExcluirRascunhoPage() {
  const ctx = useNFeSaidaConfirmacao();
  return (
    <Base ctx={ctx}>
      {(nfe) => (
        <ConfirmationPage
          title="Excluir rascunho de NF-e"
          description="O rascunho será excluído."
          recordTitle={tituloNFe(nfe)}
          consequences={[
            'Nenhum evento é transmitido à SEFAZ, pois a NF-e não foi autorizada.',
            'A exclusão não pode ser desfeita.',
          ]}
          confirmLabel={ctx.confirming ? 'Excluindo…' : 'Excluir rascunho'}
          destructive
          loading={ctx.confirming}
          error={ctx.confirmError}
          onCancel={() => ctx.navigate(ctx.voltar)}
          onConfirm={() =>
            ctx.executar(async () => {
              await nfeSaidasService.delete(ctx.nfeId);
              toast.success('Rascunho de NF-e excluído.');
              return '/nfe-saida';
            }, 'Não foi possível excluir o rascunho.')
          }
        />
      )}
    </Base>
  );
}

/**
 * Reabrir conferência de entrada em página dedicada
 * (/nfe-entrada/:id/reabrir): monta a seção de reabertura existente
 * (preview + motivo + confirmação) como página, sem janela sobreposta.
 */
export function NFeEntradaReabrirPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const nfId = Number(id);
  const voltarState = (location.state as { voltar?: unknown } | null)?.voltar;
  const voltar =
    typeof voltarState === 'string' && voltarState.startsWith('/')
      ? voltarState
      : `/nfe-entrada/${nfId}/conferencia`;

  if (!Number.isInteger(nfId) || nfId <= 0) {
    return (
      <ErrorState
        title="NF-e de entrada inválida"
        message="Identificador de NF-e de entrada inválido."
        onRetry={() => navigate('/nfe-entrada-historica-importada')}
      />
    );
  }

  return (
    <NFeEntradaReabrirSecao
      open
      nfeHistoricaId={nfId}
      onOpenChange={(aberto) => {
        if (!aberto) navigate(voltar);
      }}
      onSuccess={() => {
        toast.success('Conferência reaberta para correção.');
      }}
    />
  );
}
