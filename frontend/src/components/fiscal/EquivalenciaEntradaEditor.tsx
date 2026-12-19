import type { EquivalenciaEntradaConferencia } from '@/types';
import { mapItemPayloadCorrida } from '@/components/fiscal/CorridaSplitEditor';

export type FatoresEquivalenciaEntrada = {
  pesoPorMetroKg: number | null;
  comprimentoPadraoBarraM: number | null;
};

export type EquivalenciaEntradaEditorProps = {
  qtyAlvo: number;
  unidadeAlvo: string;
  colunaAlvo: 'metros' | 'barras' | 'peso_kg';
  equivalencias: EquivalenciaEntradaConferencia[];
  fatores: FatoresEquivalenciaEntrada;
  onChange: (equivalencias: EquivalenciaEntradaConferencia[]) => void;
  disabled?: boolean;
  /** Modo composição física: grupo de barras (M) ou peça/chapa (KG). */
  modoComposicaoFisica?: boolean;
  tipoComposicaoFisica?: 'BARRA_M' | 'PECA_KG';
};

function parseQtyInt(value: string | number | undefined | null): number {
  if (value == null || value === '') return 0;
  const n = Math.floor(Number(String(value).replace(',', '.')));
  return Number.isFinite(n) && n > 0 ? n : 0;
}

export function totalLinhaComposicaoM(row: EquivalenciaEntradaConferencia): number {
  const qtd = parseQtyInt(row.qtd_barras);
  const comp = parseQty(row.comprimento_unitario_m);
  if (qtd > 0 && comp > 0) {
    return Math.round(qtd * comp * 1000) / 1000;
  }
  return parseQty(row.metros);
}

export function totalMetrosComposicao(equivalencias: EquivalenciaEntradaConferencia[]): number {
  return equivalencias.reduce((acc, row) => acc + totalLinhaComposicaoM(row), 0);
}

export function totalBarrasComposicao(equivalencias: EquivalenciaEntradaConferencia[]): number {
  return equivalencias.reduce((acc, row) => acc + parseQtyInt(row.qtd_barras), 0);
}

export function pesoRealKgLinha(row: EquivalenciaEntradaConferencia): number {
  const raw = row.peso_real_kg ?? row.peso_kg;
  return parseQty(raw);
}

export function totalPesoRealKgComposicao(equivalencias: EquivalenciaEntradaConferencia[]): number {
  return equivalencias.reduce((acc, row) => acc + pesoRealKgLinha(row), 0);
}

/** Alvo em KG para composição PECA_KG (NF em KG ou TON). */
export function qtyAlvoComposicaoKg(
  quantidadeNf: number,
  unidadeNf: string,
): { kg: number | null; erro: string | null; hint: string | null } {
  const u = (unidadeNf || '').trim().toUpperCase();
  if (u === 'KG') {
    return { kg: quantidadeNf, erro: null, hint: null };
  }
  if (u === 'TON') {
    const kg = Math.round(quantidadeNf * 1000 * 1000) / 1000;
    return {
      kg,
      erro: null,
      hint: `${formatQty(quantidadeNf)} TON = ${formatQty(kg)} KG`,
    };
  }
  return {
    kg: null,
    erro: `Composição por peça/chapa (KG) não suporta NF em ${u || 'unidade indefinida'}.`,
    hint: null,
  };
}

function syncLinhaPecaKg(row: EquivalenciaEntradaConferencia): EquivalenciaEntradaConferencia {
  const peso = pesoRealKgLinha(row);
  return {
    ...row,
    peso_kg: peso > 0 ? formatQty(peso) : '',
    peso_real_kg: peso > 0 ? formatQty(peso) : '',
    metros: '',
    barras: '',
    qtd_barras: '',
    comprimento_unitario_m: '',
    peso_por_metro_utilizado: '',
  };
}

function parseQty(value: string | undefined | null): number {
  if (value == null || value === '') return 0;
  const n = Number(String(value).replace(',', '.'));
  return Number.isFinite(n) ? n : 0;
}

