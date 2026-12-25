import { useEffect, useState, type FormEvent } from 'react';
import { Check, Plus, Send } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { NexusButton } from '@/components/nexus';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { FormField } from '@/components/nexus/FormField';
import { DateInput, NumberInput, SelectInput, TextInput } from '@/components/nexus/inputs';
import { CadastroKpi } from '@/components/cadastros/CadastroResumo';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { FilterBar } from '@/components/list/FilterBar';
import { DedicatedSection } from '@/components/pattern/DedicatedSection';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import type { ListQueryParams } from '@/lib/apiList';
import { getEmpresaAtivaAtual } from '@/lib/empresaAtiva';
import { empresasService } from '@/services/api/empresas';
import { rhService, type Obrigacao } from '@/services/api/rh';
import type { Empresa } from '@/types';
import {
  BannerAviso,
  BannerErro,
  BannerSucesso,
  OPCOES_TIPO_OBRIGACAO,
  SecaoCard,
  competenciaAtual,
  competenciaRotulo,
  dataBr,
  mensagemErro,
  moeda,
  numero,
  rotulo,
  useDados,
} from './rhShared';

const fetchObrigacoes = (params: ListQueryParams) => rhService.listarObrigacoes(params);

const OPCOES_STATUS = ['PENDENTE', 'CONFERIDA', 'ENTREGUE', 'ATRASADA'].map((v) => ({
  value: v,
  label: rotulo(v),
}));

/** Obrigações: prazos/status, marcar conferida/entregue e provisões do mês.
 * Controle de prazos e conferência — nada é transmitido ao eSocial/Reinf. */
