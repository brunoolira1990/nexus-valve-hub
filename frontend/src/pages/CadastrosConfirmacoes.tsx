import { ConfirmacaoRegistroPage } from '@/pages/confirmacao/ConfirmacaoRegistroPage';
import { empresasService } from '@/services/api/empresas';
import { fornecedoresService } from '@/services/api/fornecedores';
import { transportadorasService } from '@/services/api/transportadoras';
import { colaboradoresService } from '@/services/api/colaboradores';
import { formatCnpj } from '@/lib/masks';

/** Confirmações dedicadas de Cadastros (Lote 2): sem janela sobreposta. */

function Detalhes({ itens }: { itens: [string, string][] }) {
  return (
    <dl className="grid gap-1 sm:grid-cols-3">
      {itens.map(([rotulo, valor]) => (
        <div key={rotulo}>
          <dt className="text-xs font-medium uppercase tracking-wide">{rotulo}</dt>
          <dd>{valor || '—'}</dd>
        </div>
      ))}
    </dl>
  );
}

const consequencias = (objeto: string) => [
  `O cadastro de ${objeto} é excluído e deixa de aparecer nas listas e buscas de novos registros.`,
  'Se houver vínculos que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
];

export function EmpresaExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir empresa"
      confirmLabel="Excluir empresa"
      backPath="/empresas"
      successMessage="Empresa excluída com sucesso."
      loadErrorFallback="Não foi possível carregar a empresa."
      confirmErrorFallback="Não foi possível excluir a empresa."
      consequences={consequencias('empresa')}
      load={async (id) => {
        const empresa = await empresasService.getById(id);
        return {
          titulo: empresa.razao_social,
          descricao: (
            <Detalhes
              itens={[
                ['CNPJ', formatCnpj(empresa.cnpj ?? '')],
                ['Cidade/UF', [empresa.cidade, empresa.uf].filter(Boolean).join('/')],
                ['Ambiente NF-e', empresa.nfe_ambiente === 'producao' ? 'Produção' : 'Homologação'],
              ]}
            />
          ),
        };
      }}
      onConfirm={(id) => empresasService.delete(id)}
    />
  );
}

export function FornecedorExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir fornecedor"
      confirmLabel="Excluir fornecedor"
      backPath="/fornecedores"
      successMessage="Fornecedor excluído com sucesso."
      loadErrorFallback="Não foi possível carregar o fornecedor."
      confirmErrorFallback="Não foi possível excluir o fornecedor."
      consequences={consequencias('fornecedor')}
      load={async (id) => {
        const fornecedor = await fornecedoresService.getById(id);
        return {
          titulo: fornecedor.razao_social,
          descricao: (
            <Detalhes
              itens={[
                ['CNPJ', formatCnpj(fornecedor.cnpj ?? '')],
                ['Cidade/UF', [fornecedor.cidade, fornecedor.uf].filter(Boolean).join('/')],
                ['Status', fornecedor.ativo ? 'Ativo' : 'Inativo'],
              ]}
            />
          ),
        };
      }}
      onConfirm={(id) => fornecedoresService.delete(id)}
    />
  );
}

export function TransportadoraExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir transportadora"
      confirmLabel="Excluir transportadora"
      backPath="/transportadoras"
      successMessage="Transportadora excluída com sucesso."
      loadErrorFallback="Não foi possível carregar a transportadora."
      confirmErrorFallback="Não foi possível excluir a transportadora."
      consequences={consequencias('transportadora')}
      load={async (id) => {
        const transportadora = await transportadorasService.getById(id);
        return {
          titulo: transportadora.razao_social,
          descricao: (
            <Detalhes
              itens={[
                ['CNPJ', formatCnpj(transportadora.cnpj ?? '')],
                ['Cidade/UF', [transportadora.cidade, transportadora.uf].filter(Boolean).join('/')],
                ['Status', transportadora.ativo ? 'Ativa' : 'Inativa'],
              ]}
            />
          ),
        };
      }}
      onConfirm={(id) => transportadorasService.delete(id)}
    />
  );
}

export function ColaboradorExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir colaborador"
      confirmLabel="Excluir colaborador"
      backPath="/colaboradores"
      successMessage="Colaborador excluído com sucesso."
      loadErrorFallback="Não foi possível carregar o colaborador."
      confirmErrorFallback="Não foi possível excluir o colaborador."
      consequences={[
        'O cadastro do colaborador é excluído e ele deixa de aparecer nas listas e seleções de novos registros.',
        'Se houver vínculos que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const colaborador = await colaboradoresService.getById(id);
        return {
          titulo: colaborador.nome,
          descricao: (
            <Detalhes
              itens={[
                ['Código', colaborador.codigo ?? ''],
                ['E-mail', colaborador.email ?? ''],
                ['Status', colaborador.ativo ? 'Ativo' : 'Inativo'],
              ]}
            />
          ),
        };
      }}
      onConfirm={(id) => colaboradoresService.delete(id)}
    />
  );
}
