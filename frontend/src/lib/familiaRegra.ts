import type { FamiliaProduto, RequisitosProdutoDimensionais, TipoDimensional, TipoRegraCodigo } from '@/types';
import { normalizarDescricaoProduto } from '@/lib/descricaoProduto';

export const DESCRICAO_TOKEN_POLEGADA_PRINCIPAL = '[P]';

/** Orientação do fluxo estrutural; os tokens abaixo permanecem somente para legado. */
export const ORIENTACAO_DESCRICAO_MANOMETRO =
  'Informe apenas as características fixas desta família. Polegada, rosca e atributos técnicos do manômetro são informados no cadastro do Produto.';

export const LEGACY_DESCRIPTION_TOKENS = [
  { token: '[ESCALA]', key: 'escala', label: 'Escala', hint: 'Ex.: 0 A 4' },
  { token: '[UNIDADE]', key: 'unidade_escala', label: 'Unidade da escala', hint: 'Ex.: BAR' },
  { token: '[PONTEIRO]', key: 'ponteiro', label: 'Ponteiro', hint: 'Ex.: MICROMÉTRICO' },
  { token: '[VIDRO]', key: 'vidro', label: 'Vidro', hint: 'Ex.: SAFETY GLASS' },
  { token: '[CLASSE]', key: 'classe', label: 'Classe', hint: 'Ex.: A1' },
  { token: '[FLUIDO]', key: 'fluido', label: 'Fluido / preenchimento', hint: 'Ex.: GLICERINA' },
  { token: '[CERTIFICACAO]', key: 'certificacao', label: 'Certificação', hint: 'Ex.: RBC INMETRO' },
] as const;

/** Nome histórico preservado para consumidores existentes; o catálogo é legado. */
export const DESCRICAO_TOKENS_TECNICOS = LEGACY_DESCRIPTION_TOKENS;

export type TokenDescricaoTecnica = (typeof LEGACY_DESCRIPTION_TOKENS)[number];

export function tokensDescricaoTecnicaConfigurados(descricaoBase: string | undefined | null): TokenDescricaoTecnica[] {
  const base = (descricaoBase || '').toUpperCase();
  return LEGACY_DESCRIPTION_TOKENS.filter(({ token }) => base.includes(token));
}

export function usaDescricaoEstruturalManometro(tipoDimensional: TipoDimensional | undefined | null): boolean {
  return tipoDimensional === 'MANOMETRO';
}

export function orientacaoDescricaoBaseFamilia(tipoDimensional: TipoDimensional | undefined | null): string | null {
  return usaDescricaoEstruturalManometro(tipoDimensional) ? ORIENTACAO_DESCRICAO_MANOMETRO : null;
}

export type CategoriaProdutoSugestao = 'PRODUTO_TECNICO' | 'MATERIAL_DIMENSIONAL' | 'MANUAL_FABRICANTE';

export type SugestaoConfiguracaoFamilia = {
  categoria_produto: CategoriaProdutoSugestao;
  tipo_dimensional: TipoDimensional;
  tipo_regra_codigo: TipoRegraCodigo;
  campos_obrigatorios_labels: string[];
  observacao?: string;
};

export type FlagsFamilia = {
  usa_rosca_conexao: boolean;
  usa_schedule: boolean;
  usa_polegada_principal: boolean;
  usa_polegada_secundaria: boolean;
};

/** Tipos liberados no seletor de Modelo de medidas por categoria de Família. */
export const TIPOS_DIMENSIONAIS_PRODUTO_TECNICO: readonly TipoDimensional[] = [
  'SIMPLES',
  'NPS',
  'NPS_SCHEDULE',
  'REDUCAO_NPS',
  'ROSCA',
  'ROSCA_X_ROSCA',
  'NPS_X_ROSCA',
  'OD_POLEGADA',
  'OD_POLEGADA_X_ESPESSURA',
  'OD_POLEGADA_X_ROSCA',
  'DN_MM',
  'DN_MM_REDUCAO',
  'BITOLA_POLEGADA',
  'OD_MM',
  'OD_MM_REDUCAO',
  'OD_MM_X_ROSCA',
  'OD_MM_X_ESPESSURA',
  'OD_MM_X_ESPESSURA_X_COMPRIMENTO',
  'FLANGE',
  'ESPIGAO_X_FLANGE',
  'VALVULA',
  'MANOMETRO',
  'JUNTA_VEDACAO',
  'JUNTA_EXPANSAO',
];

export const TIPOS_DIMENSIONAIS_MATERIAL_DIMENSIONAL: readonly TipoDimensional[] = [
  'CHAPA_MM',
  'CHAPA_FURO_MM',
  'BARRA_CHATA_MM',
  'METALON_MM',
  'CANTONEIRA_MM',
  'CANTONEIRA_POLEGADA',
  'PERFIL_RETANGULAR_MM',
  'DIMENSIONAL_LIVRE_CONTROLADO',
];

/** Rótulos de cada regra de código (19 choices de FamiliaProduto.TipoRegraCodigo). */
export const OPCOES_TIPO_REGRA: { value: TipoRegraCodigo; label: string }[] = [
  { value: 'BASE_POLEGADA', label: '1) Base + polegada — {figura}.{id principal}' },
  { value: 'BASE_ROSCA_POLEGADA', label: '2) Base + rosca + polegada — {figura}{rosca}.{id principal}' },
  { value: 'BASE_DUAS_POLEGADAS', label: '3) Base + duas polegadas — {figura}.{id1}{id2}' },
  { value: 'BASE_ROSCA_DUAS_POLEGADAS', label: '4) Base + rosca + duas polegadas' },
  { value: 'BASE_SCHEDULE_POLEGADA', label: '5) Base + schedule + polegada — {figura}{schedule}.{id principal}' },
  { value: 'BASE_SCHEDULE_DUAS_POLEGADAS', label: '6) Base + schedule + duas polegadas' },
  { value: 'BASE_ROSCA_SCHEDULE_POLEGADA', label: '7) Base + rosca + schedule + polegada' },
  { value: 'BASE_ROSCA_SCHEDULE_DUAS_POLEGADAS', label: '8) Base + rosca + schedule + duas polegadas' },
  { value: 'UNDERSCORE_POLEGADA', label: '9) Underscore + ID 3 dígitos — {figura}_{id}' },
  { value: 'MANUAL_FABRICANTE', label: '10) Manual/fabricante (sem código por família)' },
  { value: 'BASE_OD_MM_ESPESSURA', label: '11) Base + OD mm + espessura mm — {figura}.{od}{esp} (ex.: 6119OD.1002)' },
  { value: 'BASE_OD_POLEGADA_ESPESSURA', label: '19) Base + OD polegada + espessura mm — {figura}OD.{id}{esp} (ex.: 6119OD.040150)' },
  { value: 'BASE_ESPIGAO_FLANGE_NPS', label: '12) Base + espigão NPS + flange NPS ({figura}.E{id}F{id})' },
  { value: 'BASE_DN_MM', label: '13) Base + DN/mm — {figura}.{mm 3 dígitos}' },
  { value: 'BASE_DN_MM_REDUCAO', label: '14) Base + DN maior×menor — {figura}.{mm}{mm}' },
  { value: 'BASE_BITOLA_POLEGADA', label: '15) Base + bitola — {figura}.{código polegada}' },
  { value: 'BASE_OD_MM', label: '16) Base + OD mm (PU) — {figura}.{mm 3 dígitos}' },
  { value: 'BASE_OD_MM_REDUCAO', label: '17) Base + OD maior×menor — {figura}.{mm}{mm}' },
  { value: 'BASE_OD_MM_X_ROSCA', label: '18) Base + OD mm + rosca/bitola — {figura}.{mm}{sufixo}' },
  { value: 'BASE_JUNTA_VEDACAO', label: '20) Base + ID mm × OD mm × espessura mm — {figura}.{id}X{od}X{esp} (ex.: 8016.015X030X003 | decimal com P: 8016.015P5X030X003)' },
  { value: 'BASE_JUNTA_EXPANSAO', label: '21) Base + polegada × comprimento mm — {figura}.{polegada}X{comprimento} (ex.: 8020.04X150)' },
  {
    value: 'BASE_DOIS_SCHEDULES_DUAS_POLEGADAS',
    label: '22) Base + dois schedules + duas polegadas — {figura}{sch1}X{sch2}.{id1}{id2} (ex.: 015340X80.0908)',
  },
  {
    value: 'BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS',
    label: '23) Base + rosca + dois schedules + duas polegadas — {figura}{rosca}{sch1}X{sch2}.{id1}{id2} (ex.: 0153S40X80.0908)',
  },
];

