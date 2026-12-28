import type { ParadaRota } from '@/types/expedicao';

/**
 * Navegação da rota: um toque abre o aplicativo de mapas do celular já
 * com o destino. O link é montado no aparelho a partir da rota guardada,
 * então funciona mesmo sem internet — quem navega é o aplicativo de
 * mapas (o mapa baixado nele é responsabilidade dele, não do ERP).
 */

export function destinoDaParada(parada: ParadaRota): string {
  if (parada.destino_latitude && parada.destino_longitude) {
    return `${parada.destino_latitude},${parada.destino_longitude}`;
  }
  return [parada.destino_nome, parada.endereco].filter(Boolean).join(' - ');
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
  if (parada.destino_latitude && parada.destino_longitude) {
    return `https://waze.com/ul?ll=${parada.destino_latitude},${parada.destino_longitude}&navigate=yes`;
  }
  return `https://waze.com/ul?q=${encodeURIComponent(destinoDaParada(parada))}&navigate=yes`;
}

const CONCLUIDAS = ['ENTREGUE_CLIENTE', 'ENTREGUE_TRANSPORTADORA', 'RETIRADO_FORNECEDOR'];

/**
 * Navegar pela rota: paradas restantes em sequência. O Google Maps
 * aceita destino + pontos no caminho; acima do limite dele, entra o
 * começo da rota e o motorista toca de novo ao avançar. Sem parada
 * navegável, devolve vazio e a tela explica.
 */
export function linkNavegarPelaRota(paradas: ParadaRota[]): string {
  const restantes = paradas.filter(
    (p) => !CONCLUIDAS.includes(p.status) && enderecoDaParadaServeParaNavegar(p),
  );
  if (restantes.length === 0) return '';
  if (restantes.length === 1) return linkNavegarParada(restantes[0]);
  const trecho = restantes.slice(0, 10);
  const destino = encodeURIComponent(destinoDaParada(trecho[trecho.length - 1]));
  const pontos = trecho
    .slice(0, -1)
    .map((p) => encodeURIComponent(destinoDaParada(p)))
    .join('%7C');
  return `https://www.google.com/maps/dir/?api=1&destination=${destino}&waypoints=${pontos}&travelmode=driving`;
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
