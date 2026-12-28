import { ConfirmacaoRegistroPage } from '@/pages/confirmacao/ConfirmacaoRegistroPage';
import { crmService } from '@/services/api/crm';

/** Confirmações dedicadas do CRM (Lote 1): substituem a janela nativa. */

export function CRMLeadExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir interessado"
      confirmLabel="Excluir interessado"
      backPath="/crm/leads"
      successMessage="Interessado excluído."
      loadErrorFallback="Não foi possível carregar o interessado."
      confirmErrorFallback="Não foi possível excluir o interessado."
      consequences={[
        'O interessado sai do relacionamento com clientes e deixa de aparecer nas listas e no funil de vendas.',
        'Se houver vínculos que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const lead = await crmService.leads.getById(id);
        return {
          titulo: lead.nome,
          descricao: (
            <dl className="grid gap-1 sm:grid-cols-3">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Contato</dt>
                <dd>{lead.nome_contato || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">E-mail</dt>
                <dd className="break-words">{lead.email || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Cidade/UF</dt>
                <dd>{[lead.cidade, lead.uf].filter(Boolean).join('/') || '—'}</dd>
              </div>
            </dl>
          ),
        };
      }}
      onConfirm={(id) => crmService.leads.delete(id)}
    />
  );
}

export function CRMOportunidadeExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir oportunidade"
      confirmLabel="Excluir oportunidade"
      backPath="/crm/oportunidades"
      successMessage="Oportunidade excluída."
      loadErrorFallback="Não foi possível carregar a oportunidade."
      confirmErrorFallback="Não foi possível excluir a oportunidade."
      consequences={[
        'A oportunidade sai do funil de vendas do relacionamento com clientes.',
        'Se houver vínculos que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const oportunidade = await crmService.oportunidades.getById(id);
        return {
          titulo: oportunidade.titulo,
          descricao: (
            <dl className="grid gap-1 sm:grid-cols-3">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Cliente/interessado</dt>
                <dd>{oportunidade.cliente_nome || oportunidade.lead_nome || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Etapa</dt>
                <dd>{oportunidade.etapa || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Responsável</dt>
                <dd>{oportunidade.responsavel_nome || '—'}</dd>
              </div>
            </dl>
          ),
        };
      }}
      onConfirm={(id) => crmService.oportunidades.delete(id)}
    />
  );
}

export function CRMAtividadeExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir atividade"
      confirmLabel="Excluir atividade"
      backPath="/crm/atividades"
      successMessage="Atividade excluída."
      loadErrorFallback="Não foi possível carregar a atividade."
      confirmErrorFallback="Não foi possível excluir a atividade."
      consequences={[
        'A atividade sai da agenda do relacionamento com clientes.',
        'Se houver vínculos que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const atividade = await crmService.atividades.getById(id);
        return {
          titulo: atividade.titulo,
          descricao: (
            <dl className="grid gap-1 sm:grid-cols-3">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Tipo</dt>
                <dd>{atividade.tipo || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Status</dt>
                <dd>{atividade.status || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Responsável</dt>
                <dd>{atividade.responsavel_nome || '—'}</dd>
              </div>
            </dl>
          ),
        };
      }}
      onConfirm={(id) => crmService.atividades.delete(id)}
    />
  );
}
