import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { FormShell } from '@/components/layout/FormShell';
import { Badge } from '@/components/nexus';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import {
  AUDITORIA_VALOR_PROTEGIDO,
  campoEhProtegido,
  entradasAlteracao,
  formatarValorAuditoria,
  labelAcaoAuditoria,
  labelCampoAuditoria,
  labelEntidadeAuditoria,
  labelModuloAuditoria,
  labelOperacaoAuditoria,
} from '@/lib/auditoriaHistorico';
import { auditoriaService, type EventoAuditoria } from '@/services/api/auditoria';
import { apiErrorMessage, getApiErrorStatus, isApiForbidden } from '@/services/api/config';

function formatarDataLocal(iso: string): string {
  try {
    return new Date(iso).toLocaleString('pt-BR');
  } catch {
    return iso;
  }
}

/**
 * Detalhe de um evento da auditoria central, em página dedicada:
 * identidade do registro e antes/depois por campo. Campo sensível chega
 * mascarado do backend ({sensivel, alterado}, politicas.py) e é exibido
 * como valor protegido — nunca há valor bruto para mostrar.
 */
export default function AuditoriaEventoDetalhePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const eventoId = Number(id);
  const [evento, setEvento] = useState<EventoAuditoria | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    if (!Number.isInteger(eventoId) || eventoId <= 0) {
      setError('Evento de auditoria inválido.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    void auditoriaService
      .evento(eventoId)
      .then((data) => {
        if (active) setEvento(data);
      })
      .catch((err) => {
        if (!active) return;
        if (isApiForbidden(err) || getApiErrorStatus(err) === 403) {
          setError('Você não tem permissão para visualizar a auditoria.');
        } else {
          setError(apiErrorMessage(err, { fallback: 'Não foi possível carregar o evento de auditoria.' }));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [eventoId]);

  if (loading) return <LoadingState variant="page" message="Carregando evento de auditoria…" />;
  if (error || !evento) {
    return (
      <ErrorState
        title="Evento não carregado"
        message={error ?? 'Evento de auditoria não encontrado.'}
        onRetry={() => navigate('/auditoria')}
      />
    );
  }

  const alteracoes = entradasAlteracao(evento);

  return (
    <FormShell
      titulo={`Evento de auditoria #${evento.id}`}
      subtitulo={`${labelModuloAuditoria(evento.app_label)} · ${labelEntidadeAuditoria(evento.app_label, evento.model_name)} · registro #${evento.object_id}`}
      onVoltar={() => navigate('/auditoria')}
      somenteLeitura
      meta={
        evento.acao ? (
          <Badge variant="info">{labelAcaoAuditoria(evento.acao)}</Badge>
        ) : (
          <Badge variant={evento.operacao === 'CREATE' ? 'info' : 'neutral'}>
            {labelOperacaoAuditoria(evento.operacao)}
          </Badge>
        )
      }
    >
      <div className="space-y-4">
        <section aria-label="Resumo do evento" className="nexus-card p-5 sm:p-6">
          <h2 className="font-display text-[17px] font-semibold text-nexus-petrol">Resumo</h2>
          <dl className="mt-4 grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              ['Módulo', labelModuloAuditoria(evento.app_label)],
              ['Entidade', labelEntidadeAuditoria(evento.app_label, evento.model_name)],
              ['Registro', `#${evento.object_id}`],
              ['Operação', labelOperacaoAuditoria(evento.operacao)],
              ['Ação', evento.acao ? labelAcaoAuditoria(evento.acao) : '—'],
              ['Usuário', evento.ator?.nome || 'Sistema / usuário removido'],
              ['Quando', formatarDataLocal(evento.criado_em)],
            ].map(([rotulo, valor]) => (
              <div key={rotulo}>
                <dt className="text-[13px] font-semibold text-muted-foreground">{rotulo}</dt>
                <dd className="mt-0.5 text-sm font-medium text-foreground">{valor}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section aria-label="Antes e depois" className="nexus-card p-5 sm:p-6">
          <h2 className="font-display text-[17px] font-semibold text-nexus-petrol">Antes e depois</h2>
          {alteracoes.length === 0 ? (
            <p className="mt-3 text-sm text-muted-foreground">
              Evento de domínio sem diff de campos registrado.
            </p>
          ) : (
            <ul className="mt-4 space-y-3">
              {alteracoes.map(({ campo, alt }) => {
                const antes = 'antes' in alt ? alt.antes : null;
                const depois = 'depois' in alt ? alt.depois : null;
                return (
                  <li
                    key={campo}
                    className="flex flex-wrap items-center gap-x-3 gap-y-1.5 border-b border-border/60 pb-3 last:border-0 last:pb-0"
                    data-testid={`auditoria-detalhe-campo-${campo}`}
                  >
                    <span className="min-w-44 text-sm font-medium text-muted-foreground">
                      {labelCampoAuditoria(campo)}
                    </span>
                    {campoEhProtegido(alt) ? (
                      <Badge variant="neutral">{AUDITORIA_VALOR_PROTEGIDO}</Badge>
                    ) : (
                      <span className="flex flex-wrap items-center gap-2">
                        <Badge variant="danger" className="line-through">
                          {formatarValorAuditoria(antes)}
                        </Badge>
                        <ArrowRight aria-hidden className="h-3.5 w-3.5 text-muted-foreground" />
                        <Badge variant="success">{formatarValorAuditoria(depois)}</Badge>
                      </span>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      </div>
    </FormShell>
  );
}
