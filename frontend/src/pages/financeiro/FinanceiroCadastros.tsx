import { useCallback, useEffect, useMemo, useState } from 'react';
import { FormField } from '@/components/nexus/FormField';
import { Pencil, Plus, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { FinanceiroHistoricoAuditoria } from '@/components/financeiro/FinanceiroHistoricoAuditoria';
import { FormShell } from '@/components/layout/FormShell';
import { InlineConfirmationSection } from '@/components/pattern/InlineConfirmationSection';
import { ListPageShell } from '@/components/pattern/ListPageShell';
import { apiErrorMessage } from '@/services/api/config';
import {
  financeiroService,
  type CategoriaFinanceira,
  type CentroCusto,
  type ContaFinanceira,
} from '@/services/api/financeiro';
import { GRUPOS_DRE_OPCOES, GRUPO_DRE_LABEL_MAP } from '@/lib/financeiroGruposDre';
import { formatMoneyBRL } from '@/lib/money';
import {
  contaFinanceiraTipoBanco,
  labelBancoContaListagem,
  labelNomeContaFinanceira,
  PLACEHOLDER_BANCO_CONTA_FINANCEIRA,
  placeholderNomeContaFinanceira,
  validarContaFinanceiraForm,
} from '@/lib/financeiroUi';

type Tab = 'contas' | 'categorias' | 'centros';

const TABS: { id: Tab; label: string }[] = [
  { id: 'contas', label: 'Contas / Caixas' },
  { id: 'categorias', label: 'Categorias' },
  { id: 'centros', label: 'Centros de custo' },
];

type CadastroProps = { cadastro?: Tab; acao?: 'nova' | 'editar' | 'excluir' };

const FinanceiroCadastros = ({ cadastro, acao }: CadastroProps) => {
  const navigate = useNavigate();
  const { id } = useParams();
  const [searchParams] = useSearchParams();
  const abaParam = searchParams.get('aba');
  const tabInicial: Tab = cadastro ?? (abaParam === 'categorias' || abaParam === 'centros' ? abaParam : 'contas');
  const [tab, setTab] = useState<Tab>(tabInicial);
  const [loading, setLoading] = useState(true);
  const [erro, setErro] = useState<string | null>(null);
  const [contas, setContas] = useState<ContaFinanceira[]>([]);
  const [categorias, setCategorias] = useState<CategoriaFinanceira[]>([]);
  const [centros, setCentros] = useState<CentroCusto[]>([]);
  const reload = useCallback(async () => {
    setLoading(true);
    setErro(null);
    try {
      const [c, cat, cc] = await Promise.all([
        financeiroService.listContas({ limit: 200 }),
        financeiroService.listCategorias({ limit: 200 }),
        financeiroService.listCentrosCusto({ limit: 200 }),
      ]);
      setContas(c.results ?? []);
      setCategorias(cat.results ?? []);
      setCentros(cc.results ?? []);
    } catch (e) {
      setErro(apiErrorMessage(e, { fallback: 'Não foi possível carregar os cadastros financeiros.' }));
      setContas([]);
      setCategorias([]);
      setCentros([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const registroId = id ? Number(id) : undefined;
  const voltarLista = () => navigate(`/financeiro/cadastros?aba=${tab}`);
  const aposSalvar = () => {
    if (acao) voltarLista();
    else void reload();
  };
  return (
    <ListPageShell
      title="Cadastros financeiros"
      description="Contas, categorias e centros de custo — base para baixas e títulos."
      filters={
        <div className="flex flex-wrap gap-2 mb-4">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => {
                setTab(t.id);
                if (acao) navigate(`/financeiro/cadastros?aba=${t.id}`);
              }}
              className={`erp-btn-sm ${tab === t.id ? 'erp-btn-primary' : 'erp-btn-outline'}`}
            >
              {t.label}
            </button>
          ))}
        </div>
      }
      loading={loading}
      error={erro}
      onRetry={() => void reload()}
    >
      {tab === 'contas' && !loading ? (
        <CadastroContasTable key={`contas-${acao ?? 'lista'}-${registroId ?? ''}`} items={contas} onReload={aposSalvar} acao={acao} registroId={registroId} onVoltar={voltarLista} />
      ) : null}
      {tab === 'categorias' && !loading ? (
        <CadastroCategoriasTable key={`categorias-${acao ?? 'lista'}-${registroId ?? ''}`} items={categorias} onReload={aposSalvar} acao={acao} registroId={registroId} onVoltar={voltarLista} />
      ) : null}
      {tab === 'centros' && !loading ? (
        <CadastroCentrosCustoTable key={`centros-${acao ?? 'lista'}-${registroId ?? ''}`} items={centros} onReload={aposSalvar} acao={acao} registroId={registroId} onVoltar={voltarLista} />
      ) : null}
    </ListPageShell>
  );
};

function CadastroContasTable({
  items,
  onReload,
  acao,
  registroId,
  onVoltar,
}: {
  items: ContaFinanceira[];
  onReload: () => void;
  acao?: 'nova' | 'editar' | 'excluir';
  registroId?: number;
  onVoltar: () => void;
}) {
  const navigate = useNavigate();
  const registroInicial = registroId ? items.find((c) => c.id === registroId) ?? null : null;
  const [formOpen, setFormOpen] = useState(acao === 'nova' || acao === 'editar');
  const [editing, setEditing] = useState<ContaFinanceira | null>(acao === 'editar' ? registroInicial : null);
  const [confirmandoExcluir, setConfirmandoExcluir] = useState<ContaFinanceira | null>(acao === 'excluir' ? registroInicial : null);
  const [form, setForm] = useState({
    nome: registroInicial?.nome ?? '',
    tipo: registroInicial?.tipo ?? 'CAIXA',
    banco: registroInicial?.banco || '',
    agencia: registroInicial?.agencia || '',
    conta: registroInicial?.conta || '',
    saldo_inicial: registroInicial?.saldo_inicial ?? '',
    data_saldo_inicial: registroInicial?.data_saldo_inicial || '',
    ativo: registroInicial?.ativo ?? true,
    observacoes: registroInicial?.observacoes || '',
  });

  const openNew = () => {
    setEditing(null);
    setForm({
      nome: '',
      tipo: 'CAIXA',
      banco: '',
      agencia: '',
      conta: '',
      saldo_inicial: '',
      data_saldo_inicial: '',
      ativo: true,
      observacoes: '',
    });
    navigate('/financeiro/cadastros/contas/nova');
  };
  const openEdit = (c: ContaFinanceira) => {
    setEditing(c);
    setForm({
      nome: c.nome,
      tipo: c.tipo,
      banco: c.banco || '',
      agencia: c.agencia || '',
      conta: c.conta || '',
      saldo_inicial: c.saldo_inicial ?? '',
      data_saldo_inicial: c.data_saldo_inicial || '',
      ativo: c.ativo,
      observacoes: c.observacoes || '',
    });
    navigate(`/financeiro/cadastros/contas/${c.id}/editar`);
  };

  const salvar = async () => {
    const erro = validarContaFinanceiraForm(form);
    if (erro) {
      toast.error(erro);
      return;
    }
    const saldoRaw = form.saldo_inicial.trim().replace(',', '.');
    if (saldoRaw && Number.isNaN(Number(saldoRaw))) {
      toast.error('Informe um saldo inicial numérico válido.');
      return;
    }
    const payload = {
      nome: form.nome.trim(),
      tipo: form.tipo,
      banco: form.banco.trim(),
      agencia: form.agencia.trim(),
      conta: form.conta.trim(),
      saldo_inicial: saldoRaw ? saldoRaw : null,
      data_saldo_inicial: form.data_saldo_inicial.trim() ? form.data_saldo_inicial.trim() : null,
      ativo: form.ativo,
      observacoes: form.observacoes.trim(),
    };
    try {
      if (editing) await financeiroService.updateConta(editing.id, payload);
      else await financeiroService.createConta(payload);
      toast.success('Conta salva.');
      setFormOpen(false);
      onReload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  const excluir = async (id: number) => {
    try {
      await financeiroService.deleteConta(id);
      toast.success('Conta removida.');
      setConfirmandoExcluir(null);
      onReload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  return (
    <div className="erp-card overflow-x-auto">
      <div className="flex flex-col sm:flex-row sm:justify-between items-start sm:items-center gap-2 p-4 border-b border-border">
        <h3 className="font-semibold">Contas / Caixas</h3>
        <button type="button" onClick={openNew} className="erp-btn-primary erp-btn-sm w-full sm:w-auto">
          <Plus className="h-3 w-3" /> Nova conta
        </button>
      </div>
      <table className="erp-table" data-mobile-table-mode="cards">
        <thead>
          <tr>
            <th>Nome</th>
            <th>Tipo</th>
            <th>Banco</th>
            <th className="text-right">Saldo inicial</th>
            <th className="text-right">Saldo calculado</th>
            <th>Ativo</th>
            <th className="w-24">Ações</th>
          </tr>
        </thead>
        <tbody>
          {(items ?? []).map((c) => (
            <tr key={c.id}>
              <td className="font-medium">{c.nome}</td>
              <td>{c.tipo_label || c.tipo}</td>
              <td>{labelBancoContaListagem(c)}</td>
              <td className="text-right tabular-nums">
                {c.saldo_inicial !== null && c.saldo_inicial !== undefined ? (
                  <div>
                    <div>{formatMoneyBRL(c.saldo_inicial)}</div>
                    {c.data_saldo_inicial ? (
                      <div className="text-[11px] text-muted-foreground">
                        ref. {c.data_saldo_inicial}
                      </div>
                    ) : null}
                  </div>
                ) : (
                  <span className="text-xs text-muted-foreground">Não informado</span>
                )}
              </td>
              <td className="text-right tabular-nums font-medium">
                {c.saldo_calculado !== undefined ? formatMoneyBRL(c.saldo_calculado) : '—'}
              </td>
              <td>{c.ativo ? 'Sim' : 'Não'}</td>
              <td>
                <div className="flex flex-col sm:flex-row gap-1 w-full sm:w-auto">
                  <button
                    type="button"
                    aria-label={`Editar conta ${c.nome}`}
                    className="erp-btn-ghost erp-btn-sm w-full sm:w-auto"
                    onClick={() => openEdit(c)}
                  >
                    <Pencil className="h-3 w-3" />
                  </button>
                  <button
                    type="button"
                    aria-label={`Excluir conta ${c.nome}`}
                    className="erp-btn-ghost erp-btn-sm text-destructive w-full sm:w-auto"
                    onClick={() => navigate(`/financeiro/cadastros/contas/${c.id}/excluir`)}
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {confirmandoExcluir ? (
        <InlineConfirmationSection
          confirmation={{ title: 'Excluir conta?', message: <>A conta <strong>{confirmandoExcluir.nome}</strong> será excluída. Registros vinculados podem bloquear a exclusão.</>, confirmLabel: 'Excluir conta', destructive: true, onConfirm: () => void excluir(confirmandoExcluir.id) }}
          onCancel={() => { setConfirmandoExcluir(null); onVoltar(); }}
        />
      ) : null}
      {formOpen ? (<FormShell titulo={editing ? 'Editar conta' : 'Nova conta'} onVoltar={onVoltar}><div className="nexus-card space-y-4 p-[var(--card-padding)]">
        <div className="space-y-3">
          <FormField label="Tipo" htmlFor="conta-tipo"><select id="conta-tipo" className="erp-select mt-1 w-full" value={form.tipo} onChange={(e) => setForm((p) => ({ ...p, tipo: e.target.value }))}>
              <option value="CAIXA">Caixa</option>
              <option value="BANCO">Banco</option>
              <option value="CARTEIRA">Carteira</option>
              <option value="OUTRO">Outro</option>
            </select></FormField>
          {contaFinanceiraTipoBanco(form.tipo) ? (
            <>
              <FormField label="Banco" htmlFor="conta-banco"><input
                  id="conta-banco"
                  className="erp-input mt-1 w-full"
                  value={form.banco}
                  onChange={(e) => setForm((p) => ({ ...p, banco: e.target.value }))}
                  placeholder={PLACEHOLDER_BANCO_CONTA_FINANCEIRA}
                /></FormField>
              <div>
                <label htmlFor="conta-nome" className="erp-label">{labelNomeContaFinanceira(form.tipo)}</label>
                <input
                  id="conta-nome"
                  className="erp-input mt-1 w-full"
                  value={form.nome}
                  onChange={(e) => setForm((p) => ({ ...p, nome: e.target.value }))}
                  placeholder={placeholderNomeContaFinanceira(form.tipo)}
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <FormField label="Agência" htmlFor="conta-agencia"><input
                    id="conta-agencia"
                    className="erp-input mt-1 w-full"
                    value={form.agencia}
                    onChange={(e) => setForm((p) => ({ ...p, agencia: e.target.value }))}
                    placeholder="Opcional"
                  /></FormField>
                <FormField label="Conta" htmlFor="conta-conta"><input
                    id="conta-conta"
                    className="erp-input mt-1 w-full"
                    value={form.conta}
                    onChange={(e) => setForm((p) => ({ ...p, conta: e.target.value }))}
                    placeholder="Opcional"
                  /></FormField>
              </div>
            </>
          ) : (
            <div>
              <label htmlFor="conta-nome" className="erp-label">{labelNomeContaFinanceira(form.tipo)}</label>
              <input
                id="conta-nome"
                className="erp-input mt-1 w-full"
                value={form.nome}
                onChange={(e) => setForm((p) => ({ ...p, nome: e.target.value }))}
                placeholder={placeholderNomeContaFinanceira(form.tipo)}
              />
            </div>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <FormField label="Saldo inicial (opcional)" htmlFor="conta-saldo-inicial"><input
                id="conta-saldo-inicial"
                className="erp-input mt-1 w-full"
                inputMode="decimal"
                value={form.saldo_inicial}
                onChange={(e) => setForm((p) => ({ ...p, saldo_inicial: e.target.value }))}
                placeholder="Ex.: 15000.00"
              /></FormField>
            <FormField label="Data do saldo inicial" htmlFor="conta-data-saldo-inicial"><input
                id="conta-data-saldo-inicial"
                type="date"
                className="erp-input mt-1 w-full"
                value={form.data_saldo_inicial}
                onChange={(e) => setForm((p) => ({ ...p, data_saldo_inicial: e.target.value }))}
              /></FormField>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={form.ativo} onChange={(e) => setForm((p) => ({ ...p, ativo: e.target.checked }))} />
            Ativo
          </label>
          <FormField label="Observações" htmlFor="conta-observacoes"><textarea
              id="conta-observacoes"
              className="erp-input mt-1 w-full min-h-[72px]"
              value={form.observacoes}
              onChange={(e) => setForm((p) => ({ ...p, observacoes: e.target.value }))}
              placeholder="Opcional"
            /></FormField>
          <div className="flex flex-col sm:flex-row justify-end gap-2">
            <button type="button" className="erp-btn-outline w-full sm:w-auto" onClick={onVoltar}>
              Voltar
            </button>
            <button type="button" className="erp-btn-primary w-full sm:w-auto" onClick={() => void salvar()}>
              Salvar
            </button>
          </div>
        </div>
      {editing ? <FinanceiroHistoricoAuditoria modelo="contafinanceira" objetoId={editing.id} /> : null}</div></FormShell>) : null}
    </div>
  );
}

function CadastroCategoriasTable({ items, onReload, acao, registroId, onVoltar }: { items: CategoriaFinanceira[]; onReload: () => void; acao?: 'nova' | 'editar' | 'excluir'; registroId?: number; onVoltar: () => void }) {
  const navigate = useNavigate();
  const registroInicial = registroId ? items.find((c) => c.id === registroId) ?? null : null;
  const [formOpen, setFormOpen] = useState(acao === 'nova' || acao === 'editar');
  const [editing, setEditing] = useState<CategoriaFinanceira | null>(acao === 'editar' ? registroInicial : null);
  const [confirmandoExcluir, setConfirmandoExcluir] = useState<CategoriaFinanceira | null>(acao === 'excluir' ? registroInicial : null);
  const [filtroGrupoDre, setFiltroGrupoDre] = useState('');
  const [filtroTipo, setFiltroTipo] = useState('');
  const [form, setForm] = useState({
    nome: registroInicial?.nome ?? '',
    tipo: registroInicial?.tipo ?? 'AMBOS',
    grupo_dre: registroInicial?.grupo_dre || '',
    ativo: registroInicial?.ativo ?? true,
    observacoes: registroInicial?.observacoes || '',
  });

  const filtradas = useMemo(() => {
    return (items ?? []).filter((c) => {
      if (filtroTipo && c.tipo !== filtroTipo) return false;
      if (filtroGrupoDre === 'SEM_CLASSIFICACAO') {
        return !c.grupo_dre;
      }
      if (filtroGrupoDre && c.grupo_dre !== filtroGrupoDre) return false;
      return true;
    });
  }, [items, filtroGrupoDre, filtroTipo]);

  const semClassificacaoCount = useMemo(
    () => (items ?? []).filter((c) => !c.grupo_dre).length,
    [items],
  );

  const salvar = async () => {
    const payload = {
      nome: form.nome.trim(),
      tipo: form.tipo,
      grupo_dre: form.grupo_dre ? form.grupo_dre : null,
      ativo: form.ativo,
      observacoes: form.observacoes,
    };
    try {
      if (editing) await financeiroService.updateCategoria(editing.id, payload);
      else await financeiroService.createCategoria(payload);
      toast.success('Categoria salva.');
      setFormOpen(false);
      onReload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  const excluir = async (id: number) => {
    try {
      await financeiroService.deleteCategoria(id);
      toast.success('Categoria removida.');
      setConfirmandoExcluir(null);
      onReload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  return (
    <div className="erp-card overflow-x-auto">
      <div className="flex flex-col sm:flex-row sm:justify-between items-start sm:items-center gap-2 p-4 border-b border-border">
        <div>
          <h3 className="font-semibold">Categorias</h3>
          <p className="text-xs text-muted-foreground mt-0.5">
            Classificação opcional por Grupo DRE para análises gerenciais ({semClassificacaoCount} sem classificação).
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            navigate('/financeiro/cadastros/categorias/nova');
          }}
          className="erp-btn-primary erp-btn-sm w-full sm:w-auto"
        >
          <Plus className="h-3 w-3" /> Nova categoria
        </button>
      </div>
      <div className="flex flex-wrap items-end gap-3 p-4 border-b border-border bg-muted/20">
        <div className="min-w-[160px]">
          <label htmlFor="filtro-cat-tipo" className="erp-label">Tipo</label>
          <select
            id="filtro-cat-tipo"
            className="erp-select mt-1 w-full"
            value={filtroTipo}
            onChange={(e) => setFiltroTipo(e.target.value)}
          >
            <option value="">Todos</option>
            <option value="RECEITA">Receita</option>
            <option value="DESPESA">Despesa</option>
            <option value="AMBOS">Ambos</option>
          </select>
        </div>
        <div className="min-w-[260px] flex-1 max-w-sm">
          <label htmlFor="filtro-cat-grupo-dre" className="erp-label">Grupo DRE</label>
          <select
            id="filtro-cat-grupo-dre"
            className="erp-select mt-1 w-full"
            value={filtroGrupoDre}
            onChange={(e) => setFiltroGrupoDre(e.target.value)}
          >
            <option value="">Todos os grupos</option>
            <option value="SEM_CLASSIFICACAO">Sem classificação DRE</option>
            {GRUPOS_DRE_OPCOES.map((g) => (
              <option key={g.codigo} value={g.codigo}>
                {g.label}
              </option>
            ))}
          </select>
        </div>
        {filtroTipo || filtroGrupoDre ? (
          <button
            type="button"
            className="erp-btn-outline erp-btn-sm"
            onClick={() => {
              setFiltroTipo('');
              setFiltroGrupoDre('');
            }}
          >
            Limpar filtros
          </button>
        ) : null}
      </div>
      <table className="erp-table" data-mobile-table-mode="cards">
        <thead>
          <tr>
            <th>Nome</th>
            <th>Tipo</th>
            <th>Grupo DRE</th>
            <th>Ativo</th>
            <th className="w-16">Ações</th>
          </tr>
        </thead>
        <tbody>
          {filtradas.map((c) => {
            const grupoLabel = c.grupo_dre_label || (c.grupo_dre ? GRUPO_DRE_LABEL_MAP[c.grupo_dre] || c.grupo_dre : null);
            return (
              <tr key={c.id}>
                <td className="font-medium">{c.nome}</td>
                <td>{c.tipo_label || c.tipo}</td>
                <td>
                  {grupoLabel ? (
                    <span className="inline-flex items-center rounded-md bg-primary/10 px-2 py-0.5 text-xs font-medium text-primary">
                      {grupoLabel}
                    </span>
                  ) : (
                    <span className="text-xs text-muted-foreground">Sem classificação</span>
                  )}
                </td>
                <td>{c.ativo ? 'Sim' : 'Não'}</td>
                <td>
                  <button
                    type="button"
                    aria-label={`Editar categoria ${c.nome}`}
                    className="erp-btn-ghost erp-btn-sm w-full sm:w-auto"
                    onClick={() => {
                      navigate(`/financeiro/cadastros/categorias/${c.id}/editar`);
                    }}
                  >
                    <Pencil className="h-3 w-3" />
                  </button>
                </td>
              </tr>
            );
          })}
          {filtradas.length === 0 ? (
            <tr>
              <td colSpan={5} className="text-center text-sm text-muted-foreground py-6">
                Nenhuma categoria encontrada para o filtro selecionado.
              </td>
            </tr>
          ) : null}
        </tbody>
      </table>
      {confirmandoExcluir ? (
        <InlineConfirmationSection
          confirmation={{ title: 'Excluir categoria?', message: <>A categoria <strong>{confirmandoExcluir.nome}</strong> será excluída. Registros vinculados podem bloquear a exclusão.</>, confirmLabel: 'Excluir categoria', destructive: true, onConfirm: () => void excluir(confirmandoExcluir.id) }}
          onCancel={() => { setConfirmandoExcluir(null); onVoltar(); }}
        />
      ) : null}
      {formOpen ? (<FormShell titulo={editing ? 'Editar categoria' : 'Nova categoria'} onVoltar={onVoltar}><div className="nexus-card space-y-4 p-[var(--card-padding)]">
        <div className="space-y-3">
          <FormField label="Nome" htmlFor="categoria-nome"><input
              id="categoria-nome"
              className="erp-input mt-1 w-full"
              value={form.nome}
              onChange={(e) => setForm((p) => ({ ...p, nome: e.target.value }))}
            /></FormField>
          <FormField label="Tipo" htmlFor="categoria-tipo"><select
              id="categoria-tipo"
              className="erp-select mt-1 w-full"
              value={form.tipo}
              onChange={(e) => setForm((p) => ({ ...p, tipo: e.target.value }))}
            >
              <option value="RECEITA">Receita</option>
              <option value="DESPESA">Despesa</option>
              <option value="AMBOS">Ambos</option>
            </select></FormField>
          <FormField label="Grupo DRE (opcional)" htmlFor="categoria-grupo-dre"><select
              id="categoria-grupo-dre"
              className="erp-select mt-1 w-full"
              value={form.grupo_dre}
              onChange={(e) => setForm((p) => ({ ...p, grupo_dre: e.target.value }))}
            >
              <option value="">Sem classificação DRE</option>
              {GRUPOS_DRE_OPCOES.map((g) => (
                <option key={g.codigo} value={g.codigo}>
                  {g.label}
                </option>
              ))}
            </select></FormField>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={form.ativo}
              onChange={(e) => setForm((p) => ({ ...p, ativo: e.target.checked }))}
            />
            Ativo
          </label>
          <button type="button" className="erp-btn-primary w-full" onClick={() => void salvar()}>
            Salvar
          </button>
        </div>
      {editing ? <FinanceiroHistoricoAuditoria modelo="categoriafinanceira" objetoId={editing.id} /> : null}</div></FormShell>) : null}
    </div>
  );
}

function CadastroCentrosCustoTable({ items, onReload, acao, registroId, onVoltar }: { items: CentroCusto[]; onReload: () => void; acao?: 'nova' | 'editar' | 'excluir'; registroId?: number; onVoltar: () => void }) {
  const navigate = useNavigate();
  const registroInicial = registroId ? items.find((c) => c.id === registroId) ?? null : null;
  const [formOpen, setFormOpen] = useState(acao === 'nova' || acao === 'editar');
  const [editing, setEditing] = useState<CentroCusto | null>(acao === 'editar' ? registroInicial : null);
  const [confirmandoExcluir, setConfirmandoExcluir] = useState<CentroCusto | null>(acao === 'excluir' ? registroInicial : null);
  const [form, setForm] = useState({ nome: registroInicial?.nome ?? '', ativo: registroInicial?.ativo ?? true, observacoes: registroInicial?.observacoes || '' });

  const salvar = async () => {
    try {
      if (editing) await financeiroService.updateCentroCusto(editing.id, form);
      else await financeiroService.createCentroCusto(form);
      toast.success('Centro de custo salvo.');
      setFormOpen(false);
      onReload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  const excluir = async (id: number) => {
    try {
      await financeiroService.deleteCentroCusto(id);
      toast.success('Centro de custo removido.');
      setConfirmandoExcluir(null);
      onReload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  return (
    <div className="erp-card overflow-x-auto">
      <div className="flex flex-col sm:flex-row sm:justify-between items-start sm:items-center gap-2 p-4 border-b border-border">
        <h3 className="font-semibold">Centros de custo</h3>
        <button
          type="button"
          onClick={() => {
            navigate('/financeiro/cadastros/centros/nova');
          }}
          className="erp-btn-primary erp-btn-sm w-full sm:w-auto"
        >
          <Plus className="h-3 w-3" /> Novo centro
        </button>
      </div>
      <table className="erp-table" data-mobile-table-mode="cards">
        <thead>
          <tr>
            <th>Nome</th>
            <th>Ativo</th>
            <th className="w-16">Ações</th>
          </tr>
        </thead>
        <tbody>
          {(items ?? []).map((c) => (
            <tr key={c.id}>
              <td className="font-medium">{c.nome}</td>
              <td>{c.ativo ? 'Sim' : 'Não'}</td>
              <td>
                <button
                  type="button"
                  className="erp-btn-ghost erp-btn-sm w-full sm:w-auto"
                  onClick={() => {
                    navigate(`/financeiro/cadastros/centros/${c.id}/editar`);
                  }}
                >
                  <Pencil className="h-3 w-3" />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {confirmandoExcluir ? (
        <InlineConfirmationSection
          confirmation={{ title: 'Excluir centro de custo?', message: <>O centro de custo <strong>{confirmandoExcluir.nome}</strong> será excluído. Registros vinculados podem bloquear a exclusão.</>, confirmLabel: 'Excluir centro de custo', destructive: true, onConfirm: () => void excluir(confirmandoExcluir.id) }}
          onCancel={() => { setConfirmandoExcluir(null); onVoltar(); }}
        />
      ) : null}
      {formOpen ? (<FormShell titulo={editing ? 'Editar centro' : 'Novo centro'} onVoltar={onVoltar}><div className="nexus-card space-y-4 p-[var(--card-padding)]">
        <div className="space-y-3">
          <FormField label="Nome"><input className="erp-input mt-1 w-full" value={form.nome} onChange={(e) => setForm((p) => ({ ...p, nome: e.target.value }))} /></FormField>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={form.ativo} onChange={(e) => setForm((p) => ({ ...p, ativo: e.target.checked }))} />
            Ativo
          </label>
          <button type="button" className="erp-btn-primary w-full" onClick={() => void salvar()}>
            Salvar
          </button>
        </div>
      {editing ? <FinanceiroHistoricoAuditoria modelo="centrocusto" objetoId={editing.id} /> : null}</div></FormShell>) : null}
    </div>
  );
}

export default FinanceiroCadastros;
