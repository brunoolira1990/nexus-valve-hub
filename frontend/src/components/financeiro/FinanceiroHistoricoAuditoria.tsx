import { useCallback, useEffect, useState } from 'react';
import { EmptyState, ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { formatDateBr } from '@/lib/dateBr';
import { apiErrorMessage } from '@/services/api/config';
import {
  auditoriaService,
  type AuditoriaCampoAlteracao,
  type RegistroAuditoria,
} from '@/services/api/auditoria';

export type FinanceiroModeloAuditoria =
  | 'titulofinanceiro'
  | 'creditofinanceiro'
  | 'contafinanceira'
  | 'categoriafinanceira'
  | 'centrocusto';

function rotuloCampo(campo: string): string {
  const texto = campo.replace(/_/g, ' ').trim();
  return texto ? texto.charAt(0).toUpperCase() + texto.slice(1) : campo;
}

function formatarValor(valor: unknown): string {
  if (valor === null || valor === undefined || valor === '') return '—';
  if (typeof valor === 'boolean') return valor ? 'Sim' : 'Não';
  if (typeof valor === 'object') {
    const obj = valor as { nome?: unknown; valor?: unknown };
    if (obj.nome != null) return String(obj.nome);
    if (obj.valor != null) return String(obj.valor);
    return Object.entries(valor as Record<string, unknown>).filter(([, v]) => v !== null && v !== '').map(([k, v]) => `${k.replace(/_/g, ' ')}: ${String(v)}`).join(' · ') || '—';
  }
  return String(valor);
}

function linhaAlteracao(campo: string, alteracao: AuditoriaCampoAlteracao): string {
  if ('sensivel' in alteracao && alteracao.sensivel) {
    return `${rotuloCampo(campo)}: valor protegido alterado`;
  }
  const { antes, depois } = alteracao as { antes: unknown; depois: unknown };
  return `${rotuloCampo(campo)}: ${formatarValor(antes)} → ${formatarValor(depois)}`;
}

function rotuloOperacao(registro: RegistroAuditoria): string {
  if (registro.acao) return rotuloCampo(registro.acao);
  if (registro.operacao === 'CREATE') return 'Criação';
  if (registro.operacao === 'UPDATE') return 'Alteração';
  if (registro.operacao === 'DELETE') return 'Exclusão';
  return registro.operacao;
}

/**
 * Histórico de auditoria central (Etapa 5, item 4) em seção dedicada.
 * Lê o endpoint existente; o mascaramento de textos/dados bancários é do
 * backend e aqui só é exibido o que a API entrega. Não é o Chatter.
 */
export function FinanceiroHistoricoAuditoria({
  modelo,
  objetoId,
}: {
  modelo: FinanceiroModeloAuditoria;
  objetoId: number;
}) {
  const [registros, setRegistros] = useState<RegistroAuditoria[]>([]);
  const [loading, setLoading] = useState(true);
  const [erro, setErro] = useState<string | null>(null);

  const carregar = useCallback(async () => {
    setLoading(true);
    setErro(null);
    try {
      const res = await auditoriaService.historicoObjeto('financeiro', modelo, objetoId, {
        page_size: 50,
      });
      setRegistros(res.results ?? []);
    } catch (e) {
      setErro(apiErrorMessage(e, { fallback: 'Não foi possível carregar o histórico.' }));
    } finally {
      setLoading(false);
    }
  }, [modelo, objetoId]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  return (
    <section aria-label="Histórico" className="space-y-3">
      <h3 className="text-sm font-semibold">Histórico</h3>
      {loading ? <LoadingState message="Carregando histórico…" /> : null}
      {!loading && erro ? <ErrorState message={erro} onRetry={() => void carregar()} /> : null}
      {!loading && !erro && registros.length === 0 ? (
        <EmptyState
          title="Sem registros de auditoria"
          message="Nenhuma alteração auditada foi encontrada para este registro."
        />
      ) : null}
      {!loading && !erro && registros.length > 0 ? (
        <ul className="space-y-2">
          {registros.map((registro) => (
            <li key={registro.id} className="rounded-md border border-border p-3 text-sm">
              <p className="font-medium">
                {rotuloOperacao(registro)}
                <span className="font-normal text-muted-foreground">
                  {' · '}
                  {registro.ator?.nome || 'Sistema'}
                  {' · '}
                  {formatDateBr(registro.criado_em.slice(0, 10))}
                </span>
              </p>
              {Object.keys(registro.alteracoes ?? {}).length > 0 ? (
                <ul className="mt-1 list-disc space-y-0.5 pl-5 text-muted-foreground">
                  {Object.entries(registro.alteracoes).map(([campo, alteracao]) => (
                    <li key={campo}>{linhaAlteracao(campo, alteracao)}</li>
                  ))}
                </ul>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
