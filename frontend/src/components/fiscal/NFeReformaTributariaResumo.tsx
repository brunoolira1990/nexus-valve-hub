import type { NFeReformaTributariaPayload } from '@/types';
import type { ReformaEntradaItemAvaliacao } from '@/services/api/reforma2027';

type Props = {
  payload: NFeReformaTributariaPayload | null | undefined;
  reformaEntrada?: ReformaEntradaItemAvaliacao | null;
};

export function NFeReformaTributariaResumo({ payload, reformaEntrada }: Props) {
  if (!payload && !reformaEntrada) {
    return (
      <p className="text-sm text-muted-foreground">Reforma Tributária não aplicada a esta NF-e.</p>
    );
  }

  return (
    <div className="space-y-3 text-sm" data-testid="nfe-reforma-tributaria-resumo">
      {payload ? (
        <>
          <p className="font-medium text-foreground">{payload.status_label}</p>
          <p className="text-xs text-muted-foreground">
            Modo: {payload.config.modo} · XML: {payload.config.incluir_xml ? 'ativo' : 'desligado'} · DANFE:{' '}
            {payload.config.incluir_danfe ? 'ativo' : 'desligado'}
          </p>
          {payload.alerta_homologacao ? (
            <p className="text-xs text-amber-700 dark:text-amber-400 rounded-md border border-amber-500/30 bg-amber-500/10 px-2 py-1.5">
              {payload.alerta_homologacao}
            </p>
          ) : null}
          {(payload.status === 'preparacao' ||
            payload.status === 'configurada_sem_xml' ||
            payload.status === 'nao_preparada') &&
          !payload.itens?.length ? (
            <p className="text-xs text-muted-foreground">
              Estrutura em pesquisa/preparação. XML e DANFE seguem layout atual (sem grupos RTC nesta fase).
            </p>
          ) : null}
          {payload.itens && payload.itens.length > 0 ? (
            <div className="space-y-2">
              <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
                Memória por Item (IBS / CBS / IS)
              </p>
              <ul className="space-y-1.5 text-xs">
                {payload.itens.map((row) => (
                  <li key={row.item_id} className="rounded border border-border/80 px-2.5 py-1.5 space-y-0.5">
                    <div className="font-medium text-foreground">
                      Item #{row.item_id} — CST {row.cst || '—'}
                      {row.classificacao_tributaria ? ` / cClassTrib ${row.classificacao_tributaria}` : ''}
                      {row.base_calculo ? ` · BC R$ ${row.base_calculo}` : ''}
                    </div>
                    <div className="text-muted-foreground font-mono text-[11px]">
                      CBS R$ {row.cbs?.valor ?? '0.00'}
                      {row.cbs?.aliquota ? ` (${row.cbs.aliquota}%)` : ''} · IBS R$ {row.ibs?.total ?? '0.00'}
                      {row.ibs?.uf?.valor ? ` [UF R$ ${row.ibs.uf.valor}` : ''}
                      {row.ibs?.municipio?.valor ? ` / Mun R$ ${row.ibs.municipio.valor}]` : row.ibs?.uf?.valor ? ']' : ''}
                      {row.imposto_seletivo?.aplicavel
                        ? ` · IS R$ ${row.imposto_seletivo.valor ?? '0.00'}`
                        : ''}
                    </div>
                  </li>
                ))}
              </ul>
              <p className="text-xs text-muted-foreground">
                Totais conferência: CBS {payload.totais.valor_cbs} · IBS {payload.totais.valor_ibs}
                {Number(payload.totais.valor_imposto_seletivo || 0) > 0
                  ? ` · IS ${payload.totais.valor_imposto_seletivo}`
                  : ''}
              </p>
            </div>
          ) : null}
          {payload.config.producao_bloqueada ? (
            <p className="text-xs text-muted-foreground">
              Geração em produção bloqueada até validação oficial.
            </p>
          ) : null}
        </>
      ) : null}

      {reformaEntrada && (reformaEntrada.presente_ibscbs || reformaEntrada.presente_is) ? (
        <div
          className="rounded-md border border-primary/30 bg-primary/5 p-2.5 space-y-1.5 text-xs"
          data-testid="reforma-entrada-credito-resumo"
        >
          <p className="font-semibold text-foreground">
            Conferência de Entrada — Reforma Tributária ({reformaEntrada.data_referencia})
          </p>
          <p className="font-mono text-[11px] text-muted-foreground">
            Regime destinatária: {reformaEntrada.regime_destinatario || '—'} · Fase:{' '}
            {reformaEntrada.calendario_transicao_fase || 'Sem calendário'}
          </p>
          <div className="flex flex-wrap gap-3 font-mono text-[11px]">
            <span>
              Crédito CBS estimado: <strong>R$ {reformaEntrada.credito_estimado.cbs}</strong>
            </span>
            <span>
              Crédito IBS estimado: <strong>R$ {reformaEntrada.credito_estimado.ibs}</strong>
            </span>
            <span>
              Total crédito: <strong>R$ {reformaEntrada.credito_estimado.total}</strong>
            </span>
            {Number(reformaEntrada.credito_estimado.imposto_seletivo_xml || 0) > 0 ? (
              <span>
                IS XML: <strong>R$ {reformaEntrada.credito_estimado.imposto_seletivo_xml}</strong>
              </span>
            ) : null}
          </div>
          <p className="text-[11px] text-muted-foreground">
            Critério: {reformaEntrada.credito_estimado.motivo}
          </p>
          {reformaEntrada.divergencias_reforma.length > 0 ? (
            <ul className="space-y-0.5 text-[11px] text-red-700 dark:text-red-400">
              {reformaEntrada.divergencias_reforma.map((d, idx) => (
                <li key={idx}>• {d.mensagem}</li>
              ))}
            </ul>
          ) : null}
          {reformaEntrada.alertas.length > 0 ? (
            <ul className="space-y-0.5 text-[11px] text-amber-700 dark:text-amber-400">
              {reformaEntrada.alertas.map((a, idx) => (
                <li key={idx}>• {a}</li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
