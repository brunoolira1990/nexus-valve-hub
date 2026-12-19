import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ChevronRight, Pencil, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { FormShell } from '@/components/layout/FormShell';
import { FormField, FormSection } from '@/components/nexus/FormField';
import { SelectInput, TextInput } from '@/components/nexus/inputs';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { ReportShell } from '@/components/pattern/ReportShell';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { ConfirmacaoRegistroPage } from '@/pages/confirmacao/ConfirmacaoRegistroPage';
import { contabilService } from '@/services/api/outros';
import { apiErrorMessage } from '@/services/api/config';
import type { Balancete, ContaContabil } from '@/types';

/**
 * Contábil no padrão de telas dedicadas (Lote 1):
 * plano de contas em lista, balancete em relatório, conta em formulário
 * dedicado e exclusão em página de confirmação. Sem janela sobreposta.
 */

const MESES = [
  'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
  'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro',
];

function useContas() {
  const [contas, setContas] = useState<ContaContabil[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setContas(await contabilService.getContas());
    } catch (err) {
      setError(apiErrorMessage(err, { fallback: 'Não foi possível carregar o plano de contas.' }));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return { contas, loading, error, load };
}

const Contabil = () => {
  const navigate = useNavigate();
  const { contas, loading, error, load } = useContas();
  const [search, setSearch] = useState('');

  const termo = search.trim().toLowerCase();
  const visiveis = useMemo(
    () =>
      termo
        ? contas.filter(
            (conta) =>
              conta.codigo.toLowerCase().includes(termo) ||
              conta.nome.toLowerCase().includes(termo),
          )
        : contas,
    [contas, termo],
  );
  const idsVisiveis = useMemo(() => new Set(visiveis.map((conta) => conta.id)), [visiveis]);
  const roots = visiveis.filter((conta) => !conta.pai_id || !idsVisiveis.has(conta.pai_id));
  const getChildren = (id: number) => visiveis.filter((conta) => conta.pai_id === id);

  const renderConta = (conta: ContaContabil, level: number) => (
    <div key={conta.id}>
      <div
        className="flex flex-wrap items-center gap-2 rounded px-3 py-1.5 hover:bg-muted/50"
        style={{ paddingLeft: `${level * 20 + 12}px` }}
      >
        {getChildren(conta.id).length > 0 ? (
          <ChevronRight className="h-3 w-3 text-muted-foreground" aria-hidden />
        ) : null}
        <span className="w-16 shrink-0 font-mono text-sm text-muted-foreground">{conta.codigo}</span>
        <span className="flex-1 text-sm font-medium">{conta.nome}</span>
        <span className="w-full text-xs text-muted-foreground sm:ml-auto sm:w-auto">{conta.tipo}</span>
        <button
          type="button"
          aria-label={`Editar conta ${conta.codigo} ${conta.nome}`}
          title="Editar conta"
          onClick={() => navigate(`/contabil/contas/${conta.id}/editar`)}
          className="erp-btn-ghost erp-btn-sm"
        >
          <Pencil className="h-3 w-3" aria-hidden />
        </button>
        <button
          type="button"
          aria-label={`Excluir conta ${conta.codigo} ${conta.nome}`}
          title="Excluir conta"
          onClick={() => navigate(`/contabil/contas/${conta.id}/excluir`)}
          className="erp-btn-ghost erp-btn-sm text-destructive"
        >
          <Trash2 className="h-3 w-3" aria-hidden />
        </button>
      </div>
      {getChildren(conta.id).map((filha) => renderConta(filha, level + 1))}
    </div>
  );

  return (
    <ListPageShell
      title="Plano de Contas"
      description="Contas contábeis sintéticas e analíticas da empresa."
      onAdd={() => navigate('/contabil/contas/nova')}
      addLabel="Nova conta"
      searchValue={search}
      onSearch={setSearch}
      searchPlaceholder="Buscar por código ou nome…"
      loading={loading}
      error={error}
      onRetry={() => void load()}
      empty={!loading && !error && visiveis.length === 0}
      emptyTitle={termo ? 'Nenhuma conta encontrada' : 'Nenhuma conta cadastrada'}
      emptyMessage={
        termo
          ? 'Nenhuma conta confere com a busca. Limpe a busca para ver todo o plano.'
          : 'Cadastre a primeira conta do plano de contas.'
      }
      emptyActionLabel={termo ? 'Limpar busca' : 'Nova conta'}
      onEmptyAction={termo ? () => setSearch('') : () => navigate('/contabil/contas/nova')}
    >
      <div className="p-2">{roots.map((conta) => renderConta(conta, 0))}</div>
    </ListPageShell>
  );
};

export function ContabilBalancetePage() {
  const agora = new Date();
  const [mes, setMes] = useState(agora.getMonth() + 1);
  const [ano, setAno] = useState(agora.getFullYear());
  const [balancete, setBalancete] = useState<Balancete[]>([]);
  const [consultado, setConsultado] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const consultar = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setBalancete(await contabilService.getBalancete(mes, ano));
      setConsultado(true);
    } catch (err) {
      setError(apiErrorMessage(err, { fallback: 'Não foi possível consultar o balancete.' }));
    } finally {
      setLoading(false);
    }
  }, [mes, ano]);

  const anos = Array.from({ length: 6 }, (_, index) => agora.getFullYear() - index);

  return (
    <ReportShell
      title="Balancete"
      description="Saldos de débito, crédito e saldo por conta no período."
      periodLabel={`${MESES[mes - 1]} de ${ano}`}
      filters={
        <div className="nexus-card mb-4 flex flex-col gap-4 p-[var(--card-padding)] sm:flex-row sm:items-end">
          <FormField label="Mês">
            <SelectInput value={mes} onChange={(event) => setMes(Number(event.target.value))}>
              {MESES.map((nome, index) => (
                <option key={nome} value={index + 1}>
                  {nome}
                </option>
              ))}
            </SelectInput>
          </FormField>
          <FormField label="Ano">
            <SelectInput value={ano} onChange={(event) => setAno(Number(event.target.value))}>
              {anos.map((valor) => (
                <option key={valor} value={valor}>
                  {valor}
                </option>
              ))}
            </SelectInput>
          </FormField>
          <button
            type="button"
            onClick={() => void consultar()}
            disabled={loading}
            className="erp-btn-primary w-full justify-center sm:w-auto"
          >
            {loading ? 'Consultando…' : 'Consultar balancete'}
          </button>
        </div>
      }
      loading={loading}
      error={error}
      onRetry={() => void consultar()}
      empty={consultado && !loading && !error && balancete.length === 0}
      emptyMessage="Nenhum lançamento no período selecionado."
    >
      {consultado && balancete.length > 0 ? (
        <div className="nexus-card overflow-x-auto">
          <table className="erp-table" data-mobile-table-mode="cards">
            <thead>
              <tr>
                <th>Código</th>
                <th>Conta</th>
                <th>Débito</th>
                <th>Crédito</th>
                <th>Saldo</th>
              </tr>
            </thead>
            <tbody>
              {balancete.map((linha) => (
                <tr key={linha.conta_id}>
                  <td className="font-mono">{linha.conta_codigo}</td>
                  <td className="font-medium">{linha.conta_nome}</td>
                  <td className="tabular-nums">
                    R$ {linha.debito.toLocaleString('pt-BR', { minimumFractionDigits: 2 })}
                  </td>
                  <td className="tabular-nums">
                    R$ {linha.credito.toLocaleString('pt-BR', { minimumFractionDigits: 2 })}
                  </td>
                  <td
                    className={`tabular-nums ${linha.saldo < 0 ? 'font-bold text-destructive' : 'font-bold'}`}
                  >
                    R$ {linha.saldo.toLocaleString('pt-BR', { minimumFractionDigits: 2 })}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : !consultado ? (
        <div className="nexus-card p-[var(--card-padding)] text-sm text-muted-foreground">
          Selecione o mês e o ano e clique em Consultar balancete.
        </div>
      ) : null}
    </ReportShell>
  );
}

export function ContabilContaFormPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const contaId = id ? Number(id) : null;
  const isEdit = contaId != null && Number.isFinite(contaId);
  const { contas, loading, error } = useContas();
  const [form, setForm] = useState({ codigo: '', nome: '', tipo: 'Analítica', pai_id: null as number | null });
  const [preenchido, setPreenchido] = useState(!isEdit);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<{ codigo?: string; nome?: string }>({});

  useEffect(() => {
    if (!isEdit || preenchido || loading) return;
    const conta = contas.find((item) => item.id === contaId);
    if (conta) {
      setForm({ codigo: conta.codigo, nome: conta.nome, tipo: conta.tipo, pai_id: conta.pai_id });
    }
    setPreenchido(true);
  }, [isEdit, preenchido, loading, contas, contaId]);

  const contaNaoEncontrada = isEdit && preenchido && !contas.some((item) => item.id === contaId);

  const submit = async () => {
    const nextErrors: { codigo?: string; nome?: string } = {};
    if (!form.codigo.trim()) nextErrors.codigo = 'Informe o código da conta.';
    if (!form.nome.trim()) nextErrors.nome = 'Informe o nome da conta.';
    setFieldErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    setSaving(true);
    setSaveError(null);
    try {
      if (isEdit && contaId) {
        await contabilService.updateConta(contaId, form);
        toast.success('Conta contábil atualizada.');
      } else {
        await contabilService.createConta(form as Omit<ContaContabil, 'id'>);
        toast.success('Conta contábil criada.');
      }
      navigate('/contabil');
    } catch (err) {
      setSaveError(apiErrorMessage(err, { fallback: 'Não foi possível salvar a conta contábil.' }));
    } finally {
      setSaving(false);
    }
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    void submit();
  };

  if (isEdit && (loading || !preenchido)) {
    return <LoadingState variant="page" message="Carregando conta contábil…" />;
  }
  if (error || contaNaoEncontrada) {
    return (
      <ErrorState
        title="Conta não carregada"
        message={error ?? 'Conta contábil não encontrada.'}
        onRetry={() => navigate('/contabil')}
      />
    );
  }

  return (
    <div className="mx-auto w-full max-w-[760px]">
      <FormShell
        titulo={isEdit ? 'Editar conta contábil' : 'Nova conta contábil'}
        subtitulo="Código, nome, tipo e conta pai do plano de contas."
        onVoltar={() => navigate('/contabil')}
        acoesPrincipais={[
          {
            label: saving ? 'Salvando…' : isEdit ? 'Salvar conta' : 'Criar conta',
            variant: 'primary',
            loading: saving,
            onClick: () => void submit(),
          },
        ]}
      >
        <form onSubmit={handleSubmit} className="nexus-card space-y-5 p-[var(--card-padding)]" noValidate>
          {saveError ? (
            <p
              role="alert"
              className="rounded-md border border-destructive/30 bg-destructive-soft px-3 py-2 text-sm text-destructive-soft-foreground"
            >
              {saveError}
            </p>
          ) : null}
          <FormSection columns={1}>
            <FormField label="Código" required error={fieldErrors.codigo}>
              <TextInput
                value={form.codigo}
                onChange={(event) => setForm((current) => ({ ...current, codigo: event.target.value }))}
              />
            </FormField>
            <FormField label="Nome" required error={fieldErrors.nome}>
              <TextInput
                value={form.nome}
                onChange={(event) => setForm((current) => ({ ...current, nome: event.target.value }))}
              />
            </FormField>
            <FormField label="Tipo">
              <SelectInput
                value={form.tipo}
                onChange={(event) => setForm((current) => ({ ...current, tipo: event.target.value }))}
              >
                <option>Sintética</option>
                <option>Analítica</option>
              </SelectInput>
            </FormField>
            <FormField label="Conta pai">
              <SelectInput
                value={form.pai_id ?? ''}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    pai_id: event.target.value ? Number(event.target.value) : null,
                  }))
                }
              >
                <option value="">Nenhuma (raiz)</option>
                {contas
                  .filter((conta) => conta.id !== contaId)
                  .map((conta) => (
                    <option key={conta.id} value={conta.id}>
                      {conta.codigo} - {conta.nome}
                    </option>
                  ))}
              </SelectInput>
            </FormField>
          </FormSection>
        </form>
      </FormShell>
    </div>
  );
}

export function ContabilContaExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir conta contábil"
      confirmLabel="Excluir conta contábil"
      backPath="/contabil"
      successMessage="Conta contábil excluída."
      loadErrorFallback="Não foi possível carregar a conta contábil."
      confirmErrorFallback="Não foi possível excluir a conta contábil."
      consequences={[
        'A conta sai do plano de contas.',
        'Se houver contas filhas ou lançamentos que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const contas = await contabilService.getContas();
        const conta = contas.find((item) => item.id === id);
        if (!conta) throw new Error('Conta contábil não encontrada.');
        return {
          titulo: `${conta.codigo} — ${conta.nome}`,
          descricao: `Tipo: ${conta.tipo}.`,
        };
      }}
      onConfirm={(id) => contabilService.deleteConta(id)}
    />
  );
}

export default Contabil;
