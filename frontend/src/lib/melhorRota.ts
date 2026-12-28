import type { EmpresaSaidaRota, ParadaRota } from '@/types/expedicao';

/**
 * Melhor rota do dia (27/12/2026): sair da empresa, passar nas paradas
 * na melhor ordem pelo endereço e voltar para a empresa.
 *
 * A conta roda NO APARELHO, com as coordenadas guardadas na rota salva
 * — por isso ordenar funciona sem internet. Endereço novo, ainda sem
 * coordenada guardada, precisa de internet uma vez para ser localizado
 * (o escritório guarda a coordenada e ela volta na rota). A mesma
 * conta existe no escritório (melhor_rota_service.py) para localizar
 * endereços e conferir o km estimado.
 *
 * Km estimado = linha reta entre os pontos x 1,3 (rua não é reta).
 * Serve para comparar ordens; a tela diz "cerca de".
 */

export const FATOR_RUA = 1.3;

export type Ponto = { latitude: number; longitude: number };

const CONCLUIDAS = [
  'ENTREGUE_CLIENTE',
  'ENTREGUE_TRANSPORTADORA',
  'RETIRADO_FORNECEDOR',
  'CANCELADO',
];

export function pontoDaParada(parada: ParadaRota): Ponto | null {
  const latitude = Number(parada.destino_latitude);
  const longitude = Number(parada.destino_longitude);
  if (!parada.destino_latitude || !parada.destino_longitude) return null;
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) return null;
  return { latitude, longitude };
}

export function pontoDaEmpresa(
  empresa: EmpresaSaidaRota | null | undefined,
): Ponto | null {
  if (!empresa?.latitude || !empresa?.longitude) return null;
  const latitude = Number(empresa.latitude);
  const longitude = Number(empresa.longitude);
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) return null;
  return { latitude, longitude };
}

export function distanciaKm(a: Ponto, b: Ponto): number {
  const raio = 6371;
  const lat1 = (a.latitude * Math.PI) / 180;
  const lat2 = (b.latitude * Math.PI) / 180;
  const dlat = lat2 - lat1;
  const dlng = ((b.longitude - a.longitude) * Math.PI) / 180;
  const h =
    Math.sin(dlat / 2) ** 2 +
    Math.cos(lat1) * Math.cos(lat2) * Math.sin(dlng / 2) ** 2;
  return 2 * raio * Math.asin(Math.sqrt(h));
}

/** Km estimado saindo da empresa, passando nos pontos e voltando. */
export function kmDoGiro(origem: Ponto, pontos: Ponto[]): number {
  if (pontos.length === 0) return 0;
  const caminho = [origem, ...pontos, origem];
  let total = 0;
  for (let i = 0; i < caminho.length - 1; i += 1) {
    total += distanciaKm(caminho[i], caminho[i + 1]);
  }
  return Math.round(total * FATOR_RUA * 10) / 10;
}

type PontoParada = { parada: ParadaRota; ponto: Ponto; ordemAtual: number };

/** Vizinho mais próximo saindo da empresa + melhoria 2-opt (giro fechado). */
export function ordenarPontos(origem: Ponto, itens: PontoParada[]): ParadaRota[] {
  const restantes = [...itens];
  const ordem: PontoParada[] = [];
  let atual = origem;
  while (restantes.length > 0) {
    let melhorIndice = 0;
    let melhorDistancia = Infinity;
    restantes.forEach((item, indice) => {
      const distancia = distanciaKm(atual, item.ponto);
      if (
        distancia < melhorDistancia - 1e-9 ||
        (Math.abs(distancia - melhorDistancia) <= 1e-9 &&
          item.ordemAtual < restantes[melhorIndice].ordemAtual)
      ) {
        melhorDistancia = distancia;
        melhorIndice = indice;
      }
    });
    const [proximo] = restantes.splice(melhorIndice, 1);
    ordem.push(proximo);
    atual = proximo.ponto;
  }

  const custo = (seq: PontoParada[]) => {
    const caminho = [origem, ...seq.map((i) => i.ponto), origem];
    let total = 0;
    for (let i = 0; i < caminho.length - 1; i += 1) {
      total += distanciaKm(caminho[i], caminho[i + 1]);
    }
    return total;
  };

  let melhorou = true;
  let voltas = 0;
  while (melhorou && voltas < 50) {
    melhorou = false;
    voltas += 1;
    for (let i = 0; i < ordem.length - 1; i += 1) {
      for (let j = i + 1; j < ordem.length; j += 1) {
        const candidata = [
          ...ordem.slice(0, i),
          ...ordem.slice(i, j + 1).reverse(),
          ...ordem.slice(j + 1),
        ];
        if (custo(candidata) < custo(ordem) - 1e-9) {
          ordem.splice(0, ordem.length, ...candidata);
          melhorou = true;
        }
      }
    }
  }
  return ordem.map((i) => i.parada);
}

export type SugestaoMelhorRota = {
  /** Paradas pendentes na ordem de agora. */
  antes: ParadaRota[];
  /** Paradas pendentes na ordem sugerida (sem localização no fim). */
  depois: ParadaRota[];
  /** Ordem completa para salvar (concluídas primeiro, como já estavam). */
  idsOrdemCompleta: number[];
  kmAntes: number;
  kmDepois: number;
  semLocalizacao: ParadaRota[];
  /** Algum endereço localizado só pelo bairro/CEP: ordem aproximada. */
  aproximada: boolean;
  mudou: boolean;
};

/**
 * Sugestão a partir do que já está no aparelho. Devolve null quando
 * falta a coordenada da empresa (precisa de internet uma vez para
 * localizar, ou completar o endereço da empresa no cadastro).
 */
export function sugerirMelhorRota(
  paradas: ParadaRota[],
  empresa: EmpresaSaidaRota | null | undefined,
): SugestaoMelhorRota | null {
  const origem = pontoDaEmpresa(empresa);
  if (!origem) return null;
  const pendentes = paradas.filter((p) => !CONCLUIDAS.includes(p.status));
  const concluidas = paradas.filter((p) => CONCLUIDAS.includes(p.status));
  const comPonto: PontoParada[] = [];
  const semLocalizacao: ParadaRota[] = [];
  pendentes.forEach((parada, ordemAtual) => {
    const ponto = pontoDaParada(parada);
    if (ponto) comPonto.push({ parada, ponto, ordemAtual });
    else semLocalizacao.push(parada);
  });
  const ordenadas = ordenarPontos(origem, comPonto);
  const depois = [...ordenadas, ...semLocalizacao];
  const mapaPonto = new Map(comPonto.map((i) => [i.parada.id, i.ponto]));
  const pontosAntes = comPonto.map((i) => i.ponto);
  const pontosDepois = depois
    .map((p) => mapaPonto.get(p.id))
    .filter((p): p is Ponto => Boolean(p));
  return {
    antes: pendentes,
    depois,
    idsOrdemCompleta: [
      ...concluidas.map((p) => p.id),
      ...depois.map((p) => p.id),
    ],
    kmAntes: kmDoGiro(origem, pontosAntes),
    kmDepois: kmDoGiro(origem, pontosDepois),
    semLocalizacao,
    aproximada:
      (empresa?.fonte !== '' && empresa?.fonte !== 'endereco') ||
      depois.some(
        (p) => p.fonte_localizacao && p.fonte_localizacao !== 'endereco',
      ),
    mudou: depois.some((p, i) => pendentes[i]?.id !== p.id),
  };
}

export function formatarKm(km: number): string {
  return km.toLocaleString('pt-BR', {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
}
