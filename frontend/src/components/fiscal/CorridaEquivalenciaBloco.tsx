import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowRightLeft,
  Check,
  Puzzle,
  Scissors,
  Trash2,
} from 'lucide-react';

import { Modal } from '@/components/Modal';
import {
  CorridaSplitEditor,
  criarSplitsIniciais,
  itemUsaSplitCorrida,
  qtyAlvoItemConferencia,
} from '@/components/fiscal/CorridaSplitEditor';
import {
  EquivalenciaEntradaEditor,
  colunaAlvoEquivalenciaNf,
  criarEquivalenciasIniciais,
  fatoresEquivalenciaDoProduto,
  itemControlaComposicaoFisica,
  itemTipoComposicaoFisica,
  itemUsaEquivalenciaEntrada,
  totalBarrasComposicao,
  totalMetrosComposicao,
  totalPesoRealKgComposicao,
} from '@/components/fiscal/EquivalenciaEntradaEditor';
import { formatMoneyBRL } from '@/lib/numberFields';
import { normalizeOperationalInput } from '@/lib/textNormalize';
import type {
  CorridaSplitConferencia,
  EquivalenciaEntradaConferencia,
  ItemConferenciaNFeEntrada,
  Produto,
} from '@/types';

export const UNIDADES_PADRAO_CODIGOS = [
  'UN',
  'PC',
  'KG',
  'G',
  'M',
  'MM',
  'M2',
  'M3',
  'BR',
  'CX',
  'PCT',
  'DZ',
  'FD',
  'L',
  'ML',
  'GF',
  'TON',
  'JG',
  'KT',
  'RL',
] as const;

export type TipoUnidade = 'CONTINUA' | 'DISCRETA';

export const UNIDADES_CONTINUAS: ReadonlySet<string> = new Set([
  'M',
  'MM',
  'KG',
  'G',
  'TON',
  'L',
  'ML',
  'M2',
  'M3',
]);

export const UNIDADES_DISCRETAS: ReadonlySet<string> = new Set([
  'UN',
  'PC',
  'BR',
  'CX',
  'PCT',
  'DZ',
  'JG',
  'KT',
  'GF',
  'RL',
]);

export function classificarTipoUnidade(codigo: string): TipoUnidade {
  const u = (codigo || '').trim().toUpperCase();
  if (UNIDADES_CONTINUAS.has(u)) return 'CONTINUA';
  return 'DISCRETA';
}

export type OperacaoConversao = 'dividir' | 'multiplicar';

type MetaUnidadeNatural = {
  sing: string;
  plur: string;
  feminino: boolean;
};

const DICIONARIO_UNIDADES_NATURAIS: Record<string, MetaUnidadeNatural> = {
  M: { sing: 'Metro', plur: 'Metros', feminino: false },
  MM: { sing: 'Milímetro', plur: 'Milímetros', feminino: false },
  M2: { sing: 'Metro Quadrado', plur: 'Metros Quadrados', feminino: false },
  M3: { sing: 'Metro Cúbico', plur: 'Metros Cúbicos', feminino: false },
  KG: { sing: 'Quilo', plur: 'Quilos', feminino: false },
  G: { sing: 'Grama', plur: 'Gramas', feminino: false },
  TON: { sing: 'Tonelada', plur: 'Toneladas', feminino: true },
  BR: { sing: 'Barra', plur: 'Barras', feminino: true },
  PC: { sing: 'Peça', plur: 'Peças', feminino: true },
  UN: { sing: 'Unidade', plur: 'Unidades', feminino: true },
  CX: { sing: 'Caixa', plur: 'Caixas', feminino: true },
  PCT: { sing: 'Pacote', plur: 'Pacotes', feminino: false },
  DZ: { sing: 'Dúzia', plur: 'Dúzias', feminino: true },
  FD: { sing: 'Fardo', plur: 'Fardos', feminino: false },
  L: { sing: 'Litro', plur: 'Litros', feminino: false },
  ML: { sing: 'Mililitro', plur: 'Mililitros', feminino: false },
  GF: { sing: 'Garrafa', plur: 'Garrafas', feminino: true },
  JG: { sing: 'Jogo', plur: 'Jogos', feminino: false },
  KT: { sing: 'Kit', plur: 'Kits', feminino: false },
  RL: { sing: 'Rolo', plur: 'Rolos', feminino: false },
};

export function metaUnidadeNatural(codigo: string): MetaUnidadeNatural {
  const u = (codigo || '').trim().toUpperCase();
  return DICIONARIO_UNIDADES_NATURAIS[u] ?? { sing: u || 'Unidade', plur: u || 'Unidades', feminino: true };
}

export function montarPerguntaFatorConversao(
  unidadeOrigem: string,
  unidadeDestino: string,
  operacao: OperacaoConversao,
): string {
  const uOrig = (unidadeOrigem || '').trim().toUpperCase() || 'UN';
  const uDest = (unidadeDestino || '').trim().toUpperCase() || 'UN';
  const orig = metaUnidadeNatural(uOrig);
  const dest = metaUnidadeNatural(uDest);
  const tipoOrig = classificarTipoUnidade(uOrig);
  const tipoDest = classificarTipoUnidade(uDest);

  if (operacao === 'multiplicar') {
    const pron = dest.feminino ? 'quantas' : 'quantos';
    if (tipoOrig === 'DISCRETA' && tipoDest === 'CONTINUA') {
      return `Cada ${orig.sing} (${uOrig}) rende ${pron} ${dest.plur} (${uDest})?`;
    }
    return `Cada ${orig.sing} (${uOrig}) contém ${pron} ${dest.plur} (${uDest})?`;
  }
  const pron = orig.feminino ? 'quantas' : 'quantos';
  return `Cada ${dest.sing} (${uDest}) tem ${pron} ${orig.plur} (${uOrig})?`;
}

function fmtNumeroLimpo(n: number): string {
  if (!Number.isFinite(n)) return '0';
  if (Math.abs(n - Math.round(n)) < 1e-6) return String(Math.round(n));
  return Number(n.toFixed(2)).toString();
}

export function montarExemploContaConversao({
  qtdNf,
  fator,
  unidadeOrigem,
  unidadeDestino,
  operacao,
  qtdEstoque,
}: {
  qtdNf: number;
  fator: number;
  unidadeOrigem: string;
  unidadeDestino: string;
  operacao: OperacaoConversao;
  qtdEstoque: number | null;
}): string {
  const uOrig = (unidadeOrigem || '').trim().toUpperCase() || 'UN';
  const uDest = (unidadeDestino || '').trim().toUpperCase() || 'UN';
  const orig = metaUnidadeNatural(uOrig);
  const dest = metaUnidadeNatural(uDest);

  if (qtdNf > 0 && fator > 0 && qtdEstoque != null) {
    const rotuloRes = Math.abs(qtdEstoque - 1) < 1e-6 ? dest.sing : dest.plur;
    if (operacao === 'multiplicar') {
      return `Ex: ${fmtNumeroLimpo(qtdNf)} ${uOrig} × ${fmtNumeroLimpo(fator)} ${uDest}/${orig.sing} = ${fmtNumeroLimpo(qtdEstoque)} ${rotuloRes}`;
    }
    return `Ex: ${fmtNumeroLimpo(qtdNf)} ${uOrig} ÷ ${fmtNumeroLimpo(fator)} ${uOrig}/${dest.sing} = ${fmtNumeroLimpo(qtdEstoque)} ${rotuloRes}`;
  }

  if (operacao === 'multiplicar') {
    const qEx = qtdNf > 0 ? qtdNf : 10;
    const fEx = 12;
    return `Ex: ${fmtNumeroLimpo(qEx)} ${uOrig} × ${fEx} ${uDest}/${orig.sing} = ${fmtNumeroLimpo(qEx * fEx)} ${dest.plur}`;
  }
  const qEx = qtdNf > 0 ? qtdNf : 60;
  const fEx = 6;
  return `Ex: ${fmtNumeroLimpo(qEx)} ${uOrig} ÷ ${fEx} ${uOrig}/${dest.sing} = ${fmtNumeroLimpo(qEx / fEx)} ${dest.plur}`;
}

export function detectarResultadoDesproporcional({
  qtdNf,
  qtdEstoque,
  temCadastroPrevio,
  unidadeOrigem,
  unidadeDestino,
}: {
  qtdNf: number;
  qtdEstoque: number | null;
  temCadastroPrevio: boolean;
  unidadeOrigem: string;
  unidadeDestino: string;
}): boolean {
  if (temCadastroPrevio || qtdEstoque == null || qtdNf <= 0 || qtdEstoque <= 0) return false;
  const uOrig = (unidadeOrigem || '').trim().toUpperCase();
  const uDest = (unidadeDestino || '').trim().toUpperCase();
  if (fatorMetricoPadrao(uOrig, uDest) != null) return false;
  const ratio = qtdEstoque / qtdNf;
  return ratio >= 100 || ratio <= 0.01;
}