export const OPCOES_CATEGORIA_FAMILIA: { value: CategoriaProdutoSugestao; label: string }[] = [
  { value: 'PRODUTO_TECNICO', label: 'Produto técnico' },
  { value: 'MATERIAL_DIMENSIONAL', label: 'Material dimensional' },
  { value: 'MANUAL_FABRICANTE', label: 'Produto manual/fabricante' },
];

// Rótulos do seletor compartilhado (Família e o cadastro rápido do Produto): aqui o critério é
// o operador, então NPS/OD/DN vêm por extenso com a sigla entre parênteses. O valor gravado
// continua o código do enum — nada aqui muda comportamento, só o texto exibido.
export const OPCOES_TIPO_DIMENSIONAL: { value: TipoDimensional; label: string }[] = [
  { value: 'SIMPLES', label: 'Simples — só o modelo do código define os campos' },
  { value: 'NPS', label: 'Polegada nominal (NPS)' },
  { value: 'NPS_SCHEDULE', label: 'Polegada nominal (NPS) + espessura da parede (schedule)' },
  { value: 'REDUCAO_NPS', label: 'Redução de polegada nominal (NPS) + espessura da parede (schedule)' },
  { value: 'NPS_X_ROSCA', label: 'Polegada nominal (NPS) × rosca' },
  { value: 'OD_POLEGADA', label: 'Diâmetro externo (OD) em polegada — não é NPS/schedule' },
  { value: 'OD_POLEGADA_X_ESPESSURA', label: 'Diâmetro externo (OD) em polegada + espessura em mm' },
  { value: 'OD_POLEGADA_X_ROSCA', label: 'Diâmetro externo (OD) em polegada × rosca' },
  { value: 'DN_MM', label: 'Bitola em milímetros (PVC/CPVC/PPR — medida única)' },
  { value: 'DN_MM_REDUCAO', label: 'Bitola em milímetros maior × menor (redução)' },
  { value: 'BITOLA_POLEGADA', label: 'Bitola em polegada (condulete)' },
  { value: 'OD_MM', label: 'Diâmetro externo (OD) em mm (PU / parede de tubo conforme o modelo)' },
  { value: 'OD_MM_REDUCAO', label: 'Diâmetro externo (OD) em mm maior × menor (PU redução)' },
  { value: 'OD_MM_X_ROSCA', label: 'Diâmetro externo (OD) em mm × rosca/bitola (PU push-in)' },
  { value: 'OD_MM_X_ESPESSURA', label: 'Diâmetro externo (OD) em mm + espessura em mm' },
  { value: 'OD_MM_X_ESPESSURA_X_COMPRIMENTO', label: 'Diâmetro externo (OD) em mm + espessura + comprimento' },
  { value: 'CHAPA_MM', label: 'Chapa mm (espessura x largura x comprimento)' },
  { value: 'CHAPA_FURO_MM', label: 'Chapa furo mm (furo x espessura x largura x comprimento)' },
  { value: 'BARRA_CHATA_MM', label: 'Barra chata mm (largura x espessura [x comprimento])' },
  { value: 'METALON_MM', label: 'Metalon mm (altura x largura x espessura)' },
  { value: 'PERFIL_RETANGULAR_MM', label: 'Perfil retangular mm (altura x largura x espessura)' },
  { value: 'CANTONEIRA_MM', label: 'Cantoneira mm (aba x espessura [x comprimento])' },
  { value: 'CANTONEIRA_POLEGADA', label: 'Cantoneira polegada (aba x espessura)' },
  { value: 'DIMENSIONAL_LIVRE_CONTROLADO', label: 'Dimensional livre controlado' },
  { value: 'ROSCA', label: 'Rosca (orientação)' },
  { value: 'ROSCA_X_ROSCA', label: 'Rosca x Rosca (orientação)' },
  { value: 'FLANGE', label: 'Flange (orientação)' },
  {
    value: 'ESPIGAO_X_FLANGE',
    label: 'Espigão × flange (duas polegadas nominais; o texto do flange fica no nome base)',
  },
  { value: 'VALVULA', label: 'Válvula (orientação)' },
  { value: 'MANOMETRO', label: 'Manômetro (descrição técnica)' },
  {
    value: 'JUNTA_VEDACAO',
    label: 'Junta de vedação (diâmetro interno × diâmetro externo × espessura em mm)',
  },
  { value: 'JUNTA_EXPANSAO', label: 'Junta de expansão (polegada + comprimento em mm)' },
  { value: 'MANUAL', label: 'Dimensional manual' },
  { value: 'LEGADO', label: 'Legado / misto' },
];

/** Subset de tipos dimensionais permitido para a categoria (espelha o modal de produtos). */
export function tiposDimensionaisPorCategoria(
  categoria: CategoriaProdutoSugestao | undefined | null,
): { value: TipoDimensional; label: string }[] {
  if (categoria === 'MATERIAL_DIMENSIONAL') {
    return OPCOES_TIPO_DIMENSIONAL.filter((x) => TIPOS_DIMENSIONAIS_MATERIAL_DIMENSIONAL.includes(x.value));
  }
  if (categoria === 'MANUAL_FABRICANTE') {
    return OPCOES_TIPO_DIMENSIONAL.filter((x) => x.value === 'MANUAL');
  }
  return OPCOES_TIPO_DIMENSIONAL.filter((x) => TIPOS_DIMENSIONAIS_PRODUTO_TECNICO.includes(x.value));
}

const TABLE: Record<TipoRegraCodigo, FlagsFamilia> = {
  BASE_POLEGADA: { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: true, usa_polegada_secundaria: false },
  BASE_ROSCA_POLEGADA: { usa_rosca_conexao: true, usa_schedule: false, usa_polegada_principal: true, usa_polegada_secundaria: false },
  BASE_DUAS_POLEGADAS: { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: true, usa_polegada_secundaria: true },
  BASE_ROSCA_DUAS_POLEGADAS: { usa_rosca_conexao: true, usa_schedule: false, usa_polegada_principal: true, usa_polegada_secundaria: true },
  BASE_SCHEDULE_POLEGADA: { usa_rosca_conexao: false, usa_schedule: true, usa_polegada_principal: true, usa_polegada_secundaria: false },
  BASE_SCHEDULE_DUAS_POLEGADAS: { usa_rosca_conexao: false, usa_schedule: true, usa_polegada_principal: true, usa_polegada_secundaria: true },
  BASE_ROSCA_SCHEDULE_POLEGADA: { usa_rosca_conexao: true, usa_schedule: true, usa_polegada_principal: true, usa_polegada_secundaria: false },
  BASE_ROSCA_SCHEDULE_DUAS_POLEGADAS: { usa_rosca_conexao: true, usa_schedule: true, usa_polegada_principal: true, usa_polegada_secundaria: true },
  BASE_DOIS_SCHEDULES_DUAS_POLEGADAS: { usa_rosca_conexao: false, usa_schedule: true, usa_polegada_principal: true, usa_polegada_secundaria: true },
  BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS: { usa_rosca_conexao: true, usa_schedule: true, usa_polegada_principal: true, usa_polegada_secundaria: true },
  UNDERSCORE_POLEGADA: { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: true, usa_polegada_secundaria: false },
  BASE_OD_MM_ESPESSURA: { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: false, usa_polegada_secundaria: false },
  BASE_OD_POLEGADA_ESPESSURA: { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: true, usa_polegada_secundaria: false },
  BASE_DN_MM: { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: false, usa_polegada_secundaria: false },
  BASE_DN_MM_REDUCAO: { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: false, usa_polegada_secundaria: false },
  BASE_BITOLA_POLEGADA: { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: true, usa_polegada_secundaria: false },
  BASE_OD_MM: { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: false, usa_polegada_secundaria: false },
  BASE_OD_MM_REDUCAO: { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: false, usa_polegada_secundaria: false },
  BASE_OD_MM_X_ROSCA: { usa_rosca_conexao: true, usa_schedule: false, usa_polegada_principal: true, usa_polegada_secundaria: false },
  BASE_ESPIGAO_FLANGE_NPS: { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: true, usa_polegada_secundaria: true },
  BASE_JUNTA_VEDACAO: { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: false, usa_polegada_secundaria: false },
  BASE_JUNTA_EXPANSAO: { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: true, usa_polegada_secundaria: false },
  MANUAL_FABRICANTE: { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: false, usa_polegada_secundaria: false },
};

