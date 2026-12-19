import { defineConfig } from "vite";
import react from "@vitejs/plugin-react-swc";
import path from "path";
import { componentTagger } from "lovable-tagger";

const proxyTarget = process.env.VITE_PROXY_TARGET || "http://127.0.0.1:8000";

// https://vitejs.dev/config/
export default defineConfig(({ mode }) => ({
  // Bind-mount Windows: manter deps otimizados fora do mount (no FS local do container),
  // senao o otimizador trava em deps_temp_* e o navegador recebe 504 Outdated Optimize Dep.
  cacheDir: "/tmp/.vite",
  optimizeDeps: {
    force: true,
  },
  server: {
    watch: {
      // inotify nao funciona no bind-mount do Docker Desktop/Windows.
      usePolling: true,
    },
    host: "0.0.0.0",
    allowedHosts: [
      'erp.nexusvalvulas.com.br',
      '192.168.5.132',
      '201.93.248.240'
    ],
    port: 5173,
    hmr: {
      overlay: false,
      host: process.env.VITE_HMR_HOST || undefined,
      clientPort: process.env.VITE_HMR_CLIENT_PORT
        ? Number(process.env.VITE_HMR_CLIENT_PORT)
        : undefined,
    },
    proxy: {
      "/api": {
        target: proxyTarget,
        changeOrigin: false,
      },
      "/media": {
        target: proxyTarget,
        changeOrigin: false,
      },
    },
  },
  plugins: [react(), mode === "development" && componentTagger()].filter(Boolean),
  // Minify ligado (18/12/2026): o desligamento era temporario por um
  // suposto bug de useState em closures async, sem caso reproduzivel;
  // validado pelos gates (build + vitest completo). manualChunks
  // separa o vendor estavel do codigo da aplicacao (cache do navegador
  // sobrevive a deploys que so mudam telas).
  build: {
    minify: "esbuild",
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("node_modules")) {
            if (
              id.includes("/react/") ||
              id.includes("/react-dom/") ||
              id.includes("/react-router") ||
              id.includes("/scheduler/")
            ) {
              return "vendor-react";
            }
            return "vendor";
          }
          return undefined;
        },
      },
    },
  },
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
    dedupe: ["react", "react-dom", "react/jsx-runtime", "react/jsx-dev-runtime", "@tanstack/react-query", "@tanstack/query-core"],
  },
}));
