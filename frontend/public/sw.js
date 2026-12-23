/*
 * Service worker do Nexus ERP (Onda 2, modulo 3 - PWA).
 *
 * Estrategia:
 * - /api e /media: NUNCA intercepta. Dado autenticado nao entra em cache.
 * - Navegacao (HTML): network-first. Online, o bundle novo sempre prevalece
 *   (o index.html fresco e guardado para uso offline). Offline, serve o
 *   app shell guardado e a SPA mostra o aviso de modo offline.
 * - Assets estaticos proprios (/assets/* com hash do Vite, icones, favicon):
 *   cache-first com preenchimento em runtime. O hash no nome torna o arquivo
 *   imutavel; deploy novo gera nome novo e nao reaproveita arquivo velho.
 * - Fontes do Google: stale-while-revalidate em cache proprio.
 * - Qualquer outra origem ou metodo nao-GET: passa direto, sem cache.
 *
 * Atualizacao: este arquivo NAO chama skipWaiting sozinho. Quando uma versao
 * nova do service worker e detectada, a interface mostra a faixa "Nova versao
 * disponivel" e so entao envia SKIP_WAITING (ver src/lib/pwa.ts). Assim o
 * usuario nunca perde um formulario em edicao por um reload forcado, e tambem
 * nao fica preso em versao velha: a navegacao e network-first e o worker novo
 * assume no proximo fechamento/abertura mesmo se a faixa for ignorada.
 *
 * Ao mudar a estrategia, incremente VERSAO para limpar os caches antigos.
 */

const VERSAO = 1;
const CACHE_SHELL = `nexus-erp-shell-v${VERSAO}`;
const CACHE_ESTATICO = `nexus-erp-estatico-v${VERSAO}`;
const CACHE_FONTES = `nexus-erp-fontes-v${VERSAO}`;
const CACHES_ATUAIS = [CACHE_SHELL, CACHE_ESTATICO, CACHE_FONTES];

// App shell minimo para abrir offline. Os assets com hash entram no cache
// estatico na primeira visita online (runtime), nao aqui, porque o nome muda
// a cada build.
const SHELL = [
  "/",
  "/index.html",
  "/manifest.webmanifest",
  "/favicon.png",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
  "/icons/icon-maskable-512.png",
  "/icons/apple-touch-icon.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_SHELL).then((cache) => cache.addAll(SHELL)),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      const nomes = await caches.keys();
      await Promise.all(
        nomes
          .filter((nome) => !CACHES_ATUAIS.includes(nome))
          .map((nome) => caches.delete(nome)),
      );
      await self.clients.claim();
    })(),
  );
});

// A interface pede a troca quando o usuario clica em "Atualizar agora".
self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
  }
});

function ehRotaDeDados(url) {
  return url.pathname.startsWith("/api/") || url.pathname.startsWith("/media/");
}

function ehAssetEstatico(url) {
  return (
    url.pathname.startsWith("/assets/") ||
    url.pathname.startsWith("/icons/") ||
    url.pathname === "/favicon.png" ||
    url.pathname === "/favicon.ico"
    // O manifest fica fora do cache-first: o navegador revalida sempre
    // (header no-cache), entao mudanca de nome/icone aparece na hora.
  );
}

function ehFonteGoogle(url) {
  return (
    url.hostname === "fonts.googleapis.com" ||
    url.hostname === "fonts.gstatic.com"
  );
}

// Navegacao: rede primeiro (bundle novo prevalece); offline, app shell.
async function navegacaoNetworkFirst(request) {
  const cache = await caches.open(CACHE_SHELL);
  try {
    const resposta = await fetch(request);
    if (resposta.ok) {
      // Guarda o shell fresco para a proxima abertura offline.
      cache.put("/index.html", resposta.clone());
    }
    return resposta;
  } catch {
    const shell = await cache.match("/index.html");
    if (shell) return shell;
    return new Response(
      "<!doctype html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">" +
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">" +
        "<title>Nexus ERP — sem conexão</title></head>" +
        "<body style=\"font-family:system-ui,sans-serif;background:#1F3552;color:#fff;" +
        "display:flex;min-height:100vh;align-items:center;justify-content:center;margin:0\">" +
        "<main style=\"text-align:center;padding:24px\">" +
        "<h1 style=\"font-size:22px;margin:0 0 8px\">Nexus ERP sem conexão</h1>" +
        "<p style=\"margin:0;color:#B9C9DB\">Verifique sua internet e tente novamente.</p>" +
        "</main></body></html>",
      { status: 200, headers: { "Content-Type": "text/html; charset=utf-8" } },
    );
  }
}

// Assets com hash: cache primeiro (imutaveis), rede preenche o cache.
async function estaticoCacheFirst(request) {
  const cache = await caches.open(CACHE_ESTATICO);
  const emCache = await cache.match(request);
  if (emCache) return emCache;
  const resposta = await fetch(request);
  if (resposta.ok && resposta.type === "basic") {
    cache.put(request, resposta.clone());
  }
  return resposta;
}

// Fontes: responde do cache e atualiza em segundo plano.
async function fonteStaleWhileRevalidate(request) {
  const cache = await caches.open(CACHE_FONTES);
  const emCache = await cache.match(request);
  const daRede = fetch(request)
    .then((resposta) => {
      if (resposta.ok || resposta.type === "opaque") {
        cache.put(request, resposta.clone());
      }
      return resposta;
    })
    .catch(() => emCache);
  return emCache || daRede;
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  const url = new URL(request.url);

  // Dado autenticado nunca passa pelo cache.
  if (url.origin === self.location.origin && ehRotaDeDados(url)) return;

  if (request.mode === "navigate") {
    event.respondWith(navegacaoNetworkFirst(request));
    return;
  }

  if (ehFonteGoogle(url)) {
    event.respondWith(fonteStaleWhileRevalidate(request));
    return;
  }

  if (url.origin === self.location.origin && ehAssetEstatico(url)) {
    event.respondWith(estaticoCacheFirst(request));
  }
  // Todo o resto: navegador busca direto, sem cache.
});
