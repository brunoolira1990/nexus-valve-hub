import { ChevronDown, MessageSquare } from 'lucide-react';
import { Chatter, type ChatterEntityType } from '@/components/layout/Chatter';

/**
 * Histórico e notas internas do cadastro (Bruno 25/12): fora da lateral
 * espremida do formulário. Seção larga e recolhida no fim da página;
 * registro novo (sem id) não ocupa espaço nenhum.
 */
export function HistoricoNotasSection({
  entityType,
  entityId,
}: {
  entityType: ChatterEntityType;
  entityId: number | null;
}) {
  if (entityId == null) return null;
  return (
    <details
      className="group mt-8 rounded-xl border border-border bg-card shadow-sm"
      data-testid="historico-notas-section"
    >
      <summary className="flex cursor-pointer list-none items-center gap-3 px-6 py-5 md:px-8 [&::-webkit-details-marker]:hidden">
        <MessageSquare className="h-5 w-5 shrink-0 text-muted-foreground" />
        <span className="min-w-0">
          <span className="block text-base font-semibold text-foreground">
            Histórico e notas internas
          </span>
          <span className="block text-sm text-muted-foreground">
            Alterações, notas e atividades deste cadastro — abra só quando precisar.
          </span>
        </span>
        <ChevronDown className="ml-auto h-5 w-5 shrink-0 text-muted-foreground transition-transform group-open:rotate-180" />
      </summary>
      <div className="border-t border-border px-6 py-6 md:px-8">
        <Chatter entityType={entityType} entityId={entityId} />
      </div>
    </details>
  );
}
