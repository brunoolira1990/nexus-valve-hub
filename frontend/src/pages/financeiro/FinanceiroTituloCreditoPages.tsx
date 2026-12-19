import { useEffect, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import { AbaterDevolucaoPanel } from '@/components/financeiro/AbaterDevolucaoPanel';
import { AplicarCreditoPanel } from '@/components/financeiro/AplicarCreditoPanel';
import { ContaPagarDespesaPanel } from '@/components/financeiro/ContaPagarDespesaPanel';
import { ContaPagarTributoPanel } from '@/components/financeiro/ContaPagarTributoPanel';
import { CreditoAplicarTituloPanel } from '@/components/financeiro/CreditoAplicarTituloPanel';
import { CreditoDetalhePanel } from '@/components/financeiro/CreditoDetalhePanel';
import { CreditoEditarPanel } from '@/components/financeiro/CreditoEditarPanel';
import { CreditoNovoPanel } from '@/components/financeiro/CreditoNovoPanel';
import { CreditoTipoEscolhaPanel } from '@/components/financeiro/CreditoTipoEscolhaPanel';
import { TituloFinanceiroBaixaPanel } from '@/components/financeiro/TituloFinanceiroBaixaPanel';
import { TituloFinanceiroDetalhePanel } from '@/components/financeiro/TituloFinanceiroDetalhePanel';
import { TituloFinanceiroNovoPanel } from '@/components/financeiro/TituloFinanceiroNovoPanel';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import {
  FINANCEIRO_ACTION_LABELS,
  FINANCEIRO_CREDITO_MESSAGES,
  type TituloModo,
} from '@/lib/financeiroUi';
import { apiErrorMessage } from '@/services/api/config';
import {
  financeiroService,
  type CreditoFinanceiro,
  type TituloFinanceiro,
} from '@/services/api/financeiro';

function origemSegura(valor: string | null, padrao: string): string {
  if (valor && (valor.startsWith('/financeiro') || valor.startsWith('/gestao-resultado'))) {
    return valor;
  }
  return padrao;
}

function listaDoModo(modo: TituloModo): string {
  return modo === 'RECEBER' ? '/financeiro/contas-receber' : '/financeiro/contas-pagar';
}

async function carregarTitulo(id: number, tipo: string | null): Promise<TituloFinanceiro> {
  if (tipo === 'RECEBER') return financeiroService.getContaReceber(id);
  if (tipo === 'PAGAR') return financeiroService.getContaPagar(id);
  try {
    return await financeiroService.getContaPagar(id);
  } catch {
    return financeiroService.getContaReceber(id);
  }
}

function useTitulo() {
  const { id } = useParams();
  const [searchParams] = useSearchParams();
  const tituloId = Number(id);
  const tipo = searchParams.get('tipo');
  const [titulo, setTitulo] = useState<TituloFinanceiro | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  useEffect(() => {
    if (!tituloId) {
      setErro('Título inválido.');
      return;
    }
    void carregarTitulo(tituloId, tipo)
      .then(setTitulo)
      .catch((e) => setErro(apiErrorMessage(e, { fallback: 'Não foi possível carregar o título.' })));
  }, [tituloId, tipo]);
  const modo: TituloModo = titulo?.tipo === 'RECEBER' ? 'RECEBER' : 'PAGAR';
  return { tituloId, titulo, erro, modo, searchParams };
}

function useCredito() {
  const { id } = useParams();
  const creditoId = Number(id);
  const [credito, setCredito] = useState<CreditoFinanceiro | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  useEffect(() => {
    if (!creditoId) {
      setErro('Crédito inválido.');
      return;
    }
    void financeiroService
      .getCredito(creditoId)
      .then(setCredito)
      .catch((e) => setErro(apiErrorMessage(e, { fallback: 'Não foi possível carregar o crédito.' })));
  }, [creditoId]);
  return { creditoId, credito, erro };
}

export function TituloDetalhePage() {
  const navigate = useNavigate();
  const { tituloId, titulo, erro, modo, searchParams } = useTitulo();
  if (erro) return <ErrorState message={erro} />;
  if (!titulo) return <LoadingState variant="page" message="Carregando título…" />;
  const origem = origemSegura(searchParams.get('origem'), listaDoModo(modo));
  const qs = `?tipo=${modo}&origem=${encodeURIComponent(origem)}`;
  return (
    <TituloFinanceiroDetalhePanel
      tituloId={tituloId}
      modo={modo}
      open
      onClose={() => navigate(origem)}
      onBaixar={() => navigate(`/financeiro/titulos/${tituloId}/baixar${qs}`)}
      onAplicarCredito={() => navigate(`/financeiro/titulos/${tituloId}/aplicar-credito${qs}`)}
      onAbaterDevolucao={() => navigate(`/financeiro/titulos/${tituloId}/abater-devolucao${qs}`)}
      onUpdated={() => undefined}
      onExcluido={() => navigate(origem)}
    />
  );
}

export function TituloAcaoPage({ acao }: { acao: 'baixar' | 'aplicar-credito' | 'abater-devolucao' }) {
  const navigate = useNavigate();
  const { tituloId, titulo, erro, modo, searchParams } = useTitulo();
  if (erro) return <ErrorState message={erro} />;
  if (!titulo) return <LoadingState variant="page" message="Carregando título…" />;
  const origem = origemSegura(searchParams.get('origem'), listaDoModo(modo));
  const detalhe = `/financeiro/titulos/${tituloId}?tipo=${modo}&origem=${encodeURIComponent(origem)}`;
  const sucesso = (msg: string) => {
    toast.success(msg);
    navigate(detalhe);
  };
  if (acao === 'baixar') {
    return (
      <TituloFinanceiroBaixaPanel open modo={modo} titulo={titulo} onClose={() => navigate(detalhe)} onSuccess={sucesso} />
    );
  }
  if (acao === 'aplicar-credito') {
    return (
      <AplicarCreditoPanel open modo={modo} titulo={titulo} onClose={() => navigate(detalhe)} onSuccess={sucesso} />
    );
  }
  return (
    <AbaterDevolucaoPanel open modo={modo} titulo={titulo} onClose={() => navigate(detalhe)} onSuccess={sucesso} />
  );
}

export function NovoTituloPage({
  variante,
}: {
  variante: 'receber' | 'despesa' | 'tributo' | 'fornecedor';
}) {
  const navigate = useNavigate();
  const voltar = () =>
    navigate(variante === 'receber' ? '/financeiro/contas-receber' : '/financeiro/contas-pagar');
  if (variante === 'receber') {
    return (
      <TituloFinanceiroNovoPanel
        open
        modo="RECEBER"
        onClose={voltar}
        onCreated={() => {
          toast.success('Título criado com sucesso.');
          voltar();
        }}
      />
    );
  }
  if (variante === 'tributo') {
    return (
      <ContaPagarTributoPanel
        open
        onClose={voltar}
        onCreated={() => {
          toast.success('Tributo a pagar registrado com sucesso.');
          voltar();
        }}
      />
    );
  }
  return (
    <ContaPagarDespesaPanel
      open
      tipoLancamento={variante === 'fornecedor' ? 'FORNECEDOR' : 'DESPESA_OPERACIONAL'}
      tituloPanel={variante === 'fornecedor' ? FINANCEIRO_ACTION_LABELS.novaContaPagar : undefined}
      onClose={voltar}
      onCreated={() => {
        toast.success(
          variante === 'fornecedor' ? 'Conta a pagar criada com sucesso.' : 'Despesa registrada com sucesso.',
        );
        voltar();
      }}
    />
  );
}

export function CreditoDetalhePage() {
  const navigate = useNavigate();
  const { creditoId } = useParams();
  return (
    <CreditoDetalhePanel
      creditoId={Number(creditoId)}
      open
      onClose={() => navigate('/financeiro/creditos')}
      onUpdated={() => undefined}
      onAplicar={() => navigate(`/financeiro/creditos/${creditoId}/aplicar`)}
      onEditar={() => navigate(`/financeiro/creditos/${creditoId}/editar`)}
      onExcluido={() => navigate('/financeiro/creditos')}
    />
  );
}

export function CreditoNovoPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const tipoParam = searchParams.get('tipo');
  const tipo = tipoParam === 'CLIENTE' || tipoParam === 'FORNECEDOR' ? tipoParam : null;
  if (!tipo) {
    return (
      <CreditoTipoEscolhaPanel
        open
        onClose={() => navigate('/financeiro/creditos')}
        onEscolher={(t) => setSearchParams({ tipo: t })}
      />
    );
  }
  return (
    <CreditoNovoPanel
      open
      tipo={tipo}
      onClose={() => navigate('/financeiro/creditos/novo')}
      onCreated={() => {
        toast.success(
          tipo === 'CLIENTE'
            ? FINANCEIRO_CREDITO_MESSAGES.creditoClienteSucesso
            : FINANCEIRO_CREDITO_MESSAGES.creditoFornecedorSucesso,
        );
        navigate('/financeiro/creditos');
      }}
    />
  );
}

export function CreditoEditarPage() {
  const navigate = useNavigate();
  const { creditoId, credito, erro } = useCredito();
  if (erro) return <ErrorState message={erro} />;
  if (!credito) return <LoadingState variant="page" message="Carregando crédito…" />;
  const detalhe = `/financeiro/creditos/${creditoId}`;
  return (
    <CreditoEditarPanel
      open
      credito={credito}
      onClose={() => navigate(detalhe)}
      onUpdated={() => navigate(detalhe)}
    />
  );
}

export function CreditoAplicarPage() {
  const navigate = useNavigate();
  const { creditoId, credito, erro } = useCredito();
  if (erro) return <ErrorState message={erro} />;
  if (!credito) return <LoadingState variant="page" message="Carregando crédito…" />;
  const detalhe = `/financeiro/creditos/${creditoId}`;
  return (
    <CreditoAplicarTituloPanel
      open
      credito={credito}
      onClose={() => navigate(detalhe)}
      onSuccess={(msg) => {
        toast.success(msg);
        navigate(detalhe);
      }}
    />
  );
}