export default function RhObrigacoesPage() {
  const atual = competenciaAtual();
  const [criando, setCriando] = useState(false);
  const [empresas, setEmpresas] = useState<Empresa[]>([]);
  const [erroAcao, setErroAcao] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [form, setForm] = useState({
    empresa: '',
    competencia_ano: String(atual.ano),
    competencia_mes: String(atual.mes),
    tipo: 'ESOCIAL_S1200',
    prazo: '',
    observacao: '',
  });

  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, filters, setFilter, loading, error, reload,
  } = usePaginatedList<Obrigacao>({ fetchPage: fetchObrigacoes });

  const provisoes = useDados(
    () =>
      rhService
        .listarProvisoes({ competencia_ano: atual.ano, competencia_mes: atual.mes })
        .catch(() => rhService.listarProvisoes().catch(() => [])),
    [],
  );

  useEffect(() => {
    empresasService
      .getAll()
      .then((lista) => {
        setEmpresas(lista);
        const ativa = getEmpresaAtivaAtual();
        if (ativa && /^\d+$/.test(ativa)) setForm((f) => ({ ...f, empresa: ativa }));
        else if (lista.length === 1) setForm((f) => ({ ...f, empresa: String(lista[0].id) }));
      })
      .catch(() => setEmpresas([]));
  }, []);

  const provisoesMes = (provisoes.dados || []).filter(
    (p) => p.competencia_ano === atual.ano && p.competencia_mes === atual.mes,
  );
  const totalProvisoes = provisoesMes.reduce((soma, p) => soma + numero(p.valor), 0);
  const pendentes = items.filter((o) => o.status === 'PENDENTE' || o.status === 'ATRASADA').length;

  const criar = async (event: FormEvent) => {
    event.preventDefault();
    setErroAcao(null);
    setAviso(null);
    if (!form.prazo) return setErroAcao('Informe o prazo da obrigação.');
    setSalvando(true);
    try {
      await rhService.criarObrigacao({
        empresa: form.empresa ? Number(form.empresa) : undefined,
        competencia_ano: Number(form.competencia_ano),
        competencia_mes: Number(form.competencia_mes),
        tipo: form.tipo,
        prazo: form.prazo,
        observacao: form.observacao.trim(),
      });
      setCriando(false);
      setAviso('Obrigação registrada para acompanhamento do prazo.');
      await reload();
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível registrar a obrigação.'));
    } finally {
      setSalvando(false);
    }
  };

  const marcar = async (obrigacao: Obrigacao, status: string) => {
    setErroAcao(null);
    setAviso(null);
    try {
      await rhService.marcarObrigacao(obrigacao.id, status);
      setAviso(`${rotulo(obrigacao.tipo)} marcada como ${rotulo(status).toLowerCase()}.`);
      await reload();
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível atualizar a obrigação.'));
    }
  };

  return (
    <div>
      <BannerAviso>
        Controle de prazos e conferência — nada é transmitido ao eSocial/Reinf pelo ERP. A entrega oficial continua
        com o contador; aqui você acompanha e marca o que já foi conferido/entregue.
      </BannerAviso>
      <BannerSucesso mensagem={aviso} />
      <BannerErro mensagem={erroAcao && !criando ? erroAcao : null} />

      <div className="mb-3.5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
        <CadastroKpi
          rotulo="Obrigações pendentes (página)"
          valor={String(pendentes)}
          detalhe="pendentes ou atrasadas aguardando conferência"
        />
        <CadastroKpi
          rotulo={`Provisões · ${competenciaRotulo(atual.ano, atual.mes)}`}
          valor={moeda(totalProvisoes)}
          detalhe={
            provisoesMes.length
              ? provisoesMes.map((p) => `${rotulo(p.tipo)} ${moeda(p.valor)}`).join(' · ')
              : 'sem provisão calculada no mês'
          }
        />
        <CadastroKpi
          rotulo="Próximo prazo"
          valor={
            items
              .filter((o) => o.status === 'PENDENTE' || o.status === 'ATRASADA')
              .map((o) => o.prazo)
              .sort()[0]
              ? dataBr(
                  items
                    .filter((o) => o.status === 'PENDENTE' || o.status === 'ATRASADA')
                    .map((o) => o.prazo)
                    .sort()[0],
                )
              : '—'
          }
          detalhe="data mais próxima entre as pendentes"
        />
      </div>

      {criando ? (
        <DedicatedSection
          title="Nova obrigação"
          description="Registre o prazo para acompanhar a conferência/entrega pelo contador."
          onClose={() => setCriando(false)}
          closeLabel="Voltar para obrigações"
          className="mb-3.5"
        >
          <BannerErro mensagem={erroAcao} />
          <form onSubmit={criar} className="grid gap-4 md:grid-cols-2">
            <FormField label="Tipo" required>
              <SelectInput value={form.tipo} onChange={(e) => setForm((f) => ({ ...f, tipo: e.target.value }))}>
                {OPCOES_TIPO_OBRIGACAO.map((opcao) => (
                  <option key={opcao.value} value={opcao.value}>
                    {opcao.label}
                  </option>
                ))}
              </SelectInput>
            </FormField>
            <FormField label="Empresa" helperText="Pré-selecionada pela empresa ativa do topo.">
              <SelectInput value={form.empresa} onChange={(e) => setForm((f) => ({ ...f, empresa: e.target.value }))}>
                <option value="">Empresa ativa</option>
                {empresas.map((empresa) => (
                  <option key={empresa.id} value={empresa.id}>
                    {empresa.nome_fantasia || empresa.razao_social}
                  </option>
                ))}
              </SelectInput>
            </FormField>
            <div className="grid grid-cols-2 gap-3">
              <FormField label="Competência (mês)" required>
                <SelectInput
                  value={form.competencia_mes}
                  onChange={(e) => setForm((f) => ({ ...f, competencia_mes: e.target.value }))}
                >
                  {Array.from({ length: 12 }, (_, i) => i + 1).map((mes) => (
                    <option key={mes} value={mes}>
                      {competenciaRotulo(2000, mes).split('/')[0]}
                    </option>
                  ))}
                </SelectInput>
              </FormField>
              <FormField label="Competência (ano)" required>
                <NumberInput
                  min="2000"
                  max="2100"
                  value={form.competencia_ano}
                  onChange={(e) => setForm((f) => ({ ...f, competencia_ano: e.target.value }))}
                />
              </FormField>
            </div>
            <FormField label="Prazo" required>
              <DateInput value={form.prazo} onChange={(e) => setForm((f) => ({ ...f, prazo: e.target.value }))} />
            </FormField>
            <FormField label="Observação" className="md:col-span-2">
              <TextInput
                value={form.observacao}
                onChange={(e) => setForm((f) => ({ ...f, observacao: e.target.value }))}
                placeholder="Ex.: aguardando retorno do contador"
              />
            </FormField>
            <div className="flex gap-2 md:col-span-2 sm:justify-end">
              <NexusButton type="button" variant="outline" onClick={() => setCriando(false)}>
                Cancelar
              </NexusButton>
              <NexusButton type="submit" variant="primary" disabled={salvando}>
                <Plus className="h-4 w-4" aria-hidden />
                {salvando ? 'Registrando…' : 'Registrar obrigação'}
              </NexusButton>
            </div>
          </form>
        </DedicatedSection>
      ) : null}

      <ListPageShell
        title="Obrigações"
        description="Prazos de eSocial, Reinf, DCTFWeb e guias, com conferência registrada."
        onAdd={() => setCriando(true)}
        addLabel="Nova obrigação"
        searchValue={search}
        onSearch={setSearch}
        searchPlaceholder="Buscar obrigação…"
        loading={loading}
        error={error}
        empty={items.length === 0}
        emptyTitle="Nenhuma obrigação registrada."
        emptyMessage="Registre os prazos do mês para não perder conferência nem entrega."
        emptyActionLabel="Nova obrigação"
        onEmptyAction={() => setCriando(true)}
        onRetry={() => void reload()}
        pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
        filters={
          <FilterBar
            filters={[
              { key: 'tipo', label: 'Tipo', value: filters.tipo || '', options: OPCOES_TIPO_OBRIGACAO },
              { key: 'status', label: 'Status', value: filters.status || '', options: OPCOES_STATUS },
            ]}
            onChange={setFilter}
            onClear={() => {
              setFilter('tipo', '');
              setFilter('status', '');
            }}
          />
        }
      >
        <DataTable mobileMode="cards">
          <thead>
            <tr>
              <th>Obrigação</th>
              <th>Competência</th>
              <th>Prazo</th>
              <th>Status</th>
              <th className="w-64">Ações</th>
            </tr>
          </thead>
          <tbody>
            {items.map((obrigacao) => (
              <tr key={obrigacao.id}>
                <td className="max-w-[280px]">
                  <div className="truncate whitespace-nowrap font-semibold text-nexus-petrol">
                    {rotulo(obrigacao.tipo)}
                  </div>
                  <div className="truncate text-xs text-muted-foreground">
                    {[obrigacao.empresa_nome, obrigacao.observacao].filter(Boolean).join(' · ')}
                  </div>
                </td>
                <td className="whitespace-nowrap">
                  {competenciaRotulo(obrigacao.competencia_ano, obrigacao.competencia_mes)}
                </td>
                <td className="whitespace-nowrap font-medium tabular-nums">{dataBr(obrigacao.prazo)}</td>
                <td>
                  <StatusBadge status={obrigacao.status} label={rotulo(obrigacao.status)} />
                </td>
                <td>
                  <div className="flex flex-wrap gap-1.5">
                    {obrigacao.status !== 'CONFERIDA' && obrigacao.status !== 'ENTREGUE' ? (
                      <NexusButton type="button" variant="outline" size="sm" onClick={() => void marcar(obrigacao, 'CONFERIDA')}>
                        <Check className="h-4 w-4" aria-hidden />
                        Conferida
                      </NexusButton>
                    ) : null}
                    {obrigacao.status !== 'ENTREGUE' ? (
                      <NexusButton type="button" variant="outline" size="sm" onClick={() => void marcar(obrigacao, 'ENTREGUE')}>
                        <Send className="h-4 w-4" aria-hidden />
                        Entregue
                      </NexusButton>
                    ) : (
                      <span className="text-xs text-muted-foreground">concluída</span>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      </ListPageShell>

      <SecaoCard
        titulo="Provisões do mês"
        descricao="Férias e 13º acumulados na competência (somente leitura, gerados pelo cálculo da folha)."
        className="mt-3.5"
      >
        {provisoesMes.length ? (
          <ul className="divide-y divide-border">
            {provisoesMes.map((provisao) => (
              <li key={provisao.id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                <span className="font-medium text-nexus-petrol">{rotulo(provisao.tipo)}</span>
                <span className="font-semibold tabular-nums">{moeda(provisao.valor)}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">
            Nenhuma provisão calculada para {competenciaRotulo(atual.ano, atual.mes)}. Calcule a folha do mês para
            gerar as provisões.
          </p>
        )}
      </SecaoCard>
    </div>
  );
}
