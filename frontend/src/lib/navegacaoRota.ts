import type { EmpresaSaidaRota, ParadaRota } from '@/types/expedicao';

/**
 * Navegação da rota: um toque abre o aplicativo de mapas do celular já
 * com o destino. O link é montado no aparelho a partir da rota guardada,
 * então funciona mesmo sem internet — quem navega é o aplicativo de
 * mapas (o mapa baixado nele é responsabilidade dele, não do ERP).
 */

export function destinoDaParada(parada: ParadaRota): string {
  // Coordenada só manda quando é do endereço mesmo. Localização pelo
  // bairro/CEP serve para ordenar, não para navegar: o destino no mapa
  // continua sendo o endereço escrito completo do cadastro.
  const coordenadaPrecisa =
    parada.destino_latitude &&
    parada.destino_longitude &&
    (!parada.fonte_localizacao || parada.fonte_localizacao === 'endereco');
  if (coordenadaPrecisa) {
    return `${parada.destino_latitude},${parada.destino_longitude}`;
  }
  return [parada.destino_nome, parada.endereco].filter(Boolean).join(' - ');
}

/** No caminho da rota inteira, o endereço escrito manda (legível e preciso). */
function destinoMapaParada(parada: ParadaRota): string {
  if (parada.endereco_completo && parada.endereco) {
    return [parada.destino_nome, parada.endereco].filter(Boolean).join(' - ');
  }
  return destinoDaParada(parada);
}

/** Sem rua/cidade não abre mapa errado: a tela avisa em linguagem simples. */
export function enderecoDaParadaServeParaNavegar(parada: ParadaRota): boolean {
  if (parada.destino_latitude && parada.destino_longitude) return true;
  return Boolean(parada.endereco_completo && parada.endereco);
}

export function linkNavegarParada(parada: ParadaRota): string {
  const destino = encodeURIComponent(destinoDaParada(parada));
  return `https://www.google.com/maps/dir/?api=1&destination=${destino}&travelmode=driving`;
}

export function linkWazeParada(parada: ParadaRota): string {
  if (
    parada.destino_latitude &&
    parada.destino_longitude &&
    (!parada.fonte_localizacao || parada.fonte_localizacao === 'endereco')
  ) {
    return `https://waze.com/ul?ll=${parada.destino_latitude},${parada.destino_longitude}&navigate=yes`;
  }
  return `https://waze.com/ul?q=${encodeURIComponent(destinoDaParada(parada))}&navigate=yes`;
}

const CONCLUIDAS = ['ENTREGUE_CLIENTE', 'ENTREGUE_TRANSPORTADORA', 'RETIRADO_FORNECEDOR'];

export function paradasPendentesNavegaveis(paradas: ParadaRota[]): ParadaRota[] {
  return paradas.filter(
    (p) => !CONCLUIDAS.includes(p.status) && enderecoDaParadaServeParaNavegar(p),
  );
}

export function destinoDaEmpresa(empresa: EmpresaSaidaRota): string {
  // Endereço escrito completo manda no mapa (preciso); coordenada da
  // ordenação pode ser só do bairro e não pode virar destino.
  return [empresa.nome, empresa.endereco].filter(Boolean).join(' - ');
}

export type TrechoNavegacao = { rotulo: string; link: string };

/**
 * Navegar pela rota (27/12/2026): sai da empresa, passa em TODAS as
 * paradas pendentes na ordem da rota e volta para a empresa, no
 * Google Maps. O Maps aceita até 9 pontos no caminho por link; acima
 * disso a rota é dividida em trechos ("Navegar trecho 1/2", "2/2"),
 * cada trecho começando onde o anterior terminou e o último voltando
 * para a empresa. Sem endereço completo da empresa, mantém o caminho
 * só entre as paradas (a tela avisa para completar o cadastro).
 * Parada sem endereço completo fica fora do mapa (a tela avisa).
 * O link nasce da rota guardada no aparelho: funciona sem internet.
 */
export function trechosNavegarPelaRota(
  paradas: ParadaRota[],
  empresa?: EmpresaSaidaRota | null,
): TrechoNavegacao[] {
  const restantes = paradasPendentesNavegaveis(paradas);
  if (restantes.length === 0) return [];
  const empresaServe = Boolean(empresa?.endereco_completo && empresa?.endereco);
  if (!empresaServe) {
    if (restantes.length === 1) {
      return [{ rotulo: 'Navegar pela rota', link: linkNavegarParada(restantes[0]) }];
    }
    const trecho = restantes.slice(0, 10);
    const destino = encodeURIComponent(destinoMapaParada(trecho[trecho.length - 1]));
    const pontos = trecho
      .slice(0, -1)
      .map((p) => encodeURIComponent(destinoMapaParada(p)))
      .join('%7C');
    return [{
      rotulo: 'Navegar pela rota',
      link: `https://www.google.com/maps/dir/?api=1&destination=${destino}&waypoints=${pontos}&travelmode=driving`,
    }];
  }
  const enderecoEmpresa = destinoDaEmpresa(empresa as EmpresaSaidaRota);
  const trechos: Array<{ origem: string; pontos: string[]; destino: string }> = [];
  let origem = enderecoEmpresa;
  let fila = [...restantes];
  while (fila.length > 9) {
    const parte = fila.slice(0, 10);
    trechos.push({
      origem,
      pontos: parte.slice(0, -1).map(destinoMapaParada),
      destino: destinoMapaParada(parte[parte.length - 1]),
    });
    origem = destinoMapaParada(parte[parte.length - 1]);
    fila = fila.slice(10);
  }
  trechos.push({
    origem,
    pontos: fila.map(destinoMapaParada),
    destino: enderecoEmpresa,
  });
  return trechos.map((trecho, indice) => {
    const parametros = [
      'api=1',
      `origin=${encodeURIComponent(trecho.origem)}`,
      `destination=${encodeURIComponent(trecho.destino)}`,
      trecho.pontos.length
        ? `waypoints=${trecho.pontos.map(encodeURIComponent).join('%7C')}`
        : '',
      'travelmode=driving',
    ].filter(Boolean);
    return {
      rotulo: trechos.length === 1
        ? 'Navegar pela rota'
        : `Navegar trecho ${indice + 1}/${trechos.length}`,
      link: `https://www.google.com/maps/dir/?${parametros.join('&')}`,
    };
  });
}

/** Primeiro trecho (compatibilidade): prefira trechosNavegarPelaRota. */
export function linkNavegarPelaRota(
  paradas: ParadaRota[],
  empresa?: EmpresaSaidaRota | null,
): string {
  return trechosNavegarPelaRota(paradas, empresa)[0]?.link || '';
}

export function proximasParadas(paradas: ParadaRota[]): ParadaRota[] {
  return paradas.filter((p) => !CONCLUIDAS.includes(p.status));
}

export function linkLigar(telefone: string): string {
  const digitos = telefone.replace(/\D/g, '');
  return digitos ? `tel:+55${digitos.replace(/^55/, '')}` : '';
}

export function linkWhatsApp(telefone: string): string {
  const digitos = telefone.replace(/\D/g, '').replace(/^55/, '');
  // Celular brasileiro com DDD: 11 dígitos. Fixo não tem WhatsApp.
  if (digitos.length !== 11) return '';
  return `https://wa.me/55${digitos}`;
}
