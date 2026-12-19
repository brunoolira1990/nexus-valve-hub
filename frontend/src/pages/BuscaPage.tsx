import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Search } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { NexusButton } from '@/components/nexus';
import { EmptyState, ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { searchNavigationFunctions } from '@/config/navigation';
import { appContextoService, type BuscaGlobalItem } from '@/services/api/appContexto';
import { apiErrorMessage } from '@/services/api/config';

const GROUP_ORDER = [
  'Clientes',
  'Fornecedores',
  'Produtos',
  'Documentos',
  'Financeiro',
  'Colaboradores',
  'Cadastros',
  'Outros',
];

function groupRecords(items: BuscaGlobalItem[]) {
  const map = new Map<string, BuscaGlobalItem[]>();
  for (const item of items) {
    const group = item.grupo || 'Outros';
    map.set(group, [...(map.get(group) ?? []), item]);
  }
  return GROUP_ORDER.filter((group) => map.has(group)).map((group) => ({
    group,
    items: map.get(group) ?? [],
  }));
}

/** Busca global em página dedicada: telas do contrato + registros da API. */
export default function BuscaPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialQuery = searchParams.get('q') ?? '';
  const [query, setQuery] = useState(initialQuery);
  const [submittedQuery, setSubmittedQuery] = useState(initialQuery.trim());
  const [records, setRecords] = useState<BuscaGlobalItem[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [retryCount, setRetryCount] = useState(0);

  useEffect(() => {
    const next = searchParams.get('q') ?? '';
    setQuery(next);
    setSubmittedQuery(next.trim());
  }, [searchParams]);

  useEffect(() => {
    if (submittedQuery.length < 2) {
      setRecords([]);
      setMessage(submittedQuery ? 'Digite ao menos 2 caracteres.' : null);
      setError(null);
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    void appContextoService
      .buscaGlobal(submittedQuery)
      .then((response) => {
        if (!active) return;
        setRecords(response.resultados ?? []);
        setMessage(response.mensagem ?? null);
      })
      .catch((err) => {
        if (!active) return;
        setRecords([]);
        setError(
          apiErrorMessage(err, {
            fallback: 'Não foi possível buscar registros agora. Tente novamente.',
          }),
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [submittedQuery, retryCount]);

  const screens = useMemo(
    () => searchNavigationFunctions(submittedQuery),
    [submittedQuery],
  );
  const groups = useMemo(() => groupRecords(records), [records]);
  const hasResults = screens.length > 0 || records.length > 0;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const termo = query.trim();
    setSearchParams(termo ? { q: termo } : {});
  };

  return (
    <div>
      <Link to="/apps" className="nexus-back-btn">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Voltar para o início
      </Link>
      <PageHeader
        title="Buscar no sistema"
        description="Ache qualquer tela pelo nome — o atalho que substitui caçar no menu lateral."
      />
      <form onSubmit={submit} role="search" className="mb-3.5 flex gap-2.5">
        <label className="relative min-w-0 flex-1">
          <span className="sr-only">Termo de busca</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Buscar tela, cliente, documento..."
            aria-label="Termo de busca"
            className="erp-input h-11 w-full pl-10"
            autoFocus
          />
        </label>
        <NexusButton type="submit" variant="primary" className="h-11">
          Buscar
        </NexusButton>
      </form>

      {!submittedQuery ? (
        <div className="nexus-card">
          <EmptyState
            title="O que você procura?"
            message="Busque por nome de cliente, produto, número de documento ou nome da tela."
          />
        </div>
      ) : null}

      {submittedQuery && screens.length > 0 ? (
        <section aria-label="Telas" className="mb-[var(--section-gap)]">
          <h2 className="mb-3 font-display text-[17px] font-semibold text-nexus-petrol">Telas</h2>
          <div className="nexus-card overflow-hidden">
            {screens.map((screen) => (
              <Link
                key={screen.id}
                to={screen.path}
                className="nexus-list-item group focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
              >
                <span className="ic"><Search className="h-5 w-5" aria-hidden /></span>
                <span className="min-w-0 flex-1">
                  <b className="block text-[14.5px]">{screen.label}</b>
                  <span className="mt-0.5 block text-[13px] leading-[1.5] text-muted-foreground">
                    {screen.moduleLabel} · {screen.description}
                  </span>
                </span>
                <ArrowRight className="mt-1 h-4 w-4 shrink-0 text-nexus-orange-strong transition-transform group-hover:translate-x-0.5" aria-hidden />
              </Link>
            ))}
          </div>
        </section>
      ) : null}

      {submittedQuery ? (
        <section aria-label="Registros">
          <h2 className="mb-3 font-display text-[17px] font-semibold text-nexus-petrol">Registros</h2>
          {loading ? <LoadingState message="Buscando registros…" /> : null}
          {!loading && error ? (
            <ErrorState message={error} onRetry={() => setRetryCount((current) => current + 1)} />
          ) : null}
          {!loading && !error && groups.length > 0 ? (
            <div className="space-y-4">
              {groups.map(({ group, items }) => (
                <div key={group} className="nexus-card overflow-hidden">
                  <h3 className="border-b border-border bg-muted/40 px-4 py-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    {group}
                  </h3>
                  <ul className="divide-y divide-border">
                    {items.map((item, index) => (
                      <li key={`${item.tipo}-${item.url}-${index}`}>
                        <Link
                          to={item.url}
                          className="block px-4 py-3 transition-colors hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
                        >
                          <span className="block text-xs text-muted-foreground">{item.tipo_label}</span>
                          <span className="block font-medium text-foreground">{item.titulo}</span>
                          {item.subtitulo ? (
                            <span className="block text-sm text-muted-foreground">{item.subtitulo}</span>
                          ) : null}
                        </Link>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          ) : null}
          {!loading && !error && records.length === 0 ? (
            <div className="nexus-card">
              <EmptyState
                title="Nenhum registro encontrado"
                message={message ?? (hasResults ? 'A busca encontrou telas, mas nenhum registro com esse termo.' : 'Confira o termo e tente novamente.')}
              />
            </div>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
