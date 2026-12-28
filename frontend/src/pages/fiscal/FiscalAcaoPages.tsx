import { useEffect, useState } from 'react';
import {
  useLocation,
  useNavigate,
  useParams,
  useSearchParams,
} from 'react-router-dom';
import { toast } from 'sonner';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { FiscalAdjustmentSecao, FiscalHistoricoSecao } from '@/components/fiscal/FiscalAdjustmentModal';
import { GerarContasPagarNfeEntradaSecao } from '@/components/fiscal/GerarContasPagarNfeEntradaModal';
import { NFeCancelamentoSecao } from '@/components/fiscal/NFeCancelamentoModal';
import { NFeGerarDevolucaoCompraSecao } from '@/components/fiscal/NFeGerarDevolucaoCompraModal';
import { NFeInutilizacaoPanel } from '@/components/fiscal/NFeInutilizacaoModal';
import { ResolverDivergenciaSecao } from '@/components/fiscal/ResolverDivergenciaModal';
import { nfeEntradaConferenciaService } from '@/services/api/nfeEntradaConferencia';
import { apiErrorMessage } from '@/services/api/config';
import type { ItemConferenciaNFeEntrada } from '@/types';

/**
 * Fase 3 do redesenho fiscal: os 7 antigos modais do Fiscal viram
 * páginas dedicadas (sem janela sobreposta em nenhum fluxo fiscal):
 * cancelamento, inutilização, reabrir conferência (rota já existente),
 * gerar contas a pagar da entrada, devolução de compra, ajuste fiscal
 * (com histórico) e resolver divergência. Cada página reaproveita a
 * seção/formulário existente e volta para a origem (`state.voltar`).
 */

function useVoltar(padrao: string) {
  const location = useLocation();
  const voltarState = (location.state as { voltar?: unknown } | null)?.voltar;
  return typeof voltarState === 'string' && voltarState.startsWith('/')
    ? voltarState
    : padrao;
}

function CabecalhoAcao({
  titulo,
  descricao,
  voltar,
  mostrarTitulo = false,
}: {
  titulo: string;
  descricao: string;
  voltar: string;
  // A maioria das seções reaproveitadas já traz título e botão Voltar
  // próprios; o cabeçalho da página só mostra o título quando a seção
  // não tem um (inutilização), para não duplicar na tela.
  mostrarTitulo?: boolean;
}) {
  const navigate = useNavigate();
  if (!mostrarTitulo) {
    return (
      <div className="mb-2">
        <button
          type="button"
          className="text-[13.5px] font-semibold text-nexus-petrol"
          onClick={() => navigate(voltar)}
        >
          ‹ Voltar
        </button>
      </div>
    );
  }
  return (
    <div className="mb-4">
      <button
        type="button"
        className="text-[13.5px] font-semibold text-nexus-petrol"
        onClick={() => navigate(voltar)}
      >
        ‹ Voltar
      </button>
      <h1 className="nexus-heading-xl mt-2">{titulo}</h1>
      <p className="mt-1.5 max-w-[880px] text-[15.5px] text-muted-foreground">
        {descricao}
      </p>
    </div>
  );
}

/** Cancelar nota fiscal de venda (NF-e) — página dedicada. */
export function NFeSaidaCancelarPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const nfeId = Number(id);
  const voltar = useVoltar(`/nfe-saida/${nfeId}`);
  if (!Number.isInteger(nfeId) || nfeId <= 0) {
    return (
      <ErrorState
        title="Nota inválida"
        message="Identificador de nota fiscal de venda inválido."
        onRetry={() => navigate('/nfe-saida')}
      />
    );
  }
  return (
    <div>
      <CabecalhoAcao
        titulo="Cancelar nota fiscal de venda (NF-e)"
        descricao="Confira o resumo, informe a justificativa e confirme. O cancelamento só é transmitido depois da sua confirmação nesta página."
        voltar={voltar}
      />
      <NFeCancelamentoSecao
        open
        nfeId={nfeId}
        onClose={() => navigate(voltar)}
        onCancelada={() => {
          toast.success('Nota cancelada.');
          navigate(voltar);
        }}
      />
    </div>
  );
}

