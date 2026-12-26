import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, ShoppingCart } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import api, { apiErrorMessage } from '@/services/api/config';

type LinhaFalta = {
  empresa_id: number;
  empresa_nome: string;
  produto_id: number;
  produto_codigo: string;
  produto_descricao: string;
  unidade: string;
  pedidos_abertos: string;
  estoque_minimo: string;
  saldo_disponivel: string;
  compras_a_caminho: string;
  quantidade_sugerida: string;
  pedidos_venda: { id: number; numero: string; quantidade: string }[];
  pedidos_compra: { id: number; numero: string; fornecedor: string; quantidade: string; previsao: string | null }[];
};

type Resposta = {
  linhas: LinhaFalta[];
  resumo: { produtos_faltando: number; pedidos_abertos: number; compras_a_caminho: number };
};

const qtd = (v: string) =>
  Number(v).toLocaleString('pt-BR', { minimumFractionDigits: 0, maximumFractionDigits: 3 });

/** O que falta comprar: pedidos abertos + mínimo − disponível − a caminho. */
export const FaltaComprarPage = () => {
  const [dados, setDados] = useState<Resposta | null>(null);
  const [busca, setBusca] = useState('');
  const [loading, setLoading] = useState(true);
  const [erro, setErro] = useState('');

  const carregar = useCallback(async (termo: string) => {
    setLoading(true);
    setErro('');
    try {
      const res = await api.get<Resposta>('compras/falta-comprar/', {
        params: termo ? { search: termo } : {},
      });
      setDados(res.data);
    } catch (e) {
      setErro(apiErrorMessage(e, { fallback: 'Não foi possível calcular o que falta comprar.' }));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const t = setTimeout(() => void carregar(busca.trim()), busca ? 350 : 0);
    return () => clearTimeout(t);
  }, [busca, carregar]);

  const linhas = dados?.linhas ?? [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="O que falta comprar"
        description="Pedidos de venda abertos + estoque mínimo, menos o saldo disponível e o que já está a caminho. Por empresa ativa (ou grupo/consolidado)."
        actions={
          <div className="flex flex-wrap gap-2">
            <Link to="/pedidos-compra" className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5">
              <ArrowLeft className="h-4 w-4" /> Pedidos de compra
            </Link>
            <Link to="/cotacoes-fornecedores" className="erp-btn-outline erp-btn-sm">Cotações</Link>
          </div>
        }
      />

      <div className="grid grid-cols-3 gap-3">
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">Produtos faltando</p>
          <p className="mt-1 text-xl font-semibold">{dados?.resumo.produtos_faltando ?? '—'}</p>
        </div>
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">Pedidos de venda esperando</p>
          <p className="mt-1 text-xl font-semibold">{dados?.resumo.pedidos_abertos ?? '—'}</p>
        </div>
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">Compras já a caminho</p>
          <p className="mt-1 text-xl font-semibold">{dados?.resumo.compras_a_caminho ?? '—'}</p>
        </div>
      </div>

      <input
        type="search"
        className="erp-input w-full max-w-md"
        placeholder="Buscar por código ou descrição do produto…"
        value={busca}
        onChange={(e) => setBusca(e.target.value)}
        aria-label="Buscar produto"
      />

      {erro ? <p className="text-sm text-destructive" role="alert">{erro}</p> : null}
      {loading ? <p className="text-sm text-muted-foreground">Calculando…</p> : null}
      {!loading && !erro && linhas.length === 0 ? (
        <div className="erp-card p-6 text-center">
          <ShoppingCart className="mx-auto h-6 w-6 text-muted-foreground" />
          <p className="mt-2 text-sm font-medium">Nada faltando comprar</p>
          <p className="text-xs text-muted-foreground">
            O saldo disponível e as compras a caminho cobrem os pedidos abertos e o estoque mínimo.
          </p>
        </div>
      ) : null}

      <div className="space-y-2">
        {linhas.map((l) => {
          const qs = new URLSearchParams({
            produto_id: String(l.produto_id),
            quantidade: l.quantidade_sugerida,
            descricao: l.produto_descricao,
            unidade: l.unidade,
          }).toString();
          return (
            <article key={`${l.empresa_id}-${l.produto_id}`} className="erp-card p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <Link to={`/produtos/${l.produto_id}`} className="text-sm font-semibold hover:underline">
                    {l.produto_codigo ? `${l.produto_codigo} — ` : ''}{l.produto_descricao}
                  </Link>
                  <p className="text-xs text-muted-foreground">{l.empresa_nome}</p>
                </div>
                <div className="text-right">
                  <p className="text-[11px] text-muted-foreground">Comprar</p>
                  <p className="text-lg font-bold text-primary">
                    {qtd(l.quantidade_sugerida)} {l.unidade}
                  </p>
                </div>
              </div>

              <dl className="mt-3 grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
                <div><dt className="text-muted-foreground">Pedidos abertos</dt><dd className="font-medium">{qtd(l.pedidos_abertos)} {l.unidade}</dd></div>
                <div><dt className="text-muted-foreground">Estoque mínimo</dt><dd className="font-medium">{qtd(l.estoque_minimo)} {l.unidade}</dd></div>
                <div><dt className="text-muted-foreground">Saldo disponível</dt><dd className="font-medium">{qtd(l.saldo_disponivel)} {l.unidade}</dd></div>
                <div><dt className="text-muted-foreground">Já a caminho</dt><dd className="font-medium">{qtd(l.compras_a_caminho)} {l.unidade}</dd></div>
              </dl>

              {l.pedidos_venda.length ? (
                <p className="mt-2 text-xs text-muted-foreground">
                  Esperando:{' '}
                  {l.pedidos_venda.map((p, i) => (
                    <span key={p.id}>
                      {i ? ', ' : ''}
                      <Link className="text-primary hover:underline" to={`/pedidos-venda/${p.id}`}>
                        pedido {p.numero}
                      </Link>{' '}
                      ({qtd(p.quantidade)})
                    </span>
                  ))}
                </p>
              ) : null}
              {l.pedidos_compra.length ? (
                <p className="mt-1 text-xs text-muted-foreground">
                  A caminho:{' '}
                  {l.pedidos_compra.map((p, i) => (
                    <span key={p.id}>
                      {i ? ', ' : ''}
                      <Link className="text-primary hover:underline" to={`/pedidos-compra/${p.id}`}>
                        compra {p.numero}
                      </Link>{' '}
                      ({qtd(p.quantidade)}{p.previsao ? `, previsão ${p.previsao.split('-').reverse().join('/')}` : ''})
                    </span>
                  ))}
                </p>
              ) : null}

              <div className="mt-3 flex flex-wrap gap-2">
                <Link to={`/cotacoes-fornecedores/nova?${qs}`} className="erp-btn-primary erp-btn-sm">
                  Cotar com fornecedores
                </Link>
                <Link to={`/pedidos-compra/novo?${qs}`} className="erp-btn-outline erp-btn-sm">
                  Criar pedido de compra
                </Link>
              </div>
            </article>
          );
        })}
      </div>
    </div>
  );
};

export default FaltaComprarPage;
