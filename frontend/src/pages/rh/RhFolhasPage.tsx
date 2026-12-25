import { useEffect, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useNavigate } from 'react-router-dom';
import { Plus } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { NexusButton } from '@/components/nexus';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { FormField } from '@/components/nexus/FormField';
import { DateInput, NumberInput, SelectInput } from '@/components/nexus/inputs';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { FilterBar } from '@/components/list/FilterBar';
import { DedicatedSection } from '@/components/pattern/DedicatedSection';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import type { ListQueryParams } from '@/lib/apiList';
import { getEmpresaAtivaAtual } from '@/lib/empresaAtiva';
import { empresasService } from '@/services/api/empresas';
import { rhService, type Folha } from '@/services/api/rh';
import type { Empresa } from '@/types';
import {
  BannerErro,
  OPCOES_STATUS_FOLHA,
  OPCOES_TIPO_FOLHA,
  competenciaAtual,
  competenciaRotulo,
  dataBr,
  mensagemErro,
  moeda,
  rotulo,
} from './rhShared';

const fetchFolhas = (params: ListQueryParams) => rhService.listarFolhas(params);

/** Folhas por competência/tipo/status com totais; criar em seção dedicada. */
export default function RhFolhasPage() {
  const [searchParams] = useSearchParams();
  const vinculoUrl = searchParams.get('vinculo') || '';
  const navigate = useNavigate();
  const atual = competenciaAtual();
  const [criando, setCriando] = useState(false);
  const [empresas, setEmpresas] = useState<Empresa[]>([]);
  const [erroCriar, setErroCriar] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [form, setForm] = useState({
    empresa: '',
    competencia_ano: String(atual.ano),
    competencia_mes: String(atual.mes),
    tipo: 'MENSAL',
    data_pagamento: '',
  });

  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, filters, setFilter, loading, error, reload,
  } = usePaginatedList<Folha>({ fetchPage: fetchFolhas, initialFilters: vinculoUrl ? { vinculo: vinculoUrl } : {} });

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

  const temFiltros = Boolean(search.trim() || filters.tipo || filters.status);
  const limparFiltros = () => {
    setSearch('');
    setFilter('tipo', '');
    setFilter('status', '');
  };

  const criar = async (event: FormEvent) => {
    event.preventDefault();
    setErroCriar(null);
    if (!form.empresa) return setErroCriar('Selecione a empresa da folha (ou ative uma empresa no topo).');
    setSalvando(true);
    try {
      const folha = await rhService.criarFolha({
        empresa: Number(form.empresa),
        competencia_ano: Number(form.competencia_ano),
        competencia_mes: Number(form.competencia_mes),
        tipo: form.tipo,
        data_pagamento: form.data_pagamento || undefined,
      });
      navigate(`/rh/folhas/${folha.id}`);
    } catch (err) {
      setErroCriar(mensagemErro(err, 'Não foi possível criar a folha.'));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div>
      {criando ? (
        <DedicatedSection
          title="Nova folha de pagamento"
          description="A folha nasce aberta; o cálculo entra os vínculos ativos da empresa na competência."
          onClose={() => setCriando(false)}
          closeLabel="Voltar para folhas"
          className="mb-3.5"
        >
          <BannerErro mensagem={erroCriar} />
          <form onSubmit={criar} className="grid gap-4 md:grid-cols-2">
            <FormField label="Empresa" required helperText="Pré-selecionada pela empresa ativa do topo.">
              <SelectInput value={form.empresa} onChange={(e) => setForm((f) => ({ ...f, empresa: e.target.value }))}>
                <option value="">Selecione…</option>
                {empresas.map((empresa) => (
                  <option key={empresa.id} value={empresa.id}>
                    {empresa.nome_fantasia || empresa.razao_social}
                  </option>
                ))}
              </SelectInput>
            </FormField>
            <FormField label="Tipo de folha" required>
              <SelectInput value={form.tipo} onChange={(e) => setForm((f) => ({ ...f, tipo: e.target.value }))}>
                {OPCOES_TIPO_FOLHA.map((opcao) => (
                  <option key={opcao.value} value={opcao.value}>
                    {opcao.label}
                  </option>
                ))}
              </SelectInput>
            </FormField>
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
            <FormField label="Data de pagamento">
              <DateInput
                value={form.data_pagamento}
                onChange={(e) => setForm((f) => ({ ...f, data_pagamento: e.target.value }))}
              />
            </FormField>
            <div className="flex items-end justify-end gap-2">
              <NexusButton type="button" variant="outline" onClick={() => setCriando(false)}>
                Cancelar
              </NexusButton>
              <NexusButton type="submit" variant="primary" disabled={salvando}>
                <Plus className="h-4 w-4" aria-hidden />
                {salvando ? 'Criando…' : 'Criar folha'}
              </NexusButton>
            </div>
          </form>
        </DedicatedSection>
      ) : null}

      <ListPageShell
        title="Folhas de pagamento"
        description="Competências calculadas, fechadas e pagas, com líquido e custo total."
        onAdd={() => setCriando(true)}
        addLabel="Nova folha"
        searchValue={search}
        onSearch={setSearch}
        searchPlaceholder="Buscar folha…"
        loading={loading}
        error={error}
        empty={items.length === 0}
        emptyTitle="Nenhuma folha encontrada."
        emptyMessage="Crie a folha da competência para calcular os holerites dos vínculos ativos."
        emptyActionLabel={temFiltros ? 'Limpar filtros' : 'Nova folha'}
        onEmptyAction={temFiltros ? limparFiltros : () => setCriando(true)}
        onRetry={() => void reload()}
        pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
        filters={
          <FilterBar
            filters={[
              { key: 'tipo', label: 'Tipo', value: filters.tipo || '', options: OPCOES_TIPO_FOLHA },
              { key: 'status', label: 'Status', value: filters.status || '', options: OPCOES_STATUS_FOLHA },
            ]}
            onChange={setFilter}
            onClear={limparFiltros}
          />
        }
      >
        <DataTable mobileMode="cards">
          <thead>
            <tr>
              <th>Competência</th>
              <th>Tipo</th>
              <th>Pagamento</th>
              <th className="text-right">Proventos</th>
              <th className="text-right">Descontos</th>
              <th className="text-right">Líquido</th>
              <th className="text-right">Custo total</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {items.map((folha) => (
              <tr
                key={folha.id}
                className="cursor-pointer"
                title="Abrir folha"
                onClick={() => navigate(`/rh/folhas/${folha.id}`)}
              >
                <td>
                  <div className="truncate whitespace-nowrap font-semibold text-nexus-petrol">
                    {competenciaRotulo(folha.competencia_ano, folha.competencia_mes)}
                  </div>
                  <div className="truncate text-xs text-muted-foreground">{folha.empresa_nome || ''}</div>
                </td>
                <td className="whitespace-nowrap">{rotulo(folha.tipo)}</td>
                <td className="whitespace-nowrap tabular-nums">{dataBr(folha.data_pagamento)}</td>
                <td className="whitespace-nowrap text-right tabular-nums">{moeda(folha.total_proventos)}</td>
                <td className="whitespace-nowrap text-right tabular-nums">{moeda(folha.total_descontos)}</td>
                <td className="whitespace-nowrap text-right font-semibold tabular-nums">{moeda(folha.total_liquido)}</td>
                <td className="whitespace-nowrap text-right tabular-nums">{moeda(folha.custo_total)}</td>
                <td>
                  <StatusBadge status={folha.status} label={rotulo(folha.status)} />
                </td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      </ListPageShell>
    </div>
  );
}
