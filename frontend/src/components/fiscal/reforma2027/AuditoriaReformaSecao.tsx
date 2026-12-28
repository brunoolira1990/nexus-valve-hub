import { useEffect, useState } from 'react';
import { History } from 'lucide-react';
import { DedicatedSection } from '@/components/pattern/DedicatedSection';
import { auditoriaService, type RegistroAuditoria } from '@/services/api/auditoria';

export interface AuditoriaReformaAlvo {
  modelName: string;
  objectId: number;
  titulo: string;
}

type Props = {
  alvo: AuditoriaReformaAlvo | null;
  onClose: () => void;
};

function formatarValorAuditoria(val: unknown): string {
  if (val === null || val === undefined || val === '') return '—';
  if (typeof val === 'boolean') return val ? 'Sim' : 'Não';
  if (typeof val === 'object') {
    const obj = val as Record<string, unknown>;
    if (typeof obj.nome === 'string' && obj.nome) return obj.nome;
    return Object.entries(obj).filter(([, v]) => v !== null && v !== '').map(([k, v]) => `${k.replace(/_/g, ' ')}: ${String(v)}`).join(' · ') || '—';
  }
  return String(val);
}

export function AuditoriaReformaSecao({ alvo, onClose }: Props) {
  const [registros, setRegistros] = useState<RegistroAuditoria[]>([]);
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    if (!alvo) return;
    let ativo = true;
    setCarregando(true);
    setErro(null);
    auditoriaService
      .historicoObjeto('regras_fiscais', alvo.modelName, alvo.objectId, { page_size: 50 })
      .then((res) => {
        if (!ativo) return;
        setRegistros(res.results ?? []);
      })
      .catch(() => {
        if (!ativo) return;
        setErro('Não foi possível carregar a trilha de auditoria deste registro.');
      })
      .finally(() => {
        if (ativo) setCarregando(false);
      });
    return () => {
      ativo = false;
    };
  }, [alvo]);

  if (!alvo) return null;

  return (
    <DedicatedSection
      title="Trilha de Auditoria"
      description={
        <span className="inline-flex items-center gap-2">
          <History className="h-4 w-4 text-primary shrink-0" aria-hidden />
          {alvo.titulo} (#{alvo.objectId})
        </span>
      }
      onClose={onClose}
      className="mt-4"
      testId="auditoria-reforma-secao"
    >
      <div className="space-y-3">
          {carregando ? (
            <p className="text-xs text-muted-foreground">Carregando histórico auditado...</p>
          ) : erro ? (
            <p className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-xs text-destructive">
              {erro}
            </p>
          ) : registros.length === 0 ? (
            <p className="text-xs text-muted-foreground">
              Nenhum evento de auditoria registrado para este item.
            </p>
          ) : (
            registros.map((reg) => {
              const campos = Object.entries(reg.alteracoes || {}).filter(([k]) => !k.startsWith('_'));
              return (
                <div
                  key={reg.id}
                  className="rounded-md border border-border bg-card p-3 space-y-2 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center rounded bg-primary/10 px-2 py-0.5 font-mono text-[11px] font-semibold text-primary">
                      {reg.operacao}
                    </span>
                    <span className="text-[11px] text-muted-foreground">
                      {reg.ator?.nome || 'Sistema'} · {reg.criado_em?.slice(0, 19).replace('T', ' ')}
                    </span>
                  </div>
                  {campos.length > 0 ? (
                    <ul className="space-y-1 border-t border-border/60 pt-2">
                      {campos.map(([campo, diff]) => (
                        <li key={campo} className="flex flex-wrap items-baseline gap-1.5">
                          <span className="font-mono text-[11px] font-medium text-foreground">
                            {campo}:
                          </span>
                          {'sensivel' in diff && diff.sensivel ? (
                            <span className="text-muted-foreground italic">campo sensível alterado</span>
                          ) : (
                            <span className="text-muted-foreground">
                              {formatarValorAuditoria(diff.antes)} →{' '}
                              <strong className="text-foreground">
                                {formatarValorAuditoria(diff.depois)}
                              </strong>
                            </span>
                          )}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              );
            })
          )}
      </div>
    </DedicatedSection>
  );
}
