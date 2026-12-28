import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Fuel, Gauge, Receipt } from 'lucide-react';
import { motoristaService } from '@/services/api/motorista';
import { apiErrorMessage } from '@/services/api/config';
import type { DespesasRota, OpcaoMotorista } from '@/types/expedicao';

/**
 * Pedágios e combustível para o gestor: lista primeiro, totais,
 * filtro por motorista, veículo (placa) e período. Cada registro leva
 * à rota do dia daquele motorista. Motorista vê só os próprios.
 * Registrado e visível apenas — não gera conta a pagar automática.
 */

function dinheiro(valor: string | undefined): string {
  return Number(valor || 0).toLocaleString('pt-BR', {
    style: 'currency',
    currency: 'BRL',
  });
}

function dataBR(iso: string): string {
  const [ano, mes, dia] = iso.split('-');
  return dia ? `${dia}/${mes}/${ano}` : iso;
}

function horaBR(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? ''
    : d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
}

const inputClass =
  'mt-1 block min-h-[44px] rounded-[10px] border border-border bg-card px-3 text-[15px]';
const labelClass = 'block text-[13px] font-semibold text-nexus-ink';

export const PedagiosCombustivelPage = () => {
  const hoje = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  const hojeIso = `${hoje.getFullYear()}-${pad(hoje.getMonth() + 1)}-${pad(hoje.getDate())}`;
  const [inicio, setInicio] = useState(hojeIso.slice(0, 8) + '01');
  const [fim, setFim] = useState(hojeIso);
  const [motorista, setMotorista] = useState('');
  const [placa, setPlaca] = useState('');
  const [opcoes, setOpcoes] = useState<OpcaoMotorista[]>([]);
  const [dados, setDados] = useState<DespesasRota | null>(null);
  const [erro, setErro] = useState('');
  const [carregando, setCarregando] = useState(false);

  const carregar = useCallback(async () => {
    setCarregando(true);
    try {
      setDados(
        await motoristaService.despesas({
          data_inicio: inicio,
          data_fim: fim,
          motorista: motorista ? Number(motorista) : undefined,
          placa: placa.trim() || undefined,
        }),
      );
      setErro('');
    } catch (e) {
      setErro(apiErrorMessage(e));
    } finally {
      setCarregando(false);
    }
  }, [inicio, fim, motorista, placa]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  useEffect(() => {
    motoristaService.opcoes().then(setOpcoes).catch(() => setOpcoes([]));
  }, []);

  const linkRota = (motoristaId: number, rotaData: string) =>
    `/expedicao/motorista?data=${rotaData}&motorista=${motoristaId}`;

  return (
    <div className="mx-auto w-full max-w-[980px]">
      <h1 className="nexus-heading-xl">Pedágios e combustível</h1>
      <p className="mt-1.5 text-[15.5px] text-muted-foreground">
        O que cada motorista registrou na rota: pedágios, abastecimentos e
        quilometragem, com totais do período. Toque num registro para abrir
        a rota daquele dia.
      </p>
      <p className="mt-2">
        <Link to="/expedicao/motorista" className="text-[14px] font-semibold text-nexus-orange">
          ← Rota do motorista
        </Link>
      </p>

      <div className="mt-5 flex flex-wrap items-end gap-3">
        <label className={labelClass}>
          De
          <input type="date" value={inicio} onChange={(e) => setInicio(e.target.value)} className={inputClass} />
        </label>
        <label className={labelClass}>
          Até
          <input type="date" value={fim} onChange={(e) => setFim(e.target.value)} className={inputClass} />
        </label>
        {!dados?.eh_motorista ? (
          <label className={labelClass}>
            Motorista
            <select value={motorista} onChange={(e) => setMotorista(e.target.value)} className={inputClass}>
              <option value="">Todos os motoristas</option>
              {opcoes.map((o) => (
                <option key={o.id} value={o.id}>{o.nome}</option>
              ))}
            </select>
          </label>
        ) : null}
        <label className={labelClass}>
          Placa do veículo
          <input
            value={placa}
            onChange={(e) => setPlaca(e.target.value.toUpperCase())}
            placeholder="ABC1D23"
            className={inputClass}
          />
        </label>
        <button
          type="button"
          onClick={() => void carregar()}
          className="min-h-[48px] cursor-pointer touch-manipulation rounded-[12px] bg-nexus-orange px-4 text-[15px] font-semibold text-white active:scale-[0.98]"
        >
          {carregando ? 'Buscando…' : 'Buscar'}
        </button>
      </div>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}

      {dados ? (
        <>
          <section aria-label="Totais do período" className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              ['Pedágios', `${dinheiro(dados.totais.pedagios_valor)} (${dados.totais.pedagios_qtd})`],
              ['Combustível', `${dinheiro(dados.totais.abastecimentos_valor)} (${dados.totais.abastecimentos_qtd})`],
              ['Litros', Number(dados.totais.litros).toLocaleString('pt-BR', { maximumFractionDigits: 3 })],
              ['Km rodados', Number(dados.totais.km_rodados_total).toLocaleString('pt-BR')],
            ].map(([rotulo, valor]) => (
              <div key={rotulo} className="nexus-card p-4">
                <p className="text-[12px] font-bold uppercase tracking-wide text-muted-foreground">{rotulo}</p>
                <p className="mt-1 break-words text-[19px] font-extrabold leading-tight tabular-nums text-nexus-ink">{valor}</p>
              </div>
            ))}
          </section>

          <section aria-label="Pedágios" className="nexus-card mt-5 p-4 sm:p-5">
            <h2 className="flex items-center gap-2 text-[17px] font-bold text-nexus-ink">
              <Receipt size={18} /> Pedágios
            </h2>
            {dados.pedagios.length === 0 ? (
              <p className="mt-2 text-[14px] text-muted-foreground">Nenhum pedágio neste período.</p>
            ) : (
              <ul className="mt-2 divide-y divide-border">
                {dados.pedagios.map((p) => (
                  <li key={p.id} className="flex flex-wrap items-center gap-2 py-3">
                    <div className="min-w-0 flex-1">
                      <Link to={linkRota(p.motorista_id, p.rota_data)} className="font-semibold text-nexus-ink hover:text-nexus-orange">
                        {dinheiro(p.valor)} · {p.motorista_nome}
                      </Link>
                      <p className="text-[13.5px] text-muted-foreground">
                        {dataBR(p.rota_data)} às {horaBR(p.ocorrido_em)}
                        {p.praca_local ? ` · ${p.praca_local}` : ''}
                        {p.forma_pagamento_label ? ` · ${p.forma_pagamento_label}` : ''}
                        {p.placa ? ` · placa ${p.placa}` : ''}
                        {p.parada_destino ? ` · parada: ${p.parada_destino}` : ''}
                        {p.feito_sem_internet ? ' · registrado sem internet' : ''}
                      </p>
                    </div>
                    {p.tem_comprovante ? (
                      <a
                        href={`/api/motorista/despesas/pedagio/${p.id}/comprovante/`}
                        target="_blank"
                        rel="noreferrer"
                        className="text-[13.5px] font-semibold text-nexus-orange"
                      >
                        Ver comprovante
                      </a>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section aria-label="Abastecimentos" className="nexus-card mt-5 p-4 sm:p-5">
            <h2 className="flex items-center gap-2 text-[17px] font-bold text-nexus-ink">
              <Fuel size={18} /> Abastecimentos
            </h2>
            {dados.abastecimentos.length === 0 ? (
              <p className="mt-2 text-[14px] text-muted-foreground">Nenhum abastecimento neste período.</p>
            ) : (
              <ul className="mt-2 divide-y divide-border">
                {dados.abastecimentos.map((a) => (
                  <li key={a.id} className="flex flex-wrap items-center gap-2 py-3">
                    <div className="min-w-0 flex-1">
                      <Link to={linkRota(a.motorista_id, a.rota_data)} className="font-semibold text-nexus-ink hover:text-nexus-orange">
                        {dinheiro(a.valor)} · {a.motorista_nome}
                      </Link>
                      <p className="text-[13.5px] text-muted-foreground">
                        {dataBR(a.rota_data)} às {horaBR(a.ocorrido_em)}
                        {a.litros ? ` · ${Number(a.litros).toLocaleString('pt-BR')} litros` : ''}
                        {a.preco_litro ? ` · R$ ${Number(a.preco_litro).toLocaleString('pt-BR', { minimumFractionDigits: 3 })}/litro` : ''}
                        {a.tipo_combustivel_label ? ` · ${a.tipo_combustivel_label}` : ''}
                        {a.posto ? ` · ${a.posto}` : ''}
                        {a.odometro_km ? ` · odômetro ${Number(a.odometro_km).toLocaleString('pt-BR')} km` : ''}
                        {a.placa ? ` · placa ${a.placa}` : ''}
                        {a.feito_sem_internet ? ' · registrado sem internet' : ''}
                      </p>
                    </div>
                    {a.tem_comprovante ? (
                      <a
                        href={`/api/motorista/despesas/abastecimento/${a.id}/comprovante/`}
                        target="_blank"
                        rel="noreferrer"
                        className="text-[13.5px] font-semibold text-nexus-orange"
                      >
                        Ver nota
                      </a>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section aria-label="Quilometragem" className="nexus-card mt-5 p-4 sm:p-5">
            <h2 className="flex items-center gap-2 text-[17px] font-bold text-nexus-ink">
              <Gauge size={18} /> Quilometragem
            </h2>
            {dados.km_rodados.length === 0 ? (
              <p className="mt-2 text-[14px] text-muted-foreground">Nenhuma quilometragem neste período.</p>
            ) : (
              <ul className="mt-2 divide-y divide-border">
                {dados.km_rodados.map((km) => (
                  <li key={`${km.rota_data}-${km.motorista_id}-${km.placa}`} className="py-3">
                    <Link to={linkRota(km.motorista_id, km.rota_data)} className="font-semibold text-nexus-ink hover:text-nexus-orange">
                      {km.motorista_nome} · {dataBR(km.rota_data)}
                      {km.placa ? ` · placa ${km.placa}` : ''}
                    </Link>
                    <p className="text-[13.5px] text-muted-foreground">
                      {km.km_inicio ? `Saiu com ${Number(km.km_inicio).toLocaleString('pt-BR')} km` : 'Km ao sair não registrado'}
                      {' · '}
                      {km.km_fim ? `voltou com ${Number(km.km_fim).toLocaleString('pt-BR')} km` : 'km ao voltar não registrado'}
                      {km.km_rodados ? ` · rodou ${Number(km.km_rodados).toLocaleString('pt-BR')} km` : ''}
                      {km.conferir ? ' · km ao voltar menor que o de sair — conferir' : ''}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      ) : null}
    </div>
  );
};

export default PedagiosCombustivelPage;
