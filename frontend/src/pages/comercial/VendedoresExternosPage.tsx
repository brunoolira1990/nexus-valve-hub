import { useCallback, useEffect, useState } from 'react';
import { clientesService } from '@/services/api/clientes';
import { vendedoresService } from '@/services/api/vendedores';
import type {
  CarteiraCliente,
  Cliente,
  RelatorioComissoes,
  Vendedor,
} from '@/types';

/**
 * Vendedores externos (Onda 2, Módulo 4) — página dedicada com
 * breadcrumb (via shell), sem modal: cadastro inline, carteira de
 * clientes e relatório de comissões sobre o faturado com NF-e.
 *
 * Vendedor externo com usuário vinculado enxerga só as próprias
 * propostas/pedidos, a própria carteira e as próprias comissões;
 * a escrita do cadastro/carteira é da equipe interna (backend barra).
 */
const moeda = (valor: string) =>
  Number(valor || 0).toLocaleString('pt-BR', {
    style: 'currency',
    currency: 'BRL',
  });

export const VendedoresExternosPage = () => {
  const [vendedores, setVendedores] = useState<Vendedor[]>([]);
  const [selecionadoId, setSelecionadoId] = useState<number | null>(null);
  const [carteira, setCarteira] = useState<CarteiraCliente[]>([]);
  const [comissoes, setComissoes] = useState<RelatorioComissoes | null>(null);
  const [erro, setErro] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [formularioAberto, setFormularioAberto] = useState(false);

  const [editandoId, setEditandoId] = useState<number | null>(null);
  const [nome, setNome] = useState('');
  const [tipo, setTipo] = useState<'INTERNO' | 'EXTERNO'>('EXTERNO');
  const [comissao, setComissao] = useState('0');
  const [email, setEmail] = useState('');
  const [telefone, setTelefone] = useState('');

  const [buscaCliente, setBuscaCliente] = useState('');
  const [clientesBusca, setClientesBusca] = useState<Cliente[]>([]);
  const [inicio, setInicio] = useState('');
  const [fim, setFim] = useState('');

  const carregar = useCallback(async () => {
    try {
      const lista = await vendedoresService.list();
      setVendedores(lista);
      setErro('');
    } catch {
      setErro('Não foi possível carregar os vendedores. Tente recarregar a página.');
    }
  }, []);

  const carregarComissoes = useCallback(async () => {
    try {
      const relatorio = await vendedoresService.getComissoes({
        inicio: inicio || undefined,
        fim: fim || undefined,
      });
      setComissoes(relatorio);
    } catch {
      setErro('Não foi possível carregar as comissões do período.');
    }
  }, [inicio, fim]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  useEffect(() => {
    void carregarComissoes();
  }, [carregarComissoes]);

  useEffect(() => {
    if (!selecionadoId) {
      setCarteira([]);
      return;
    }
    vendedoresService
      .getCarteira(selecionadoId)
      .then(setCarteira)
      .catch(() => setErro('Não foi possível carregar a carteira.'));
  }, [selecionadoId]);

  const limparFormulario = () => {
    setFormularioAberto(false);
    setEditandoId(null);
    setNome('');
    setTipo('EXTERNO');
    setComissao('0');
    setEmail('');
    setTelefone('');
  };

  const editar = (vendedor: Vendedor) => {
    setFormularioAberto(true);
    window.setTimeout(() => document.getElementById('formulario-vendedor')?.scrollIntoView({ behavior: 'smooth' }), 50);
    setEditandoId(vendedor.id);
    setNome(vendedor.nome);
    setTipo(vendedor.tipo ?? 'INTERNO');
    setComissao(vendedor.comissao_percentual ?? '0');
    setEmail(vendedor.email ?? '');
    setTelefone(vendedor.telefone ?? '');
    setErro('');
  };

  const salvar = async () => {
    if (!nome.trim()) {
      setErro('Informe o nome do vendedor.');
      return;
    }
    setSalvando(true);
    try {
      const payload = {
        nome: nome.trim(),
        tipo,
        comissao_percentual: comissao.replace(',', '.'),
        email,
        telefone,
        ativo: true,
      };
      if (editandoId) {
        await vendedoresService.update(editandoId, payload);
      } else {
        await vendedoresService.create(payload as never);
      }
      limparFormulario();
      await carregar();
    } catch {
      setErro('Não foi possível salvar o vendedor.');
    } finally {
      setSalvando(false);
    }
  };

  const buscarClientes = async () => {
    if (!buscaCliente.trim()) return;
    try {
      setClientesBusca(await clientesService.search(buscaCliente.trim()));
    } catch {
      setErro('Não foi possível buscar clientes.');
    }
  };

  const vincularCliente = async (clienteId: number) => {
    if (!selecionadoId) return;
    try {
      await vendedoresService.addCarteira(selecionadoId, clienteId);
      setCarteira(await vendedoresService.getCarteira(selecionadoId));
      setClientesBusca([]);
      setBuscaCliente('');
      await carregar();
    } catch {
      setErro('Não foi possível vincular o cliente à carteira.');
    }
  };

  const removerDaCarteira = async (carteiraId: number) => {
    if (!selecionadoId) return;
    try {
      await vendedoresService.removeCarteira(selecionadoId, carteiraId);
      setCarteira(await vendedoresService.getCarteira(selecionadoId));
      await carregar();
    } catch {
      setErro('Não foi possível remover o cliente da carteira.');
    }
  };

  const selecionado = vendedores.find((v) => v.id === selecionadoId) ?? null;
  const inputClass =
    'mt-1 w-full rounded-[10px] border border-border bg-card px-3 py-2 text-[14px]';
  const labelClass = 'block text-[13px] font-semibold text-nexus-ink';

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Vendedores externos</h1>
      <p className="mt-1.5 max-w-[760px] text-[15.5px] text-muted-foreground">
        Vendedor externo com usuário vinculado enxerga só as próprias
        propostas e pedidos, a própria carteira e as próprias comissões.
        A comissão é o percentual do vendedor sobre o valor faturado com
        NF-e gerada, sem o frete.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}

      <div className="mt-6">
        <button
          type="button"
          aria-expanded={formularioAberto}
          onClick={() => setFormularioAberto((aberto) => !aberto)}
          className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white"
        >
          {formularioAberto ? 'Fechar formulário' : 'Novo vendedor'}
        </button>
      </div>

      <section className="nexus-card mt-6 p-5" aria-label="Vendedores">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">
          Vendedores
        </h2>
        {vendedores.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            Nenhum vendedor cadastrado.
          </p>
        ) : (
          <ul className="mt-3 divide-y divide-border">
            {vendedores.map((vendedor) => (
              <li key={vendedor.id} className="flex flex-wrap items-center gap-3 py-3">
                <div className="min-w-[220px] flex-1">
                  <p className="text-[14px] font-semibold text-nexus-ink">
                    {vendedor.nome}
                    <span className="ml-2 rounded-full border border-border px-2 py-0.5 text-[12px] font-semibold">
                      {vendedor.tipo_display ?? vendedor.tipo ?? 'Interno'}
                    </span>
                  </p>
                  <p className="text-[13px] text-muted-foreground">
                    Comissão {vendedor.comissao_percentual ?? '0'}% ·{' '}
                    {vendedor.clientes_carteira ?? 0} cliente(s) na carteira
                    {vendedor.usuario_id ? ' · usuário vinculado' : ' · sem usuário vinculado'}
                  </p>
                </div>
                <button type="button" onClick={() => setSelecionadoId(vendedor.id)}
                  className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold">
                  Carteira
                </button>
                <button type="button" onClick={() => editar(vendedor)}
                  className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold">
                  Editar
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      {formularioAberto ? (
        <section id="formulario-vendedor" className="nexus-card mt-6 p-5" aria-label="Formulário de vendedor">
          <h2 className="font-display text-base font-semibold text-nexus-petrol">
            {editandoId ? 'Editar vendedor' : 'Novo vendedor'}
          </h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            <label className={labelClass}>
              Nome
              <input aria-label="Nome" className={inputClass} value={nome}
                onChange={(e) => setNome(e.target.value)} />
            </label>
            <label className={labelClass}>
              Tipo
              <select aria-label="Tipo" className={inputClass} value={tipo}
                onChange={(e) => setTipo(e.target.value as 'INTERNO' | 'EXTERNO')}>
                <option value="EXTERNO">Externo</option>
                <option value="INTERNO">Interno</option>
              </select>
            </label>
            <label className={labelClass}>
              Comissão (%)
              <input aria-label="Comissão (%)" className={inputClass} value={comissao}
                inputMode="decimal" onChange={(e) => setComissao(e.target.value)} />
            </label>
            <label className={labelClass}>
              E-mail
              <input aria-label="E-mail" className={inputClass} value={email}
                onChange={(e) => setEmail(e.target.value)} />
            </label>
            <label className={labelClass}>
              Telefone
              <input aria-label="Telefone" className={inputClass} value={telefone}
                onChange={(e) => setTelefone(e.target.value)} />
            </label>
          </div>
          <div className="mt-4 flex gap-3">
            <button type="button" onClick={() => void salvar()} disabled={salvando}
              className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60">
              {salvando ? 'Salvando…' : 'Salvar vendedor'}
            </button>
            {editandoId ? (
              <button type="button" onClick={limparFormulario}
                className="rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold">
                Cancelar edição
              </button>
            ) : null}
          </div>
        </section>
      ) : null}

      {selecionado ? (
        <section className="nexus-card mt-6 p-5" aria-label="Carteira de clientes">
          <h2 className="font-display text-base font-semibold text-nexus-petrol">
            Carteira de {selecionado.nome}
          </h2>
          <div className="mt-4 flex flex-wrap gap-3">
            <input aria-label="Buscar cliente" className={`${inputClass} max-w-[360px]`}
              placeholder="Buscar cliente para vincular…"
              value={buscaCliente} onChange={(e) => setBuscaCliente(e.target.value)} />
            <button type="button" onClick={() => void buscarClientes()}
              className="rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold">
              Buscar
            </button>
          </div>
          {clientesBusca.length > 0 ? (
            <ul className="mt-3 divide-y divide-border">
              {clientesBusca.map((cliente) => (
                <li key={cliente.id} className="flex items-center gap-3 py-2">
                  <span className="flex-1 text-[14px]">
                    {cliente.razao_social} — {cliente.cidade}/{cliente.uf}
                  </span>
                  <button type="button" onClick={() => void vincularCliente(cliente.id)}
                    className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold">
                    Vincular
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
          {carteira.length === 0 ? (
            <p className="mt-3 text-[14px] text-muted-foreground">
              Nenhum cliente na carteira.
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-border">
              {carteira.map((item) => (
                <li key={item.id} className="flex items-center gap-3 py-2">
                  <span className="flex-1 text-[14px]">
                    {item.cliente_nome} — {item.cliente_cidade}/{item.cliente_uf}
                    {item.ativo ? '' : ' (inativo)'}
                  </span>
                  {item.ativo ? (
                    <button type="button" onClick={() => void removerDaCarteira(item.id)}
                      className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold">
                      Remover
                    </button>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Comissões">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">
          Comissões sobre faturado
        </h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-3">
          <label className={labelClass}>
            Início
            <input aria-label="Início" type="date" className={inputClass} value={inicio}
              onChange={(e) => setInicio(e.target.value)} />
          </label>
          <label className={labelClass}>
            Fim
            <input aria-label="Fim" type="date" className={inputClass} value={fim}
              onChange={(e) => setFim(e.target.value)} />
          </label>
        </div>
        {!comissoes || comissoes.vendedores.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            Sem faturamento com NF-e no período.
          </p>
        ) : (
          <>
            <ul className="mt-3 divide-y divide-border">
              {comissoes.vendedores.map((linha) => (
                <li key={linha.vendedor_id} className="py-3">
                  <p className="text-[14px] font-semibold text-nexus-ink">
                    {linha.vendedor_nome} — {linha.comissao_percentual}%
                  </p>
                  <p className="text-[13px] text-muted-foreground">
                    {linha.pedidos_faturados} faturamento(s) · base{' '}
                    {moeda(linha.base_faturada)} · comissão{' '}
                    {moeda(linha.comissao_total)}
                  </p>
                </li>
              ))}
            </ul>
            <p className="mt-3 text-[14px] font-semibold text-nexus-ink">
              Total de comissões: {moeda(comissoes.total_comissao)} sobre{' '}
              {moeda(comissoes.total_base_faturada)}
            </p>
          </>
        )}
      </section>
    </div>
  );
};

export default VendedoresExternosPage;
