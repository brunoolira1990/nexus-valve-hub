import { useEffect, useState, type ReactNode } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { FormShell } from '@/components/layout/FormShell';
import { Badge } from '@/components/nexus';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { formatMoneyBRL } from '@/lib/numberFields';
import { nfeSaidasService } from '@/services/api/fiscal';
import { nfeEntradaConferenciaService } from '@/services/api/nfeEntradaConferencia';
import { apiErrorMessage } from '@/services/api/config';
import type { ItemConferenciaNFeEntrada, ItemNFe, NFeEntradaConferencia, NFeSaida } from '@/types';

function Secao({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section aria-label={titulo} className="nexus-card p-5 sm:p-6">
      <h2 className="font-display text-[17px] font-semibold text-nexus-petrol">{titulo}</h2>
      <div className="mt-4">{children}</div>
    </section>
  );
}

function Grade({ campos }: { campos: Array<[string, ReactNode]> }) {
  const visiveis = campos.filter(([, valor]) => valor !== null && valor !== undefined && valor !== '');
  return (
    <dl className="grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2 lg:grid-cols-3">
      {visiveis.map(([rotulo, valor]) => (
        <div key={rotulo}>
          <dt className="text-[13px] font-semibold text-muted-foreground">{rotulo}</dt>
          <dd className="mt-0.5 break-words text-sm font-medium text-foreground">{valor}</dd>
        </div>
      ))}
    </dl>
  );
}

function numero(valor: number | string | undefined | null): string | undefined {
  if (valor === null || valor === undefined || valor === '') return undefined;
  const n = Number(valor);
  return Number.isFinite(n) ? n.toLocaleString('pt-BR', { maximumFractionDigits: 4 }) : String(valor);
}

/**
 * Item da NF-e de saída em página própria
 * (/nfe-saida/:id/itens/:itemId), com breadcrumb Fiscal › NF-e Saída ›
 * Item da NF-e. Leitura do item; a edição continua na conferência.
 */
