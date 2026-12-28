import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, ChevronRight, Circle, Link2 } from 'lucide-react';
import {
  fiscalRedesenhoService,
  type TrilhaFiscal as TrilhaFiscalDados,
  type TrilhaFiscalTipo,
} from '@/services/api/fiscalRedesenho';

/**
 * Fase 2 do redesenho fiscal: trilha de estados do documento, ponta a
 * ponta, em português simples. Etapa feita tem visto; a etapa atual fica
 * destacada; clique na etapa ou no vínculo abre o destino já filtrado
 * (pedido, título, estoque, expedição, CT-e ↔ NF-e, MDF-e ↔ motorista).
 */
export function TrilhaFiscal({
  tipo,
  documentoId,
  dados: dadosProntos,
}: {
  tipo?: TrilhaFiscalTipo;
  documentoId?: number | null;
  dados?: TrilhaFiscalDados | null;
}) {
  const [dados, setDados] = useState<TrilhaFiscalDados | null>(
    dadosProntos ?? null,
  );

  useEffect(() => {
    if (dadosProntos) {
      setDados(dadosProntos);
      return;
    }
    if (!tipo || !documentoId) return;
    let ativo = true;
    fiscalRedesenhoService
      .trilha(tipo, documentoId)
      .then((trilha) => {
        if (ativo) setDados(trilha);
      })
      .catch(() => {
        if (ativo) setDados(null);
      });
    return () => {
      ativo = false;
    };
  }, [tipo, documentoId, dadosProntos]);

  if (!dados) return null;

  return (
    <section
      aria-label={`Caminho do documento: ${dados.titulo}`}
      data-testid="trilha-fiscal"
      className="rounded-[12px] border border-border bg-card p-3.5"
    >
      <h3 className="text-[13px] font-bold uppercase tracking-wide text-muted-foreground">
        Caminho do documento
      </h3>
      <ol className="mt-2.5 flex flex-wrap items-stretch gap-1.5">
        {dados.etapas.map((etapa, indice) => {
          const conteudo = (
            <>
              <span
                aria-hidden
                className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-bold ${
                  etapa.estado === 'feito'
                    ? 'bg-nexus-petrol text-white'
                    : etapa.estado === 'atual'
                      ? 'bg-nexus-orange text-white'
                      : 'border border-border text-muted-foreground'
                }`}
              >
                {etapa.estado === 'feito' ? (
                  <Check className="h-3 w-3" />
                ) : (
                  <Circle className="h-2.5 w-2.5" />
                )}
              </span>
              <span className="min-w-0">
                <span
                  className={`block text-[13px] leading-tight ${
                    etapa.estado === 'pendente'
                      ? 'text-muted-foreground'
                      : 'font-bold'
                  }`}
                >
                  {etapa.rotulo}
                  {etapa.estado === 'atual' ? (
                    <span className="ml-1 text-[11px] font-semibold text-nexus-orange-strong">
                      (agora)
                    </span>
                  ) : null}
                </span>
                {etapa.detalhe ? (
                  <span className="block truncate text-[11.5px] text-muted-foreground">
                    {etapa.detalhe}
                  </span>
                ) : null}
              </span>
            </>
          );
          const classe = `flex items-center gap-1.5 rounded-[10px] border px-2.5 py-1.5 text-left ${
            etapa.estado === 'atual'
              ? 'border-nexus-orange/60 bg-nexus-orange/10'
              : 'border-border'
          }`;
          return (
            <li key={etapa.chave} className="flex items-center gap-1.5">
              {indice > 0 ? (
                <ChevronRight
                  aria-hidden
                  className="h-3.5 w-3.5 shrink-0 text-muted-foreground/60"
                />
              ) : null}
              {etapa.rota ? (
                <Link
                  to={etapa.rota}
                  className={`${classe} hover:border-nexus-petrol/50`}
                  data-testid={`trilha-etapa-${etapa.chave}`}
                  data-estado={etapa.estado}
                >
                  {conteudo}
                </Link>
              ) : (
                <span
                  className={classe}
                  data-testid={`trilha-etapa-${etapa.chave}`}
                  data-estado={etapa.estado}
                >
                  {conteudo}
                </span>
              )}
            </li>
          );
        })}
      </ol>

      {dados.vinculos.length > 0 ? (
        <div className="mt-3 border-t border-border pt-2.5">
          <h4 className="flex items-center gap-1.5 text-[12px] font-bold uppercase tracking-wide text-muted-foreground">
            <Link2 className="h-3.5 w-3.5" aria-hidden /> Ligado a
          </h4>
          <ul className="mt-1.5 flex flex-wrap gap-1.5">
            {dados.vinculos.map((vinculo, indice) => (
              <li key={`${vinculo.tipo}-${indice}`}>
                <Link
                  to={vinculo.rota}
                  data-testid={`trilha-vinculo-${vinculo.tipo}`}
                  className="block rounded-[10px] border border-border px-2.5 py-1.5 hover:border-nexus-petrol/50"
                >
                  <span className="block text-[13px] font-semibold leading-tight">
                    {vinculo.rotulo} ›
                  </span>
                  {vinculo.detalhe ? (
                    <span className="block text-[11.5px] text-muted-foreground">
                      {vinculo.detalhe}
                    </span>
                  ) : null}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}