function formatQty(n: number, decimals = 3): string {
  return n.toFixed(decimals);
}

function campoVazio(value: string | undefined | null): boolean {
  return value == null || String(value).trim() === '';
}

function labelUnidadeNf(unidadeNf: string): string {
  const u = (unidadeNf || '').trim().toUpperCase();
  if (u === 'M') return 'metros';
  if (u === 'BR') return 'barras';
  if (u === 'KG' || u === 'TON') return 'peso (kg)';
  return u || 'unidade NF';
}

/** Alvo em metros para validação da composição (NF em M ou KG convertido). */
export function qtyAlvoComposicaoMetros(
  quantidadeNf: number,
  unidadeNf: string,
  fatores: FatoresEquivalenciaEntrada,
): { metros: number | null; erro: string | null; hint: string | null } {
  const u = (unidadeNf || '').trim().toUpperCase();
  if (u === 'M') {
    return { metros: quantidadeNf, erro: null, hint: null };
  }
  if (u === 'KG' || u === 'TON') {
    const ppm = fatores.pesoPorMetroKg;
    if (!ppm) {
      return {
        metros: null,
        erro: 'Informe peso por metro no cadastro do produto/família para converter KG em metros.',
        hint: null,
      };
    }
    const kg = u === 'TON' ? quantidadeNf * 1000 : quantidadeNf;
    const metros = Math.round((kg / ppm) * 1000) / 1000;
    return {
      metros,
      erro: null,
      hint: `${formatQty(quantidadeNf)} ${u} ≈ ${formatQty(metros)} M (÷ ${ppm} kg/m)`,
    };
  }
  return {
    metros: null,
    erro: `Composição física ainda não suporta NF em ${u || 'unidade indefinida'}.`,
    hint: null,
  };
}

function syncMetrosLinhaComposicao(row: EquivalenciaEntradaConferencia): EquivalenciaEntradaConferencia {
  const qtd = parseQtyInt(row.qtd_barras);
  const comp = parseQty(row.comprimento_unitario_m);
  const total = qtd > 0 && comp > 0 ? Math.round(qtd * comp * 1000) / 1000 : parseQty(row.metros);
  return {
    ...row,
    metros: total > 0 ? formatQty(total) : '',
    barras: '',
    peso_kg: '',
    peso_por_metro_utilizado: '',
  };
}

function sugerirCamposVazios(
  row: EquivalenciaEntradaConferencia,
  campoEditado: 'metros' | 'barras' | 'peso_kg',
  fatores: FatoresEquivalenciaEntrada,
  modoComposicaoFisica: boolean,
): Partial<EquivalenciaEntradaConferencia> {
  if (modoComposicaoFisica) {
    return {};
  }

  const patch: Partial<EquivalenciaEntradaConferencia> = {};
  const metros = parseQty(row.metros);
  const barras = parseQty(row.barras);
  const peso = parseQty(row.peso_kg);
  const ppm = fatores.pesoPorMetroKg;
  const compBarra = fatores.comprimentoPadraoBarraM;

  if (campoEditado === 'peso_kg' && peso > 0) {
    if (campoVazio(row.metros) && ppm) {
      patch.metros = formatQty(peso / ppm);
    }
    const metrosRef = patch.metros ? parseQty(patch.metros) : metros;
    if (campoVazio(row.barras) && compBarra && metrosRef > 0) {
      patch.barras = formatQty(metrosRef / compBarra);
    }
  }

  if (campoEditado === 'metros' && metros > 0) {
    if (campoVazio(row.peso_kg) && ppm) {
      patch.peso_kg = formatQty(metros * ppm);
    }
    if (campoVazio(row.barras) && compBarra) {
      patch.barras = formatQty(metros / compBarra);
    }
  }

  if (campoEditado === 'barras' && barras > 0) {
    if (campoVazio(row.metros) && compBarra) {
      patch.metros = formatQty(barras * compBarra);
    }
    const metrosRef = patch.metros ? parseQty(patch.metros) : metros;
    if (campoVazio(row.peso_kg) && ppm && metrosRef > 0) {
      patch.peso_kg = formatQty(metrosRef * ppm);
    }
  }

  if (ppm && (patch.peso_kg || campoEditado === 'peso_kg' || patch.metros || campoEditado === 'metros')) {
    patch.peso_por_metro_utilizado = formatQty(ppm, 6);
  }

  return patch;
}

