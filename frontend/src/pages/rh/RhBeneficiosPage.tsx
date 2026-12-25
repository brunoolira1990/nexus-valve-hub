import { useEffect, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Pencil, Plus } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { NexusButton } from '@/components/nexus';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { FormField } from '@/components/nexus/FormField';
import { CurrencyInput, DateInput, SelectInput, TextInput } from '@/components/nexus/inputs';
import { CadastroIdentidade } from '@/components/cadastros/CadastroResumo';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { FilterBar } from '@/components/list/FilterBar';
import { DedicatedSection } from '@/components/pattern/DedicatedSection';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import type { ListQueryParams } from '@/lib/apiList';
import { rhService, type Beneficio, type VinculoRh } from '@/services/api/rh';
import {
  BannerErro,
  BannerSucesso,
  OPCOES_TIPO_BENEFICIO,
  dataBr,
  decimalApi,
  decimalCampo,
  mensagemErro,
  moeda,
  rotulo,
} from './rhShared';

const fetchBeneficios = (params: ListQueryParams) => rhService.listarBeneficios(params);

const FORM_VAZIO = {
  vinculo: '',
  tipo: 'VT',
  descricao: '',
  valor_empresa: '',
  valor_colaborador: '',
  ativo: true,
  inicio: '',
  fim: '',
};

