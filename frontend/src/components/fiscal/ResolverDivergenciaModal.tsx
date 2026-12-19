import { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2 } from 'lucide-react';

import { DedicatedSection } from '@/components/pattern/DedicatedSection';

export type DivergenciaContexto = {
  chave: string;
  titulo: string;
  descricao: string;
};

export type ResolverDivergenciaSecaoProps = {
  divergencia: DivergenciaContexto | null;
  salvando?: boolean;
  onClose: () => void;
  onConfirmar: (registroAuditavel: string) => Promise<void> | void;
};

export function ResolverDivergenciaSecao({
  divergencia,
  salvando = false,
  onClose,
  onConfirmar,
}: ResolverDivergenciaSecaoProps) {
  const [motivo, setMotivo] = useState('');

  useEffect(() => {
    if (divergencia) {
      setMotivo('');
    }
  }, [divergencia]);

  const motivoLimpo = motivo.trim();
  const podeConfirmar = motivoLimpo.length > 0 && !salvando;

  const handleConfirmar = async () => {
    if (!divergencia || !podeConfirmar) return;
    const registro = `[${divergencia.titulo}] Divergência aceita por ${motivoLimpo}`;
    await onConfirmar(registro);
  };

  if (!divergencia) return null;
  return (
    <DedicatedSection title="Resolver Divergência" description={divergencia.titulo} onClose={onClose}>
      {divergencia ? (
        <div className="space-y-3 text-xs" data-testid="secao-resolver-divergencia-body">
          <div className="rounded-md border border-warning/80 bg-warning-soft p-2.5 text-warning-soft-foreground flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-warning-soft-foreground " />
            <span>{divergencia.descricao}</span>
          </div>

          <div className="space-y-1">
            <label
              htmlFor="input-motivo-divergencia"
              className="block text-xs font-medium text-foreground"
            >
              Motivo curto da aceitação <span className="text-destructive">*</span>
            </label>
            <input
              id="input-motivo-divergencia"
              data-testid="input-motivo-divergencia"
              type="text"
              className="erp-input h-9 w-full text-xs"
              placeholder="Ex.: tolerância comercial aprovada pelo comprador"
              value={motivo}
              disabled={salvando}
              onChange={(e) => setMotivo(e.target.value)}
            />
            <p className="text-[11px] text-muted-foreground">
              Registro auditável:{' '}
              <span className="font-mono text-foreground">
                Divergência aceita por {motivoLimpo || '[motivo]'}
              </span>
            </p>
          </div>
        </div>
      ) : null}
      <div className="flex items-center justify-end gap-2 border-t border-border pt-3">
        <button type="button" className="erp-btn-outline erp-btn-sm" onClick={onClose} disabled={salvando}>Cancelar</button>
        <button type="button" data-testid="btn-confirmar-divergencia" className="erp-btn-primary erp-btn-sm inline-flex items-center gap-1.5" disabled={!podeConfirmar} onClick={() => void handleConfirmar()}>
          <CheckCircle2 className="h-3.5 w-3.5" />
          <span>{salvando ? 'Registrando...' : 'Confirmar aceitação'}</span>
        </button>
      </div>
    </DedicatedSection>
  );
}

/** Alias p/ painel protegido NFeEntradaConferenciaPanel (não editar); sem overlay. */
export const ResolverDivergenciaModal = ResolverDivergenciaSecao;
export type ResolverDivergenciaModalProps = ResolverDivergenciaSecaoProps;

