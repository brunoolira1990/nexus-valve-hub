import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { Plus, Trash2 } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { FormField, FormSection, NexusButton } from '@/components/nexus';
import { SelectInput } from '@/components/nexus/inputs';
import { LoadingState } from '@/components/pattern/PageStates';
import {
  benchmarkLookups,
  benchmarkService,
  type TabelaPreco,
} from '@/services/api/benchmark';
import { BannerErro, BannerSucesso, dataBr, mensagemErro, moeda } from './benchmarkShared';
import {
  CampoData,
  CampoDecimal,
  CampoObservacoes,
  CampoSelect,
  CampoSimNao,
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

type ItemTabelaForm = {
  id?: number;
  alvo: 'produto' | 'familia';
  produto: string;
  familia: string;
  preco: string;
  quantidade_minima: string;
  desconto_maximo_percentual: string;
};

const itemTabelaVazio = (): ItemTabelaForm => ({
  alvo: 'produto',
  produto: '',
  familia: '',
  preco: '',
  quantidade_minima: '0',
  desconto_maximo_percentual: '',
});

export function TabelaPrecoFormPage() {
  const id = useIdRota();
  const navigate = useNavigate();
  const listaHref = '/comercial/tabelas-preco';
  const opcoes = useLookups({
    empresas: benchmarkLookups.empresas,
    produtos: benchmarkLookups.produtos,
    familias: benchmarkLookups.familias,
  });
  const [carregando, setCarregando] = useState(Boolean(id));
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [sucesso, setSucesso] = useState<string | null>(null);
  const [original, setOriginal] = useState<TabelaPreco | null>(null);
  const [empresa, setEmpresa] = useState('');
  const [nome, setNome] = useState('');
  const [inicio, setInicio] = useState(hojeIso());
  const [fim, setFim] = useState('');
  const [ativa, setAtiva] = useState(true);
  const [descontoMaximo, setDescontoMaximo] = useState('0');
  const [observacoes, setObservacoes] = useState('');
  const [itens, setItens] = useState<ItemTabelaForm[]>([itemTabelaVazio()]);
  const { excluindo, erroExcluir, aoExcluir } = useExcluir(
    benchmarkService.excluirTabelaPreco,
    listaHref,
    'Excluir esta tabela de preço e seus itens?',
  );

  useEffect(() => {
    if (!id) return;
    let ativo = true;
    benchmarkService
      .tabelaPreco(id)
      .then((tabela) => {
        if (!ativo) return;
        setOriginal(tabela);
        setEmpresa(String(tabela.empresa));
        setNome(tabela.nome);
        setInicio(tabela.vigencia_inicio);
        setFim(tabela.vigencia_fim || '');
        setAtiva(tabela.ativa);
        setDescontoMaximo(decimalCampo(tabela.desconto_maximo_percentual));
        setObservacoes(tabela.observacoes || '');
        setItens(
          (tabela.itens || []).map((item) => ({
            id: item.id,
            alvo: item.produto ? 'produto' : 'familia',
            produto: item.produto ? String(item.produto) : '',
            familia: item.familia ? String(item.familia) : '',
            preco: decimalCampo(item.preco),
            quantidade_minima: decimalCampo(item.quantidade_minima) || '0',
            desconto_maximo_percentual: decimalCampo(item.desconto_maximo_percentual),
          })),
        );
      })
      .catch((err) => ativo && setErro(mensagemErro(err, 'Tabela não encontrada.')))
      .finally(() => ativo && setCarregando(false));
    return () => {
      ativo = false;
    };
  }, [id]);

  const atualizarItem = (indice: number, patch: Partial<ItemTabelaForm>) =>
    setItens((atuais) =>
      atuais.map((item, i) => (i === indice ? { ...item, ...patch } : item)),
    );

  const salvar = async (evento: FormEvent) => {
    evento.preventDefault();
    setErro(null);
    setSucesso(null);
    const desconto = numeroCampo(descontoMaximo);
    if (!empresa) return setErro('Selecione a empresa da tabela.');
    if (!nome.trim()) return setErro('Informe o nome da tabela.');
    if (!inicio) return setErro('Informe o início da vigência.');
    if (fim && fim < inicio)
      return setErro('Fim da vigência anterior ao início.');
    if (Number.isNaN(desconto) || desconto < 0 || desconto > 100)
      return setErro('Desconto máximo deve ficar entre 0% e 100%.');
    for (const [indice, item] of itens.entries()) {
      const alvoId = item.alvo === 'produto' ? item.produto : item.familia;
      if (!alvoId)
        return setErro(`Item ${indice + 1}: selecione o ${item.alvo}.`);
      const preco = numeroCampo(item.preco);
      if (Number.isNaN(preco) || preco <= 0)
        return setErro(`Item ${indice + 1}: preço deve ser maior que zero.`);
      const qtd = numeroCampo(item.quantidade_minima);
      if (Number.isNaN(qtd) || qtd < 0)
        return setErro(`Item ${indice + 1}: quantidade mínima inválida.`);
      if (item.desconto_maximo_percentual.trim()) {
        const descItem = numeroCampo(item.desconto_maximo_percentual);
        if (Number.isNaN(descItem) || descItem < 0 || descItem > 100)
          return setErro(`Item ${indice + 1}: desconto máximo entre 0% e 100%.`);
      }
    }
    setSalvando(true);
    try {
      const tabela = await benchmarkService.salvarTabelaPreco(
        {
          empresa: Number(empresa),
          nome: nome.trim(),
          vigencia_inicio: inicio,
          vigencia_fim: fim || null,
          ativa,
          desconto_maximo_percentual: desconto.toFixed(4),
          observacoes,
        },
        id,
      );
      const idsMantidos = new Set(itens.filter((i) => i.id).map((i) => i.id));
      for (const item of itens) {
        await benchmarkService.salvarItemTabelaPreco(
          {
            tabela: tabela.id,
            produto: item.alvo === 'produto' ? Number(item.produto) : null,
            familia: item.alvo === 'familia' ? Number(item.familia) : null,
            preco: numeroCampo(item.preco).toFixed(4),
            quantidade_minima: numeroCampo(item.quantidade_minima).toFixed(3),
            desconto_maximo_percentual: item.desconto_maximo_percentual.trim()
              ? numeroCampo(item.desconto_maximo_percentual).toFixed(4)
              : null,
          },
          item.id,
        );
      }
      for (const antigo of original?.itens || []) {
        if (!idsMantidos.has(antigo.id)) {
          await benchmarkService.excluirItemTabelaPreco(antigo.id);
        }
      }
      setSucesso('Tabela de preço salva.');
      navigate(`${listaHref}/${tabela.id}`, { replace: true });
    } catch (err) {
      setErro(mensagemErro(err, 'Não foi possível salvar a tabela de preço.'));
    } finally {
      setSalvando(false);
    }
  };

  if (carregando) return <LoadingState variant="table" message="Carregando tabela…" />;

  return (
    <div>
      <PageHeader
        title={id ? `Tabela de preço — ${nome || 'detalhe'}` : 'Nova tabela de preço'}
        description="Política comercial por empresa: vigência, teto de desconto e preços por produto ou família."
        onBack={() => navigate(listaHref)}
      />
      <BannerErro mensagem={erro || erroExcluir} />
      <BannerSucesso mensagem={sucesso} />
      {original ? (
        <ResumoDetalhe
          itens={[
            { rotulo: 'Empresa', valor: original.empresa_nome || `#${original.empresa}` },
            {
              rotulo: 'Vigência',
              valor: `${dataBr(original.vigencia_inicio)} a ${original.vigencia_fim ? dataBr(original.vigencia_fim) : 'aberta'}`,
            },
            { rotulo: 'Itens', valor: original.itens?.length ?? 0 },
            { rotulo: 'Ativa', valor: original.ativa ? 'Sim' : 'Não' },
          ]}
        />
      ) : null}
      <form onSubmit={salvar} className="space-y-4">
        <FormSection title="Dados da tabela" columns={2}>
          <CampoSelect
            rotulo="Empresa"
            valor={empresa}
            aoMudar={setEmpresa}
            opcoes={opcoes.empresas || []}
            obrigatorio
          />
          <CampoTexto rotulo="Nome" valor={nome} aoMudar={setNome} obrigatorio maxLength={120} />
          <CampoData rotulo="Vigência — início" valor={inicio} aoMudar={setInicio} obrigatorio />
          <CampoData
            rotulo="Vigência — fim"
            valor={fim}
            aoMudar={setFim}
            ajuda="Vazio = vigência aberta."
          />
          <CampoDecimal
            rotulo="Desconto máximo da tabela (%)"
            valor={descontoMaximo}
            aoMudar={setDescontoMaximo}
            obrigatorio
            ajuda="Teto de desconto; o item pode restringir mais."
          />
          <CampoSimNao rotulo="Ativa" valor={ativa} aoMudar={setAtiva} />
          <CampoObservacoes valor={observacoes} aoMudar={setObservacoes} />
        </FormSection>

        <FormSection
          title="Itens de preço"
          description="Preço por produto ou por família inteira, com faixa de quantidade mínima."
          columns={1}
        >
          <div className="space-y-3">
            {itens.map((item, indice) => (
              <div
                key={item.id || `novo-${indice}`}
                className="grid gap-3 rounded-xl border border-border p-3 md:grid-cols-6"
              >
                <FormField label="Alvo">
                  <SelectInput
                    value={item.alvo}
                    onChange={(e) =>
                      atualizarItem(indice, {
                        alvo: e.target.value as 'produto' | 'familia',
                      })
                    }
                  >
                    <option value="produto">Produto</option>
                    <option value="familia">Família</option>
                  </SelectInput>
                </FormField>
                <div className="md:col-span-2">
                  {item.alvo === 'produto' ? (
                    <CampoSelect
                      rotulo="Produto"
                      valor={item.produto}
                      aoMudar={(v) => atualizarItem(indice, { produto: v })}
                      opcoes={opcoes.produtos || []}
                      obrigatorio
                    />
                  ) : (
                    <CampoSelect
                      rotulo="Família"
                      valor={item.familia}
                      aoMudar={(v) => atualizarItem(indice, { familia: v })}
                      opcoes={opcoes.familias || []}
                      obrigatorio
                    />
                  )}
                </div>
                <CampoDecimal
                  rotulo="Preço (R$)"
                  valor={item.preco}
                  aoMudar={(v) => atualizarItem(indice, { preco: v })}
                  obrigatorio
                />
                <CampoDecimal
                  rotulo="Qtd. mínima"
                  valor={item.quantidade_minima}
                  aoMudar={(v) => atualizarItem(indice, { quantidade_minima: v })}
                />
                <div className="flex items-end gap-2">
                  <div className="min-w-0 flex-1">
                    <CampoDecimal
                      rotulo="Desc. máx. (%)"
                      valor={item.desconto_maximo_percentual}
                      aoMudar={(v) =>
                        atualizarItem(indice, { desconto_maximo_percentual: v })
                      }
                      placeholder="Herda"
                    />
                  </div>
                  <NexusButton
                    type="button"
                    variant="outline"
                    aria-label={`Remover item ${indice + 1}`}
                    onClick={() =>
                      setItens((atuais) => atuais.filter((_, i) => i !== indice))
                    }
                  >
                    <Trash2 className="h-4 w-4" />
                  </NexusButton>
                </div>
              </div>
            ))}
            <NexusButton
              type="button"
              variant="outline"
              onClick={() => setItens((atuais) => [...atuais, itemTabelaVazio()])}
            >
              <Plus className="h-4 w-4" /> Adicionar item
            </NexusButton>
            {original?.itens?.length ? (
              <p className="text-xs text-muted-foreground">
                Preço mínimo com desconto máximo do primeiro item:{' '}
                {moeda(
                  Number(original.itens[0].preco) *
                    (1 - Number(original.itens[0].desconto_maximo_efetivo || 0) / 100),
                )}
              </p>
            ) : null}
          </div>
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