export function NFeSaidaItemPage() {
  const { id, itemId } = useParams();
  const navigate = useNavigate();
  const nfeId = Number(id);
  const itemAlvo = Number(itemId);
  const [nfe, setNfe] = useState<NFeSaida | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    if (!Number.isInteger(nfeId) || nfeId <= 0 || !Number.isInteger(itemAlvo) || itemAlvo <= 0) {
      setError('Item de NF-e inválido.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    void nfeSaidasService
      .getById(nfeId)
      .then((data) => {
        if (active) setNfe(data);
      })
      .catch((err) => {
        if (active) setError(apiErrorMessage(err, { fallback: 'Não foi possível carregar a NF-e de saída.' }));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [nfeId, itemAlvo]);

  if (loading) return <LoadingState variant="page" message="Carregando item da NF-e…" />;
  const item: ItemNFe | undefined = nfe?.itens?.find((candidato) => candidato.id === itemAlvo);
  if (error || !nfe || !item) {
    return (
      <ErrorState
        title="Item não carregado"
        message={error ?? 'Item não encontrado nesta NF-e de saída.'}
        onRetry={() => navigate(`/nfe-saida/${nfeId}/conferencia`)}
      />
    );
  }

  const impostos = Object.entries(item.impostos_json || {}).filter(
    ([, valor]) => valor !== null && valor !== undefined && typeof valor !== 'object',
  );

  return (
    <FormShell
      titulo={`Item ${item.numero_item ?? item.id} da NF-e ${nfe.numero}`}
      subtitulo={item.produto_nome || item.descricao_xml || 'Item da NF-e de saída'}
      onVoltar={() => navigate(`/nfe-saida/${nfeId}/conferencia`)}
      somenteLeitura
      meta={<Badge variant="neutral">{nfe.status}</Badge>}
    >
      <div className="space-y-4">
        <Secao titulo="Dados do item">
          <Grade
            campos={[
              ['Produto', item.produto_nome],
              ['Descrição no XML', item.descricao_xml],
              ['Quantidade', numero(item.quantidade)],
              ['Unidade', item.unidade],
              ['Valor', formatMoneyBRL(item.valor)],
              ['NCM', item.ncm],
              ['CFOP', item.cfop],
              ['Corrida', item.corrida_numero],
              ['Cliente', nfe.cliente_nome],
              ['NF-e', nfe.numero],
            ]}
          />
        </Secao>
        {impostos.length > 0 ? (
          <Secao titulo="Impostos do item">
            <Grade campos={impostos.map(([chave, valor]) => [chave, String(valor)])} />
          </Secao>
        ) : null}
        <p className="text-sm text-muted-foreground">
          Para alterar o item, volte à{' '}
          <Link to={`/nfe-saida/${nfeId}/conferencia`} className="font-semibold text-nexus-orange-strong hover:underline">
            conferência da NF-e
          </Link>
          .
        </p>
      </div>
    </FormShell>
  );
}

/**
 * Item da conferência de entrada em página própria
 * (/nfe-entrada/:id/itens/:itemId), com breadcrumb Fiscal › NF-e Entrada
 * (base) › Item da conferência. Leitura; decisões continuam na conferência.
 */
export function NFeEntradaItemPage() {
  const { id, itemId } = useParams();
  const navigate = useNavigate();
  const nfId = Number(id);
  const itemAlvo = Number(itemId);
  const [conferencia, setConferencia] = useState<NFeEntradaConferencia | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    if (!Number.isInteger(nfId) || nfId <= 0 || !Number.isInteger(itemAlvo) || itemAlvo <= 0) {
      setError('Item de conferência inválido.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    void nfeEntradaConferenciaService
      .get(nfId)
      .then((data) => {
        if (active) setConferencia(data);
      })
      .catch((err) => {
        if (active) setError(apiErrorMessage(err, { fallback: 'Não foi possível carregar a conferência de entrada.' }));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [nfId, itemAlvo]);

  if (loading) return <LoadingState variant="page" message="Carregando item da conferência…" />;
  const itens = conferencia?.itens ?? [];
  const indice = itens.findIndex((candidato) => candidato.id === itemAlvo);
  const item: ItemConferenciaNFeEntrada | undefined = indice >= 0 ? itens[indice] : undefined;
  if (error || !conferencia || !item) {
    return (
      <ErrorState
        title="Item não carregado"
        message={error ?? 'Item não encontrado nesta conferência de entrada.'}
        onRetry={() => navigate(`/nfe-entrada/${nfId}/conferencia`)}
      />
    );
  }

  return (
    <FormShell
      titulo={`Item ${indice + 1} da NF-e ${conferencia.numero}`}
      subtitulo={item.dados_nf?.descricao_fornecedor || item.descricao_xml || 'Item da conferência de entrada'}
      onVoltar={() => navigate(`/nfe-entrada/${nfId}/conferencia`)}
      somenteLeitura
      meta={<Badge variant="neutral">{item.status}</Badge>}
    >
      <div className="space-y-4">
        <Secao titulo="Dados do item na NF-e">
          <Grade
            campos={[
              ['Código do fornecedor', item.dados_nf?.codigo_fornecedor],
              ['Descrição do fornecedor', item.dados_nf?.descricao_fornecedor],
              ['Descrição no XML', item.descricao_xml],
              ['Quantidade', numero(item.quantidade_nf)],
              ['Unidade', item.unidade_nf],
              ['Valor unitário', formatMoneyBRL(item.valor_unitario_nf)],
              ['Valor total', formatMoneyBRL(item.valor_total_nf)],
              ['NCM', item.dados_nf?.ncm],
              ['CFOP', item.dados_nf?.cfop],
              ['Fornecedor', conferencia.fornecedor_nome],
              ['NF-e', `${conferencia.numero}${conferencia.serie ? `/${conferencia.serie}` : ''}`],
            ]}
          />
        </Secao>
        <Secao titulo="Conferência do item">
          <Grade
            campos={[
              ['Status', item.status],
              ['Produto vinculado', item.produto_nome],
              ['Produto sugerido', item.produto_sugerido?.descricao],
              ['Pedido de compra', item.pedido_numero],
              ['Corrida', item.corrida],
              ['Lote', item.lote],
              ['Status fiscal', item.fiscal_status],
              ['Status de estoque', item.estoque_status],
              ['Quantidade de estoque', numero(item.quantidade_estoque_calculada)],
              ['Unidade de estoque', item.unidade_estoque_calculada],
              ['Motivo ignorado', item.motivo_ignorado],
              ['Observação', item.observacao],
            ]}
          />
          {(item.divergencias?.length ?? 0) > 0 ? (
            <div className="mt-4 rounded-[10px] border border-warning/40 bg-warning-soft px-3.5 py-2.5 text-sm text-warning-soft-foreground">
              <p className="font-semibold">Divergências</p>
              <ul className="mt-1 list-disc space-y-0.5 pl-5">
                {item.divergencias?.map((divergencia) => <li key={divergencia}>{divergencia}</li>)}
              </ul>
            </div>
          ) : null}
          {(item.alertas?.length ?? 0) > 0 ? (
            <div className="mt-4 rounded-[10px] border border-info/40 bg-info-soft px-3.5 py-2.5 text-sm text-info-soft-foreground">
              <p className="font-semibold">Alertas</p>
              <ul className="mt-1 list-disc space-y-0.5 pl-5">
                {item.alertas?.map((alerta) => <li key={alerta}>{alerta}</li>)}
              </ul>
            </div>
          ) : null}
        </Secao>
        <div className="flex flex-wrap gap-2">
          <Link
            to={`/nfe-entrada/${nfId}/itens/${itemAlvo}/ajuste-fiscal`}
            state={{ voltar: `/nfe-entrada/${nfId}/itens/${itemAlvo}` }}
            className="erp-btn-outline erp-btn-sm inline-flex items-center"
          >
            Ajuste fiscal do item
          </Link>
          <Link
            to={`/nfe-entrada/${nfId}/itens/${itemAlvo}/historico-fiscal`}
            state={{ voltar: `/nfe-entrada/${nfId}/itens/${itemAlvo}` }}
            className="erp-btn-outline erp-btn-sm inline-flex items-center"
          >
            Histórico de ajustes fiscais
          </Link>
        </div>
        <p className="text-sm text-muted-foreground">
          Para decidir o item, volte à{' '}
          <Link to={`/nfe-entrada/${nfId}/conferencia`} className="font-semibold text-nexus-orange-strong hover:underline">
            conferência da nota de entrada
          </Link>
          .
        </p>
      </div>
    </FormShell>
  );
}
