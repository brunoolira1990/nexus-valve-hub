import { describe, expect, it } from 'vitest';
import {
  analisarLimiteDescricaoXProd,
  montarPreviaMoldeFamilia,
  normalizarOrtografiaMolde,
} from './familiaMoldeDescricao';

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
});
