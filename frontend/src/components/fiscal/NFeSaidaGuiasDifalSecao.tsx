import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import {
  formatBRL,
  formatDataBr,
  guiasDifalService,
  type GuiaDifalFcp,
} from '@/services/api/guiasDifal';

function badgeStatus(guia: GuiaDifalFcp): string {
  if (guia.status === 'PAGA') return 'erp-badge-success';
  if (guia.status === 'CANCELADA') return 'erp-badge-danger';
  return guia.vencida ? 'erp-badge-danger' : 'erp-badge-warning';
}

/** Seção Guias DIFAL/FCP na página da NF-e de saída. */
export function NFeSaidaGuiasDifalSecao({ nfeId }: { nfeId: number }) {
  const [guias, setGuias] = useState<GuiaDifalFcp[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    let ativo = true;
    guiasDifalService
      .listar({ nfe_saida: nfeId })
      .then((lista) => {
        if (ativo) setGuias(lista);
      })
      .catch(() => {
        if (ativo) setErro('Não foi possível carregar as guias DIFAL/FCP.');
      });
    return () => {
      ativo = false;
    };
  }, [nfeId]);

  return (
    <section className="space-y-3 border-t border-border pt-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-display text-[15px] font-semibold text-nexus-petrol">
          Guias DIFAL/FCP
        </h3>
        <Link
          to={`/nfe-saida/${nfeId}/guias-difal-fcp/gerar`}
          className="erp-btn-outline erp-btn-sm"
        >
          Gerar guias
        </Link>
      </div>
      {guias === null && !erro ? (
        <p className="flex items-center gap-2 text-xs text-muted-foreground">
          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />
          Carregando guias…
        </p>
      ) : null}
      {erro ? <p className="text-xs text-destructive">{erro}</p> : null}
      {guias !== null && guias.length === 0 ? (
        <p className="text-xs text-muted-foreground">
          Nenhuma guia gerada para esta nota. Se ela tem DIFAL/FCP
          (vICMSUFDest/vFCPUFDest), gere as guias da UF de destino pelo
          botão acima.
        </p>
      ) : null}
      {guias !== null && guias.length > 0 ? (
        <table className="w-full text-xs" data-mobile-table-mode="cards">
          <thead>
            <tr className="text-muted-foreground border-b">
              <th className="text-left py-1">Guia</th>
              <th className="text-left py-1">UF / receita</th>
              <th className="text-left py-1">Vencimento</th>
              <th className="text-right py-1">Valor</th>
              <th className="text-left py-1">Status</th>
            </tr>
          </thead>
          <tbody>
            {guias.map((guia) => (
              <tr key={guia.id} className="border-b border-border/60">
                <td className="py-1">
                  <Link
                    to={`/fiscal/guias-difal-fcp/${guia.id}`}
                    className="font-medium text-nexus-petrol underline-offset-2 hover:underline"
                  >
                    {guia.tipo} #{guia.id}
                  </Link>
                </td>
                <td className="py-1">
                  {guia.uf_destino} · {guia.receita_codigo || 'receita a confirmar'}
                </td>
                <td className="py-1">{formatDataBr(guia.vencimento)}</td>
                <td className="py-1 text-right">{formatBRL(guia.valor)}</td>
                <td className="py-1">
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
      ) : null}
    </section>
  );
}
