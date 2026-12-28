import { beforeEach, describe, expect, it, vi } from 'vitest';
import api from './config';
import {
  apagarDadosDoAparelho,
  enviarRegistrosPendentes,
  guardarRegistro,
  guardarRota,
  lerRotaSalva,
  listarRegistrosPendentes,
} from './motoristaOffline';
import type { RotaMotorista } from '@/types/expedicao';

vi.mock('./config', () => ({
  default: { post: vi.fn(), get: vi.fn() },
  apiErrorMessage: (e: unknown) => String(e),
}));

function tokenPara(usuario: number): string {
  const payload = btoa(JSON.stringify({ user_id: usuario }));
  return `cabecalho.${payload}.assinatura`;
}

const rota: RotaMotorista = {
  data: '2026-12-27',
  eh_motorista: true,
  usuario_id: 7,
  motorista: 'Carlos',
  total_paradas: 0,
  concluidas: 0,
  pendentes: 0,
  coletas: 0,
  entregas: 0,
  paradas: [],
};

describe('rota do motorista sem internet (aparelho)', () => {
  beforeEach(async () => {
    vi.clearAllMocks();
    localStorage.clear();
    localStorage.setItem('access_token', tokenPara(7));
    await apagarDadosDoAparelho();
    vi.stubGlobal('navigator', { onLine: true });
  });

  it('guarda a rota só do motorista logado', async () => {
    await guardarRota(rota);
    expect((await lerRotaSalva('2026-12-27'))?.rota.motorista).toBe('Carlos');
    // Outro usuário no mesmo aparelho não vê a rota do anterior.
    localStorage.setItem('access_token', tokenPara(8));
    expect(await lerRotaSalva('2026-12-27')).toBeNull();
    expect(await listarRegistrosPendentes()).toEqual([]);
  });

  it('envia na ordem, com chave única e horário do aparelho', async () => {
    vi.mocked(api.post).mockResolvedValue({ data: { registro: {} } });
    await guardarRegistro({
      tipo: 'sair', rotulo: 'Saí', parada_id: 1, parada_nome: 'Cliente',
      criado_em: '2026-12-27T11:00:00.000Z', feito_sem_internet: true,
      payload: { acao: 'sair' },
    });
    await guardarRegistro({
      tipo: 'chegar', rotulo: 'Cheguei', parada_id: 1, parada_nome: 'Cliente',
      criado_em: '2026-12-27T12:00:00.000Z', feito_sem_internet: true,
      payload: { acao: 'chegar' },
    });
    const resultado = await enviarRegistrosPendentes();
    expect(resultado.enviados).toBe(2);
    expect(resultado.restantes).toBe(0);
    const chamadas = vi.mocked(api.post).mock.calls;
    expect(chamadas[0][1]).toMatchObject({
      acao: 'sair', registrado_em: '2026-12-27T11:00:00.000Z',
      sem_internet: true,
    });
    expect(chamadas[1][1]).toMatchObject({ acao: 'chegar' });
    expect(
      (chamadas[0][1] as { chave_registro: string }).chave_registro,
    ).not.toBe((chamadas[1][1] as { chave_registro: string }).chave_registro);
  });

  it('sem internet mantém guardado; recusa do escritório fica visível', async () => {
    await guardarRegistro({
      tipo: 'ocorrencia', rotulo: 'Ocorrência', parada_id: 1,
      criado_em: '2026-12-27T11:00:00.000Z', feito_sem_internet: true,
      payload: { acao: 'ocorrencia', descricao: 'Cliente fechado' },
    });
    vi.stubGlobal('navigator', { onLine: false });
    let resultado = await enviarRegistrosPendentes();
    expect(resultado.semInternet).toBe(true);
    expect(resultado.restantes).toBe(1);
    expect(api.post).not.toHaveBeenCalled();

    vi.stubGlobal('navigator', { onLine: true });
    vi.mocked(api.post).mockRejectedValue({
      response: { status: 400, data: { mensagem: 'Descreva a ocorrência.' } },
    });
    resultado = await enviarRegistrosPendentes();
    expect(resultado.restantes).toBe(1);
    const pendentes = await listarRegistrosPendentes();
    expect(pendentes[0].erro).toBe('Descreva a ocorrência.');
  });

  it('sair do sistema apaga rota e registros do aparelho', async () => {
    await guardarRota(rota);
    await guardarRegistro({
      tipo: 'sair', rotulo: 'Saí', parada_id: 1,
      criado_em: '2026-12-27T11:00:00.000Z', feito_sem_internet: true,
      payload: { acao: 'sair' },
    });
    await apagarDadosDoAparelho();
    expect(await lerRotaSalva('2026-12-27')).toBeNull();
    expect(await listarRegistrosPendentes()).toEqual([]);
  });
});
