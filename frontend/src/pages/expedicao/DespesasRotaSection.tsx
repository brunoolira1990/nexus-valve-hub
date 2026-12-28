import { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Camera, Fuel, Gauge, Receipt } from 'lucide-react';
import { motoristaService } from '@/services/api/motorista';
import { apiErrorMessage } from '@/services/api/config';
import {
  aoMudarRegistros,
  lerDespesasGuardadas,
  listarRegistrosPendentes,
  semInternetAgora,
} from '@/services/api/motoristaOffline';
import type {
  DespesasRota,
  ItemDespesaRota,
  ParadaRota,
} from '@/types/expedicao';

/**
 * Pedágios, combustível e quilometragem do dia, na própria rota.
 * Sem internet, o registro fica guardado no aparelho e entra sozinho
 * depois, com a hora real — igual ao resto da rota. Nada aqui gera
 * conta a pagar: fica registrado e visível para o gestor.
 */

const FORMAS = [
  ['DINHEIRO', 'Dinheiro'],
  ['CARTAO', 'Cartão'],
  ['PIX', 'Pix'],
  ['TAG', 'Tag'],
  ['SEM_PARAR', 'Sem Parar'],
  ['OUTRO', 'Outro'],
] as const;

const COMBUSTIVEIS = [
  ['DIESEL', 'Diesel'],
  ['GASOLINA', 'Gasolina'],
  ['ETANOL', 'Etanol'],
  ['ARLA', 'Arla'],
  ['OUTRO', 'Outro'],
] as const;

