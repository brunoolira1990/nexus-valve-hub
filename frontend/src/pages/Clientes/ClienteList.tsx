import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Pencil, Trash2 } from 'lucide-react';
import { clientesService } from '@/services/api/clientes';
import type { Cliente } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { formatCnpj, formatTelefone } from '@/components/masks';
import { DataTable } from '@/components/nexus/DataTable';
import { NexusButton } from '@/components/nexus';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import {
  CadastroAvatar,
  CadastroKpi,
  CadastroStatusFiltro,
  numeroResumo,
  useCadastroResumo,
} from '@/components/cadastros/CadastroResumo';
import { formatMoneyBRL } from '@/lib/numberFields';

/** Clientes — redesenho Cadastros Onda 2: KPIs, filtros de status, crédito e condições. */
const ClienteList = () => {
  const navigate = useNavigate();
  const resumo = useCadastroResumo('clientes/');
  const [statusFiltro, setStatusFiltro] = useState('');
  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, setFilter, loading, error, reload,
  } = usePaginatedList<Cliente>({ fetchPage: clientesService.listPaginated });

  const trocarStatus = (valor: string) => {
    setStatusFiltro(valor);
    setFilter('ativo', valor === 'bloqueados' ? '' : valor);
    setFilter('bloqueado', valor === 'bloqueados' ? 'true' : '');
  };

  return (
    <ListPageShell
      title="Clientes"
      description="Cadastro compartilhado entre empresas, com crédito e condições por empresa."
      onAdd={() => navigate('/clientes/novo')}
      addLabel="Novo cliente"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar por razão social, fantasia, CNPJ ou cidade…"
      loading={loading}
      error={error}
      empty={items.length === 0}
      emptyTitle="Nenhum cliente encontrado"
      emptyMessage="Ajuste a busca/filtro ou cadastre o primeiro cliente."
      emptyActionLabel="Novo cliente"
      onEmptyAction={() => navigate('/clientes/novo')}
      onRetry={() => void reload()}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
      summary={
        <>
          <CadastroKpi rotulo="Clientes" valor={numeroResumo(resumo, 'total')} detalhe={`${numeroResumo(resumo, 'ativos')} ativos`} />
          <CadastroKpi rotulo="Bloqueados" valor={numeroResumo(resumo, 'bloqueados')} detalhe="crédito/venda travados" />
          <CadastroKpi rotulo="Limite de crédito" valor={formatMoneyBRL(resumo?.limite_credito_total ?? 0)} detalhe="soma dos clientes ativos" />
        </>
      }
      filters={<CadastroStatusFiltro valor={statusFiltro} onChange={trocarStatus} comBloqueados />}
    >
      <DataTable mobileMode="cards">
        <thead>
          <tr>
            <th>Cliente</th>
            <th>CNPJ</th>
            <th>Cidade/UF</th>
            <th>Contato</th>
            <th>Limite / condição</th>
            <th>Status</th>
            <th className="w-24">Ações</th>
          </tr>
        </thead>
        <tbody>
          {items.map((cliente) => (
            <tr
              key={cliente.id}
              className={`cursor-pointer ${!cliente.ativo ? 'opacity-60' : ''}`}
              title="Abrir cliente"
              onClick={() => navigate(`/clientes/${cliente.id}/edit`)}
            >
              <td>
                <div className="flex items-center gap-3">
                  <CadastroAvatar nome={cliente.razao_social} />
                  <div>
                    <div className="text-[14.5px] font-semibold text-nexus-petrol">{cliente.razao_social}</div>
                {cliente.nome_fantasia ? (
                  <div className="text-xs text-muted-foreground">{cliente.nome_fantasia}</div>
                ) : null}
                </div>
              </div>
            </td>
              <td className="tabular-nums">{formatCnpj(cliente.cnpj) || '—'}</td>
              <td>{[cliente.cidade, cliente.uf].filter(Boolean).join('/') || '—'}</td>
              <td>
                <div>{cliente.contato_responsavel || '—'}</div>
                <div className="text-xs tabular-nums text-muted-foreground">
                  {formatTelefone(cliente.telefone || cliente.celular) || cliente.email || ''}
                </div>
              </td>
              <td>
                <div className="tabular-nums">{Number(cliente.limite_credito) > 0 ? formatMoneyBRL(cliente.limite_credito) : 'Sem limite'}</div>
                <div className="text-xs text-muted-foreground">{cliente.condicao_pagamento_texto || ''}</div>
              </td>
              <td>
                {cliente.bloqueado ? (
                  <StatusBadge status="Bloqueado" tooltip={cliente.motivo_bloqueio || undefined} />
                ) : (
                  <StatusBadge status={cliente.ativo ? 'Ativo' : 'Inativo'} tooltip={cliente.motivo_inativacao || undefined} />
                )}
              </td>
              <td>
                <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
                  <NexusButton type="button" variant="ghost" size="icon" className="h-9 w-9"
                    aria-label={`Editar ${cliente.razao_social}`} title="Editar cliente"
                    onClick={() => navigate(`/clientes/${cliente.id}/edit`)}>
                    <Pencil className="h-4 w-4" aria-hidden />
                  </NexusButton>
                  <NexusButton type="button" variant="ghost" size="icon"
                    className="h-9 w-9 text-destructive hover:bg-destructive/10 hover:text-destructive"
                    aria-label={`Excluir ${cliente.razao_social}`} title="Excluir cliente"
                    onClick={() => navigate(`/clientes/${cliente.id}/excluir`)}>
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

export default ClienteList;
