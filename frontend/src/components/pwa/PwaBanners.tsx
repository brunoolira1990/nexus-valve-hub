import { useEffect, useState } from "react";
import { Download, RefreshCw, WifiOff, X } from "lucide-react";

import {
  aplicarAtualizacao,
  dispensarInstalacao,
  estaInstalado,
  instalacaoDispensada,
  registrarServiceWorker,
} from "@/lib/pwa";

/** Evento de instalacao do Chrome/Edge (fora da lib DOM padrao do TS). */
interface EventoInstalacao extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

/**
 * Faixas discretas do PWA, logo abaixo da barra superior (nunca modal):
 * nova versao disponivel, modo offline e convite de instalacao.
 * Uma faixa por vez, nesta prioridade. Sem nada a avisar, nao renderiza.
 */
export const PwaBanners = () => {
  const [registroAtualizacao, setRegistroAtualizacao] =
    useState<ServiceWorkerRegistration | null>(null);
  const [atualizacaoAdiada, setAtualizacaoAdiada] = useState(false);
  const [online, setOnline] = useState(
    () => typeof navigator === "undefined" || navigator.onLine,
  );
  const [eventoInstalacao, setEventoInstalacao] =
    useState<EventoInstalacao | null>(null);
  const [instalacaoOculta, setInstalacaoOculta] = useState(
    () => estaInstalado() || instalacaoDispensada(),
  );

  useEffect(() => {
    registrarServiceWorker({
      aoAtualizacaoDisponivel: (registro) => {
        setRegistroAtualizacao(registro);
        setAtualizacaoAdiada(false);
      },
    }).catch(() => undefined);
  }, []);

  useEffect(() => {
    const ficouOnline = () => setOnline(true);
    const ficouOffline = () => setOnline(false);
    window.addEventListener("online", ficouOnline);
    window.addEventListener("offline", ficouOffline);
    return () => {
      window.removeEventListener("online", ficouOnline);
      window.removeEventListener("offline", ficouOffline);
    };
  }, []);

  useEffect(() => {
    const aoPoderInstalar = (evento: Event) => {
      evento.preventDefault();
      setEventoInstalacao(evento as EventoInstalacao);
    };
    const aoInstalar = () => {
      setEventoInstalacao(null);
      setInstalacaoOculta(true);
    };
    window.addEventListener("beforeinstallprompt", aoPoderInstalar);
    window.addEventListener("appinstalled", aoInstalar);
    return () => {
      window.removeEventListener("beforeinstallprompt", aoPoderInstalar);
      window.removeEventListener("appinstalled", aoInstalar);
    };
  }, []);

  const instalar = async () => {
    if (!eventoInstalacao) return;
    await eventoInstalacao.prompt();
    const escolha = await eventoInstalacao.userChoice;
    setEventoInstalacao(null);
    if (escolha.outcome === "dismissed") {
      dispensarInstalacao();
      setInstalacaoOculta(true);
    }
  };

  const dispensarConvite = () => {
    dispensarInstalacao();
    setInstalacaoOculta(true);
  };

  const faixa =
    "flex shrink-0 flex-wrap items-center gap-x-3 gap-y-2 bg-nexus-petrol2 px-[max(18px,calc((100%-1180px)/2))] py-2 text-sm text-white";
  const botaoPrincipal =
    "inline-flex min-h-9 items-center gap-1.5 rounded-[10px] bg-nexus-orange px-3.5 font-semibold text-white transition-colors hover:bg-nexus-orange-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white";
  const botaoDiscreto =
    "inline-flex min-h-9 items-center gap-1 rounded-[10px] px-2.5 font-medium text-white/80 transition-colors hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white";

  if (registroAtualizacao && !atualizacaoAdiada) {
    return (
      <div className={faixa} role="status">
        <RefreshCw className="h-4 w-4 shrink-0" aria-hidden />
        <p className="min-w-0 flex-1">
          Nova versão do Nexus ERP disponível.
        </p>
        <button
          type="button"
          className={botaoPrincipal}
          onClick={() => aplicarAtualizacao(registroAtualizacao)}
        >
          Atualizar agora
        </button>
        <button
          type="button"
          className={botaoDiscreto}
          onClick={() => setAtualizacaoAdiada(true)}
        >
          Depois
        </button>
      </div>
    );
  }

  if (!online) {
    return (
      <div className={faixa} role="status">
        <WifiOff className="h-4 w-4 shrink-0" aria-hidden />
        <p className="min-w-0 flex-1">
          Sem internet agora. Na rota do motorista, seus registros ficam
          guardados neste aparelho e são enviados sozinhos quando a
          internet voltar.
        </p>
      </div>
    );
  }

  if (eventoInstalacao && !instalacaoOculta) {
    return (
      <div className={faixa} role="status">
        <Download className="h-4 w-4 shrink-0" aria-hidden />
        <p className="min-w-0 flex-1">
          Instale o Nexus ERP neste aparelho para abrir como aplicativo.
        </p>
        <button type="button" className={botaoPrincipal} onClick={instalar}>
          Instalar
        </button>
        <button
          type="button"
          className={botaoDiscreto}
          onClick={dispensarConvite}
          aria-label="Dispensar convite de instalação"
        >
          <X className="h-4 w-4" aria-hidden />
          Agora não
        </button>
      </div>
    );
  }

  return null;
};
