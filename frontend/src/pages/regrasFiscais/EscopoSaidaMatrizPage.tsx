import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Calculator, History, Pencil, Plus, Trash2 } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { InlineConfirmationSection } from '@/components/pattern/InlineConfirmationSection';
import {
  AuditoriaReformaSecao,
  type AuditoriaReformaAlvo,
} from '@/components/fiscal/reforma2027/AuditoriaReformaSecao';
import {
  badgeClassStatusConfiguracaoSaida,
  labelDestinatario,
  labelStatusConfiguracaoSaida,
  resumoEfeitosMatrizSaida,
  tituloCfopSaida,
} from '@/lib/regrasFiscaisSaidaHelpers';
import {
  buildSimuladorSaidaUrl,
  labelEscopoSaidaUi,
} from '@/pages/regrasFiscais/saidaFormMapper';
import { VigenciaStatusBadge } from '@/pages/regrasFiscais/VigenciaStatusBadge';
import { cenariosFiscaisSaidaService } from '@/services/api/cenarios-fiscais-saida';
import { apiErrorMessage } from '@/services/api/config';
import { regrasFiscaisSaidaService } from '@/services/api/regras-fiscais-saida';
import type {
  CenarioFiscalSaida,
  MatrizEscopoFiscalSaida,
  StatusConfiguracaoFiscalSaida,
} from '@/types';