/** Mapeia tipos antigos da API (pré-migração) para os novos códigos. */
const LEGACY_MAP: Partial<Record<string, TipoRegraCodigo>> = {
  BASE_PP: 'BASE_POLEGADA',
  BASE_ROSCA_PP: 'BASE_ROSCA_POLEGADA',
  BASE_DOIS_P: 'BASE_DUAS_POLEGADAS',
  BASE_ROSCA_DOIS_P: 'BASE_ROSCA_DUAS_POLEGADAS',
  BASE_SCHED_PP: 'BASE_SCHEDULE_POLEGADA',
  BASE_SCHED_DOIS_P: 'BASE_SCHEDULE_DUAS_POLEGADAS',
  BASE_UNDERSCORE_P: 'UNDERSCORE_POLEGADA',
};

export function normalizarTipoRegra(tipo: string | undefined | null): TipoRegraCodigo | null {
  if (!tipo) return null;
  if (tipo in TABLE) return tipo as TipoRegraCodigo;
  const m = LEGACY_MAP[tipo];
  return m ?? null;
}

export type ExtremidadeDuploSchedule =
  | 'CHANFRADA'
  | 'PLANA_LISA'
  | 'PLANA_LISA_ENCAIXE_SOLDA'
  | 'ROSCADA_NPT'
  | 'ROSCADA_BSP';

export const OPCOES_EXTREMIDADE_DUPLO_SCHEDULE: ReadonlyArray<{
  value: ExtremidadeDuploSchedule;
  label: string;
}> = [
  { value: 'CHANFRADA', label: 'Chanfrada (BW)' },
  { value: 'PLANA_LISA', label: 'Plana/Lisa' },
  {
    value: 'PLANA_LISA_ENCAIXE_SOLDA',
    label: 'Plana/Lisa preparado para encaixe solda (SW)',
  },
  { value: 'ROSCADA_NPT', label: 'Roscada NPT' },
  { value: 'ROSCADA_BSP', label: 'Roscada BSP' },
];

export function labelExtremidadeDuploSchedule(valor: unknown): string {
  const key = String(valor ?? '').trim().toUpperCase();
  if (!key) return '—';
  return OPCOES_EXTREMIDADE_DUPLO_SCHEDULE.find((o) => o.value === key)?.label ?? String(valor);
}

export function regraUsaScheduleSecundario(tipo: string | undefined | null): boolean {
  const n = normalizarTipoRegra(tipo);
  return n === 'BASE_DOIS_SCHEDULES_DUAS_POLEGADAS' || n === 'BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS';
}

export function flagsPorTipoRegra(tipo: string | undefined | null): FlagsFamilia {
  const n = normalizarTipoRegra(tipo);
  if (!n) {
    return { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: true, usa_polegada_secundaria: false };
  }
  return TABLE[n];
}

export function labelsCamposObrigatorios(
  flags: FlagsFamilia,
  td?: TipoDimensional | null,
  tipoRegra?: string | null,
): string[] {
  if (td === 'CHAPA_MM') return ['Espessura (mm)', 'Largura (mm)', 'Comprimento (mm)'];
  if (td === 'CHAPA_FURO_MM') return ['Furo (mm)', 'Espessura (mm)', 'Largura (mm)', 'Comprimento (mm)'];
  if (td === 'BARRA_CHATA_MM') return ['Largura (mm)', 'Espessura (mm)'];
  if (td === 'METALON_MM' || td === 'PERFIL_RETANGULAR_MM') {
    return ['Altura (mm)', 'Largura (mm)', 'Espessura (mm)'];
  }
  if (td === 'CANTONEIRA_MM') return ['Aba (mm)', 'Espessura (mm)'];
  if (td === 'CANTONEIRA_POLEGADA') return ['Aba em polegada', 'Espessura em polegada'];
  if (td === 'DIMENSIONAL_LIVRE_CONTROLADO') return ['Código da dimensão', 'Descrição da dimensão'];

  const r: string[] = [];
  if (flags.usa_rosca_conexao) r.push('Rosca / conexão');
  if (flags.usa_schedule) {
    if (regraUsaScheduleSecundario(tipoRegra)) {
      r.push('Schedule maior (extremidade principal)');
      r.push('Schedule menor (extremidade secundária)');
    } else {
      r.push('Schedule / espessura');
    }
  }
  if (flags.usa_polegada_principal) {
    r.push(
      td === 'ESPIGAO_X_FLANGE'
        ? 'Medida do espigão (NPS)'
        : td === 'BITOLA_POLEGADA' || td === 'OD_MM_X_ROSCA'
          ? 'Bitola'
          : td === 'JUNTA_EXPANSAO'
            ? 'Polegada nominal (NPS)'
            : 'Polegada principal (ID)',
    );
  }
  if (flags.usa_polegada_secundaria) {
    r.push(td === 'ESPIGAO_X_FLANGE' ? 'Medida da flange (NPS)' : 'Polegada secundária (ID)');
  }
  const extra: string[] = [];
  if (td === 'DN_MM') extra.push('Medida DN/MM');
  if (td === 'DN_MM_REDUCAO') {
    extra.push('Medida maior DN/MM');
    extra.push('Medida menor DN/MM');
  }
  if (td === 'OD_MM_REDUCAO') {
    extra.push('OD maior (mm)');
    extra.push('OD menor (mm)');
  }
  if (td === 'OD_MM') extra.push('Medida OD/mm');
  if (td === 'OD_POLEGADA_X_ESPESSURA') extra.push('Espessura (mm)');
  if (td === 'OD_MM_X_ROSCA') extra.push('Medida OD/mm');
  if (td === 'JUNTA_VEDACAO') {
    extra.push('Diâmetro interno ID (mm)');
    extra.push('OD externo (mm)');
    extra.push('Espessura (mm)');
  }
  if (td === 'JUNTA_EXPANSAO') extra.push('Comprimento (mm ou padrão da família)');
  if (td === 'MANOMETRO') extra.push('Diâmetro do mostrador (mm)');
  const out = [...r, ...extra];
  if (out.length === 0) out.push('Nenhum (código manual no produto)');
  return out;
}

/** Texto curto explicando o tipo dimensional (UI família/produto). */
export function hintTipoDimensional(td: TipoDimensional | undefined | null): string {
  switch (td) {
    case 'NPS_SCHEDULE':
    case 'REDUCAO_NPS':
      return 'NPS/SCH — usa Schedule + polegada(s) nominal(is). OD não é NPS/SCH.';
    case 'OD_POLEGADA':
      return 'OD em polegada — medida OD no cadastro mestre de polegadas; sem schedule.';
    case 'OD_POLEGADA_X_ESPESSURA':
      return 'OD em polegada + espessura mm — fração preservada na descrição (ex.: OD 1/2" x 1,50 mm).';
    case 'OD_POLEGADA_X_ROSCA':
      return 'OD x Rosca — medida OD + tipo de rosca + medida da rosca; sem schedule.';
    case 'OD_MM':
    case 'OD_MM_X_ESPESSURA':
    case 'OD_MM_X_ESPESSURA_X_COMPRIMENTO':
      return 'OD em mm — valores numéricos (mm); use regra 11 no código; sem NPS/SCH.';
    case 'DN_MM':
      return 'DN/mm — medida única em milímetros (PVC/CPVC/PPR); sem schedule industrial.';
    case 'DN_MM_REDUCAO':
      return 'DN/mm redução — duas medidas em mm (maior × menor); sem schedule industrial.';
    case 'BITOLA_POLEGADA':
      return 'Bitola — medida em polegada pela tabela oficial (condulete); rótulo Bitola, não NPS industrial.';
    case 'OD_MM_REDUCAO':
      return 'PU / pneumático — OD maior × menor em mm.';
    case 'OD_MM_X_ROSCA':
      return 'PU / pneumático — OD em mm com rosca e bitola (push-in); sem NPS/schedule industrial.';
    case 'CHAPA_MM':
      return 'Chapa mm — espessura, largura e comprimento (prévia assistida).';
    case 'CHAPA_FURO_MM':
      return 'Chapa com furo mm — furo, espessura, largura e comprimento.';
    case 'BARRA_CHATA_MM':
      return 'Barra chata mm — largura e espessura (comprimento opcional).';
    case 'METALON_MM':
      return 'Metalon mm — altura, largura e espessura.';
    case 'CANTONEIRA_MM':
      return 'Cantoneira mm — aba e espessura (comprimento opcional).';
    case 'CANTONEIRA_POLEGADA':
      return 'Cantoneira polegada — aba e espessura em polegada (tabela de medidas).';
    case 'DIMENSIONAL_LIVRE_CONTROLADO':
      return 'Dimensional livre controlado — campos estruturados sem NPS/SCH/OD técnico.';
    case 'PERFIL_RETANGULAR_MM':
      return 'Perfil retangular mm — altura, largura e espessura.';
    case 'MANOMETRO':
      return 'Manômetro — usa Polegada NPS + rosca e atributos técnicos de descrição.';
    case 'JUNTA_VEDACAO':
      return 'Junta de vedação — ID, OD e espessura em mm; código {figura}.{ID}X{OD}X{esp} (regra 20). Casa decimal sai com P: 8016.015P5X030X003.';
    case 'JUNTA_EXPANSAO':
      return 'Junta de expansão — polegada nominal e comprimento em mm; código {figura}.{NPS}X{comprimento} (regra 21).';
    case 'NPS_X_ROSCA':
      return 'NPS x Rosca — polegada nominal com rosca no código (regra 2).';
    case 'ESPIGAO_X_FLANGE':
      return 'Espigão x Flange — duas medidas NPS da tabela oficial; código E…F….';
    default:
      return 'Tipo dimensional orienta rótulos e obrigatoriedade; a regra de código monta o código.';
  }
}

