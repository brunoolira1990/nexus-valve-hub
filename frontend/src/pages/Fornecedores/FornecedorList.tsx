import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Pencil, Star, Trash2 } from 'lucide-react';
import { fornecedoresService } from '@/services/api/fornecedores';
import type { Fornecedor } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { formatCnpj, formatTelefone } from '@/components/masks';
import { DataTable } from '@/components/nexus/DataTable';
import { NexusButton } from '@/components/nexus';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import {
  CadastroIdentidade,
  CadastroKpi,
  CadastroStatusFiltro,
  numeroResumo,
  useCadastroResumo,
} from '@/components/cadastros/CadastroResumo';

/** Fornecedores — redesenho Cadastros Onda 2: KPIs, avaliação, prazo e condições. */
const FornecedorList = () => {
  const navigate = useNavigate();
  const resumo = useCadastroResumo('fornecedores/');
  const [statusFiltro, setStatusFiltro] = useState('');
  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, setFilter, loading, error, reload,
  } = usePaginatedList<Fornecedor>({ fetchPage: fornecedoresService.listPaginated });

  const trocarStatus = (valor: string) => {
    setStatusFiltro(valor);
    setFilter('ativo', valor);
  };

  return (
    <ListPageShell
      title="Fornecedores"
      description="Cadastro de fornecedores e dados comerciais/fiscais para compras e entradas, compartilhado entre empresas com avaliação e condições por empresa."
      onAdd={() => navigate('/fornecedores/novo')}
      addLabel="Novo fornecedor"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar por razão social, fantasia, CNPJ ou cidade…"
      loading={loading}
      error={error}
      empty={items.length === 0}
      emptyTitle="Nenhum fornecedor encontrado."
      emptyMessage="Ajuste a busca/filtro ou cadastre o primeiro fornecedor."
      emptyActionLabel="Novo fornecedor"
      onEmptyAction={() => navigate('/fornecedores/novo')}
      onRetry={() => void reload()}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
      summary={
        <>
          <CadastroKpi rotulo="Fornecedores ativos" valor={numeroResumo(resumo, 'ativos')} detalhe={`${numeroResumo(resumo, 'novos_mes')} novo(s) no mês`} />
          <CadastroKpi rotulo="Sem avaliação" valor={numeroResumo(resumo, 'sem_avaliacao')} detalhe="qualidade, prazo e preço" />
          <CadastroKpi rotulo="Sem contato" valor={numeroResumo(resumo, 'sem_contato')} detalhe={`${numeroResumo(resumo, 'inativos')} inativo(s)`} />
        </>
      }
      filters={<CadastroStatusFiltro valor={statusFiltro} onChange={trocarStatus} />}
    >
      <DataTable mobileMode="cards">
        <thead>
          <tr>
            <th>Fornecedor</th>
            <th>CNPJ</th>
            <th>Cidade/UF</th>
            <th>Contato</th>
            <th>Prazo / condição</th>
            <th>Avaliação</th>
            <th>Status</th>
            <th className="w-24">Ações</th>
          </tr>
        </thead>
        <tbody>
          {items.map((fornecedor) => (
            <tr
              key={fornecedor.id}
              className={`cursor-pointer ${!fornecedor.ativo ? 'opacity-60' : ''}`}
              title="Abrir fornecedor"
              onClick={() => navigate(`/fornecedores/${fornecedor.id}/edit`)}
            >
              <td>
                <CadastroIdentidade nome={fornecedor.razao_social} detalhe={fornecedor.nome_fantasia || null} />
              </td>
              <td className="whitespace-nowrap tabular-nums">{formatCnpj(fornecedor.cnpj) || '—'}</td>
              <td className="whitespace-nowrap">{[fornecedor.cidade, fornecedor.uf].filter(Boolean).join('/') || '—'}</td>
              <td className="max-w-[200px]">
                <div className="truncate whitespace-nowrap" title={fornecedor.contato_responsavel || undefined}>{fornecedor.contato_responsavel || '—'}</div>
                <div className="truncate text-xs tabular-nums text-muted-foreground">
                  {formatTelefone(fornecedor.telefone || fornecedor.celular) || fornecedor.email || ''}
                </div>
              </td>
              <td className="max-w-[190px]">
                <div className="whitespace-nowrap">{fornecedor.prazo_entrega ? `${fornecedor.prazo_entrega} dias` : '—'}</div>
                <div className="truncate text-xs text-muted-foreground" title={fornecedor.condicao_pagamento_texto || undefined}>{fornecedor.condicao_pagamento_texto || ''}</div>
              </td>
              <td>
                {fornecedor.avaliacao_media ? (
                  <span className="inline-flex items-center gap-1 font-semibold tabular-nums">
                    <Star className="h-4 w-4 fill-amber-400 text-amber-400" aria-hidden />
                    {Number(fornecedor.avaliacao_media).toFixed(1)}
                    <span className="text-xs font-normal text-muted-foreground">({fornecedor.avaliacoes_count ?? 0})</span>
                  </span>
                ) : (
                  <span className="whitespace-nowrap text-xs text-muted-foreground">Sem avaliação</span>
                )}
              </td>
              <td>
                <StatusBadge status={fornecedor.ativo ? 'Ativo' : 'Inativo'} tooltip={fornecedor.motivo_inativacao || undefined} />
              </td>
              <td>
                <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
                  <NexusButton type="button" variant="ghost" size="icon" className="h-9 w-9"
                    aria-label={`Editar ${fornecedor.razao_social}`} title="Editar fornecedor"
                    onClick={() => navigate(`/fornecedores/${fornecedor.id}/edit`)}>
                    <Pencil className="h-4 w-4" aria-hidden />
                  </NexusButton>
                  <NexusButton type="button" variant="ghost" size="icon"
                    className="h-9 w-9 text-destructive hover:bg-destructive/10 hover:text-destructive"
                    aria-label={`Excluir ${fornecedor.razao_social}`} title="Excluir fornecedor"
                    onClick={() => navigate(`/fornecedores/${fornecedor.id}/excluir`)}>
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </NexusButton>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </DataTable>
    </ListPageShell>
  );
};

export default FornecedorList;
