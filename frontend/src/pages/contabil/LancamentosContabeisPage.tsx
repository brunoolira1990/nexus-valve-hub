import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { BookOpen } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { contabilOnda2Service } from '@/services/api/contabilOnda2';
import type { LancamentoContabil } from '@/types/contabilOnda2';
import { inputClass } from '../estoque/shared';
import {
  LinhaLancamento,
  SeletorCompetencia,
  competenciaLabel,
} from './ContabilPainelPage';

/** Lista de lançamentos contábeis (Módulo 11) — busca, status e competência. */
const LancamentosContabeisPage = () => {
  const navigate = useNavigate();
  const agora = new Date();
  const [ano, setAno] = useState(agora.getFullYear());
  const [mes, setMes] = useState(agora.getMonth() + 1);
  const [filtrarPeriodo, setFiltrarPeriodo] = useState(true);
  const [busca, setBusca] = useState('');
  const [statusFiltro, setStatusFiltro] = useState('');
  const [lancamentos, setLancamentos] = useState<LancamentoContabil[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState('');

  const carregar = useCallback(async () => {
    setCarregando(true);
    try {
      setLancamentos(
        await contabilOnda2Service.listLancamentos({
          search: busca || undefined,
          status: statusFiltro || undefined,
          ano: filtrarPeriodo ? ano : undefined,
          mes: filtrarPeriodo ? mes : undefined,
        }),
      );
      setErro('');
    } catch {
      setErro('Não foi possível carregar os lançamentos. Tente recarregar a página.');
    } finally {
      setCarregando(false);
    }
  }, [busca, statusFiltro, filtrarPeriodo, ano, mes]);

  useEffect(() => {
    const timer = window.setTimeout(() => void carregar(), 300);
    return () => window.clearTimeout(timer);
  }, [carregar]);

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Lançamentos Contábeis</h1>
      <p className="mt-1.5 max-w-[880px] text-[15.5px] text-muted-foreground">
        Lançamentos manuais e automáticos da contabilidade. Rascunho ainda não
        entra nos relatórios: confira as partidas no detalhe e poste para valer
        no balancete, na DRE e no balanço.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Lançamentos contábeis">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <SeletorCompetencia
            ano={ano}
            mes={mes}
            onChange={(novoAno, novoMes) => {
              setAno(novoAno);
              setMes(novoMes);
              setFiltrarPeriodo(true);
            }}
          />
          <button
            type="button"
            className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white"
            onClick={() => navigate('/contabil/lancamentos/novo')}
          >
            Novo lançamento
          </button>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <input
            aria-label="Buscar lançamento contábil"
            className={`${inputClass} max-w-[380px]`}
            placeholder="Buscar por número, histórico ou referência…"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
          />
          <select
            aria-label="Filtrar lançamentos por status"
            className={`${inputClass} max-w-[220px]`}
            value={statusFiltro}
            onChange={(e) => setStatusFiltro(e.target.value)}
          >
            <option value="">Todos os status</option>
            <option value="RASCUNHO">Rascunho</option>
            <option value="POSTADO">Postado</option>
            <option value="ESTORNADO">Estornado</option>
          </select>
          <label className="flex items-center gap-2 text-[13.5px] font-medium">
            <input
              type="checkbox"
              aria-label="Filtrar por competência"
              checked={filtrarPeriodo}
              onChange={(e) => setFiltrarPeriodo(e.target.checked)}
            />
            Só {competenciaLabel(ano, mes)}
          </label>
        </div>

        {carregando && lancamentos.length === 0 ? (
          <p className="mt-4 text-[14px] text-muted-foreground">
            Carregando lançamentos…
          </p>
        ) : lancamentos.length === 0 ? (
          <p className="mt-4 flex items-center gap-2 text-[14px] text-muted-foreground">
            <BookOpen className="h-4 w-4" />
            Nenhum lançamento encontrado
            {filtrarPeriodo ? ` em ${competenciaLabel(ano, mes)}` : ''}. Gere os
            automáticos no painel ou crie um lançamento manual.
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <DataTable className="min-w-[860px]">
              <thead>
                <tr>
                  <th>Histórico</th>
                  <th>Data</th>
                  <th>Origem</th>
                  <th>Valor total</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {lancamentos.map((lancamento) => (
                  <LinhaLancamento
                    key={lancamento.id}
                    lancamento={lancamento}
                    onAbrir={(id) => navigate(`/contabil/lancamentos/${id}`)}
                  />
                ))}
              </tbody>
            </DataTable>
          </div>
        )}
      </section>
    </div>
  );
};

export default LancamentosContabeisPage;