const EscopoSaidaMatrizPage = () => {
  const { cenarioId, escopoId } = useParams<{ cenarioId: string; escopoId: string }>();
  const cenarioNum = Number(cenarioId);
  const escopoNum = Number(escopoId);

  const [cenario, setCenario] = useState<CenarioFiscalSaida | null>(null);
  const [matriz, setMatriz] = useState<MatrizEscopoFiscalSaida | null>(null);
  const [loading, setLoading] = useState(true);
  const [erro, setErro] = useState('');
  const [busca, setBusca] = useState('');
  const [filtroStatus, setFiltroStatus] = useState<'TODOS' | StatusConfiguracaoFiscalSaida>(
    'TODOS',
  );
  const [auditoriaAlvo, setAuditoriaAlvo] = useState<AuditoriaReformaAlvo | null>(null);
  const [excluirPendente, setExcluirPendente] = useState<{ id: number; label: string } | null>(null);

  const carregar = useCallback(async () => {
    if (!Number.isFinite(cenarioNum) || !Number.isFinite(escopoNum)) {
      setErro('Parâmetros de cenário ou escopo inválidos.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setErro('');
    try {
      const [cen, mat] = await Promise.all([
        cenariosFiscaisSaidaService.getById(cenarioNum),
        cenariosFiscaisSaidaService.getMatrizEscopo(cenarioNum, escopoNum),
      ]);
      setCenario(cen);
      setMatriz(mat);
    } catch (e) {
      setErro(
        apiErrorMessage(e, {
          fallback: 'Não foi possível carregar a matriz fiscal do escopo.',
        }),
      );
    } finally {
      setLoading(false);
    }
  }, [cenarioNum, escopoNum]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const executarExclusao = async () => {
    if (!excluirPendente) return;
    await regrasFiscaisSaidaService.delete(excluirPendente.id);
    setExcluirPendente(null);
    void carregar();
  };

  const configuracoes = matriz?.configuracoes ?? [];
  const metricas = useMemo(() => {
    const completas = configuracoes.filter((c) => c.status_configuracao === 'CONFIGURADO').length;
    const comReforma = configuracoes.filter((c) => c.tem_reforma).length;
    const ufsPendentes = matriz?.ufs_sem_configuracao?.length ?? 0;
    return { total: configuracoes.length, completas, comReforma, ufsPendentes };
  }, [configuracoes, matriz?.ufs_sem_configuracao]);

  const configuracoesFiltradas = useMemo(() => {
    const termo = busca.trim().toLowerCase();
    return configuracoes.filter((cfg) => {
      if (filtroStatus !== 'TODOS' && cfg.status_configuracao !== filtroStatus) return false;
      if (!termo) return true;
      return (
        (cfg.uf_origem || '').toLowerCase().includes(termo) ||
        (cfg.uf_destino || '').toLowerCase().includes(termo) ||
        (cfg.cfop_venda || '').toLowerCase().includes(termo) ||
        (cfg.cfop_venda_st || '').toLowerCase().includes(termo)
      );
    });
  }, [configuracoes, busca, filtroStatus]);

  const tituloEscopo = matriz?.escopo
    ? labelEscopoSaidaUi(matriz.escopo)
    : `Escopo #${escopoId ?? ''}`;
  const ncmEscopo = matriz?.escopo?.ncm || '';

  return (
    <div className="space-y-5">
      <PageHeader
        title={tituloEscopo}
        description={
          cenario
            ? `${cenario.nome} — Matriz por UF, destinatário, CFOP de venda e vigência.`
            : 'Matriz por UF, destinatário, CFOP de venda e vigência.'
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to={`/regras-fiscais/saida/cenarios/${cenarioId}`}
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <ArrowLeft className="h-4 w-4" />
              Voltar para Cenário
            </Link>
            <Link
              to={buildSimuladorSaidaUrl({ ncm: ncmEscopo })}
              className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5"
            >
              <Calculator className="h-4 w-4" />
              Simular escopo
            </Link>
            <Link
              to={`/regras-fiscais/saida/cenarios/${cenarioId}/escopos/${escopoId}/regras/nova`}
              className="erp-btn-primary erp-btn-sm inline-flex items-center gap-1.5"
            >
              <Plus className="h-4 w-4" />
              Nova regra de saída
            </Link>
          </div>
        }
      />


      <InlineConfirmationSection
        confirmation={excluirPendente ? {
          title: 'Excluir configuração fiscal de saída',
          message: <>{excluirPendente.label} — a configuração sai da matriz deste escopo.</>,
          confirmLabel: 'Excluir configuração',
          destructive: true,
          onConfirm: () => void executarExclusao(),
        } : null}
        onCancel={() => setExcluirPendente(null)}
      />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="kpis-matriz-escopo">
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">Regras no escopo</p>
          <p className="mt-1 text-xl font-semibold font-mono">{metricas.total}</p>
        </div>
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">Configuradas</p>
          <p className="mt-1 text-xl font-semibold font-mono text-success-soft-foreground ">
            {metricas.completas}
          </p>
        </div>
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">Com Reforma</p>
          <p className="mt-1 text-xl font-semibold font-mono text-primary">{metricas.comReforma}</p>
        </div>
        <div className="erp-card p-3">
          <p className="text-[11px] text-muted-foreground">UFs sem cobertura</p>
          <p className="mt-1 text-xl font-semibold font-mono text-warning-soft-foreground ">
            {metricas.ufsPendentes}
          </p>
        </div>
      </div>

      {loading ? (
        <p className="text-sm text-muted-foreground py-6">Carregando matriz do escopo…</p>
      ) : null}

      {!loading && erro ? (
        <div className="erp-card p-4 border-destructive/30 bg-destructive/5">
          <p className="text-sm text-destructive">{erro}</p>
        </div>
      ) : null}

      {!loading && !erro ? (
        <div className="space-y-3">
          {matriz?.ufs_sem_configuracao?.length ? (
            <div className="rounded border border-border/80 bg-muted/20 px-3 py-2 text-xs text-muted-foreground">
              UFs ainda sem configuração neste escopo:{' '}
              <span className="font-mono text-foreground">
                {matriz.ufs_sem_configuracao.join(', ')}
              </span>
            </div>
          ) : null}

          <div className="flex flex-wrap items-center justify-between gap-2">
            <input
              type="search"
              className="erp-input text-xs w-64"
              placeholder="Filtrar por UF ou CFOP…"
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
            />
            <select
              className="erp-select text-xs"
              value={filtroStatus}
              onChange={(e) =>
                setFiltroStatus(e.target.value as 'TODOS' | StatusConfiguracaoFiscalSaida)
              }
            >
              <option value="TODOS">Todos os status</option>
              <option value="CONFIGURADO">Configurado</option>
              <option value="INCOMPLETO">Incompleto</option>
            </select>
          </div>

          <div className="erp-card overflow-x-auto">
            <table className="erp-table text-sm" data-mobile-table-mode="cards">
              <thead>
                <tr>
                  <th>UF orig.</th>
                  <th>UF dest.</th>
                  <th>Destinatário</th>
                  <th>CFOP venda</th>
                  <th>CFOP ST</th>
                  <th>ICMS</th>
                  <th>IPI / PIS / COFINS</th>
                  <th>Vigência</th>
                  <th>Efeitos</th>
                  <th>Status</th>
                  <th className="min-w-[140px] text-right">Ações</th>
                </tr>
              </thead>
              <tbody>
                {configuracoesFiltradas.length === 0 ? (
                  <tr>
                    <td colSpan={11} className="py-6 text-center text-muted-foreground">
                      Nenhuma regra encontrada para o filtro atual.
                    </td>
                  </tr>
                ) : (
                  configuracoesFiltradas.map((cfg) => (
                    <tr key={cfg.id}>
                      <td>{cfg.uf_origem || '*'}</td>
                      <td>{cfg.uf_destino || '*'}</td>
                      <td className="text-xs">{labelDestinatario(cfg.destinatario_contribuinte)}</td>
                      <td className="font-mono text-xs" title={tituloCfopSaida(cfg.cfop_venda)}>
                        {cfg.cfop_venda || '—'}
                      </td>
                      <td className="font-mono text-xs" title={tituloCfopSaida(cfg.cfop_venda_st)}>
                        {cfg.cfop_venda_st || '—'}
                      </td>
                      <td
                        className="text-xs text-muted-foreground max-w-[110px] truncate"
                        title={cfg.resumo_impostos.icms}
                      >
                        {cfg.resumo_impostos.icms || '—'}
                      </td>
                      <td className="text-xs text-muted-foreground">
                        {[
                          cfg.resumo_impostos.ipi ? `IPI ${cfg.resumo_impostos.ipi}` : null,
                          cfg.resumo_impostos.pis ? `PIS ${cfg.resumo_impostos.pis}` : null,
                          cfg.resumo_impostos.cofins
                            ? `COFINS ${cfg.resumo_impostos.cofins}`
                            : null,
                        ]
                          .filter(Boolean)
                          .join(' · ') || '—'}
                      </td>
                      <td>
                        <VigenciaStatusBadge
                          inicio={cfg.vigencia_inicio}
                          fim={cfg.vigencia_fim}
                          mostrarJanela
                        />
                      </td>
                      <td
                        className="text-xs max-w-[130px] truncate"
                        title={resumoEfeitosMatrizSaida(cfg)}
                      >
                        {resumoEfeitosMatrizSaida(cfg)}
                      </td>
                      <td>
                        <div className="flex flex-wrap items-center gap-1">
                          <span className={badgeClassStatusConfiguracaoSaida(cfg.status_configuracao)}>
                            {labelStatusConfiguracaoSaida(cfg.status_configuracao)}
                          </span>
                          {cfg.tem_reforma ? (
                            <span
                              className="erp-badge-secondary text-[9px]"
                              title={cfg.resumo_reforma || 'Reforma Tributária configurada'}
                            >
                              Reforma
                            </span>
                          ) : null}
                          {cfg.tem_recomendacoes_nfe ? (
                            <span
                              className="erp-badge-secondary text-[9px]"
                              title={`${cfg.qtd_recomendacoes_nfe ?? 0} recomendação(ões) NF-e/DANFE`}
                            >
                              Recomendações NF-e
                            </span>
                          ) : null}
                        </div>
                      </td>
                      <td>
                        <div className="flex flex-wrap justify-end gap-1">
                          <Link
                            to={`/regras-fiscais/saida/regras/${cfg.id}`}
                            className="erp-btn-ghost erp-btn-sm inline-flex items-center justify-center"
                            title="Editar regra"
                          >
                            <Pencil className="h-4 w-4" />
                          </Link>
                          <Link
                            to={buildSimuladorSaidaUrl({
                              uf_origem: cfg.uf_origem,
                              uf_destino: cfg.uf_destino,
                              ncm: ncmEscopo,
                            })}
                            className="erp-btn-ghost erp-btn-sm inline-flex items-center justify-center"
                            title="Simular regra no Simulador Dual-Tax"
                            data-testid={`btn-simular-regra-${cfg.id}`}
                          >
                            <Calculator className="h-4 w-4" />
                          </Link>
                          <button
                            type="button"
                            className="erp-btn-ghost erp-btn-sm inline-flex items-center justify-center"
                            title="Ver auditoria da regra"
                            data-testid={`btn-auditoria-regra-${cfg.id}`}
                            onClick={() =>
                              setAuditoriaAlvo({
                                modelName: 'regrafiscalsaida',
                                objectId: cfg.id,
                                titulo: cfg.label_configuracao || `Regra Saída #${cfg.id}`,
                              })
                            }
                          >
                            <History className="h-4 w-4" />
                          </button>
                          <button
                            type="button"
                            className="erp-btn-ghost erp-btn-sm text-destructive"
                            title="Excluir regra"
                            onClick={() => setExcluirPendente({ id: cfg.id, label: `Configuração de saída CFOP ${cfg.cfop_venda || '—'} · ${cfg.uf_origem || '*'} → ${cfg.uf_destino || '*'}` })}
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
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

      <AuditoriaReformaSecao alvo={auditoriaAlvo} onClose={() => setAuditoriaAlvo(null)} />
    </div>
  );
};

export default EscopoSaidaMatrizPage;