export function labelPolegadaPrincipal(td: TipoDimensional | undefined | null): string {
  if (td === 'ESPIGAO_X_FLANGE') return 'Medida do espigão';
  if (td === 'OD_POLEGADA' || td === 'OD_POLEGADA_X_ESPESSURA' || td === 'OD_POLEGADA_X_ROSCA') return 'Medida OD (cadastro mestre)';
  if (td === 'CANTONEIRA_POLEGADA') return 'Aba em polegada';
  if (td === 'BITOLA_POLEGADA' || td === 'OD_MM_X_ROSCA') return 'Bitola';
  if (td === 'NPS_SCHEDULE' || td === 'NPS' || td === 'MANOMETRO' || td === 'JUNTA_EXPANSAO')
    return 'Polegada nominal (NPS)';
  if (td === 'REDUCAO_NPS') return 'Polegada maior';
  return 'Polegada principal (código oficial)';
}

export function labelPolegadaSecundaria(td: TipoDimensional | undefined | null): string {
  if (td === 'ESPIGAO_X_FLANGE') return 'Medida da flange';
  if (td === 'REDUCAO_NPS') return 'Polegada menor';
  if (td === 'OD_POLEGADA_X_ROSCA') return 'Medida da rosca';
  if (td === 'CANTONEIRA_POLEGADA') return 'Espessura em polegada';
  return 'Polegada secundária (redução / segunda medida)';
}

/** Campos obrigatórios no produto após combinar API requisitos_produto + tipo dimensional (rótulos). */
export function labelsCamposObrigatoriosProduto(familia: FamiliaProduto | null): string[] {
  if (!familia) return [];
  const req: RequisitosProdutoDimensionais | undefined = familia.requisitos_produto;
  const td = familia.tipo_dimensional;
  if (
    td &&
    [
      'CHAPA_MM',
      'CHAPA_FURO_MM',
      'BARRA_CHATA_MM',
      'METALON_MM',
      'PERFIL_RETANGULAR_MM',
      'CANTONEIRA_MM',
      'CANTONEIRA_POLEGADA',
      'DIMENSIONAL_LIVRE_CONTROLADO',
    ].includes(td)
  ) {
    return labelsCamposObrigatorios(flagsPorTipoRegra(familia.tipo_regra_codigo), td, familia.tipo_regra_codigo);
  }
  if (!req) {
    return labelsCamposObrigatorios(flagsPorTipoRegra(familia.tipo_regra_codigo), td, familia.tipo_regra_codigo);
  }
  const r: string[] = [];
  if (req.usa_schedule) {
    if (req.usa_schedule_secundario || regraUsaScheduleSecundario(familia.tipo_regra_codigo)) {
      r.push('Schedule maior (extremidade principal)');
      r.push('Schedule menor (extremidade secundária)');
    } else {
      r.push('Schedule / espessura');
    }
  }
  if (req.usa_rosca_conexao) r.push('Rosca / conexão');
  if (req.usa_polegada_principal) r.push(labelPolegadaPrincipal(td));
  if (req.usa_polegada_secundaria) r.push(labelPolegadaSecundaria(td));
  if (req.exige_od_mm) {
    if (td === 'DN_MM') r.push('Medida DN/MM');
    else if (td === 'DN_MM_REDUCAO') r.push('Medida maior DN/MM');
    else if (td === 'OD_MM_REDUCAO') r.push('OD maior (mm)');
    else if (td === 'OD_MM' && familia.tipo_regra_codigo === 'BASE_OD_MM') r.push('Medida OD/mm');
    else r.push('OD externo (mm)');
  }
  if (req.exige_espessura_mm) {
    if (td === 'DN_MM_REDUCAO') r.push('Medida menor DN/MM');
    else if (td === 'OD_MM_REDUCAO') r.push('OD menor (mm)');
    else r.push('Espessura (mm)');
  }
  if (req.exige_comprimento_mm) r.push('Comprimento (mm ou padrão da família)');
  if (req.exige_diametro_interno_mm) r.push('Diâmetro interno ID (mm)');
  if (req.exige_diametro_mostrador_mm) r.push('Diâmetro do mostrador (mm)');
  if (r.length === 0) r.push('Nenhum campo automático (ver modo manual)');
  return r;
}

/** Espigão × flange (E…F…): mesma regra do backend `familia_espigao_x_flange_nps`. */
export function familiaEhEspigaoFlangeNps(td: TipoDimensional | undefined | null, tipoRegra: string | undefined | null): boolean {
  const n = normalizarTipoRegra(tipoRegra);
  return td === 'ESPIGAO_X_FLANGE' || n === 'BASE_ESPIGAO_FLANGE_NPS';
}

/** Expansão fixa VEM/VEB/VET no início (igual ao backend em `codigo_produto`). */
export function expandirSiglasValvulaDescricaoBase(descricaoBase: string): string {
  const raw = (descricaoBase || '').trim();
  if (!raw) return '';
  const upper = raw.toUpperCase();
  const pairs: [string, string][] = [
    ['VET ', 'VALVULA ESFERA TRIPARTIDA '],
    ['VEB ', 'VALVULA ESFERA BIPARTIDA '],
    ['VEM ', 'VALVULA ESFERA MONOBLOCO '],
  ];
  for (const [pref, repl] of pairs) {
    if (upper.startsWith(pref)) {
      const rest = raw.slice(pref.length).trimStart();
      return `${repl}${rest}`.replace(/\s+/g, ' ').trim();
    }
  }
  const exact: [string, string][] = [
    ['VET', 'VALVULA ESFERA TRIPARTIDA'],
    ['VEB', 'VALVULA ESFERA BIPARTIDA'],
    ['VEM', 'VALVULA ESFERA MONOBLOCO'],
  ];
  for (const [tok, repl] of exact) {
    if (upper === tok) return repl;
  }
  return raw;
}

