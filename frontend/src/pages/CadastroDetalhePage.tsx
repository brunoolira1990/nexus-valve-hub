import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Pencil, Plus } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { Cadastro360Panel } from '@/components/cadastros/Cadastro360Panel';
import { HistoricoNotasSection } from '@/components/cadastros/HistoricoNotasSection';
import api, { apiErrorMessage } from '@/services/api/config';

type Cadastro = {
  id: number;
  razao_social: string;
  nome_fantasia?: string;
  cnpj?: string;
};

/**
 * Página de detalhe própria de cliente/fornecedor (item 6): visão 360
 * completa e aberta, tudo ligado e filtrado, com atalhos de ação.
 * Editar continua no formulário.
 */
export default function CadastroDetalhePage({ tipo }: { tipo: 'cliente' | 'fornecedor' }) {
  const { id } = useParams<{ id: string }>();
  const cadastroId = Number(id) || null;
  const [cadastro, setCadastro] = useState<Cadastro | null>(null);
  const [erro, setErro] = useState('');
  const plural = tipo === 'cliente' ? 'clientes' : 'fornecedores';
  const rotulo = tipo === 'cliente' ? 'Cliente' : 'Fornecedor';

  useEffect(() => {
    if (!cadastroId) return;
    let ativo = true;
    api
      .get<Cadastro>(`${plural}/${cadastroId}/`)
      .then((r) => {
        if (ativo) setCadastro(r.data);
      })
      .catch((e) => {
        if (ativo) setErro(apiErrorMessage(e, { fallback: `Não foi possível carregar o ${rotulo.toLowerCase()}.` }));
      });
    return () => {
      ativo = false;
    };
  }, [cadastroId, plural, rotulo]);

  if (!cadastroId) return <p className="text-sm text-destructive">{rotulo} inválido.</p>;
  if (erro) return <p className="text-sm text-destructive" role="alert">{erro}</p>;

  const nome = cadastro?.nome_fantasia || cadastro?.razao_social || `${rotulo} #${cadastroId}`;

  return (
    <div className="space-y-5">
      <PageHeader
        title={nome}
        description={
          cadastro
            ? `${rotulo}${cadastro.cnpj ? ` · ${cadastro.cnpj}` : ''}${cadastro.nome_fantasia && cadastro.razao_social ? ` · ${cadastro.razao_social}` : ''}`
            : `Carregando ${rotulo.toLowerCase()}…`
        }
        actions={
          <div className="flex flex-wrap gap-2">
            <Link to={`/${plural}`} className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5">
              <ArrowLeft className="h-4 w-4" /> {tipo === 'cliente' ? 'Clientes' : 'Fornecedores'}
            </Link>
            {tipo === 'cliente' ? (
              <>
                <Link to={`/propostas/nova?cliente_id=${cadastroId}`} className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5">
                  <Plus className="h-4 w-4" /> Nova proposta
                </Link>
                <Link to={`/pedidos-venda?cliente_id=${cadastroId}`} className="erp-btn-outline erp-btn-sm">
                  Pedidos de venda
                </Link>
              </>
            ) : (
              <>
                <Link to={`/pedidos-compra/novo?fornecedor_id=${cadastroId}`} className="erp-btn-outline erp-btn-sm inline-flex items-center gap-1.5">
                  <Plus className="h-4 w-4" /> Novo pedido de compra
                </Link>
                <Link to={`/pedidos-compra?fornecedor_id=${cadastroId}`} className="erp-btn-outline erp-btn-sm">
                  Pedidos de compra
                </Link>
              </>
            )}
            <Link to={`/${plural}/${cadastroId}/edit`} className="erp-btn-primary erp-btn-sm inline-flex items-center gap-1.5">
              <Pencil className="h-4 w-4" /> Editar cadastro
            </Link>
          </div>
        }
      />

      <Cadastro360Panel path={`${plural}/`} id={cadastroId} aberta />
      <HistoricoNotasSection entityType={tipo} entityId={cadastroId} />
    </div>
  );
}