function metrosEfetivosSubLinha(
  row: EquivalenciaEntradaConferencia,
  fatores: FatoresEquivalenciaEntrada,
  modoComposicaoFisica: boolean,
): number | null {
  if (modoComposicaoFisica) {
    const total = totalLinhaComposicaoM(row);
    return total > 0 ? total : null;
  }
  const metros = parseQty(row.metros);
  const barras = parseQty(row.barras);
  const peso = parseQty(row.peso_kg);
  const ppm = fatores.pesoPorMetroKg;
  const comp = fatores.comprimentoPadraoBarraM;
  if (metros > 0) return metros;
  if (barras > 0 && comp) return barras * comp;
  if (peso > 0 && ppm) return peso / ppm;
  return null;
}

export function valorSubLinhaNaUnidadeNf(
  row: EquivalenciaEntradaConferencia,
  unidadeNf: string,
  fatores: FatoresEquivalenciaEntrada,
  modoComposicaoFisica = false,
): number | null {
  if (modoComposicaoFisica) {
    const m = totalLinhaComposicaoM(row);
    return m > 0 ? m : null;
  }
  const metrosEfetivos = metrosEfetivosSubLinha(row, fatores, false);
  const u = (unidadeNf || '').trim().toUpperCase();
  const ppm = fatores.pesoPorMetroKg;
  const comp = fatores.comprimentoPadraoBarraM;
  if (metrosEfetivos != null) {
    if (u === 'M') return metrosEfetivos;
    if (u === 'BR' && comp) return metrosEfetivos / comp;
    if ((u === 'KG' || u === 'TON') && ppm) return metrosEfetivos * ppm;
  }
  const col = colunaAlvoEquivalenciaNf(unidadeNf);
  const direto = parseQty(row[col]);
  return direto > 0 ? direto : null;
}

export function totalEquivalenciaNaUnidadeNf(
  equivalencias: EquivalenciaEntradaConferencia[],
  unidadeNf: string,
  fatores: FatoresEquivalenciaEntrada,
  modoComposicaoFisica = false,
): number {
  if (modoComposicaoFisica) {
    return totalMetrosComposicao(equivalencias);
  }
  return equivalencias.reduce(
    (acc, row) => acc + (valorSubLinhaNaUnidadeNf(row, unidadeNf, fatores, false) ?? 0),
    0,
  );
}

