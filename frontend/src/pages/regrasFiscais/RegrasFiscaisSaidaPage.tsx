import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import type { AxiosError } from 'axios';
import { ArrowLeft, Calculator, FolderKanban, Layers, Scale } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { ChecklistAtivacaoCenarioSaidaPanel } from '@/components/ChecklistAtivacaoCenarioSaidaPanel';
import { HomologacaoCenarioSaidaPanel } from '@/components/HomologacaoCenarioSaidaPanel';
import { AVISO_CENARIO_SAIDA_CADASTRAL } from '@/lib/regrasFiscaisSaidaHelpers';
import { VigenciaStatusBadge } from '@/pages/regrasFiscais/VigenciaStatusBadge';
import { cenariosFiscaisSaidaService } from '@/services/api/cenarios-fiscais-saida';
import { apiErrorMessage } from '@/services/api/config';
import type { CenarioFiscalSaida, LacunaCoberturaProposta } from '@/types';

const RegrasFiscaisSaidaPage = () => {
  const navigate = useNavigate();
  const [cenarios, setCenarios] = useState<CenarioFiscalSaida[]>([]);
  const [loading, setLoading] = useState(true);
  const [erro, setErro] = useState('');
  const [busca, setBusca] = useState('');
  const [filtroAtivo, setFiltroAtivo] = useState<'todos' | 'ativos' | 'inativos'>('todos');

  const loadCenarios = useCallback(async () => {
    setLoading(true);
    setErro('');
    try {
      setCenarios(await cenariosFiscaisSaidaService.getAll());
    } catch (e) {
      setCenarios([]);
      const status = (e as AxiosError)?.response?.status;
      if (status === 404) {
        setErro('Não foi possível carregar as regras fiscais. Tente recarregar a página.');
      } else {
        setErro(
          apiErrorMessage(e, {
            fallback: 'Não foi possível carregar as regras fiscais. Tente recarregar a página.',
          }),
        );
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadCenarios();
  }, [loadCenarios]);

  const cenarioPadraoId = cenarios.find((c) => c.padrao)?.id ?? cenarios[0]?.id;

  const abrirLacunaNoCenario = useCallback(
    (lacuna: LacunaCoberturaProposta) => {
      if (!cenarioPadraoId) return;
      const qs = new URLSearchParams({ novoEscopoNcm: lacuna.ncm });
      navigate(`/regras-fiscais/saida/cenarios/${cenarioPadraoId}?${qs.toString()}`);
    },
    [cenarioPadraoId, navigate],
  );

  const metricas = useMemo(() => {
    const ativos = cenarios.filter((c) => c.ativo).length;
    const totalEscopos = cenarios.reduce((acc, c) => acc + (c.total_escopos ?? 0), 0);
    const totalRegras = cenarios.reduce((acc, c) => acc + (c.total_configuracoes ?? 0), 0);
    return { total: cenarios.length, ativos, totalEscopos, totalRegras };
  }, [cenarios]);

  const cenariosFiltrados = useMemo(() => {
    const termo = busca.trim().toLowerCase();
    return cenarios.filter((c) => {
      if (filtroAtivo === 'ativos' && !c.ativo) return false;
      if (filtroAtivo === 'inativos' && c.ativo) return false;
      if (!termo) return true;
      return (
        c.nome.toLowerCase().includes(termo) ||
        (c.regime_tributario || '').toLowerCase().includes(termo)
      );
    });
  }, [cenarios, busca, filtroAtivo]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Regras Fiscais de Saída"
        description="Regras de imposto de saída por tipo de operação: onde cada regra vale e suas configurações (NF-e, propostas e vigências 2027+)."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link to="/regras-fiscais/nova" className="erp-btn-primary erp-btn-sm">
              Nova regra fiscal
            </Link>
            <Link
              to="/regras-fiscais"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <ArrowLeft className="h-4 w-4" />
              Central de Regras
            </Link>
            <Link
              to="/regras-fiscais/simulador"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <Calculator className="h-4 w-4" />
              Simulador da reforma tributária
            </Link>
            <Link
              to="/regras-fiscais/reforma-2027"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <Scale className="h-4 w-4" />
              Reforma tributária 2027 em diante
            </Link>
            <Link
              to="/regras-fiscais/legado"
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <Layers className="h-4 w-4" />
              Regras Legadas
            </Link>
          </div>
        }
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="kpis-cenarios-saida">
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">Tipos de operação cadastrados</p>
          <p className="mt-1 text-xl font-semibold font-mono">{metricas.total}</p>
        </div>
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">Tipos de operação ativos</p>
          <p className="mt-1 text-xl font-semibold font-mono text-success-soft-foreground ">
            {metricas.ativos}
          </p>
        </div>
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">Onde as regras valem</p>
          <p className="mt-1 text-xl font-semibold font-mono">{metricas.totalEscopos}</p>
        </div>
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">Regras de saída</p>
          <p className="mt-1 text-xl font-semibold font-mono">{metricas.totalRegras}</p>
        </div>
      </div>

      <p className="text-xs text-warning-soft-foreground border border-warning/30 bg-warning-soft rounded px-3 py-2">
        {AVISO_CENARIO_SAIDA_CADASTRAL}
      </p>

      <HomologacaoCenarioSaidaPanel
        cenarioId={cenarioPadraoId}
        onCriarRegraLacuna={abrirLacunaNoCenario}
      />
      <ChecklistAtivacaoCenarioSaidaPanel cenarioId={cenarioPadraoId} />

      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <FolderKanban className="h-4 w-4 text-primary" />
            <h2 className="text-base font-semibold">Regras por tipo de operação</h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="search"
              className="erp-input text-xs w-56"
              placeholder="Filtrar por nome ou regime…"
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
            />
            <select
              className="erp-select text-xs"
              value={filtroAtivo}
              onChange={(e) => setFiltroAtivo(e.target.value as 'todos' | 'ativos' | 'inativos')}
            >
              <option value="todos">Todos os status</option>
              <option value="ativos">Somente ativos</option>
              <option value="inativos">Somente inativos</option>
            </select>
          </div>
        </div>

        {loading ? (
          <p className="text-sm text-muted-foreground py-6">Carregando as regras fiscais de saída…</p>
        ) : null}

        {!loading && erro ? (
          <div className="erp-card p-4 border-destructive/30 bg-destructive/5">
            <p className="text-sm text-destructive">{erro}</p>
            <button
              type="button"
              className="erp-btn-outline erp-btn-sm mt-2"
              onClick={() => void loadCenarios()}
            >
              Tentar novamente
            </button>
          </div>
        ) : null}

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {cenariosFiltrados.map((c) => (
            <div key={c.id} className="erp-card p-4 flex flex-col justify-between gap-3">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="font-semibold text-sm">{c.nome}</span>
                  {c.padrao ? <span className="erp-badge-info text-[10px]">Padrão</span> : null}
                  {c.ativo ? (
                    <span className="erp-badge-success text-[10px]">Ativo</span>
                  ) : (
                    <span className="erp-badge-secondary text-[10px]">Inativo</span>
                  )}
                </div>

                {c.regime_tributario ? (
                  <p className="text-xs text-muted-foreground">
                    Regime: <strong className="text-foreground">{c.regime_tributario}</strong>
                  </p>
                ) : null}

                <div>
                  <VigenciaStatusBadge
                    inicio={c.vigencia_inicio}
                    fim={c.vigencia_fim}
                    mostrarJanela
                  />
                </div>

                <p className="text-xs text-muted-foreground">
                  Vale para {c.total_escopos ?? 0} caso{(c.total_escopos ?? 0) === 1 ? '' : 's'}
                  {' · '}
                  {c.total_configuracoes ?? 0} configuração
                  {(c.total_configuracoes ?? 0) === 1 ? '' : 'ões'}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-border/60">
                <Link
                  to={`/regras-fiscais/saida/cenarios/${c.id}`}
                  className="erp-btn-primary erp-btn-sm"
                >
                  Abrir
                </Link>
                <Link
                  to="/regras-fiscais/simulador?direcao=SAIDA"
                  className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1"
                >
                  <Calculator className="h-3.5 w-3.5" />
                  Simular
                </Link>
              </div>
            </div>
          ))}
          {!loading && cenariosFiltrados.length === 0 && !erro ? (
            <div className="erp-card p-4 border-dashed opacity-70 flex items-center justify-center min-h-[100px] sm:col-span-2 lg:col-span-3">
              <span className="text-sm text-muted-foreground">
                Nenhuma regra para tipo de operação encontrada para o filtro atual.
              </span>
            </div>
          ) : null}
        </div>
      </section>
    </div>
  );
};

export default RegrasFiscaisSaidaPage;
