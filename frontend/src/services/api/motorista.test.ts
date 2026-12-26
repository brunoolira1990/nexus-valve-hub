import { afterEach, describe, expect, it, vi } from 'vitest';
import { capturarGeo } from './motorista';

describe('capturarGeo (clique do motorista nunca trava)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  it('sem permissão concedida, não abre pedido e volta na hora', async () => {
    const getCurrentPosition = vi.fn();
    vi.stubGlobal('navigator', {
      geolocation: { getCurrentPosition },
      permissions: { query: vi.fn(async () => ({ state: 'prompt' })) },
    });
    await expect(capturarGeo()).resolves.toEqual({});
    expect(getCurrentPosition).not.toHaveBeenCalled();
  });

  it('com permissão mas sem resposta, desiste em 2,5s e segue sem localização', async () => {
    vi.useFakeTimers();
    vi.stubGlobal('navigator', {
      geolocation: { getCurrentPosition: vi.fn(() => undefined) },
      permissions: { query: vi.fn(async () => ({ state: 'granted' })) },
    });
    const promessa = capturarGeo();
    await vi.advanceTimersByTimeAsync(2600);
    await expect(promessa).resolves.toEqual({});
  });

  it('com permissão e resposta, devolve a localização', async () => {
    vi.stubGlobal('navigator', {
      geolocation: {
        getCurrentPosition: vi.fn((ok: (p: unknown) => void) =>
          ok({ coords: { latitude: -23.5, longitude: -46.6 } }),
        ),
      },
      permissions: { query: vi.fn(async () => ({ state: 'granted' })) },
    });
    await expect(capturarGeo()).resolves.toEqual({
      latitude: -23.5,
      longitude: -46.6,
    });
  });
});