/** Cancelar entrada própria (devolução emitida) — página dedicada. */
export function EntradaPropriaCancelarPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const nfeId = Number(id);
  const voltar = useVoltar('/nfe-entrada');
  if (!Number.isInteger(nfeId) || nfeId <= 0) {
    return (
      <ErrorState
        title="Entrada inválida"
        message="Identificador de entrada própria inválido."
        onRetry={() => navigate('/nfe-entrada')}
      />
    );
  }
  return (
    <div>
      <CabecalhoAcao
        titulo="Cancelar entrada própria"
        descricao="Confira o resumo, informe a justificativa e confirme."
        voltar={voltar}
      />
      <NFeCancelamentoSecao
        open
        endpointBase="nf-entradas"
        nfeId={nfeId}
        onClose={() => navigate(voltar)}
        onCancelada={() => {
          toast.success('Entrada cancelada.');
          navigate(voltar);
        }}
      />
    </div>
  );
}

/** Inutilizar numeração a partir de uma nota de venda — página dedicada. */
export function NFeSaidaInutilizarPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const nfeId = Number(id);
  const voltar = useVoltar(`/nfe-saida/${nfeId}`);
  if (!Number.isInteger(nfeId) || nfeId <= 0) {
    return (
      <ErrorState
        title="Nota inválida"
        message="Identificador de nota fiscal de venda inválido."
        onRetry={() => navigate('/nfe-saida')}
      />
    );
  }
  return (
    <div>
      <CabecalhoAcao
        titulo="Inutilizar numeração"
        mostrarTitulo
        descricao="Numeração que não será usada precisa ser inutilizada na Secretaria da Fazenda. Confira série e faixa antes de confirmar."
        voltar={voltar}
      />
      <NFeInutilizacaoPanel
        mode="nfe"
        nfeId={nfeId}
        onClose={() => navigate(voltar)}
        onInutilizada={() => {
          toast.success('Numeração inutilizada.');
          navigate(voltar);
        }}
      />
    </div>
  );
}

/** Inutilizar numeração a partir de uma entrada própria — página dedicada. */
export function EntradaPropriaInutilizarPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const nfeId = Number(id);
  const voltar = useVoltar('/nfe-entrada');
  if (!Number.isInteger(nfeId) || nfeId <= 0) {
    return (
      <ErrorState
        title="Entrada inválida"
        message="Identificador de entrada própria inválido."
        onRetry={() => navigate('/nfe-entrada')}
      />
    );
  }
  return (
    <div>
      <CabecalhoAcao
        titulo="Inutilizar numeração"
        mostrarTitulo
        descricao="Confira série e faixa antes de confirmar."
        voltar={voltar}
      />
      <NFeInutilizacaoPanel
        mode="nfe"
        endpointBase="nf-entradas"
        nfeId={nfeId}
        onClose={() => navigate(voltar)}
        onInutilizada={() => {
          toast.success('Numeração inutilizada.');
          navigate(voltar);
        }}
      />
    </div>
  );
}

/** Inutilizar numeração pela configuração da empresa — página dedicada. */
export function InutilizarNumeracaoPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const configuracaoId = Number(searchParams.get('configuracao'));
  const voltar = useVoltar('/fiscal/painel');
  if (!Number.isInteger(configuracaoId) || configuracaoId <= 0) {
    return (
      <ErrorState
        title="Configuração não informada"
        message="Abra esta página a partir da numeração da empresa."
        onRetry={() => navigate('/empresas')}
      />
    );
  }
  return (
    <div>
      <CabecalhoAcao
        titulo="Inutilizar numeração"
        mostrarTitulo
        descricao="Confira empresa, série e faixa antes de confirmar."
        voltar={voltar}
      />
      <NFeInutilizacaoPanel
        mode="config"
        configuracaoId={configuracaoId}
        onClose={() => navigate(voltar)}
        onInutilizada={() => {
          toast.success('Numeração inutilizada.');
          navigate(voltar);
        }}
      />
    </div>
  );
}

