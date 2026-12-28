import { useEffect, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Plus, Upload } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { NexusButton } from '@/components/nexus';
import { FormField } from '@/components/nexus/FormField';
import { DateInput, SelectInput, TextInput, TextareaInput } from '@/components/nexus/inputs';
import { CadastroIdentidade } from '@/components/cadastros/CadastroResumo';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { DedicatedSection } from '@/components/pattern/DedicatedSection';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import type { ListQueryParams } from '@/lib/apiList';
import { rhService, type Ponto, type VinculoRh } from '@/services/api/rh';
import {
  BannerErro,
  BannerSucesso,
  SecaoCard,
  competenciaAtual,
  competenciaRotulo,
  dataBr,
  hora,
  mensagemErro,
  numero,
  rotulo,
} from './rhShared';

const EXEMPLO_CSV = `matricula;data;entrada;saida_almoco;retorno_almoco;saida
000123;2026-12-01;08:00;12:00;13:00;17:00
000123;2026-12-02;08:05;12:00;13:00;18:10`;

/** Ponto: lista por mês/vínculo, lançamento manual, importação CSV colada
 * e resumo do banco de horas do vínculo selecionado. */
export default function RhPontoPage() {
  const [searchParams] = useSearchParams();
  const vinculoUrl = searchParams.get('vinculo') || '';
  const atual = competenciaAtual();
  const [secao, setSecao] = useState<'lancar' | 'importar' | null>(null);
  const [vinculos, setVinculos] = useState<VinculoRh[]>([]);
  const [vinculoFiltro, setVinculoFiltro] = useState('');
  const [competencia, setCompetencia] = useState(
    `${atual.ano}-${String(atual.mes).padStart(2, '0')}`,
  );
  const [bancoHoras, setBancoHoras] = useState<{ extras: number; faltas: number; saldo: number } | null>(null);
  const [erroAcao, setErroAcao] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [errosImportacao, setErrosImportacao] = useState<string[]>([]);
  const [salvando, setSalvando] = useState(false);
  const [form, setForm] = useState({
    vinculo: vinculoUrl,
    data: '',
    entrada: '',
    saida_almoco: '',
    retorno_almoco: '',
    saida: '',
  });
  const [csv, setCsv] = useState('');

  const [anoFiltro, mesFiltro] = competencia.split('-').map(Number);

  const fetchPonto = (params: ListQueryParams) =>
    rhService.listarPonto({
      ...params,
      ano: anoFiltro,
      mes: mesFiltro,
      ...(vinculoFiltro ? { vinculo: vinculoFiltro } : {}),
    });

  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, loading, error, reload,
  } = usePaginatedList<Ponto>({ fetchPage: fetchPonto, initialFilters: vinculoUrl ? { vinculo: vinculoUrl } : {} });

  useEffect(() => {
    void reload();
    // Recarrega ao trocar mês/vínculo do filtro.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [competencia, vinculoFiltro]);

  useEffect(() => {
    rhService.vinculosParaSelect().then(setVinculos).catch(() => setVinculos([]));
  }, []);

  useEffect(() => {
    if (!vinculoFiltro) {
      setBancoHoras(null);
      return;
    }
    rhService
      .bancoHoras(Number(vinculoFiltro), anoFiltro, mesFiltro)
      .then((dados) =>
        setBancoHoras({
          extras: numero(dados.horas_extras),
          faltas: numero(dados.horas_falta),
          saldo: numero(dados.saldo),
        }),
      )
      .catch(() => setBancoHoras(null));
  }, [vinculoFiltro, anoFiltro, mesFiltro]);

  const lancar = async (event: FormEvent) => {
    event.preventDefault();
    setErroAcao(null);
    setAviso(null);
    if (!form.vinculo) return setErroAcao('Selecione o colaborador.');
    if (!form.data) return setErroAcao('Informe a data do registro.');
    setSalvando(true);
    try {
      await rhService.criarPonto({
        vinculo: Number(form.vinculo),
        data: form.data,
        entrada: form.entrada || undefined,
        saida_almoco: form.saida_almoco || undefined,
        retorno_almoco: form.retorno_almoco || undefined,
        saida: form.saida || undefined,
      });
      setSecao(null);
      setAviso('Registro de ponto lançado.');
      await reload();
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível lançar o ponto.'));
    } finally {
      setSalvando(false);
    }
  };

  const importar = async (event: FormEvent) => {
    event.preventDefault();
    setErroAcao(null);
    setAviso(null);
    setErrosImportacao([]);
    if (!csv.trim()) return setErroAcao('Cole o conteúdo do CSV para importar.');
    setSalvando(true);
    try {
      const resultado = await rhService.importarPontoCsv(csv);
      setAviso(`${resultado.importados} registro(s) de ponto importado(s).`);
      setErrosImportacao(resultado.erros || []);
      if (!resultado.erros?.length) setSecao(null);
      await reload();
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível importar o CSV. Confira o formato.'));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div>
      <BannerSucesso mensagem={aviso} />
      <BannerErro mensagem={erroAcao && !secao ? erroAcao : null} />

      {secao === 'lancar' ? (
        <DedicatedSection
          title="Lançar registro de ponto"
          description="Um dia de trabalho: entrada, almoço e saída. Horas trabalhadas/extras são calculadas pelo sistema."
          onClose={() => setSecao(null)}
          closeLabel="Voltar para ponto"
          className="mb-3.5"
        >
          <BannerErro mensagem={erroAcao} />
          <form onSubmit={lancar} className="grid gap-4 md:grid-cols-2">
            <FormField label="Colaborador" required>
              <SelectInput value={form.vinculo} onChange={(e) => setForm((f) => ({ ...f, vinculo: e.target.value }))}>
                <option value="">Selecione…</option>
                {vinculos.map((vinculo) => (
                  <option key={vinculo.id} value={vinculo.id}>
                    {vinculo.colaborador_nome}
                    {vinculo.matricula ? ` · ${vinculo.matricula}` : ''}
                  </option>
                ))}
              </SelectInput>
            </FormField>
            <FormField label="Data" required>
              <DateInput value={form.data} onChange={(e) => setForm((f) => ({ ...f, data: e.target.value }))} />
            </FormField>
            {(
              [
                ['entrada', 'Entrada'],
                ['saida_almoco', 'Saída para almoço'],
                ['retorno_almoco', 'Retorno do almoço'],
                ['saida', 'Saída'],
              ] as const
            ).map(([campo, rotuloCampo]) => (
              <FormField key={campo} label={rotuloCampo}>
                <TextInput
                  type="time"
                  value={form[campo]}
                  onChange={(e) => setForm((f) => ({ ...f, [campo]: e.target.value }))}
                />
              </FormField>
            ))}
            <div className="flex gap-2 md:col-span-2 sm:justify-end">
              <NexusButton type="button" variant="outline" onClick={() => setSecao(null)}>
                Cancelar
              </NexusButton>
              <NexusButton type="submit" variant="primary" disabled={salvando}>
                <Plus className="h-4 w-4" aria-hidden />
                {salvando ? 'Lançando…' : 'Lançar ponto'}
              </NexusButton>
            </div>
          </form>
        </DedicatedSection>
      ) : null}

      {secao === 'importar' ? (
        <DedicatedSection
          title="Importar ponto (CSV)"
          description="Cole o conteúdo do arquivo exportado do relógio de ponto ou da planilha."
          onClose={() => setSecao(null)}
          closeLabel="Voltar para ponto"
          className="mb-3.5"
        >
          <BannerErro mensagem={erroAcao} />
          <div className="mb-4 rounded-2xl border border-border bg-muted/40 p-4 text-sm text-muted-foreground">
            <p className="mb-2 font-semibold text-nexus-petrol">Formato esperado (uma linha por dia, separador ; ou ,):</p>
            <pre className="overflow-x-auto whitespace-pre text-xs">{EXEMPLO_CSV}</pre>
            <p className="mt-2 text-xs">
              Colunas: matrícula do vínculo, data (aaaa-mm-dd ou dd/mm/aaaa), entrada, saída para almoço, retorno do
              almoço e saída (hh:mm). Linhas com erro são listadas sem travar as demais.
            </p>
          </div>
          {errosImportacao.length > 0 ? (
            <div className="mb-4 rounded-2xl border border-warning/50 bg-warning-soft px-4 py-3 text-sm text-warning-soft-foreground">
              <p className="mb-1 font-semibold">Linhas não importadas:</p>
              <ul className="list-inside list-disc">
                {errosImportacao.map((erroLinha, idx) => (
                  <li key={idx}>{erroLinha}</li>
                ))}
              </ul>
            </div>
          ) : null}
          <form onSubmit={importar}>
            <FormField label="Conteúdo do CSV" required>
              <TextareaInput
                value={csv}
                onChange={(e) => setCsv(e.target.value)}
                rows={8}
                placeholder={EXEMPLO_CSV}
                className="font-mono text-xs"
              />
            </FormField>
            <div className="mt-4 flex gap-2 sm:justify-end">
              <NexusButton type="button" variant="outline" onClick={() => setSecao(null)}>
                Cancelar
              </NexusButton>
              <NexusButton type="submit" variant="primary" disabled={salvando}>
                <Upload className="h-4 w-4" aria-hidden />
                {salvando ? 'Importando…' : 'Importar registros'}
              </NexusButton>
            </div>
          </form>
        </DedicatedSection>
      ) : null}

      {vinculoFiltro && bancoHoras ? (
        <SecaoCard
          titulo={`Banco de horas · ${competenciaRotulo(anoFiltro, mesFiltro)}`}
          descricao="Resumo do colaborador filtrado; extras e faltas alimentam a folha do mês."
          className="mb-3.5"
        >
          <div className="grid grid-cols-3 gap-4 text-center">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Horas extras</p>
              <p className="mt-1 text-2xl font-bold tabular-nums text-nexus-petrol">{bancoHoras.extras}h</p>
            </div>
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Horas de falta</p>
              <p className="mt-1 text-2xl font-bold tabular-nums text-nexus-petrol">{bancoHoras.faltas}h</p>
            </div>
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Saldo</p>
              <p className={`mt-1 text-2xl font-bold tabular-nums ${bancoHoras.saldo < 0 ? 'text-destructive' : 'text-primary'}`}>
                {bancoHoras.saldo}h
              </p>
            </div>
          </div>
        </SecaoCard>
      ) : null}

      <ListPageShell
        title="Ponto"
        description={`Registros de ${competenciaRotulo(anoFiltro, mesFiltro)}: entrada, almoço, saída e apuração.`}
        actions={
          <div className="flex flex-wrap gap-2">
            <NexusButton type="button" variant="outline" onClick={() => setSecao('importar')}>
              <Upload className="h-4 w-4" aria-hidden />
              Importar CSV
            </NexusButton>
            <NexusButton type="button" variant="primary" onClick={() => setSecao('lancar')}>
              <Plus className="h-4 w-4" aria-hidden />
              Lançar registro
            </NexusButton>
          </div>
        }
        searchValue={search}
        onSearch={setSearch}
        searchPlaceholder="Buscar por colaborador…"
        loading={loading}
        error={error}
        empty={items.length === 0}
        emptyTitle="Nenhum registro de ponto neste mês."
        emptyMessage="Lance um registro manual ou importe o CSV do relógio de ponto."
        emptyActionLabel="Importar CSV"
        onEmptyAction={() => setSecao('importar')}
        onRetry={() => void reload()}
        pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
        filters={
          <div className="flex flex-wrap items-end gap-2">
            <label className="space-y-1.5">
              <span className="nexus-label">Mês</span>
              <input
                type="month"
                className="erp-input h-10"
                value={competencia}
                onChange={(e) => setCompetencia(e.target.value || competencia)}
              />
            </label>
            <label className="space-y-1.5">
              <span className="nexus-label">Colaborador</span>
              <select
                className="erp-select h-10"
                value={vinculoFiltro}
                onChange={(e) => setVinculoFiltro(e.target.value)}
              >
                <option value="">Todos</option>
                {vinculos.map((vinculo) => (
                  <option key={vinculo.id} value={vinculo.id}>
                    {vinculo.colaborador_nome}
                  </option>
                ))}
              </select>
            </label>
          </div>
        }
      >
        <DataTable mobileMode="cards">
          <thead>
            <tr>
              <th>Colaborador</th>
              <th>Data</th>
              <th>Entrada</th>
              <th>Almoço</th>
              <th>Saída</th>
              <th className="text-right">Trabalhadas</th>
              <th className="text-right">Extras</th>
              <th className="text-right">Falta</th>
              <th>Origem</th>
            </tr>
          </thead>
          <tbody>
            {items.map((registro) => (
              <tr key={registro.id}>
                <td>
                  <CadastroIdentidade nome={registro.vinculo_nome} />
                </td>
                <td className="whitespace-nowrap tabular-nums">{dataBr(registro.data)}</td>
                <td className="whitespace-nowrap tabular-nums">{hora(registro.entrada)}</td>
                <td className="whitespace-nowrap tabular-nums">
                  {hora(registro.saida_almoco)} – {hora(registro.retorno_almoco)}
                </td>
                <td className="whitespace-nowrap tabular-nums">{hora(registro.saida)}</td>
                <td className="whitespace-nowrap text-right tabular-nums">
                  {registro.horas_trabalhadas !== undefined && registro.horas_trabalhadas !== null
                    ? `${numero(registro.horas_trabalhadas)}h`
                    : '—'}
                </td>
                <td className="whitespace-nowrap text-right font-medium tabular-nums text-primary">
                  {numero(registro.horas_extras) > 0 ? `${numero(registro.horas_extras)}h` : '—'}
                </td>
                <td className="whitespace-nowrap text-right font-medium tabular-nums text-destructive">
                  {numero(registro.horas_falta) > 0 ? `${numero(registro.horas_falta)}h` : '—'}
                </td>
                <td className="whitespace-nowrap text-muted-foreground">{rotulo(registro.origem)}</td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      </ListPageShell>
    </div>
  );
}