const FATORES_METRICOS_CONTINUA: Record<string, { operacao: OperacaoConversao; fator: number }> = {
  'TON->KG': { operacao: 'multiplicar', fator: 1000 },
  'KG->G': { operacao: 'multiplicar', fator: 1000 },
  'L->ML': { operacao: 'multiplicar', fator: 1000 },
  'M->MM': { operacao: 'multiplicar', fator: 1000 },
  'KG->TON': { operacao: 'dividir', fator: 1000 },
  'G->KG': { operacao: 'dividir', fator: 1000 },
  'ML->L': { operacao: 'dividir', fator: 1000 },
  'MM->M': { operacao: 'dividir', fator: 1000 },
};

export function fatorMetricoPadrao(
  unidadeOrigem: string,
  unidadeDestino: string,
): { operacao: OperacaoConversao; fator: number } | null {
  const uOrig = (unidadeOrigem || '').trim().toUpperCase();
  const uDest = (unidadeDestino || '').trim().toUpperCase();
  return FATORES_METRICOS_CONTINUA[`${uOrig}->${uDest}`] ?? null;
}

export function detectarOperacaoConversao(
  unidadeOrigem: string,
  unidadeDestino: string,
): OperacaoConversao {
  const uOrig = (unidadeOrigem || '').trim().toUpperCase();
  const uDest = (unidadeDestino || '').trim().toUpperCase();
  if (!uOrig || !uDest || uOrig === uDest) return 'dividir';

  const tipoOrig = classificarTipoUnidade(uOrig);
  const tipoDest = classificarTipoUnidade(uDest);

  // CONTÍNUA → DISCRETA (ex.: M→BR, KG→PC, L→GF): DIVIDIR
  if (tipoOrig === 'CONTINUA' && tipoDest === 'DISCRETA') {
    return 'dividir';
  }
  // DISCRETA → DISCRETA (ex.: CX→UN, PCT→PC): MULTIPLICAR
  if (tipoOrig === 'DISCRETA' && tipoDest === 'DISCRETA') {
    return 'multiplicar';
  }
  // DISCRETA → CONTÍNUA (ex.: BR→M, PC→KG): MULTIPLICAR
  if (tipoOrig === 'DISCRETA' && tipoDest === 'CONTINUA') {
    return 'multiplicar';
  }
  // CONTÍNUA → CONTÍNUA (ex.: TON→KG, L→ML): MULTIPLICAR (ou inverso métrico)
  const metrico = fatorMetricoPadrao(uOrig, uDest);
  if (metrico) return metrico.operacao;
  return 'multiplicar';
}

export function montarCodigosUnidades(
  item: ItemConferenciaNFeEntrada,
  produto?: Produto | null,
): string[] {
  const set = new Set<string>();
  const extras = [
    item.unidade_nf,
    item.unidade_estoque_calculada,
    produto?.unidade_estoque_efetiva,
    produto?.unidade_estoque,
    produto?.unidade,
  ];
  for (const raw of extras) {
    const code = (raw || '').trim().toUpperCase();
    if (code) set.add(code);
  }
  for (const code of UNIDADES_PADRAO_CODIGOS) {
    set.add(code);
  }
  return Array.from(set);
}

export type ResultadoConversaoUnidade = {
  valido: boolean;
  operacao: OperacaoConversao;
  qtdExata: number | null;
  qtdArredondada: number | null;
  fracionaria: boolean;
  erro?: string;
};

export type CampoDerivadoConversao = 'estoque' | 'fator' | 'nf';

export const UNIDADES_INTEIRAS_ESTRITAS: ReadonlySet<string> = new Set(['BR', 'PC', 'UN']);

export function unidadeExigeInteiro(codigo: string): boolean {
  return UNIDADES_INTEIRAS_ESTRITAS.has((codigo || '').trim().toUpperCase());
}

export function formatarFator4Casas(valor: number): string {
  if (!Number.isFinite(valor) || valor <= 0) return '';
  return Number(valor.toFixed(4)).toString();
}

export type ResultadoConversaoBidirecional = {
  valido: boolean;
  operacao: OperacaoConversao;
  campoDerivado: CampoDerivadoConversao;
  qtdNf: number | null;
  fator: number | null;
  fatorFormatado: string;
  qtdEstoque: number | null;
  estoqueFracionario: boolean;
  fatorFechaExato: boolean;
  erro?: string;
};

export function resolverConversaoBidirecional({
  qtdNf,
  fator,
  qtdEstoque,
  operacao,
  campoDerivado,
}: {
  qtdNf: number;
  fator: number;
  qtdEstoque: number;
  operacao: OperacaoConversao;
  campoDerivado: CampoDerivadoConversao;
}): ResultadoConversaoBidirecional {
  const baseInvalido = (erro?: string): ResultadoConversaoBidirecional => ({
    valido: false,
    operacao,
    campoDerivado,
    qtdNf: qtdNf > 0 ? qtdNf : null,
    fator: fator > 0 ? fator : null,
    fatorFormatado: fator > 0 ? formatarFator4Casas(fator) : '',
    qtdEstoque: qtdEstoque > 0 ? qtdEstoque : null,
    estoqueFracionario: false,
    fatorFechaExato: true,
    erro,
  });

  if (campoDerivado === 'estoque') {
    if (!Number.isFinite(qtdNf) || qtdNf <= 0) return baseInvalido();
    if (!Number.isFinite(fator) || fator <= 0) {
      return baseInvalido(
        operacao === 'dividir'
          ? 'Fator deve ser maior que zero (evita divisão por zero).'
          : 'Fator deve ser maior que zero.',
      );
    }
    const est = operacao === 'multiplicar' ? qtdNf * fator : qtdNf / fator;
    const estArred = Math.round(est);
    const fracionaria = Math.abs(est - estArred) > 1e-6;
    return {
      valido: true,
      operacao,
      campoDerivado,
      qtdNf,
      fator,
      fatorFormatado: formatarFator4Casas(fator),
      qtdEstoque: est,
      estoqueFracionario: fracionaria,
      fatorFechaExato: true,
    };
  }

  if (campoDerivado === 'fator') {
    if (!Number.isFinite(qtdNf) || qtdNf <= 0 || !Number.isFinite(qtdEstoque) || qtdEstoque <= 0) {
      return baseInvalido();
    }
    const fatorExato = operacao === 'multiplicar' ? qtdEstoque / qtdNf : qtdNf / qtdEstoque;
    const fatorArred4 = Number(fatorExato.toFixed(4));
    const nfReconstruida =
      operacao === 'multiplicar'
        ? fatorArred4 > 0
          ? qtdEstoque / fatorArred4
          : 0
        : qtdEstoque * fatorArred4;
    const fatorFechaExato = Math.abs(nfReconstruida - qtdNf) <= 0.001;
    const estFracionario = Math.abs(qtdEstoque - Math.round(qtdEstoque)) > 1e-6;
    return {
      valido: true,
      operacao,
      campoDerivado,
      qtdNf,
      fator: fatorArred4,
      fatorFormatado: formatarFator4Casas(fatorArred4),
      qtdEstoque,
      estoqueFracionario: estFracionario,
      fatorFechaExato,
    };
  }

  // campoDerivado === 'nf' (Fator + Estoque → NF derivada)
  if (!Number.isFinite(fator) || fator <= 0 || !Number.isFinite(qtdEstoque) || qtdEstoque <= 0) {
    return baseInvalido();
  }
  const nfDerivada = operacao === 'multiplicar' ? qtdEstoque / fator : qtdEstoque * fator;
  const estFracionario = Math.abs(qtdEstoque - Math.round(qtdEstoque)) > 1e-6;
  return {
    valido: true,
    operacao,
    campoDerivado,
    qtdNf: nfDerivada,
    fator,
    fatorFormatado: formatarFator4Casas(fator),
    qtdEstoque,
    estoqueFracionario: estFracionario,
    fatorFechaExato: true,
  };
}

export function calcularConversaoUnidadeCompraEstoque(
  qtdNf: number,
  fatorConversao: number,
  operacao: OperacaoConversao = 'dividir',
): ResultadoConversaoUnidade {
  if (!Number.isFinite(qtdNf) || qtdNf <= 0) {
    return { valido: false, operacao, qtdExata: null, qtdArredondada: null, fracionaria: false };
  }
  if (!Number.isFinite(fatorConversao) || fatorConversao <= 0) {
    return {
      valido: false,
      operacao,
      qtdExata: null,
      qtdArredondada: null,
      fracionaria: false,
      erro: operacao === 'dividir' ? 'Fator deve ser maior que zero (evita divisão por zero).' : 'Fator deve ser maior que zero.',
    };
  }
  const qtdExata = operacao === 'multiplicar' ? qtdNf * fatorConversao : qtdNf / fatorConversao;
  const qtdArredondada = Math.round(qtdExata);
  const fracionaria = Math.abs(qtdExata - qtdArredondada) > 1e-6;
  return {
    valido: true,
    operacao,
    qtdExata,
    qtdArredondada,
    fracionaria,
  };
}

