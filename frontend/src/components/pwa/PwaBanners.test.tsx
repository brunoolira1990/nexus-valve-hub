import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CHAVE_DISPENSA_INSTALACAO } from "@/lib/pwa";
import { PwaBanners } from "./PwaBanners";

function dispararConviteInstalacao() {
  const prompt = vi.fn().mockResolvedValue(undefined);
  const evento = new Event("beforeinstallprompt", { cancelable: true });
  Object.assign(evento, {
    prompt,
    userChoice: Promise.resolve({ outcome: "dismissed" as const }),
  });
  act(() => {
    window.dispatchEvent(evento);
  });
  return { evento, prompt };
}

describe("PwaBanners", () => {
  beforeEach(() => {
    window.localStorage.clear();
    Object.defineProperty(navigator, "onLine", {
      configurable: true,
      get: () => true,
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("sem aviso pendente, nao renderiza faixa nenhuma", () => {
    const { container } = render(<PwaBanners />);
    expect(container).toBeEmptyDOMElement();
  });

  it("mostra a faixa offline ao cair a conexao e some ao voltar", () => {
    render(<PwaBanners />);
    act(() => {
      window.dispatchEvent(new Event("offline"));
    });
    expect(screen.getByText(/Sem conexão — modo offline/)).toBeInTheDocument();

    act(() => {
      window.dispatchEvent(new Event("online"));
    });
    expect(screen.queryByText(/Sem conexão/)).not.toBeInTheDocument();
  });

  it("oferece instalacao no beforeinstallprompt sem modal", () => {
    render(<PwaBanners />);
    const { evento } = dispararConviteInstalacao();
    expect(evento.defaultPrevented).toBe(true);
    expect(
      screen.getByText(/Instale o Nexus ERP neste aparelho/),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Instalar" })).toBeInTheDocument();
  });

  it("dispensar o convite persiste e nao repete na proxima visita", () => {
    const { unmount } = render(<PwaBanners />);
    dispararConviteInstalacao();
    fireEvent.click(
      screen.getByRole("button", { name: "Dispensar convite de instalação" }),
    );
    expect(screen.queryByText(/Instale o Nexus ERP/)).not.toBeInTheDocument();
    expect(window.localStorage.getItem(CHAVE_DISPENSA_INSTALACAO)).not.toBeNull();

    unmount();
    render(<PwaBanners />);
    dispararConviteInstalacao();
    expect(screen.queryByText(/Instale o Nexus ERP/)).not.toBeInTheDocument();
  });

  it("botao Instalar chama o prompt nativo", async () => {
    render(<PwaBanners />);
    const { prompt } = dispararConviteInstalacao();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Instalar" }));
    });
    expect(prompt).toHaveBeenCalledTimes(1);
  });
});