/** Coerência tipo dimensional → regra (espelha `regraSugeridaPorTipoDimensional` da página Produtos). */
export function sugerirTipoRegraPorDimensional(td: TipoDimensional): TipoRegraCodigo {
  if (td === 'DN_MM') return 'BASE_DN_MM';
  if (td === 'DN_MM_REDUCAO') return 'BASE_DN_MM_REDUCAO';
  if (td === 'BITOLA_POLEGADA') return 'BASE_BITOLA_POLEGADA';
  if (td === 'OD_MM_REDUCAO') return 'BASE_OD_MM_REDUCAO';
  if (td === 'OD_MM_X_ROSCA') return 'BASE_OD_MM_X_ROSCA';
  if (td === 'OD_MM') return 'BASE_OD_MM';
  if (td === 'NPS_SCHEDULE') return 'BASE_SCHEDULE_POLEGADA';
  if (td === 'REDUCAO_NPS') return 'BASE_SCHEDULE_DUAS_POLEGADAS';
  if (td === 'OD_POLEGADA') return 'BASE_POLEGADA';
  if (td === 'OD_POLEGADA_X_ESPESSURA') return 'BASE_OD_POLEGADA_ESPESSURA';
  if (td === 'OD_POLEGADA_X_ROSCA') return 'BASE_ROSCA_DUAS_POLEGADAS';
  if (td === 'OD_MM_X_ESPESSURA' || td === 'OD_MM_X_ESPESSURA_X_COMPRIMENTO') return 'BASE_OD_MM_ESPESSURA';
  if (td === 'NPS_X_ROSCA') return 'BASE_ROSCA_POLEGADA';
  if (td === 'MANOMETRO') return 'BASE_ROSCA_POLEGADA';
  if (td === 'ESPIGAO_X_FLANGE') return 'BASE_ESPIGAO_FLANGE_NPS';
  if (td === 'CANTONEIRA_POLEGADA') return 'BASE_POLEGADA';
  if (td === 'ROSCA_X_ROSCA') return 'BASE_ROSCA_DUAS_POLEGADAS';
  if (td === 'MANUAL') return 'MANUAL_FABRICANTE';
  if (td === 'JUNTA_VEDACAO') return 'BASE_JUNTA_VEDACAO';
  if (td === 'JUNTA_EXPANSAO') return 'BASE_JUNTA_EXPANSAO';
  return 'BASE_POLEGADA';
}

function _norm(s: string): string {
  return normalizarDescricaoProduto(s);
}

function _has(u: string, re: RegExp): boolean {
  return re.test(u);
}

/**
 * Heurística a partir da descrição base da família; o usuário pode ajustar depois.
 * Regras alinhadas ao pedido operacional (material, OD, NPS×rosca, redução, flange, válvula, tubo…).
 */