export function EquivalenciaEntradaEditor({
  qtyAlvo,
  unidadeAlvo,
  colunaAlvo,
  equivalencias,
  fatores,
  onChange,
  disabled = false,
  modoComposicaoFisica = false,
  tipoComposicaoFisica = 'BARRA_M',
}: EquivalenciaEntradaEditorProps) {
  const modoPecaKg = modoComposicaoFisica && tipoComposicaoFisica === 'PECA_KG';
  const modoBarraM = modoComposicaoFisica && !modoPecaKg;

  const alvoComp = modoPecaKg
    ? qtyAlvoComposicaoKg(qtyAlvo, unidadeAlvo)
    : modoBarraM
      ? qtyAlvoComposicaoMetros(qtyAlvo, unidadeAlvo, fatores)
      : { metros: qtyAlvo, kg: qtyAlvo, erro: null, hint: null };

  const qtyAlvoMetros = modoBarraM ? (alvoComp as ReturnType<typeof qtyAlvoComposicaoMetros>).metros ?? 0 : 0;
  const qtyAlvoKg = modoPecaKg ? (alvoComp as ReturnType<typeof qtyAlvoComposicaoKg>).kg ?? 0 : 0;

  const totalAlocado = modoPecaKg
    ? totalPesoRealKgComposicao(equivalencias)
    : modoBarraM
      ? totalMetrosComposicao(equivalencias)
      : totalEquivalenciaNaUnidadeNf(equivalencias, unidadeAlvo, fatores, false);

  const totalBarras = modoBarraM ? totalBarrasComposicao(equivalencias) : 0;
  const totalPecas = modoPecaKg ? equivalencias.length : 0;
  const alvoExibicao = modoPecaKg ? qtyAlvoKg : modoBarraM ? qtyAlvoMetros : qtyAlvo;
  const diff = Math.round((totalAlocado - alvoExibicao) * 1000) / 1000;
  const alvoErro = modoPecaKg
    ? (alvoComp as ReturnType<typeof qtyAlvoComposicaoKg>).erro
    : modoBarraM
      ? (alvoComp as ReturnType<typeof qtyAlvoComposicaoMetros>).erro
      : null;
  const alvoHint = modoPecaKg
    ? (alvoComp as ReturnType<typeof qtyAlvoComposicaoKg>).hint
    : modoBarraM
      ? (alvoComp as ReturnType<typeof qtyAlvoComposicaoMetros>).hint
      : null;
  const somaOk = !alvoErro && Math.abs(diff) < 0.001;

  const updateRow = (index: number, patch: Partial<EquivalenciaEntradaConferencia>) => {
    const next = equivalencias.map((row, i) => {
      if (i !== index) return row;
      const merged = { ...row, ...patch };
      if (modoPecaKg) return syncLinhaPecaKg(merged);
      if (modoBarraM) return syncMetrosLinhaComposicao(merged);
      return merged;
    });
    onChange(next);
  };

  const handleBlurCampoComposicao = (
    index: number,
    campo: 'qtd_barras' | 'comprimento_unitario_m',
    value: string,
  ) => {
    const row = equivalencias[index];
    const patch: Partial<EquivalenciaEntradaConferencia> =
      campo === 'qtd_barras'
        ? { qtd_barras: value === '' ? '' : String(parseQtyInt(value) || '') }
        : { comprimento_unitario_m: value };
    updateRow(index, patch);
  };

  const handleBlurCampo = (
    index: number,
    campo: 'metros' | 'barras' | 'peso_kg',
    value: string,
  ) => {
    const row = equivalencias[index];
    const atualizado = { ...row, [campo]: value };
    const sugestoes = sugerirCamposVazios(atualizado, campo, fatores, modoComposicaoFisica);
    updateRow(index, { [campo]: value, ...sugestoes });
  };

  const removeRow = (index: number) => {
    const next = equivalencias
      .filter((_, i) => i !== index)
      .map((row, i) => ({ ...row, ordem: i + 1 }));
    onChange(next);
  };

  const addRow = () => {
    const restante = Math.max(0, Math.round((alvoExibicao - totalAlocado) * 1000) / 1000);
    if (modoPecaKg) {
      const nova = syncLinhaPecaKg({
        ordem: equivalencias.length + 1,
        peso_real_kg: restante > 0 ? formatQty(restante) : '',
        peso_kg: '',
        metros: '',
        barras: '',
        qtd_barras: '',
        comprimento_unitario_m: '',
        peso_por_metro_utilizado: '',
      });
      onChange([...equivalencias, nova]);
      return;
    }
    if (modoBarraM) {
      const padrao = fatores.comprimentoPadraoBarraM;
      let qtd = 1;
      let comp = restante;
      if (padrao && padrao > 0 && restante > padrao) {
        qtd = Math.max(1, Math.floor(restante / padrao));
        comp = Math.round((restante / qtd) * 1000) / 1000;
      }
      const nova = syncMetrosLinhaComposicao({
        ordem: equivalencias.length + 1,
        qtd_barras: qtd > 0 ? String(qtd) : '1',
        comprimento_unitario_m: comp > 0 ? formatQty(comp) : '',
        metros: '',
        barras: '',
        peso_kg: '',
        peso_por_metro_utilizado: '',
      });
      onChange([...equivalencias, nova]);
      return;
    }
    const nova: EquivalenciaEntradaConferencia = {
      ordem: equivalencias.length + 1,
      metros: colunaAlvo === 'metros' ? formatQty(restante > 0 ? restante : 0) : '',
      barras: colunaAlvo === 'barras' ? formatQty(restante > 0 ? restante : 0) : '',
      peso_kg: colunaAlvo === 'peso_kg' ? formatQty(restante > 0 ? restante : 0) : '',
      peso_por_metro_utilizado: '',
    };
    onChange([...equivalencias, nova]);
  };

  return (
    <div className="space-y-2 min-w-[16rem]">
      {(modoBarraM || modoPecaKg) && alvoHint ? (
        <div className="text-[11px] text-muted-foreground rounded px-2 py-1 border border-border bg-muted/30">
          {alvoHint}
        </div>
      ) : null}
      {alvoErro ? (
        <div className="text-[11px] text-destructive-soft-foreground bg-destructive-soft border border-destructive/40 rounded px-2 py-1">
          {alvoErro}
        </div>
      ) : (
        <div
          className={`text-[11px] rounded px-2 py-1 border ${
            somaOk
              ? 'text-success-soft-foreground bg-success-soft border-success/40'
              : 'text-destructive-soft-foreground bg-destructive-soft border-destructive/40'
          }`}
        >
          {modoPecaKg ? (
            <div>
              Qtd. peças: <strong>{totalPecas}</strong>
              {' · '}
              Total KG informado: <strong>{formatQty(totalAlocado)}</strong> / {formatQty(alvoExibicao)} KG
              {!somaOk ? ` · diferença ${diff > 0 ? '+' : ''}${formatQty(diff)} KG` : ''}
            </div>
          ) : modoBarraM ? (
            <div>
              Total barras: <strong>{totalBarras}</strong>
              {' · '}
              Total metros: <strong>{formatQty(totalAlocado)}</strong> / {formatQty(alvoExibicao)} M
              {!somaOk ? ` · diferença ${diff > 0 ? '+' : ''}${formatQty(diff)} M` : ''}
            </div>
          ) : (
            <>
              Total {labelUnidadeNf(unidadeAlvo)}: {formatQty(totalAlocado)} / {formatQty(qtyAlvo)}{' '}
              {unidadeAlvo}
              {!somaOk ? ` (diferença ${diff > 0 ? '+' : ''}${formatQty(diff)})` : ''}
            </>
          )}
        </div>
      )}
      {modoPecaKg && equivalencias.length > 0 ? (
        <div className="text-[10px] text-muted-foreground grid grid-cols-[2.5rem_1fr_4rem_auto] gap-1 px-0.5">
          <span>Peça</span>
          <span>Peso real (KG)</span>
          <span className="text-center">Status</span>
          <span />
        </div>
      ) : null}
      {modoBarraM && equivalencias.length > 0 ? (
        <div className="text-[10px] text-muted-foreground grid grid-cols-[3.5rem_1fr_4.5rem_auto] gap-1 px-0.5">
          <span>Qtd. barras</span>
          <span>Comprimento unit. (M)</span>
          <span className="text-right">Total linha</span>
          <span />
        </div>
      ) : null}
      <div className="space-y-1">
        {equivalencias.map((row, idx) => (
          <div
            key={`equiv-${row.ordem}-${idx}`}
            className={
              modoPecaKg
                ? 'grid grid-cols-[2.5rem_1fr_4rem_auto] gap-1 items-center'
                : modoBarraM
                  ? 'grid grid-cols-[3.5rem_1fr_4.5rem_auto] gap-1 items-center'
                  : 'grid grid-cols-[4rem_4rem_4.5rem_auto] gap-1 items-center'
            }
          >
            {modoPecaKg ? (
              <>
                <span className="text-[10px] text-muted-foreground text-center tabular-nums">{idx + 1}</span>
                <input
                  className="erp-input h-8 text-xs"
                  placeholder="Peso real (KG)"
                  title="Peso real desta peça/chapa em quilogramas"
                  value={row.peso_real_kg ?? row.peso_kg ?? ''}
                  disabled={disabled}
                  onChange={(e) => updateRow(idx, { peso_real_kg: e.target.value, peso_kg: e.target.value })}
                  onBlur={(e) => updateRow(idx, { peso_real_kg: e.target.value, peso_kg: e.target.value })}
                />
                <span
                  className={`text-[10px] text-center ${
                    pesoRealKgLinha(row) > 0 ? 'text-success-soft-foreground' : 'text-muted-foreground'
                  }`}
                >
                  {pesoRealKgLinha(row) > 0 ? 'OK' : '—'}
                </span>
              </>
            ) : modoBarraM ? (
              <>
                <input
                  className="erp-input h-8 text-xs"
                  placeholder="Qtd"
                  title="Quantidade de barras neste grupo"
                  value={row.qtd_barras ?? ''}
                  disabled={disabled}
                  onChange={(e) => updateRow(idx, { qtd_barras: e.target.value })}
                  onBlur={(e) => handleBlurCampoComposicao(idx, 'qtd_barras', e.target.value)}
                />
                <input
                  className="erp-input h-8 text-xs"
                  placeholder="Comprimento unit. (M)"
                  title="Comprimento de cada barra do grupo, em metros"
                  value={row.comprimento_unitario_m ?? ''}
                  disabled={disabled}
                  onChange={(e) => updateRow(idx, { comprimento_unitario_m: e.target.value })}
                  onBlur={(e) => handleBlurCampoComposicao(idx, 'comprimento_unitario_m', e.target.value)}
                />
                <div className="text-[10px] text-muted-foreground text-right pr-1 tabular-nums">
                  {formatQty(totalLinhaComposicaoM(row))} M
                </div>
              </>
            ) : (
              <>
                <input
                  className="erp-input h-8 text-xs"
                  placeholder="M"
                  title="Metros"
                  value={row.metros ?? ''}
                  disabled={disabled}
                  onChange={(e) => updateRow(idx, { metros: e.target.value })}
                  onBlur={(e) => handleBlurCampo(idx, 'metros', e.target.value)}
                />
                <input
                  className="erp-input h-8 text-xs"
                  placeholder="BR"
                  title="Barras"
                  value={row.barras ?? ''}
                  disabled={disabled}
                  onChange={(e) => updateRow(idx, { barras: e.target.value })}
                  onBlur={(e) => handleBlurCampo(idx, 'barras', e.target.value)}
                />
                <input
                  className="erp-input h-8 text-xs"
                  placeholder="kg"
                  title="Peso (kg)"
                  value={row.peso_kg ?? ''}
                  disabled={disabled}
                  onChange={(e) => updateRow(idx, { peso_kg: e.target.value })}
                  onBlur={(e) => handleBlurCampo(idx, 'peso_kg', e.target.value)}
                />
              </>
            )}
            <button
              type="button"
              className="erp-btn-outline h-8 px-2 text-xs"
              disabled={disabled || equivalencias.length <= 1}
              onClick={() => removeRow(idx)}
              title="Remover grupo"
            >
              ✕
            </button>
          </div>
        ))}
      </div>
      {!disabled ? (
        <button type="button" className="text-xs text-primary hover:underline" onClick={addRow}>
          {modoPecaKg
            ? '+ Adicionar peça/chapa'
            : modoBarraM
              ? '+ Adicionar grupo de barras'
              : '+ Adicionar peça/barra'}
        </button>
      ) : null}
    </div>
  );
}

