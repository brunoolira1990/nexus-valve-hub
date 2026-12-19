import { Link } from 'react-router-dom';
import { ArrowLeft, ArrowRight, FolderTree, PackagePlus, ShoppingCart } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';

/**
 * Criação rápida em página dedicada. Só destinos reais já existentes:
 * produto, família e pedido de compra. Nenhuma rota é inventada aqui.
 */
const CREATE_ITEMS = [
  {
    label: 'Novo produto',
    description: 'Cadastrar produto no catálogo.',
    path: '/produtos/novo',
    icon: PackagePlus,
  },
  {
    label: 'Nova família',
    description: 'Criar família de produtos e herança dimensional.',
    path: '/familias/nova',
    icon: FolderTree,
  },
  {
    label: 'Novo pedido de compra',
    description: 'Abrir pedido para fornecedor.',
    path: '/pedidos-compra/novo',
    icon: ShoppingCart,
  },
];

export default function NovoPage() {
  return (
    <div>
      <Link to="/apps" className="nexus-back-btn">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Voltar para o início
      </Link>
      <PageHeader
        title="Novo"
        description="Escolha o que você quer criar. Cada opção abre a página dedicada do cadastro."
      />
      <div className="grid gap-3.5 sm:grid-cols-2 xl:grid-cols-3">
        {CREATE_ITEMS.map((item) => (
          <Link
            key={item.path}
            to={item.path}
            className="nexus-fn-card group focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <span className="ic">
              <item.icon className="h-[22px] w-[22px]" aria-hidden />
            </span>
            <b className="block text-[15.5px] text-nexus-petrol">{item.label}</b>
            <span className="mt-1 block text-[13px] leading-[1.5] text-muted-foreground">{item.description}</span>
            <span className="mt-3 flex items-center gap-1 text-[13px] font-semibold text-nexus-orange-strong">
              Criar
              <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden />
            </span>
          </Link>
        ))}
      </div>
    </div>
  );
}
