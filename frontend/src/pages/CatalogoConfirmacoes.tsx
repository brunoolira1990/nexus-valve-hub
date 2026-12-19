import { ConfirmacaoRegistroPage } from '@/pages/confirmacao/ConfirmacaoRegistroPage';
import { familiasProdutoService, produtosService } from '@/services/api/produtos';
import { materiaisService } from '@/services/api/materiais';
import { MATERIAL_CATEGORIA_LABELS } from '@/types/material';

/** Confirmações dedicadas do Catálogo (Lote 1): sem janela sobreposta. */

export function ProdutoExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir produto"
      confirmLabel="Excluir produto"
      backPath="/produtos"
      successMessage="Produto excluído com sucesso."
      loadErrorFallback="Não foi possível carregar o produto."
      confirmErrorFallback="Não foi possível excluir o produto."
      consequences={[
        'O produto sai do catálogo e deixa de aparecer nas buscas de novos registros.',
        'Se houver vínculos que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const produto = await produtosService.getById(id);
        return {
          titulo: produto.descricao,
          descricao: (
            <dl className="grid gap-1 sm:grid-cols-3">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Código</dt>
                <dd className="font-mono">{produto.codigo_completo || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Material</dt>
                <dd>{produto.material_nome || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">NCM</dt>
                <dd>{produto.ncm_efetivo?.codigo || produto.ncm || '—'}</dd>
              </div>
            </dl>
          ),
        };
      }}
      onConfirm={(id) => produtosService.delete(id)}
    />
  );
}

export function MaterialExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir material"
      confirmLabel="Excluir material"
      backPath="/materiais"
      successMessage="Material excluído com sucesso."
      loadErrorFallback="Não foi possível carregar o material."
      confirmErrorFallback="Não foi possível excluir o material."
      consequences={[
        'O material sai do catálogo. Esta ação não pode ser desfeita.',
        'Se houver vínculos que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const material = await materiaisService.getById(id);
        return {
          titulo: material.nome,
          descricao: (
            <dl className="grid gap-1 sm:grid-cols-3">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Código</dt>
                <dd className="font-mono">{material.codigo || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Categoria</dt>
                <dd>{MATERIAL_CATEGORIA_LABELS[material.categoria] ?? material.categoria}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Status</dt>
                <dd>{material.ativo ? 'Ativo' : 'Inativo'}</dd>
              </div>
            </dl>
          ),
        };
      }}
      onConfirm={(id) => materiaisService.delete(id)}
    />
  );
}

export function FamiliaExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir família"
      confirmLabel="Excluir família"
      backPath="/familias"
      successMessage="Família excluída com sucesso."
      loadErrorFallback="Não foi possível carregar a família."
      confirmErrorFallback="Não foi possível excluir a família."
      consequences={[
        'A família/figura sai do catálogo. Esta ação não pode ser desfeita.',
        'Se houver produtos ou vínculos que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const familia = await familiasProdutoService.getById(id);
        return {
          titulo: `${familia.codigo_figura} — ${familia.descricao_base}`,
          descricao: (
            <dl className="grid gap-1 sm:grid-cols-2">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Status</dt>
                <dd>{familia.ativo ? 'Ativa' : 'Inativa'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Tipo de peça</dt>
                <dd>{familia.tipo_peca || '—'}</dd>
              </div>
            </dl>
          ),
        };
      }}
      onConfirm={(id) => familiasProdutoService.delete(id)}
    />
  );
}

export function FamiliaStatusPage({ acao }: { acao: 'inativar' | 'reativar' }) {
  const inativar = acao === 'inativar';
  return (
    <ConfirmacaoRegistroPage
      title={inativar ? 'Inativar família' : 'Reativar família'}
      confirmLabel={inativar ? 'Inativar família' : 'Reativar família'}
      destructive={false}
      backPath="/familias"
      successMessage={inativar ? 'Família inativada com sucesso.' : 'Família reativada com sucesso.'}
      loadErrorFallback="Não foi possível carregar a família."
      confirmErrorFallback={
        inativar ? 'Não foi possível inativar a família.' : 'Não foi possível reativar a família.'
      }
      consequences={
        inativar
          ? [
              'A família deixa de ser oferecida para novos produtos.',
              'Produtos já cadastrados não são alterados e a família pode ser reativada depois.',
            ]
          : ['A família volta a ser oferecida para novos produtos.']
      }
      load={async (id) => {
        const familia = await familiasProdutoService.getById(id);
        return {
          titulo: `${familia.codigo_figura} — ${familia.descricao_base}`,
          descricao: `Status atual: ${familia.ativo ? 'Ativa' : 'Inativa'}.`,
        };
      }}
      onConfirm={async (id) => {
        await familiasProdutoService.update(id, { ativo: !inativar });
      }}
    />
  );
}