export function colunaAlvoEquivalenciaNf(unidadeNf: string): 'metros' | 'barras' | 'peso_kg' {
  const u = (unidadeNf || '').trim().toUpperCase();
  if (u === 'BR') return 'barras';
  if (u === 'KG' || u === 'TON') return 'peso_kg';
  return 'metros';
}

export function itemUsaEquivalenciaEntrada(it: ItemConferenciaNFeEntradaLike): boolean {
  return Boolean(it.equivalencias && it.equivalencias.length > 0);
}

type ItemConferenciaNFeEntradaLike = {
  equivalencias?: EquivalenciaEntradaConferencia[];
};

export function produtoControlaComposicaoFisica(produto?: {
  controla_composicao_fisica_efetivo?: boolean;
  controla_composicao_fisica?: boolean;
} | null): boolean {
  if (!produto) return false;
  return Boolean(produto.controla_composicao_fisica_efetivo ?? produto.controla_composicao_fisica);
}

type ItemComposicaoFisicaLike = {
  controla_composicao_fisica_efetivo?: boolean;
  tipo_composicao_fisica_efetivo?: string;
  produto_id?: number | null;
  snapshot_produto?: {
    controla_composicao_fisica_efetivo?: boolean;
    tipo_composicao_fisica_efetivo?: string;
  } | null;
};

