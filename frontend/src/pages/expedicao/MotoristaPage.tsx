import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  ClipboardCheck,
  MapPin,
  Navigation,
  PackageCheck,
  PenLine,
  Phone,
  Plus,
  Truck,
  UserPlus,
} from 'lucide-react';
import { motoristaService } from '@/services/api/motorista';
import { apiErrorMessage } from '@/services/api/config';
import type {
  DocumentosDisponiveis,
  OpcaoMotorista,
  ParadaRota,
  RotaMotorista,
} from '@/types/expedicao';

/**
 * App do motorista (Onda 2) — celular primeiro, tipo Link Monitoramento:
 * rota do dia em ordem (coleta com pedido de compra, entrega com NF-e na
 * transportadora ou no cliente), navegar, saiu/chegou, ocorrência e
 * concluir com assinatura na tela. Motorista vê só a rota dele.
 */

const CONCLUIDA = ['ENTREGUE_CLIENTE', 'ENTREGUE_TRANSPORTADORA', 'RETIRADO_FORNECEDOR'];

function fmtQtd(v: string | number): string {
  const n = Number(v);
  return Number.isFinite(n) ? n.toLocaleString('pt-BR', { maximumFractionDigits: 3 }) : String(v);
}

function rotuloDestino(p: ParadaRota): string {
  if (p.eh_coleta) return 'Coleta no fornecedor';
  return p.destino_tipo === 'TRANSPORTADORA'
    ? 'Entrega na transportadora'
    : 'Entrega no cliente';
}

function documento(p: ParadaRota): string {
  const partes = [
    p.pedido_compra_numero ? `Pedido de compra ${p.pedido_compra_numero}` : '',
    p.nfe_saida_numero ? `NF-e ${p.nfe_saida_numero}` : '',
    p.pedido_venda_numero ? `Pedido ${p.pedido_venda_numero}` : '',
    p.volumes ? `${p.volumes} volume(s)` : '',
    p.peso_bruto ? `${p.peso_bruto} kg` : '',
  ].filter(Boolean);
  return partes.join(' · ');
}