function dinheiro(valor: string | number | undefined): string {
  const n = Number(valor || 0);
  return n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

function agoraParaCampo(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function numeroBR(valor: string): string {
  return valor.replace(/\./g, '').replace(',', '.');
}

const inputClass =
  'mt-1 w-full min-h-[48px] rounded-[10px] border border-border bg-card px-3 text-[16px]';
const labelClass = 'block text-[13px] font-semibold text-nexus-ink';

export function DespesasRotaSection({
  data,
  paradas,
}: {
  data: string;
  paradas: ParadaRota[];
}) {
  const [despesas, setDespesas] = useState<DespesasRota | null>(null);
  const [aguardando, setAguardando] = useState<ItemDespesaRota[]>([]);
  const [aberto, setAberto] = useState<'pedagio' | 'abastecimento' | ''>('');
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState('');
  const placaDaRota = paradas.find((p) => p.placa_veiculo)?.placa_veiculo || '';
  const [placa, setPlaca] = useState(
    () => placaDaRota || localStorage.getItem('motorista:ultima-placa') || '',
  );
  useEffect(() => {
    if (placaDaRota) setPlaca(placaDaRota);
  }, [placaDaRota]);

  // Pedágio
  const [pedValor, setPedValor] = useState('');
  const [pedLocal, setPedLocal] = useState('');
  const [pedForma, setPedForma] = useState('SEM_PARAR');
  const [pedQuando, setPedQuando] = useState(agoraParaCampo());
  const [pedParada, setPedParada] = useState('');
  const [pedFoto, setPedFoto] = useState<File | null>(null);

  // Abastecimento
  const [abValor, setAbValor] = useState('');
  const [abLitros, setAbLitros] = useState('');
  const [abPreco, setAbPreco] = useState('');
  const [abTipo, setAbTipo] = useState('DIESEL');
  const [abPosto, setAbPosto] = useState('');
  const [abOdometro, setAbOdometro] = useState('');
  const [abForma, setAbForma] = useState('CARTAO');
  const [abQuando, setAbQuando] = useState(agoraParaCampo());
  const [abParada, setAbParada] = useState('');
  const [abFoto, setAbFoto] = useState<File | null>(null);

  // Quilometragem
  const [kmInicio, setKmInicio] = useState('');
  const [kmFim, setKmFim] = useState('');
  const [confirmarKm, setConfirmarKm] = useState(false);

  const carregar = useCallback(async () => {
    const pendentes = await listarRegistrosPendentes();
    setAguardando(
      pendentes
        .filter((r) => ['pedagio', 'abastecimento', 'quilometragem'].includes(r.tipo))
        .map((r) => ({
          id: -Math.abs(r.chave.split('').reduce((a, c) => a + c.charCodeAt(0), 0)),
          tipo: r.tipo as ItemDespesaRota['tipo'],
          motorista_id: r.usuario_id,
          motorista_nome: '',
          empresa_id: null,
          placa: String(r.payload.placa || ''),
          rota_data: String(r.payload.rota_data || data),
          ocorrido_em: String(r.payload.ocorrido_em || r.criado_em),
          feito_sem_internet: r.feito_sem_internet,
          observacao: '',
          expedicao_id: null,
          parada_destino: '',
          tem_comprovante: Boolean(r.arquivos?.comprovante),
          valor: String(r.payload.valor || r.payload.valor_total || ''),
          praca_local: String(r.payload.praca_local || ''),
          litros: String(r.payload.litros || ''),
          posto: String(r.payload.posto || ''),
          odometro_km: String(r.payload.odometro_km || ''),
          momento: r.payload.momento as ItemDespesaRota['momento'],
          km: String(r.payload.km || ''),
          aguardando_internet: true,
        })),
    );
    try {
      setDespesas(
        await motoristaService.despesas({ data_inicio: data, data_fim: data }),
      );
    } catch {
      const guardadas = await lerDespesasGuardadas<DespesasRota>(data);
      if (guardadas) setDespesas(guardadas);
    }
  }, [data]);

  useEffect(() => {
    void carregar();
    return aoMudarRegistros(() => void carregar());
  }, [carregar]);

  const guardarPlaca = (valor: string) => {
    setPlaca(valor.toUpperCase());
    try {
      localStorage.setItem('motorista:ultima-placa', valor.toUpperCase());
    } catch {
      // sem armazenamento, a placa vale só nesta tela
    }
  };

  const depoisDeRegistrar = async (pendente: boolean, rotulo: string) => {
    toast.success(
      pendente
        ? `${rotulo} guardado neste aparelho — será enviado sozinho quando a internet voltar.`
        : `${rotulo} registrado.`,
    );
    setAberto('');
    setErro('');
    await carregar();
  };

  const registrarPedagio = async () => {
    if (!pedValor.trim()) {
      setErro('Informe o valor do pedágio.');
      return;
    }
    setSalvando(true);
    setErro('');
    try {
      const resultado = await motoristaService.registrarPedagio({
        valor: numeroBR(pedValor),
        praca_local: pedLocal.trim(),
        forma_pagamento: pedForma,
        placa: placa.trim(),
        rota_data: data,
        ocorrido_em: new Date(pedQuando).toISOString(),
        expedicao_id: pedParada ? Number(pedParada) : undefined,
        comprovante: pedFoto,
      });
      setPedValor('');
      setPedLocal('');
      setPedFoto(null);
      await depoisDeRegistrar(resultado.pendente, 'Pedágio');
    } catch (e) {
      setErro(apiErrorMessage(e));
    } finally {
      setSalvando(false);
    }
  };

  const precoCalculado =
    Number(numeroBR(abValor)) > 0 && Number(numeroBR(abLitros)) > 0
      ? (Number(numeroBR(abValor)) / Number(numeroBR(abLitros))).toLocaleString(
          'pt-BR',
          { minimumFractionDigits: 3, maximumFractionDigits: 3 },
        )
      : '';

  const registrarAbastecimento = async () => {
    if (!abValor.trim() || !abLitros.trim()) {
      setErro('Informe o valor total e os litros abastecidos.');
      return;
    }
    setSalvando(true);
    setErro('');
    try {
      const resultado = await motoristaService.registrarAbastecimento({
        valor_total: numeroBR(abValor),
        litros: numeroBR(abLitros),
        preco_litro: abPreco.trim() ? numeroBR(abPreco) : undefined,
        tipo_combustivel: abTipo,
        posto: abPosto.trim(),
        odometro_km: abOdometro.trim() ? numeroBR(abOdometro) : undefined,
        forma_pagamento: abForma,
        placa: placa.trim(),
        rota_data: data,
        ocorrido_em: new Date(abQuando).toISOString(),
        expedicao_id: abParada ? Number(abParada) : undefined,
        comprovante: abFoto,
      });
      setAbValor('');
      setAbLitros('');
      setAbPreco('');
      setAbFoto(null);
      await depoisDeRegistrar(resultado.pendente, 'Abastecimento');
    } catch (e) {
      setErro(apiErrorMessage(e));
    } finally {
      setSalvando(false);
    }
  };

  const quilometragens = [
    ...(despesas?.quilometragens || []),
    ...aguardando.filter((i) => i.tipo === 'quilometragem'),
  ].sort((a, b) => a.ocorrido_em.localeCompare(b.ocorrido_em));
  const ultimoInicio = [...quilometragens].reverse().find((q) => q.momento === 'INICIO');
  const ultimoFim = [...quilometragens].reverse().find((q) => q.momento === 'FIM');
  const kmRodados =
    ultimoInicio?.km && ultimoFim?.km && Number(ultimoFim.km) >= Number(ultimoInicio.km)
      ? Number(ultimoFim.km) - Number(ultimoInicio.km)
      : null;
  const kmFimMenor =
    kmFim.trim() !== '' &&
    ultimoInicio?.km !== undefined &&
    Number(numeroBR(kmFim)) < Number(ultimoInicio.km);

  const registrarKm = async (momento: 'INICIO' | 'FIM') => {
    const km = momento === 'INICIO' ? kmInicio : kmFim;
    if (!km.trim()) {
      setErro(momento === 'INICIO' ? 'Informe o km ao sair.' : 'Informe o km ao voltar.');
      return;
    }
    if (momento === 'FIM' && kmFimMenor && !confirmarKm) {
      setErro(
        `O km ao voltar (${km}) está menor que o km ao sair (${ultimoInicio?.km}). ` +
          'Confira o odômetro: corrija o número ou confirme que está certo mesmo assim.',
      );
      return;
    }
    setSalvando(true);
    setErro('');
    try {
      const resultado = await motoristaService.registrarQuilometragem({
        momento,
        km: numeroBR(km),
        placa: placa.trim(),
        rota_data: data,
        ocorrido_em: new Date().toISOString(),
        confirmar_diferente: momento === 'FIM' && kmFimMenor && confirmarKm,
      });
      if (momento === 'INICIO') setKmInicio('');
      else {
        setKmFim('');
        setConfirmarKm(false);
      }
      await depoisDeRegistrar(
        resultado.pendente,
        momento === 'INICIO' ? 'Km ao sair' : 'Km ao voltar',
      );
    } catch (e) {
      setErro(apiErrorMessage(e));
    } finally {
      setSalvando(false);
    }
  };

  const pedagios = [
    ...(despesas?.pedagios || []),
    ...aguardando.filter((i) => i.tipo === 'pedagio'),
  ];
  const abastecimentos = [
    ...(despesas?.abastecimentos || []),
    ...aguardando.filter((i) => i.tipo === 'abastecimento'),
  ];
  const totalPedagios = pedagios.reduce((soma, p) => soma + Number(p.valor || 0), 0);
  const totalAbastecimentos = abastecimentos.reduce(
    (soma, a) => soma + Number(a.valor || 0),
    0,
  );
  const totalLitros = abastecimentos.reduce((soma, a) => soma + Number(a.litros || 0), 0);

  const opcoesParada = (
    <>
      <option value="">Sem parada específica (rota do dia)</option>
      {paradas.map((p) => (
        <option key={p.id} value={p.id}>
          {p.eh_coleta ? 'Coleta' : 'Entrega'} — {p.destino_nome}
        </option>
      ))}
    </>
  );

  return (
    <section aria-label="Pedágios e combustível" className="nexus-card mt-5 p-4 sm:p-5">
      <h2 className="text-[18px] font-bold text-nexus-ink">Pedágios e combustível</h2>
      <p className="mt-1 text-[14px] text-muted-foreground">
        Registre na hora, mesmo sem internet: fica guardado neste aparelho e
        é enviado sozinho quando a internet voltar.
      </p>

      <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          ['Pedágios do dia', dinheiro(totalPedagios)],
          ['Combustível do dia', dinheiro(totalAbastecimentos)],
          ['Litros', totalLitros.toLocaleString('pt-BR', { maximumFractionDigits: 3 })],
          ['Km rodados', kmRodados === null ? '—' : kmRodados.toLocaleString('pt-BR')],
        ].map(([rotulo, valor]) => (
          <div key={rotulo} className="rounded-[12px] bg-muted/40 p-3">
            <p className="text-[12px] font-bold uppercase tracking-wide text-muted-foreground">
              {rotulo}
            </p>
            <p className="mt-1 text-[20px] font-extrabold tabular-nums text-nexus-ink">
              {valor}
            </p>
          </div>
        ))}
      </div>

      <label className={`${labelClass} mt-4 max-w-[220px]`}>
        Placa do veículo
        <input
          value={placa}
          onChange={(e) => guardarPlaca(e.target.value)}
          placeholder="ABC1D23"
          autoComplete="off"
          className={inputClass}
        />
      </label>

      {pedagios.length > 0 || abastecimentos.length > 0 ? (
        <ul className="mt-4 divide-y divide-border">
          {pedagios.map((p) => (
            <li key={`ped-${p.id}-${p.ocorrido_em}`} className="py-2.5 text-[14.5px] text-nexus-ink">
              <Receipt size={15} className="mr-1 inline" />
              <strong>Pedágio {dinheiro(p.valor)}</strong>
              {p.praca_local ? ` · ${p.praca_local}` : ''}
              {p.forma_pagamento_label ? ` · ${p.forma_pagamento_label}` : ''}
              {p.aguardando_internet ? (
                <span className="font-semibold text-amber-700"> · aguardando internet</span>
              ) : null}
            </li>
          ))}
          {abastecimentos.map((a) => (
            <li key={`ab-${a.id}-${a.ocorrido_em}`} className="py-2.5 text-[14.5px] text-nexus-ink">
              <Fuel size={15} className="mr-1 inline" />
              <strong>Abastecimento {dinheiro(a.valor)}</strong>
              {a.litros ? ` · ${Number(a.litros).toLocaleString('pt-BR')} litros` : ''}
              {a.tipo_combustivel_label ? ` · ${a.tipo_combustivel_label}` : ''}
              {a.posto ? ` · ${a.posto}` : ''}
              {a.odometro_km ? ` · odômetro ${Number(a.odometro_km).toLocaleString('pt-BR')} km` : ''}
              {a.aguardando_internet ? (
                <span className="font-semibold text-amber-700"> · aguardando internet</span>
              ) : null}
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-3 text-[14px] text-muted-foreground">
          Nenhum pedágio ou abastecimento registrado neste dia ainda.
        </p>
      )}

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-red-200 bg-red-50 p-3.5 text-[14.5px] font-semibold text-red-800">
          {erro}
        </p>
      ) : null}

      <div className="mt-4 flex flex-wrap gap-2">
        <button
          type="button"
          aria-expanded={aberto === 'pedagio'}
          onClick={() => setAberto(aberto === 'pedagio' ? '' : 'pedagio')}
          className="inline-flex min-h-[48px] flex-1 cursor-pointer touch-manipulation items-center justify-center gap-2 rounded-[12px] bg-nexus-orange px-3 text-[15px] font-semibold text-white active:scale-[0.98]"
        >
          <Receipt size={17} /> {aberto === 'pedagio' ? 'Fechar pedágio' : 'Registrar pedágio'}
        </button>
        <button
          type="button"
          aria-expanded={aberto === 'abastecimento'}
          onClick={() => setAberto(aberto === 'abastecimento' ? '' : 'abastecimento')}
          className="inline-flex min-h-[48px] flex-1 cursor-pointer touch-manipulation items-center justify-center gap-2 rounded-[12px] border border-border bg-card px-3 text-[15px] font-semibold text-nexus-ink active:scale-[0.98]"
        >
          <Fuel size={17} /> {aberto === 'abastecimento' ? 'Fechar abastecimento' : 'Registrar abastecimento'}
        </button>
      </div>

      {aberto === 'pedagio' ? (
        <div className="mt-4 grid gap-3 rounded-[12px] border border-border p-3.5 sm:grid-cols-2">
          <label className={labelClass}>
            Valor do pedágio (R$) *
            <input inputMode="decimal" value={pedValor} onChange={(e) => setPedValor(e.target.value)} placeholder="12,50" className={inputClass} />
          </label>
          <label className={labelClass}>
            Praça ou local (opcional)
            <input value={pedLocal} onChange={(e) => setPedLocal(e.target.value)} placeholder="Ex.: Anhanguera km 20" className={inputClass} />
          </label>
          <label className={labelClass}>
            Como pagou
            <select value={pedForma} onChange={(e) => setPedForma(e.target.value)} className={inputClass}>
              {FORMAS.map(([valor, rotulo]) => (
                <option key={valor} value={valor}>{rotulo}</option>
              ))}
            </select>
          </label>
          <label className={labelClass}>
            Data e hora
            <input type="datetime-local" value={pedQuando} onChange={(e) => setPedQuando(e.target.value)} className={inputClass} />
          </label>
          <label className={labelClass}>
            Parada ligada (opcional)
            <select value={pedParada} onChange={(e) => setPedParada(e.target.value)} className={inputClass}>
              {opcoesParada}
            </select>
          </label>
          <label className={labelClass}>
            <Camera size={15} className="mr-1 inline" />
            Foto do comprovante (opcional)
            <input type="file" accept="image/*" capture="environment" onChange={(e) => setPedFoto(e.target.files?.[0] ?? null)} className="mt-2 block w-full text-[14px]" />
          </label>
          <button
            type="button"
            disabled={salvando}
            onClick={() => void registrarPedagio()}
            className="min-h-[52px] rounded-[12px] bg-nexus-orange text-[16px] font-bold text-white disabled:opacity-50 sm:col-span-2"
          >
            {salvando ? 'Registrando…' : 'Salvar pedágio'}
          </button>
        </div>
      ) : null}

      {aberto === 'abastecimento' ? (
        <div className="mt-4 grid gap-3 rounded-[12px] border border-border p-3.5 sm:grid-cols-2">
          <label className={labelClass}>
            Valor total (R$) *
            <input inputMode="decimal" value={abValor} onChange={(e) => setAbValor(e.target.value)} placeholder="300,00" className={inputClass} />
          </label>
          <label className={labelClass}>
            Litros *
            <input inputMode="decimal" value={abLitros} onChange={(e) => setAbLitros(e.target.value)} placeholder="50" className={inputClass} />
          </label>
          <label className={labelClass}>
            Preço por litro (R$)
            <input
              inputMode="decimal"
              value={abPreco}
              onChange={(e) => setAbPreco(e.target.value)}
              placeholder={precoCalculado ? `Calculado: ${precoCalculado}` : 'Calculado pelo valor e litros'}
              className={inputClass}
            />
          </label>
          <label className={labelClass}>
            Combustível
            <select value={abTipo} onChange={(e) => setAbTipo(e.target.value)} className={inputClass}>
              {COMBUSTIVEIS.map(([valor, rotulo]) => (
                <option key={valor} value={valor}>{rotulo}</option>
              ))}
            </select>
          </label>
          <label className={labelClass}>
            Posto (opcional)
            <input value={abPosto} onChange={(e) => setAbPosto(e.target.value)} placeholder="Nome do posto" className={inputClass} />
          </label>
          <label className={labelClass}>
            Odômetro no abastecimento (km)
            <input inputMode="numeric" value={abOdometro} onChange={(e) => setAbOdometro(e.target.value)} placeholder="100250" className={inputClass} />
          </label>
          <label className={labelClass}>
            Como pagou
            <select value={abForma} onChange={(e) => setAbForma(e.target.value)} className={inputClass}>
              {FORMAS.map(([valor, rotulo]) => (
                <option key={valor} value={valor}>{rotulo}</option>
              ))}
            </select>
          </label>
          <label className={labelClass}>
            Data e hora
            <input type="datetime-local" value={abQuando} onChange={(e) => setAbQuando(e.target.value)} className={inputClass} />
          </label>
          <label className={labelClass}>
            Parada ligada (opcional)
            <select value={abParada} onChange={(e) => setAbParada(e.target.value)} className={inputClass}>
              {opcoesParada}
            </select>
          </label>
          <label className={labelClass}>
            <Camera size={15} className="mr-1 inline" />
            Foto da nota (opcional)
            <input type="file" accept="image/*" capture="environment" onChange={(e) => setAbFoto(e.target.files?.[0] ?? null)} className="mt-2 block w-full text-[14px]" />
          </label>
          <button
            type="button"
            disabled={salvando}
            onClick={() => void registrarAbastecimento()}
            className="min-h-[52px] rounded-[12px] bg-nexus-orange text-[16px] font-bold text-white disabled:opacity-50 sm:col-span-2"
          >
            {salvando ? 'Registrando…' : 'Salvar abastecimento'}
          </button>
        </div>
      ) : null}

      <div className="mt-6 border-t border-border pt-4">
        <h3 className="flex items-center gap-2 text-[16px] font-bold text-nexus-ink">
          <Gauge size={18} /> Quilometragem
        </h3>
        <p className="mt-1 text-[14px] text-muted-foreground">
          {ultimoInicio?.km
            ? `Km ao sair: ${Number(ultimoInicio.km).toLocaleString('pt-BR')}`
            : 'Km ao sair: ainda não registrado'}
          {' · '}
          {ultimoFim?.km
            ? `Km ao voltar: ${Number(ultimoFim.km).toLocaleString('pt-BR')}`
            : 'Km ao voltar: ainda não registrado'}
          {kmRodados !== null
            ? ` · Rodou ${kmRodados.toLocaleString('pt-BR')} km neste dia`
            : ''}
          {ultimoInicio?.km && ultimoFim?.km && Number(ultimoFim.km) < Number(ultimoInicio.km)
            ? ' · Km ao voltar menor que o de sair — conferir com o escritório'
            : ''}
        </p>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <div className="flex items-end gap-2">
            <label className={`${labelClass} flex-1`}>
              Km ao sair
              <input inputMode="numeric" value={kmInicio} onChange={(e) => setKmInicio(e.target.value)} placeholder="100000" className={inputClass} />
            </label>
            <button
              type="button"
              disabled={salvando}
              onClick={() => void registrarKm('INICIO')}
              className="min-h-[48px] cursor-pointer touch-manipulation rounded-[12px] border border-border bg-card px-4 text-[15px] font-semibold text-nexus-ink disabled:opacity-50"
            >
              Registrar saída
            </button>
          </div>
          <div className="flex items-end gap-2">
            <label className={`${labelClass} flex-1`}>
              Km ao voltar
              <input inputMode="numeric" value={kmFim} onChange={(e) => { setKmFim(e.target.value); setConfirmarKm(false); }} placeholder="100180" className={inputClass} />
            </label>
            <button
              type="button"
              disabled={salvando}
              onClick={() => void registrarKm('FIM')}
              className="min-h-[48px] cursor-pointer touch-manipulation rounded-[12px] bg-nexus-orange px-4 text-[15px] font-semibold text-white disabled:opacity-50"
            >
              Registrar volta
            </button>
          </div>
        </div>
        {kmFimMenor ? (
          <div role="alert" className="mt-3 rounded-[12px] border border-amber-300 bg-amber-50 p-3.5 text-[14.5px] font-semibold text-amber-900">
            <p>
              O km ao voltar ({kmFim}) está menor que o km ao sair ({ultimoInicio?.km}).
              Confira o odômetro antes de registrar.
            </p>
            <label className="mt-2 flex min-h-[44px] cursor-pointer items-center gap-2 text-[14.5px]">
              <input
                type="checkbox"
                checked={confirmarKm}
                onChange={(e) => setConfirmarKm(e.target.checked)}
                className="h-5 w-5"
              />
              Conferi e está certo mesmo assim
            </label>
          </div>
        ) : null}
        {semInternetAgora() ? (
          <p className="mt-3 text-[13px] text-muted-foreground">
            Sem internet agora: pedágio, abastecimento e quilometragem ficam
            guardados neste aparelho e são enviados sozinhos depois.
          </p>
        ) : null}
      </div>
    </section>
  );
}