export function sugerirFatorConversaoProduto(
  unidadeCompra: string,
  unidadeEstoque: string,
  produto?: Produto | null,
): { fator: number | null; operacao: OperacaoConversao; origem: string | null } {
  const uCompra = (unidadeCompra || '').trim().toUpperCase();
  const uEst = (unidadeEstoque || '').trim().toUpperCase();
  const opPadrao = detectarOperacaoConversao(uCompra, uEst);
  const metrico = fatorMetricoPadrao(uCompra, uEst);
  if (metrico) {
    return {
      fator: metrico.fator,
      operacao: metrico.operacao,
      origem: 'Fator métrico padrão',
    };
  }
  if (!produto) return { fator: null, operacao: opPadrao, origem: null };

  const compPadraoRaw = produto.comprimento_padrao_barra_m_efetivo ?? produto.comprimento_padrao_barra_m ?? null;
  const pesoPorMetroRaw = produto.peso_por_metro_kg_efetivo ?? produto.peso_por_metro_kg ?? null;
  const compPadrao = compPadraoRaw != null && Number(compPadraoRaw) > 0 ? Number(compPadraoRaw) : null;
  const pesoPorMetro = pesoPorMetroRaw != null && Number(pesoPorMetroRaw) > 0 ? Number(pesoPorMetroRaw) : null;

  if (uCompra === 'M' && uEst === 'BR' && compPadrao) {
    return { fator: compPadrao, operacao: 'dividir', origem: 'Preenchido pelo cadastro técnico' };
  }
  if (uCompra === 'BR' && uEst === 'M' && compPadrao) {
    return { fator: compPadrao, operacao: 'multiplicar', origem: 'Preenchido pelo cadastro técnico' };
  }
  if (uCompra === 'KG' && uEst === 'M' && pesoPorMetro) {
    return { fator: pesoPorMetro, operacao: 'dividir', origem: 'Preenchido pelo cadastro técnico' };
  }
  if (uCompra === 'M' && uEst === 'KG' && pesoPorMetro) {
    return { fator: pesoPorMetro, operacao: 'multiplicar', origem: 'Preenchido pelo cadastro técnico' };
  }
  if (uCompra === 'KG' && uEst === 'BR' && pesoPorMetro && compPadrao) {
    return {
      fator: Math.round(pesoPorMetro * compPadrao * 1000) / 1000,
      operacao: 'dividir',
      origem: 'Preenchido pelo cadastro técnico',
    };
  }
  if (compPadrao && (uCompra === 'M' || uEst === 'BR')) {
    return { fator: compPadrao, operacao: opPadrao, origem: 'Preenchido pelo cadastro técnico' };
  }
  if (pesoPorMetro && (uCompra === 'KG' || uEst === 'KG')) {
    return { fator: pesoPorMetro, operacao: opPadrao, origem: 'Preenchido pelo cadastro técnico' };
  }
  return { fator: null, operacao: opPadrao, origem: null };
}

export type PendenciaDetalhamentoEstoque = {
  equivalenciaObrigatoriaFaltando: boolean;
  divisaoInconsistente: boolean;
  temPendenciaCritica: boolean;
  motivos: string[];
};

function parseQtyNum(value: string | number | undefined | null): number {
  if (value == null || value === '') return 0;
  const n = Number(String(value).replace(',', '.'));
  return Number.isFinite(n) ? n : 0;
}

export function calcularPendenciasEstoqueItem(
  item: ItemConferenciaNFeEntrada,
  produto?: Produto | null,
): PendenciaDetalhamentoEstoque {
  if (item.status === 'IGNORADO') {
    return {
      equivalenciaObrigatoriaFaltando: false,
      divisaoInconsistente: false,
      temPendenciaCritica: false,
      motivos: [],
    };
  }

  const motivos: string[] = [];
  const usaEquiv = itemUsaEquivalenciaEntrada(item);
  const controlaComp = itemControlaComposicaoFisica(item, produto);
  const mensagensEleg = item.elegibilidade_estoque?.mensagens ?? [];
  const mensagemExigeEquiv = mensagensEleg.some((m) =>
    /composi[çc][aã]o|equival[êe]ncia/i.test(m),
  );

  const equivalenciaObrigatoriaFaltando = !usaEquiv && (controlaComp || mensagemExigeEquiv);
  if (equivalenciaObrigatoriaFaltando) {
    motivos.push(
      controlaComp
        ? 'Composição física obrigatória ainda não informada'
        : 'Equivalência pendente para liberação do estoque',
    );
  }

  let divisaoInconsistente = false;
  if (itemUsaSplitCorrida(item)) {
    const qtyAlvo = qtyAlvoItemConferencia(item);
    const totalAlocado = (item.corridas_split ?? []).reduce(
      (acc, row) => acc + parseQtyNum(row.quantidade),
      0,
    );
    if (Math.abs(totalAlocado - qtyAlvo) >= 0.001) {
      divisaoInconsistente = true;
      motivos.push('Soma das divisões de corrida difere da quantidade do item');
    }
  }

  return {
    equivalenciaObrigatoriaFaltando,
    divisaoInconsistente,
    temPendenciaCritica: equivalenciaObrigatoriaFaltando || divisaoInconsistente,
    motivos,
  };
}

export function resumoEquivalenciaCurto(
  item: ItemConferenciaNFeEntrada,
  produto?: Produto | null,
): string {
  const rows = item.equivalencias ?? [];
  if (rows.length === 0) return '';

  const modoComp = itemControlaComposicaoFisica(item, produto);
  const tipoComp = itemTipoComposicaoFisica(item, produto);

  if (modoComp && tipoComp === 'PECA_KG') {
    const kg = totalPesoRealKgComposicao(rows);
    const qtd = rows.length;
    return kg > 0
      ? `${kg.toFixed(2)} kg · ${qtd} ${qtd === 1 ? 'peça' : 'peças'}`
      : `${qtd} ${qtd === 1 ? 'peça' : 'peças'}`;
  }

  if (modoComp) {
    const barras = totalBarrasComposicao(rows);
    const metros = totalMetrosComposicao(rows);
    if (rows.length === 1) {
      const comp = parseQtyNum(rows[0].comprimento_unitario_m);
      if (barras > 0 && comp > 0) {
        return `${barras}× ${comp.toFixed(2)}m (${metros.toFixed(2)}m)`;
      }
    }
    if (barras > 0 && metros > 0) {
      return `${metros.toFixed(2)}m (${barras} ${barras === 1 ? 'barra' : 'barras'})`;
    }
    if (metros > 0) return `${metros.toFixed(2)}m`;
  }

  const metros = rows.reduce((acc, r) => acc + parseQtyNum(r.metros), 0);
  const barras = rows.reduce((acc, r) => acc + parseQtyNum(r.barras || r.qtd_barras), 0);
  const peso = rows.reduce((acc, r) => acc + parseQtyNum(r.peso_real_kg ?? r.peso_kg), 0);
  const partes: string[] = [];
  if (metros > 0) partes.push(`${metros.toFixed(2)}m`);
  if (barras > 0) partes.push(`${barras.toFixed(0)} br`);
  if (peso > 0) partes.push(`${peso.toFixed(2)} kg`);
  if (partes.length > 0) return partes.join(' · ');
  return `${rows.length} ${rows.length === 1 ? 'linha' : 'linhas'}`;
}

export type CorridaEquivalenciaBlocoProps = {
  item: ItemConferenciaNFeEntrada;
  produto?: Produto | null;
  disabled?: boolean;
  onChangeCorrida: (corrida: string) => void;
  onChangeLote: (lote: string) => void;
  onSaveSplits: (splits: CorridaSplitConferencia[]) => void;
  onSaveEquivalencias: (equivalencias: EquivalenciaEntradaConferencia[]) => void;
};

