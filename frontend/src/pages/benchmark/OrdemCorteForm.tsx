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
  type OrdemCorte,
} from '@/services/api/benchmark';
import { BannerErro, BannerSucesso, mensagemErro } from './benchmarkShared';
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
  numeroCampo,
  useExcluir,
  useIdRota,
  useLookups,
} from './benchmarkFormShared';

type ItemCorteForm = {
  id?: number;
  comprimento_mm: string;
  largura_mm: string;
  quantidade: string;
  descricao: string;
};

const itemVazio = (): ItemCorteForm => ({
  comprimento_mm: '',
  largura_mm: '0',
  quantidade: '1',
  descricao: '',
});

export function OrdemCorteFormPage() {
  const id = useIdRota();
  const navigate = useNavigate();
  const listaHref = '/estoque/ordens-corte';
  const opcoes = useLookups({
    empresas: benchmarkLookups.empresas,
    produtos: benchmarkLookups.produtos,
    pedidosVenda: benchmarkLookups.pedidosVenda,
  });
  const [carregando, setCarregando] = useState(Boolean(id));
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [sucesso, setSucesso] = useState<string | null>(null);
  const [original, setOriginal] = useState<OrdemCorte | null>(null);
  const [empresa, setEmpresa] = useState('');
  const [produto, setProduto] = useState('');
  const [pedidoVenda, setPedidoVenda] = useState('');
  const [tipoMaterial, setTipoMaterial] = useState('BARRA');
  const [comprimentoOriginal, setComprimentoOriginal] = useState('');
  const [larguraOriginal, setLarguraOriginal] = useState('0');
  const [espessura, setEspessura] = useState('0');
  const [quantidadeOriginal, setQuantidadeOriginal] = useState('1');
  const [perdaCorte, setPerdaCorte] = useState('3');
  const [baixarEstoque, setBaixarEstoque] = useState(false);
  const [dataPrevista, setDataPrevista] = useState('');
  const [observacoes, setObservacoes] = useState('');
  const [itens, setItens] = useState<ItemCorteForm[]>([itemVazio()]);
  const { excluindo, erroExcluir, aoExcluir } = useExcluir(
    benchmarkService.excluirOrdemCorte,
    listaHref,
    'Excluir esta ordem de corte e seus itens?',
  );

  const aplicar = (ordem: OrdemCorte) => {
    setOriginal(ordem);
    setEmpresa(String(ordem.empresa));
    setProduto(String(ordem.produto));
    setPedidoVenda(ordem.pedido_venda ? String(ordem.pedido_venda) : '');
    setTipoMaterial(ordem.tipo_material);
    setComprimentoOriginal(decimalCampo(ordem.comprimento_original_mm));
    setLarguraOriginal(decimalCampo(ordem.largura_original_mm));
    setEspessura(decimalCampo(ordem.espessura_mm));
    setQuantidadeOriginal(decimalCampo(ordem.quantidade_original));
    setPerdaCorte(decimalCampo(ordem.perda_corte_mm));
    setBaixarEstoque(ordem.baixar_estoque);
    setDataPrevista(ordem.data_prevista || '');
    setObservacoes(ordem.observacoes || '');
    setItens(
      (ordem.itens || []).map((item) => ({
        id: item.id,
        comprimento_mm: decimalCampo(item.comprimento_mm),
        largura_mm: decimalCampo(item.largura_mm),
        quantidade: String(item.quantidade),
        descricao: item.descricao || '',
      })),
    );
  };

  useEffect(() => {
    if (!id) return;
    let ativo = true;
    benchmarkService
      .ordemCorte(id)
      .then((ordem) => ativo && aplicar(ordem))
      .catch((err) => ativo && setErro(mensagemErro(err, 'Ordem de corte não encontrada.')))
      .finally(() => ativo && setCarregando(false));
    return () => {
      ativo = false;
    };
  }, [id]);

  const atualizarItem = (indice: number, patch: Partial<ItemCorteForm>) =>
    setItens((atuais) =>
      atuais.map((item, i) => (i === indice ? { ...item, ...patch } : item)),
    );

  const sobraPrevia = () => {
    const originalMm = numeroCampo(comprimentoOriginal);
    if (!(originalMm > 0)) return null;
    if (tipoMaterial === 'CHAPA') {
      const area = originalMm * (numeroCampo(larguraOriginal) || 0);
      if (!(area > 0)) return null;
      const cortada = itens.reduce(
        (soma, item) =>
          soma +
          (numeroCampo(item.comprimento_mm) || 0) *
            (numeroCampo(item.largura_mm) || 0) *
            (Number(item.quantidade) || 0),
        0,
      );
      return { sobra: area - cortada, unidade: 'mm²', aproveitamento: (cortada / area) * 100 };
    }
    const cortado = itens.reduce(
      (soma, item) =>
        soma + (numeroCampo(item.comprimento_mm) || 0) * (Number(item.quantidade) || 0),
      0,
    );
    const pecas = itens.reduce((soma, item) => soma + (Number(item.quantidade) || 0), 0);
    const sobra = originalMm - cortado - (numeroCampo(perdaCorte) || 0) * pecas;
    return { sobra, unidade: 'mm', aproveitamento: (cortado / originalMm) * 100 };
  };
  const previa = sobraPrevia();

  const salvar = async (evento: FormEvent) => {
    evento.preventDefault();
    setErro(null);
    setSucesso(null);
    if (!empresa) return setErro('Selecione a empresa.');
    if (!produto) return setErro('Selecione o produto (barra/chapa).');
    if (!(numeroCampo(comprimentoOriginal) > 0))
      return setErro('Informe o comprimento original em mm.');
    if (tipoMaterial === 'CHAPA' && !(numeroCampo(larguraOriginal) > 0))
      return setErro('Chapa exige a largura original em mm.');
    if (!(numeroCampo(quantidadeOriginal) > 0))
      return setErro('Quantidade original deve ser maior que zero.');
    if (itens.length === 0) return setErro('Adicione pelo menos uma peça a cortar.');
    for (const [indice, item] of itens.entries()) {
      if (!(numeroCampo(item.comprimento_mm) > 0))
        return setErro(`Peça ${indice + 1}: comprimento maior que zero.`);
      if (tipoMaterial === 'CHAPA' && !(numeroCampo(item.largura_mm) > 0))
        return setErro(`Peça ${indice + 1}: largura maior que zero (chapa).`);
      if (!Number.isInteger(Number(item.quantidade)) || Number(item.quantidade) <= 0)
        return setErro(`Peça ${indice + 1}: quantidade inteira maior que zero.`);
    }
    if (previa && previa.sobra < 0)
      return setErro('Plano inviável: peças + perda excedem a medida original (sobra negativa).');
    setSalvando(true);
    try {
      const ordem = await benchmarkService.salvarOrdemCorte(
        {
          empresa: Number(empresa),
          produto: Number(produto),
          pedido_venda: pedidoVenda ? Number(pedidoVenda) : null,
          tipo_material: tipoMaterial,
          comprimento_original_mm: numeroCampo(comprimentoOriginal).toFixed(3),
          largura_original_mm: (numeroCampo(larguraOriginal) || 0).toFixed(3),
          espessura_mm: (numeroCampo(espessura) || 0).toFixed(3),
          quantidade_original: numeroCampo(quantidadeOriginal).toFixed(3),
          perda_corte_mm: (numeroCampo(perdaCorte) || 0).toFixed(3),
          baixar_estoque: baixarEstoque,
          data_prevista: dataPrevista || null,
          observacoes,
        },
        id,
      );
      const idsMantidos = new Set(itens.filter((i) => i.id).map((i) => i.id));
      for (const item of itens) {
        await benchmarkService.salvarItemOrdemCorte(
          {
            ordem: ordem.id,
            comprimento_mm: numeroCampo(item.comprimento_mm).toFixed(3),
            largura_mm: (numeroCampo(item.largura_mm) || 0).toFixed(3),
            quantidade: Number(item.quantidade),
            descricao: item.descricao.trim(),
          },
          item.id,
        );
      }
      for (const antigo of original?.itens || []) {
        if (!idsMantidos.has(antigo.id)) {
          await benchmarkService.excluirItemOrdemCorte(antigo.id);
        }
      }
      setSucesso('Ordem de corte salva.');
      navigate(`${listaHref}/${ordem.id}`, { replace: true });
    } catch (err) {
      setErro(mensagemErro(err, 'Não foi possível salvar a ordem de corte.'));
    } finally {
      setSalvando(false);
    }
  };

  const agir = async (acao: 'iniciar' | 'concluir' | 'cancelar') => {
    if (!id) return;
    setErro(null);
    try {
      const ordem =
        acao === 'iniciar'
          ? await benchmarkService.iniciarCorte(id)
          : acao === 'concluir'
            ? await benchmarkService.concluirCorte(id)
            : await benchmarkService.cancelarCorte(id);
      aplicar(ordem);
      setSucesso(`Ordem ${ordem.status_display.toLowerCase()}.`);
    } catch (err) {
      setErro(mensagemErro(err, 'Não foi possível atualizar a ordem.'));
    }
  };

  if (carregando) return <LoadingState variant="table" message="Carregando ordem de corte…" />;

  const encerrada = original?.status === 'CONCLUIDA' || original?.status === 'CANCELADA';

  return (
    <div>
      <PageHeader
        title={id ? `Ordem de corte ${original?.numero || ''}` : 'Nova ordem de corte'}
        description="Corte de barra/chapa: medida original, peças, perda de corte e sobra calculada."
        onBack={() => navigate(listaHref)}
      />
      <BannerErro mensagem={erro || erroExcluir} />
      <BannerSucesso mensagem={sucesso} />
      {original ? (
        <ResumoDetalhe
          itens={[
            { rotulo: 'Status', valor: original.status_display },
            { rotulo: 'Produto', valor: original.produto_descricao },
            {
              rotulo: 'Sobra',
              valor: original.sobra?.sobra_mm
                ? `${decimalCampo(original.sobra.sobra_mm)} mm`
                : original.sobra?.sobra_mm2
                  ? `${decimalCampo(original.sobra.sobra_mm2)} mm²`
                  : '—',
            },
            {
              rotulo: 'Aproveitamento',
              valor: original.sobra?.aproveitamento_percentual
                ? `${decimalCampo(original.sobra.aproveitamento_percentual)}%`
                : '—',
            },
          ]}
        />
      ) : null}
      <form onSubmit={salvar} className="space-y-4">
        <FormSection title="Material original" columns={2}>
          <CampoSelect rotulo="Empresa" valor={empresa} aoMudar={setEmpresa} opcoes={opcoes.empresas || []} obrigatorio />
          <CampoSelect rotulo="Produto" valor={produto} aoMudar={setProduto} opcoes={opcoes.produtos || []} obrigatorio />
          <FormField label="Tipo de material" required>
            <SelectInput value={tipoMaterial} onChange={(e) => setTipoMaterial(e.target.value)}>
              <option value="BARRA">Barra / tubo (comprimento)</option>
              <option value="CHAPA">Chapa (largura x comprimento)</option>
            </SelectInput>
          </FormField>
          <CampoSelect rotulo="Pedido de venda (opcional)" valor={pedidoVenda} aoMudar={setPedidoVenda} opcoes={opcoes.pedidosVenda || []} vazioLabel="Sem pedido vinculado" />
          <CampoDecimal rotulo="Comprimento original (mm)" valor={comprimentoOriginal} aoMudar={setComprimentoOriginal} obrigatorio placeholder="6000" />
          <CampoDecimal rotulo="Largura original (mm)" valor={larguraOriginal} aoMudar={setLarguraOriginal} ajuda="Só chapa; barra deixa 0." />
          <CampoDecimal rotulo="Espessura (mm)" valor={espessura} aoMudar={setEspessura} />
          <CampoDecimal rotulo="Quantidade original" valor={quantidadeOriginal} aoMudar={setQuantidadeOriginal} ajuda="Quantas barras/chapas serão cortadas." />
          <CampoDecimal rotulo="Perda por corte — kerf (mm)" valor={perdaCorte} aoMudar={setPerdaCorte} ajuda="Só barra." />
          <CampoData rotulo="Data prevista" valor={dataPrevista} aoMudar={setDataPrevista} />
          <CampoSimNao rotulo="Baixar estoque ao concluir" valor={baixarEstoque} aoMudar={setBaixarEstoque} ajuda="Registra a saída da peça original nas movimentações do estoque." />
          <CampoObservacoes valor={observacoes} aoMudar={setObservacoes} />
        </FormSection>

        <FormSection
          title="Peças a cortar"
          description={
            previa
              ? `Sobra prévia: ${previa.sobra.toLocaleString('pt-BR')} ${previa.unidade} · aproveitamento ${previa.aproveitamento.toLocaleString('pt-BR', { maximumFractionDigits: 2 })}%${previa.sobra < 0 ? ' — plano inviável' : ''}`
              : 'Informe a medida original para ver a sobra.'
          }
          columns={1}
        >
          <div className="space-y-3">
            {itens.map((item, indice) => (
              <div key={item.id || `novo-${indice}`} className="grid gap-3 rounded-xl border border-border p-3 md:grid-cols-5">
                <CampoDecimal rotulo="Comprimento (mm)" valor={item.comprimento_mm} aoMudar={(v) => atualizarItem(indice, { comprimento_mm: v })} obrigatorio />
                <CampoDecimal rotulo="Largura (mm)" valor={item.largura_mm} aoMudar={(v) => atualizarItem(indice, { largura_mm: v })} ajuda="Só chapa." />
                <CampoTexto rotulo="Quantidade" valor={item.quantidade} aoMudar={(v) => atualizarItem(indice, { quantidade: v })} obrigatorio />
                <CampoTexto rotulo="Descrição" valor={item.descricao} aoMudar={(v) => atualizarItem(indice, { descricao: v })} maxLength={160} />
                <div className="flex items-end">
                  <NexusButton type="button" variant="outline" aria-label={`Remover peça ${indice + 1}`} onClick={() => setItens((atuais) => atuais.filter((_, i) => i !== indice))}>
                    <Trash2 className="h-4 w-4" />
                  </NexusButton>
                </div>
              </div>
            ))}
            <NexusButton type="button" variant="outline" onClick={() => setItens((atuais) => [...atuais, itemVazio()])}>
              <Plus className="h-4 w-4" /> Adicionar peça
            </NexusButton>
          </div>
        </FormSection>

        <div className="flex flex-wrap gap-2.5">
          {id && original?.status === 'ABERTA' ? (
            <NexusButton type="button" variant="outline" onClick={() => void agir('iniciar')}>
              Iniciar corte
            </NexusButton>
          ) : null}
          {id && original?.status === 'EM_CORTE' ? (
            <NexusButton type="button" variant="outline" onClick={() => void agir('concluir')}>
              Concluir corte
            </NexusButton>
          ) : null}
          {id && !encerrada ? (
            <NexusButton type="button" variant="outline" onClick={() => void agir('cancelar')}>
              Cancelar ordem
            </NexusButton>
          ) : null}
        </div>
        <RodapeFormulario
          listaHref={listaHref}
          salvando={salvando}
          aoExcluir={id && !encerrada ? () => void aoExcluir(id) : undefined}
          excluindo={excluindo}
        />
      </form>
    </div>
  );
}
