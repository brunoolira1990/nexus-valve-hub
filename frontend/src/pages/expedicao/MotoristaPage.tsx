import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  MapPin,
  Navigation,
  PackageCheck,
  PenLine,
  Phone,
  Truck,
} from 'lucide-react';
import { motoristaService } from '@/services/api/motorista';
import { apiErrorMessage } from '@/services/api/config';
import type { OpcaoMotorista, ParadaRota, RotaMotorista } from '@/types/expedicao';

/**
 * App do motorista (Onda 2) — celular primeiro, tipo Link Monitoramento:
 * rota do dia em ordem (coleta com pedido de compra, entrega com NF-e na
 * transportadora ou no cliente), navegar, saiu/chegou, ocorrência e
 * concluir com assinatura na tela. Motorista vê só a rota dele.
 */

const CONCLUIDA = ['ENTREGUE_CLIENTE', 'ENTREGUE_TRANSPORTADORA', 'RETIRADO_FORNECEDOR'];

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
        <Link to="/expedicao" className="pb-2 text-[14px] font-semibold text-nexus-orange">
          Painel de expedição
        </Link>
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
              Nenhuma parada nesta data. Atribua motorista e data da rota na
              expedição para ela aparecer aqui.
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
                      Itens conferidos: {p.itens_conferidos}/{p.itens_total}
                    </p>
                  ) : null}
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
