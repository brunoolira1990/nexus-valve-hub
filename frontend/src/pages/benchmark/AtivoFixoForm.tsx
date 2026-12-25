import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { PageHeader } from '@/components/PageHeader';
import { FormField, FormSection, NexusButton } from '@/components/nexus';
import { SelectInput } from '@/components/nexus/inputs';
import { LoadingState } from '@/components/pattern/PageStates';
import {
  benchmarkLookups,
  benchmarkService,
  type AtivoFixo,
} from '@/services/api/benchmark';
import { BannerErro, BannerSucesso, dataBr, mensagemErro, moeda } from './benchmarkShared';
import {
  CampoData,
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

export function AtivoFixoFormPage() {
  const id = useIdRota();
  const navigate = useNavigate();
  const listaHref = '/contabil/ativos-fixos';
  const opcoes = useLookups({
    empresas: benchmarkLookups.empresas,
    contas: benchmarkLookups.contasContabeis,
    centros: benchmarkLookups.centrosCusto,
  });
  const [carregando, setCarregando] = useState(Boolean(id));
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [sucesso, setSucesso] = useState<string | null>(null);
  const [original, setOriginal] = useState<AtivoFixo | null>(null);
  const [empresa, setEmpresa] = useState('');
  const [codigo, setCodigo] = useState('');
  const [descricao, setDescricao] = useState('');
  const [categoria, setCategoria] = useState('');
  const [contaContabil, setContaContabil] = useState('');
  const [contaDespesa, setContaDespesa] = useState('');
  const [contaAcumulada, setContaAcumulada] = useState('');
  const [centroCusto, setCentroCusto] = useState('');
  const [dataAquisicao, setDataAquisicao] = useState(hojeIso());
  const [dataInicio, setDataInicio] = useState(hojeIso());
  const [valorAquisicao, setValorAquisicao] = useState('');
  const [valorResidual, setValorResidual] = useState('0');
  const [vidaUtil, setVidaUtil] = useState('60');
  const [observacoes, setObservacoes] = useState('');
  const [competencia, setCompetencia] = useState(hojeIso().slice(0, 7));
  const [dataBaixa, setDataBaixa] = useState(hojeIso());
  const [motivoBaixa, setMotivoBaixa] = useState('ALIENACAO');
  const [valorAlienacao, setValorAlienacao] = useState('0');
  const { excluindo, erroExcluir, aoExcluir } = useExcluir(
    benchmarkService.excluirAtivoFixo,
    listaHref,
    'Excluir este ativo fixo e suas depreciações?',
  );

  const aplicar = (ativo: AtivoFixo) => {
    setOriginal(ativo);
    setEmpresa(String(ativo.empresa));
    setCodigo(ativo.codigo);
    setDescricao(ativo.descricao);
    setCategoria(ativo.categoria || '');
    setContaContabil(ativo.conta_contabil ? String(ativo.conta_contabil) : '');
    setContaDespesa(
      ativo.conta_despesa_depreciacao ? String(ativo.conta_despesa_depreciacao) : '',
    );
    setContaAcumulada(
      ativo.conta_depreciacao_acumulada
        ? String(ativo.conta_depreciacao_acumulada)
        : '',
    );
    setCentroCusto(ativo.centro_custo ? String(ativo.centro_custo) : '');
    setDataAquisicao(ativo.data_aquisicao);
    setDataInicio(ativo.data_inicio_depreciacao);
    setValorAquisicao(decimalCampo(ativo.valor_aquisicao));
    setValorResidual(decimalCampo(ativo.valor_residual));
    setVidaUtil(String(ativo.vida_util_meses));
    setObservacoes(ativo.observacoes || '');
  };

  useEffect(() => {
    if (!id) return;
    let ativo = true;
    benchmarkService
      .ativoFixo(id)
      .then((bem) => ativo && aplicar(bem))
      .catch((err) => ativo && setErro(mensagemErro(err, 'Ativo fixo não encontrado.')))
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
    if (!codigo.trim()) return setErro('Informe o código patrimonial.');
    if (!descricao.trim()) return setErro('Informe a descrição do bem.');
    if (!dataAquisicao || !dataInicio) return setErro('Informe aquisição e início da depreciação.');
    if (dataInicio < dataAquisicao)
      return setErro('Início da depreciação anterior à aquisição.');
    const aquisicao = numeroCampo(valorAquisicao);
    const residual = numeroCampo(valorResidual);
    if (Number.isNaN(aquisicao) || aquisicao <= 0)
      return setErro('Valor de aquisição deve ser maior que zero.');
    if (Number.isNaN(residual) || residual < 0 || residual > aquisicao)
      return setErro('Valor residual entre zero e o valor de aquisição.');
    const vida = Number(vidaUtil);
    if (!Number.isInteger(vida) || vida <= 0)
      return setErro('Vida útil em meses deve ser maior que zero.');
    setSalvando(true);
    try {
      const bem = await benchmarkService.salvarAtivoFixo(
        {
          empresa: Number(empresa),
          codigo: codigo.trim(),
          descricao: descricao.trim(),
          categoria: categoria.trim(),
          conta_contabil: contaContabil ? Number(contaContabil) : null,
          conta_despesa_depreciacao: contaDespesa ? Number(contaDespesa) : null,
          conta_depreciacao_acumulada: contaAcumulada ? Number(contaAcumulada) : null,
          centro_custo: centroCusto ? Number(centroCusto) : null,
          data_aquisicao: dataAquisicao,
          data_inicio_depreciacao: dataInicio,
          valor_aquisicao: aquisicao.toFixed(2),
          valor_residual: residual.toFixed(2),
          vida_util_meses: vida,
          observacoes,
        },
        id,
      );
      setSucesso('Ativo fixo salvo.');
      navigate(`${listaHref}/${bem.id}`, { replace: true });
    } catch (err) {
      setErro(mensagemErro(err, 'Não foi possível salvar o ativo fixo.'));
    } finally {
      setSalvando(false);
    }
  };

  const gerarDepreciacao = async () => {
    if (!id) return;
    const [ano, mes] = competencia.split('-').map(Number);
    if (!ano || !mes) return setErro('Informe a competência (ano-mês).');
    setErro(null);
    try {
      const resultado = await benchmarkService.gerarDepreciacaoAtivo(id, ano, mes);
      const bem = await benchmarkService.ativoFixo(id);
      aplicar(bem);
      setSucesso(
        `Depreciação gerada até ${competencia}: ${resultado.parcelas_criadas ?? 0} parcela(s) nova(s), ${resultado.lancamentos_criados ?? 0} lançamento(s) em rascunho.`,
      );
    } catch (err) {
      setErro(mensagemErro(err, 'Não foi possível gerar a depreciação.'));
    }
  };

  const baixar = async () => {
    if (!id || !window.confirm('Baixar este ativo fixo?')) return;
    setErro(null);
    try {
      const bem = await benchmarkService.baixarAtivoFixo(id, {
        data_baixa: dataBaixa,
        motivo_baixa: motivoBaixa,
        valor_alienacao: (numeroCampo(valorAlienacao) || 0).toFixed(2),
      });
      aplicar(bem);
      setSucesso('Ativo baixado.');
    } catch (err) {
      setErro(mensagemErro(err, 'Não foi possível baixar o ativo.'));
    }
  };

  if (carregando) return <LoadingState variant="table" message="Carregando ativo fixo…" />;

  const depreciacaoMensalPrevia =
    numeroCampo(valorAquisicao) > 0 && Number(vidaUtil) > 0
      ? (numeroCampo(valorAquisicao) - (numeroCampo(valorResidual) || 0)) / Number(vidaUtil)
      : 0;

  return (
    <div>
      <PageHeader
        title={id ? `Ativo fixo ${original?.codigo || ''}` : 'Novo ativo fixo'}
        description="Patrimônio com depreciação linear mensal. Ao gerar a depreciação, o lançamento contábil nasce em rascunho para conferência."
        onBack={() => navigate(listaHref)}
      />
      <BannerErro mensagem={erro || erroExcluir} />
      <BannerSucesso mensagem={sucesso} />
      {original ? (
        <ResumoDetalhe
          itens={[
            { rotulo: 'Status', valor: original.status_display },
            { rotulo: 'Valor de aquisição', valor: moeda(original.valor_aquisicao) },
            { rotulo: 'Depreciação/mês', valor: moeda(original.depreciacao_mensal) },
            { rotulo: 'Valor contábil atual', valor: moeda(original.valor_contabil_atual) },
          ]}
        />
      ) : null}
      <form onSubmit={salvar} className="space-y-4">
        <FormSection title="Dados do bem" columns={2}>
          <CampoSelect rotulo="Empresa" valor={empresa} aoMudar={setEmpresa} opcoes={opcoes.empresas || []} obrigatorio />
          <CampoTexto rotulo="Código patrimonial" valor={codigo} aoMudar={setCodigo} obrigatorio maxLength={32} />
          <CampoTexto rotulo="Descrição" valor={descricao} aoMudar={setDescricao} obrigatorio maxLength={255} />
          <CampoTexto rotulo="Categoria" valor={categoria} aoMudar={setCategoria} placeholder="Máquinas, veículos, móveis…" maxLength={80} />
          <CampoData rotulo="Data de aquisição" valor={dataAquisicao} aoMudar={setDataAquisicao} obrigatorio />
          <CampoData rotulo="Início da depreciação" valor={dataInicio} aoMudar={setDataInicio} obrigatorio ajuda="Conta integral no mês inicial." />
          <CampoDecimal rotulo="Valor de aquisição (R$)" valor={valorAquisicao} aoMudar={setValorAquisicao} obrigatorio />
          <CampoDecimal rotulo="Valor residual (R$)" valor={valorResidual} aoMudar={setValorResidual} />
          <CampoTexto rotulo="Vida útil (meses)" valor={vidaUtil} aoMudar={setVidaUtil} obrigatorio ajuda={depreciacaoMensalPrevia ? `Depreciação mensal prévia: ${moeda(depreciacaoMensalPrevia)}` : undefined} />
          <CampoSelect rotulo="Centro de custo" valor={centroCusto} aoMudar={setCentroCusto} opcoes={opcoes.centros || []} vazioLabel="Sem centro de custo" />
          <CampoObservacoes valor={observacoes} aoMudar={setObservacoes} />
        </FormSection>

        <FormSection
          title="Contas contábeis"
          description="Com despesa e depreciação acumulada informadas, gerar a depreciação cria o lançamento em rascunho (débito despesa, crédito acumulada)."
          columns={2}
        >
          <CampoSelect rotulo="Conta do bem (ativo)" valor={contaContabil} aoMudar={setContaContabil} opcoes={opcoes.contas || []} vazioLabel="Não informada" />
          <CampoSelect rotulo="Conta de despesa de depreciação" valor={contaDespesa} aoMudar={setContaDespesa} opcoes={opcoes.contas || []} vazioLabel="Não informada" />
          <CampoSelect rotulo="Conta de depreciação acumulada" valor={contaAcumulada} aoMudar={setContaAcumulada} opcoes={opcoes.contas || []} vazioLabel="Não informada" />
        </FormSection>

        <RodapeFormulario
          listaHref={listaHref}
          salvando={salvando}
          aoExcluir={id ? () => void aoExcluir(id) : undefined}
          excluindo={excluindo}
        />
      </form>

      {id && original ? (
        <section className="nexus-card mt-4 p-5" aria-label="Depreciação e baixa">
          <h2 className="font-display text-[15px] font-semibold text-nexus-petrol">
            Depreciação e baixa
          </h2>
          <div className="mt-3 grid gap-3 md:grid-cols-4">
            <CampoTexto rotulo="Competência (ano-mês)" valor={competencia} aoMudar={setCompetencia} placeholder="2026-12" />
            <div className="flex items-end">
              <NexusButton type="button" variant="outline" onClick={() => void gerarDepreciacao()}>
                Gerar depreciação
              </NexusButton>
            </div>
          </div>
          {original.depreciacoes?.length ? (
            <ul className="mt-3 divide-y divide-border">
              {original.depreciacoes.map((parcela) => (
                <li key={parcela.id} className="flex flex-wrap gap-3 py-2 text-sm">
                  <span className="font-semibold">{parcela.competencia}</span>
                  <span>{moeda(parcela.valor)}</span>
                  <span className="text-muted-foreground">
                    acumulado {moeda(parcela.acumulado)} · contábil {moeda(parcela.valor_contabil)}
                    {parcela.lancamento_contabil_id
                      ? ` · lançamento rascunho #${parcela.lancamento_contabil_id}`
                      : ' · sem lançamento (contas não informadas)'}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-sm text-muted-foreground">Nenhuma parcela gerada ainda.</p>
          )}
          {original.status !== 'BAIXADO' ? (
            <div className="mt-4 grid gap-3 border-t border-border pt-4 md:grid-cols-4">
              <CampoData rotulo="Data da baixa" valor={dataBaixa} aoMudar={setDataBaixa} />
              <FormField label="Motivo da baixa">
                <SelectInput value={motivoBaixa} onChange={(e) => setMotivoBaixa(e.target.value)}>
                  <option value="ALIENACAO">Alienação / venda</option>
                  <option value="SUCATA">Sucata / obsolescência</option>
                  <option value="PERDA">Perda / sinistro</option>
                  <option value="DOACAO">Doação</option>
                  <option value="OUTRO">Outro</option>
                </SelectInput>
              </FormField>
              <CampoDecimal rotulo="Valor de alienação (R$)" valor={valorAlienacao} aoMudar={setValorAlienacao} />
              <div className="flex items-end">
                <NexusButton type="button" variant="outline" onClick={() => void baixar()}>
                  Baixar ativo
                </NexusButton>
              </div>
            </div>
          ) : (
            <p className="mt-3 text-sm text-muted-foreground">
              Baixado em {dataBr(original.data_baixa)} ({original.motivo_baixa}) · resultado{' '}
              {moeda(original.resultado_baixa)}
            </p>
          )}
        </section>
      ) : null}
    </div>
  );
}
