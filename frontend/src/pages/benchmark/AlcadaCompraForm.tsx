import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { PageHeader } from '@/components/PageHeader';
import { FormSection, NexusButton } from '@/components/nexus';
import { LoadingState } from '@/components/pattern/PageStates';
import {
  benchmarkLookups,
  benchmarkService,
  type AlcadaCompra,
  type AprovacaoCompra,
} from '@/services/api/benchmark';
import { BannerErro, BannerSucesso, mensagemErro, moeda } from './benchmarkShared';
import {
  CampoDecimal,
  CampoObservacoes,
  CampoSelect,
  CampoSimNao,
  ResumoDetalhe,
  RodapeFormulario,
  decimalCampo,
  numeroCampo,
  useExcluir,
  useIdRota,
  useLookups,
} from './benchmarkFormShared';

export function AlcadaCompraFormPage() {
  const id = useIdRota();
  const navigate = useNavigate();
  const listaHref = '/compras/alcadas';
  const opcoes = useLookups({
    empresas: benchmarkLookups.empresas,
    usuarios: benchmarkLookups.usuarios,
  });
  const [carregando, setCarregando] = useState(Boolean(id));
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [sucesso, setSucesso] = useState<string | null>(null);
  const [original, setOriginal] = useState<AlcadaCompra | null>(null);
  const [aprovacoes, setAprovacoes] = useState<AprovacaoCompra[]>([]);
  const [empresa, setEmpresa] = useState('');
  const [aprovador, setAprovador] = useState('');
  const [valorMinimo, setValorMinimo] = useState('');
  const [valorMaximo, setValorMaximo] = useState('');
  const [ativa, setAtiva] = useState(true);
  const [observacoes, setObservacoes] = useState('');
  const { excluindo, erroExcluir, aoExcluir } = useExcluir(
    benchmarkService.excluirAlcadaCompra,
    listaHref,
    'Excluir esta faixa de limite de aprovação?',
  );

  const carregar = async () => {
    if (!id) return;
    const [alcada, lista] = await Promise.all([
      benchmarkService.alcadaCompra(id),
      benchmarkService.aprovacoesCompra(id).catch(() => []),
    ]);
    setOriginal(alcada);
    setAprovacoes(lista);
    setEmpresa(String(alcada.empresa));
    setAprovador(String(alcada.aprovador));
    setValorMinimo(decimalCampo(alcada.valor_minimo));
    setValorMaximo(decimalCampo(alcada.valor_maximo));
    setAtiva(alcada.ativa);
    setObservacoes(alcada.observacoes || '');
  };

  useEffect(() => {
    if (!id) return;
    let ativo = true;
    carregar()
      .catch((err) => ativo && setErro(mensagemErro(err, 'Limite de aprovação não encontrado.')))
      .finally(() => ativo && setCarregando(false));
    return () => {
      ativo = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const salvar = async (evento: FormEvent) => {
    evento.preventDefault();
    setErro(null);
    setSucesso(null);
    if (!empresa) return setErro('Selecione a empresa.');
    if (!aprovador) return setErro('Selecione o aprovador da faixa.');
    const minimo = numeroCampo(valorMinimo);
    if (Number.isNaN(minimo) || minimo < 0)
      return setErro('Valor mínimo inválido (não pode ser negativo).');
    const maximo = valorMaximo.trim() ? numeroCampo(valorMaximo) : null;
    if (maximo !== null && (Number.isNaN(maximo) || maximo < minimo))
      return setErro('Valor máximo deve ser maior ou igual ao mínimo (vazio = sem teto).');
    setSalvando(true);
    try {
      const alcada = await benchmarkService.salvarAlcadaCompra(
        {
          empresa: Number(empresa),
          aprovador: Number(aprovador),
          valor_minimo: minimo.toFixed(2),
          valor_maximo: maximo === null ? null : maximo.toFixed(2),
          ativa,
          observacoes,
        },
        id,
      );
      setSucesso('Limite de aprovação salvo. Pedidos dentro da faixa passam a exigir aprovação.');
      navigate(`${listaHref}/${alcada.id}`, { replace: true });
    } catch (err) {
      setErro(mensagemErro(err, 'Não foi possível salvar o limite de aprovação.'));
    } finally {
      setSalvando(false);
    }
  };

  const decidir = async (aprovacao: AprovacaoCompra, aprovar: boolean) => {
    setErro(null);
    try {
      if (aprovar) {
        await benchmarkService.aprovarCompra(aprovacao.id);
      } else {
        const motivo = window.prompt('Motivo da rejeição:') || '';
        if (!motivo.trim()) return;
        await benchmarkService.rejeitarCompra(aprovacao.id, motivo);
      }
      await carregar();
    } catch (err) {
      setErro(mensagemErro(err, 'Não foi possível decidir a aprovação.'));
    }
  };

  if (carregando) return <LoadingState variant="table" message="Carregando limite de aprovação…" />;

  return (
    <div>
      <PageHeader
        title={id ? 'Limite de aprovação de compras — detalhe' : 'Novo limite de aprovação de compras'}
        description="Faixa de valor por aprovador. Pedido dentro da faixa fica aguardando aprovação e não pode ser salvo de novo sem a decisão do aprovador."
        onBack={() => navigate(listaHref)}
      />
      <BannerErro mensagem={erro || erroExcluir} />
      <BannerSucesso mensagem={sucesso} />
      {original ? (
        <ResumoDetalhe
          itens={[
            { rotulo: 'Aprovador', valor: original.aprovador_nome },
            { rotulo: 'A partir de', valor: moeda(original.valor_minimo) },
            {
              rotulo: 'Até',
              valor: original.valor_maximo ? moeda(original.valor_maximo) : 'Sem teto',
            },
            { rotulo: 'Ativa', valor: original.ativa ? 'Sim' : 'Não' },
          ]}
        />
      ) : null}
      <form onSubmit={salvar} className="space-y-4">
        <FormSection title="Faixa de aprovação" columns={2}>
          <CampoSelect rotulo="Empresa" valor={empresa} aoMudar={setEmpresa} opcoes={opcoes.empresas || []} obrigatorio />
          <CampoSelect rotulo="Aprovador" valor={aprovador} aoMudar={setAprovador} opcoes={opcoes.usuarios || []} obrigatorio ajuda="Quem decide os pedidos dentro desta faixa." />
          <CampoDecimal rotulo="A partir de (R$)" valor={valorMinimo} aoMudar={setValorMinimo} obrigatorio ajuda="Pedido com valor maior ou igual entra na faixa." />
          <CampoDecimal rotulo="Até (R$)" valor={valorMaximo} aoMudar={setValorMaximo} ajuda="Vazio = sem teto." placeholder="Sem teto" />
          <CampoSimNao rotulo="Ativa" valor={ativa} aoMudar={setAtiva} ajuda="Faixa inativa não exige aprovação." />
          <CampoObservacoes valor={observacoes} aoMudar={setObservacoes} />
        </FormSection>
        <RodapeFormulario
          listaHref={listaHref}
          salvando={salvando}
          aoExcluir={id ? () => void aoExcluir(id) : undefined}
          excluindo={excluindo}
        />
      </form>

      {id ? (
        <section className="nexus-card mt-4 p-5" aria-label="Aprovações desta faixa">
          <h2 className="font-display text-[15px] font-semibold text-nexus-petrol">
            Aprovações desta faixa
          </h2>
          {aprovacoes.length === 0 ? (
            <p className="mt-2 text-sm text-muted-foreground">
              Nenhuma solicitação ainda. Pedidos dentro da faixa aparecem aqui.
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-border">
              {aprovacoes.map((aprovacao) => (
                <li key={aprovacao.id} className="flex flex-wrap items-center gap-3 py-3">
                  <div className="min-w-0 flex-1">
                    <Link
                      to={`/pedidos-compra/${aprovacao.pedido_compra}`}
                      className="font-semibold text-nexus-petrol hover:underline"
                    >
                      {aprovacao.pedido_numero}
                    </Link>
                    <p className="text-xs text-muted-foreground">
                      {moeda(aprovacao.valor)} · {aprovacao.status_display}
                      {aprovacao.motivo ? ` · ${aprovacao.motivo}` : ''}
                    </p>
                  </div>
                  {aprovacao.status === 'PENDENTE' ? (
                    <span className="flex gap-2">
                      <NexusButton type="button" size="sm" onClick={() => void decidir(aprovacao, true)}>
                        Aprovar
                      </NexusButton>
                      <NexusButton type="button" size="sm" variant="outline" onClick={() => void decidir(aprovacao, false)}>
                        Rejeitar
                      </NexusButton>
                    </span>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}
    </div>
  );
}