export function sugerirConfiguracaoFamilia(descricaoBase: string): SugestaoConfiguracaoFamilia {
  const raw = (descricaoBase || '').trim();
  if (!raw) {
    const td: TipoDimensional = 'SIMPLES';
    const tr = sugerirTipoRegraPorDimensional(td);
    return {
      categoria_produto: 'PRODUTO_TECNICO',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
      observacao: 'Digite a descrição base para obter uma sugestão.',
    };
  }

  const u0 = _norm(raw);
  const u = _norm(expandirSiglasValvulaDescricaoBase(raw));

  const fab = _has(
    u,
    /\b(JEFFERSON|DANFOSS|VALMICRO|SOLENOIDE|ATUADOR|CONECTOR CABO|KIT REPARO|KIT TEFLON|ALAVANCA|MANGUEIRA|ABRACADEIRA|ABRAÇADEIRA|PARAFUSO|PORCA|ARRUELA|GRAMPO|FOLHA TEADIT)\b/,
  );
  if (fab) {
    const td: TipoDimensional = 'MANUAL';
    const tr: TipoRegraCodigo = 'MANUAL_FABRICANTE';
    return {
      categoria_produto: 'MANUAL_FABRICANTE',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
      observacao: 'Descrição sugere item de fabricante/manual — revise NCM e unidade.',
    };
  }

  if (_has(u, /\bMANOMETRO\b/)) {
    const td: TipoDimensional = 'MANOMETRO';
    const tr = sugerirTipoRegraPorDimensional(td);
    return {
      categoria_produto: 'PRODUTO_TECNICO',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td, tr),
      observacao: 'Manômetro estruturado — diâmetro do mostrador (mm), rosca e polegada nominal (NPS); escala e fluido entram no SKU.',
    };
  }

  // Junta/gaxeta nomeia o próprio produto; o guarda evita ler "VÁLVULA … VEDAÇÃO" como junta.
  const junta =
    _has(u, /\b(JUNTA|GAXETA|VEDACAO)\b/) && !_has(u, /\bVALVULA\b/) && !_has(u0, /^(VEM|VEB|VET)\b/);
  if (junta) {
    const expansao = _has(u, /\bEXPANSAO\b/);
    const td: TipoDimensional = expansao ? 'JUNTA_EXPANSAO' : 'JUNTA_VEDACAO';
    const tr = sugerirTipoRegraPorDimensional(td);
    return {
      categoria_produto: 'PRODUTO_TECNICO',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
      observacao: expansao
        ? 'Junta de expansão — polegada principal × comprimento em mm (regra 21).'
        : 'Junta de vedação — ID × OD × espessura em mm (regra 20).',
    };
  }

  const mat = _has(u, /\b(CHAPA|BARRA CHATA|METALON|CANTONEIRA|TARUGO|PERFIL|TUBO QUADRADO)\b/);
  if (mat) {
    let td: TipoDimensional = 'DIMENSIONAL_LIVRE_CONTROLADO';
    let hint = 'Material dimensional — refine o tipo (chapa, barra, metalon…).';
    if (_has(u, /\bCHAPA\b/) && _has(u, /\b(FURO|MOEDA)\b/)) {
      td = 'CHAPA_FURO_MM';
      hint = 'Chapa com furo — espessura, largura e comprimento em mm.';
    } else if (_has(u, /\bCHAPA\b/)) {
      td = 'CHAPA_MM';
      hint = 'Chapa — espessura × largura × comprimento (mm).';
    } else if (_has(u, /\bBARRA CHATA\b/)) {
      td = 'BARRA_CHATA_MM';
      hint = 'Barra chata mm.';
    } else if (_has(u, /\bMETALON\b/)) {
      td = 'METALON_MM';
      hint = 'Metalon mm — altura × largura × espessura.';
    } else if (_has(u, /\bCANTONEIRA\b/)) {
      td = /\bCANTONEIRA\b.*\bPOLEGADA\b/i.test(u) ? 'CANTONEIRA_POLEGADA' : 'CANTONEIRA_MM';
      hint = td === 'CANTONEIRA_POLEGADA' ? 'Cantoneira em polegada (aba × espessura).' : 'Cantoneira mm.';
    } else if (_has(u, /\bPERFIL\s+RETANGULAR\b/)) {
      td = 'PERFIL_RETANGULAR_MM';
      hint = 'Perfil retangular mm — altura × largura × espessura.';
    } else if (_has(u, /\b(TARUGO|PERFIL)\b/)) {
      td = 'DIMENSIONAL_LIVRE_CONTROLADO';
      hint = 'Tarugo/perfil — dimensional livre controlado ou ajuste manual.';
    }
    const tr = sugerirTipoRegraPorDimensional(td);
    return {
      categoria_produto: 'MATERIAL_DIMENSIONAL',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
      observacao: hint,
    };
  }

  if (_has(u, /\bESPIG\w*\s+.*\bFLANGE\b/) || _has(u, /\bESPIGAO\b.*\bFLANGE\b/) || _has(u0, /\bESP\s+X\s+FL\b/i)) {
    const td: TipoDimensional = 'ESPIGAO_X_FLANGE';
    const tr = sugerirTipoRegraPorDimensional(td);
    return {
      categoria_produto: 'PRODUTO_TECNICO',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
      observacao: 'Espigão × flange — duas medidas NPS (espigão e flange).',
    };
  }

  const roscaKw = /\b(BSP|NPT|SW|ROSCA|M-F|F-M|MACHO|FEMEA|FÊMEA)\b/;

  if (_has(u, /\bCONDULETE\b/)) {
    const td: TipoDimensional = 'BITOLA_POLEGADA';
    const tr: TipoRegraCodigo = 'BASE_BITOLA_POLEGADA';
    return {
      categoria_produto: 'PRODUTO_TECNICO',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
      observacao: 'Condulete — campo Bitola (tabela de polegadas), sem NPS/schedule industrial.',
    };
  }

  const puLine =
    /\b(PU|PUSH-IN|PUSH\s+IN|ENGATE\s+RAPIDO|ENGATE\s+RÁPIDO|DUPLA\s+ANILHA|PNEUMATICO|PNEUMÁTICO|CONECTOR\s+MACHO\s+PU|CONECTOR\s+FEMEA\s+PU|COTOVELO\s+MACHO\s+GIR\s+PU|UNI(AO|ÃO)\s+PU|MANGUEIRA\s+AZUL\s+PU)\b/i;
  if (_has(u, puLine)) {
    const reduPu = _has(u, /\b(REDU(CAO|ÇÃO))\b/);
    const roscaPu = _has(u, roscaKw);
    let td: TipoDimensional;
    let tr: TipoRegraCodigo;
    if (reduPu) {
      td = 'OD_MM_REDUCAO';
      tr = 'BASE_OD_MM_REDUCAO';
    } else if (roscaPu) {
      td = 'OD_MM_X_ROSCA';
      tr = 'BASE_OD_MM_X_ROSCA';
    } else {
      td = 'OD_MM';
      tr = 'BASE_OD_MM';
    }
    return {
      categoria_produto: 'PRODUTO_TECNICO',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
      observacao: 'Pneumático / PU — medida em mm (sem NPS/schedule industrial).',
    };
  }

  const pvcLine = /\b(PVC\s+MARRON|PVC\s+BRANCO|PVC\s+AZUL|CPVC|PPR)\b/i;
  if (_has(u, pvcLine)) {
    const reduPvc = _has(u, /\b(LUVA\s+REDUC|BUCHA\s+REDUC|REDU(CAO|ÇÃO)|BUCHA\s+REDU)\b/i);
    const td: TipoDimensional = reduPvc ? 'DN_MM_REDUCAO' : 'DN_MM';
    const tr: TipoRegraCodigo = reduPvc ? 'BASE_DN_MM_REDUCAO' : 'BASE_DN_MM';
    let obs = 'Tubulação leve — medidas DN em mm (sem schedule/rosca industrial).';
    if (/\bTUBO\b/i.test(u)) obs += ' Unidade comum: PC ou M (ajuste manual).';
    else if (/\bMANGUEIRA\b/i.test(u)) obs += ' Unidade comum: M (ajuste manual).';
    return {
      categoria_produto: 'PRODUTO_TECNICO',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
      observacao: obs,
    };
  }

  const odKw =
    /\b(OD|DUPLA ANILHA|ANILHA|PORCA|INSERT|UNI(AO|ÃO) DUPLA|UNI(AO|ÃO) REDUTORA|CONECTOR MACHO|CONECTOR FEMEA|CONECTOR FÊMEA|ADAPTADOR RETO)\b/;
  if (_has(u, odKw)) {
    const comRosca = _has(u, roscaKw);
    const td: TipoDimensional = comRosca ? 'OD_POLEGADA_X_ROSCA' : 'OD_POLEGADA';
    const tr = sugerirTipoRegraPorDimensional(td);
    return {
      categoria_produto: 'PRODUTO_TECNICO',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
      observacao: comRosca ? 'OD em polegada com rosca — medida OD + tipo de rosca + medida da rosca.' : 'OD em polegada — medidas da tabela oficial tipo OD.',
    };
  }

  const redu = _has(u, /\b(REDUÇÃO|REDUCAO|REDUTOR)\b/);
  const schKw =
    /\b(SCH\d*|CURVA|TE\s*90|TE\s*45|TE90|TE45|CAP\b|NIPLE\s+(?:REDU\w*\s+)?(?:CONC\w*|EXC\w*|EXEN\w*)|CHANFRAD[OA]|ENCAIXE\s+SOLDA|\bBW\b|PESTANA)\b/;
  const schedulesEncontrados = new Set(
    Array.from(u.matchAll(/\bSCH(?:EDULE)?\s*([0-9]+[A-Z]*|STD|XS|XXS)\b/g)).map((m) => m[1]),
  );
  const doisSchedules = schedulesEncontrados.size >= 2;
  const soldaReducao = redu && (_has(u, schKw) || doisSchedules);
  const roscaReducao = redu && _has(u, roscaKw);
  if (redu) {
    if (roscaReducao && !soldaReducao) {
      const td: TipoDimensional = 'ROSCA_X_ROSCA';
      const tr: TipoRegraCodigo = 'BASE_ROSCA_DUAS_POLEGADAS';
      return {
        categoria_produto: 'PRODUTO_TECNICO',
        tipo_dimensional: td,
        tipo_regra_codigo: tr,
        campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td, tr),
        observacao: 'Redução roscada — duas polegadas NPS + rosca.',
      };
    }
    const td: TipoDimensional = 'REDUCAO_NPS';
    let tr: TipoRegraCodigo;
    let observacao: string;
    if (doisSchedules && roscaReducao) {
      tr = 'BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS';
      observacao =
        'Redução com rosca/extremidade + dois schedules — duas polegadas NPS + rosca/SW + schedule maior e menor (regra 23).';
    } else if (doisSchedules) {
      tr = 'BASE_DOIS_SCHEDULES_DUAS_POLEGADAS';
      observacao =
        'Redução com dois schedules — duas polegadas NPS + schedule maior e menor (regra 22).';
    } else if (roscaReducao && soldaReducao) {
      tr = 'BASE_ROSCA_SCHEDULE_DUAS_POLEGADAS';
      observacao =
        'Redução com extremidade/rosca + schedule — duas polegadas NPS + rosca/SW + schedule (regra 8).';
    } else {
      tr = sugerirTipoRegraPorDimensional(td);
      observacao = 'Redução com schedule — duas polegadas NPS + schedule (regra 6).';
    }
    return {
      categoria_produto: 'PRODUTO_TECNICO',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td, tr),
      observacao,
    };
  }

  if (_has(u, schKw) && !_has(u, roscaKw)) {
    const td: TipoDimensional = 'NPS_SCHEDULE';
    const tr = sugerirTipoRegraPorDimensional(td);
    return {
      categoria_produto: 'PRODUTO_TECNICO',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
      observacao: 'Curva/te/cap/niple com schedule — NPS + schedule.',
    };
  }

  if (_has(u, /\bFLANGE\b/)) {
    const cego = _has(u, /\b(CEGO|LISO|SO\b|SOLTO)\b/);
    const soldaFl = _has(u, /\b(WN|SW|SO SW|LISO SW)\b/);
    const td: TipoDimensional = cego && !soldaFl ? 'FLANGE' : 'NPS_SCHEDULE';
    const tr = sugerirTipoRegraPorDimensional(td);
    return {
      categoria_produto: 'PRODUTO_TECNICO',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
      observacao: soldaFl
        ? 'Flange soldável (WN/SW etc.) — costuma exigir schedule; pode mudar para Flange simples se não usar SCH.'
        : 'Flange cego/liso/SO — em geral só NPS nominal.',
    };
  }

  if (_has(u, /\bTUBO\b/)) {
    const odMm = _has(u, /\b(ASTM A-269|S\/C|C\/C|OD)\b/i);
    const npsSch = _has(u, /\b(API 5L|A-106|SCH|NBR5580|NBR5590)\b/);
    if (odMm && !npsSch) {
      const td: TipoDimensional = 'OD_MM_X_ESPESSURA_X_COMPRIMENTO';
      const tr = sugerirTipoRegraPorDimensional(td);
      return {
        categoria_produto: 'PRODUTO_TECNICO',
        tipo_dimensional: td,
        tipo_regra_codigo: tr,
        campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
        observacao: 'Tubo OD mm — OD + espessura (+ comprimento).',
      };
    }
    if (npsSch) {
      const td: TipoDimensional = 'NPS_SCHEDULE';
      const tr = sugerirTipoRegraPorDimensional(td);
      return {
        categoria_produto: 'PRODUTO_TECNICO',
        tipo_dimensional: td,
        tipo_regra_codigo: tr,
        campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
        observacao: 'Tubo linha API/NBR com schedule — NPS + SCH.',
      };
    }
  }

  if (_has(u, /\bVALVULA ESFERA\b/) || _has(u0, /^(VEM|VEB|VET)\b/)) {
    const flangeada = _has(u, /\b(FLANGEADA|FL\s*ANSI|ANSI|DIN|PN\d+)\b/);
    const roscada = _has(u, roscaKw);
    const fabValv = _has(
      u,
      /\b(JEFFERSON|DANFOSS|VALMICRO|SOLENOIDE|ATUADOR|CONECTOR CABO)\b/,
    );
    if (fabValv) {
      const td: TipoDimensional = 'MANUAL';
      const tr: TipoRegraCodigo = 'MANUAL_FABRICANTE';
      return {
        categoria_produto: 'MANUAL_FABRICANTE',
        tipo_dimensional: td,
        tipo_regra_codigo: tr,
        campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
        observacao: 'Válvula com referência de fabricante — código manual.',
      };
    }
    if (flangeada) {
      const td: TipoDimensional = 'VALVULA';
      const tr: TipoRegraCodigo = 'BASE_POLEGADA';
      return {
        categoria_produto: 'PRODUTO_TECNICO',
        tipo_dimensional: td,
        tipo_regra_codigo: tr,
        campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
        observacao: 'Válvula flangeada — em geral NPS nominal (ajuste se usar schedule).',
      };
    }
    if (roscada) {
      const td: TipoDimensional = 'NPS_X_ROSCA';
      const tr = sugerirTipoRegraPorDimensional(td);
      return {
        categoria_produto: 'PRODUTO_TECNICO',
        tipo_dimensional: td,
        tipo_regra_codigo: tr,
        campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
        observacao: 'Válvula roscada — NPS × rosca.',
      };
    }
    const td: TipoDimensional = 'VALVULA';
    const tr: TipoRegraCodigo = 'BASE_POLEGADA';
    return {
      categoria_produto: 'PRODUTO_TECNICO',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
      observacao: 'Válvula esfera — refine NPS/schedule/rosca conforme o modelo.',
    };
  }

  if (_has(u, roscaKw) && !_has(u, odKw)) {
    const td: TipoDimensional = 'NPS_X_ROSCA';
    const tr = sugerirTipoRegraPorDimensional(td);
    return {
      categoria_produto: 'PRODUTO_TECNICO',
      tipo_dimensional: td,
      tipo_regra_codigo: tr,
      campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
      observacao: 'Conexão roscada (BSP/NPT etc.) sem OD dedicado — NPS × rosca.',
    };
  }

  const td: TipoDimensional = 'SIMPLES';
  const tr = sugerirTipoRegraPorDimensional(td);
  return {
    categoria_produto: 'PRODUTO_TECNICO',
    tipo_dimensional: td,
    tipo_regra_codigo: tr,
    campos_obrigatorios_labels: labelsCamposObrigatorios(flagsPorTipoRegra(tr), td),
    observacao: 'Sem padrão específico — ajuste tipo dimensional e regra manualmente.',
  };
}

