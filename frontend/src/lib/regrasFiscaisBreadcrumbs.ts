export interface RegrasFiscaisBreadcrumbItem {
  label: string;
  path?: string;
}

const RAIZ: RegrasFiscaisBreadcrumbItem[] = [
  { label: 'Fiscal' },
  { label: 'Regras Fiscais', path: '/regras-fiscais' },
];

/**
 * Resolve breadcrumbs para todas as rotas dedicadas sob `/regras-fiscais/...`.
 * Retorna `null` quando o pathname não pertence ao domínio de Regras Fiscais.
 */
export function resolveRegrasFiscaisBreadcrumbs(
  pathname: string,
): RegrasFiscaisBreadcrumbItem[] | null {
  if (pathname === '/regras-fiscais') {
    return [{ label: 'Fiscal' }, { label: 'Regras Fiscais' }];
  }
  if (!pathname.startsWith('/regras-fiscais/')) {
    return null;
  }

  if (pathname === '/regras-fiscais/nova') {
    return [...RAIZ, { label: 'Nova regra' }];
  }
  if (pathname === '/regras-fiscais/saida') {
    return [...RAIZ, { label: 'Saída' }];
  }
  if (pathname === '/regras-fiscais/entrada') {
    return [...RAIZ, { label: 'Entrada' }];
  }
  if (pathname === '/regras-fiscais/legado') {
    return [...RAIZ, { label: 'Regras antigas' }];
  }
  if (pathname === '/regras-fiscais/simulador') {
    return [...RAIZ, { label: 'Simulador da reforma tributária (2027 em diante)' }];
  }
  if (pathname === '/regras-fiscais/reforma-2027') {
    return [...RAIZ, { label: 'Painel da reforma tributária (2027 em diante)' }];
  }

  const novaRegraMatch = pathname.match(
    /^\/regras-fiscais\/saida\/cenarios\/([^/]+)\/escopos\/([^/]+)\/regras\/nova$/,
  );
  if (novaRegraMatch) {
    const [, cenarioId, escopoId] = novaRegraMatch;
    return [
      ...RAIZ,
      { label: 'Saída', path: '/regras-fiscais/saida' },
      { label: `Regra de imposto #${cenarioId}`, path: `/regras-fiscais/saida/cenarios/${cenarioId}` },
      {
        label: `Onde vale #${escopoId}`,
        path: `/regras-fiscais/saida/cenarios/${cenarioId}/escopos/${escopoId}`,
      },
      { label: 'Nova Regra' },
    ];
  }

  const escopoMatch = pathname.match(
    /^\/regras-fiscais\/saida\/cenarios\/([^/]+)\/escopos\/([^/]+)$/,
  );
  if (escopoMatch) {
    const [, cenarioId, escopoId] = escopoMatch;
    return [
      ...RAIZ,
      { label: 'Saída', path: '/regras-fiscais/saida' },
      { label: `Regra de imposto #${cenarioId}`, path: `/regras-fiscais/saida/cenarios/${cenarioId}` },
      { label: `Onde vale #${escopoId}` },
    ];
  }

  const cenarioMatch = pathname.match(/^\/regras-fiscais\/saida\/cenarios\/([^/]+)$/);
  if (cenarioMatch) {
    const [, cenarioId] = cenarioMatch;
    return [
      ...RAIZ,
      { label: 'Saída', path: '/regras-fiscais/saida' },
      { label: `Regra de imposto #${cenarioId}` },
    ];
  }

  const regraMatch = pathname.match(/^\/regras-fiscais\/saida\/regras\/([^/]+)$/);
  if (regraMatch) {
    const [, regraId] = regraMatch;
    return [
      ...RAIZ,
      { label: 'Saída', path: '/regras-fiscais/saida' },
      { label: `Regra #${regraId}` },
    ];
  }

  return [...RAIZ, { label: 'Detalhe' }];
}