export function CorridaEquivalenciaBloco({
  item,
  produto = null,
  disabled = false,
  onChangeCorrida,
  onChangeLote,
  onSaveSplits,
  onSaveEquivalencias,
}: CorridaEquivalenciaBlocoProps) {
  const [modalSplitAberto, setModalSplitAberto] = useState(false);
  const [draftSplits, setDraftSplits] = useState<CorridaSplitConferencia[]>([]);
  const [modalEquivAberto, setModalEquivAberto] = useState(false);
  const [draftEquivalencias, setDraftEquivalencias] = useState<EquivalenciaEntradaConferencia[]>([]);
  const [modoManualAvancado, setModoManualAvancado] = useState(false);
  // Spec E V4.11 — Conversor Universal Bidirecional (NF ↔ Fator ↔ Estoque)
  const [convQtdNf, setConvQtdNf] = useState('');
  const [convUnidadeNf, setConvUnidadeNf] = useState('PC');
  const [convFator, setConvFator] = useState('');
  const [convQtdEstoque, setConvQtdEstoque] = useState('');
  const [convUnidadeEstoque, setConvUnidadeEstoque] = useState('UN');
  const [convOperacao, setConvOperacao] = useState<OperacaoConversao>('dividir');
  const [convCampoDerivado, setConvCampoDerivado] = useState<CampoDerivadoConversao>('estoque');
  const [convOrigemFator, setConvOrigemFator] = useState<string | null>(null);
  const [editandoEstoqueManual, setEditandoEstoqueManual] = useState(false);

  const codigosUnidades = useMemo(
    () => montarCodigosUnidades(item, produto),
    [item, produto],
  );

  const usaSplit = itemUsaSplitCorrida(item);
  const usaEquiv = itemUsaEquivalenciaEntrada(item);
  const modoComp = itemControlaComposicaoFisica(item, produto);
  const tipoComp = itemTipoComposicaoFisica(item, produto);
  const fatores = useMemo(() => fatoresEquivalenciaDoProduto(produto), [produto]);
  const qtyAlvo = qtyAlvoItemConferencia(item);
  const unidadeEstoque =
    item.unidade_estoque_calculada ||
    produto?.unidade_estoque_efetiva ||
    item.unidade_nf ||
    'UN';
  const pendencias = useMemo(() => calcularPendenciasEstoqueItem(item, produto), [item, produto]);
  const resumoEquiv = useMemo(() => resumoEquivalenciaCurto(item, produto), [item, produto]);

  // Mantém drafts sincronizados se o item mudar com o modal fechado
  useEffect(() => {
    if (!modalSplitAberto) {
      setDraftSplits(item.corridas_split ?? []);
    }
  }, [item.corridas_split, modalSplitAberto]);

  useEffect(() => {
    if (!modalEquivAberto) {
      setDraftEquivalencias(item.equivalencias ?? []);
    }
  }, [item.equivalencias, modalEquivAberto]);

  if (item.status === 'IGNORADO') {
    return (
      <div>
        <h4 className="mb-1 text-xs font-medium">Corrida / Lote</h4>
        <span className="text-xs text-muted-foreground">—</span>
      </div>
    );
  }

  const abrirModalSplit = () => {
    if (usaSplit) {
      setDraftSplits((item.corridas_split ?? []).map((s) => ({ ...s })));
    } else {
      setDraftSplits(criarSplitsIniciais(qtyAlvo));
    }
    setModalSplitAberto(true);
  };

  const abrirModalEquiv = () => {
    if (usaEquiv) {
      setDraftEquivalencias((item.equivalencias ?? []).map((e) => ({ ...e })));
    } else {
      const col = colunaAlvoEquivalenciaNf(item.unidade_nf);
      setDraftEquivalencias(
        criarEquivalenciasIniciais(Number(item.quantidade_nf || 0), col, {
          modoComposicaoFisica: modoComp,
          tipoComposicaoFisica: tipoComp,
          comprimentoPadraoBarraM: fatores.comprimentoPadraoBarraM,
          unidadeNf: item.unidade_nf,
          fatores,
        }),
      );
    }

    const uNfInicial = (item.unidade_nf || 'UN').trim().toUpperCase();
    const uEstInicial = (
      produto?.unidade_estoque_efetiva ||
      produto?.unidade_estoque ||
      item.unidade_estoque_calculada ||
      produto?.unidade ||
      uNfInicial ||
      'UN'
    )
      .trim()
      .toUpperCase();

    setConvQtdNf(Number(item.quantidade_nf || 0) > 0 ? String(Number(item.quantidade_nf)) : '');
    setConvUnidadeNf(uNfInicial);
    setConvUnidadeEstoque(uEstInicial);
    const sugestao = sugerirFatorConversaoProduto(uNfInicial, uEstInicial, produto);
    setConvOperacao(sugestao.operacao);
    setConvFator(sugestao.fator != null ? String(sugestao.fator) : '');
    setConvQtdEstoque('');
    setConvCampoDerivado('estoque');
    setEditandoEstoqueManual(false);
    setConvOrigemFator(sugestao.origem);
    setModoManualAvancado(false);
    setModalEquivAberto(true);
  };

  const convQtdNfInputNum = parseQtyNum(convQtdNf);
  const convFatorInputNum = parseQtyNum(convFator);
  const convQtdEstoqueInputNum = parseQtyNum(convQtdEstoque);
  const operacaoPadraoPar = detectarOperacaoConversao(convUnidadeNf, convUnidadeEstoque);
  const modoDivergeDoPadrao =
    convUnidadeNf.trim().toUpperCase() !== convUnidadeEstoque.trim().toUpperCase() &&
    convOperacao !== operacaoPadraoPar;
  const calcBidirecional = resolverConversaoBidirecional({
    qtdNf: convQtdNfInputNum,
    fator: convFatorInputNum,
    qtdEstoque: convQtdEstoqueInputNum,
    operacao: convOperacao,
    campoDerivado: convCampoDerivado,
  });

  const convQtdNfEfetivo = calcBidirecional.qtdNf ?? (convQtdNfInputNum > 0 ? convQtdNfInputNum : 0);
  const convFatorEfetivo = calcBidirecional.fator ?? (convFatorInputNum > 0 ? convFatorInputNum : 0);
  const qtdEstoqueEfetivaConv = calcBidirecional.valido ? calcBidirecional.qtdEstoque : null;
  const destinoExigeInteiro = unidadeExigeInteiro(convUnidadeEstoque);
  const fracaoProibida =
    calcBidirecional.valido && destinoExigeInteiro && calcBidirecional.estoqueFracionario;
  const fatorNaoFechaExato =
    calcBidirecional.valido &&
    convCampoDerivado === 'fator' &&
    !calcBidirecional.fatorFechaExato;

  const podeAplicarConversao =
    calcBidirecional.valido &&
    qtdEstoqueEfetivaConv != null &&
    qtdEstoqueEfetivaConv > 0 &&
    !fracaoProibida &&
    !fatorNaoFechaExato;

  const valorInputNfExibido =
    convCampoDerivado === 'nf'
      ? calcBidirecional.valido && calcBidirecional.qtdNf != null
        ? fmtNumeroLimpo(calcBidirecional.qtdNf)
        : ''
      : convQtdNf;

  const valorInputFatorExibido =
    convCampoDerivado === 'fator'
      ? calcBidirecional.valido && calcBidirecional.fatorFormatado
        ? calcBidirecional.fatorFormatado
        : ''
      : convFator;

  const valorInputEstoqueExibido =
    convCampoDerivado === 'estoque'
      ? calcBidirecional.valido && calcBidirecional.qtdEstoque != null
        ? fmtNumeroLimpo(calcBidirecional.qtdEstoque)
        : ''
      : convQtdEstoque;

  const handleAlterarNf = (valor: string) => {
    setConvQtdNf(valor);
    const num = parseQtyNum(valor);
    if (convCampoDerivado === 'nf') {
      if (convFatorInputNum > 0) {
        setConvCampoDerivado('estoque');
      } else if (convQtdEstoqueInputNum > 0) {
        setConvCampoDerivado('fator');
      } else {
        setConvCampoDerivado('estoque');
      }
      return;
    }
    if (num > 0 && convFatorInputNum <= 0 && convQtdEstoqueInputNum > 0) {
      setConvCampoDerivado('fator');
    }
  };

  const handleAlterarFator = (valor: string) => {
    // Se o operador editar um fator derivado, ele passa a comandar o cálculo do estoque (V4.11 item 5)
    setConvFator(valor);
    setConvOrigemFator(null);
    setEditandoEstoqueManual(false);
    if (convQtdNfInputNum > 0) {
      setConvCampoDerivado('estoque');
    } else if (convQtdEstoqueInputNum > 0) {
      setConvCampoDerivado('nf');
    } else {
      setConvCampoDerivado('estoque');
    }
  };

  const handleAlterarEstoque = (valor: string) => {
    setConvQtdEstoque(valor);
    if (convQtdNfInputNum > 0) {
      setConvCampoDerivado('fator');
      setConvOrigemFator(null);
    } else if (convFatorInputNum > 0) {
      setConvCampoDerivado('nf');
    } else {
      setConvCampoDerivado('fator');
    }
  };

  const atualizarParUnidades = (proximaOrigem: string, proximoDestino: string) => {
    const sug = sugerirFatorConversaoProduto(proximaOrigem, proximoDestino, produto);
    setConvOperacao(sug.operacao);
    if (sug.fator != null) {
      setConvFator(String(sug.fator));
      setConvOrigemFator(sug.origem);
      setConvCampoDerivado('estoque');
      setEditandoEstoqueManual(false);
    } else if (convOrigemFator) {
      setConvOrigemFator(null);
    }
  };

  const aplicarIgualdadeDireta = () => {
    const uCompra = (convUnidadeNf || 'UN').trim().toUpperCase();
    setConvUnidadeEstoque(uCompra);
    setConvOperacao('dividir');
    setConvFator('1');
    setConvCampoDerivado('estoque');
    setEditandoEstoqueManual(false);
    setConvOrigemFator('Igualdade direta (1:1)');
  };

  const gerarEquivalenciaDaConversao = (): EquivalenciaEntradaConferencia[] | null => {
    if (!podeAplicarConversao || qtdEstoqueEfetivaConv == null) return null;
    const uCompra = convUnidadeNf.toUpperCase();
    const uEst = convUnidadeEstoque.toUpperCase();

    if (modoComp && tipoComp === 'BARRA_M') {
      const qtdBarras = Math.max(1, Math.round(qtdEstoqueEfetivaConv));
      const compUnit = uCompra === 'M' ? convFatorEfetivo : convQtdNfEfetivo / qtdBarras;
      const totalM = uCompra === 'M' ? convQtdNfEfetivo : qtdBarras * compUnit;
      return [
        {
          ordem: 1,
          qtd_barras: String(qtdBarras),
          comprimento_unitario_m: compUnit.toFixed(3),
          metros: totalM.toFixed(3),
          barras: '',
          peso_kg: '',
          peso_por_metro_utilizado: '',
        },
      ];
    }

    const metrosVal =
      uCompra === 'M' || (uCompra !== 'KG' && uCompra !== 'TON' && uCompra !== 'BR')
        ? convQtdNfEfetivo.toFixed(3)
        : uEst === 'M'
          ? qtdEstoqueEfetivaConv.toFixed(3)
          : '';
    const barrasVal =
      uEst === 'BR'
        ? qtdEstoqueEfetivaConv.toFixed(3)
        : uCompra === 'BR'
          ? convQtdNfEfetivo.toFixed(3)
          : uEst !== 'M' && uEst !== 'KG' && uEst !== 'TON'
            ? qtdEstoqueEfetivaConv.toFixed(3)
            : '';
    const pesoVal =
      uCompra === 'KG'
        ? convQtdNfEfetivo.toFixed(3)
        : uCompra === 'TON'
          ? (convQtdNfEfetivo * 1000).toFixed(3)
          : uEst === 'KG'
            ? qtdEstoqueEfetivaConv.toFixed(3)
            : '';

    return [
      {
        ordem: 1,
        metros: metrosVal,
        barras: barrasVal,
        qtd_barras: uEst === 'BR' ? Math.max(1, Math.round(qtdEstoqueEfetivaConv)) : undefined,
        comprimento_unitario_m: uCompra === 'M' && uEst === 'BR' ? convFatorEfetivo.toFixed(3) : undefined,
        peso_kg: pesoVal,
        peso_por_metro_utilizado:
          uCompra === 'KG' && uEst === 'M' && convFatorEfetivo > 0 ? convFatorEfetivo.toFixed(6) : '',
      },
    ];
  };

  const totalDraftSplits = draftSplits.reduce((acc, r) => acc + parseQtyNum(r.quantidade), 0);
  const diffDraftSplits = Math.round((totalDraftSplits - qtyAlvo) * 1000) / 1000;
  const somaDraftOk = Math.abs(diffDraftSplits) < 0.001;
  const numDivisoes = item.corridas_split?.length ?? 0;

  return (
    <div
      className="space-y-1.5"
      data-testid={`bloco-corrida-equivalencia-${item.id}`}
    >
      <div className="flex items-center justify-between gap-2">
        <h4 className="text-xs font-medium text-foreground">Corrida / Lote</h4>
        <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
          Ações de Detalhamento
        </span>
      </div>

      {/* Layout principal: inputs Corrida/Lote à esquerda + grupo compacto de ações à direita */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        {usaSplit ? (
          <div
            data-testid={`resumo-split-inline-${item.id}`}
            className="flex items-center gap-1.5 rounded-md border border-dashed border-border bg-muted/30 px-2.5 h-8 text-xs text-muted-foreground flex-1 min-w-[11rem]"
          >
            <Scissors className="h-3.5 w-3.5 shrink-0 text-emerald-600 dark:text-emerald-400" />
            <span className="truncate">
              Entrada fracionada em {numDivisoes} {numDivisoes === 1 ? 'corrida' : 'corridas'}
            </span>
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-1.5 flex-1 min-w-[11rem]">
            <input
              aria-label={`Corrida item ${item.id}`}
              className="erp-input h-8 text-xs"
              placeholder="Corrida"
              value={item.corrida || ''}
              disabled={disabled}
              onChange={(e) => onChangeCorrida(normalizeOperationalInput(e.target.value))}
            />
            <input
              aria-label={`Lote item ${item.id}`}
              className="erp-input h-8 text-xs"
              placeholder="Lote"
              value={item.lote || ''}
              disabled={disabled}
              onChange={(e) => onChangeLote(normalizeOperationalInput(e.target.value))}
            />
          </div>
        )}

        {/* Grupo compacto de Ações de Detalhamento */}
        <div
          className="flex flex-wrap items-center justify-end gap-2"
          data-testid={`acoes-detalhamento-estoque-${item.id}`}
        >
          {/* 1. Ação / Badge: Dividir por Corrida */}
          {usaSplit ? (
            <div className="inline-flex items-center gap-1.5">
              <span
                data-testid={`badge-divisoes-ativo-${item.id}`}
                title={
                  pendencias.divisaoInconsistente
                    ? 'A soma das quantidades divididas difere da quantidade do item'
                    : `${numDivisoes} ${numDivisoes === 1 ? 'divisão registrada' : 'divisões registradas'} para este item`
                }
                className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${pendencias.divisaoInconsistente
                    ? 'border-red-300 bg-red-50 text-red-800 dark:border-red-800 dark:bg-red-950/40 dark:text-red-200'
                    : 'border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200'
                  }`}
              >
                {pendencias.divisaoInconsistente ? (
                  <AlertTriangle className="h-3 w-3 shrink-0" />
                ) : (
                  <Check className="h-3 w-3 shrink-0" />
                )}
                <span>
                  {numDivisoes} {numDivisoes === 1 ? 'divisão' : 'divisões'}
                </span>
              </span>
              <button
                type="button"
                data-testid={`btn-editar-divisoes-${item.id}`}
                title="Abrir tabela das corridas/lotes vinculados para revisão ou edição"
                onClick={abrirModalSplit}
                className="inline-flex items-center gap-1.5 rounded-md border border-border bg-secondary px-2.5 py-1 text-xs font-medium text-secondary-foreground hover:bg-secondary/80 transition-colors"
              >
                <Scissors className="h-3.5 w-3.5 shrink-0" />
                <span>Editar Divisões</span>
              </button>
            </div>
          ) : (
            <button
              type="button"
              data-testid={`btn-dividir-corrida-${item.id}`}
              disabled={disabled}
              title="Quebre esta entrada em múltiplas corridas/lotes específicos"
              onClick={abrirModalSplit}
              className="inline-flex items-center gap-1.5 rounded-md border border-border bg-secondary px-2.5 py-1 text-xs font-medium text-secondary-foreground hover:bg-secondary/80 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <Scissors className="h-3.5 w-3.5 shrink-0" />
              <span>Dividir</span>
            </button>
          )}

          {/* 2. Ação / Badge: Informar Equivalência / Composição Física */}
          {usaEquiv ? (
            <div className="inline-flex items-center gap-1.5">
              <span
                data-testid={`badge-equivalencia-ativo-${item.id}`}
                title={
                  resumoEquiv
                    ? `Composição confirmada: ${resumoEquiv}`
                    : 'Composição física / equivalência cadastrada'
                }
                className="inline-flex items-center gap-1 rounded-full border border-blue-300 bg-blue-50 px-2 py-0.5 text-[11px] font-medium text-blue-800 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-200"
              >
                <Check className="h-3 w-3 shrink-0" />
                <span>Composição OK</span>
                {resumoEquiv ? (
                  <span className="font-mono text-[10px] opacity-85">· {resumoEquiv}</span>
                ) : null}
              </span>
              <button
                type="button"
                data-testid={`btn-ver-equivalencia-${item.id}`}
                title="Visualizar ou editar a composição física / equivalência deste item"
                onClick={abrirModalEquiv}
                className="erp-btn-outline inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium"
              >
                <Puzzle className="h-3.5 w-3.5 shrink-0" />
                <span>Ver Detalhes</span>
              </button>
            </div>
          ) : (
            <button
              type="button"
              data-testid={`btn-informar-equivalencia-${item.id}`}
              disabled={disabled}
              title={
                pendencias.equivalenciaObrigatoriaFaltando
                  ? 'Pendência obrigatória: definir composição física (ex: metros, barras, peso) para este item'
                  : 'Definir composição física (ex: metros, barras, peso) para este item'
              }
              onClick={abrirModalEquiv}
              className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed ${pendencias.equivalenciaObrigatoriaFaltando
                  ? 'border-amber-400 bg-amber-50 text-amber-900 hover:bg-amber-100/80 dark:border-amber-700 dark:bg-amber-950/45 dark:text-amber-100'
                  : 'border-border bg-background text-foreground hover:bg-muted'
                }`}
            >
              {pendencias.equivalenciaObrigatoriaFaltando ? (
                <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
              ) : (
                <Puzzle className="h-3.5 w-3.5 shrink-0" />
              )}
              <span>Equivalência</span>
              {pendencias.equivalenciaObrigatoriaFaltando ? (
                <span
                  data-testid={`badge-equivalencia-pendente-${item.id}`}
                  className="rounded bg-amber-200/80 px-1 py-0.2 text-[9px] font-semibold uppercase text-amber-950 dark:bg-amber-900 dark:text-amber-100"
                >
                  Pendente
                </span>
              ) : null}
            </button>
          )}
        </div>
      </div>

      {/* Modal 1: Divisões por Corrida / Lote */}
      <Modal
        isOpen={modalSplitAberto}
        onClose={() => setModalSplitAberto(false)}
        title="Divisões de Corrida / Lote"
        subtitle={`${item.dados_nf?.codigo_fornecedor || 'Item'} · ${item.dados_nf?.descricao_fornecedor || '—'} · Alvo: ${qtyAlvo.toFixed(3)} ${unidadeEstoque}`}
        badge={
          <span
            className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${somaDraftOk
                ? 'border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200'
                : 'border-red-300 bg-red-50 text-red-800 dark:border-red-800 dark:bg-red-950/40 dark:text-red-200'
              }`}
          >
            {draftSplits.length} {draftSplits.length === 1 ? 'corrida' : 'corridas'}
          </span>
        }
        size="lg"
        stacked
        footer={
          <div className="flex w-full flex-wrap items-center justify-between gap-2">
            <div>
              {!disabled && usaSplit ? (
                <button
                  type="button"
                  data-testid={`btn-limpar-divisoes-${item.id}`}
                  className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5 text-destructive border-destructive/40 hover:bg-destructive/10"
                  onClick={() => {
                    onSaveSplits([]);
                    setModalSplitAberto(false);
                  }}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span>Usar corrida única</span>
                </button>
              ) : null}
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                className="erp-btn-outline erp-btn-sm"
                onClick={() => setModalSplitAberto(false)}
              >
                Fechar
              </button>
              {!disabled ? (
                <button
                  type="button"
                  data-testid={`btn-salvar-divisoes-${item.id}`}
                  className="erp-btn-primary erp-btn-sm"
                  onClick={() => {
                    onSaveSplits(draftSplits);
                    setModalSplitAberto(false);
                  }}
                >
                  Salvar divisões
                </button>
              ) : null}
            </div>
          </div>
        }
      >
        <div className="space-y-4" data-testid={`modal-divisoes-body-${item.id}`}>
          {/* Tabela resumo das corridas vinculadas (Qtd, Custo Estimado, Validade/Status) */}
          <div className="overflow-x-auto rounded-md border border-border">
            <table className="w-full border-collapse text-xs">
              <thead className="bg-muted/60 text-muted-foreground border-b border-border">
                <tr>
                  <th className="py-1.5 px-2.5 text-left font-semibold">#</th>
                  <th className="py-1.5 px-2.5 text-left font-semibold">Corrida</th>
                  <th className="py-1.5 px-2.5 text-left font-semibold">Lote</th>
                  <th className="py-1.5 px-2.5 text-right font-semibold">Qtd ({unidadeEstoque})</th>
                  <th className="py-1.5 px-2.5 text-right font-semibold">Custo Est.</th>
                  <th className="py-1.5 px-2.5 text-left font-semibold">Validade</th>
                </tr>
              </thead>
              <tbody>
                {draftSplits.map((row, idx) => {
                  const q = parseQtyNum(row.quantidade);
                  const custoEst = q * Number(item.valor_unitario_nf || 0);
                  return (
                    <tr key={`resumo-split-${row.ordem}-${idx}`} className="border-b border-border/50 last:border-b-0">
                      <td className="py-1.5 px-2.5 font-mono text-muted-foreground">{idx + 1}</td>
                      <td className="py-1.5 px-2.5 font-mono">{row.corrida || '—'}</td>
                      <td className="py-1.5 px-2.5 font-mono">{row.lote || '—'}</td>
                      <td className="py-1.5 px-2.5 text-right font-mono tabular-nums">{q.toFixed(3)}</td>
                      <td className="py-1.5 px-2.5 text-right font-mono tabular-nums">
                        {formatMoneyBRL(custoEst)}
                      </td>
                      <td className="py-1.5 px-2.5 text-muted-foreground">N/A (sem validade)</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <CorridaSplitEditor
            qtyAlvo={qtyAlvo}
            unidade={unidadeEstoque}
            splits={draftSplits}
            disabled={disabled}
            onChange={setDraftSplits}
          />
        </div>
      </Modal>

      {/* Modal 2: Equivalência / Composição Física */}
      <Modal
        isOpen={modalEquivAberto}
        onClose={() => setModalEquivAberto(false)}
        title={modoComp ? 'Composição Física do Item' : 'Equivalência de Entrada'}
        subtitle={`${item.dados_nf?.codigo_fornecedor || 'Item'} · ${item.dados_nf?.descricao_fornecedor || '—'} · NF: ${Number(item.quantidade_nf || 0).toFixed(3)} ${item.unidade_nf}`}
        size="lg"
        stacked
        footer={
          <div className="flex w-full flex-wrap items-center justify-between gap-2">
            <div>
              {!disabled && usaEquiv ? (
                <button
                  type="button"
                  data-testid={`btn-remover-equivalencia-${item.id}`}
                  className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5 text-destructive border-destructive/40 hover:bg-destructive/10"
                  onClick={() => {
                    onSaveEquivalencias([]);
                    setModalEquivAberto(false);
                  }}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span>{modoComp ? 'Remover composição' : 'Remover equivalência'}</span>
                </button>
              ) : null}
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                className="erp-btn-outline erp-btn-sm"
                onClick={() => setModalEquivAberto(false)}
              >
                Fechar
              </button>
              {!disabled ? (
                <button
                  type="button"
                  data-testid={`btn-salvar-equivalencia-${item.id}`}
                  disabled={!modoManualAvancado && !podeAplicarConversao}
                  className="erp-btn-primary erp-btn-sm disabled:opacity-50 disabled:cursor-not-allowed"
                  onClick={() => {
                    if (modoManualAvancado) {
                      onSaveEquivalencias(draftEquivalencias);
                      setModalEquivAberto(false);
                      return;
                    }
                    const linhas = gerarEquivalenciaDaConversao();
                    if (!linhas) return;
                    setDraftEquivalencias(linhas);
                    onSaveEquivalencias(linhas);
                    setModalEquivAberto(false);
                  }}
                >
                  {modoManualAvancado
                    ? modoComp
                      ? 'Salvar composição manual'
                      : 'Salvar equivalência manual'
                    : 'Aplicar e Salvar Equivalência'}
                </button>
              ) : null}
            </div>
          </div>
        }
      >
        <div className="space-y-3" data-testid={`modal-equivalencia-body-${item.id}`}>
          {/* Spec E — V4.12: Conversor Universal Bidirecional com grid 3 colunas alinhado e barra de ajuda full-width */}
          <section
            data-testid={`secao-conversor-unidade-${item.id}`}
            className="rounded-lg border border-border bg-muted/20 p-3.5 space-y-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-foreground">
                <ArrowRightLeft className="h-3.5 w-3.5 text-primary shrink-0" />
                <span>Conversor Universal de Unidades</span>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                {convOrigemFator ? (
                  <span
                    data-testid={`conv-badge-produto-${item.id}`}
                    className="inline-flex items-center rounded-full border border-blue-200 bg-blue-50 px-2 py-0.5 text-[10px] font-medium text-blue-800 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-200"
                    title={convOrigemFator}
                  >
                    {convOrigemFator === 'Igualdade direta (1:1)'
                      ? 'Igualdade 1:1'
                      : convOrigemFator === 'Fator métrico padrão'
                        ? 'Fator métrico padrão'
                        : 'Preenchido pelo cadastro técnico'}
                  </span>
                ) : null}
                {!disabled ? (
                  <button
                    type="button"
                    data-testid={`btn-igualdade-direta-${item.id}`}
                    onClick={aplicarIgualdadeDireta}
                    title="Definir fator 1:1 (mesma quantidade na NF e no estoque)"
                    className="erp-btn-outline erp-btn-sm text-[11px] py-0.5 px-2"
                  >
                    Igualdade (1:1)
                  </button>
                ) : null}
              </div>
            </div>

            {/* Toggle explícito de operação: Dividir (÷) vs Multiplicar (×) */}
            <div className="space-y-1">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border/70 bg-background/80 px-2.5 py-1.5">
                <span className="text-[11px] text-muted-foreground">
                  Operação ({convUnidadeNf} → {convUnidadeEstoque}):
                </span>
                <div
                  className="inline-flex rounded-md border border-border bg-muted/40 p-0.5"
                  role="group"
                  aria-label="Tipo de operação de conversão"
                >
                  <button
                    type="button"
                    data-testid={`conv-op-dividir-${item.id}`}
                    aria-pressed={convOperacao === 'dividir'}
                    disabled={disabled}
                    onClick={() => setConvOperacao('dividir')}
                    className={`rounded px-2.5 py-0.5 text-[11px] font-medium transition-colors ${convOperacao === 'dividir'
                        ? 'bg-primary text-primary-foreground'
                        : 'text-muted-foreground hover:text-foreground'
                      }`}
                  >
                    Dividir (÷)
                  </button>
                  <button
                    type="button"
                    data-testid={`conv-op-multiplicar-${item.id}`}
                    aria-pressed={convOperacao === 'multiplicar'}
                    disabled={disabled}
                    onClick={() => setConvOperacao('multiplicar')}
                    className={`rounded px-2.5 py-0.5 text-[11px] font-medium transition-colors ${convOperacao === 'multiplicar'
                        ? 'bg-primary text-primary-foreground'
                        : 'text-muted-foreground hover:text-foreground'
                      }`}
                  >
                    Multiplicar (×)
                  </button>
                </div>
              </div>
              {modoDivergeDoPadrao ? (
                <div
                  data-testid={`conv-hint-operacao-usual-${item.id}`}
                  className="flex flex-wrap items-center justify-between gap-2 px-1 text-[11px] text-amber-700 dark:text-amber-300"
                >
                  <span>
                    Para {convUnidadeNf} → {convUnidadeEstoque} o usual é{' '}
                    <strong>
                      {operacaoPadraoPar === 'multiplicar' ? 'Multiplicar (×)' : 'Dividir (÷)'}
                    </strong>
                    .
                  </span>
                  {!disabled ? (
                    <button
                      type="button"
                      onClick={() => setConvOperacao(operacaoPadraoPar)}
                      className="underline underline-offset-2 hover:text-foreground"
                    >
                      Usar padrão
                    </button>
                  ) : null}
                </div>
              ) : null}
            </div>

            {/* Grid de 3 colunas perfeitamente alinhadas pela base (inputs na mesma linha horizontal) */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end">
              {/* Col 1: Veio na NF */}
              <div className="space-y-1 min-w-0">
                <div className="min-h-[2.5rem] flex items-end justify-between gap-1">
                  <label
                    htmlFor={`conv-qtd-nf-${item.id}`}
                    className="text-[11px] font-medium text-muted-foreground leading-snug line-clamp-2"
                  >
                    Veio na NF:
                  </label>
                  {convCampoDerivado === 'nf' && calcBidirecional.valido ? (
                    <span
                      data-testid={`conv-badge-nf-calculado-${item.id}`}
                      className="shrink-0 rounded bg-blue-50 px-1.5 py-0.5 text-[10px] font-medium text-blue-700 dark:bg-blue-950/50 dark:text-blue-300"
                    >
                      calculado
                    </span>
                  ) : null}
                </div>
                <div className="flex items-center gap-1.5">
                  <input
                    id={`conv-qtd-nf-${item.id}`}
                    data-testid={`conv-qtd-nf-${item.id}`}
                    type="number"
                    step="any"
                    min="0"
                    className={`erp-input h-8 text-xs font-mono flex-1 min-w-0 ${convCampoDerivado === 'nf' && calcBidirecional.valido
                        ? 'border-blue-300 bg-blue-50/40 dark:border-blue-800 dark:bg-blue-950/20'
                        : ''
                      }`}
                    placeholder="—"
                    value={valorInputNfExibido}
                    disabled={disabled}
                    onChange={(e) => handleAlterarNf(e.target.value)}
                  />
                  <select
                    aria-label="Unidade de origem (NF)"
                    data-testid={`conv-unidade-nf-${item.id}`}
                    className="erp-select h-8 text-xs font-mono w-20 shrink-0"
                    value={convUnidadeNf}
                    disabled={disabled}
                    onChange={(e) => {
                      const nextU = e.target.value;
                      setConvUnidadeNf(nextU);
                      atualizarParUnidades(nextU, convUnidadeEstoque);
                    }}
                  >
                    {codigosUnidades.map((code) => (
                      <option key={`orig-${code}`} value={code}>
                        {code}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {/* Col 2: Pergunta dinâmica + input fator */}
              <div className="space-y-1 min-w-0">
                <div className="min-h-[2.5rem] flex items-end justify-between gap-1">
                  <label
                    htmlFor={`conv-fator-${item.id}`}
                    data-testid={`conv-regra-label-${item.id}`}
                    className="text-[11px] font-medium text-muted-foreground leading-snug line-clamp-2"
                  >
                    {montarPerguntaFatorConversao(convUnidadeNf, convUnidadeEstoque, convOperacao)}
                  </label>
                </div>
                <div className="flex items-center gap-1.5">
                  <input
                    id={`conv-fator-${item.id}`}
                    data-testid={`conv-fator-${item.id}`}
                    type="number"
                    step="any"
                    min="0"
                    className={`erp-input h-8 text-xs font-mono flex-1 min-w-0 ${convCampoDerivado === 'fator' && calcBidirecional.valido
                        ? 'border-blue-300 bg-blue-50/40 dark:border-blue-800 dark:bg-blue-950/20'
                        : ''
                      }`}
                    placeholder="—"
                    value={valorInputFatorExibido}
                    disabled={disabled}
                    onChange={(e) => handleAlterarFator(e.target.value)}
                  />
                  {convCampoDerivado === 'fator' && calcBidirecional.valido && calcBidirecional.fatorFormatado ? (
                    <span
                      data-testid={`conv-badge-fator-calculado-${item.id}`}
                      className="shrink-0 inline-flex items-center rounded-md border border-blue-200 bg-blue-50 px-1.5 py-1 text-[10px] font-mono font-medium text-blue-800 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-200 whitespace-nowrap"
                    >
                      {calcBidirecional.fatorFormatado}{' '}
                      {convOperacao === 'multiplicar'
                        ? `${convUnidadeEstoque}/${convUnidadeNf}`
                        : `${convUnidadeNf}/${convUnidadeEstoque}`}{' '}
                      (calculado)
                    </span>
                  ) : null}
                </div>
              </div>

              {/* Col 3: Entram no Estoque (caixa verde única quando derivado; input normal ao editar contagem física) */}
              <div className="space-y-1 min-w-0">
                <div className="min-h-[2.5rem] flex items-end">
                  <label
                    htmlFor={`conv-qtd-estoque-${item.id}`}
                    className="text-[11px] font-medium text-muted-foreground leading-snug line-clamp-2"
                  >
                    Entram no Estoque:
                  </label>
                </div>
                <div className="flex items-center gap-1.5">
                  {convCampoDerivado === 'estoque' && !editandoEstoqueManual ? (
                    <button
                      type="button"
                      id={`conv-qtd-estoque-${item.id}`}
                      data-testid={`conv-output-estoque-${item.id}`}
                      disabled={disabled}
                      title={
                        disabled
                          ? undefined
                          : 'Valor calculado — clique para informar contagem física manual'
                      }
                      onClick={() => {
                        if (disabled) return;
                        setConvQtdEstoque(
                          calcBidirecional.valido && qtdEstoqueEfetivaConv != null
                            ? fmtNumeroLimpo(qtdEstoqueEfetivaConv)
                            : '',
                        );
                        setEditandoEstoqueManual(true);
                      }}
                      className={`flex items-center justify-between h-8 rounded-md border px-2.5 text-xs font-mono font-semibold flex-1 min-w-0 text-left transition-colors ${!calcBidirecional.valido || qtdEstoqueEfetivaConv == null
                          ? 'border-border bg-muted/40 text-muted-foreground hover:border-primary/40'
                          : fracaoProibida || fatorNaoFechaExato
                            ? 'border-amber-400 bg-amber-50 text-amber-900 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200'
                            : 'border-emerald-300 bg-emerald-50 text-emerald-900 hover:bg-emerald-100/70 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200'
                        }`}
                    >
                      <span className="truncate">
                        {calcBidirecional.valido && qtdEstoqueEfetivaConv != null
                          ? `${qtdEstoqueEfetivaConv.toFixed(2)} ${convUnidadeEstoque}`
                          : '—'}
                      </span>
                    </button>
                  ) : (
                    <input
                      id={`conv-qtd-estoque-${item.id}`}
                      data-testid={`conv-qtd-estoque-${item.id}`}
                      type="number"
                      step={destinoExigeInteiro ? '1' : 'any'}
                      min="0"
                      autoFocus={editandoEstoqueManual}
                      className={`erp-input h-8 text-xs font-mono flex-1 min-w-0 ${fracaoProibida || fatorNaoFechaExato
                          ? 'border-amber-400 bg-amber-50/50 text-amber-900 dark:border-amber-700 dark:bg-amber-950/30 dark:text-amber-200'
                          : ''
                        }`}
                      placeholder="—"
                      value={valorInputEstoqueExibido}
                      disabled={disabled}
                      onChange={(e) => handleAlterarEstoque(e.target.value)}
                      onBlur={() => {
                        if (convCampoDerivado === 'estoque') {
                          setEditandoEstoqueManual(false);
                        }
                      }}
                    />
                  )}
                  <select
                    aria-label="Unidade de destino (Estoque)"
                    data-testid={`conv-unidade-estoque-${item.id}`}
                    className="erp-select h-8 text-xs font-mono w-20 shrink-0"
                    value={convUnidadeEstoque}
                    disabled={disabled}
                    onChange={(e) => {
                      const nextEst = e.target.value;
                      setConvUnidadeEstoque(nextEst);
                      atualizarParUnidades(convUnidadeNf, nextEst);
                    }}
                  >
                    {codigosUnidades.map((code) => (
                      <option key={`dest-${code}`} value={code}>
                        {code}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            </div>

            {/* Erro de divisão por zero / fator inválido */}
            {convCampoDerivado === 'estoque' && convFator !== '' && calcBidirecional.erro ? (
              <div
                data-testid={`conv-erro-fator-${item.id}`}
                className="rounded-md border border-red-300 bg-red-50/80 px-3 py-1.5 text-xs text-red-900 dark:border-red-800 dark:bg-red-950/40 dark:text-red-200"
              >
                {calcBidirecional.erro}
              </div>
            ) : null}

            {/* Validação de fechamento exato do fator derivado por contagem física (4 casas) */}
            {fatorNaoFechaExato && qtdEstoqueEfetivaConv != null ? (
              <div
                data-testid={`conv-alerta-fator-dizima-${item.id}`}
                className="rounded-md border border-amber-300/90 bg-amber-50/80 px-3 py-2 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-100 space-y-1.5"
              >
                <div className="flex items-start gap-2">
                  <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-600 dark:text-amber-400" />
                  <span>
                    <strong>Divisão não exata:</strong>{' '}
                    <span className="font-mono">
                      {fmtNumeroLimpo(convQtdNfEfetivo)} {convUnidadeNf} ÷ {fmtNumeroLimpo(qtdEstoqueEfetivaConv)} {convUnidadeEstoque}
                    </span>{' '}
                    não fecha exatamente com 4 casas ({calcBidirecional.fatorFormatado}). Use o detalhamento barra a barra para informar comprimentos reais sem sobra/retalho.
                  </span>
                </div>
                {!disabled ? (
                  <button
                    type="button"
                    onClick={() => setModoManualAvancado(true)}
                    className="erp-btn-outline erp-btn-sm text-[11px]"
                  >
                    Detalhar barra a barra / manualmente
                  </button>
                ) : null}
              </div>
            ) : null}

            {/* Validação de sanidade (heurística industrial) */}
            {calcBidirecional.valido &&
              detectarResultadoDesproporcional({
                qtdNf: convQtdNfEfetivo,
                qtdEstoque: qtdEstoqueEfetivaConv,
                temCadastroPrevio: convOrigemFator === 'Preenchido pelo cadastro técnico',
                unidadeOrigem: convUnidadeNf,
                unidadeDestino: convUnidadeEstoque,
              }) ? (
              <div
                data-testid={`conv-alerta-sanidade-${item.id}`}
                className="rounded-md border border-amber-300/90 bg-amber-50/80 px-3 py-2 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-100 flex items-start gap-2"
              >
                <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-600 dark:text-amber-400" />
                <span>
                  Verifique o fator de conversão. O resultado parece desproporcional.
                </span>
              </div>
            ) : null}

            {/* Regra estrita: BR/PC/UN sempre inteiro — divisibilidade exata ou detalhamento barra a barra (sem sobra/retalho) */}
            {fracaoProibida && qtdEstoqueEfetivaConv != null ? (
              <div
                data-testid={`conv-alerta-fracionario-${item.id}`}
                className="rounded-md border border-amber-300/90 bg-amber-50/80 px-3 py-2 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-100 space-y-1.5"
              >
                <div className="flex items-start gap-2">
                  <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-600 dark:text-amber-400" />
                  <span>
                    <strong>{convUnidadeEstoque} exige quantidade inteira:</strong> o cálculo resultou em{' '}
                    <span className="font-mono font-semibold">
                      {qtdEstoqueEfetivaConv.toFixed(2)} {convUnidadeEstoque}
                    </span>{' '}
                    ({convQtdNfEfetivo.toFixed(2)} {convUnidadeNf}{' '}
                    {convOperacao === 'multiplicar' ? '×' : '÷'} {convFatorEfetivo.toFixed(2)}). Ajuste o fator ou informe o detalhamento barra a barra (sem sobra/retalho).
                  </span>
                </div>
                {!disabled ? (
                  <button
                    type="button"
                    data-testid={`btn-abrir-detalhamento-fracao-${item.id}`}
                    onClick={() => setModoManualAvancado(true)}
                    className="erp-btn-outline erp-btn-sm text-[11px]"
                  >
                    Detalhar barra a barra / manualmente
                  </button>
                ) : null}
              </div>
            ) : null}

            {/* Barra de ajuda full-width: exemplo à esquerda, fórmula à direita */}
            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-border/50 text-xs text-muted-foreground">
              <span
                data-testid={`conv-exemplo-conta-${item.id}`}
                className="font-mono text-[11px]"
              >
                {montarExemploContaConversao({
                  qtdNf: convQtdNfEfetivo,
                  fator: convFatorEfetivo,
                  unidadeOrigem: convUnidadeNf,
                  unidadeDestino: convUnidadeEstoque,
                  operacao: convOperacao,
                  qtdEstoque: qtdEstoqueEfetivaConv,
                })}
              </span>
              <span className="text-[11px]" data-testid={`conv-formula-${item.id}`}>
                <code className="font-mono">
                  {convOperacao === 'multiplicar'
                    ? 'Qtd_Estoque = Qtd_NF × Fator'
                    : 'Qtd_Estoque = Qtd_NF ÷ Fator'}
                </code>
              </span>
            </div>

            <div className="flex justify-end">
              <button
                type="button"
                data-testid={`btn-toggle-manual-avancado-${item.id}`}
                onClick={() => setModoManualAvancado((v) => !v)}
                className="text-[11px] font-medium text-muted-foreground hover:text-foreground underline-offset-2 hover:underline"
              >
                {modoManualAvancado
                  ? '− Ocultar composição manual avançada'
                  : '+ Adicionar detalhes de corte/peso manualmente'}
              </button>
            </div>
          </section>

          {/* Opção Avançada (oculta por padrão — apenas para composições irregulares) */}
          {modoManualAvancado ? (
            <section
              data-testid={`secao-manual-avancada-${item.id}`}
              className="rounded-lg border border-dashed border-border bg-background p-3.5 space-y-2.5"
            >
              <div className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                Composição Manual Avançada (cortes / pesos irregulares)
              </div>
              <EquivalenciaEntradaEditor
                qtyAlvo={Number(item.quantidade_nf || 0)}
                unidadeAlvo={item.unidade_nf || 'M'}
                colunaAlvo={colunaAlvoEquivalenciaNf(item.unidade_nf)}
                equivalencias={draftEquivalencias}
                fatores={fatores}
                modoComposicaoFisica={modoComp}
                tipoComposicaoFisica={tipoComp}
                disabled={disabled}
                onChange={setDraftEquivalencias}
              />
            </section>
          ) : null}

          {(item.estoque_barras?.length ?? 0) > 0 ? (
            <div className="space-y-1 rounded-md border border-border/70 bg-muted/30 p-3">
              <div className="text-xs font-semibold text-foreground">
                Barras geradas ({item.estoque_barras!.length})
              </div>
              {item.estoque_barras!.map((barra) => (
                <div key={barra.id} className="text-[11px] text-muted-foreground font-mono">
                  {barra.codigo_interno_barra} · {Number(barra.comprimento_original_m).toFixed(3)} M orig. · saldo{' '}
                  {Number(barra.saldo_m).toFixed(3)} M · {barra.status}
                  {barra.nf_numero ? ` · NF ${barra.nf_numero}` : ''}
                </div>
              ))}
            </div>
          ) : null}
        </div>
      </Modal>
    </div>
  );
}
