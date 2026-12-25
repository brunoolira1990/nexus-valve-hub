import { useState, type FormEvent } from 'react';
import { Pencil, Plus } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { DataTable, DataTableShell } from '@/components/nexus/DataTable';
import { NexusButton } from '@/components/nexus';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { FormField } from '@/components/nexus/FormField';
import { DateInput, SelectInput, TextInput, TextareaInput } from '@/components/nexus/inputs';
import { DedicatedSection } from '@/components/pattern/DedicatedSection';
import { EmptyState, ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { rhService, type Rubrica, type TabelaLegal } from '@/services/api/rh';
import {
  BannerAviso,
  BannerErro,
  BannerSucesso,
  OPCOES_TIPO_TABELA,
  SecaoCard,
  dataBr,
  mensagemErro,
  rotulo,
  useDados,
} from './rhShared';

const AVISO_TABELA =
  'Tabela parametrizada — conferir vigência; cálculo gerencial, fechamento oficial do contador.';

function jsonTexto(valor: unknown): string {
  if (valor === null || valor === undefined) return '';
  try {
    return JSON.stringify(valor, null, 2);
  } catch {
    return String(valor);
  }
}

function parseJson(texto: string, campo: string): unknown {
  const limpo = texto.trim();
  if (!limpo) return campo === 'faixas' ? [] : {};
  try {
    return JSON.parse(limpo);
  } catch {
    throw new Error(`JSON inválido em ${campo}. Confira vírgulas e aspas.`);
  }
}

const EXEMPLO_FAIXAS = `[
  { "ate": 1518.00, "aliquota": 7.5 },
  { "ate": 2793.88, "aliquota": 9.0 },
  { "ate": 4190.83, "aliquota": 12.0 },
  { "ate": 8157.41, "aliquota": 14.0 }
]`;

/** Tabelas legais parametrizadas (INSS/IRRF/FGTS…) + rubricas da folha. */
export default function RhTabelasPage() {
  const tabelas = useDados(() => rhService.listarTabelas(), []);
  const rubricas = useDados(() => rhService.listarRubricas(), []);
  const [editandoTabela, setEditandoTabela] = useState<TabelaLegal | 'nova' | null>(null);
  const [editandoRubrica, setEditandoRubrica] = useState<Rubrica | 'nova' | null>(null);
  const [erroAcao, setErroAcao] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [formTabela, setFormTabela] = useState({
    tipo: 'INSS',
    vigencia_inicio: '',
    vigencia_fim: '',
    faixas: '',
    parametros: '',
    observacao: '',
  });
  const [formRubrica, setFormRubrica] = useState({
    codigo: '',
    nome: '',
    tipo: 'PROVENTO',
    incide_inss: true,
    incide_irrf: true,
    incide_fgts: true,
    ativa: true,
  });

  const abrirTabela = (tabela: TabelaLegal | 'nova') => {
    setErroAcao(null);
    if (tabela === 'nova') {
      setFormTabela({ tipo: 'INSS', vigencia_inicio: '', vigencia_fim: '', faixas: '', parametros: '', observacao: '' });
    } else {
      setFormTabela({
        tipo: tabela.tipo,
        vigencia_inicio: (tabela.vigencia_inicio || '').slice(0, 10),
        vigencia_fim: (tabela.vigencia_fim || '').slice(0, 10),
        faixas: jsonTexto(tabela.faixas),
        parametros: jsonTexto(tabela.parametros),
        observacao: tabela.observacao || '',
      });
    }
    setEditandoTabela(tabela);
  };

  const salvarTabela = async (event: FormEvent) => {
    event.preventDefault();
    setErroAcao(null);
    setAviso(null);
    if (!formTabela.vigencia_inicio) return setErroAcao('Informe o início da vigência.');
    let payload: Omit<TabelaLegal, 'id'>;
    try {
      payload = {
        tipo: formTabela.tipo,
        vigencia_inicio: formTabela.vigencia_inicio,
        vigencia_fim: formTabela.vigencia_fim || null,
        faixas: parseJson(formTabela.faixas, 'faixas'),
        parametros: parseJson(formTabela.parametros, 'parâmetros'),
        observacao: formTabela.observacao.trim(),
      };
    } catch (err) {
      return setErroAcao(mensagemErro(err));
    }
    setSalvando(true);
    try {
      if (editandoTabela === 'nova') await rhService.criarTabela(payload);
      else if (editandoTabela) await rhService.atualizarTabela(editandoTabela.id, payload);
      setEditandoTabela(null);
      setAviso('Tabela salva. Folhas recalculadas passam a usar esta vigência.');
      await tabelas.recarregar();
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível salvar a tabela.'));
    } finally {
      setSalvando(false);
    }
  };

  const abrirRubrica = (rubrica: Rubrica | 'nova') => {
    setErroAcao(null);
    if (rubrica === 'nova') {
      setFormRubrica({ codigo: '', nome: '', tipo: 'PROVENTO', incide_inss: true, incide_irrf: true, incide_fgts: true, ativa: true });
    } else {
      setFormRubrica({
        codigo: rubrica.codigo,
        nome: rubrica.nome,
        tipo: rubrica.tipo,
        incide_inss: rubrica.incide_inss,
        incide_irrf: rubrica.incide_irrf,
        incide_fgts: rubrica.incide_fgts,
        ativa: rubrica.ativa,
      });
    }
    setEditandoRubrica(rubrica);
  };

  const salvarRubrica = async (event: FormEvent) => {
    event.preventDefault();
    setErroAcao(null);
    setAviso(null);
    if (!formRubrica.codigo.trim() || !formRubrica.nome.trim()) {
      return setErroAcao('Informe código e nome da rubrica.');
    }
    setSalvando(true);
    try {
      const payload = { ...formRubrica, codigo: formRubrica.codigo.trim(), nome: formRubrica.nome.trim() };
      if (editandoRubrica === 'nova') await rhService.criarRubrica(payload);
      else if (editandoRubrica) await rhService.atualizarRubrica(editandoRubrica.id, payload);
      setEditandoRubrica(null);
      setAviso('Rubrica salva.');
      await rubricas.recarregar();
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível salvar a rubrica.'));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Tabelas legais e rubricas"
        description="Parâmetros do cálculo da folha por vigência e as verbas (rubricas) usadas nos holerites."
        actions={
          <div className="flex flex-wrap gap-2">
            <NexusButton type="button" variant="outline" onClick={() => abrirRubrica('nova')}>
              <Plus className="h-4 w-4" aria-hidden />
              Nova rubrica
            </NexusButton>
            <NexusButton type="button" variant="primary" onClick={() => abrirTabela('nova')}>
              <Plus className="h-4 w-4" aria-hidden />
              Nova tabela
            </NexusButton>
          </div>
        }
      />
      <BannerAviso>{AVISO_TABELA}</BannerAviso>
      <BannerSucesso mensagem={aviso} />
      <BannerErro mensagem={erroAcao && !editandoTabela && !editandoRubrica ? erroAcao : null} />

      {editandoTabela ? (
        <DedicatedSection
          title={editandoTabela === 'nova' ? 'Nova tabela legal' : `Editar tabela · ${rotulo(editandoTabela.tipo)}`}
          description={AVISO_TABELA}
          onClose={() => setEditandoTabela(null)}
          closeLabel="Voltar para tabelas"
          className="mb-3.5"
        >
          <BannerErro mensagem={erroAcao} />
          <form onSubmit={salvarTabela} className="grid gap-4 md:grid-cols-2">
            <FormField label="Tipo" required>
              <SelectInput value={formTabela.tipo} onChange={(e) => setFormTabela((f) => ({ ...f, tipo: e.target.value }))}>
                {OPCOES_TIPO_TABELA.map((opcao) => (
                  <option key={opcao.value} value={opcao.value}>
                    {opcao.label}
                  </option>
                ))}
              </SelectInput>
            </FormField>
            <div className="grid grid-cols-2 gap-3">
              <FormField label="Vigência: início" required>
                <DateInput
                  value={formTabela.vigencia_inicio}
                  onChange={(e) => setFormTabela((f) => ({ ...f, vigencia_inicio: e.target.value }))}
                />
              </FormField>
              <FormField label="Vigência: fim">
                <DateInput
                  value={formTabela.vigencia_fim}
                  onChange={(e) => setFormTabela((f) => ({ ...f, vigencia_fim: e.target.value }))}
                />
              </FormField>
            </div>
            <FormField
              label="Faixas (JSON)"
              helperText='Lista de faixas, ex.: [{"ate": 1518.00, "aliquota": 7.5}]'
            >
              <TextareaInput
                value={formTabela.faixas}
                onChange={(e) => setFormTabela((f) => ({ ...f, faixas: e.target.value }))}
                rows={7}
                placeholder={EXEMPLO_FAIXAS}
                className="font-mono text-xs"
              />
            </FormField>
            <FormField
              label="Parâmetros (JSON)"
              helperText='Valores avulsos, ex.: {"teto": 8157.41, "deducao_dependente": 189.59}'
            >
              <TextareaInput
                value={formTabela.parametros}
                onChange={(e) => setFormTabela((f) => ({ ...f, parametros: e.target.value }))}
                rows={7}
                placeholder={'{\n  "teto": 8157.41\n}'}
                className="font-mono text-xs"
              />
            </FormField>
            <FormField label="Observação" className="md:col-span-2">
              <TextInput
                value={formTabela.observacao}
                onChange={(e) => setFormTabela((f) => ({ ...f, observacao: e.target.value }))}
                placeholder="Ex.: portaria interministerial de janeiro"
              />
            </FormField>
            <div className="flex gap-2 md:col-span-2 sm:justify-end">
              <NexusButton type="button" variant="outline" onClick={() => setEditandoTabela(null)}>
                Cancelar
              </NexusButton>
              <NexusButton type="submit" variant="primary" disabled={salvando}>
                {salvando ? 'Salvando…' : 'Salvar tabela'}
              </NexusButton>
            </div>
          </form>
        </DedicatedSection>
      ) : null}

      {editandoRubrica ? (
        <DedicatedSection
          title={editandoRubrica === 'nova' ? 'Nova rubrica' : `Editar rubrica · ${editandoRubrica.codigo}`}
          description="Verba do holerite e suas incidências (INSS, IRRF, FGTS)."
          onClose={() => setEditandoRubrica(null)}
          closeLabel="Voltar para rubricas"
          className="mb-3.5"
        >
          <BannerErro mensagem={erroAcao} />
          <form onSubmit={salvarRubrica} className="grid gap-4 md:grid-cols-2">
            <FormField label="Código" required>
              <TextInput
                value={formRubrica.codigo}
                onChange={(e) => setFormRubrica((f) => ({ ...f, codigo: e.target.value }))}
                placeholder="Ex.: 001"
              />
            </FormField>
            <FormField label="Nome" required>
              <TextInput
                value={formRubrica.nome}
                onChange={(e) => setFormRubrica((f) => ({ ...f, nome: e.target.value }))}
                placeholder="Ex.: Salário base"
              />
            </FormField>
            <FormField label="Tipo" required>
              <SelectInput value={formRubrica.tipo} onChange={(e) => setFormRubrica((f) => ({ ...f, tipo: e.target.value }))}>
                {['PROVENTO', 'DESCONTO'].map((tipo) => (
                  <option key={tipo} value={tipo}>
                    {rotulo(tipo)}
                  </option>
                ))}
              </SelectInput>
            </FormField>
            <FormField label="Situação">
              <SelectInput
                value={formRubrica.ativa ? 'true' : 'false'}
                onChange={(e) => setFormRubrica((f) => ({ ...f, ativa: e.target.value === 'true' }))}
              >
                <option value="true">Ativa</option>
                <option value="false">Inativa</option>
              </SelectInput>
            </FormField>
            <div className="flex flex-wrap gap-5 md:col-span-2">
              {(
                [
                  ['incide_inss', 'Incide INSS'],
                  ['incide_irrf', 'Incide IRRF'],
                  ['incide_fgts', 'Incide FGTS'],
                ] as const
              ).map(([campo, rotuloCampo]) => (
                <label key={campo} className="flex items-center gap-2 text-sm font-medium text-nexus-petrol">
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-primary"
                    checked={formRubrica[campo]}
                    onChange={(e) => setFormRubrica((f) => ({ ...f, [campo]: e.target.checked }))}
                  />
                  {rotuloCampo}
                </label>
              ))}
            </div>
            <div className="flex gap-2 md:col-span-2 sm:justify-end">
              <NexusButton type="button" variant="outline" onClick={() => setEditandoRubrica(null)}>
                Cancelar
              </NexusButton>
              <NexusButton type="submit" variant="primary" disabled={salvando}>
                {salvando ? 'Salvando…' : 'Salvar rubrica'}
              </NexusButton>
            </div>
          </form>
        </DedicatedSection>
      ) : null}

      <SecaoCard titulo="Tabelas por tipo e vigência" className="mb-3.5">
        {tabelas.carregando && !tabelas.dados ? (
          <LoadingState variant="table" message="Carregando tabelas…" />
        ) : tabelas.erro && !tabelas.dados ? (
          <ErrorState message={tabelas.erro} onRetry={() => void tabelas.recarregar()} />
        ) : !tabelas.dados?.length ? (
          <EmptyState
            title="Nenhuma tabela cadastrada."
            message="Cadastre INSS, IRRF e FGTS da vigência atual para o cálculo da folha."
            actionLabel="Nova tabela"
            onAction={() => abrirTabela('nova')}
          />
        ) : (
          <DataTableShell>
            <DataTable mobileMode="cards">
              <thead>
                <tr>
                  <th>Tipo</th>
                  <th>Vigência</th>
                  <th>Faixas</th>
                  <th>Observação</th>
                  <th className="w-16">Ações</th>
                </tr>
              </thead>
              <tbody>
                {tabelas.dados.map((tabela) => (
                  <tr key={tabela.id}>
                    <td className="whitespace-nowrap font-semibold text-nexus-petrol">{rotulo(tabela.tipo)}</td>
                    <td className="whitespace-nowrap tabular-nums">
                      {dataBr(tabela.vigencia_inicio)}
                      {tabela.vigencia_fim ? ` a ${dataBr(tabela.vigencia_fim)}` : ' · vigente'}
                    </td>
                    <td className="text-muted-foreground">
                      {Array.isArray(tabela.faixas) ? `${tabela.faixas.length} faixa(s)` : 'parametrizada'}
                    </td>
                    <td className="max-w-[260px] truncate text-muted-foreground" title={tabela.observacao || undefined}>
                      {tabela.observacao || '—'}
                    </td>
                    <td>
                      <NexusButton
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="h-9 w-9"
                        aria-label={`Editar tabela ${rotulo(tabela.tipo)}`}
                        title="Editar tabela"
                        onClick={() => abrirTabela(tabela)}
                      >
                        <Pencil className="h-4 w-4" aria-hidden />
                      </NexusButton>
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </DataTableShell>
        )}
      </SecaoCard>

      <SecaoCard titulo="Rubricas da folha" descricao="Verbas que aparecem nos holerites e suas incidências.">
        {rubricas.carregando && !rubricas.dados ? (
          <LoadingState variant="table" message="Carregando rubricas…" />
        ) : rubricas.erro && !rubricas.dados ? (
          <ErrorState message={rubricas.erro} onRetry={() => void rubricas.recarregar()} />
        ) : !rubricas.dados?.length ? (
          <EmptyState
            title="Nenhuma rubrica cadastrada."
            message="Cadastre salário, horas extras, INSS, IRRF e demais verbas do holerite."
            actionLabel="Nova rubrica"
            onAction={() => abrirRubrica('nova')}
          />
        ) : (
          <DataTableShell>
            <DataTable mobileMode="cards">
              <thead>
                <tr>
                  <th>Código</th>
                  <th>Rubrica</th>
                  <th>Tipo</th>
                  <th>Incidências</th>
                  <th>Status</th>
                  <th className="w-16">Ações</th>
                </tr>
              </thead>
              <tbody>
                {rubricas.dados.map((rubrica) => (
                  <tr key={rubrica.id} className={rubrica.ativa ? '' : 'opacity-60'}>
                    <td className="whitespace-nowrap tabular-nums text-muted-foreground">{rubrica.codigo}</td>
                    <td className="max-w-[280px] truncate whitespace-nowrap font-medium text-nexus-petrol" title={rubrica.nome}>
                      {rubrica.nome}
                    </td>
                    <td className="whitespace-nowrap">{rotulo(rubrica.tipo)}</td>
                    <td className="whitespace-nowrap text-muted-foreground">
                      {[
                        rubrica.incide_inss ? 'INSS' : null,
                        rubrica.incide_irrf ? 'IRRF' : null,
                        rubrica.incide_fgts ? 'FGTS' : null,
                      ]
                        .filter(Boolean)
                        .join(' · ') || 'nenhuma'}
                    </td>
                    <td>
                      <StatusBadge status={rubrica.ativa ? 'ATIVO' : 'INATIVO'} label={rubrica.ativa ? 'Ativa' : 'Inativa'} />
                    </td>
                    <td>
                      <NexusButton
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="h-9 w-9"
                        aria-label={`Editar rubrica ${rubrica.nome}`}
                        title="Editar rubrica"
                        onClick={() => abrirRubrica(rubrica)}
                      >
                        <Pencil className="h-4 w-4" aria-hidden />
                      </NexusButton>
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </DataTableShell>
        )}
      </SecaoCard>
    </div>
  );
}