export const MotoristaPage = () => {
  const hoje = new Date().toISOString().slice(0, 10);
  const [data, setData] = useState(hoje);
  const [rota, setRota] = useState<RotaMotorista | null>(null);
  const [opcoes, setOpcoes] = useState<OpcaoMotorista[]>([]);
  const [motoristaFiltro, setMotoristaFiltro] = useState('');
  const [erro, setErro] = useState('');
  const [ocupadoId, setOcupadoId] = useState<number | null>(null);
  const [ocorrenciaId, setOcorrenciaId] = useState<number | null>(null);
  const [ocorrenciaTexto, setOcorrenciaTexto] = useState('');
  const [adicionarAberto, setAdicionarAberto] = useState(false);
  const [buscaDoc, setBuscaDoc] = useState('');
  const [documentos, setDocumentos] = useState<DocumentosDisponiveis | null>(null);
  const [carregandoDoc, setCarregandoDoc] = useState(false);
  const [adicionando, setAdicionando] = useState(false);
  const [conferirId, setConferirId] = useState<number | null>(null);
  const [qtdMot, setQtdMot] = useState<Record<number, string>>({});
  const [motivoMot, setMotivoMot] = useState<Record<number, string>>({});

  const carregarDocumentos = useCallback(async (busca: string) => {
    setCarregandoDoc(true);
    try {
      setDocumentos(await motoristaService.documentos(busca));
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setCarregandoDoc(false);
    }
  }, []);

  const abrirAdicionar = () => {
    const abrir = !adicionarAberto;
    setAdicionarAberto(abrir);
    if (abrir) void carregarDocumentos(buscaDoc);
  };

  const adicionar = async (
    documento_tipo: 'nfe' | 'pedido_compra',
    documento_id: number,
    destino_tipo?: 'CLIENTE' | 'TRANSPORTADORA',
  ) => {
    setAdicionando(true);
    try {
      await motoristaService.adicionarParada({
        documento_tipo,
        documento_id,
        destino_tipo,
        data,
      });
      toast.success('Parada adicionada à sua rota.');
      setAdicionarAberto(false);
      await carregar();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setAdicionando(false);
    }
  };

  const abrirConferir = (parada: ParadaRota) => {
    if (conferirId === parada.id) {
      setConferirId(null);
      return;
    }
    const qtds: Record<number, string> = {};
    parada.itens.forEach((item) => {
      const referencia = parada.eh_coleta
        ? item.quantidade_prevista
        : Number(item.quantidade_separada) > 0
          ? item.quantidade_separada
          : item.quantidade_prevista;
      qtds[item.id] = fmtQtd(
        item.motorista_conferido ? item.quantidade_motorista : referencia,
      );
    });
    setQtdMot(qtds);
    setMotivoMot({});
    setConferirId(parada.id);
  };

  const salvarConferencia = async (parada: ParadaRota) => {
    setOcupadoId(parada.id);
    try {
      const resultado = await motoristaService.conferirCarga(
        parada.id,
        parada.itens.map((item) => ({
          id: item.id,
          quantidade_motorista: (qtdMot[item.id] ?? '0').replace(',', '.'),
          divergencia_motivo: (motivoMot[item.id] || '').trim(),
        })),
      );
      toast.success(
        resultado.divergencias
          ? `Conferência registrada com ${resultado.divergencias} divergência(s) apontada(s).`
          : 'Carga conferida, tudo certo.',
      );
      setConferirId(null);
      await carregar();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setOcupadoId(null);
    }
  };

  const carregar = useCallback(async () => {
    try {
      const dados = await motoristaService.rota(
        data,
        motoristaFiltro ? Number(motoristaFiltro) : undefined,
      );
      setRota(dados);
      setErro('');
    } catch (e) {
      setErro(apiErrorMessage(e));
    }
  }, [data, motoristaFiltro]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  useEffect(() => {
    motoristaService.opcoes().then(setOpcoes).catch(() => setOpcoes([]));
  }, []);

  const agir = async (p: ParadaRota, acao: 'sair' | 'chegar' | 'ocorrencia') => {
    setOcupadoId(p.id);
    try {
      await motoristaService.acao(p.id, acao, ocorrenciaTexto.trim());
      setOcorrenciaId(null);
      setOcorrenciaTexto('');
      toast.success(
        acao === 'sair'
          ? 'Saída registrada.'
          : acao === 'chegar'
            ? 'Chegada registrada.'
            : 'Ocorrência registrada.',
      );
      await carregar();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setOcupadoId(null);
    }
  };

  const mover = async (indice: number, delta: number) => {
    if (!rota) return;
    const paradas = [...rota.paradas];
    const alvo = indice + delta;
    if (alvo < 0 || alvo >= paradas.length) return;
    [paradas[indice], paradas[alvo]] = [paradas[alvo], paradas[indice]];
    setRota({ ...rota, paradas });
    try {
      await motoristaService.reordenar(paradas.map((p) => p.id));
    } catch {
      toast.error('Não foi possível reordenar a rota.');
      await carregar();
    }
  };

  const btn =
    'inline-flex min-h-[48px] flex-1 items-center justify-center gap-2 rounded-[12px] px-3 text-[15px] font-semibold disabled:opacity-50';
  const btnPrimario = `${btn} bg-nexus-orange text-white`;
  const btnSecundario = `${btn} border border-border bg-card text-nexus-ink`;

  return (
    <div className="mx-auto w-full max-w-[860px]">
      <h1 className="nexus-heading-xl">Rota do motorista</h1>
      <p className="mt-1.5 text-[15.5px] text-muted-foreground">
        Coletas com pedido de compra e entregas com NF-e (transportadora ou
        cliente), na ordem do dia. Conclua com a assinatura de quem recebeu
        direto na tela.
      </p>

      <div className="mt-5 flex flex-wrap items-end gap-3">
        <label className="block text-[13px] font-semibold text-nexus-ink">
          Data da rota
          <input
            type="date"
            value={data}
            onChange={(e) => setData(e.target.value)}
            className="mt-1 block min-h-[44px] rounded-[10px] border border-border bg-card px-3 text-[15px]"
          />
        </label>
        {!rota?.eh_motorista ? (
        <label className="block text-[13px] font-semibold text-nexus-ink">
          Motorista (gestor)
          <select
            value={motoristaFiltro}
            onChange={(e) => setMotoristaFiltro(e.target.value)}
            className="mt-1 block min-h-[44px] rounded-[10px] border border-border bg-card px-3 text-[15px]"
          >
            <option value="">Minha rota / todas</option>
            {opcoes.map((o) => (
              <option key={o.id} value={o.id}>
                {o.nome}
              </option>
            ))}
          </select>
        </label>
        ) : null}
        <button
          type="button"
          onClick={abrirAdicionar}
          className="inline-flex min-h-[48px] items-center gap-2 rounded-[12px] bg-nexus-orange px-4 text-[15px] font-semibold text-white"
        >
          <Plus size={18} /> Adicionar parada
        </button>
        {!rota?.eh_motorista ? (
          <>
            <Link
              to="/colaboradores/novo?perfil=motorista"
              className="inline-flex min-h-[48px] items-center gap-2 rounded-[12px] border border-border bg-card px-4 text-[15px] font-semibold text-nexus-ink"
            >
              <UserPlus size={18} /> Cadastrar motorista
            </Link>
            <Link to="/expedicao" className="pb-2 text-[14px] font-semibold text-nexus-orange">
              Painel de expedição
            </Link>
          </>
        ) : null}
        <Link
          to="/expedicao/canhotos"
          className="pb-2 text-[14px] font-semibold text-nexus-orange"
        >
          Canhotos
        </Link>
      </div>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}

      {adicionarAberto ? (
        <section className="nexus-card mt-5 p-4 sm:p-5" aria-label="Adicionar parada">
          <h2 className="text-[17px] font-bold text-nexus-ink">
            Com o que você está saindo?
          </h2>
          <p className="mt-1 text-[14px] text-muted-foreground">
            Escolha a nota para entregar ou o pedido de compra para coletar.
            Os itens vêm do documento e a parada entra na sua rota.
          </p>
          <div className="mt-3 flex gap-2">
            <input
              aria-label="Buscar nota, cliente, pedido ou fornecedor"
              value={buscaDoc}
              onChange={(e) => setBuscaDoc(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') void carregarDocumentos(buscaDoc);
              }}
              placeholder="Buscar nota ou pedido…"
              className="min-h-[48px] flex-1 rounded-[10px] border border-border bg-card px-3 text-[15px]"
            />
            <button
              type="button"
              onClick={() => void carregarDocumentos(buscaDoc)}
              className="min-h-[48px] rounded-[10px] border border-border bg-card px-4 text-[15px] font-semibold text-nexus-ink"
            >
              Buscar
            </button>
          </div>
          {carregandoDoc ? (
            <p className="mt-3 text-[14px] text-muted-foreground">Carregando documentos…</p>
          ) : documentos ? (
            <div className="mt-4 space-y-5">
              <div>
                <h3 className="text-[13px] font-bold uppercase tracking-wide text-muted-foreground">
                  Notas para entregar
                </h3>
                {documentos.notas.length === 0 ? (
                  <p className="mt-2 text-[14px] text-muted-foreground">
                    Nenhuma nota aguardando entrega.
                  </p>
                ) : (
                  <ul className="mt-2 divide-y divide-border">
                    {documentos.notas.map((nota) => (
                      <li key={nota.id} className="flex flex-wrap items-center gap-2 py-3">
                        <div className="min-w-0 flex-1">
                          <p className="font-semibold text-nexus-ink">
                            NF-e {nota.numero} · {nota.cliente_nome || 'Cliente'}
                          </p>
                          {nota.transportadora_nome ? (
                            <p className="text-[13px] text-muted-foreground">
                              Transportadora: {nota.transportadora_nome}
                            </p>
                          ) : null}
                          {nota.ja_na_rota ? (
                            <p className="text-[13px] font-semibold text-amber-700">
                              Já está numa rota{nota.motorista_nome ? ` (${nota.motorista_nome})` : ''}
                            </p>
                          ) : null}
                        </div>
                        <button
                          type="button"
                          disabled={adicionando}
                          onClick={() => void adicionar('nfe', nota.id, 'CLIENTE')}
                          className="min-h-[44px] rounded-[10px] bg-nexus-orange px-3 text-[14px] font-semibold text-white disabled:opacity-50"
                        >
                          Entregar no cliente
                        </button>
                        {nota.transportadora_nome ? (
                          <button
                            type="button"
                            disabled={adicionando}
                            onClick={() => void adicionar('nfe', nota.id, 'TRANSPORTADORA')}
                            className="min-h-[44px] rounded-[10px] border border-border bg-card px-3 text-[14px] font-semibold text-nexus-ink disabled:opacity-50"
                          >
                            Na transportadora
                          </button>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <div>
                <h3 className="text-[13px] font-bold uppercase tracking-wide text-muted-foreground">
                  Pedidos de compra para coletar
                </h3>
                {documentos.pedidos_compra.length === 0 ? (
                  <p className="mt-2 text-[14px] text-muted-foreground">
                    Nenhum pedido aguardando coleta.
                  </p>
                ) : (
                  <ul className="mt-2 divide-y divide-border">
                    {documentos.pedidos_compra.map((pedido) => (
                      <li key={pedido.id} className="flex flex-wrap items-center gap-2 py-3">
                        <div className="min-w-0 flex-1">
                          <p className="font-semibold text-nexus-ink">
                            {pedido.numero} · {pedido.fornecedor_nome}
                          </p>
                          {pedido.ja_na_rota ? (
                            <p className="text-[13px] font-semibold text-amber-700">
                              Já está numa rota{pedido.motorista_nome ? ` (${pedido.motorista_nome})` : ''}
                            </p>
                          ) : null}
                        </div>
                        <button
                          type="button"
                          disabled={adicionando}
                          onClick={() => void adicionar('pedido_compra', pedido.id)}
                          className="min-h-[44px] rounded-[10px] bg-nexus-orange px-3 text-[14px] font-semibold text-white disabled:opacity-50"
                        >
                          Coletar no fornecedor
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          ) : null}
        </section>
      ) : null}

      {rota ? (
        <section
          className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4"
          aria-label="Resumo da rota"
        >
          {[
            ['Paradas', rota.total_paradas],
            ['Pendentes', rota.pendentes],
            ['Coletas', rota.coletas],
            ['Entregas', rota.entregas],
          ].map(([rotulo, valor]) => (
            <div key={String(rotulo)} className="nexus-card p-4">
              <p className="text-[12px] font-bold uppercase tracking-wide text-muted-foreground">
                {rotulo}
              </p>
              <p className="mt-1 text-[26px] font-extrabold tabular-nums text-nexus-ink">
                {valor}
              </p>
            </div>
          ))}
        </section>
      ) : null}

      <div className="mt-5 space-y-4">
        {rota && rota.paradas.length === 0 ? (
          <div className="nexus-card p-6 text-center">
            <Truck className="mx-auto text-muted-foreground" size={32} />
            <p className="mt-2 text-[15px] text-muted-foreground">
              Nenhuma parada nesta data. Toque em "Adicionar parada" e
              escolha a nota ou o pedido de compra com que você está saindo.
            </p>
          </div>
        ) : null}

        {rota?.paradas.map((p, indice) => {
          const concluida = CONCLUIDA.includes(p.status);
          const mapa = p.endereco
            ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${p.destino_nome} ${p.endereco}`)}`
            : '';
          return (
            <article key={p.id} className="nexus-card p-4 sm:p-5">
              <div className="flex items-start gap-3">
                <span
                  className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-[16px] font-extrabold ${
                    concluida
                      ? 'bg-emerald-100 text-emerald-700'
                      : 'bg-orange-100 text-nexus-orange'
                  }`}
                >
                  {concluida ? <CheckCircle2 size={20} /> : indice + 1}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="text-[12px] font-bold uppercase tracking-wide text-nexus-orange">
                    {rotuloDestino(p)} · {p.status_label}
                  </p>
                  <h2 className="truncate text-[18px] font-bold text-nexus-ink">
                    {p.destino_nome || p.codigo}
                  </h2>
                  <p className="text-[14px] text-muted-foreground">{documento(p)}</p>
                  {p.endereco ? (
                    <p className="mt-1 flex items-start gap-1 text-[14px] text-nexus-ink">
                      <MapPin size={16} className="mt-0.5 shrink-0" /> {p.endereco}
                    </p>
                  ) : null}
                  {p.contato || p.telefone ? (
                    <p className="mt-1 text-[14px] text-muted-foreground">
                      {p.contato}
                      {p.telefone ? (
                        <>
                          {' · '}
                          <a href={`tel:${p.telefone.replace(/\D/g, '')}`} className="font-semibold text-nexus-orange">
                            <Phone size={13} className="inline" /> {p.telefone}
                          </a>
                        </>
                      ) : null}
                    </p>
                  ) : null}
                  {p.itens_total ? (
                    <p className="mt-1 text-[13px] text-muted-foreground">
                      Conferente: {p.conferencia_separacao?.conferidos ?? p.itens_conferidos}/{p.itens_total}
                      {p.conferencia_separacao?.por_nome
                        ? ` (${p.conferencia_separacao.por_nome})`
                        : ''}
                      {' · '}Sua conferência: {p.conferencia_motorista?.conferidos ?? 0}/{p.itens_total}
                      {p.divergencias ? ` · ${p.divergencias} divergência(s) registrada(s)` : ''}
                    </p>
                  ) : (
                    <p className="mt-1 text-[13px] font-semibold text-amber-700">
                      Sem itens carregados do documento — confira com o escritório.
                    </p>
                  )}
                  {p.ocorrencia_descricao && p.status === 'OCORRENCIA' ? (
                    <p className="mt-2 rounded-[10px] bg-amber-50 p-2.5 text-[13.5px] text-amber-800">
                      Ocorrência: {p.ocorrencia_descricao}
                    </p>
                  ) : null}
                </div>
                <div className="flex shrink-0 flex-col gap-1">
                  <button
                    type="button"
                    aria-label="Subir parada"
                    onClick={() => void mover(indice, -1)}
                    className="rounded-[8px] border border-border p-1.5"
                  >
                    <ArrowUp size={16} />
                  </button>
                  <button
                    type="button"
                    aria-label="Descer parada"
                    onClick={() => void mover(indice, 1)}
                    className="rounded-[8px] border border-border p-1.5"
                  >
                    <ArrowDown size={16} />
                  </button>
                </div>
              </div>

              {!concluida ? (
                <div className="mt-4 flex flex-wrap gap-2">
                  {mapa ? (
                    <a href={mapa} target="_blank" rel="noreferrer" className={btnSecundario}>
                      <Navigation size={17} /> Navegar
                    </a>
                  ) : null}
                  {p.status !== 'MOTORISTA_ENVIADO' && p.status !== 'CHEGOU_LOCAL' ? (
                    <button
                      type="button"
                      disabled={ocupadoId === p.id}
                      onClick={() => void agir(p, 'sair')}
                      className={btnSecundario}
                    >
                      <Truck size={17} /> Saí
                    </button>
                  ) : null}
                  {p.status !== 'CHEGOU_LOCAL' ? (
                    <button
                      type="button"
                      disabled={ocupadoId === p.id}
                      onClick={() => void agir(p, 'chegar')}
                      className={btnSecundario}
                    >
                      <MapPin size={17} /> Cheguei
                    </button>
                  ) : null}
                  <Link to={`/expedicao/motorista/${p.id}/assinar`} className={btnPrimario}>
                    {p.eh_coleta ? <PackageCheck size={17} /> : <PenLine size={17} />}
                    {p.eh_coleta ? 'Coletar e assinar' : 'Entregar e assinar'}
                  </Link>
                  {p.itens_total ? (
                    <button
                      type="button"
                      onClick={() => abrirConferir(p)}
                      className={btnSecundario}
                    >
                      <ClipboardCheck size={17} />
                      {p.eh_coleta ? 'Conferir coleta' : 'Conferir carga'}
                    </button>
                  ) : null}
                  <button
                    type="button"
                    onClick={() => setOcorrenciaId(ocorrenciaId === p.id ? null : p.id)}
                    className={btnSecundario}
                  >
                    <AlertTriangle size={17} /> Ocorrência
                  </button>
                </div>
              ) : (
                <p className="mt-3 text-[14px] font-semibold text-emerald-700">
                  {p.eh_coleta
                    ? 'Coleta concluída com assinatura.'
                    : `Entrega concluída${p.nfe_entregue_em ? ' — NF-e marcada como entregue' : ''}.`}
                </p>
              )}

              {conferirId === p.id ? (
                <div className="mt-4 rounded-[12px] border border-border p-3.5">
                  <h3 className="text-[15px] font-bold text-nexus-ink">
                    {p.eh_coleta
                      ? 'Confira o que você está retirando'
                      : 'Confira a carga que você está levando'}
                  </h3>
                  <p className="mt-1 text-[13.5px] text-muted-foreground">
                    {p.eh_coleta
                      ? 'Quantidade do pedido de compra ao lado. Se vier diferente, aponte o motivo e siga — fica registrado.'
                      : 'Quantidade separada pelo conferente ao lado. Se estiver diferente, aponte o motivo e siga — fica registrado.'}
                  </p>
                  <ul className="mt-3 space-y-3">
                    {p.itens.map((item) => {
                      const referencia = p.eh_coleta
                        ? item.quantidade_prevista
                        : Number(item.quantidade_separada) > 0
                          ? item.quantidade_separada
                          : item.quantidade_prevista;
                      const qtd = qtdMot[item.id] ?? fmtQtd(referencia);
                      const divergente =
                        Number(String(qtd).replace(',', '.')) !== Number(referencia);
                      return (
                        <li key={item.id} className="rounded-[10px] bg-muted/40 p-3">
                          <p className="text-[14.5px] font-semibold text-nexus-ink">
                            {item.descricao}
                          </p>
                          <p className="text-[13px] text-muted-foreground">
                            {p.eh_coleta ? 'Pedido' : 'Separado'}: {fmtQtd(referencia)} {item.unidade}
                            {item.lote_corrida ? ` · lote/corrida ${item.lote_corrida}` : ''}
                            {item.conferido && item.conferido_por_nome
                              ? ` · conferente: ${item.conferido_por_nome}`
                              : ''}
                          </p>
                          {item.divergencia_separacao_motivo ? (
                            <p className="mt-1 text-[13px] font-semibold text-amber-700">
                              Divergência do conferente: {item.divergencia_separacao_motivo}
                            </p>
                          ) : null}
                          <label className="mt-2 block text-[13px] font-semibold text-nexus-ink">
                            Quantidade conferida ({item.unidade})
                            <input
                              aria-label={`Quantidade conferida de ${item.descricao}`}
                              inputMode="decimal"
                              value={qtd}
                              onChange={(e) =>
                                setQtdMot((prev) => ({ ...prev, [item.id]: e.target.value }))
                              }
                              className="mt-1 block min-h-[48px] w-36 rounded-[10px] border border-border bg-card px-3 text-[16px] tabular-nums"
                            />
                          </label>
                          {divergente ? (
                            <label className="mt-2 block text-[13px] font-semibold text-amber-800">
                              Motivo da divergência
                              <input
                                aria-label={`Motivo da divergência de ${item.descricao}`}
                                value={motivoMot[item.id] || ''}
                                onChange={(e) =>
                                  setMotivoMot((prev) => ({ ...prev, [item.id]: e.target.value }))
                                }
                                placeholder="Ex.: faltou 1 caixa, item avariado ficou…"
                                className="mt-1 block min-h-[48px] w-full rounded-[10px] border border-amber-300 bg-card px-3 text-[15px]"
                              />
                            </label>
                          ) : null}
                        </li>
                      );
                    })}
                  </ul>
                  <button
                    type="button"
                    disabled={ocupadoId === p.id}
                    onClick={() => void salvarConferencia(p)}
                    className={`${btnPrimario} mt-3 w-full`}
                  >
                    <ClipboardCheck size={17} /> Registrar minha conferência
                  </button>
                </div>
              ) : null}

              {ocorrenciaId === p.id ? (
                <div className="mt-3">
                  <label className="block text-[13px] font-semibold text-nexus-ink">
                    O que aconteceu?
                    <textarea
                      value={ocorrenciaTexto}
                      onChange={(e) => setOcorrenciaTexto(e.target.value)}
                      rows={3}
                      className="mt-1 w-full rounded-[10px] border border-border bg-card px-3 py-2 text-[15px]"
                      placeholder="Ex.: cliente fechado, mercadoria não pronta, endereço não localizado…"
                    />
                  </label>
                  <button
                    type="button"
                    disabled={ocupadoId === p.id || !ocorrenciaTexto.trim()}
                    onClick={() => void agir(p, 'ocorrencia')}
                    className={`${btnPrimario} mt-2 w-full`}
                  >
                    Registrar ocorrência
                  </button>
                </div>
              ) : null}
            </article>
          );
        })}
      </div>
    </div>
  );
};

export default MotoristaPage;
