import { useEffect, useState } from 'react';
import { History, X } from 'lucide-react';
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
    return JSON.stringify(val);
  }
  return String(val);
}

export function AuditoriaReformaDrawer({ alvo, onClose }: Props) {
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
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/40"
      role="dialog"
      aria-modal="true"
      aria-label={`Auditoria de ${alvo.titulo}`}
      data-testid="auditoria-reforma-drawer"
    >
      <div className="flex h-full w-full max-w-lg flex-col bg-background border-l border-border shadow-xl">
        <div className="flex items-center justify-between border-b border-border px-4 py-3">
          <div className="flex items-center gap-2 min-w-0">
            <History className="h-4 w-4 text-primary shrink-0" />
            <div className="min-w-0">
              <h3 className="text-sm font-semibold truncate">Trilha de Auditoria</h3>
              <p className="text-xs text-muted-foreground truncate">
                {alvo.titulo} (#{alvo.objectId})
              </p>
            </div>
          </div>
          <button
            type="button"
            className="erp-btn-outline erp-btn-sm"
            onClick={onClose}
            aria-label="Fechar trilha de auditoria"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-3">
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
      </div>
    </div>
  );
}
