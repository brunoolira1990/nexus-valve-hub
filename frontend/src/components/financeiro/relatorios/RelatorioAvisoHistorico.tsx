export function RelatorioAvisoHistorico({ mensagem }: { mensagem?: string | null }) {
  if (!mensagem) return null;
  return (
    <p className="text-sm text-warning-soft-foreground mb-4 erp-card p-3 border-l-4 border-l-warning bg-warning-soft">
      {mensagem}
    </p>
  );
}
