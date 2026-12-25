import { useNavigate } from 'react-router-dom';
import { Building2, Pencil, Trash2 } from 'lucide-react';
import { empresasService } from '@/services/api/empresas';
import type { Empresa } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { DataTable } from '@/components/nexus/DataTable';
import { NexusButton } from '@/components/nexus';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import {
  CadastroKpi,
  numeroResumo,
  useCadastroResumo,
} from '@/components/cadastros/CadastroResumo';
import { formatCnpj } from '@/lib/masks';

/** Empresas — redesenho Cadastros Onda 2: matriz/filiais agrupadas, certificado e regime. */
const Empresas = () => {
  const navigate = useNavigate();
  const resumo = useCadastroResumo('empresas/');
  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, loading, error, reload,
  } = usePaginatedList<Empresa>({ fetchPage: empresasService.listPaginated });

  const ordenadas = [...items].sort((a, b) => {
    const raizA = a.raiz_cnpj || a.cnpj || '';
    const raizB = b.raiz_cnpj || b.cnpj || '';
    if (raizA !== raizB) return raizA.localeCompare(raizB);
    return (a.sufixo_cnpj || '').localeCompare(b.sufixo_cnpj || '');
  });

  return (
    <ListPageShell
      title="Empresas"
      description="Matrizes e filiais do grupo: CNPJ com mesma raiz, IE e certificado por empresa."
      onAdd={() => navigate('/empresas/nova')}
      addLabel="Nova empresa"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar empresa…"
      loading={loading}
      error={error}
      empty={items.length === 0}
      emptyTitle="Nenhuma empresa encontrada."
      emptyMessage="Ajuste a busca ou cadastre a primeira empresa."
      emptyActionLabel="Nova empresa"
      onEmptyAction={() => navigate('/empresas/nova')}
      onRetry={() => void reload()}
      pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
      summary={
        <>
          <CadastroKpi rotulo="Empresas ativas" valor={numeroResumo(resumo, 'ativos')} detalhe={`${numeroResumo(resumo, 'matrizes')} matriz(es) · ${numeroResumo(resumo, 'filiais')} filial(is)`} />
          <CadastroKpi rotulo="Certificado vencendo" valor={numeroResumo(resumo, 'certificados_vencendo_30d')} detalhe="nos próximos 30 dias" />
          <CadastroKpi rotulo="Certificado vencido / sem validade" valor={`${numeroResumo(resumo, 'certificados_vencidos')} / ${numeroResumo(resumo, 'sem_certificado')}`} detalhe="exige atenção para emitir NF-e" />
        </>
      }
    >
      <DataTable mobileMode="cards">
        <thead>
          <tr>
            <th>Empresa</th>
            <th>CNPJ</th>
            <th>Cidade/UF</th>
            <th>Regime</th>
            <th>Certificado</th>
            <th>Status</th>
            <th className="w-24">Ações</th>
          </tr>
        </thead>
        <tbody>
          {ordenadas.map((empresa) => (
            <tr
              key={empresa.id}
              className={`cursor-pointer ${empresa.ativo === false ? 'opacity-60' : ''}`}
              title="Abrir empresa"
              onClick={() => navigate(`/empresas/${empresa.id}/editar`)}
            >
              <td>
                <div className="flex min-w-[250px] max-w-[380px] items-center gap-2">
                  <Building2 className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden />
                  <span
                    className={`min-w-0 truncate whitespace-nowrap ${empresa.eh_filial ? 'pl-4 font-medium' : 'text-[14.5px] font-semibold text-nexus-petrol'}`}
                    title={empresa.razao_social}
                  >
                    {empresa.razao_social}
                  </span>
                  <span className="shrink-0 rounded-full bg-primary/10 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-primary">
                    {empresa.eh_filial ? 'Filial' : 'Matriz'}
                  </span>
                  {empresa.filiais_count ? (
                    <span className="shrink-0 whitespace-nowrap text-xs text-muted-foreground">
                      {empresa.filiais_count} filial(is)
                    </span>
                  ) : null}
                </div>
                {empresa.nome_fantasia ? (
                  <div className="max-w-[380px] truncate pl-6 text-xs text-muted-foreground" title={empresa.nome_fantasia}>{empresa.nome_fantasia}</div>
                ) : null}
              </td>
              <td className="whitespace-nowrap tabular-nums">{formatCnpj(empresa.cnpj ?? '') || '—'}</td>
              <td className="whitespace-nowrap">{[empresa.cidade, empresa.uf].filter(Boolean).join('/') || '—'}</td>
              <td className="max-w-[180px] truncate whitespace-nowrap" title={empresa.regime_tributario || undefined}>{empresa.regime_tributario || '—'}</td>
              <td className="whitespace-nowrap tabular-nums">
                {empresa.certificado_validade
                  ? new Date(`${empresa.certificado_validade}T12:00:00`).toLocaleDateString('pt-BR')
                  : '—'}
              </td>
              <td>
                <StatusBadge
                  status={empresa.ativo === false ? 'Inativo' : 'Ativo'}
                  tooltip={empresa.motivo_inativacao || undefined}
                />
              </td>
              <td>
                <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
                  <NexusButton type="button" variant="ghost" size="icon" className="h-9 w-9"
                    aria-label={`Editar ${empresa.razao_social}`} title="Editar empresa"
                    onClick={() => navigate(`/empresas/${empresa.id}/editar`)}>
                    <Pencil className="h-4 w-4" aria-hidden />
                  </NexusButton>
                  <NexusButton type="button" variant="ghost" size="icon"
                    className="h-9 w-9 text-destructive hover:bg-destructive/10 hover:text-destructive"
                    aria-label={`Excluir ${empresa.razao_social}`} title="Excluir empresa"
                    onClick={() => navigate(`/empresas/${empresa.id}/excluir`)}>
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

export default Empresas;
