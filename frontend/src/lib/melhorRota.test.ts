import { describe, expect, it } from 'vitest';
import { kmDoGiro, sugerirMelhorRota } from './melhorRota';
import { trechosNavegarPelaRota } from './navegacaoRota';
import type { EmpresaSaidaRota, ParadaRota } from '@/types/expedicao';

const empresa: EmpresaSaidaRota = {
  id: 1,
  nome: 'Nexus Valvulas',
  endereco: 'R MIGUEL LANGONE, 341, ITAQUERA - SAO PAULO/SP - CEP 08215-330',
  endereco_completo: true,
  bairro: 'ITAQUERA',
  cidade: 'SAO PAULO',
  uf: 'SP',
  cep: '08215-330',
  latitude: '-23.5423',
  longitude: '-46.4712',
  fonte: 'bairro',
};

function parada(
  id: number,
  nome: string,
  latitude: string,
  longitude: string,
  extra: Partial<ParadaRota> = {},
): ParadaRota {
  return {
    id,
    status: 'AGUARDANDO_SEPARACAO',
    destino_nome: nome,
    endereco: `${nome}, Sao Paulo/SP`,
    endereco_completo: true,
    destino_latitude: latitude,
    destino_longitude: longitude,
    fonte_localizacao: 'endereco',
    ...extra,
  } as ParadaRota;
}

// Fora de ordem de propósito, saindo de Itaquera.
const paradas = [
  parada(1, 'Santo Amaro', '-23.6520', '-46.7100'),
  parada(2, 'Se', '-23.5504', '-46.6331'),
  parada(3, 'Sao Miguel Paulista', '-23.4980', '-46.4440'),
  parada(4, 'Av Paulista', '-23.5649', '-46.6519'),
  parada(5, 'Tatuape', '-23.5400', '-46.5750'),
];

describe('melhor rota do dia', () => {
  it('sugere ordem saindo da empresa e voltando, com km menor', () => {
    const sugestao = sugerirMelhorRota(paradas, empresa);
    expect(sugestao).not.toBeNull();
    const nomes = sugestao!.depois.map((p) => p.destino_nome);
    expect(nomes.indexOf('Sao Miguel Paulista')).toBeLessThan(
      nomes.indexOf('Santo Amaro'),
    );
    expect(nomes.indexOf('Tatuape')).toBeLessThan(nomes.indexOf('Santo Amaro'));
    expect(sugestao!.kmDepois).toBeLessThan(sugestao!.kmAntes);
    expect(sugestao!.mudou).toBe(true);
    expect(sugestao!.aproximada).toBe(true); // empresa localizada pelo bairro
  });

  it('parada sem localização vai para o fim e concluída não entra', () => {
    const semEndereco = parada(6, 'Sem Endereco', '', '', {
      endereco: '',
      endereco_completo: false,
    });
    const entregue = parada(7, 'Ja Entregue', '-23.5500', '-46.6000', {
      status: 'ENTREGUE_CLIENTE',
    });
    const sugestao = sugerirMelhorRota([...paradas, semEndereco, entregue], empresa);
    expect(sugestao!.depois[sugestao!.depois.length - 1].id).toBe(6);
    expect(sugestao!.semLocalizacao.map((p) => p.id)).toEqual([6]);
    expect(sugestao!.depois.map((p) => p.id)).not.toContain(7);
    // Ordem completa para salvar mantém a concluída onde estava.
    expect(sugestao!.idsOrdemCompleta[0]).toBe(7);
  });

  it('sem coordenada da empresa não inventa ordem', () => {
    expect(sugerirMelhorRota(paradas, { ...empresa, latitude: '', longitude: '' }))
      .toBeNull();
    expect(sugerirMelhorRota(paradas, null)).toBeNull();
  });

  it('km do giro conta ida e volta para a empresa', () => {
    const origem = { latitude: -23.5423, longitude: -46.4712 };
    const tatuape = { latitude: -23.54, longitude: -46.575 };
    expect(kmDoGiro(origem, [tatuape])).toBeGreaterThan(15);
    expect(kmDoGiro(origem, [tatuape])).toBeLessThan(35);
    expect(kmDoGiro(origem, [])).toBe(0);
  });

  it('Maps sai da empresa, passa em todas e volta para a empresa', () => {
    const trechos = trechosNavegarPelaRota(paradas, empresa);
    expect(trechos).toHaveLength(1);
    const link = decodeURIComponent(trechos[0].link);
    expect(link).toContain('origin=Nexus Valvulas - R MIGUEL LANGONE, 341');
    expect(link).toContain('destination=Nexus Valvulas - R MIGUEL LANGONE, 341');
    expect(link).toContain('waypoints=');
    paradas.forEach((p) => expect(link).toContain(p.destino_nome));
  });

  it('acima do limite do Maps divide em trechos que se encadeiam', () => {
    const muitas = Array.from({ length: 12 }, (_, i) =>
      parada(100 + i, `Parada ${i + 1}`, '-23.5500', '-46.6000'),
    );
    const trechos = trechosNavegarPelaRota(muitas, empresa);
    expect(trechos.map((t) => t.rotulo)).toEqual([
      'Navegar trecho 1/2',
      'Navegar trecho 2/2',
    ]);
    const primeiro = decodeURIComponent(trechos[0].link);
    const segundo = decodeURIComponent(trechos[1].link);
    expect(primeiro).toContain('origin=Nexus Valvulas');
    expect(primeiro).toContain('destination=Parada 10');
    expect(segundo).toContain('origin=Parada 10');
    expect(segundo).toContain('Parada 11');
    expect(segundo).toContain('Parada 12');
    expect(segundo).toContain('destination=Nexus Valvulas');
    // Nenhum trecho passa de 9 pontos no caminho.
    trechos.forEach((t) => {
      const pontos = decodeURIComponent(t.link).split('waypoints=')[1]
        ?.split('&')[0].split('|') || [];
      expect(pontos.length).toBeLessThanOrEqual(9);
    });
  });

  it('parada concluída e sem endereço ficam fora do mapa', () => {
    const lista = [
      ...paradas,
      parada(6, 'Sem Endereco', '', '', { endereco: '', endereco_completo: false }),
      parada(7, 'Ja Entregue', '-23.5500', '-46.6000', { status: 'ENTREGUE_CLIENTE' }),
    ];
    const link = decodeURIComponent(trechosNavegarPelaRota(lista, empresa)[0].link);
    expect(link).not.toContain('Sem Endereco');
    expect(link).not.toContain('Ja Entregue');
  });
});
