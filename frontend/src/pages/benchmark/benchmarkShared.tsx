import type { ReactNode } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { PageHeader } from '@/components/PageHeader';
import { DataTable, DataTableShell } from '@/components/nexus/DataTable';
import { EmptyState, ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { useDados } from '../rh/rhShared';

export { BannerErro, BannerSucesso, dataBr, mensagemErro, moeda, rotulo, useDados } from '../rh/rhShared';

/** Lista simples padrão Onda 2 (sem modal, sem submenu) das telas benchmark. */

export type ColunaBenchmark<T> = {
  titulo: string;
  alinhamento?: 'direita';
  render: (item: T) => ReactNode;
};

export function ListaBenchmark<T extends { id: number }>({
  titulo,
  descricao,
  buscar,
  colunas,
  vazioTitulo,
  vazioMensagem,
  recarregarSinal = 0,
  novoHref,
  novoLabel = 'Novo cadastro',
  detalheHref,
}: {
  titulo: string;
  descricao: string;
  buscar: () => Promise<T[]>;
  colunas: ColunaBenchmark<T>[];
  vazioTitulo: string;
  vazioMensagem: string;
  recarregarSinal?: number;
  novoHref?: string;
  novoLabel?: string;
  detalheHref?: (item: T) => string;
}) {
  const { dados, carregando, erro, recarregar } = useDados(buscar, [recarregarSinal]);
  const navigate = useNavigate();

  return (
    <div>
      <PageHeader
        title={titulo}
        description={descricao}
        onAdd={novoHref ? () => navigate(novoHref) : undefined}
        addLabel={novoLabel}
      />
      <DataTableShell>
        {carregando && !dados ? (
          <LoadingState variant="table" message={`Carregando ${titulo.toLowerCase()}…`} />
        ) : erro && !dados ? (
          <div className="p-5">
            <ErrorState message={erro} onRetry={() => void recarregar()} />
          </div>
        ) : !dados?.length ? (
          <EmptyState title={vazioTitulo} message={vazioMensagem} />
        ) : (
          <DataTable mobileMode="cards">
            <thead>
              <tr>
                {colunas.map((coluna) => (
                  <th
                    key={coluna.titulo}
                    className={coluna.alinhamento === 'direita' ? 'text-right' : undefined}
                  >
                    {coluna.titulo}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {dados.map((item) => (
                <tr
                  key={item.id}
                  className={detalheHref ? 'cursor-pointer' : undefined}
                  onClick={detalheHref ? () => navigate(detalheHref(item)) : undefined}
                >
                  {colunas.map((coluna, indice) => (
                    <td
                      key={coluna.titulo}
                      className={
                        coluna.alinhamento === 'direita'
                          ? 'whitespace-nowrap text-right tabular-nums'
                          : undefined
                      }
                      onClick={
                        indice > 0 && coluna.titulo === 'Ação'
                          ? (e) => e.stopPropagation()
                          : undefined
                      }
                    >
                      {indice === 0 && detalheHref ? (
                        <Link
                          to={detalheHref(item)}
                          className="font-semibold text-nexus-petrol hover:underline"
                          onClick={(e) => e.stopPropagation()}
                        >
                          {coluna.render(item)}
                        </Link>
                      ) : (
                        coluna.render(item)
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </DataTable>
        )}
      </DataTableShell>
    </div>
  );
}
