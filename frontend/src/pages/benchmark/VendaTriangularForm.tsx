import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { Plus, Trash2 } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { FormSection, NexusButton } from '@/components/nexus';
import { LoadingState } from '@/components/pattern/PageStates';
import {
  benchmarkLookups,
  benchmarkService,
  type VendaTriangular,
} from '@/services/api/benchmark';
import { BannerErro, BannerSucesso, mensagemErro, moeda } from './benchmarkShared';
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

type ItemTriangularForm = {
  id?: number;
  produto: string;
  quantidade: string;
  valor_unitario_venda: string;
  valor_unitario_custo: string;
};

const itemTriangularVazio = (): ItemTriangularForm => ({
  produto: '',
  quantidade: '1',
  valor_unitario_venda: '',
  valor_unitario_custo: '',
});

export function VendaTriangularFormPage() {
  const id = useIdRota();
  const navigate = useNavigate();
  const listaHref = '/comercial/vendas-triangulares';
  const opcoes = useLookups({
    empresas: benchmarkLookups.empresas,
    fornecedores: benchmarkLookups.fornecedores,
    clientes: benchmarkLookups.clientes,
    produtos: benchmarkLookups.produtos,
    pedidosVenda: benchmarkLookups.pedidosVenda,
    pedidosCompra: benchmarkLookups.pedidosCompra,
  });
  const [carregando, setCarregando] = useState(Boolean(id));
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [sucesso, setSucesso] = useState<string | null>(null);
  const [original, setOriginal] = useState<VendaTriangular | null>(null);
  const [empresa, setEmpresa] = useState('');
  const [fornecedor, setFornecedor] = useState('');
  const [cliente, setCliente] = useState('');
  const [pedidoVenda, setPedidoVenda] = useState('');
  const [pedidoCompra, setPedidoCompra] = useState('');
  const [data, setData] = useState(hojeIso());
  const [nfVendaNumero, setNfVendaNumero] = useState('');
  const [nfVendaChave, setNfVendaChave] = useState('');
  const [nfVendaData, setNfVendaData] = useState('');
  const [nfRemessaNumero, setNfRemessaNumero] = useState('');
  const [nfRemessaChave, setNfRemessaChave] = useState('');
  const [nfRemessaData, setNfRemessaData] = useState('');
  const [valorVenda, setValorVenda] = useState('');
  const [valorCusto, setValorCusto] = useState('');
  const [observacoes, setObservacoes] = useState('');
  const [itens, setItens] = useState<ItemTriangularForm[]>([]);
  const { excluindo, erroExcluir, aoExcluir } = useExcluir(
    benchmarkService.excluirVendaTriangular,
    listaHref,
    'Excluir esta venda triangular e seus itens?',
  );

  useEffect(() => {
    if (!id) return;
    let ativo = true;
    benchmarkService
      .vendaTriangular(id)
      .then((venda) => {
        if (!ativo) return;
        setOriginal(venda);
        setEmpresa(String(venda.empresa));
        setFornecedor(String(venda.fornecedor));
        setCliente(String(venda.cliente));
        setPedidoVenda(venda.pedido_venda ? String(venda.pedido_venda) : '');
        setPedidoCompra(venda.pedido_compra ? String(venda.pedido_compra) : '');
        setData(venda.data);
        setNfVendaNumero(venda.nf_venda_numero || '');
        setNfVendaChave(venda.nf_venda_chave || '');
        setNfVendaData(venda.nf_venda_data || '');
        setNfRemessaNumero(venda.nf_remessa_numero || '');
        setNfRemessaChave(venda.nf_remessa_chave || '');
        setNfRemessaData(venda.nf_remessa_data || '');
        setValorVenda(decimalCampo(venda.valor_venda));
        setValorCusto(decimalCampo(venda.valor_custo));
        setObservacoes(venda.observacoes || '');
        setItens(
          (venda.itens || []).map((item) => ({
            id: item.id,
            produto: String(item.produto),
            quantidade: decimalCampo(item.quantidade),
            valor_unitario_venda: decimalCampo(item.valor_unitario_venda),
            valor_unitario_custo: decimalCampo(item.valor_unitario_custo),
          })),
        );
      })
      .catch((err) => ativo && setErro(mensagemErro(err, 'Venda triangular não encontrada.')))
      .finally(() => ativo && setCarregando(false));
    return () => {
      ativo = false;
    };
  }, [id]);

  const atualizarItem = (indice: number, patch: Partial<ItemTriangularForm>) =>
    setItens((atuais) =>
      atuais.map((item, i) => (i === indice ? { ...item, ...patch } : item)),
    );

  const totalItens = (campo: 'valor_unitario_venda' | 'valor_unitario_custo') =>
    itens.reduce(
      (soma, item) =>
        soma + (numeroCampo(item.quantidade) || 0) * (numeroCampo(item[campo]) || 0),
      0,
    );

  const salvar = async (evento: FormEvent) => {
    evento.preventDefault();
    setErro(null);
    setSucesso(null);
    if (!empresa) return setErro('Selecione a empresa.');
    if (!fornecedor) return setErro('Selecione o fornecedor que entrega direto.');
    if (!cliente) return setErro('Selecione o cliente final.');
    if (!data) return setErro('Informe a data.');
    for (const [rotulo, chave] of [
      ['NF de venda', nfVendaChave],
      ['NF de remessa', nfRemessaChave],
    ] as const) {
      const limpa = chave.replace(/\D/g, '');
      if (chave.trim() && limpa.length !== 44)
        return setErro(`Chave da ${rotulo} deve ter 44 dígitos.`);
    }
    for (const [indice, item] of itens.entries()) {
      if (!item.produto) return setErro(`Item ${indice + 1}: selecione o produto.`);
      if (!(numeroCampo(item.quantidade) > 0))
        return setErro(`Item ${indice + 1}: quantidade maior que zero.`);
      if (Number.isNaN(numeroCampo(item.valor_unitario_venda)) || numeroCampo(item.valor_unitario_venda) < 0)
        return setErro(`Item ${indice + 1}: valor de venda inválido.`);
      if (Number.isNaN(numeroCampo(item.valor_unitario_custo)) || numeroCampo(item.valor_unitario_custo) < 0)
        return setErro(`Item ${indice + 1}: valor de custo inválido.`);
    }
    const vendaTotal = itens.length ? totalItens('valor_unitario_venda') : numeroCampo(valorVenda);
    const custoTotal = itens.length ? totalItens('valor_unitario_custo') : numeroCampo(valorCusto);
    if (Number.isNaN(vendaTotal) || vendaTotal < 0) return setErro('Valor de venda inválido.');
    if (Number.isNaN(custoTotal) || custoTotal < 0) return setErro('Valor de custo inválido.');
    setSalvando(true);
    try {
      const venda = await benchmarkService.salvarVendaTriangular(
        {
          empresa: Number(empresa),
          fornecedor: Number(fornecedor),
          cliente: Number(cliente),
          pedido_venda: pedidoVenda ? Number(pedidoVenda) : null,
          pedido_compra: pedidoCompra ? Number(pedidoCompra) : null,
          data,
          nf_venda_numero: nfVendaNumero.trim(),
          nf_venda_chave: nfVendaChave.replace(/\D/g, ''),
          nf_venda_data: nfVendaData || null,
          nf_remessa_numero: nfRemessaNumero.trim(),
          nf_remessa_chave: nfRemessaChave.replace(/\D/g, ''),
          nf_remessa_data: nfRemessaData || null,
          valor_venda: vendaTotal.toFixed(2),
          valor_custo: custoTotal.toFixed(2),
          observacoes,
        },
        id,
      );
      const idsMantidos = new Set(itens.filter((i) => i.id).map((i) => i.id));
      for (const item of itens) {
        await benchmarkService.salvarItemVendaTriangular(
          {
            venda_triangular: venda.id,
            produto: Number(item.produto),
            quantidade: numeroCampo(item.quantidade).toFixed(3),
            valor_unitario_venda: numeroCampo(item.valor_unitario_venda).toFixed(2),
            valor_unitario_custo: numeroCampo(item.valor_unitario_custo).toFixed(2),
          },
          item.id,
        );
      }
      for (const antigo of original?.itens || []) {
        if (!idsMantidos.has(antigo.id)) {
          await benchmarkService.excluirItemVendaTriangular(antigo.id);
        }
      }
      setSucesso('Venda triangular salva.');
      navigate(`${listaHref}/${venda.id}`, { replace: true });
    } catch (err) {
      setErro(mensagemErro(err, 'Não foi possível salvar a venda triangular.'));
    } finally {
      setSalvando(false);
    }
  };

  const cancelar = async () => {
    if (!id || !window.confirm('Cancelar esta venda triangular?')) return;
    setErro(null);
    try {
      const venda = await benchmarkService.cancelarVendaTriangular(id);
      setOriginal(venda);
      setSucesso('Venda triangular cancelada.');
    } catch (err) {
      setErro(mensagemErro(err, 'Não foi possível cancelar.'));
    }
  };

  if (carregando) return <LoadingState variant="table" message="Carregando venda triangular…" />;

  return (
    <div>
      <PageHeader
        title={id ? `Venda triangular ${original?.numero || ''}` : 'Nova venda triangular'}
        description="Venda à ordem: fornecedor entrega direto ao cliente. As NF são só referenciadas aqui — nada é emitido por esta tela."
        onBack={() => navigate(listaHref)}
      />
      <BannerErro mensagem={erro || erroExcluir} />
      <BannerSucesso mensagem={sucesso} />
      {original ? (
        <ResumoDetalhe
          itens={[
            { rotulo: 'Status', valor: original.status_display },
            { rotulo: 'Fornecedor → Cliente', valor: `${original.fornecedor_nome} → ${original.cliente_nome}` },
            { rotulo: 'Venda', valor: moeda(original.valor_venda) },
            { rotulo: 'Margem', valor: moeda(original.margem) },
          ]}
        />
      ) : null}
      <form onSubmit={salvar} className="space-y-4">
        <FormSection title="Fluxo da operação" columns={2}>
          <CampoSelect rotulo="Empresa" valor={empresa} aoMudar={setEmpresa} opcoes={opcoes.empresas || []} obrigatorio />
          <CampoData rotulo="Data" valor={data} aoMudar={setData} obrigatorio />
          <CampoSelect rotulo="Fornecedor (entrega direto)" valor={fornecedor} aoMudar={setFornecedor} opcoes={opcoes.fornecedores || []} obrigatorio />
          <CampoSelect rotulo="Cliente final" valor={cliente} aoMudar={setCliente} opcoes={opcoes.clientes || []} obrigatorio />
          <CampoSelect rotulo="Pedido de venda (opcional)" valor={pedidoVenda} aoMudar={setPedidoVenda} opcoes={opcoes.pedidosVenda || []} vazioLabel="Sem pedido vinculado" />
          <CampoSelect rotulo="Pedido de compra (opcional)" valor={pedidoCompra} aoMudar={setPedidoCompra} opcoes={opcoes.pedidosCompra || []} vazioLabel="Sem pedido vinculado" />
          <CampoDecimal rotulo="Valor de venda (R$)" valor={itens.length ? decimalCampo(totalItens('valor_unitario_venda').toFixed(2)) : valorVenda} aoMudar={setValorVenda} ajuda={itens.length ? 'Somado dos itens abaixo.' : undefined} />
          <CampoDecimal rotulo="Valor de custo (R$)" valor={itens.length ? decimalCampo(totalItens('valor_unitario_custo').toFixed(2)) : valorCusto} aoMudar={setValorCusto} ajuda={itens.length ? 'Somado dos itens abaixo.' : undefined} />
          <CampoObservacoes valor={observacoes} aoMudar={setObservacoes} />
        </FormSection>

        <FormSection title="Notas referenciadas" description="NF de venda à ordem (empresa → cliente) e NF de remessa por conta e ordem (fornecedor → cliente)." columns={3}>
          <CampoTexto rotulo="NF venda — número" valor={nfVendaNumero} aoMudar={setNfVendaNumero} maxLength={20} />
          <CampoTexto rotulo="NF venda — chave (44 dígitos)" valor={nfVendaChave} aoMudar={setNfVendaChave} maxLength={54} />
          <CampoData rotulo="NF venda — data" valor={nfVendaData} aoMudar={setNfVendaData} />
          <CampoTexto rotulo="NF remessa — número" valor={nfRemessaNumero} aoMudar={setNfRemessaNumero} maxLength={20} />
          <CampoTexto rotulo="NF remessa — chave (44 dígitos)" valor={nfRemessaChave} aoMudar={setNfRemessaChave} maxLength={54} />
          <CampoData rotulo="NF remessa — data" valor={nfRemessaData} aoMudar={setNfRemessaData} />
        </FormSection>

        <FormSection title="Itens" description="Opcional; com itens, venda e custo são somados deles." columns={1}>
          <div className="space-y-3">
            {itens.map((item, indice) => (
              <div key={item.id || `novo-${indice}`} className="grid gap-3 rounded-xl border border-border p-3 md:grid-cols-5">
                <div className="md:col-span-2">
                  <CampoSelect rotulo="Produto" valor={item.produto} aoMudar={(v) => atualizarItem(indice, { produto: v })} opcoes={opcoes.produtos || []} obrigatorio />
                </div>
                <CampoDecimal rotulo="Quantidade" valor={item.quantidade} aoMudar={(v) => atualizarItem(indice, { quantidade: v })} obrigatorio />
                <CampoDecimal rotulo="Venda unit. (R$)" valor={item.valor_unitario_venda} aoMudar={(v) => atualizarItem(indice, { valor_unitario_venda: v })} obrigatorio />
                <div className="flex items-end gap-2">
                  <div className="min-w-0 flex-1">
                    <CampoDecimal rotulo="Custo unit. (R$)" valor={item.valor_unitario_custo} aoMudar={(v) => atualizarItem(indice, { valor_unitario_custo: v })} obrigatorio />
                  </div>
                  <NexusButton type="button" variant="outline" aria-label={`Remover item ${indice + 1}`} onClick={() => setItens((atuais) => atuais.filter((_, i) => i !== indice))}>
                    <Trash2 className="h-4 w-4" />
                  </NexusButton>
                </div>
              </div>
            ))}
            <NexusButton type="button" variant="outline" onClick={() => setItens((atuais) => [...atuais, itemTriangularVazio()])}>
              <Plus className="h-4 w-4" /> Adicionar item
            </NexusButton>
          </div>
        </FormSection>

        <div className="flex flex-wrap gap-2.5">
          {id && original?.status !== 'CANCELADA' && original?.status !== 'CONCLUIDA' ? (
            <NexusButton type="button" variant="outline" onClick={() => void cancelar()}>
              Cancelar venda triangular
            </NexusButton>
          ) : null}
        </div>
        <RodapeFormulario listaHref={listaHref} salvando={salvando} aoExcluir={id ? () => void aoExcluir(id) : undefined} excluindo={excluindo} />
      </form>
    </div>
  );
}
