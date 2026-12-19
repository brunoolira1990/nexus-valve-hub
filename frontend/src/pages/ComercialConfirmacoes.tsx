import { useEffect, useState } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { ConfirmationPage } from '@/components/pattern/ConfirmationPage';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { ConfirmacaoRegistroPage } from '@/pages/confirmacao/ConfirmacaoRegistroPage';
import { formatMoneyBr } from '@/lib/numberFormat';
import { propostaRequerRecuperacao } from '@/lib/propostaStatus';
import { apiErrorMessage } from '@/services/api/config';
import { pedidosVendaService, propostasService } from '@/services/api/comercial';
import type { Proposta } from '@/types';

/** Confirmações dedicadas do Comercial (Lote 4). */

export function PropostaExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir proposta"
      confirmLabel="Excluir proposta"
      backPath="/propostas"
      successMessage="Proposta excluída."
      loadErrorFallback="Não foi possível carregar a proposta."
      confirmErrorFallback="Não foi possível excluir a proposta."
      consequences={[
        'A proposta sai da lista de propostas comerciais.',
        'Se houver pedido de venda gerado ou outro vínculo que impeça a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const p = await propostasService.getById(id);
        return {
          titulo: `Proposta ${p.numero}`,
          descricao: (
            <dl className="grid gap-1 sm:grid-cols-3">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Cliente</dt>
                <dd>{p.cliente_nome || p.cliente_avulso_nome || 'Cliente avulso'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Status</dt>
                <dd>{p.status || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Valor total</dt>
                <dd className="tabular-nums">{formatMoneyBr(p.valor_total)}</dd>
              </div>
            </dl>
          ),
        };
      }}
      onConfirm={(id) => propostasService.delete(id)}
    />
  );
}

export function PedidoVendaExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir pedido de venda"
      confirmLabel="Excluir pedido de venda"
      backPath="/pedidos-venda"
      successMessage="Pedido de venda excluído."
      loadErrorFallback="Não foi possível carregar o pedido de venda."
      confirmErrorFallback="Não foi possível excluir o pedido de venda."
      consequences={[
        'O pedido de venda sai da lista de pedidos.',
        'Os itens vinculados na proposta de origem voltam para pendente, se não houver faturamento ou outros efeitos operacionais.',
        'Se houver faturamento, NF-e ou alocações que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const p = await pedidosVendaService.getById(id);
        return {
          titulo: `Pedido de venda ${p.numero || `#${p.id}`}`,
          descricao: (
            <dl className="grid gap-1 sm:grid-cols-3">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Cliente</dt>
                <dd>{p.cliente_nome || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Status</dt>
                <dd>{p.status || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Valor total</dt>
                <dd className="tabular-nums">{formatMoneyBr(p.valor_total ?? 0)}</dd>
              </div>
            </dl>
          ),
        };
      }}
      onConfirm={(id) => pedidosVendaService.delete(id)}
    />
  );
}

/**
 * Conversão proposta → pedido a partir da lista, em página dedicada.
 * A geração parcial (seleção de itens) continua na aba "Pedido & Venda"
 * do detalhe da proposta, em seção dedicada.
 */
export function PropostaConverterPedidoPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const propostaId = Number(id);
  const voltarState = (location.state as { voltar?: unknown } | null)?.voltar;
  const voltar =
    typeof voltarState === 'string' && voltarState.startsWith('/') ? voltarState : '/propostas';

  const [proposta, setProposta] = useState<Proposta | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [convertendo, setConvertendo] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    if (!Number.isFinite(propostaId) || propostaId <= 0) {
      setLoadError('Proposta inválida para conversão. Recarregue a lista.');
      setLoading(false);
      return;
    }
    setLoading(true);
    void propostasService
      .getById(propostaId)
      .then((p) => {
        if (active) setProposta(p);
      })
      .catch((e) => {
        if (active) {
          setLoadError(apiErrorMessage(e, { fallback: 'Não foi possível carregar a proposta.' }));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [propostaId]);

  const converter = async () => {
    if (!proposta) return;
    if (propostaRequerRecuperacao(proposta)) {
      navigate(`/propostas/${proposta.id}`);
      return;
    }
    setConvertendo(true);
    setErro(null);
    try {
      const r = await propostasService.convertToPedido(proposta.id);
      toast.success(
        r.ja_existia
          ? `Proposta já convertida no pedido de venda ${r.numero}.`
          : `Pedido de venda ${r.numero} criado com ${r.itens_criados} item(ns).`,
        r.pedido_id
          ? {
              action: {
                label: 'Abrir pedido de venda',
                onClick: () => navigate(`/pedidos-venda/${r.pedido_id}`),
              },
            }
          : undefined,
      );
      navigate(voltar);
    } catch (e) {
      setErro(
        apiErrorMessage(e, {
          fallback: 'Não foi possível converter a proposta em pedido de venda.',
        }),
      );
    } finally {
      setConvertendo(false);
    }
  };

  if (loading) return <LoadingState variant="page" message="Carregando proposta…" />;
  if (loadError || !proposta) {
    return (
      <ErrorState
        title="Proposta não carregada"
        message={loadError ?? 'Proposta não encontrada.'}
        onRetry={() => navigate(voltar)}
      />
    );
  }

  const requerRecuperacao = propostaRequerRecuperacao(proposta);
  return (
    <ConfirmationPage
      title="Converter proposta em pedido de venda"
      description="Confira a proposta antes de gerar o pedido de venda."
      recordTitle={`Proposta ${proposta.numero}`}
      recordDescription={
        <dl className="grid gap-1 sm:grid-cols-3">
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide">Cliente</dt>
            <dd>{proposta.cliente_nome || proposta.cliente_avulso_nome || 'Cliente avulso'}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide">Status</dt>
            <dd>{proposta.status || '—'}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide">Valor total</dt>
            <dd className="tabular-nums">{formatMoneyBr(proposta.valor_total)}</dd>
          </div>
        </dl>
      }
      consequences={
        requerRecuperacao
          ? [
              'Esta proposta está cancelada/perdida e precisa ser recuperada no detalhe antes da conversão.',
            ]
          : [
              'Um pedido de venda é criado a partir dos itens pendentes desta proposta.',
              'O faturamento e a NF-e são tratados depois, no pedido de venda.',
              'Para gerar pedido parcial, com seleção de itens, use a aba "Pedido & Venda" no detalhe da proposta.',
            ]
      }
      confirmLabel={requerRecuperacao ? 'Abrir proposta para recuperar' : 'Converter em pedido de venda'}
      loading={convertendo}
      error={erro}
      onConfirm={converter}
      onCancel={() => navigate(voltar)}
    />
  );
}
