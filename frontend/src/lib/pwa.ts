/**
 * PWA do Nexus ERP (Onda 2, modulo 3).
 *
 * Registro do service worker, fluxo de atualizacao controlada e dispensa do
 * convite de instalacao. A estrategia de cache vive em public/sw.js; aqui fica
 * so a parte da pagina, escrita de forma testavel (dependencias injetaveis).
 */

export const CHAVE_DISPENSA_INSTALACAO = "nexus-erp:pwa-instalacao-dispensada-em";
/** Depois de dispensar, o convite de instalacao so volta apos este prazo. */
export const DIAS_PARA_REOFERECER_INSTALACAO = 30;

const UM_DIA_MS = 24 * 60 * 60 * 1000;

export interface AmbientePwa {
  producao: boolean;
  temServiceWorker: boolean;
  contextoSeguro: boolean;
}

/**
 * So registra em producao, com suporte do navegador e contexto seguro
 * (HTTPS ou localhost). Em dev o service worker atrapalharia o hot reload.
 */
export function deveRegistrarServiceWorker(ambiente: AmbientePwa): boolean {
  return ambiente.producao && ambiente.temServiceWorker && ambiente.contextoSeguro;
}

export function ambienteAtual(): AmbientePwa {
  return {
    producao: import.meta.env.PROD,
    temServiceWorker: typeof navigator !== "undefined" && "serviceWorker" in navigator,
    contextoSeguro: typeof window !== "undefined" && window.isSecureContext,
  };
}

/** O app ja esta aberto como aplicativo instalado (sem barra do navegador)? */
export function estaInstalado(
  janela: Pick<Window, "matchMedia"> = window,
  navegador: { standalone?: boolean } = navigator as Navigator & {
    standalone?: boolean;
  },
): boolean {
  if (navegador.standalone) return true; // iOS Safari
  return janela.matchMedia("(display-mode: standalone)").matches;
}

type Armazenamento = Pick<Storage, "getItem" | "setItem">;

function armazenamentoPadrao(): Armazenamento | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

/** O usuario dispensou o convite de instalacao e o prazo ainda nao venceu? */
export function instalacaoDispensada(
  agora: number = Date.now(),
  armazenamento: Armazenamento | null = armazenamentoPadrao(),
): boolean {
  if (!armazenamento) return false;
  const bruto = armazenamento.getItem(CHAVE_DISPENSA_INSTALACAO);
  if (!bruto) return false;
  const dispensadoEm = Number(bruto);
  if (!Number.isFinite(dispensadoEm)) return false;
  return agora - dispensadoEm < DIAS_PARA_REOFERECER_INSTALACAO * UM_DIA_MS;
}

export function dispensarInstalacao(
  agora: number = Date.now(),
  armazenamento: Armazenamento | null = armazenamentoPadrao(),
): void {
  try {
    armazenamento?.setItem(CHAVE_DISPENSA_INSTALACAO, String(agora));
  } catch {
    // Sem armazenamento (modo privado etc.) o convite apenas reaparece.
  }
}

export interface OpcoesRegistro {
  /** Chamado quando uma versao nova do service worker esta pronta esperando. */
  aoAtualizacaoDisponivel?: (registro: ServiceWorkerRegistration) => void;
  /** Recarrega a pagina apos a troca de versao. Injetavel para teste. */
  recarregar?: () => void;
  ambiente?: AmbientePwa;
  /** Intervalo de verificacao de versao nova (padrao: 60 minutos). */
  intervaloVerificacaoMs?: number;
}

/**
 * Registra /sw.js e avisa quando houver atualizacao pronta.
 *
 * A troca nunca e forcada: quem chama decide (faixa "Nova versao disponivel"
 * com botao). Ao aplicar, o worker novo assume, `controllerchange` dispara e
 * a pagina recarrega uma unica vez ja com o bundle novo.
 */
export async function registrarServiceWorker(
  opcoes: OpcoesRegistro = {},
): Promise<ServiceWorkerRegistration | null> {
  const ambiente = opcoes.ambiente ?? ambienteAtual();
  if (!deveRegistrarServiceWorker(ambiente)) return null;

  const recarregar = opcoes.recarregar ?? (() => window.location.reload());
  let recarregou = false;
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (recarregou) return;
    recarregou = true;
    recarregar();
  });

  const registro = await navigator.serviceWorker.register("/sw.js", {
    scope: "/",
    updateViaCache: "none",
  });

  const avisarSeEsperando = () => {
    // So e atualizacao se ja existe um worker controlando a pagina; na
    // primeira instalacao nao ha o que atualizar.
    if (registro.waiting && navigator.serviceWorker.controller) {
      opcoes.aoAtualizacaoDisponivel?.(registro);
    }
  };

  avisarSeEsperando();
  registro.addEventListener("updatefound", () => {
    const novo = registro.installing;
    if (!novo) return;
    novo.addEventListener("statechange", () => {
      if (novo.state === "installed") avisarSeEsperando();
    });
  });

  // Procura versao nova periodicamente e ao voltar para a aba, para o
  // usuario nao ficar preso em versao velha com o app aberto o dia todo.
  const verificar = () => {
    registro.update().catch(() => undefined);
  };
  const intervalo = window.setInterval(
    verificar,
    opcoes.intervaloVerificacaoMs ?? 60 * 60 * 1000,
  );
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") verificar();
  });
  // Evita vazar o intervalo se a pagina for descartada (bfcache etc.).
  window.addEventListener("pagehide", () => window.clearInterval(intervalo), {
    once: true,
  });

  return registro;
}

/** Pede ao worker em espera para assumir; o reload vem do controllerchange. */
export function aplicarAtualizacao(registro: ServiceWorkerRegistration): void {
  registro.waiting?.postMessage({ type: "SKIP_WAITING" });
}