/**
 * Combina regra de código + tipo dimensional como o backend em `requisitos_efetivos_produto`
 * (campos que o produto passa a exigir após salvar a família).
 */
export function requisitosMedidasPermitidasModal(
  td: TipoDimensional | undefined | null,
  tipoRegra: string | undefined | null,
): FlagsFamilia {
  const flags = flagsPorTipoRegra(tipoRegra);
  const r: FlagsFamilia = { ...flags };
  const t = (td || 'SIMPLES') as TipoDimensional;
  const tr = normalizarTipoRegra(tipoRegra);

  if (tr === 'BASE_OD_MM_ESPESSURA') {
    return { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: false, usa_polegada_secundaria: false };
  }

  if (tr === 'BASE_OD_POLEGADA_ESPESSURA') {
    return { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: true, usa_polegada_secundaria: false };
  }

  if (['BASE_DN_MM', 'BASE_DN_MM_REDUCAO', 'BASE_OD_MM', 'BASE_OD_MM_REDUCAO'].includes(tr || '')) {
    return { usa_rosca_conexao: false, usa_schedule: false, usa_polegada_principal: false, usa_polegada_secundaria: false };
  }

  const odOuMmSemSchedule: TipoDimensional[] = [
    'OD_POLEGADA',
    'OD_POLEGADA_X_ESPESSURA',
    'OD_POLEGADA_X_ROSCA',
    'OD_MM',
    'DN_MM',
    'DN_MM_REDUCAO',
    'BITOLA_POLEGADA',
    'OD_MM_REDUCAO',
    'OD_MM_X_ROSCA',
    'OD_MM_X_ESPESSURA',
    'OD_MM_X_ESPESSURA_X_COMPRIMENTO',
    'CHAPA_MM',
    'CHAPA_FURO_MM',
    'BARRA_CHATA_MM',
    'METALON_MM',
    'PERFIL_RETANGULAR_MM',
    'CANTONEIRA_MM',
    'DIMENSIONAL_LIVRE_CONTROLADO',
  ];
  if (odOuMmSemSchedule.includes(t)) {
    r.usa_schedule = false;
  }

  if (t === 'NPS_SCHEDULE') {
    r.usa_schedule = true;
    r.usa_polegada_principal = true;
  }
  if (t === 'REDUCAO_NPS') {
    r.usa_schedule = true;
    r.usa_polegada_principal = true;
    r.usa_polegada_secundaria = true;
  }
  if (t === 'NPS_X_ROSCA' || t === 'ROSCA_X_ROSCA') {
    r.usa_rosca_conexao = true;
    r.usa_polegada_principal = true;
    r.usa_schedule = false;
  }
  if (t === 'ROSCA_X_ROSCA') {
    r.usa_polegada_secundaria = true;
  }
  if (familiaEhEspigaoFlangeNps(t, tipoRegra)) {
    r.usa_rosca_conexao = false;
    r.usa_schedule = false;
    r.usa_polegada_principal = true;
    r.usa_polegada_secundaria = true;
  }
  if (t === 'OD_POLEGADA') {
    r.usa_polegada_principal = true;
    r.usa_polegada_secundaria = false;
  }
  if (t === 'OD_POLEGADA_X_ESPESSURA') {
    r.usa_polegada_principal = true;
    r.usa_polegada_secundaria = false;
    r.usa_schedule = false;
  }
  if (t === 'OD_POLEGADA_X_ROSCA') {
    r.usa_rosca_conexao = true;
    r.usa_polegada_principal = true;
    r.usa_polegada_secundaria = true;
  }

  const mmSemPolegadaSchedule: TipoDimensional[] = [
    'OD_MM',
    'DN_MM',
    'DN_MM_REDUCAO',
    'OD_MM_REDUCAO',
    'OD_MM_X_ESPESSURA',
    'OD_MM_X_ESPESSURA_X_COMPRIMENTO',
    'CHAPA_MM',
    'CHAPA_FURO_MM',
    'BARRA_CHATA_MM',
    'METALON_MM',
    'PERFIL_RETANGULAR_MM',
    'CANTONEIRA_MM',
    'DIMENSIONAL_LIVRE_CONTROLADO',
  ];
  if (mmSemPolegadaSchedule.includes(t)) {
    r.usa_polegada_principal = false;
    r.usa_polegada_secundaria = false;
    r.usa_rosca_conexao = false;
    r.usa_schedule = false;
  }
  if (t === 'BITOLA_POLEGADA') {
    r.usa_polegada_principal = true;
    r.usa_polegada_secundaria = false;
    r.usa_rosca_conexao = false;
    r.usa_schedule = false;
  }
  if (t === 'OD_MM_X_ROSCA') {
    r.usa_rosca_conexao = true;
    r.usa_polegada_principal = true;
    r.usa_polegada_secundaria = false;
    r.usa_schedule = false;
  }
  if (t === 'CANTONEIRA_POLEGADA') {
    r.usa_polegada_principal = true;
    r.usa_polegada_secundaria = true;
    r.usa_rosca_conexao = false;
    r.usa_schedule = false;
  }
  return r;
}

export function tipoMedidaPrincipalPorDimensional(td: TipoDimensional | undefined | null): 'NPS' | 'OD' | undefined {
  if (!td) return undefined;
  if (td === 'OD_POLEGADA' || td === 'OD_POLEGADA_X_ESPESSURA' || td === 'OD_POLEGADA_X_ROSCA') return 'OD';
  if (
    td === 'NPS' ||
    td === 'NPS_SCHEDULE' ||
    td === 'REDUCAO_NPS' ||
    td === 'NPS_X_ROSCA' ||
    td === 'FLANGE' ||
    td === 'ESPIGAO_X_FLANGE' ||
    td === 'VALVULA' ||
    td === 'MANOMETRO' ||
    td === 'JUNTA_EXPANSAO' ||
    td === 'ROSCA' ||
    td === 'ROSCA_X_ROSCA'
  )
    return 'NPS';
  return undefined;
}

