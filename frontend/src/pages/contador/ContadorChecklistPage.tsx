import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, ClipboardCheck, Landmark } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import {
  contadorService,
  type ChecklistContador,
  type ChecklistItem,
} from '@/services/api/contador';
import { KpiCard, fmtData, mensagemErroApi } from '../estoque/shared';
import {
  SeletorCompetencia,
  StatusContadorBadge,
  competenciaAnterior,
  competenciaLabel,
} from './contadorShared';

const STATUS_OPCOES = [
  { value: 'PENDENTE', label: 'Pendente' },
  { value: 'EM_ANDAMENTO', label: 'Em andamento' },
  { value: 'CONCLUIDO', label: 'Concluído' },
  { value: 'NAO_APLICAVEL', label: 'Não se aplica' },
];

type Filtro = 'todos' | 'abertos' | 'vencidos' | 'concluidos';

/**
 * Checklist de fechamento por competência/empresa + obrigações SPED do
 * Contábil (M11) integradas na mesma tela, sem duplicar cadastro.
 * Contador externo (visualizador) só lê; quem altera é o interno.
 */
const ContadorChecklistPage = () => {
  const navigate = useNavigate();
  const inicial = useMemo(competenciaAnterior, []);
  const [ano, setAno] = useState(inicial.ano);
  const [mes, setMes] = useState(inicial.mes);
  const [dados, setDados] = useState<ChecklistContador | null>(null);
  const [filtro, setFiltro] = useState<Filtro>('todos');
  const [erro, setErro] = useState('');
  const [salvandoId, setSalvandoId] = useState<number | null>(null);

  const carregar = useCallback(async () => {
    try {
      setDados(await contadorService.checklist(ano, mes));
      setErro('');
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível carregar o checklist.'));
    }
  }, [ano, mes]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  async function alterarStatus(item: ChecklistItem, status: string) {
    setSalvandoId(item.id);
    setErro('');
    try {
      const atualizado = await contadorService.atualizarChecklistItem(item.id, {
        status,
      });
      setDados((atual) =>
        atual
          ? {
              ...atual,
              itens: atual.itens.map((i) => (i.id === item.id ? atualizado : i)),
            }
          : atual,
      );
    } catch (e) {
      setErro(
        mensagemErroApi(
          e,
          'Não foi possível alterar o item. Contador externo tem acesso somente leitura.',
        ),
      );
    } finally {
      setSalvandoId(null);
    }
  }

  const itens = dados?.itens ?? [];
  const concluidos = itens.filter((i) =>
    ['CONCLUIDO', 'NAO_APLICAVEL'].includes(i.status),
  ).length;
  const vencidos = itens.filter((i) => i.vencido).length;
  const abertos = itens.length - concluidos;
  const visiveis = itens.filter((item) => {
    if (filtro === 'abertos') return !['CONCLUIDO', 'NAO_APLICAVEL'].includes(item.status);
    if (filtro === 'vencidos') return item.vencido;
    if (filtro === 'concluidos') return ['CONCLUIDO', 'NAO_APLICAVEL'].includes(item.status);
    return true;
  });

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Lista de conferência do fechamento</h1>
      <p className="mt-1.5 max-w-[880px] text-[15.5px] text-muted-foreground">
        Obrigações do mês por empresa, com prazo e responsável (interno ou
        contador), e as obrigações SPED do Contábil integradas. Clique no
        status para atualizar — contador externo só visualiza.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Competência do checklist">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <SeletorCompetencia
            ano={ano}
            mes={mes}
            onChange={(novoAno, novoMes) => {
              setAno(novoAno);
              setMes(novoMes);
            }}
          />
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filtrar itens">
            {(
              [
                ['todos', `Todos (${itens.length})`],
                ['abertos', `Abertos (${abertos})`],
                ['vencidos', `Vencidos (${vencidos})`],
                ['concluidos', `Concluídos (${concluidos})`],
              ] as [Filtro, string][]
            ).map(([valor, rotulo]) => (
              <button
                key={valor}
                type="button"
                aria-pressed={filtro === valor}
                className={`rounded-full px-3 py-1.5 text-[13px] font-semibold ${
                  filtro === valor
                    ? 'bg-nexus-petrol text-white'
                    : 'bg-muted text-muted-foreground'
                }`}
                onClick={() => setFiltro(valor)}
              >
                {rotulo}
              </button>
            ))}
          </div>
        </div>
        <p className="mt-3 text-[13px] text-muted-foreground">
          {competenciaLabel(ano, mes)}
          {dados ? ` · ${dados.empresas.length} empresa(s) no escopo` : ''}
        </p>
      </section>

      {dados ? (
        <section aria-label="Resumo do checklist" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <KpiCard
            icon={<ClipboardCheck className="h-4 w-4" />}
            label="Itens da competência"
            value={String(itens.length)}
            detail={`${abertos} aberto(s)`}
          />
          <KpiCard
            icon={<CheckCircle2 className="h-4 w-4" />}
            label="Concluídos"
            value={`${concluidos}/${itens.length}`}
            detail={itens.length ? `${Math.round((concluidos / itens.length) * 100)}% do fechamento` : ''}
            tom={abertos === 0 ? 'positivo' : 'alerta'}
          />
          <KpiCard
            icon={<Landmark className="h-4 w-4" />}
            label="Obrigações SPED"
            value={String(dados.obrigacoes_sped.length)}
            detail={`${dados.obrigacoes_sped.filter((o) => o.vencido).length} vencida(s)`}
            tom={dados.obrigacoes_sped.some((o) => o.vencido) ? 'erro' : 'positivo'}
          />
        </section>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Itens do checklist">
        <div className="overflow-x-auto">
          <DataTable className="min-w-[980px]">
            <thead>
              <tr>
                <th>Item</th>
                <th>Empresa</th>
                <th>Categoria</th>
                <th>Responsável</th>
                <th>Prazo</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {visiveis.map((item) => (
                <tr key={item.id}>
                  <td>
                    <div className="min-w-[260px] max-w-[440px]">
                      <div className="truncate whitespace-nowrap text-[14.5px] font-semibold text-nexus-petrol" title={item.titulo}>
                        {item.titulo}
                      </div>
                      <div className="truncate text-xs text-muted-foreground" title={item.descricao}>
                        {item.descricao}
                        {item.concluido_por_nome ? ` · concluído por ${item.concluido_por_nome}` : ''}
                      </div>
                    </div>
                  </td>
                  <td>
                    <span className="block max-w-[200px] truncate whitespace-nowrap" title={item.empresa_nome}>
                      {item.empresa_nome}
                    </span>
                  </td>
                  <td className="whitespace-nowrap">{item.categoria_label}</td>
                  <td className="whitespace-nowrap">{item.responsavel_label}</td>
                  <td className="whitespace-nowrap tabular-nums">
                    {item.prazo ? fmtData(item.prazo) : '—'}
                  </td>
                  <td>
                    <div className="flex items-center gap-2">
                      <StatusContadorBadge
                        status={item.status}
                        label={item.status_label}
                        vencido={item.vencido}
                      />
                      <select
                        aria-label={`Alterar status de ${item.titulo}`}
                        className="rounded-[8px] border border-border bg-card px-2 py-1 text-[12.5px]"
                        value={item.status}
                        disabled={salvandoId === item.id}
                        onChange={(e) => void alterarStatus(item, e.target.value)}
                      >
                        {STATUS_OPCOES.map((opcao) => (
                          <option key={opcao.value} value={opcao.value}>
                            {opcao.label}
                          </option>
                        ))}
                      </select>
                    </div>
                  </td>
                </tr>
              ))}
              {visiveis.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-muted-foreground">
                    Nenhum item neste filtro.
                  </td>
                </tr>
              ) : null}
            </tbody>
          </DataTable>
        </div>
      </section>

      {dados ? (
        <section className="nexus-card mt-6 p-5" aria-label="Obrigações SPED integradas">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-base font-semibold text-nexus-petrol">
              <Landmark className="h-4 w-4" aria-hidden /> Obrigações SPED (Contábil)
            </h2>
            <button
              type="button"
              className="text-[13.5px] font-semibold text-nexus-petrol underline"
              onClick={() => navigate('/contabil/sped')}
            >
              Abrir SPED no Contábil
            </button>
          </div>
          {dados.obrigacoes_sped.length === 0 ? (
            <p className="mt-3 text-[14px] text-muted-foreground">
              Nenhuma obrigação SPED cadastrada nesta competência. Cadastre
              em Contábil &gt; SPED para controlar EFD, ECD e Reinf — o
              checklist só acompanha, sem duplicar.
            </p>
          ) : (
            <div className="mt-3 overflow-x-auto">
              <DataTable className="min-w-[820px]">
                <thead>
                  <tr>
                    <th>Obrigação</th>
                    <th>Empresa</th>
                    <th>Prazo</th>
                    <th>Arquivo</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {dados.obrigacoes_sped.map((obrigacao) => (
                    <tr
                      key={obrigacao.id}
                      className="cursor-pointer"
                      title="Abrir no Contábil"
                      onClick={() => navigate(obrigacao.rota)}
                    >
                      <td className="whitespace-nowrap font-semibold text-nexus-petrol">
                        {obrigacao.tipo_label} · {obrigacao.competencia}
                      </td>
                      <td>
                        <span className="block max-w-[220px] truncate whitespace-nowrap" title={obrigacao.empresa_nome}>
                          {obrigacao.empresa_nome}
                        </span>
                      </td>
                      <td className="whitespace-nowrap tabular-nums">
                        {obrigacao.prazo ? fmtData(obrigacao.prazo) : '—'}
                      </td>
                      <td className="tabular-nums">
                        {obrigacao.arquivo_nome || '—'}
                        {obrigacao.linhas ? ` · ${obrigacao.linhas} linhas` : ''}
                      </td>
                      <td>
                        <StatusContadorBadge
                          status={obrigacao.status}
                          label={obrigacao.status_label}
                          vencido={obrigacao.vencido}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </DataTable>
            </div>
          )}
        </section>
      ) : null}
    </div>
  );
};

export default ContadorChecklistPage;