/** Gerar contas a pagar da nota de compra — página dedicada. */
export function GerarContasPagarEntradaPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const nfId = Number(id);
  const voltar = useVoltar(`/nfe-entrada/${nfId}/conferencia`);
  if (!Number.isInteger(nfId) || nfId <= 0) {
    return (
      <ErrorState
        title="Nota inválida"
        message="Identificador de nota de compra inválido."
        onRetry={() => navigate('/nfe-entrada-historica-importada')}
      />
    );
  }
  return (
    <div>
      <CabecalhoAcao
        titulo="Gerar contas a pagar"
        descricao="Parcelas da nota de compra viram títulos a pagar. Confira valores e vencimentos antes de gerar."
        voltar={voltar}
      />
      <GerarContasPagarNfeEntradaSecao
        open
        nfeEntradaId={nfId}
        onClose={() => navigate(voltar)}
        onGenerated={({ titulo }) => {
          toast.success('Contas a pagar geradas com sucesso.');
          if (titulo?.id) {
            navigate(`/financeiro/contas-pagar?titulo=${titulo.id}`);
          } else {
            navigate(voltar);
          }
        }}
      />
    </div>
  );
}

/** Devolução de compra ao fornecedor — página dedicada. */
export function DevolucaoCompraPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const nfId = Number(id);
  const voltar = useVoltar(`/nfe-entrada/${nfId}/conferencia`);
  const [itens, setItens] = useState<ItemConferenciaNFeEntrada[] | null>(null);
  const [erro, setErro] = useState('');

  useEffect(() => {
    if (!Number.isInteger(nfId) || nfId <= 0) return;
    let ativo = true;
    nfeEntradaConferenciaService
      .get(nfId)
      .then((conferencia) => {
        if (ativo) setItens(conferencia.itens ?? []);
      })
      .catch((e) => {
        if (ativo) setErro(apiErrorMessage(e, { fallback: 'Não foi possível carregar a conferência.' }));
      });
    return () => {
      ativo = false;
    };
  }, [nfId]);

  if (!Number.isInteger(nfId) || nfId <= 0) {
    return (
      <ErrorState
        title="Nota inválida"
        message="Identificador de nota de compra inválido."
        onRetry={() => navigate('/nfe-entrada-historica-importada')}
      />
    );
  }
  return (
    <div>
      <CabecalhoAcao
        titulo="Devolução de compra"
        mostrarTitulo
        descricao="Escolha os itens e o motivo. É criado um rascunho de nota de devolução; nada é emitido sem você conferir."
        voltar={voltar}
      />
      {erro ? (
        <ErrorState title="Conferência não carregada" message={erro} onRetry={() => navigate(voltar)} />
      ) : itens === null ? (
        <LoadingState variant="page" message="Carregando itens da conferência…" />
      ) : (
        <NFeGerarDevolucaoCompraSecao
          open
          nfeHistoricaId={nfId}
          itensConferencia={itens}
          onClose={() => navigate(voltar)}
          onSuccess={(resultado) => {
            toast.success(
              `Rascunho ${resultado.numero} criado (R$ ${resultado.valor_total}).`,
            );
            navigate(`/nfe-saida/${resultado.nf_saida_id}/conferencia`);
          }}
        />
      )}
    </div>
  );
}

/** Ajuste fiscal do item da conferência — página dedicada. */
export function AjusteFiscalItemPage() {
  const { id, itemId } = useParams();
  const navigate = useNavigate();
  const nfId = Number(id);
  const itemAlvo = Number(itemId);
  const voltar = useVoltar(`/nfe-entrada/${nfId}/conferencia`);
  if (!Number.isInteger(nfId) || nfId <= 0 || !Number.isInteger(itemAlvo) || itemAlvo <= 0) {
    return (
      <ErrorState
        title="Item inválido"
        message="Identificador de item inválido."
        onRetry={() => navigate('/nfe-entrada-historica-importada')}
      />
    );
  }
  return (
    <div>
      <CabecalhoAcao
        titulo="Ajuste fiscal do item"
        descricao="Corrija a classificação fiscal do item com motivo registrado. O ajuste fica no histórico do item."
        voltar={voltar}
      />
      <FiscalAdjustmentSecao
        open
        itemId={itemAlvo}
        numeroItem={itemAlvo}
        onOpenChange={(aberto) => {
          if (!aberto) navigate(voltar);
        }}
        onApplied={() => {
          toast.success('Ajuste fiscal aplicado.');
          navigate(voltar);
        }}
      />
    </div>
  );
}

