import { useState, type FormEvent } from 'react';
import { Pencil, Plus, Trash2 } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { DataTable, DataTableShell } from '@/components/nexus/DataTable';
import { NexusButton } from '@/components/nexus';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { FormField } from '@/components/nexus/FormField';
import { DateInput, SelectInput, TextInput } from '@/components/nexus/inputs';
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

/** Campo extra de uma faixa (ex.: parcela a deduzir), preservado ao salvar. */
type CampoExtraFaixa = { chave: string; valor: string; original: unknown };

type FaixaForm = { ate: string; aliquota: string; extras: CampoExtraFaixa[] };

/** Parâmetro avulso: nome amigável na tela, chave interna preservada ao salvar. */
type ParametroForm = {
  chave: string | null;
  nome: string;
  valor: string;
  original?: unknown;
};

const ROTULOS_PARAMETRO: Record<string, string> = {
  teto: 'Teto (R$)',
  deducao_dependente: 'Dedução por dependente (R$)',
  salario_minimo: 'Salário mínimo (R$)',
  aliquota: 'Alíquota (%)',
  aliquota_fgts: 'Alíquota do FGTS (%)',
  desconto_simplificado: 'Desconto simplificado (R$)',
  limite_desconto_simplificado: 'Limite do desconto simplificado (R$)',
};

const ROTULOS_EXTRA_FAIXA: Record<string, string> = {
  deducao: 'Dedução (R$)',
  parcela_deduzir: 'Parcela a deduzir (R$)',
  parcela_a_deduzir: 'Parcela a deduzir (R$)',
};

function rotuloAmigavel(chave: string, conhecidos: Record<string, string>): string {
  if (conhecidos[chave]) return conhecidos[chave];
  const texto = chave.replace(/_/g, ' ').trim();
  return texto ? texto.charAt(0).toUpperCase() + texto.slice(1) : chave;
}

/** Número vindo da API vira texto pt-BR editável (1.518,00 / 7,5). */
function textoNumero(valor: unknown): string {
  if (valor === null || valor === undefined || valor === '') return '';
  const numero = typeof valor === 'number' ? valor : Number(String(valor).replace(',', '.'));
  if (Number.isNaN(numero)) return String(valor);
  return numero.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 4 });
}

/** Aceita "1.518,00", "1518,00" e "1518.00". Retorna null se não for número. */
function numeroDigitado(texto: string): number | null {
  const limpo = texto.trim().replace(/\s/g, '');
  if (!limpo) return null;
  const normalizado = limpo.includes(',')
    ? limpo.replace(/\./g, '').replace(',', '.')
    : limpo;
  const numero = Number(normalizado);
  return Number.isNaN(numero) ? null : numero;
}

function faixasParaForm(valor: unknown): FaixaForm[] {
  if (!Array.isArray(valor)) return [];
  return valor.map((item) => {
    const faixa = (item && typeof item === 'object' ? item : {}) as Record<string, unknown>;
    const extras = Object.entries(faixa)
      .filter(([chave]) => chave !== 'ate' && chave !== 'aliquota')
      .map(([chave, extra]) => ({
        chave,
        valor:
          extra !== null && typeof extra === 'object'
            ? 'Mantido como está'
            : typeof extra === 'number'
              ? textoNumero(extra)
              : String(extra ?? ''),
        original: extra,
      }));
    return { ate: textoNumero(faixa.ate), aliquota: textoNumero(faixa.aliquota), extras };
  });
}

function parametrosParaForm(valor: unknown): ParametroForm[] {
  if (!valor || typeof valor !== 'object' || Array.isArray(valor)) return [];
  return Object.entries(valor as Record<string, unknown>).map(([chave, parametro]) => ({
    chave,
    nome: rotuloAmigavel(chave, ROTULOS_PARAMETRO),
    valor:
      parametro !== null && typeof parametro === 'object'
        ? 'Mantido como está'
        : typeof parametro === 'number'
          ? textoNumero(parametro)
          : String(parametro ?? ''),
    original: parametro,
  }));
}

/** Valor digitado volta no tipo original quando ele era número/booleano. */
function valorParaSalvar(texto: string, original: unknown): unknown {
  if (original !== null && typeof original === 'object') return original;
  if (typeof original === 'boolean') return texto.trim().toLowerCase() === 'true';
  const numero = numeroDigitado(texto);
  if (numero !== null) return numero;
  return texto.trim();
}

