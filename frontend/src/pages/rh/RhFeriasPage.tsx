import { useEffect, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Check, Plus } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { NexusButton } from '@/components/nexus';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { FormField } from '@/components/nexus/FormField';
import { DateInput, NumberInput, SelectInput } from '@/components/nexus/inputs';
import { CadastroIdentidade } from '@/components/cadastros/CadastroResumo';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { FilterBar } from '@/components/list/FilterBar';
import { DedicatedSection } from '@/components/pattern/DedicatedSection';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import type { ListQueryParams } from '@/lib/apiList';
import { rhService, type Ferias, type VinculoRh } from '@/services/api/rh';
import { BannerErro, BannerSucesso, dataBr, mensagemErro, moeda, rotulo } from './rhShared';

const fetchFerias = (params: ListQueryParams) => rhService.listarFerias(params);

const OPCOES_STATUS = ['PROGRAMADA', 'APROVADA', 'GOZADA', 'CANCELADA'].map((v) => ({
  value: v,
  label: rotulo(v),
}));

/** Férias: lista, programar em seção dedicada e aprovar. */
export default function RhFeriasPage() {
  const [searchParams] = useSearchParams();
  const vinculoUrl = searchParams.get('vinculo') || '';
  const [programando, setProgramando] = useState(false);
  const [vinculos, setVinculos] = useState<VinculoRh[]>([]);
  const [erroAcao, setErroAcao] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [form, setForm] = useState({
    vinculo: vinculoUrl,
    periodo_aquisitivo_inicio: '',
    periodo_aquisitivo_fim: '',
    inicio: '',
    fim: '',
    dias: '30',
    dias_abono: '0',
  });

  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, filters, setFilter, loading, error, reload,
  } = usePaginatedList<Ferias>({ fetchPage: fetchFerias, initialFilters: vinculoUrl ? { vinculo: vinculoUrl } : {} });

  useEffect(() => {
    rhService.vinculosParaSelect().then(setVinculos).catch(() => setVinculos([]));
  }, []);

  const programar = async (event: FormEvent) => {
    event.preventDefault();
    setErroAcao(null);
    setAviso(null);
    if (!form.vinculo) return setErroAcao('Selecione o colaborador.');
    if (!form.inicio || !form.fim) return setErroAcao('Informe início e fim das férias.');
    setSalvando(true);
    try {
      await rhService.criarFerias({
        vinculo: Number(form.vinculo),
        periodo_aquisitivo_inicio: form.periodo_aquisitivo_inicio || undefined,
        periodo_aquisitivo_fim: form.periodo_aquisitivo_fim || undefined,
        inicio: form.inicio,
        fim: form.fim,
        dias: Number(form.dias || 0),
        dias_abono: Number(form.dias_abono || 0),
      });
      setProgramando(false);
      setAviso('Férias programadas. Aprove para travar o período e calcular os valores.');
      await reload();
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível programar as férias.'));
    } finally {
      setSalvando(false);
    }
  };

  const aprovar = async (ferias: Ferias) => {
    setErroAcao(null);
    setAviso(null);
    try {
      await rhService.aprovarFerias(ferias.id);
      setAviso(`Férias de ${ferias.vinculo_nome} aprovadas.`);
      await reload();
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível aprovar as férias.'));
    }
  };

  return (
    <div>
      <BannerSucesso mensagem={aviso} />
      <BannerErro mensagem={erroAcao && !programando ? erroAcao : null} />
      {programando ? (
        <DedicatedSection
          title="Programar férias"
          description="Período de gozo e dias vendidos (abono), se houver. Os valores são calculados pelo backend."
          onClose={() => setProgramando(false)}
          closeLabel="Voltar para férias"
          className="mb-3.5"
        >
          <BannerErro mensagem={erroAcao} />
          <form onSubmit={programar} className="grid gap-4 md:grid-cols-2">
            <FormField label="Colaborador" required>
              <SelectInput value={form.vinculo} onChange={(e) => setForm((f) => ({ ...f, vinculo: e.target.value }))}>
                <option value="">Selecione…</option>
                {vinculos.map((vinculo) => (
                  <option key={vinculo.id} value={vinculo.id}>
                    {vinculo.colaborador_nome}
                    {vinculo.departamento ? ` · ${vinculo.departamento}` : ''}
                  </option>
                ))}
              </SelectInput>
            </FormField>
            <div className="grid grid-cols-2 gap-3">
              <FormField label="Início do gozo" required>
                <DateInput value={form.inicio} onChange={(e) => setForm((f) => ({ ...f, inicio: e.target.value }))} />
              </FormField>
              <FormField label="Fim do gozo" required>
                <DateInput value={form.fim} onChange={(e) => setForm((f) => ({ ...f, fim: e.target.value }))} />
              </FormField>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <FormField label="Dias de férias" required>
                <NumberInput min="1" max="30" value={form.dias} onChange={(e) => setForm((f) => ({ ...f, dias: e.target.value }))} />
              </FormField>
              <FormField label="Dias de abono (vendidos)">
                <NumberInput min="0" max="10" value={form.dias_abono} onChange={(e) => setForm((f) => ({ ...f, dias_abono: e.target.value }))} />
              </FormField>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <FormField label="Aquisitivo: início">
                <DateInput
                  value={form.periodo_aquisitivo_inicio}
                  onChange={(e) => setForm((f) => ({ ...f, periodo_aquisitivo_inicio: e.target.value }))}
                />
              </FormField>
              <FormField label="Aquisitivo: fim">
                <DateInput
                  value={form.periodo_aquisitivo_fim}
                  onChange={(e) => setForm((f) => ({ ...f, periodo_aquisitivo_fim: e.target.value }))}
                />
              </FormField>
            </div>
            <div className="flex gap-2 md:col-span-2 sm:justify-end">
              <NexusButton type="button" variant="outline" onClick={() => setProgramando(false)}>
                Cancelar
              </NexusButton>
              <NexusButton type="submit" variant="primary" disabled={salvando}>
                <Plus className="h-4 w-4" aria-hidden />
                {salvando ? 'Programando…' : 'Programar férias'}
              </NexusButton>
            </div>
          </form>
        </DedicatedSection>
      ) : null}

      <ListPageShell
        title="Férias"
        description="Programação, aprovação e valores (bruto, terço constitucional e líquido)."
        onAdd={() => setProgramando(true)}
        addLabel="Programar férias"
        searchValue={search}
        onSearch={setSearch}
        searchPlaceholder="Buscar por colaborador…"
        loading={loading}
        error={error}
        empty={items.length === 0}
        emptyTitle="Nenhuma férias encontrada."
        emptyMessage="Programe as férias para acompanhar períodos aquisitivos e vencimentos."
        emptyActionLabel="Programar férias"
        onEmptyAction={() => setProgramando(true)}
        onRetry={() => void reload()}
        pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
        filters={
          <FilterBar
            filters={[{ key: 'status', label: 'Status', value: filters.status || '', options: OPCOES_STATUS }]}
            onChange={setFilter}
            onClear={() => setFilter('status', '')}
          />
        }
      >
        <DataTable mobileMode="cards">
          <thead>
            <tr>
              <th>Colaborador</th>
              <th>Período de gozo</th>
              <th>Dias</th>
              <th className="text-right">Bruto + 1/3</th>
              <th className="text-right">Líquido</th>
              <th>Status</th>
              <th className="w-32">Ações</th>
            </tr>
          </thead>
          <tbody>
            {items.map((ferias) => (
              <tr key={ferias.id}>
                <td>
                  <CadastroIdentidade
                    nome={ferias.vinculo_nome}
                    detalhe={
                      ferias.periodo_aquisitivo_inicio
                        ? `aquisitivo ${dataBr(ferias.periodo_aquisitivo_inicio)} a ${dataBr(ferias.periodo_aquisitivo_fim)}`
                        : null
                    }
                  />
                </td>
                <td className="whitespace-nowrap tabular-nums">
                  {dataBr(ferias.inicio)} a {dataBr(ferias.fim)}
                </td>
                <td className="whitespace-nowrap">
                  {ferias.dias} dia(s)
                  {ferias.dias_abono ? <span className="text-xs text-muted-foreground"> · abono {ferias.dias_abono}</span> : null}
                </td>
                <td className="whitespace-nowrap text-right tabular-nums">
                  {ferias.valor_bruto !== undefined && ferias.valor_bruto !== null
                    ? `${moeda(ferias.valor_bruto)} + ${moeda(ferias.valor_terco)}`
                    : '—'}
                </td>
                <td className="whitespace-nowrap text-right font-semibold tabular-nums">
                  {ferias.valor_liquido !== undefined && ferias.valor_liquido !== null ? moeda(ferias.valor_liquido) : '—'}
                </td>
                <td>
                  <StatusBadge status={ferias.status} label={rotulo(ferias.status)} />
                </td>
                <td>
                  {ferias.status === 'PROGRAMADA' ? (
                    <NexusButton type="button" variant="outline" size="sm" onClick={() => void aprovar(ferias)}>
                      <Check className="h-4 w-4" aria-hidden />
                      Aprovar
                    </NexusButton>
                  ) : (
                    <span className="text-xs text-muted-foreground">—</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      </ListPageShell>
    </div>
  );
}