/** Benefícios: lista + novo/editar em seção dedicada. */
export default function RhBeneficiosPage() {
  const [searchParams] = useSearchParams();
  const vinculoUrl = searchParams.get('vinculo') || '';
  const [editando, setEditando] = useState<Beneficio | 'novo' | null>(null);
  const [vinculos, setVinculos] = useState<VinculoRh[]>([]);
  const [erroAcao, setErroAcao] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [form, setForm] = useState(() => ({ ...FORM_VAZIO, vinculo: vinculoUrl }));

  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, filters, setFilter, loading, error, reload,
  } = usePaginatedList<Beneficio>({ fetchPage: fetchBeneficios, initialFilters: vinculoUrl ? { vinculo: vinculoUrl } : {} });

  useEffect(() => {
    rhService.vinculosParaSelect().then(setVinculos).catch(() => setVinculos([]));
  }, []);

  const abrirNovo = () => {
    setForm(FORM_VAZIO);
    setErroAcao(null);
    setEditando('novo');
  };

  const abrirEditar = (beneficio: Beneficio) => {
    setForm({
      vinculo: String(beneficio.vinculo),
      tipo: beneficio.tipo,
      descricao: beneficio.descricao || '',
      valor_empresa: decimalCampo(beneficio.valor_empresa),
      valor_colaborador: decimalCampo(beneficio.valor_colaborador),
      ativo: beneficio.ativo,
      inicio: (beneficio.inicio || '').slice(0, 10),
      fim: (beneficio.fim || '').slice(0, 10),
    });
    setErroAcao(null);
    setEditando(beneficio);
  };

  const salvar = async (event: FormEvent) => {
    event.preventDefault();
    setErroAcao(null);
    setAviso(null);
    if (!form.vinculo) return setErroAcao('Selecione o colaborador.');
    const payload = {
      vinculo: Number(form.vinculo),
      tipo: form.tipo,
      descricao: form.descricao.trim(),
      valor_empresa: decimalApi(form.valor_empresa || '0'),
      valor_colaborador: decimalApi(form.valor_colaborador || '0'),
      ativo: form.ativo,
      inicio: form.inicio || null,
      fim: form.fim || null,
    };
    setSalvando(true);
    try {
      if (editando === 'novo') await rhService.criarBeneficio(payload);
      else if (editando) await rhService.atualizarBeneficio(editando.id, payload);
      setEditando(null);
      setAviso('Benefício salvo. Ele entra no cálculo da próxima folha.');
      await reload();
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível salvar o benefício.'));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div>
      <BannerSucesso mensagem={aviso} />
      {editando ? (
        <DedicatedSection
          title={editando === 'novo' ? 'Novo benefício' : `Editar benefício · ${editando.vinculo_nome}`}
          description="Custo da empresa e desconto do colaborador entram separados na folha."
          onClose={() => setEditando(null)}
          closeLabel="Voltar para benefícios"
          className="mb-3.5"
        >
          <BannerErro mensagem={erroAcao} />
          <form onSubmit={salvar} className="grid gap-4 md:grid-cols-2">
            <FormField label="Colaborador" required>
              <SelectInput value={form.vinculo} onChange={(e) => setForm((f) => ({ ...f, vinculo: e.target.value }))}>
                <option value="">Selecione…</option>
                {vinculos.map((vinculo) => (
                  <option key={vinculo.id} value={vinculo.id}>
                    {vinculo.colaborador_nome}
                    {vinculo.departamento ? ` · ${vinculo.departamento}` : ''}
                  </option>
                ))}
                {editando !== 'novo' && form.vinculo && !vinculos.some((v) => String(v.id) === form.vinculo) ? (
                  <option value={form.vinculo}>{editando.vinculo_nome}</option>
                ) : null}
              </SelectInput>
            </FormField>
            <FormField label="Tipo" required>
              <SelectInput value={form.tipo} onChange={(e) => setForm((f) => ({ ...f, tipo: e.target.value }))}>
                {OPCOES_TIPO_BENEFICIO.map((opcao) => (
                  <option key={opcao.value} value={opcao.value}>
                    {opcao.label}
                  </option>
                ))}
              </SelectInput>
            </FormField>
            <FormField label="Descrição">
              <TextInput
                value={form.descricao}
                onChange={(e) => setForm((f) => ({ ...f, descricao: e.target.value }))}
                placeholder="Ex.: plano Amil S380"
              />
            </FormField>
            <FormField label="Situação">
              <SelectInput
                value={form.ativo ? 'true' : 'false'}
                onChange={(e) => setForm((f) => ({ ...f, ativo: e.target.value === 'true' }))}
              >
                <option value="true">Ativo</option>
                <option value="false">Inativo</option>
              </SelectInput>
            </FormField>
            <FormField label="Valor da empresa (R$/mês)">
              <CurrencyInput
                value={form.valor_empresa}
                onChange={(e) => setForm((f) => ({ ...f, valor_empresa: e.target.value }))}
                placeholder="Ex.: 450,00"
              />
            </FormField>
            <FormField label="Desconto do colaborador (R$/mês)">
              <CurrencyInput
                value={form.valor_colaborador}
                onChange={(e) => setForm((f) => ({ ...f, valor_colaborador: e.target.value }))}
                placeholder="Ex.: 90,00"
              />
            </FormField>
            <FormField label="Início">
              <DateInput value={form.inicio} onChange={(e) => setForm((f) => ({ ...f, inicio: e.target.value }))} />
            </FormField>
            <FormField label="Fim (se temporário)">
              <DateInput value={form.fim} onChange={(e) => setForm((f) => ({ ...f, fim: e.target.value }))} />
            </FormField>
            <div className="flex gap-2 md:col-span-2 sm:justify-end">
              <NexusButton type="button" variant="outline" onClick={() => setEditando(null)}>
                Cancelar
              </NexusButton>
              <NexusButton type="submit" variant="primary" disabled={salvando}>
                <Plus className="h-4 w-4" aria-hidden />
                {salvando ? 'Salvando…' : 'Salvar benefício'}
              </NexusButton>
            </div>
          </form>
        </DedicatedSection>
      ) : null}

      <ListPageShell
        title="Benefícios"
        description="Vale-transporte, refeição, plano de saúde e outros, por colaborador."
        onAdd={abrirNovo}
        addLabel="Novo benefício"
        searchValue={search}
        onSearch={setSearch}
        searchPlaceholder="Buscar por colaborador ou benefício…"
        loading={loading}
        error={error}
        empty={items.length === 0}
        emptyTitle="Nenhum benefício encontrado."
        emptyMessage="Cadastre os benefícios para eles entrarem no cálculo da folha."
        emptyActionLabel="Novo benefício"
        onEmptyAction={abrirNovo}
        onRetry={() => void reload()}
        pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
        filters={
          <FilterBar
            filters={[{ key: 'tipo', label: 'Tipo', value: filters.tipo || '', options: OPCOES_TIPO_BENEFICIO }]}
            onChange={setFilter}
            onClear={() => setFilter('tipo', '')}
          />
        }
      >
        <DataTable mobileMode="cards">
          <thead>
            <tr>
              <th>Colaborador</th>
              <th>Benefício</th>
              <th className="text-right">Empresa</th>
              <th className="text-right">Colaborador</th>
              <th>Vigência</th>
              <th>Status</th>
              <th className="w-16">Ações</th>
            </tr>
          </thead>
          <tbody>
            {items.map((beneficio) => (
              <tr key={beneficio.id} className={beneficio.ativo ? '' : 'opacity-60'}>
                <td>
                  <CadastroIdentidade nome={beneficio.vinculo_nome} />
                </td>
                <td className="max-w-[220px]">
                  <div className="truncate whitespace-nowrap font-medium text-nexus-petrol">{rotulo(beneficio.tipo)}</div>
                  <div className="truncate text-xs text-muted-foreground">{beneficio.descricao || ''}</div>
                </td>
                <td className="whitespace-nowrap text-right tabular-nums">{moeda(beneficio.valor_empresa)}</td>
                <td className="whitespace-nowrap text-right tabular-nums">{moeda(beneficio.valor_colaborador)}</td>
                <td className="whitespace-nowrap tabular-nums">
                  {beneficio.inicio ? dataBr(beneficio.inicio) : '—'}
                  {beneficio.fim ? ` a ${dataBr(beneficio.fim)}` : ''}
                </td>
                <td>
                  <StatusBadge status={beneficio.ativo ? 'ATIVO' : 'INATIVO'} label={beneficio.ativo ? 'Ativo' : 'Inativo'} />
                </td>
                <td>
                  <NexusButton
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="h-9 w-9"
                    aria-label={`Editar benefício de ${beneficio.vinculo_nome}`}
                    title="Editar benefício"
                    onClick={() => abrirEditar(beneficio)}
                  >
                    <Pencil className="h-4 w-4" aria-hidden />
                  </NexusButton>
                </td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      </ListPageShell>
    </div>
  );
}