function chaveDoNome(nome: string): string {
  return nome
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/\(r\$\)|\(%\)/g, '')
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '');
}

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
    observacao: '',
  });
  const [faixasForm, setFaixasForm] = useState<FaixaForm[]>([]);
  const [parametrosForm, setParametrosForm] = useState<ParametroForm[]>([]);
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
      setFormTabela({ tipo: 'INSS', vigencia_inicio: '', vigencia_fim: '', observacao: '' });
      setFaixasForm([{ ate: '', aliquota: '', extras: [] }]);
      setParametrosForm([]);
    } else {
      setFormTabela({
        tipo: tabela.tipo,
        vigencia_inicio: (tabela.vigencia_inicio || '').slice(0, 10),
        vigencia_fim: (tabela.vigencia_fim || '').slice(0, 10),
        observacao: tabela.observacao || '',
      });
      setFaixasForm(faixasParaForm(tabela.faixas));
      setParametrosForm(parametrosParaForm(tabela.parametros));
    }
    setEditandoTabela(tabela);
  };

  const salvarTabela = async (event: FormEvent) => {
    event.preventDefault();
    setErroAcao(null);
    setAviso(null);
    if (!formTabela.vigencia_inicio) return setErroAcao('Informe o início da vigência.');
    const faixas: Record<string, unknown>[] = [];
    for (const [indice, faixa] of faixasForm.entries()) {
      const vazia =
        !faixa.ate.trim() && !faixa.aliquota.trim() && faixa.extras.every((e) => !e.valor.trim());
      if (vazia) continue;
      const ate = numeroDigitado(faixa.ate);
      const aliquota = numeroDigitado(faixa.aliquota);
      if (aliquota === null || aliquota < 0 || (faixa.ate.trim() && (ate === null || ate <= 0))) {
        return setErroAcao(
          `Confira a faixa ${indice + 1}: informe até quanto ela vale (em R$) e a alíquota (em %).`,
        );
      }
      const registro: Record<string, unknown> = { ate, aliquota };
      for (const extra of faixa.extras) {
        registro[extra.chave] = valorParaSalvar(extra.valor, extra.original);
      }
      faixas.push(registro);
    }
    const parametros: Record<string, unknown> = {};
    for (const parametro of parametrosForm) {
      if (!parametro.nome.trim() && !parametro.valor.trim()) continue;
      if (!parametro.nome.trim() || !parametro.valor.trim()) {
        return setErroAcao('Confira os parâmetros: cada linha precisa de nome e valor.');
      }
      const chave = parametro.chave ?? chaveDoNome(parametro.nome);
      if (!chave) return setErroAcao('Confira o nome do parâmetro informado.');
      if (chave in parametros) {
        return setErroAcao(`O parâmetro "${parametro.nome.trim()}" está repetido. Deixe só uma linha dele.`);
      }
      parametros[chave] = valorParaSalvar(parametro.valor, parametro.original);
    }
    const payload: Omit<TabelaLegal, 'id'> = {
      tipo: formTabela.tipo,
      vigencia_inicio: formTabela.vigencia_inicio,
      vigencia_fim: formTabela.vigencia_fim || null,
      faixas,
      parametros,
      observacao: formTabela.observacao.trim(),
    };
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
            <div className="md:col-span-2">
              <p className="text-sm font-medium text-nexus-petrol">Faixas</p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                Uma linha por faixa: até quanto vale o salário e qual alíquota se aplica.
                Deixe sem faixas se a tabela só tiver parâmetros (ex.: FGTS).
              </p>
              <div className="mt-2 space-y-2">
                {faixasForm.map((faixa, indice) => (
                  <div
                    key={indice}
                    className="flex flex-wrap items-end gap-2 rounded-lg border border-border p-2.5"
                  >
                    <FormField label={`Faixa ${indice + 1} · até (R$)`} className="min-w-[150px] flex-1">
                      <TextInput
                        inputMode="decimal"
                        value={faixa.ate}
                        onChange={(e) =>
                          setFaixasForm((lista) =>
                            lista.map((f, i) => (i === indice ? { ...f, ate: e.target.value } : f)),
                          )
                        }
                        placeholder="Ex.: 1.518,00"
                        aria-label={`Faixa ${indice + 1}: até quanto vale, em reais`}
                      />
                    </FormField>
                    <FormField label="Alíquota (%)" className="min-w-[120px] flex-1">
                      <TextInput
                        inputMode="decimal"
                        value={faixa.aliquota}
                        onChange={(e) =>
                          setFaixasForm((lista) =>
                            lista.map((f, i) =>
                              i === indice ? { ...f, aliquota: e.target.value } : f,
                            ),
                          )
                        }
                        placeholder="Ex.: 7,5"
                        aria-label={`Faixa ${indice + 1}: alíquota em por cento`}
                      />
                    </FormField>
                    {faixa.extras.map((extra, indiceExtra) => (
                      <FormField
                        key={extra.chave}
                        label={rotuloAmigavel(extra.chave, ROTULOS_EXTRA_FAIXA)}
                        className="min-w-[150px] flex-1"
                      >
                        <TextInput
                          inputMode="decimal"
                          disabled={extra.original !== null && typeof extra.original === 'object'}
                          value={extra.valor}
                          onChange={(e) =>
                            setFaixasForm((lista) =>
                              lista.map((f, i) =>
                                i === indice
                                  ? {
                                      ...f,
                                      extras: f.extras.map((x, j) =>
                                        j === indiceExtra ? { ...x, valor: e.target.value } : x,
                                      ),
                                    }
                                  : f,
                              ),
                            )
                          }
                          aria-label={`Faixa ${indice + 1}: ${rotuloAmigavel(extra.chave, ROTULOS_EXTRA_FAIXA)}`}
                        />
                      </FormField>
                    ))}
                    <NexusButton
                      type="button"
                      variant="outline"
                      onClick={() =>
                        setFaixasForm((lista) => lista.filter((_, i) => i !== indice))
                      }
                      aria-label={`Remover faixa ${indice + 1}`}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden />
                      Remover faixa
                    </NexusButton>
                  </div>
                ))}
              </div>
              <NexusButton
                type="button"
                variant="outline"
                className="mt-2"
                onClick={() =>
                  setFaixasForm((lista) => [...lista, { ate: '', aliquota: '', extras: [] }])
                }
              >
                <Plus className="h-4 w-4" aria-hidden />
                Adicionar faixa
              </NexusButton>
            </div>
            <div className="md:col-span-2">
              <p className="text-sm font-medium text-nexus-petrol">Parâmetros</p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                Valores avulsos da tabela, como o teto e a dedução por dependente.
              </p>
              <div className="mt-2 space-y-2">
                {parametrosForm.map((parametro, indice) => (
                  <div
                    key={indice}
                    className="flex flex-wrap items-end gap-2 rounded-lg border border-border p-2.5"
                  >
                    <FormField label="Nome" className="min-w-[200px] flex-1">
                      <TextInput
                        value={parametro.nome}
                        onChange={(e) =>
                          setParametrosForm((lista) =>
                            lista.map((item, i) =>
                              i === indice ? { ...item, nome: e.target.value } : item,
                            ),
                          )
                        }
                        placeholder="Ex.: Teto (R$)"
                        aria-label={`Parâmetro ${indice + 1}: nome`}
                      />
                    </FormField>
                    <FormField label="Valor" className="min-w-[150px] flex-1">
                      <TextInput
                        inputMode="decimal"
                        disabled={
                          parametro.original !== null && typeof parametro.original === 'object'
                        }
                        value={parametro.valor}
                        onChange={(e) =>
                          setParametrosForm((lista) =>
                            lista.map((item, i) =>
                              i === indice ? { ...item, valor: e.target.value } : item,
                            ),
                          )
                        }
                        placeholder="Ex.: 8.157,41"
                        aria-label={`Parâmetro ${indice + 1}: valor`}
                      />
                    </FormField>
                    <NexusButton
                      type="button"
                      variant="outline"
                      onClick={() =>
                        setParametrosForm((lista) => lista.filter((_, i) => i !== indice))
                      }
                      aria-label={`Remover parâmetro ${parametro.nome || indice + 1}`}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden />
                      Remover
                    </NexusButton>
                  </div>
                ))}
              </div>
              <NexusButton
                type="button"
                variant="outline"
                className="mt-2"
                onClick={() =>
                  setParametrosForm((lista) => [...lista, { chave: null, nome: '', valor: '' }])
                }
              >
                <Plus className="h-4 w-4" aria-hidden />
                Adicionar parâmetro
              </NexusButton>
            </div>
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
