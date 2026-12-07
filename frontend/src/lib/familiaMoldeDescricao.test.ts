import { describe, expect, it } from 'vitest';
import {
  analisarLimiteDescricaoXProd,
  montarPreviaMoldeFamilia,
  normalizarComplementoTecnico,
  normalizarOrtografiaMolde,
  separarBaseEComplementoMolde,
} from './familiaMoldeDescricao';
import {
  OPCOES_TIPO_DIMENSIONAL,
  exemploCodigoDimensionalFamilia,
  exemploCodigoRegraFamilia,
  flagsPorTipoRegra,
  labelsCamposObrigatorios,
  regrasCodigoCompativeisComDimensional,
  sugerirConfiguracaoFamilia,
} from './familiaRegra';

describe('familiaMoldeDescricao (SPEC H)', () => {
  it('corrige ortografia centralizada (GAVALNIZADO, CONCETRICA, EXCETRICA, NIPEL)', () => {
    expect(normalizarOrtografiaMolde('BUCHA REDUCAO GAVALNIZADO 150#')).toBe(
      'BUCHA REDUCAO GALVANIZADO 150#',
    );
    expect(normalizarOrtografiaMolde('NIPEL REDUCCAO CONCETRICA')).toBe(
      'NIPLE REDUCAO CONCENTRICA',
    );
    expect(normalizarOrtografiaMolde('REDUCAO EXCETRICA')).toBe('REDUCAO EXCENTRICA');
  });

  it('monta prévia estruturada de NIPLE REDUÇÃO sem duplicar material', () => {
    expect(
      montarPreviaMoldeFamilia({
        descricao_base: 'NIPLE REDUCAO',
        tipo_peca: 'CONCENTRICA',
        material_nome: 'Aço Inox 316',
        pressao_base: '3000#',
        norma_base: 'ASME B16.11',
      }),
    ).toBe('NIPLE REDUCAO CONCENTRICA ACO INOX 316 3000# ASME B16.11');

    expect(
      montarPreviaMoldeFamilia({
        descricao_base: 'NIPLE REDUCAO LATAO BSP',
        material_nome: 'Latão',
      }),
    ).toBe('NIPLE REDUCAO LATAO BSP');
  });

  it('classifica faixas fiscais <=100 ok, 101..120 aviso e >120 bloqueio', () => {
    const ok = analisarLimiteDescricaoXProd('A'.repeat(100));
    expect(ok.nivel).toBe('ok');
    expect(ok.contagem).toBe('100/120');
    expect(ok.excedeLimite).toBe(false);

    const aviso = analisarLimiteDescricaoXProd('A'.repeat(101));
    expect(aviso.nivel).toBe('aviso');
    expect(aviso.contagem).toBe('101/120');
    expect(aviso.excedeLimite).toBe(false);

    const bloq = analisarLimiteDescricaoXProd('A'.repeat(121));
    expect(bloq.nivel).toBe('bloqueio');
    expect(bloq.contagem).toBe('121/120');
    expect(bloq.excedeLimite).toBe(true);
    expect(bloq.mensagem).toContain('infAdProd');
  });

  it('sugere regra de código com dois schedules para niple redução SCH40/SCH80 sem depender de complemento', () => {
    const ref =
      'NIPLE REDUÇÃO EXENTRICO AÇO CARBONO FORJADO,ESTREMIDADE MAIOR CHANFRADA SCH40, ESTREMIDADE MENOR PLANA/LISA PREPARADO PARA ENCAIXE SOLDA SCH80 Ø2"X Ø1.1/2"';
    expect(normalizarOrtografiaMolde('NIPLE REDUCAO EXENTRICO ESTREMIDADE MAIOR')).toBe(
      'NIPLE REDUCAO EXCENTRICO EXTREMIDADE MAIOR',
    );
    expect(
      separarBaseEComplementoMolde('NIPLE REDUCAO EXENTRICO || ESTREMIDADE MAIOR CHANFRADA SCH40'),
    ).toEqual(['NIPLE REDUCAO EXENTRICO', 'ESTREMIDADE MAIOR CHANFRADA SCH40']);
    expect(normalizarComplementoTecnico('ESTREMIDADE MAIOR CHANFRADA SCH40')).toBe(
      'EXTREMIDADE MAIOR CHANFRADA SCH40',
    );

    // Dois schedules distintos na redução -> Regra 22 (BASE_DOIS_SCHEDULES_DUAS_POLEGADAS)
    const sug = sugerirConfiguracaoFamilia(ref);
    expect(sug.categoria_produto).toBe('PRODUTO_TECNICO');
    expect(sug.tipo_dimensional).toBe('REDUCAO_NPS');
    expect(sug.tipo_regra_codigo).toBe('BASE_DOIS_SCHEDULES_DUAS_POLEGADAS');
    expect(sug.campos_obrigatorios_labels).toEqual(
      expect.arrayContaining([
        'Schedule maior (extremidade principal)',
        'Schedule menor (extremidade secundária)',
      ]),
    );

    // Dois schedules + SW/rosca -> Regra 23 (BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS)
    const sugComSw2Sch = sugerirConfiguracaoFamilia(
      'NIPLE REDUCAO EXCENTRICO ACO CARBONO FORJADO SW SCH40 X SCH80',
    );
    expect(sugComSw2Sch.tipo_dimensional).toBe('REDUCAO_NPS');
    expect(sugComSw2Sch.tipo_regra_codigo).toBe('BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS');

    // Um único schedule -> preserva regras 6 e 8
    const sug1Sch = sugerirConfiguracaoFamilia('NIPLE REDUCAO CONCENTRICO ACO CARBONO SCH 40');
    expect(sug1Sch.tipo_dimensional).toBe('REDUCAO_NPS');
    expect(sug1Sch.tipo_regra_codigo).toBe('BASE_SCHEDULE_DUAS_POLEGADAS');

    const sugComSw = sugerirConfiguracaoFamilia('NIPLE REDUCAO EXCENTRICO ACO CARBONO FORJADO SW SCH80');
    expect(sugComSw.tipo_dimensional).toBe('REDUCAO_NPS');
    expect(sugComSw.tipo_regra_codigo).toBe('BASE_ROSCA_SCHEDULE_DUAS_POLEGADAS');

    expect(regrasCodigoCompativeisComDimensional('REDUCAO_NPS')).toEqual([
      'BASE_SCHEDULE_DUAS_POLEGADAS',
      'BASE_ROSCA_SCHEDULE_DUAS_POLEGADAS',
      'BASE_DOIS_SCHEDULES_DUAS_POLEGADAS',
      'BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS',
    ]);
    expect(
      exemploCodigoRegraFamilia({
        codigoFigura: '0153',
        tipoRegraCodigo: 'BASE_SCHEDULE_DUAS_POLEGADAS',
        tipoDimensional: 'REDUCAO_NPS',
        separador: '.',
      }),
    ).toBe('015340.0908');
    expect(
      exemploCodigoRegraFamilia({
        codigoFigura: '0153',
        tipoRegraCodigo: 'BASE_DOIS_SCHEDULES_DUAS_POLEGADAS',
        tipoDimensional: 'REDUCAO_NPS',
        separador: '.',
      }),
    ).toBe('015340X80.0908');
    expect(
      exemploCodigoRegraFamilia({
        codigoFigura: '0153',
        tipoRegraCodigo: 'BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS',
        tipoDimensional: 'REDUCAO_NPS',
        separador: '.',
      }),
    ).toBe('0153S40X80.0908');

    expect(
      montarPreviaMoldeFamilia({
        descricao_base: 'NIPLE REDUCAO EXCENTRICO [MATERIAL] [SCH1] X [SCH2] [P1] X [P2]',
        material_nome: 'Aço Carbono Forjado',
      }),
    ).toBe('NIPLE REDUCAO EXCENTRICO ACO CARBONO FORJADO [SCH1] X [SCH2] [P1] X [P2]');
  });

  it('expande siglas VEM/VEB/VET e não anexa conexao_base fora de placeholders', () => {
    expect(
      montarPreviaMoldeFamilia({
        descricao_base: 'VEM ACO INOX 316',
        pressao_base: '1000 WOG',
        conexao_base: 'ROSCADA BSP',
      }),
    ).toBe('VALVULA ESFERA MONOBLOCO ACO INOX 316 1000 WOG');

    expect(
      montarPreviaMoldeFamilia({
        descricao_base: 'VET FLANGEADA [CONEXAO]',
        conexao_base: 'ANSI 150#',
      }),
    ).toBe('VALVULA ESFERA TRIPARTIDA FLANGEADA ANSI 150#');
  });

  it('Fase 4: inclui PERFIL_RETANGULAR_MM, corrige heurística de MANOMETRO e cobre materiais dimensionais', () => {
    expect(OPCOES_TIPO_DIMENSIONAL.some((o) => o.value === 'PERFIL_RETANGULAR_MM')).toBe(true);

    const sugMan = sugerirConfiguracaoFamilia('MANOMETRO TOTAL INOX 304 CAIXA SECA');
    expect(sugMan.categoria_produto).toBe('PRODUTO_TECNICO');
    expect(sugMan.tipo_dimensional).toBe('MANOMETRO');
    expect(sugMan.tipo_regra_codigo).toBe('BASE_ROSCA_POLEGADA');

    expect(exemploCodigoDimensionalFamilia('NPS_SCHEDULE', '0153')).toBe('015340.06');

    const flags = flagsPorTipoRegra('BASE_POLEGADA');
    expect(labelsCamposObrigatorios(flags, 'CHAPA_MM')).toEqual([
      'Espessura (mm)',
      'Largura (mm)',
      'Comprimento (mm)',
    ]);
    expect(labelsCamposObrigatorios(flags, 'CHAPA_FURO_MM')).toEqual([
      'Furo (mm)',
      'Espessura (mm)',
      'Largura (mm)',
      'Comprimento (mm)',
    ]);
    expect(labelsCamposObrigatorios(flags, 'METALON_MM')).toEqual([
      'Altura (mm)',
      'Largura (mm)',
      'Espessura (mm)',
    ]);
    expect(labelsCamposObrigatorios(flags, 'PERFIL_RETANGULAR_MM')).toEqual([
      'Altura (mm)',
      'Largura (mm)',
      'Espessura (mm)',
    ]);
    expect(labelsCamposObrigatorios(flags, 'CANTONEIRA_POLEGADA')).toEqual([
      'Aba em polegada',
      'Espessura em polegada',
    ]);
    expect(labelsCamposObrigatorios(flags, 'DIMENSIONAL_LIVRE_CONTROLADO')).toEqual([
      'Código da dimensão',
      'Descrição da dimensão',
    ]);

    expect(
      exemploCodigoRegraFamilia({
        codigoFigura: 'CH01',
        tipoRegraCodigo: 'BASE_POLEGADA',
        tipoDimensional: 'CHAPA_FURO_MM',
      }),
    ).toBe('CH01.F13X3P2X1000X2000');
    expect(
      exemploCodigoRegraFamilia({
        codigoFigura: 'CP01',
        tipoRegraCodigo: 'BASE_POLEGADA',
        tipoDimensional: 'CANTONEIRA_POLEGADA',
      }),
    ).toBe('CP01.P09X02');
    expect(
      exemploCodigoRegraFamilia({
        codigoFigura: 'PR01',
        tipoRegraCodigo: 'BASE_POLEGADA',
        tipoDimensional: 'PERFIL_RETANGULAR_MM',
      }),
    ).toBe('PR01.50X30X2');
    expect(
      exemploCodigoRegraFamilia({
        codigoFigura: '0153',
        tipoRegraCodigo: 'BASE_SCHEDULE_POLEGADA',
        tipoDimensional: 'NPS_SCHEDULE',
      }),
    ).toBe('015340.09');

    const sugMet = sugerirConfiguracaoFamilia('METALON ACO CARBONO');
    expect(sugMet.tipo_dimensional).toBe('METALON_MM');
    expect(sugMet.campos_obrigatorios_labels).toEqual([
      'Altura (mm)',
      'Largura (mm)',
      'Espessura (mm)',
    ]);
    expect(sugMet.observacao).toContain('altura × largura × espessura');
  });
});
