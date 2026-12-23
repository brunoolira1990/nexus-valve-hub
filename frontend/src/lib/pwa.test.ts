import { describe, expect, it, vi } from "vitest";

import {
  CHAVE_DISPENSA_INSTALACAO,
  DIAS_PARA_REOFERECER_INSTALACAO,
  aplicarAtualizacao,
  deveRegistrarServiceWorker,
  dispensarInstalacao,
  estaInstalado,
  instalacaoDispensada,
  registrarServiceWorker,
} from "./pwa";

const UM_DIA_MS = 24 * 60 * 60 * 1000;

function armazenamentoFalso() {
  const dados = new Map<string, string>();
  return {
    getItem: (chave: string) => dados.get(chave) ?? null,
    setItem: (chave: string, valor: string) => {
      dados.set(chave, valor);
    },
  };
}

describe("deveRegistrarServiceWorker", () => {
  it("registra em producao com suporte e contexto seguro", () => {
    expect(
      deveRegistrarServiceWorker({
        producao: true,
        temServiceWorker: true,
        contextoSeguro: true,
      }),
    ).toBe(true);
  });

  it("nao registra em desenvolvimento (hot reload livre)", () => {
    expect(
      deveRegistrarServiceWorker({
        producao: false,
        temServiceWorker: true,
        contextoSeguro: true,
      }),
    ).toBe(false);
  });

  it("nao registra sem suporte ou fora de contexto seguro", () => {
    expect(
      deveRegistrarServiceWorker({
        producao: true,
        temServiceWorker: false,
        contextoSeguro: true,
      }),
    ).toBe(false);
    expect(
      deveRegistrarServiceWorker({
        producao: true,
        temServiceWorker: true,
        contextoSeguro: false,
      }),
    ).toBe(false);
  });
});

describe("dispensa do convite de instalacao", () => {
  it("sem dispensa registrada, o convite pode aparecer", () => {
    expect(instalacaoDispensada(1_000, armazenamentoFalso())).toBe(false);
  });

  it("dispensa vale pelo prazo e depois o convite volta", () => {
    const armazenamento = armazenamentoFalso();
    const agora = 1_700_000_000_000;
    dispensarInstalacao(agora, armazenamento);

    expect(armazenamento.getItem(CHAVE_DISPENSA_INSTALACAO)).toBe(String(agora));
    expect(instalacaoDispensada(agora + UM_DIA_MS, armazenamento)).toBe(true);
    expect(
      instalacaoDispensada(
        agora + (DIAS_PARA_REOFERECER_INSTALACAO - 1) * UM_DIA_MS,
        armazenamento,
      ),
    ).toBe(true);
    expect(
      instalacaoDispensada(
        agora + DIAS_PARA_REOFERECER_INSTALACAO * UM_DIA_MS,
        armazenamento,
      ),
    ).toBe(false);
  });

  it("valor corrompido ou sem armazenamento nao bloqueia o convite", () => {
    const armazenamento = armazenamentoFalso();
    armazenamento.setItem(CHAVE_DISPENSA_INSTALACAO, "nao-e-numero");
    expect(instalacaoDispensada(Date.now(), armazenamento)).toBe(false);
    expect(instalacaoDispensada(Date.now(), null)).toBe(false);
    expect(() => dispensarInstalacao(Date.now(), null)).not.toThrow();
  });
});

describe("estaInstalado", () => {
  const janela = (standalone: boolean) =>
    ({
      matchMedia: (consulta: string) => ({
        matches: standalone && consulta.includes("standalone"),
      }),
    }) as unknown as Pick<Window, "matchMedia">;

  it("detecta display-mode standalone", () => {
    expect(estaInstalado(janela(true), {})).toBe(true);
    expect(estaInstalado(janela(false), {})).toBe(false);
  });

  it("detecta o standalone do iOS Safari", () => {
    expect(estaInstalado(janela(false), { standalone: true })).toBe(true);
  });
});

describe("registrarServiceWorker", () => {
  it("nao registra fora de producao e nao toca no navigator", async () => {
    const registro = await registrarServiceWorker({
      ambiente: { producao: false, temServiceWorker: true, contextoSeguro: true },
    });
    expect(registro).toBeNull();
  });
});

describe("aplicarAtualizacao", () => {
  it("pede SKIP_WAITING ao worker em espera", () => {
    const postMessage = vi.fn();
    const registro = {
      waiting: { postMessage },
    } as unknown as ServiceWorkerRegistration;
    aplicarAtualizacao(registro);
    expect(postMessage).toHaveBeenCalledWith({ type: "SKIP_WAITING" });
  });

  it("sem worker em espera, nao faz nada", () => {
    const registro = { waiting: null } as unknown as ServiceWorkerRegistration;
    expect(() => aplicarAtualizacao(registro)).not.toThrow();
  });
});