/** Preferência: flag do item (API conferência) → snapshot → cache do produto. */
export function itemControlaComposicaoFisica(
  item: ItemComposicaoFisicaLike,
  produto?: {
    controla_composicao_fisica_efetivo?: boolean;
    controla_composicao_fisica?: boolean;
  } | null,
): boolean {
  if (item.controla_composicao_fisica_efetivo !== undefined) {
    return Boolean(item.controla_composicao_fisica_efetivo);
  }
  if (item.snapshot_produto?.controla_composicao_fisica_efetivo !== undefined) {
    return Boolean(item.snapshot_produto.controla_composicao_fisica_efetivo);
  }
  return produtoControlaComposicaoFisica(produto);
}

/** BARRA_M (tubo em metros) ou PECA_KG (chapa/peça em kg). */
export function itemTipoComposicaoFisica(
  item: ItemComposicaoFisicaLike,
  produto?: {
    tipo_composicao_fisica_efetivo?: string;
    tipo_composicao_fisica?: string;
  } | null,
): 'BARRA_M' | 'PECA_KG' {
  const raw =
    item.tipo_composicao_fisica_efetivo ??
    item.snapshot_produto?.tipo_composicao_fisica_efetivo ??
    produto?.tipo_composicao_fisica_efetivo ??
    produto?.tipo_composicao_fisica;
  return raw === 'PECA_KG' ? 'PECA_KG' : 'BARRA_M';
}

