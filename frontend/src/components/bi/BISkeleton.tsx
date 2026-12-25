/**
 * Esqueletos de carregamento do BI (padrão Power BI): a estrutura da página
 * nasce pronta — hero, cards e gráficos pulsam em cinza — e os dados entram
 * sem "piscar" a tela a cada troca de filtro.
 */
function Pulse({ className = '' }: { className?: string }) {
  return <div className={`animate-pulse rounded-lg bg-muted ${className}`} aria-hidden />;
}

export function BISkeletonPainel() {
  return (
    <div role="status" aria-label="Carregando indicadores do painel">
      <span className="sr-only">Carregando indicadores…</span>
      <div className="erp-card mb-4 p-6 sm:p-7">
        <Pulse className="h-3 w-40" />
        <Pulse className="mt-3 h-10 w-64 max-w-full" />
        <Pulse className="mt-3 h-3 w-52 max-w-full" />
      </div>
      <div className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="erp-card p-5">
            <Pulse className="h-3 w-24" />
            <Pulse className="mt-3 h-7 w-32" />
            <Pulse className="mt-3 h-3 w-20" />
          </div>
        ))}
      </div>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        {[0, 1].map((i) => (
          <div key={i} className="erp-card p-5">
            <Pulse className="h-4 w-44" />
            <Pulse className="mt-4 h-[280px] w-full" />
          </div>
        ))}
      </div>
    </div>
  );
}

export function BISkeletonHome() {
  return (
    <div role="status" aria-label="Carregando dashboard">
      <span className="sr-only">Carregando painel de indicadores…</span>
      <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="erp-card p-5">
            <Pulse className="h-3 w-24" />
            <Pulse className="mt-3 h-7 w-32" />
            <Pulse className="mt-3 h-3 w-20" />
          </div>
        ))}
      </div>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 2xl:grid-cols-3">
        {[0, 1, 2].map((i) => (
          <div key={i} className="erp-card p-4">
            <Pulse className="h-4 w-32" />
            <Pulse className="mt-4 h-9 w-40" />
            <Pulse className="mt-4 h-3 w-full" />
            <Pulse className="mt-2 h-3 w-5/6" />
            <Pulse className="mt-2 h-3 w-4/6" />
          </div>
        ))}
      </div>
    </div>
  );
}