export function tipoMedidaSecundariaPorDimensional(td: TipoDimensional | undefined | null): 'NPS' | 'OD' | undefined {
  if (!td) return undefined;
  if (
    td === 'OD_POLEGADA_X_ROSCA' ||
    td === 'REDUCAO_NPS' ||
    td === 'NPS' ||
    td === 'NPS_SCHEDULE' ||
    td === 'NPS_X_ROSCA' ||
    td === 'ROSCA_X_ROSCA' ||
    td === 'ESPIGAO_X_FLANGE'
  )
    return 'NPS';
  return undefined;
}

/** Regras de código válidas para o tipo dimensional (espelha validar_tipo_dimensional_x_regra no backend). */
export function regrasCodigoCompativeisComDimensional(
  td: TipoDimensional | undefined | null,
): TipoRegraCodigo[] | null {
  switch (td) {
    case 'REDUCAO_NPS':
      return [
        'BASE_SCHEDULE_DUAS_POLEGADAS',
        'BASE_ROSCA_SCHEDULE_DUAS_POLEGADAS',
        'BASE_DOIS_SCHEDULES_DUAS_POLEGADAS',
        'BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS',
      ];
    case 'NPS_SCHEDULE':
      return [
        'BASE_SCHEDULE_POLEGADA',
        'BASE_SCHEDULE_DUAS_POLEGADAS',
        'BASE_ROSCA_SCHEDULE_POLEGADA',
        'BASE_ROSCA_SCHEDULE_DUAS_POLEGADAS',
        'BASE_DOIS_SCHEDULES_DUAS_POLEGADAS',
        'BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS',
      ];
    case 'NPS_X_ROSCA':
    case 'MANOMETRO':
      return ['BASE_ROSCA_POLEGADA'];
    case 'ROSCA_X_ROSCA':
    case 'OD_POLEGADA_X_ROSCA':
      return ['BASE_ROSCA_DUAS_POLEGADAS'];
    case 'OD_POLEGADA':
      return ['BASE_POLEGADA', 'UNDERSCORE_POLEGADA'];
    case 'OD_POLEGADA_X_ESPESSURA':
      return ['BASE_OD_POLEGADA_ESPESSURA'];
    case 'DN_MM':
      return ['BASE_DN_MM'];
    case 'DN_MM_REDUCAO':
      return ['BASE_DN_MM_REDUCAO'];
    case 'BITOLA_POLEGADA':
      return ['BASE_BITOLA_POLEGADA'];
    case 'OD_MM':
      return ['BASE_OD_MM', 'BASE_OD_MM_ESPESSURA'];
    case 'OD_MM_REDUCAO':
      return ['BASE_OD_MM_REDUCAO'];
    case 'OD_MM_X_ROSCA':
      return ['BASE_OD_MM_X_ROSCA'];
    case 'OD_MM_X_ESPESSURA':
    case 'OD_MM_X_ESPESSURA_X_COMPRIMENTO':
      return ['BASE_OD_MM_ESPESSURA'];
    case 'ESPIGAO_X_FLANGE':
      return ['BASE_ESPIGAO_FLANGE_NPS'];
    case 'JUNTA_VEDACAO':
      return ['BASE_JUNTA_VEDACAO'];
    case 'JUNTA_EXPANSAO':
      return ['BASE_JUNTA_EXPANSAO'];
    case 'MANUAL':
      return ['MANUAL_FABRICANTE'];
    default:
      return null;
  }
}

/** Exemplo legível do código gerado pela combinação atual da seção "Como o código é montado". */
export function exemploCodigoRegraFamilia(params: {
  codigoFigura?: string | null;
  tipoRegraCodigo: TipoRegraCodigo;
  tipoDimensional?: TipoDimensional | null;
  separador?: string | null;
}): string {
  const fig = (params.codigoFigura || '').trim() || '0153';
  const sep = (params.separador || '.').slice(0, 1) || '.';
  const td = params.tipoDimensional;
  if (td === 'MANOMETRO') return `${fig}BSPM100${sep}04`;
  if (td === 'CHAPA_MM') return `${fig}${sep}3P2X1000X2000`;
  if (td === 'CHAPA_FURO_MM') return `${fig}${sep}F13X3P2X1000X2000`;
  if (td === 'BARRA_CHATA_MM') return `${fig}${sep}50X6`;
  if (td === 'METALON_MM' || td === 'PERFIL_RETANGULAR_MM') return `${fig}${sep}50X30X2`;
  if (td === 'CANTONEIRA_MM') return `${fig}${sep}40X4`;
  if (td === 'CANTONEIRA_POLEGADA') return `${fig}${sep}P09X02`;
  if (td === 'DIMENSIONAL_LIVRE_CONTROLADO') return `${fig}${sep}100X50X3`;
  switch (params.tipoRegraCodigo) {
    case 'BASE_POLEGADA':
      return `${fig}${sep}06`;
    case 'BASE_ROSCA_POLEGADA':
      return `${fig}N${sep}06`;
    case 'BASE_DUAS_POLEGADAS':
      return `${fig}${sep}0908`;
    case 'BASE_ROSCA_DUAS_POLEGADAS':
      return `${fig}N${sep}0908`;
    case 'BASE_SCHEDULE_POLEGADA':
      return `${fig}40${sep}09`;
    case 'BASE_SCHEDULE_DUAS_POLEGADAS':
      return `${fig}40${sep}0908`;
    case 'BASE_ROSCA_SCHEDULE_POLEGADA':
      return `${fig}S40${sep}09`;
    case 'BASE_ROSCA_SCHEDULE_DUAS_POLEGADAS':
      return `${fig}S40${sep}0908`;
    case 'BASE_DOIS_SCHEDULES_DUAS_POLEGADAS':
      return `${fig}40X80${sep}0908`;
    case 'BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS':
      return `${fig}S40X80${sep}0908`;
    case 'UNDERSCORE_POLEGADA':
      return `${fig}_006`;
    case 'BASE_OD_MM_ESPESSURA':
      return `${fig}OD${sep}1002`;
    case 'BASE_OD_POLEGADA_ESPESSURA':
      return `${fig}OD${sep}040150`;
    case 'BASE_ESPIGAO_FLANGE_NPS':
      return `${fig}${sep}E06F04`;
    case 'BASE_DN_MM':
      return `${fig}${sep}050`;
    case 'BASE_DN_MM_REDUCAO':
      return `${fig}${sep}050025`;
    case 'BASE_BITOLA_POLEGADA':
      return `${fig}${sep}05`;
    case 'BASE_OD_MM':
      return `${fig}${sep}008`;
    case 'BASE_OD_MM_REDUCAO':
      return `${fig}${sep}010006`;
    case 'BASE_OD_MM_X_ROSCA':
      return `${fig}${sep}008N04`;
    case 'BASE_JUNTA_VEDACAO':
      return `${fig}${sep}015X030X003`;
    case 'BASE_JUNTA_EXPANSAO':
      return `${fig}${sep}04X150`;
    case 'MANUAL_FABRICANTE':
      return 'Código manual informado no Produto';
    default:
      return `${fig}${sep}01`;
  }
}

/** Exemplo de código dimensional para prévia de família. */
export function exemploCodigoDimensionalFamilia(
  td: TipoDimensional | undefined | null,
  codigoFigura: string | undefined | null,
): string | null {
  const fig = (codigoFigura || 'FIG').trim();
  if (td === 'OD_POLEGADA_X_ESPESSURA') return `${fig}OD.040150 (OD 1/2" + 1,50 mm)`;
  if (td === 'NPS_SCHEDULE') return `${fig}40.06`;
  if (td === 'CHAPA_MM') return `${fig}.3P2X1000X2000`;
  if (td === 'CHAPA_FURO_MM') return `${fig}.F13X3P2X1000X2000`;
  if (td === 'BARRA_CHATA_MM') return `${fig}.50X6`;
  if (td === 'METALON_MM' || td === 'PERFIL_RETANGULAR_MM') return `${fig}.50X30X2`;
  if (td === 'CANTONEIRA_MM') return `${fig}.40X4`;
  if (td === 'CANTONEIRA_POLEGADA') return `${fig}.P09X02`;
  if (td === 'DIMENSIONAL_LIVRE_CONTROLADO') return `${fig}.100X50X3`;
  return null;
}

/** Exemplo de descrição dimensional para prévia no modal de família. */
export function exemploDescricaoDimensionalFamilia(td: TipoDimensional | undefined | null): string | null {
  if (td === 'OD_POLEGADA_X_ESPESSURA') return 'OD 1/2" x 1,50 mm';
  return null;
}
