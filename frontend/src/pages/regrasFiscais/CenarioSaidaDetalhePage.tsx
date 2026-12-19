import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Calculator, Plus } from 'lucide-react';
import { DedicatedSection } from '@/components/pattern/DedicatedSection';
import { PageHeader } from '@/components/PageHeader';
import { labelEscopoSaidaUi } from '@/pages/regrasFiscais/saidaFormMapper';
import { VigenciaStatusBadge } from '@/pages/regrasFiscais/VigenciaStatusBadge';
import { cenariosFiscaisSaidaService } from '@/services/api/cenarios-fiscais-saida';
import { apiErrorMessage } from '@/services/api/config';
import type {
  CenarioFiscalSaida,
  CenarioFiscalSaidaEscopo,
  TipoEscopoFiscalSaida,
} from '@/types';

const CenarioSaidaDetalhePage = () => {
  const { cenarioId } = useParams<{ cenarioId: string }>();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const cenarioNum = Number(cenarioId);

  const [cenario, setCenario] = useState<CenarioFiscalSaida | null>(null);
  const [escopos, setEscopos] = useState<CenarioFiscalSaidaEscopo[]>([]);
  const [loading, setLoading] = useState(true);
  const [erro, setErro] = useState('');

  const [busca, setBusca] = useState('');
  const [filtroTipo, setFiltroTipo] = useState<'TODOS' | TipoEscopoFiscalSaida>('TODOS');

  const [modalEscopoOpen, setModalEscopoOpen] = useState(false);
  const [novoEscopoTipo, setNovoEscopoTipo] = useState<TipoEscopoFiscalSaida>('NCM');
  const [novoEscopoNcm, setNovoEscopoNcm] = useState('');
  const [novoEscopoProdutoId, setNovoEscopoProdutoId] = useState('');
  const [modalErro, setModalErro] = useState('');

  const carregar = useCallback(async () => {
    if (!Number.isFinite(cenarioNum) || cenarioNum <= 0) {
      setErro('Cenário fiscal de saída inválido.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setErro('');
    try {
      const [cen, esc] = await Promise.all([
        cenariosFiscaisSaidaService.getById(cenarioNum),
        cenariosFiscaisSaidaService.getEscopos(cenarioNum),
      ]);
      setCenario(cen);
      setEscopos(esc);
    } catch (e) {
      setErro(
        apiErrorMessage(e, {
          fallback: 'Não foi possível carregar o cenário fiscal de saída.',
        }),
      );
    } finally {
      setLoading(false);
    }
  }, [cenarioNum]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  useEffect(() => {
    const ncmLacuna = (searchParams.get('novoEscopoNcm') || '').trim();
    if (ncmLacuna) {
      setNovoEscopoTipo('NCM');
      setNovoEscopoNcm(ncmLacuna);
      setNovoEscopoProdutoId('');
      setModalEscopoOpen(true);
    }
  }, [searchParams]);

  const handleCriarEscopo = async () => {
    if (!Number.isFinite(cenarioNum) || cenarioNum <= 0) return;
    setModalErro('');
    try {
      const criado = await cenariosFiscaisSaidaService.createEscopo(cenarioNum, {
        tipo_escopo: novoEscopoTipo,
        ncm:
          novoEscopoTipo === 'NCM' || novoEscopoTipo === 'NCM_PREFIXO'
            ? novoEscopoNcm.trim()
            : '',
        produto_id:
          novoEscopoTipo === 'PRODUTO' && novoEscopoProdutoId
            ? Number(novoEscopoProdutoId)
            : null,
        ativo: true,
        prioridade_escopo: 10,
      });
      setModalEscopoOpen(false);
      setNovoEscopoNcm('');
      setNovoEscopoProdutoId('');
      navigate(`/regras-fiscais/saida/cenarios/${cenarioNum}/escopos/${criado.id}`);
    } catch (e) {
      setModalErro(
        apiErrorMessage(e, {
          fallback: 'Não foi possível criar o escopo. Verifique NCM ou produto.',
        }),
      );
    }
  };

  const abrirOuCriarRegraGeral = async () => {
    const existente = escopos.find((e) => e.tipo_escopo === 'GERAL');
    if (existente) {
      navigate(`/regras-fiscais/saida/cenarios/${cenarioNum}/escopos/${existente.id}`);
      return;
    }
    try {
      const escopo = await cenariosFiscaisSaidaService.createEscopo(cenarioNum, {
        tipo_escopo: 'GERAL',
        ncm: '',
        ativo: true,
        prioridade_escopo: 10,
      });
      navigate(`/regras-fiscais/saida/cenarios/${cenarioNum}/escopos/${escopo.id}`);
    } catch (e) {
      setErro(apiErrorMessage(e, { fallback: 'Não foi possível abrir a regra geral.' }));
    }
  };

  const metricas = useMemo(() => {
    const totalRegras = escopos.reduce((acc, e) => acc + (e.configuracoes_count ?? 0), 0);
    const comReforma = escopos.filter((e) => e.tem_reforma).length;
    const comRec = escopos.filter((e) => e.tem_recomendacoes_nfe).length;
    return { total: escopos.length, totalRegras, comReforma, comRec };
  }, [escopos]);

  const escoposFiltrados = useMemo(() => {
    const ord: Record<TipoEscopoFiscalSaida, number> = {
      GERAL: 0,
      NCM: 1,
      NCM_PREFIXO: 2,
      PRODUTO: 3,
    };
    const termo = busca.trim().toLowerCase();
    return [...escopos]
      .filter((e) => {
        if (filtroTipo !== 'TODOS' && e.tipo_escopo !== filtroTipo) return false;
        if (!termo) return true;
        return (
          labelEscopoSaidaUi(e).toLowerCase().includes(termo) ||
          (e.ncm || '').toLowerCase().includes(termo)
        );
      })
      .sort((a, b) => (ord[a.tipo_escopo] ?? 9) - (ord[b.tipo_escopo] ?? 9));
  }, [escopos, busca, filtroTipo]);

  return (
    <div className="space-y-5">
      <PageHeader
        title={cenario?.nome || `Cenário Fiscal de Saída #${cenarioId ?? ''}`}
        description="Escopos tributários do cenário: regra geral, NCM, prefixo de NCM ou exceção por produto."
        badges={
          cenario ? (
            <div className="flex flex-wrap items-center gap-1.5">
              {cenario.padrao ? <span className="erp-badge-info text-[10px]">Padrão</span> : null}
              {cenario.ativo ? (
                <span className="erp-badge-success text-[10px]">Ativo</span>
              ) : (
                <span className="erp-badge-secondary text-[10px]">Inativo</span>
              )}
              <VigenciaStatusBadge
                inicio={cenario.vigencia_inicio}
                fim={cenario.vigencia_fim}
                mostrarJanela
              />
            </div>
          ) : null
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/regras-fiscais/saida"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <ArrowLeft className="h-4 w-4" />
              Voltar para Saída
            </Link>
            <Link
              to="/regras-fiscais/simulador?direcao=SAIDA"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <Calculator className="h-4 w-4" />
              Simulador
            </Link>
            <button
              type="button"
              className="erp-btn-outline erp-btn-sm"
              onClick={() => void abrirOuCriarRegraGeral()}
            >
              Regra geral
            </button>
            <button
              type="button"
              className="erp-btn-primary erp-btn-sm inline-flex items-center gap-1"
              onClick={() => {
                setNovoEscopoTipo('NCM');
                setModalErro('');
                setModalEscopoOpen(true);
              }}
            >
              <Plus className="h-4 w-4" />
              Novo escopo
            </button>
          </div>
        }
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">Escopos no cenário</p>
          <p className="mt-1 text-xl font-semibold font-mono">{metricas.total}</p>
        </div>
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">Configurações totais</p>
          <p className="mt-1 text-xl font-semibold font-mono">{metricas.totalRegras}</p>
        </div>
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">Com Reforma configurada</p>
          <p className="mt-1 text-xl font-semibold font-mono text-primary">{metricas.comReforma}</p>
        </div>
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">Com Recomendações NF-e</p>
          <p className="mt-1 text-xl font-semibold font-mono">{metricas.comRec}</p>
        </div>
      </div>

      {loading ? (
        <p className="text-sm text-muted-foreground py-6">Carregando escopos do cenário…</p>
      ) : null}

      {!loading && erro ? (
        <div className="erp-card p-4 border-destructive/30 bg-destructive/5">
          <p className="text-sm text-destructive">{erro}</p>
        </div>
      ) : null}

      {!loading && !erro ? (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <input
              type="search"
              className="erp-input text-xs w-64"
              placeholder="Buscar por NCM ou descrição do escopo…"
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
            />
            <select
              className="erp-select text-xs"
              value={filtroTipo}
              onChange={(e) => setFiltroTipo(e.target.value as 'TODOS' | TipoEscopoFiscalSaida)}
            >
              <option value="TODOS">Todos os tipos de escopo</option>
              <option value="GERAL">Regra geral</option>
              <option value="NCM">NCM exato</option>
              <option value="NCM_PREFIXO">NCM por prefixo</option>
              <option value="PRODUTO">Produto específico</option>
            </select>
          </div>

          <div className="erp-card overflow-x-auto">
            <table className="erp-table text-sm" data-mobile-table-mode="cards">
              <thead>
                <tr>
                  <th>Escopo</th>
                  <th>Tipo</th>
                  <th>Configurações</th>
                  <th>Ativo</th>
                  <th className="w-56 text-right">Ações</th>
                </tr>
              </thead>
              <tbody>
                {escoposFiltrados.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-6 text-center text-muted-foreground">
                      Nenhum escopo encontrado para o filtro atual.
                    </td>
                  </tr>
                ) : (
                  escoposFiltrados.map((e) => (
                    <tr key={e.id}>
                      <td className="font-medium">
                        {labelEscopoSaidaUi(e)}
                        {e.tem_reforma ? (
                          <span className="erp-badge-secondary text-[9px] ml-1">Reforma</span>
                        ) : null}
                        {e.tem_recomendacoes_nfe ? (
                          <span className="erp-badge-secondary text-[9px] ml-1">
                            Recomendações NF-e
                          </span>
                        ) : null}
                      </td>
                      <td className="text-xs font-mono">{e.tipo_escopo}</td>
                      <td className="font-mono">{e.configuracoes_count ?? 0}</td>
                      <td>{e.ativo ? 'Sim' : 'Não'}</td>
                      <td>
                        <div className="flex flex-wrap justify-end gap-1.5">
                          <Link
                            to={`/regras-fiscais/saida/cenarios/${cenarioNum}/escopos/${e.id}`}
                            className="erp-btn-primary erp-btn-sm inline-block text-center"
                          >
                            Abrir matriz
                          </Link>
                          <Link
                            to={`/regras-fiscais/saida/cenarios/${cenarioNum}/escopos/${e.id}/regras/nova`}
                            className="erp-btn-outline erp-btn-sm inline-block text-center"
                          >
                            + Nova regra
                          </Link>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}

      {modalEscopoOpen ? (
        <DedicatedSection title="Novo escopo de saída" onClose={() => setModalEscopoOpen(false)} className="mt-4">
        {modalErro ? <p className="text-destructive text-sm mb-2">{modalErro}</p> : null}
        <div className="space-y-3 text-sm">
          <div>
            <label className="erp-label">Tipo</label>
            <select
              className="erp-select mt-1 w-full"
              value={novoEscopoTipo}
              onChange={(e) => setNovoEscopoTipo(e.target.value as TipoEscopoFiscalSaida)}
            >
              <option value="NCM">NCM</option>
              <option value="NCM_PREFIXO">NCM por prefixo</option>
              <option value="PRODUTO">Produto</option>
            </select>
          </div>
          {novoEscopoTipo === 'NCM' || novoEscopoTipo === 'NCM_PREFIXO' ? (
            <div>
              <label className="erp-label">NCM</label>
              <input
                className="erp-input mt-1 w-full"
                value={novoEscopoNcm}
                onChange={(e) => setNovoEscopoNcm(e.target.value)}
              />
            </div>
          ) : null}
          {novoEscopoTipo === 'PRODUTO' ? (
            <div>
              <label className="erp-label">ID produto</label>
              <input
                type="number"
                className="erp-input mt-1 w-full"
                value={novoEscopoProdutoId}
                onChange={(e) => setNovoEscopoProdutoId(e.target.value)}
              />
            </div>
          ) : null}
        </div>
        <div className="flex flex-col-reverse sm:flex-row sm:justify-end items-stretch sm:items-center gap-2 mt-4">
          <button
            type="button"
            className="erp-btn-outline w-full sm:w-auto"
            onClick={() => setModalEscopoOpen(false)}
          >
            Cancelar
          </button>
          <button
            type="button"
            className="erp-btn-primary w-full sm:w-auto"
            onClick={() => void handleCriarEscopo()}
          >
            Criar escopo
          </button>
        </div>
      </DedicatedSection>
      ) : null}
    </div>
  );
};

export default CenarioSaidaDetalhePage;
