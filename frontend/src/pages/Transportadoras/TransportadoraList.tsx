import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Pencil, Trash2 } from 'lucide-react';
import { transportadorasService } from '@/services/api/transportadoras';
import type { Transportadora } from '@/types';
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

/** Transportadoras — redesenho Cadastros Onda 2: KPIs, placa e valor/km. */
const TransportadoraList = () => {
  const navigate = useNavigate();
  const resumo = useCadastroResumo('transportadoras/');
  const [statusFiltro, setStatusFiltro] = useState('');
  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, setFilter, loading, error, reload,
  } = usePaginatedList<Transportadora>({ fetchPage: transportadorasService.listPaginated });

  const trocarStatus = (valor: string) => {
    setStatusFiltro(valor);
    setFilter('ativo', valor);
  };

  return (
    <ListPageShell
      title="Transportadoras"
      description="Transportadoras de NF-e, expedição e logística, compartilhadas entre empresas."
      onAdd={() => navigate('/transportadoras/novo')}
      addLabel="Nova transportadora"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar por razão social, CNPJ, cidade ou placa…"
      loading={loading}
      error={error}
      empty={items.length === 0}
      emptyTitle="Nenhuma transportadora encontrada."
      emptyMessage="Ajuste a busca/filtro ou cadastre a primeira transportadora."
      emptyActionLabel="Nova transportadora"
      onEmptyAction={() => navigate('/transportadoras/novo')}
      onRetry={() => void reload()}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
      summary={
        <>
          <CadastroKpi rotulo="Transportadoras" valor={numeroResumo(resumo, 'total')} detalhe={`${numeroResumo(resumo, 'ativos')} ativas`} />
          <CadastroKpi rotulo="Com valor/km" valor={numeroResumo(resumo, 'com_valor_km')} />
          <CadastroKpi rotulo="Inativas" valor={numeroResumo(resumo, 'inativos')} />
        </>
      }
      filters={<CadastroStatusFiltro valor={statusFiltro} onChange={trocarStatus} />}
    >
      <DataTable mobileMode="cards">
        <thead>
          <tr>
            <th>Transportadora</th>
            <th>CNPJ</th>
            <th>Cidade/UF</th>
            <th>Placa padrão</th>
            <th>Contato</th>
            <th>Valor/km</th>
            <th>Status</th>
            <th className="w-24">Ações</th>
          </tr>
        </thead>
        <tbody>
          {items.map((t) => (
            <tr
              key={t.id}
              className={`cursor-pointer ${!t.ativo ? 'opacity-60' : ''}`}
              title="Abrir transportadora"
              onClick={() => navigate(`/transportadoras/${t.id}/edit`)}
            >
              <td>
                <div className="flex items-center gap-3">
                  <CadastroAvatar nome={t.razao_social} />
                  <div>
                    <div className="text-[14.5px] font-semibold text-nexus-petrol">{t.razao_social}</div>
                    {t.nome_fantasia ? <div className="text-xs text-muted-foreground">{t.nome_fantasia}</div> : null}
                  </div>
                </div>
              </td>
              <td className="tabular-nums">{formatCnpj(t.cnpj) || '—'}</td>
              <td>{[t.cidade, t.uf].filter(Boolean).join('/') || '—'}</td>
              <td className="tabular-nums">{[t.placa_padrao, t.uf_placa].filter(Boolean).join('/') || '—'}</td>
              <td>
                <div>{t.contato || '—'}</div>
                <div className="text-xs tabular-nums text-muted-foreground">
                  {formatTelefone(t.telefone || t.celular) || t.email || ''}
                </div>
              </td>
              <td className="tabular-nums">{Number(t.valor_km) > 0 ? formatMoneyBRL(t.valor_km) : '—'}</td>
              <td>
                <StatusBadge status={t.ativo ? 'Ativo' : 'Inativo'} tooltip={t.motivo_inativacao || undefined} />
              </td>
              <td>
                <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
                  <NexusButton type="button" variant="ghost" size="icon" className="h-9 w-9"
                    aria-label={`Editar ${t.razao_social}`} title="Editar transportadora"
                    onClick={() => navigate(`/transportadoras/${t.id}/edit`)}>
                    <Pencil className="h-4 w-4" aria-hidden />
                  </NexusButton>
                  <NexusButton type="button" variant="ghost" size="icon"
                    className="h-9 w-9 text-destructive hover:bg-destructive/10 hover:text-destructive"
                    aria-label={`Excluir ${t.razao_social}`} title="Excluir transportadora"
                    onClick={() => navigate(`/transportadoras/${t.id}/excluir`)}>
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

export default TransportadoraList;
