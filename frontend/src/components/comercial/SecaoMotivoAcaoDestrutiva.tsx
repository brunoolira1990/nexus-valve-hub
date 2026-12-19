import { useEffect, useRef, useState } from 'react';

const MOTIVO_MIN = 10;

type Props = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description: string;
  avisoSefaz?: string;
  detalhes?: React.ReactNode;
  confirmLabel: string;
  loading?: boolean;
  onConfirm: (motivo: string) => void | Promise<void>;
};

/**
 * Confirmação destrutiva com motivo obrigatório em seção dedicada (Lote 4),
 * preservando o estado não salvo da tela pai. Substitui o modal no Comercial,
 * no Financeiro e na NF-e de saída e de entrada; o antigo modal de motivo
 * foi removido no Lote 6C. Foco inicial em Voltar.
 */
export function SecaoMotivoAcaoDestrutiva({
  open,
  onOpenChange,
  title,
  description,
  avisoSefaz,
  detalhes,
  confirmLabel,
  loading = false,
  onConfirm,
}: Props) {
  const [motivo, setMotivo] = useState('');
  const [erro, setErro] = useState<string | null>(null);
  const voltarRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (open) voltarRef.current?.focus();
  }, [open]);

  if (!open) return null;

  const fechar = () => {
    if (loading) return;
    setMotivo('');
    setErro(null);
    onOpenChange(false);
  };

  const confirmar = async () => {
    const m = motivo.trim();
    if (m.length < MOTIVO_MIN) {
      setErro(`Informe um motivo com pelo menos ${MOTIVO_MIN} caracteres.`);
      return;
    }
    setErro(null);
    await onConfirm(m);
    setMotivo('');
    onOpenChange(false);
  };

  return (
    <section
      aria-label={title}
      className="nexus-card space-y-3 border-warning/50 p-[var(--card-padding)]"
    >
      <div>
        <h2 className="text-sm font-semibold text-foreground">{title}</h2>
        <p className="mt-1 text-sm text-muted-foreground">{description}</p>
      </div>
      {avisoSefaz ? (
        <p className="rounded-md border border-warning/40 bg-warning-soft px-3 py-2 text-sm text-warning-soft-foreground">
          {avisoSefaz}
        </p>
      ) : null}
      {detalhes}
      <div className="space-y-1">
        <label className="text-xs font-medium text-muted-foreground" htmlFor="motivo-acao-secao">
          Motivo do estorno/descarte
        </label>
        <textarea
          id="motivo-acao-secao"
          className="erp-input min-h-[88px] w-full text-sm"
          value={motivo}
          onChange={(e) => setMotivo(e.target.value)}
          placeholder="Ex.: erro de quantidade antes da emissão"
          disabled={loading}
          aria-invalid={Boolean(erro)}
          aria-describedby={erro ? 'motivo-acao-secao-erro' : undefined}
        />
        {erro ? (
          <p id="motivo-acao-secao-erro" role="alert" className="text-xs text-destructive">
            {erro}
          </p>
        ) : null}
      </div>
      <div className="flex flex-col-reverse gap-2 border-t border-border pt-3 sm:flex-row sm:justify-between">
        <button
          ref={voltarRef}
          type="button"
          className="erp-btn-outline"
          disabled={loading}
          onClick={fechar}
        >
          Voltar
        </button>
        <button
          type="button"
          className="erp-btn-primary border-destructive bg-destructive hover:bg-destructive/90"
          disabled={loading}
          onClick={() => void confirmar()}
        >
          {loading ? 'Processando…' : confirmLabel}
        </button>
      </div>
    </section>
  );
}
