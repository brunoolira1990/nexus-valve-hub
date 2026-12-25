import { useCallback, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AxiosError } from 'axios';
import { FileText, Pencil } from 'lucide-react';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { certificadosQualidadeService } from '@/services/api/qualidade';
import { apiErrorMessage } from '@/services/api/config';
import { rastreabilidadeCqBadge } from '@/lib/certificadoStatusUi';
import type { CertificadoQualidade } from '@/types';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { DataTable } from '@/components/nexus/DataTable';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import type { ListQueryParams } from '@/lib/apiList';
import { formatDateBr } from '@/lib/dateBr';
import { CelulaPrincipal, KpiLista, numeroResumoLista, useResumoLista } from '@/components/list/resumoLista';

/**
 * Lista de Certificados de Qualidade (Lote 3: ListPageShell, sem modal).
 * Permissões são aplicadas pelo backend; «Novo» some apenas se o GET da
 * lista retornar 403. Criar/editar são páginas dedicadas do workspace.
 */
const Certificados = () => {
  const navigate = useNavigate();
  const resumo = useResumoLista('certificados-qualidade/');
  const [listForbidden, setListForbidden] = useState(false);
  const fetchCertificadosPage = useCallback(async (params: ListQueryParams) => {
    try {
      const result = await certificadosQualidadeService.listPaginated(params);
      setListForbidden(false);
      return result;
    } catch (e) {
      if ((e as AxiosError).response?.status === 403) setListForbidden(true);
      throw e;
    }
  }, []);
  const {
    items, count, page, pageSize, totalPages, search, setSearch,
    setPage, setPageSize, loading: listLoading, error: listError, reload: reloadList,
  } = usePaginatedList<CertificadoQualidade>({ fetchPage: fetchCertificadosPage });
  const [pdfBusyId, setPdfBusyId] = useState<number | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);

  const openNew = () => navigate('/certificados-qualidade/novo');
  const openEdit = (c: CertificadoQualidade) => navigate(`/certificados-qualidade/${c.id}`);

  const visualizarOuBaixarPdf = async (
    c: CertificadoQualidade,
    preview: boolean,
    forcarDownload: boolean,
  ) => {
    setPdfBusyId(c.id);
    setSaveError(null);
    const meta = {
      numero: c.numero_formatado || c.numero,
      cliente: c.cliente_nome_snapshot,
      nf: c.nota_fiscal_numero,
    };
    try {
      if (forcarDownload) await certificadosQualidadeService.baixarPdf(c.id, preview, meta);
      else await certificadosQualidadeService.visualizarPdf(c.id, preview, meta);
    } catch (e) {
      setSaveError(apiErrorMessage(e, { fallback: 'Não foi possível gerar o PDF. Verifique se o certificado foi salvo como rascunho.' }));
    } finally {
      setPdfBusyId(null);
    }
  };

  return (
    <div>
      {saveError ? (
        <p role="alert" className="mb-3 rounded-md border border-destructive/30 bg-destructive-soft px-3 py-2 text-sm text-destructive-soft-foreground">
          {saveError}
        </p>
      ) : null}
      <ListPageShell
        title="Certificados de Qualidade"
        description="Emissão e acompanhamento de certificados de qualidade vinculados a produtos, lotes e clientes."
        onAdd={listForbidden ? undefined : openNew}
        addLabel="Novo certificado"
        searchValue={search}
        onSearch={setSearch}
        searchPlaceholder="Buscar por número, cliente ou NF…"
        loading={listLoading}
        error={listError ? 'Não foi possível carregar os certificados.' : null}
        onRetry={() => void reloadList()}
        empty={!listLoading && items.length === 0}
        emptyTitle="Nenhum certificado de qualidade encontrado."
        emptyActionLabel={listForbidden ? undefined : 'Novo certificado'}
        onEmptyAction={listForbidden ? undefined : openNew}
        pagination={{ page, pageSize, count, totalPages, onPageChange: setPage, onPageSizeChange: setPageSize }}
        summary={(
          <>
            <KpiLista rotulo="Emitidos no mês" valor={numeroResumoLista(resumo, 'emitidos_mes')} detalhe={`${numeroResumoLista(resumo, 'total')} certificados no total`} />
            <KpiLista rotulo="Rascunhos" valor={numeroResumoLista(resumo, 'rascunhos')} detalhe="aguardando emissão" alerta={Number(resumo?.rascunhos || 0) > 0} />
            <KpiLista rotulo="Certificados" valor={numeroResumoLista(resumo, 'total')} detalhe="na empresa selecionada" />
          </>
        )}
      >
        <DataTable className="text-sm" mobileMode="cards">
          <thead>
            <tr>
              <th className="whitespace-nowrap">Certificado</th>
              <th>Cliente</th>
              <th className="whitespace-nowrap">Status</th>
              <th className="w-44 text-right whitespace-nowrap">Ações</th>
            </tr>
          </thead>
          <tbody>
            {items.map((c) => {
              const pdfEhPrevia = c.status === 'rascunho';
              const busy = pdfBusyId !== null;
              const loadingRow = pdfBusyId === c.id;
              return (
                <tr key={c.id}>
                  <td><CelulaPrincipal principal={c.numero_formatado || '—'} secundario={c.data_emissao ? formatDateBr(c.data_emissao) : null} /></td>
                  <td><CelulaPrincipal principal={c.cliente_nome_snapshot || '—'} secundario={c.nota_fiscal_numero ? `NF ${c.nota_fiscal_numero}` : null} /></td>
                  <td>
                    <div className="flex flex-wrap gap-1 items-center">
                      <StatusBadge status={c.status || 'pendente'} />
                      {c.status !== 'cancelado' && c.rastreabilidade_resumo_label ? (
                        <span
                          className={`${rastreabilidadeCqBadge(
                            c.resumo_rastreabilidade?.pode_emitir
                              ? 'COMPLETA'
                              : (c.resumo_rastreabilidade?.pendentes ?? 0) > 0
                                ? 'PENDENTE'
                                : 'PARCIAL',
                          ).className} text-[10px]`}
                        >
                          {c.rastreabilidade_resumo_label}
                        </span>
                      ) : null}
                    </div>
                  </td>
                  <td>
                    <div className="flex flex-nowrap justify-end gap-1">
                      <button
                        type="button"
                        className="erp-btn-ghost erp-btn-sm"
                        onClick={() => openEdit(c)}
                        disabled={c.status === 'cancelado'}
                        aria-label={`Editar certificado ${c.numero_formatado || c.id}`}
                        title={c.status === 'cancelado' ? 'Certificado cancelado: use apenas visualizar ou baixar o PDF para consulta.' : 'Editar certificado'}
                      >
                        <Pencil className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        className="erp-btn-outline erp-btn-sm"
                        onClick={() => void visualizarOuBaixarPdf(c, pdfEhPrevia, false)}
                        disabled={busy}
                        title={
                          c.status === 'cancelado'
                            ? 'Abrir PDF do certificado cancelado (marca CANCELADO no documento).'
                            : pdfEhPrevia
                              ? 'Pré-visualizar PDF do rascunho.'
                              : 'Abrir PDF emitido.'
                        }
                      >
                        <FileText className="h-4 w-4 mr-1" />
                        {loadingRow ? 'Gerando…' : c.status === 'cancelado' ? 'Ver PDF' : pdfEhPrevia ? 'Prévia' : 'Ver PDF'}
                      </button>
                      <button
                        type="button"
                        className="erp-btn-outline erp-btn-sm"
                        onClick={() => void visualizarOuBaixarPdf(c, pdfEhPrevia, true)}
                        disabled={busy}
                        title={c.status === 'cancelado' ? 'Baixar PDF do certificado cancelado (marca CANCELADO).' : 'Baixar PDF.'}
                      >
                        {loadingRow ? '…' : 'Baixar'}
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </DataTable>
      </ListPageShell>
    </div>
  );
};

export default Certificados;
