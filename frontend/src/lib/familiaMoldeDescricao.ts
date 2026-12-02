import { expandirSiglasValvulaDescricaoBase } from './familiaRegra';

/**
 * SPEC H — Helpers puros para prévia do molde de descrição da família e guarda de 120 chars (<xProd>).
 * Espelha as regras do backend (`apps/produtos/codigo_produto.py`) sem duplicar persistência.
 */

export const LIMITE_DESCRICAO_XPROD = 120;
export const ALERTA_DESCRICAO_XPROD = 100;
export const LIMITE_COMPLEMENTO_INF_AD_PROD = 500;
export const SEPARADOR_COMPLEMENTO_MOLDE = '||';

export type NivelLimiteXProd = 'ok' | 'aviso' | 'bloqueio';

export interface AnaliseLimiteXProd {
  tamanho: number;
  limite: number;
  contagem: string;
  nivel: NivelLimiteXProd;
  excedeLimite: boolean;
  mensagem: string;
}

const CORRECOES_ORTOGRAFICAS: ReadonlyArray<readonly [RegExp, string]> = [
  [/\b(?:GAVALNIZADO|GALVANISADO|GALVANIADO|GAVANIZADO)\b/g, 'GALVANIZADO'],
  [/\b(?:GAVALNIZADA|GALVANISADA|GALVANIADA|GAVANIZADA)\b/g, 'GALVANIZADA'],
  [/\b(?:CONCETRICA|CONCENCTRICA|CONCENTICA)\b/g, 'CONCENTRICA'],
  [/\b(?:CONCETRICO|CONCENCTRICO|CONCENTICO)\b/g, 'CONCENTRICO'],
  [/\b(?:EXENTRICA|EXCETRICA|ESCENTRICA|EXCENCTRICA|EXCENTICA|EXECENTRICA)\b/g, 'EXCENTRICA'],
  [/\b(?:EXENTRICO|EXCETRICO|ESCENTRICO|EXCENCTRICO|EXCENTICO|EXECENTRICO)\b/g, 'EXCENTRICO'],
  [/\bESTREMIDADE\b/g, 'EXTREMIDADE'],
  [/\bESTREMIDADES\b/g, 'EXTREMIDADES'],
  [/\bFORJADDO\b/g, 'FORJADO'],
  [/\bNIPEL\b/g, 'NIPLE'],
  [/\b(?:REDUCCAO|REDUCAOO)\b/g, 'REDUCAO'],
  [/\bSEXTAVDO\b/g, 'SEXTAVADO'],
  [/\bSEXTAVDA\b/g, 'SEXTAVADA'],
  [/\bCARBONNO\b/g, 'CARBONO'],
];

const TIPOS_PECA_GENERICOS = new Set(['CONEXAO', 'OUTRO']);
const MODIFICADORES_GEOMETRIA = new Set([
  'CONCENTRICA',
  'CONCENTRICO',
  'EXCENTRICA',
  'EXCENTRICO',
  'FORJADO',
  'FORJADA',
  'SEXTAVADO',
  'SEXTAVADA',
  'DUPLO',
  'LONGO',
  'CURTO',
  'MACHO',
  'FEMEA',
]);

export function separarBaseEComplementoMolde(texto: string | null | undefined): [string, string] {
  const raw = (texto ?? '').trim();
  if (!raw) return ['', ''];
  const idx = raw.indexOf(SEPARADOR_COMPLEMENTO_MOLDE);
  if (idx < 0) return [raw, ''];
  return [
    raw.slice(0, idx).trim(),
    raw.slice(idx + SEPARADOR_COMPLEMENTO_MOLDE.length).trim(),
  ];
}

export function normalizarComplementoTecnico(texto: string | null | undefined): string {
  return normalizarOrtografiaMolde(texto).slice(0, LIMITE_COMPLEMENTO_INF_AD_PROD);
}

const TOKENS_FAMILIA = [
  '[TIPO_PECA]',
  '[MATERIAL]',
  '[PRESSAO]',
  '[NORMA]',
  '[CONEXAO]',
  '[ROSCA]',
  '[SCHEDULE]',
  '[SCH1]',
  '[SCH2]',
  '[P1]',
  '[P2]',
] as const;

export function normalizarOrtografiaMolde(texto: string | null | undefined): string {
  const semAcento = (texto ?? '')
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/\s+/g, ' ')
    .trim()
    .toUpperCase();
  if (!semAcento) return '';
  let out = semAcento;
  for (const [rx, repl] of CORRECOES_ORTOGRAFICAS) {
    out = out.replace(rx, repl);
  }
  return out.replace(/\s+/g, ' ').trim();
}

