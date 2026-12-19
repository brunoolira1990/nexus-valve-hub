import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { FormShell } from '@/components/layout/FormShell';
import { apiErrorMessage } from '@/services/api/config';
import {
  formatBRL,
  formatDataBr,
  guiasDifalService,
  type FiltrosGuias,
  type GuiaDifalFcp,
} from '@/services/api/guiasDifal';

const UFS = [
  'AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT', 'MS',
  'MG', 'PA', 'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO', 'RR', 'SC',
  'SP', 'SE', 'TO',
];

function badgeStatus(guia: GuiaDifalFcp): string {
  if (guia.status === 'PAGA') return 'erp-badge-success';
  if (guia.status === 'CANCELADA') return 'erp-badge-danger';
  return guia.vencida ? 'erp-badge-danger' : 'erp-badge-warning';
}

/** Lista geral de guias DIFAL/FCP do módulo Fiscal, com filtros. */
export default function GuiasDifalFcpListaPage() {
  const [filtros, setFiltros] = useState<FiltrosGuias>({});
  const [guias, setGuias] = useState<GuiaDifalFcp[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    let ativo = true;
    setErro(null);
    guiasDifalService
      .listar(filtros)
      .then((lista) => {
        if (ativo) setGuias(lista);
      })
      .catch((e) => {
        if (ativo) setErro(apiErrorMessage(e));
      });
    return () => {
      ativo = false;
    };
  }, [filtros]);

  const totalAberto = (guias ?? [])
    .filter((g) => g.status === 'GERADA')
    .reduce((soma, g) => soma + Number(g.valor), 0);

  return (
    <FormShell
      titulo="Guias DIFAL/FCP"
      subtitulo="Recolhimentos de DIFAL e FCP por UF de destino, a partir das NF-e de saída"
      onVoltar={() => window.history.back()}
    >
      <div className="space-y-4">
        <nav aria-label="breadcrumb" className="text-xs text-muted-foreground">
          Fiscal › Guias DIFAL/FCP
        </nav>

        <section className="erp-card grid gap-3 p-4 sm:grid-cols-4">
          <div>
            <label className="erp-label block" htmlFor="filtro-uf">UF destino</label>
            <select
              id="filtro-uf"
              className="erp-input w-full"
              value={filtros.uf ?? ''}
              onChange={(e) => setFiltros((f) => ({ ...f, uf: e.target.value }))}
            >
              <option value="">Todas</option>
              {UFS.map((uf) => (
                <option key={uf} value={uf}>{uf}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="erp-label block" htmlFor="filtro-status">Status</label>
            <select
              id="filtro-status"
              className="erp-input w-full"
              value={filtros.status ?? ''}
              onChange={(e) => setFiltros((f) => ({ ...f, status: e.target.value }))}
            >
              <option value="">Todos</option>
              <option value="GERADA">Gerada (aguardando emissão/pagamento)</option>
              <option value="PAGA">Paga</option>
              <option value="CANCELADA">Cancelada</option>
            </select>
          </div>
          <div>
            <label className="erp-label block" htmlFor="filtro-venc-de">Vencimento de</label>
            <input
              id="filtro-venc-de"
              type="date"
              className="erp-input w-full"
              value={filtros.vencimento_de ?? ''}
              onChange={(e) =>
                setFiltros((f) => ({ ...f, vencimento_de: e.target.value }))
              }
            />
          </div>
          <div>
            <label className="erp-label block" htmlFor="filtro-venc-ate">Vencimento até</label>
            <input
              id="filtro-venc-ate"
              type="date"
              className="erp-input w-full"
              value={filtros.vencimento_ate ?? ''}
              onChange={(e) =>
                setFiltros((f) => ({ ...f, vencimento_ate: e.target.value }))
              }
            />
          </div>
        </section>

        {erro ? (
          <div className="rounded-md border border-destructive/40 bg-destructive-soft p-3 text-sm text-destructive-soft-foreground">
            {erro}
          </div>
        ) : null}
        {guias === null && !erro ? (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
            Carregando guias…
          </p>
        ) : null}

        {guias !== null ? (
          <section className="erp-card space-y-3 p-4">
            <p className="text-sm text-muted-foreground">
              {guias.length} guia(s) · em aberto: <strong>{formatBRL(totalAberto)}</strong>
            </p>
            {guias.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                Nenhuma guia com esses filtros. Gere a partir da página de
                uma NF-e de saída autorizada com DIFAL/FCP.
              </p>
            ) : (
              <table className="w-full text-sm" data-mobile-table-mode="cards">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="py-2">Guia</th>
                    <th className="py-2">NF-e / cliente</th>
                    <th className="py-2">UF / canal / receita</th>
                    <th className="py-2">Vencimento</th>
                    <th className="py-2 text-right">Valor</th>
                    <th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {guias.map((guia) => (
                    <tr key={guia.id} className="border-b border-border/60">
                      <td className="py-2">
                        <Link
                          to={`/fiscal/guias-difal-fcp/${guia.id}`}
                          className="font-medium text-nexus-petrol underline-offset-2 hover:underline"
                        >
                          {guia.tipo} #{guia.id}
                        </Link>
                      </td>
                      <td className="py-2">
                        <Link
                          to={`/nfe-saida/${guia.nfe_saida}`}
                          className="underline-offset-2 hover:underline"
                        >
                          NF-e {guia.nfe_numero}
                        </Link>
                        {guia.cliente_nome ? ` · ${guia.cliente_nome}` : ''}
                      </td>
                      <td className="py-2">
                        {guia.uf_destino} · {guia.canal} ·{' '}
                        {guia.receita_codigo || 'receita a confirmar'}
                      </td>
                      <td className="py-2">{formatDataBr(guia.vencimento)}</td>
                      <td className="py-2 text-right">{formatBRL(guia.valor)}</td>
                      <td className="py-2">
                        <span className={`${badgeStatus(guia)} text-[10px]`}>
                          {guia.vencida && guia.status === 'GERADA'
                            ? 'Vencida'
                            : guia.status_label}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        ) : null}
      </div>
    </FormShell>
  );
}
