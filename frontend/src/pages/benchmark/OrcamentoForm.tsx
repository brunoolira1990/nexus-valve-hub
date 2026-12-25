import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { PageHeader } from '@/components/PageHeader';
import { FormField, FormSection } from '@/components/nexus';
import { SelectInput } from '@/components/nexus/inputs';
import { LoadingState } from '@/components/pattern/PageStates';
import {
  benchmarkLookups,
  benchmarkService,
  type Orcamento,
} from '@/services/api/benchmark';
import { BannerErro, BannerSucesso, mensagemErro, moeda } from './benchmarkShared';
import {
  CampoDecimal,
  CampoObservacoes,
  CampoSelect,
  CampoTexto,
  ResumoDetalhe,
  RodapeFormulario,
  decimalCampo,
  hojeIso,
  numeroCampo,
  useExcluir,
  useIdRota,
  useLookups,
} from './benchmarkFormShared';

export function OrcamentoFormPage() {
  const id = useIdRota();
  const navigate = useNavigate();
  const listaHref = '/financeiro/orcamentos';
  const opcoes = useLookups({
    empresas: benchmarkLookups.empresas,
    centros: benchmarkLookups.centrosCusto,
    categorias: benchmarkLookups.categoriasFinanceiras,
  });
  const [carregando, setCarregando] = useState(Boolean(id));
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [sucesso, setSucesso] = useState<string | null>(null);
  const [original, setOriginal] = useState<Orcamento | null>(null);
  const [empresa, setEmpresa] = useState('');
  const [competencia, setCompetencia] = useState(hojeIso().slice(0, 7));
  const [tipo, setTipo] = useState('DESPESA');
  const [centroCusto, setCentroCusto] = useState('');
  const [categoria, setCategoria] = useState('');
  const [valorOrcado, setValorOrcado] = useState('');
  const [observacoes, setObservacoes] = useState('');
  const { excluindo, erroExcluir, aoExcluir } = useExcluir(
    benchmarkService.excluirOrcamento,
    listaHref,
    'Excluir este orçamento?',
  );

  useEffect(() => {
    if (!id) return;
    let ativo = true;
    benchmarkService
      .orcamento(id)
      .then((orcamento) => {
        if (!ativo) return;
        setOriginal(orcamento);
        setEmpresa(String(orcamento.empresa));
        setCompetencia(orcamento.competencia);
        setTipo(orcamento.tipo);
        setCentroCusto(orcamento.centro_custo ? String(orcamento.centro_custo) : '');
        setCategoria(orcamento.categoria ? String(orcamento.categoria) : '');
        setValorOrcado(decimalCampo(orcamento.valor_orcado));
        setObservacoes(orcamento.observacoes || '');
      })
      .catch((err) => ativo && setErro(mensagemErro(err, 'Orçamento não encontrado.')))
      .finally(() => ativo && setCarregando(false));
    return () => {
      ativo = false;
    };
  }, [id]);

  const salvar = async (evento: FormEvent) => {
    evento.preventDefault();
    setErro(null);
    setSucesso(null);
    if (!empresa) return setErro('Selecione a empresa.');
    const [ano, mes] = competencia.split('-').map(Number);
    if (!ano || !mes || mes < 1 || mes > 12)
      return setErro('Informe a competência no formato ano-mês (ex.: 2026-12).');
    const valor = numeroCampo(valorOrcado);
    if (Number.isNaN(valor) || valor < 0)
      return setErro('Valor orçado não pode ser negativo.');
    setSalvando(true);
    try {
      const orcamento = await benchmarkService.salvarOrcamento(
        {
          empresa: Number(empresa),
          ano,
          mes,
          tipo,
          centro_custo: centroCusto ? Number(centroCusto) : null,
          categoria: categoria ? Number(categoria) : null,
          valor_orcado: valor.toFixed(2),
          observacoes,
        },
        id,
      );
      setSucesso('Orçamento salvo.');
      navigate(`${listaHref}/${orcamento.id}`, { replace: true });
    } catch (err) {
      setErro(mensagemErro(err, 'Não foi possível salvar o orçamento.'));
    } finally {
      setSalvando(false);
    }
  };

  if (carregando) return <LoadingState variant="table" message="Carregando orçamento…" />;

  return (
    <div>
      <PageHeader
        title={id ? `Orçamento ${original?.competencia || ''}` : 'Novo orçamento'}
        description="Orçado do mês por empresa, centro de custo e conta. Centro/conta vazios = consolidado de todos."
        onBack={() => navigate(listaHref)}
      />
      <BannerErro mensagem={erro || erroExcluir} />
      <BannerSucesso mensagem={sucesso} />
      {original ? (
        <ResumoDetalhe
          itens={[
            { rotulo: 'Orçado', valor: moeda(original.valor_orcado) },
            { rotulo: 'Realizado', valor: moeda(original.valor_realizado) },
            { rotulo: 'Variação', valor: moeda(original.variacao) },
            {
              rotulo: 'Situação',
              valor: original.estourado
                ? `Estourado (${decimalCampo(original.percentual_realizado)}%)`
                : `Dentro do orçado (${decimalCampo(original.percentual_realizado)}%)`,
            },
          ]}
        />
      ) : null}
      <form onSubmit={salvar} className="space-y-4">
        <FormSection title="Dados do orçamento" columns={2}>
          <CampoSelect rotulo="Empresa" valor={empresa} aoMudar={setEmpresa} opcoes={opcoes.empresas || []} obrigatorio />
          <CampoTexto rotulo="Competência (ano-mês)" valor={competencia} aoMudar={setCompetencia} obrigatorio placeholder="2026-12" />
          <FormField label="Tipo" required>
            <SelectInput value={tipo} onChange={(e) => setTipo(e.target.value)}>
              <option value="DESPESA">Despesa</option>
              <option value="RECEITA">Receita</option>
            </SelectInput>
          </FormField>
          <CampoDecimal rotulo="Valor orçado (R$)" valor={valorOrcado} aoMudar={setValorOrcado} obrigatorio />
          <CampoSelect rotulo="Centro de custo" valor={centroCusto} aoMudar={setCentroCusto} opcoes={opcoes.centros || []} vazioLabel="Consolidado (todos)" />
          <CampoSelect rotulo="Conta (categoria financeira)" valor={categoria} aoMudar={setCategoria} opcoes={opcoes.categorias || []} vazioLabel="Consolidado (todas)" />
          <CampoObservacoes valor={observacoes} aoMudar={setObservacoes} />
        </FormSection>
        <RodapeFormulario
          listaHref={listaHref}
          salvando={salvando}
          aoExcluir={id ? () => void aoExcluir(id) : undefined}
          excluindo={excluindo}
        />
      </form>
    </div>
  );
}