function tokenPresente(texto: string, token: string): boolean {
  if (!texto || !token) return false;
  const esc = token.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  return new RegExp(`(^|[^A-Z0-9])${esc}([^A-Z0-9]|$)`).test(texto.toUpperCase());
}

export function analisarLimiteDescricaoXProd(descricao: string | null | undefined): AnaliseLimiteXProd {
  const texto = (descricao ?? '').trim();
  const tamanho = texto.length;
  const contagem = `${tamanho}/${LIMITE_DESCRICAO_XPROD}`;
  if (tamanho > LIMITE_DESCRICAO_XPROD) {
    return {
      tamanho,
      limite: LIMITE_DESCRICAO_XPROD,
      contagem,
      nivel: 'bloqueio',
      excedeLimite: true,
      mensagem: `Descrição excede ${LIMITE_DESCRICAO_XPROD} chars do <xProd> (${contagem}); reduza atributos ou use infAdProd.`,
    };
  }
  if (tamanho > ALERTA_DESCRICAO_XPROD) {
    return {
      tamanho,
      limite: LIMITE_DESCRICAO_XPROD,
      contagem,
      nivel: 'aviso',
      excedeLimite: false,
      mensagem: `Descrição próxima do limite fiscal de ${LIMITE_DESCRICAO_XPROD} chars do <xProd> (${contagem}).`,
    };
  }
  return {
    tamanho,
    limite: LIMITE_DESCRICAO_XPROD,
    contagem,
    nivel: 'ok',
    excedeLimite: false,
    mensagem: '',
  };
}

export interface MoldeFamiliaPreviewInput {
  descricao_base: string;
  tipo_peca?: string;
  material_nome?: string;
  pressao_base?: string;
  norma_base?: string;
  conexao_base?: string;
}

export function montarPreviaMoldeFamilia(input: MoldeFamiliaPreviewInput): string {
  const [baseSemComp] = separarBaseEComplementoMolde(input.descricao_base);
  const base = normalizarOrtografiaMolde(expandirSiglasValvulaDescricaoBase(baseSemComp));
  const tipoPecaRaw = normalizarOrtografiaMolde(input.tipo_peca);
  const material = normalizarOrtografiaMolde(input.material_nome);
  const pressao = normalizarOrtografiaMolde(input.pressao_base);
  const norma = normalizarOrtografiaMolde(input.norma_base);
  const conexao = normalizarOrtografiaMolde(input.conexao_base);

  if (TOKENS_FAMILIA.some((t) => base.includes(t))) {
    const mapa: Record<string, string> = {
      '[TIPO_PECA]': tipoPecaRaw,
      '[MATERIAL]': material,
      '[PRESSAO]': pressao,
      '[NORMA]': norma,
      '[CONEXAO]': conexao,
      '[ROSCA]': conexao || '[ROSCA]',
      '[SCHEDULE]': '[SCHEDULE]',
      '[SCH1]': '[SCH1]',
      '[SCH2]': '[SCH2]',
      '[P1]': '[P1]',
      '[P2]': '[P2]',
    };
    let out = base;
    for (const [tok, val] of Object.entries(mapa)) {
      if (out.includes(tok)) out = out.split(tok).join(val);
    }
    return out.replace(/\s+/g, ' ').trim();
  }

  const tipoPeca = TIPOS_PECA_GENERICOS.has(tipoPecaRaw) ? '' : tipoPecaRaw;
  let out = base;
  if (tipoPeca) {
    if (!out) out = tipoPeca;
    else if (!tokenPresente(out, tipoPeca)) {
      if (tokenPresente(tipoPeca, out)) out = tipoPeca;
      else if (MODIFICADORES_GEOMETRIA.has(tipoPeca)) out = `${out} ${tipoPeca}`;
      else out = `${tipoPeca} ${out}`;
    }
  }
  if (material && !tokenPresente(out, material)) {
    const palavras = material.split(' ');
    const prefixo2 = palavras.length >= 2 ? `${palavras[0]} ${palavras[1]}` : '';
    const jaTemClasse =
      ['ACO CARBONO', 'ACO INOX', 'FERRO FUNDIDO', 'ACO LIGA'].includes(prefixo2) &&
      tokenPresente(out, prefixo2);
    if (!jaTemClasse) out = `${out} ${material}`.trim();
  }
  if (pressao && !tokenPresente(out, pressao)) out = `${out} ${pressao}`.trim();
  if (norma && !tokenPresente(out, norma)) out = `${out} ${norma}`.trim();
  return out.replace(/\s+/g, ' ').trim();
}