export function criarEquivalenciasIniciais(
  qtyAlvo: number,
  colunaAlvo: 'metros' | 'barras' | 'peso_kg',
  opts?: {
    modoComposicaoFisica?: boolean;
    tipoComposicaoFisica?: 'BARRA_M' | 'PECA_KG';
    comprimentoPadraoBarraM?: number | null;
    unidadeNf?: string;
    fatores?: FatoresEquivalenciaEntrada;
  },
): EquivalenciaEntradaConferencia[] {
  if (opts?.modoComposicaoFisica && opts.tipoComposicaoFisica === 'PECA_KG') {
    return [
      syncLinhaPecaKg({
        ordem: 1,
        peso_real_kg: '',
        peso_kg: '',
        metros: '',
        barras: '',
        qtd_barras: '',
        comprimento_unitario_m: '',
        peso_por_metro_utilizado: '',
      }),
    ];
  }
  if (opts?.modoComposicaoFisica) {
    const fatores = opts.fatores ?? { pesoPorMetroKg: null, comprimentoPadraoBarraM: opts.comprimentoPadraoBarraM ?? null };
    const alvo = qtyAlvoComposicaoMetros(qtyAlvo, opts.unidadeNf || 'M', fatores);
    const metrosAlvo = alvo.metros ?? qtyAlvo;
    const padrao = opts.comprimentoPadraoBarraM ?? null;
    if (padrao && padrao > 0 && metrosAlvo > padrao) {
      const qtd = Math.max(1, Math.floor(metrosAlvo / padrao));
      const comp = Math.round((metrosAlvo / qtd) * 1000) / 1000;
      return [
        syncMetrosLinhaComposicao({
          ordem: 1,
          qtd_barras: String(qtd),
          comprimento_unitario_m: formatQty(comp),
          metros: formatQty(metrosAlvo),
          barras: '',
          peso_kg: '',
          peso_por_metro_utilizado: '',
        }),
      ];
    }
    return [
      syncMetrosLinhaComposicao({
        ordem: 1,
        qtd_barras: '1',
        comprimento_unitario_m: formatQty(metrosAlvo),
        metros: formatQty(metrosAlvo),
        barras: '',
        peso_kg: '',
        peso_por_metro_utilizado: '',
      }),
    ];
  }
  const half = Math.floor((qtyAlvo * 1000) / 2) / 1000;
  const rest = Math.round((qtyAlvo - half) * 1000) / 1000;
  const mk = (q: number, ordem: number): EquivalenciaEntradaConferencia => ({
    ordem,
    metros: colunaAlvo === 'metros' ? formatQty(q) : '',
    barras: colunaAlvo === 'barras' ? formatQty(q) : '',
    peso_kg: colunaAlvo === 'peso_kg' ? formatQty(q) : '',
    peso_por_metro_utilizado: '',
  });
  return [mk(half, 1), mk(rest, 2)];
}

