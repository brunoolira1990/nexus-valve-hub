import { ConfirmacaoRegistroPage } from '@/pages/confirmacao/ConfirmacaoRegistroPage';
import {
  contratosRepresentacaoService,
  pedidosRepresentacaoService,
  representadasService,
} from '@/services/api/representacao';

/** Confirmações dedicadas de exclusão da Representação (Lote 4). */

export function RepresentadaExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir empresa representada"
      confirmLabel="Excluir empresa representada"
      backPath="/representacao/representadas"
      successMessage="Empresa representada excluída."
      loadErrorFallback="Não foi possível carregar a empresa representada."
      confirmErrorFallback="Não foi possível excluir a empresa representada."
      consequences={[
        'A empresa representada sai da lista de representadas.',
        'Se houver contratos, pedidos ou vínculos que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const rep = await representadasService.getById(id);
        return {
          titulo: rep.razao_social,
          descricao: (
            <dl className="grid gap-1 sm:grid-cols-3">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">CNPJ</dt>
                <dd className="font-mono text-xs">{rep.cnpj || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Cidade/UF</dt>
                <dd>{rep.cidade && rep.uf ? `${rep.cidade}/${rep.uf}` : rep.cidade || rep.uf || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Status</dt>
                <dd>{rep.ativo ? 'Ativa' : 'Inativa'}</dd>
              </div>
            </dl>
          ),
        };
      }}
      onConfirm={(id) => representadasService.delete(id)}
    />
  );
}

export function ContratoRepresentacaoExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir contrato de representação"
      confirmLabel="Excluir contrato"
      backPath="/representacao/contratos"
      successMessage="Contrato excluído."
      loadErrorFallback="Não foi possível carregar o contrato."
      confirmErrorFallback="Não foi possível excluir o contrato."
      consequences={[
        'O contrato e suas versões de regras de comissão saem da lista de contratos.',
        'Fechamentos de comissão já congelados não são recalculados por esta exclusão.',
        'Se houver vínculos que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const c = await contratosRepresentacaoService.getById(id);
        return {
          titulo: `${c.numero} — ${c.titulo}`,
          descricao: (
            <dl className="grid gap-1 sm:grid-cols-3">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Representada</dt>
                <dd>{c.representada_nome || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Versão vigente</dt>
                <dd>{c.versao_vigente_numero ? `v${c.versao_vigente_numero}` : '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Status</dt>
                <dd>{c.status_label || c.status}</dd>
              </div>
            </dl>
          ),
        };
      }}
      onConfirm={(id) => contratosRepresentacaoService.delete(id)}
    />
  );
}

export function PedidoRepresentacaoExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir pedido de representação"
      confirmLabel="Excluir pedido de representação"
      backPath="/representacao/pedidos"
      successMessage="Pedido de representação excluído."
      loadErrorFallback="Não foi possível carregar o pedido de representação."
      confirmErrorFallback="Não foi possível excluir o pedido de representação."
      consequences={[
        'O rascunho do pedido de representação sai da lista de pedidos.',
        'Se o pedido já tiver faturamento, documentos vinculados ou outro efeito operacional, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const p = await pedidosRepresentacaoService.getById(id);
        return {
          titulo: `Pedido de representação ${p.numero}`,
          descricao: (
            <dl className="grid gap-1 sm:grid-cols-3">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Representada</dt>
                <dd>{p.representada_nome || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Cliente comprador</dt>
                <dd>{p.cliente_nome || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Status</dt>
                <dd>{p.status_label || p.status}</dd>
              </div>
            </dl>
          ),
        };
      }}
      onConfirm={(id) => pedidosRepresentacaoService.delete(id)}
    />
  );
}
