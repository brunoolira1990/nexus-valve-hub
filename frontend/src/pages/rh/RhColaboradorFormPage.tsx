import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Save } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { NexusButton } from '@/components/nexus';
import { FormField, FormSection } from '@/components/nexus/FormField';
import { CurrencyInput, DateInput, NumberInput, SelectInput, TextInput, TextareaInput } from '@/components/nexus/inputs';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { empresasService } from '@/services/api/empresas';
import { getEmpresaAtivaAtual } from '@/lib/empresaAtiva';
import { rhService, type ColaboradorSelect, type VinculoRhPayload } from '@/services/api/rh';
import type { Empresa } from '@/types';
import { BannerErro, OPCOES_TIPO_CONTRATO, decimalApi, decimalCampo, mensagemErro } from './rhShared';

type FormState = {
  colaborador: string;
  empresa: string;
  matricula: string;
  cargo: string;
  departamento: string;
  centro_custo: string;
  tipo_contrato: string;
  data_admissao: string;
  salario: string;
  jornada_horas_semanais: string;
  horas_mes: string;
  dependentes_irrf: string;
  banco: string;
  agencia: string;
  conta: string;
  chave_pix: string;
  observacoes: string;
};

const VAZIO: FormState = {
  colaborador: '',
  empresa: '',
  matricula: '',
  cargo: '',
  departamento: '',
  centro_custo: '',
  tipo_contrato: 'CLT',
  data_admissao: '',
  salario: '',
  jornada_horas_semanais: '44',
  horas_mes: '220',
  dependentes_irrf: '0',
  banco: '',
  agencia: '',
  conta: '',
  chave_pix: '',
  observacoes: '',
};

/** Novo/editar vínculo em seções dedicadas (sem modal):
 * vínculo, contrato, salário/jornada e dados bancários. */
