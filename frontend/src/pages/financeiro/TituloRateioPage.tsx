import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Plus, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { PageHeader } from '@/components/PageHeader';
import { ErrorState } from '@/components/list/ListStates';
import { formatMoneyBRL } from '@/lib/money';
import { apiErrorMessage } from '@/services/api/config';
import {
  financeiroService,
  type RateioFinanceiroInput,
  type TituloFinanceiro,
} from '@/services/api/financeiro';

type LinhaRateio = {
  categoria: string;
  centro_custo: string;
  percentual: string;
  valor: string;
};

const linhaVazia = (): LinhaRateio => ({
  categoria: '',
  centro_custo: '',
  percentual: '',
  valor: '',
});

function parseNumero(value: string): number {
  const parsed = Number(value.replace(/\./g, '').replace(',', '.'));
  return Number.isFinite(parsed) ? parsed : 0;
}

function formatarNumero(value: number, casas = 2): string {
  return value.toFixed(casas).replace('.', ',');
}

export default function TituloRateioPage() {
  const { id } = useParams();
  const [searchParams] = useSearchParams();
  const tituloId = Number(id);
  const tipoParam = (searchParams.get('tipo') || '').toUpperCase();

  const [titulo, setTitulo] = useState<TituloFinanceiro | null>(null);
  const [categorias, setCategorias] = useState<{ id: number; nome: string; tipo: string }[]>([]);
  const [centros, setCentros] = useState<{ id: number; nome: string }[]>([]);
  const [linhas, setLinhas] = useState<LinhaRateio[]>([linhaVazia(), linhaVazia()]);
  const [loading, setLoading] = useState(true);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [confirmandoRemocao, setConfirmandoRemocao] = useState(false);

  const carregar = useCallback(async () => {
    if (!tituloId) {
      setErro('Título inválido.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setErro(null);
    try {
      let tituloCarregado: TituloFinanceiro;
      if (tipoParam === 'RECEBER') {
        tituloCarregado = await financeiroService.getContaReceber(tituloId);
      } else if (tipoParam === 'PAGAR') {
        tituloCarregado = await financeiroService.getContaPagar(tituloId);
      } else {
        try {
          tituloCarregado = await financeiroService.getContaPagar(tituloId);
        } catch {
          tituloCarregado = await financeiroService.getContaReceber(tituloId);
        }
      }
      const [cats, ccs] = await Promise.all([
        financeiroService.listCategorias({ limit: 200 }),
        financeiroService.listCentrosCusto({ limit: 200 }),
      ]);
      setTitulo(tituloCarregado);
      const tipoCategoria = tituloCarregado.tipo === 'RECEBER' ? 'RECEITA' : 'DESPESA';
      setCategorias(
        (cats.results ?? []).filter(
          (c) => c.ativo && (c.tipo === tipoCategoria || c.tipo === 'AMBOS'),
        ),
      );
      setCentros((ccs.results ?? []).filter((c) => c.ativo));
      if (tituloCarregado.rateios && tituloCarregado.rateios.length > 0) {
        setLinhas(
          tituloCarregado.rateios.map((r) => ({
            categoria: r.categoria ? String(r.categoria) : '',
            centro_custo: r.centro_custo ? String(r.centro_custo) : '',
            percentual: formatarNumero(Number(r.percentual), 4).replace(/,?0+$/, ''),
            valor: formatarNumero(Number(r.valor)),
          })),
        );
      } else {
        setLinhas([
          {
            categoria: tituloCarregado.categoria ? String(tituloCarregado.categoria) : '',
            centro_custo: tituloCarregado.centro_custo
              ? String(tituloCarregado.centro_custo)
              : '',
            percentual: '60',
            valor: formatarNumero(Number(tituloCarregado.valor_original) * 0.6),
          },
          { ...linhaVazia(), percentual: '40', valor: formatarNumero(Number(tituloCarregado.valor_original) * 0.4) },
        ]);
      }
    } catch (e) {
      setErro(apiErrorMessage(e, { fallback: 'Não foi possível carregar o título.' }));
    } finally {
      setLoading(false);
    }
  }, [tituloId, tipoParam]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const total = titulo ? Number(titulo.valor_original) : 0;
  const somaPercentual = useMemo(
    () => linhas.reduce((acc, linha) => acc + parseNumero(linha.percentual), 0),
    [linhas],
  );
  const somaValor = useMemo(
    () => linhas.reduce((acc, linha) => acc + parseNumero(linha.valor), 0),
    [linhas],
  );
  const diferencaPercentual = 100 - somaPercentual;
  const diferencaValor = total - somaValor;
  const somaValida =
    linhas.length > 0 &&
    Math.abs(diferencaPercentual) < 0.0001 &&
    Math.abs(diferencaValor) < 0.005 &&
    linhas.every(
      (linha) =>
        (linha.categoria || linha.centro_custo) &&
        parseNumero(linha.percentual) > 0 &&
        parseNumero(linha.valor) > 0,
    );

  const atualizarLinha = (indice: number, campo: keyof LinhaRateio, valor: string) => {
    setConfirmandoRemocao(false);
    setLinhas((atuais) =>
      atuais.map((linha, i) => {
        if (i !== indice) return linha;
        const nova = { ...linha, [campo]: valor };
        if (campo === 'percentual' && total > 0) {
          nova.valor = formatarNumero((total * parseNumero(valor)) / 100);
        }
        if (campo === 'valor' && total > 0) {
          nova.percentual = formatarNumero((parseNumero(valor) / total) * 100, 4).replace(
            /,?0+$/,
            '',
          );
        }
        return nova;
      }),
    );
  };

  const salvar = async (rateios: RateioFinanceiroInput[]) => {
    if (!titulo) return;
    setSalvando(true);
    setErro(null);
    try {
      const res = await financeiroService.updateRateiosTitulo(titulo.tipo, titulo.id, rateios);
      setTitulo(res.titulo);
      setConfirmandoRemocao(false);
      toast.success(
        rateios.length > 0 ? 'Rateio salvo.' : 'Rateio removido; título voltou à classificação única.',
      );
      if (rateios.length === 0) {
        setLinhas([linhaVazia(), linhaVazia()]);
      }
    } catch (e) {
      setErro(apiErrorMessage(e, { fallback: 'Não foi possível salvar o rateio.' }));
    } finally {
      setSalvando(false);
    }
  };

  const salvarLinhas = () => {
    if (!somaValida) {
      setErro('Confira as linhas: cada uma precisa de categoria ou centro, e a soma deve fechar 100% do título.');
      return;
    }
    void salvar(
      linhas.map((linha, indice) => ({
        categoria: linha.categoria ? Number(linha.categoria) : null,
        centro_custo: linha.centro_custo ? Number(linha.centro_custo) : null,
        percentual: linha.percentual.replace(',', '.'),
        valor: linha.valor.replace(',', '.'),
        ordem: indice + 1,
      })),
    );
  };

  const voltarPara = titulo?.tipo === 'RECEBER' ? '/financeiro/contas-receber' : '/financeiro/contas-pagar';

  return (
    <div>
      <Link to={voltarPara} className="nexus-back-btn">
        <ArrowLeft className="h-4 w-4" aria-hidden /> Voltar para Títulos
      </Link>
      <PageHeader
        title="Rateio do título"
        description="Divida o valor entre categorias e centros de custo. A soma precisa fechar 100%."
      />

      {loading ? <p className="text-sm text-muted-foreground">Carregando título...</p> : null}
      {erro ? <ErrorState message={erro} /> : null}

      {titulo ? (
        <>
          <section className="nexus-summary-box">
            <h2 className="font-display text-[15.5px] font-semibold text-nexus-petrol">
              {titulo.numero} — {titulo.descricao || titulo.fornecedor_nome || titulo.cliente_nome || 'Título financeiro'}
            </h2>
            <p className="text-sm text-muted-foreground">
              {titulo.tipo === 'PAGAR' ? 'Conta a pagar' : 'Conta a receber'} · Valor original:{' '}
              <strong className="text-foreground">{formatMoneyBRL(titulo.valor_original)}</strong>
            </p>
            <p className="text-xs text-muted-foreground">
              Linha sem categoria herda a categoria principal do título; linha sem centro herda o
              centro principal. Sem rateio, o título continua com a classificação única atual.
            </p>
          </section>

          <section className="nexus-card space-y-4 p-6">
            <div className="overflow-x-auto">
              <table className="w-full text-sm" data-mobile-table-mode="cards">
                <thead>
                  <tr className="border-b border-border text-left">
                    <th className="px-2 py-2 font-medium">Categoria</th>
                    <th className="px-2 py-2 font-medium">Centro de custo</th>
                    <th className="px-2 py-2 font-medium w-32">Percentual %</th>
                    <th className="px-2 py-2 font-medium w-36">Valor R$</th>
                    <th className="px-2 py-2 w-12" />
                  </tr>
                </thead>
                <tbody>
                  {linhas.map((linha, indice) => (
                    <tr key={indice} className="border-b border-border/50">
                      <td className="px-2 py-2">
                        <select
                          aria-label={`Categoria da linha ${indice + 1}`}
                          className="erp-select w-full"
                          value={linha.categoria}
                          onChange={(e) => atualizarLinha(indice, 'categoria', e.target.value)}
                        >
                          <option value="">Herdar do título</option>
                          {categorias.map((c) => (
                            <option key={c.id} value={c.id}>{c.nome}</option>
                          ))}
                        </select>
                      </td>
                      <td className="px-2 py-2">
                        <select
                          aria-label={`Centro de custo da linha ${indice + 1}`}
                          className="erp-select w-full"
                          value={linha.centro_custo}
                          onChange={(e) => atualizarLinha(indice, 'centro_custo', e.target.value)}
                        >
                          <option value="">Herdar do título</option>
                          {centros.map((c) => (
                            <option key={c.id} value={c.id}>{c.nome}</option>
                          ))}
                        </select>
                      </td>
                      <td className="px-2 py-2">
                        <input
                          aria-label={`Percentual da linha ${indice + 1}`}
                          className="erp-input w-full"
                          inputMode="decimal"
                          value={linha.percentual}
                          onChange={(e) => atualizarLinha(indice, 'percentual', e.target.value)}
                          placeholder="0,00"
                        />
                      </td>
                      <td className="px-2 py-2">
                        <input
                          aria-label={`Valor da linha ${indice + 1}`}
                          className="erp-input w-full"
                          inputMode="decimal"
                          value={linha.valor}
                          onChange={(e) => atualizarLinha(indice, 'valor', e.target.value)}
                          placeholder="0,00"
                        />
                      </td>
                      <td className="px-2 py-2">
                        <button
                          type="button"
                          className="erp-btn-ghost erp-btn-sm"
                          title="Remover linha"
                          disabled={linhas.length <= 1 || salvando}
                          onClick={() => setLinhas((atuais) => atuais.filter((_, i) => i !== indice))}
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <button
              type="button"
              className="erp-btn-outline"
              disabled={salvando}
              onClick={() => setLinhas((atuais) => [...atuais, linhaVazia()])}
            >
              <Plus className="h-4 w-4" /> Adicionar linha
            </button>
            <div className="flex items-center justify-between gap-3 rounded-[11px] bg-muted px-4 py-[13px] font-semibold">
              <span>Total do rateio</span>
              <div className={somaValida ? 'text-success' : 'text-destructive'}>
                Soma: {formatarNumero(somaPercentual)}% · {formatMoneyBRL(somaValor)}
                {!somaValida ? (
                  <span>
                    {' '}— {diferencaValor > 0.005
                      ? `faltam ${formatMoneyBRL(diferencaValor)}`
                      : diferencaValor < -0.005
                        ? `excedem ${formatMoneyBRL(Math.abs(diferencaValor))}`
                        : 'confira categoria/centro de cada linha'}
                  </span>
                ) : (
                  <span> — fechado</span>
                )}
              </div>
            </div>

            <div className="nexus-form-actions">
              <button
                type="button"
                className="erp-btn-primary"
                disabled={!somaValida || salvando}
                onClick={salvarLinhas}
              >
                {salvando ? 'Salvando...' : 'Aplicar rateio'}
              </button>
              <Link to={voltarPara} className="erp-btn-outline">Cancelar</Link>
              {titulo.rateios && titulo.rateios.length > 0 && !confirmandoRemocao ? (
                <button
                  type="button"
                  className="erp-btn-secondary"
                  disabled={salvando}
                  onClick={() => setConfirmandoRemocao(true)}
                >
                  Remover rateio
                </button>
              ) : null}
              {confirmandoRemocao ? (
                <div className="flex flex-wrap items-center gap-3 rounded-lg border border-warning/40 bg-warning-soft px-3 py-2 text-sm">
                  <span>Remover o rateio e voltar à classificação única?</span>
                  <button
                    type="button"
                    className="erp-btn-primary"
                    disabled={salvando}
                    onClick={() => void salvar([])}
                  >
                    Confirmar remoção
                  </button>
                  <button
                    type="button"
                    className="erp-btn-secondary"
                    disabled={salvando}
                    onClick={() => setConfirmandoRemocao(false)}
                  >
                    Cancelar
                  </button>
                </div>
              ) : null}
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}