export function fatoresEquivalenciaDoProduto(produto?: {
  peso_por_metro_kg_efetivo?: number | null;
  peso_por_metro_kg?: number | null;
  comprimento_padrao_barra_m_efetivo?: number | null;
  comprimento_padrao_barra_m?: number | null;
} | null): FatoresEquivalenciaEntrada {
  if (!produto) {
    return { pesoPorMetroKg: null, comprimentoPadraoBarraM: null };
  }
  const ppm = produto.peso_por_metro_kg_efetivo ?? produto.peso_por_metro_kg ?? null;
  const comp = produto.comprimento_padrao_barra_m_efetivo ?? produto.comprimento_padrao_barra_m ?? null;
  return {
    pesoPorMetroKg: ppm != null ? Number(ppm) : null,
    comprimentoPadraoBarraM: comp != null ? Number(comp) : null,
  };
}

export function mapItemPayloadEquivalencia(
  it: ItemConferenciaNFeEntradaLike & {
    id: number;
    produto_id?: number | null;
    item_pedido_compra_id?: number | null;
    corrida?: string;
    lote?: string;
    corridas_split?: unknown[];
    status: string;
    motivo_ignorado?: string;
    observacao?: string;
  },
) {
  const base = {
    id: it.id,
    produto_id: it.produto_id ?? null,
    item_pedido_compra_id: it.item_pedido_compra_id ?? null,
    status: it.status,
    motivo_ignorado: it.motivo_ignorado ?? '',
    observacao: it.observacao ?? '',
    corrida: it.corrida ?? '',
    lote: it.lote ?? '',
    corridas_split: it.corridas_split ?? [],
  };
  if (itemUsaEquivalenciaEntrada(it)) {
    return {
      ...base,
      equivalencias: (it.equivalencias || []).map((row, idx) => ({
        ordem: row.ordem || idx + 1,
        qtd_barras: row.qtd_barras ?? '',
        comprimento_unitario_m: row.comprimento_unitario_m ?? '',
        metros: row.metros ?? '',
        barras: row.barras ?? '',
        peso_kg: row.peso_real_kg ?? row.peso_kg ?? '',
        peso_por_metro_utilizado: row.peso_por_metro_utilizado ?? '',
      })),
    };
  }
  return {
    ...base,
    equivalencias: [],
  };
}

export function mapItemPayloadConferencia(
  it: Parameters<typeof mapItemPayloadEquivalencia>[0] & Parameters<typeof mapItemPayloadCorrida>[0],
) {
  return mapItemPayloadEquivalencia(mapItemPayloadCorrida(it));
}
