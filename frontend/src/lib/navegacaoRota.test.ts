import { describe, expect, it } from 'vitest';
import {
  enderecoDaParadaServeParaNavegar,
  linkLigar,
  linkNavegarParada,
  linkNavegarPelaRota,
  linkWazeParada,
  linkWhatsApp,
} from './navegacaoRota';
import type { ParadaRota } from '@/types/expedicao';

const base = {
  id: 1,
  status: 'AGUARDANDO_SEPARACAO',
  destino_nome: 'Cliente Entrega',
  endereco: 'Rua A, 10, Itaquera - São Paulo/SP - CEP 08215-330',
  endereco_completo: true,
  destino_latitude: '',
  destino_longitude: '',
  telefone: '(11) 98765-4321',
} as ParadaRota;

describe('navegação da rota do motorista', () => {
  it('um toque abre o mapa já com o destino da parada', () => {
    const link = linkNavegarParada(base);
    expect(link).toContain('google.com/maps/dir');
    expect(decodeURIComponent(link)).toContain('Cliente Entrega');
    expect(decodeURIComponent(link)).toContain('Rua A, 10');
    expect(linkWazeParada(base)).toContain('waze.com/ul');
  });

  it('coordenada cadastrada manda no destino', () => {
    const parada = { ...base, destino_latitude: '-23.5405', destino_longitude: '-46.6333' };
    expect(linkNavegarParada(parada)).toContain('-23.5405%2C-46.6333');
    expect(linkWazeParada(parada)).toContain('ll=-23.5405,-46.6333');
  });

  it('rota inteira vira destino com pontos no caminho, sem as concluídas', () => {
    const paradas = [
      { ...base, id: 1, destino_nome: 'Primeira', endereco: 'Rua 1, 1 - São Paulo/SP' },
      { ...base, id: 2, destino_nome: 'Ja entregue', status: 'ENTREGUE_CLIENTE' },
      { ...base, id: 3, destino_nome: 'Ultima', endereco: 'Rua 3, 3 - Osasco/SP' },
    ] as ParadaRota[];
    const link = linkNavegarPelaRota(paradas);
    expect(decodeURIComponent(link)).toContain('waypoints=');
    expect(decodeURIComponent(link)).toContain('Primeira');
    expect(decodeURIComponent(link)).toContain('Ultima');
    expect(decodeURIComponent(link)).not.toContain('Ja entregue');
  });

  it('endereço incompleto não abre mapa errado', () => {
    const semEndereco = { ...base, endereco: '', endereco_completo: false };
    expect(enderecoDaParadaServeParaNavegar(semEndereco)).toBe(false);
    expect(linkNavegarPelaRota([semEndereco])).toBe('');
  });

  it('ligar e WhatsApp a partir do telefone do destino', () => {
    expect(linkLigar('(11) 98765-4321')).toBe('tel:+5511987654321');
    expect(linkWhatsApp('(11) 98765-4321')).toBe('https://wa.me/5511987654321');
    expect(linkWhatsApp('(11) 4240-8832')).toBe('');
  });
});