export default function RhColaboradorFormPage() {
  const { id } = useParams();
  const editando = Boolean(id);
  const navigate = useNavigate();
  const [form, setForm] = useState<FormState>(VAZIO);
  const [colaboradores, setColaboradores] = useState<ColaboradorSelect[]>([]);
  const [buscaColaborador, setBuscaColaborador] = useState('');
  const [empresas, setEmpresas] = useState<Empresa[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [nomeAtual, setNomeAtual] = useState('');

  const set = (campo: keyof FormState) => (valor: string) => setForm((f) => ({ ...f, [campo]: valor }));

  useEffect(() => {
    let ativo = true;
    (async () => {
      try {
        const [listaColaboradores, listaEmpresas] = await Promise.all([
          rhService.colaboradoresParaSelect().catch(() => [] as ColaboradorSelect[]),
          empresasService.getAll().catch(() => [] as Empresa[]),
        ]);
        if (!ativo) return;
        setColaboradores(listaColaboradores);
        setEmpresas(listaEmpresas);
        const empresaAtiva = getEmpresaAtivaAtual();
        if (empresaAtiva && /^\d+$/.test(empresaAtiva)) {
          setForm((f) => (f.empresa ? f : { ...f, empresa: empresaAtiva }));
        } else if (listaEmpresas.length === 1) {
          setForm((f) => (f.empresa ? f : { ...f, empresa: String(listaEmpresas[0].id) }));
        }
        if (id) {
          const vinculo = await rhService.obterVinculo(Number(id));
          if (!ativo) return;
          setNomeAtual(vinculo.colaborador_nome);
          setForm({
            colaborador: String(vinculo.colaborador),
            empresa: String(vinculo.empresa),
            matricula: vinculo.matricula || '',
            cargo: vinculo.cargo || '',
            departamento: vinculo.departamento || '',
            centro_custo: vinculo.centro_custo || '',
            tipo_contrato: vinculo.tipo_contrato || 'CLT',
            data_admissao: (vinculo.data_admissao || '').slice(0, 10),
            salario: decimalCampo(vinculo.salario),
            jornada_horas_semanais: decimalCampo(vinculo.jornada_horas_semanais),
            horas_mes: decimalCampo(vinculo.horas_mes),
            dependentes_irrf: String(vinculo.dependentes_irrf ?? 0),
            banco: vinculo.banco || '',
            // Agência/conta voltam mascaradas na leitura: só preenche se vierem inteiras.
            agencia: vinculo.agencia || '',
            conta: vinculo.conta || '',
            chave_pix: vinculo.chave_pix || '',
            observacoes: vinculo.observacoes || '',
          });
        }
      } catch (err) {
        if (ativo) setErro(mensagemErro(err, 'Não foi possível carregar o vínculo.'));
      } finally {
        if (ativo) setCarregando(false);
      }
    })();
    return () => {
      ativo = false;
    };
  }, [id]);

  const buscarColaboradores = async (termo: string) => {
    setBuscaColaborador(termo);
    try {
      setColaboradores(await rhService.colaboradoresParaSelect(termo));
    } catch {
      /* mantém a lista atual */
    }
  };

  const salvar = async (event: FormEvent) => {
    event.preventDefault();
    setErro(null);
    if (!form.colaborador) return setErro('Selecione o colaborador do cadastro.');
    if (!form.empresa) return setErro('Selecione a empresa do vínculo.');
    if (!form.data_admissao) return setErro('Informe a data de admissão.');
    if (!form.salario) return setErro('Informe o salário.');

    const payload: VinculoRhPayload = {
      colaborador: Number(form.colaborador),
      empresa: Number(form.empresa),
      matricula: form.matricula.trim(),
      cargo: form.cargo.trim(),
      departamento: form.departamento.trim(),
      centro_custo: form.centro_custo.trim(),
      tipo_contrato: form.tipo_contrato,
      data_admissao: form.data_admissao,
      salario: decimalApi(form.salario),
      jornada_horas_semanais: form.jornada_horas_semanais ? decimalApi(form.jornada_horas_semanais) : undefined,
      horas_mes: form.horas_mes ? decimalApi(form.horas_mes) : undefined,
      dependentes_irrf: Number(form.dependentes_irrf || 0),
      banco: form.banco.trim(),
      chave_pix: form.chave_pix.trim(),
      observacoes: form.observacoes.trim(),
    };
    // Não sobrescreve agência/conta com vazio na edição (leitura é mascarada).
    if (form.agencia.trim()) payload.agencia = form.agencia.trim();
    if (form.conta.trim()) payload.conta = form.conta.trim();

    setSalvando(true);
    try {
      const salvo = editando
        ? await rhService.atualizarVinculo(Number(id), payload)
        : await rhService.criarVinculo(payload);
      navigate(`/rh/colaboradores/${salvo.id}`);
    } catch (err) {
      setErro(mensagemErro(err, 'Não foi possível salvar o vínculo. Confira os campos.'));
    } finally {
      setSalvando(false);
    }
  };

  if (carregando) return <LoadingState variant="page" message="Carregando vínculo…" />;

  return (
    <div>
      <button type="button" className="nexus-back-btn" onClick={() => navigate('/rh/colaboradores')}>
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Voltar para colaboradores
      </button>
      <PageHeader
        title={editando ? `Editar vínculo${nomeAtual ? ` · ${nomeAtual}` : ''}` : 'Novo vínculo'}
        description="Admissão na folha: pessoa do cadastro, contrato, salário/jornada e conta para pagamento."
      />
      <BannerErro mensagem={erro} />
      {erro && editando && !form.colaborador ? (
        <ErrorState message={erro} onRetry={() => window.location.reload()} />
      ) : (
        <form onSubmit={salvar} className="space-y-3.5">
          <FormSection title="Vínculo" description="Quem é a pessoa e em qual empresa ela entra na folha.">
            <FormField label="Buscar colaborador" helperText="Cadastro de Colaboradores (Cadastros).">
              <TextInput
                value={buscaColaborador}
                onChange={(e) => void buscarColaboradores(e.target.value)}
                placeholder="Digite para filtrar a lista…"
              />
            </FormField>
            <FormField label="Colaborador" required>
              <SelectInput value={form.colaborador} onChange={(e) => set('colaborador')(e.target.value)}>
                <option value="">Selecione…</option>
                {colaboradores.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.nome}
                    {c.codigo ? ` · ${c.codigo}` : ''}
                  </option>
                ))}
                {editando && form.colaborador && !colaboradores.some((c) => String(c.id) === form.colaborador) ? (
                  <option value={form.colaborador}>{nomeAtual || 'Colaborador atual'}</option>
                ) : null}
              </SelectInput>
            </FormField>
            <FormField label="Empresa" required>
              <SelectInput value={form.empresa} onChange={(e) => set('empresa')(e.target.value)}>
                <option value="">Selecione…</option>
                {empresas.map((empresa) => (
                  <option key={empresa.id} value={empresa.id}>
                    {empresa.nome_fantasia || empresa.razao_social}
                  </option>
                ))}
              </SelectInput>
            </FormField>
            <FormField label="Matrícula">
              <TextInput value={form.matricula} onChange={(e) => set('matricula')(e.target.value)} placeholder="Ex.: 000123" />
            </FormField>
            <FormField label="Cargo">
              <TextInput value={form.cargo} onChange={(e) => set('cargo')(e.target.value)} placeholder="Ex.: Vendedor interno" />
            </FormField>
            <FormField label="Departamento">
              <TextInput value={form.departamento} onChange={(e) => set('departamento')(e.target.value)} placeholder="Ex.: Comercial" />
            </FormField>
            <FormField label="Centro de custo">
              <TextInput value={form.centro_custo} onChange={(e) => set('centro_custo')(e.target.value)} placeholder="Opcional" />
            </FormField>
          </FormSection>

          <FormSection title="Contrato" description="Tipo de contratação e admissão.">
            <FormField label="Tipo de contrato" required>
              <SelectInput value={form.tipo_contrato} onChange={(e) => set('tipo_contrato')(e.target.value)}>
                {OPCOES_TIPO_CONTRATO.map((opcao) => (
                  <option key={opcao.value} value={opcao.value}>
                    {opcao.label}
                  </option>
                ))}
              </SelectInput>
            </FormField>
            <FormField label="Data de admissão" required>
              <DateInput value={form.data_admissao} onChange={(e) => set('data_admissao')(e.target.value)} />
            </FormField>
            <FormField label="Dependentes para IRRF" helperText="Quantidade que reduz a base do imposto de renda.">
              <NumberInput min="0" step="1" value={form.dependentes_irrf} onChange={(e) => set('dependentes_irrf')(e.target.value)} />
            </FormField>
          </FormSection>

          <FormSection title="Salário e jornada" description="Base do cálculo da folha.">
            <FormField label="Salário mensal (R$)" required>
              <CurrencyInput value={form.salario} onChange={(e) => set('salario')(e.target.value)} placeholder="Ex.: 3.500,00" />
            </FormField>
            <FormField label="Jornada semanal (horas)">
              <NumberInput min="0" step="0.5" value={form.jornada_horas_semanais} onChange={(e) => set('jornada_horas_semanais')(e.target.value)} />
            </FormField>
            <FormField label="Horas no mês" helperText="Divisor do salário-hora (CLT 44h = 220).">
              <NumberInput min="0" step="1" value={form.horas_mes} onChange={(e) => set('horas_mes')(e.target.value)} />
            </FormField>
          </FormSection>

          <FormSection
            title="Dados bancários"
            description={
              editando
                ? 'Agência e conta aparecem mascaradas; preencha só se for trocar.'
                : 'Conta para pagamento do salário.'
            }
          >
            <FormField label="Banco">
              <TextInput value={form.banco} onChange={(e) => set('banco')(e.target.value)} placeholder="Ex.: Itaú" />
            </FormField>
            <FormField label="Agência">
              <TextInput value={form.agencia} onChange={(e) => set('agencia')(e.target.value)} placeholder={editando ? 'Manter atual' : 'Ex.: 0001'} />
            </FormField>
            <FormField label="Conta">
              <TextInput value={form.conta} onChange={(e) => set('conta')(e.target.value)} placeholder={editando ? 'Manter atual' : 'Ex.: 12345-6'} />
            </FormField>
            <FormField label="Chave Pix">
              <TextInput value={form.chave_pix} onChange={(e) => set('chave_pix')(e.target.value)} placeholder="Opcional" />
            </FormField>
            <FormField label="Observações" className="md:col-span-2">
              <TextareaInput value={form.observacoes} onChange={(e) => set('observacoes')(e.target.value)} rows={3} />
            </FormField>
          </FormSection>

          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-between">
            <NexusButton type="button" variant="outline" onClick={() => navigate('/rh/colaboradores')}>
              Cancelar
            </NexusButton>
            <NexusButton type="submit" variant="primary" disabled={salvando}>
              <Save className="h-4 w-4" aria-hidden />
              {salvando ? 'Salvando…' : editando ? 'Salvar vínculo' : 'Admitir na folha'}
            </NexusButton>
          </div>
        </form>
      )}
    </div>
  );
}