/** Histórico de ajustes fiscais do item — página dedicada. */
export function HistoricoFiscalItemPage() {
  const { id, itemId } = useParams();
  const navigate = useNavigate();
  const nfId = Number(id);
  const itemAlvo = Number(itemId);
  const voltar = useVoltar(`/nfe-entrada/${nfId}/conferencia`);
  if (!Number.isInteger(nfId) || nfId <= 0 || !Number.isInteger(itemAlvo) || itemAlvo <= 0) {
    return (
      <ErrorState
        title="Item inválido"
        message="Identificador de item inválido."
        onRetry={() => navigate('/nfe-entrada-historica-importada')}
      />
    );
  }
  return (
    <div>
      <CabecalhoAcao
        titulo="Histórico de ajustes fiscais"
        descricao="Quem ajustou o quê neste item, com motivo."
        voltar={voltar}
      />
      <FiscalHistoricoSecao
        open
        itemId={itemAlvo}
        numeroItem={itemAlvo}
        onOpenChange={(aberto) => {
          if (!aberto) navigate(voltar);
        }}
      />
    </div>
  );
}

/** Resolver divergência da conferência — página dedicada. */
export function ResolverDivergenciaPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const nfId = Number(id);
  const voltar = useVoltar(`/nfe-entrada/${nfId}/conferencia`);
  const estado = location.state as
    | { titulo?: unknown; descricao?: unknown; chave?: unknown }
    | null;
  const [salvando, setSalvando] = useState(false);
  const [descricaoDerivada, setDescricaoDerivada] = useState('');

  const titulo =
    typeof estado?.titulo === 'string' && estado.titulo
      ? estado.titulo
      : 'Divergência da conferência';
  const descricao =
    typeof estado?.descricao === 'string' && estado.descricao
      ? estado.descricao
      : descricaoDerivada;

  useEffect(() => {
    if (descricao || !Number.isInteger(nfId) || nfId <= 0) return;
    let ativo = true;
    nfeEntradaConferenciaService
      .get(nfId)
      .then((conferencia) => {
        if (!ativo) return;
        const divergencias = (conferencia.itens ?? []).flatMap(
          (item) => item.divergencias ?? [],
        );
        setDescricaoDerivada(
          divergencias.length
            ? divergencias.join(' · ')
            : 'Confira as divergências na conferência antes de aceitar.',
        );
      })
      .catch(() => {
        if (ativo) setDescricaoDerivada('Confira a conferência antes de aceitar.');
      });
    return () => {
      ativo = false;
    };
  }, [descricao, nfId]);

  if (!Number.isInteger(nfId) || nfId <= 0) {
    return (
      <ErrorState
        title="Nota inválida"
        message="Identificador de nota de compra inválido."
        onRetry={() => navigate('/nfe-entrada-historica-importada')}
      />
    );
  }

  const confirmar = async (registroAuditavel: string) => {
    setSalvando(true);
    try {
      const conferencia = await nfeEntradaConferenciaService.get(nfId);
      const anterior = (conferencia.observacao_divergencias || '').trim();
      await nfeEntradaConferenciaService.salvar(nfId, {
        divergencias_aceitas: true,
        observacao_divergencias: anterior
          ? `${anterior}\n${registroAuditavel}`
          : registroAuditavel,
      });
      toast.success('Divergência resolvida e registrada no histórico.');
      navigate(voltar);
    } catch (e) {
      toast.error(
        apiErrorMessage(e) || 'Não foi possível registrar a aceitação da divergência.',
      );
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div>
      <CabecalhoAcao
        titulo="Resolver divergência"
        descricao="Aceitar a divergência exige motivo curto e fica registrado no histórico da conferência."
        voltar={voltar}
      />
      <ResolverDivergenciaSecao
        divergencia={{
          chave: typeof estado?.chave === 'string' ? estado.chave : `nf-${nfId}`,
          titulo,
          descricao: descricao || 'Carregando divergência…',
        }}
        salvando={salvando}
        onClose={() => navigate(voltar)}
        onConfirmar={confirmar}
      />
    </div>
  );
}
