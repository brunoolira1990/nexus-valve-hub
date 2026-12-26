import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft, FileInput, FileOutput, Plus } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { cenariosFiscaisEntradaService } from '@/services/api/cenarios-fiscais-entrada';
import { cenariosFiscaisSaidaService } from '@/services/api/cenarios-fiscais-saida';
import { apiErrorMessage } from '@/services/api/config';
import { produtosService } from '@/services/api/produtos';
import type { Produto } from '@/types';

/**
 * Criação de regra fiscal (item 2): cenário (novo ou existente) +
 * classificação (geral, NCM ou produto) numa tela só, sem modal.
 * Depois segue para o formulário da regra já ligado ao cenário criado.
 */
const NovaRegraFiscalPage = () => {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [direcao, setDirecao] = useState<'saida' | 'entrada'>(
    params.get('direcao') === 'entrada' ? 'entrada' : 'saida',
  );
  const [cenarios, setCenarios] = useState<{ id: number; nome: string; padrao?: boolean }[]>([]);
  const [cenarioId, setCenarioId] = useState<string>('novo');
  const [nome, setNome] = useState('');
  const [regime, setRegime] = useState('');
  const [vigenciaInicio, setVigenciaInicio] = useState('');
  const [vigenciaFim, setVigenciaFim] = useState('');
  const [padrao, setPadrao] = useState(false);
  const [ativo, setAtivo] = useState(true);
  const [observacoes, setObservacoes] = useState('');
  const [tipoClassificacao, setTipoClassificacao] = useState<'GERAL' | 'NCM' | 'PRODUTO'>('NCM');
  const [ncm, setNcm] = useState(params.get('ncm') || '');
  const [buscaProduto, setBuscaProduto] = useState('');
  const [produtos, setProdutos] = useState<Produto[]>([]);
  const [produtoId, setProdutoId] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState('');

  useEffect(() => {
    let vivo = true;
    const servico = direcao === 'saida' ? cenariosFiscaisSaidaService : cenariosFiscaisEntradaService;
    servico
      .getAll()
      .then((lista) => {
        if (vivo) setCenarios(lista);
      })
      .catch(() => {
        if (vivo) setCenarios([]);
      });
    return () => {
      vivo = false;
    };
  }, [direcao]);

  useEffect(() => {
    if (tipoClassificacao !== 'PRODUTO' || buscaProduto.trim().length < 2) return;
    const t = setTimeout(() => {
      produtosService
        .search(buscaProduto.trim(), 20)
        .then(setProdutos)
        .catch(() => setProdutos([]));
    }, 300);
    return () => clearTimeout(t);
  }, [buscaProduto, tipoClassificacao]);

  const salvar = async () => {
    setErro('');
    if (cenarioId === 'novo' && !nome.trim()) {
      setErro('Dê um nome para o novo conjunto de regras (ex.: Venda SP consumidor final).');
      return;
    }
    if (tipoClassificacao === 'NCM' && ncm.replace(/\D/g, '').length < 4) {
      setErro('Informe o NCM (pelo menos 4 dígitos) ou escolha outra classificação.');
      return;
    }
    if (tipoClassificacao === 'PRODUTO' && !produtoId) {
      setErro('Busque e escolha o produto desta regra.');
      return;
    }
    setSalvando(true);
    try {
      const servico =
        direcao === 'saida' ? cenariosFiscaisSaidaService : cenariosFiscaisEntradaService;
      let id = cenarioId === 'novo' ? 0 : Number(cenarioId);
      if (!id) {
        const criado = await servico.create({
          nome: nome.trim(),
          regime_tributario: regime.trim(),
          ativo,
          padrao,
          vigencia_inicio: vigenciaInicio || null,
          vigencia_fim: vigenciaFim || null,
          observacoes: observacoes.trim(),
        });
        id = criado.id;
      }
      const escopo = await servico.createEscopo(id, {
        tipo_escopo: tipoClassificacao,
        ncm: tipoClassificacao === 'NCM' ? ncm.replace(/\D/g, '') : '',
        produto_id: tipoClassificacao === 'PRODUTO' ? Number(produtoId) : null,
        ativo: true,
        prioridade_escopo: tipoClassificacao === 'PRODUTO' ? 30 : tipoClassificacao === 'NCM' ? 20 : 10,
      });
      if (direcao === 'saida') {
        navigate(`/regras-fiscais/saida/cenarios/${id}/escopos/${escopo.id}/regras/nova`);
      } else {
        navigate(`/regras-fiscais/entrada?nova=1&cenario=${id}&escopo=${escopo.id}`);
      }
    } catch (e) {
      setErro(apiErrorMessage(e, { fallback: 'Não foi possível criar. Confira os dados e tente de novo.' }));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Nova regra fiscal"
        description="Crie o conjunto de regras e diga onde ela vale. Na próxima tela você informa os impostos."
        actions={
          <Link to="/regras-fiscais" className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5">
            <ArrowLeft className="h-4 w-4" /> Regras Fiscais
          </Link>
        }
      />

      <div className="grid gap-3 sm:grid-cols-2" role="group" aria-label="Tipo de regra">
        <button
          type="button"
          onClick={() => setDirecao('saida')}
          className={`erp-card p-4 text-left ${direcao === 'saida' ? 'border-primary ring-1 ring-primary/40' : ''}`}
          aria-pressed={direcao === 'saida'}
        >
          <FileOutput className="h-5 w-5 text-primary" />
          <p className="mt-2 text-sm font-semibold">Regra de saída</p>
          <p className="text-xs text-muted-foreground">Vale para proposta e nota de venda da empresa ativa.</p>
        </button>
        <button
          type="button"
          onClick={() => setDirecao('entrada')}
          className={`erp-card p-4 text-left ${direcao === 'entrada' ? 'border-primary ring-1 ring-primary/40' : ''}`}
          aria-pressed={direcao === 'entrada'}
        >
          <FileInput className="h-5 w-5 text-primary" />
          <p className="mt-2 text-sm font-semibold">Regra de entrada</p>
          <p className="text-xs text-muted-foreground">Vale para conferir nota e conhecimento recebidos.</p>
        </button>
      </div>

      <section className="erp-card space-y-4 p-4 sm:p-5" aria-label="Conjunto de regras">
        <h2 className="text-sm font-semibold">1. Conjunto de regras</h2>
        <label className="block max-w-xl">
          <span className="text-xs font-medium text-muted-foreground">Usar um conjunto que já existe ou criar um novo?</span>
          <select className="erp-select mt-1 w-full" value={cenarioId} onChange={(e) => setCenarioId(e.target.value)}>
            <option value="novo">Criar um novo conjunto</option>
            {cenarios.map((c) => (
              <option key={c.id} value={c.id}>
                {c.nome}
                {c.padrao ? ' (padrão)' : ''}
              </option>
            ))}
          </select>
        </label>

        {cenarioId === 'novo' ? (
          <div className="grid gap-4 md:grid-cols-2">
            <label className="block">
              <span className="text-xs font-medium text-muted-foreground">Nome do conjunto *</span>
              <input
                className="erp-input mt-1 w-full"
                value={nome}
                onChange={(e) => setNome(e.target.value)}
                placeholder="Ex.: Venda dentro de SP"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-muted-foreground">Regime da empresa</span>
              <input
                className="erp-input mt-1 w-full"
                value={regime}
                onChange={(e) => setRegime(e.target.value)}
                placeholder="Ex.: Lucro Presumido"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-muted-foreground">Vale a partir de</span>
              <input type="date" className="erp-input mt-1 w-full" value={vigenciaInicio} onChange={(e) => setVigenciaInicio(e.target.value)} />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-muted-foreground">Vale até</span>
              <input type="date" className="erp-input mt-1 w-full" value={vigenciaFim} onChange={(e) => setVigenciaFim(e.target.value)} />
            </label>
            <label className="block md:col-span-2">
              <span className="text-xs font-medium text-muted-foreground">Observações</span>
              <textarea className="erp-input mt-1 w-full" rows={2} value={observacoes} onChange={(e) => setObservacoes(e.target.value)} />
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={ativo} onChange={(e) => setAtivo(e.target.checked)} /> Já nasce ativo
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={padrao} onChange={(e) => setPadrao(e.target.checked)} /> É o conjunto padrão da empresa
            </label>
          </div>
        ) : null}
        <p className="text-xs text-muted-foreground">
          O conjunto novo nasce na empresa ativa do topo da tela. Troque a empresa antes, se for para outra.
        </p>
      </section>

      <section className="erp-card space-y-4 p-4 sm:p-5" aria-label="Onde a regra vale">
        <h2 className="text-sm font-semibold">2. Onde esta regra vale</h2>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Classificação">
          {(
            [
              ['GERAL', 'Para tudo'],
              ['NCM', 'Para um NCM'],
              ['PRODUTO', 'Para um produto'],
            ] as const
          ).map(([valor, rotulo]) => (
            <button
              key={valor}
              type="button"
              aria-pressed={tipoClassificacao === valor}
              onClick={() => setTipoClassificacao(valor)}
              className={tipoClassificacao === valor ? 'erp-btn-primary erp-btn-sm' : 'erp-btn-outline erp-btn-sm'}
            >
              {rotulo}
            </button>
          ))}
        </div>
        {tipoClassificacao === 'NCM' ? (
          <label className="block max-w-xs">
            <span className="text-xs font-medium text-muted-foreground">NCM *</span>
            <input className="erp-input mt-1 w-full" value={ncm} onChange={(e) => setNcm(e.target.value)} placeholder="Ex.: 84818095" inputMode="numeric" />
          </label>
        ) : null}
        {tipoClassificacao === 'PRODUTO' ? (
          <div className="grid gap-3 md:grid-cols-2">
            <label className="block">
              <span className="text-xs font-medium text-muted-foreground">Buscar produto</span>
              <input className="erp-input mt-1 w-full" value={buscaProduto} onChange={(e) => setBuscaProduto(e.target.value)} placeholder="Código ou descrição" />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-muted-foreground">Produto *</span>
              <select className="erp-select mt-1 w-full" value={produtoId} onChange={(e) => setProdutoId(e.target.value)}>
                <option value="">Escolha depois de buscar</option>
                {produtos.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.codigo_completo || p.id} — {p.descricao}
                  </option>
                ))}
              </select>
            </label>
          </div>
        ) : null}
        {tipoClassificacao === 'GERAL' ? (
          <p className="text-xs text-muted-foreground">Regra geral: vale quando não houver regra mais específica de NCM ou produto.</p>
        ) : null}
      </section>

      {erro ? (
        <p className="rounded border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm text-destructive" role="alert">
          {erro}
        </p>
      ) : null}

      <div className="flex flex-wrap gap-2">
        <button type="button" className="erp-btn-primary inline-flex items-center gap-1.5" disabled={salvando} onClick={() => void salvar()}>
          <Plus className="h-4 w-4" /> {salvando ? 'Criando…' : 'Criar e informar os impostos'}
        </button>
        <Link to="/regras-fiscais" className="erp-btn-outline">Cancelar</Link>
      </div>
    </div>
  );
};

export default NovaRegraFiscalPage;
