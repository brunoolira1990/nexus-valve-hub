import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import { Loader2, Save, Trash2, X } from 'lucide-react';
import { NexusButton } from '@/components/nexus';
import { HistoricoNotasSection } from '@/components/cadastros/HistoricoNotasSection';
import { FormShell } from '@/components/layout/FormShell';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { useProdutoForm } from './hooks/useProdutoForm';
import { ProdutoFormTab } from './tabs/ProdutoFormTab';
import { ProdutoPainelOperacionalTab } from '@/components/produtos/ProdutoPainelOperacionalTab';
import { ProdutoRastreabilidadeTab } from '@/components/produtos/ProdutoRastreabilidadeTab';
import { familiasProdutoService, produtosService } from '@/services/api/produtos';
import { materiaisService } from '@/services/api/materiais';
import { useAppContexto } from '@/hooks/useAppContexto';
import type { FamiliaProduto, Produto } from '@/types';
import type { Material } from '@/types/material';
import type { ProdutoFichaTab } from './types';
import { campoId, type CampoFormProdutoInvalido } from './lib/erroCampo';

const ProdutoFormPage = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const isEdit = Boolean(id);
  const produtoId = id ? Number(id) : undefined;

  // Famílias carregadas no container e passadas ao hook (necessário para
  // familiaSelecionada / famReq funcionarem — antes vinha [] e ficava sempre null).
  const [familias, setFamilias] = useState<FamiliaProduto[]>([]);
  const [carregandoFamilias, setCarregandoFamilias] = useState(false);
  const [materiais, setMateriais] = useState<Material[]>([]);
  const [carregandoMateriais, setCarregandoMateriais] = useState(true);
  const [produtosOpcoes, setProdutosOpcoes] = useState<
    Array<{ id: number; codigo_completo: string; descricao: string }>
  >([]);
  const produtosOpcoesCarregadoRef = useRef(false);
  const aguardandoNovaFamiliaRef = useRef(false);
  const familiasRequestSeqRef = useRef(0);
  const montadoRef = useRef(true);

  useEffect(() => {
    montadoRef.current = true;
    return () => {
      montadoRef.current = false;
    };
  }, []);

  useEffect(() => {
    let ativo = true;
    void materiaisService
      .getAll({ ativo: 'true' })
      .then((list) => {
        if (ativo) setMateriais(list);
      })
      .catch(() => {
        if (ativo) setMateriais([]);
      })
      .finally(() => {
        if (ativo) setCarregandoMateriais(false);
      });
    return () => {
      ativo = false;
    };
  }, []);

  const carregarFamilias = useCallback(async () => {
    const seq = ++familiasRequestSeqRef.current;
    setCarregandoFamilias(true);
    try {
      const list = await familiasProdutoService.getAll({ apenas_ativas: '1' });
      if (montadoRef.current && seq === familiasRequestSeqRef.current) setFamilias(list);
    } catch {
      if (montadoRef.current && seq === familiasRequestSeqRef.current) setFamilias([]);
    } finally {
      if (montadoRef.current && seq === familiasRequestSeqRef.current) setCarregandoFamilias(false);
    }
  }, []);

  useEffect(() => {
    void carregarFamilias();
  }, [carregarFamilias]);

  useEffect(() => {
    const onFocus = () => {
      if (!aguardandoNovaFamiliaRef.current) return;
      aguardandoNovaFamiliaRef.current = false;
      void carregarFamilias();
    };
    window.addEventListener('focus', onFocus);
    return () => window.removeEventListener('focus', onFocus);
  }, [carregarFamilias]);

  // Reseta cache de opções de composição ao trocar de produto.
  useEffect(() => {
    produtosOpcoesCarregadoRef.current = false;
    setProdutosOpcoes([]);
  }, [produtoId]);

  // Lista de produtos para o seletor de componentes da Composição: carrega sob demanda
  // apenas quando o Painel Avançado é aberto em edição, respeitando o teto de 100 itens da API.
  const carregarProdutosOpcoes = useCallback(() => {
    if (!isEdit || produtosOpcoesCarregadoRef.current) return;
    produtosOpcoesCarregadoRef.current = true;
    void produtosService
      .search('', 100)
      .then((hits: Produto[]) => {
        if (!montadoRef.current) return;
        setProdutosOpcoes(
          hits.map((p) => ({
            id: p.id,
            codigo_completo: p.codigo_completo,
            descricao: p.descricao,
          })),
        );
      })
      .catch(() => {
        produtosOpcoesCarregadoRef.current = false;
        if (montadoRef.current) setProdutosOpcoes([]);
      });
  }, [isEdit]);

  const {
    form,
    setForm,
    salvando,
    erro,
    preview,
    carregando,
    salvar,
    familiaSelecionada,
    famReq,
    editing,
    duplicateCodigo,
    duplicateProdutoId,
    setModoCodigo,
    herdouFamilia,
  } = useProdutoForm(produtoId, familias, async () => {
    // onSaveSuccess — navegação é tratada em handleSubmit (precisa do id retornado).
  }, materiais);

  // 'Tipo de cadastro' (Painel Avançado) é restrito a admin: muda a origem do código.
  const { contexto } = useAppContexto();
  const ehAdmin = !!contexto.usuario.is_admin;

  const [saveError, setSaveError] = useState<string | null>(null);
  const [fotoUrl, setFotoUrl] = useState('');
  const [enviandoFoto, setEnviandoFoto] = useState(false);
  useEffect(() => {
    setFotoUrl(editing?.foto_url || '');
  }, [editing?.foto_url]);
  const [abaAtiva, setAbaAtiva] = useState<ProdutoFichaTab>('configuracao');
  // Campo apontado pela validação do salvar(): a página troca de aba, rola até ele e destaca.
  const [campoErro, setCampoErro] = useState<CampoFormProdutoInvalido | null>(null);

  // Pré-preenchimento vindo de outra tela (ex.: proposta → "Cadastrar novo produto").
  const descricaoUrl = searchParams.get('descricao') || '';
  useEffect(() => {
    if (isEdit || !descricaoUrl) return;
    setForm((prev) => (prev.descricao ? prev : { ...prev, descricao: descricaoUrl }));
  }, [isEdit, descricaoUrl, setForm]);

  const handleSubmit = async () => {
    setSaveError(null);
    const result = await salvar();
    const campo = result.campo;
    setCampoErro(campo ?? null);
    if (result.aba) setAbaAtiva(result.aba);
    if (campo) {
      // O Tabs do Radix só monta o conteúdo da aba ativa: sem esperar o efeito da
      // troca de aba, o getElementById ainda não encontraria o campo.
      window.setTimeout(() => {
        const el = document.getElementById(campoId(campo));
        el?.scrollIntoView?.({ behavior: 'smooth', block: 'center' });
        const focusable = el?.querySelector<HTMLElement>(
          'input:not([disabled]), textarea:not([disabled]), select:not([disabled]), button:not([disabled])',
        );
        focusable?.focus?.();
      }, 0);
    }
    const mensagemErro = result.erro || erro;
    if (result.sucesso && result.id) {
      toast.success(isEdit ? 'Produto atualizado com sucesso.' : 'Produto criado com sucesso.');
      navigate(`/produtos/${result.id}`);
    } else if (!result.sucesso && mensagemErro) {
      setSaveError(mensagemErro);
      toast.error(mensagemErro);
    }
  };

  const handleCancel = () => {
    navigate('/produtos');
  };

  // Abre em nova aba para o operador não perder o que já digitou no produto e marca
  // recarga automática da lista de famílias ao retornar o foco para esta janela.
  const handleNovaFamilia = useCallback(() => {
    aguardandoNovaFamiliaRef.current = true;
    window.open('/familias/nova', '_blank');
  }, []);

  if (carregando) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="flex flex-col items-center gap-3 text-muted-foreground">
          <Loader2 className="h-8 w-8 animate-spin" />
          <span>Carregando produto…</span>
        </div>
      </div>
    );
  }

  if (erro && isEdit && !editing) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[400px] space-y-4">
        <div
          className="rounded-md border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive text-center"
          role="alert"
        >
          {erro}
        </div>
        <NexusButton variant="outline" onClick={handleCancel}>
          <X className="h-4 w-4 mr-2" />
          Voltar à listagem
        </NexusButton>
      </div>
    );
  }

  const showSaveError = saveError || (erro && !carregando);

  const titulo = editing
    ? `${editing.codigo_completo} — ${editing.descricao}`
    : form.descricao.trim() || 'Novo produto';

  return (
    <FormShell
      titulo={titulo}
      acoesPrincipais={[
        {
          label: 'Salvar',
          icon: <Save className="h-4 w-4 mr-2" />,
          variant: 'primary',
          loading: salvando,
          onClick: () => void handleSubmit(),
        },
      ]}
      acoesSecundarias={[
        {
          label: 'Descartar',
          icon: <Trash2 className="h-4 w-4 mr-2" />,
          onClick: handleCancel,
        },
      ]}
      onVoltar={handleCancel}
    >
      {showSaveError && (
        <div
          className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
          role="alert"
        >
          <p>{saveError || erro}</p>
        </div>
      )}

      {/* Sprint 3.7: um único formulário em 4 blocos + Painel Avançado. A Família é o
          molde, então Identificação, Medidas, Preços/Estoque e Fiscal ficam na mesma aba. */}
      {isEdit && produtoId ? (
        <section className="mb-4 flex flex-wrap items-center gap-4 rounded-md border border-border p-4" aria-label="Foto do produto">
          {fotoUrl ? (
            <img src={fotoUrl} alt="Foto do produto" className="h-20 w-20 rounded-md border border-border object-cover" />
          ) : (
            <div className="grid h-20 w-20 place-items-center rounded-md border border-dashed border-border text-xs text-muted-foreground">
              Sem foto
            </div>
          )}
          <div>
            <p className="text-sm font-semibold">Foto do produto</p>
            <p className="text-xs text-muted-foreground">Aparece na proposta, na tela e no PDF para o cliente.</p>
            <label className="erp-btn-outline erp-btn-sm mt-2 inline-block cursor-pointer">
              {enviandoFoto ? 'Enviando…' : fotoUrl ? 'Trocar foto' : 'Enviar foto'}
              <input
                type="file"
                accept="image/*"
                className="hidden"
                disabled={enviandoFoto}
                onChange={(e) => {
                  const arquivo = e.target.files?.[0];
                  if (!arquivo) return;
                  setEnviandoFoto(true);
                  produtosService
                    .enviarFoto(produtoId, arquivo)
                    .then((p) => {
                      setFotoUrl(p.foto_url || '');
                      toast.success('Foto do produto salva.');
                    })
                    .catch(() => toast.error('Não foi possível enviar a foto.'))
                    .finally(() => setEnviandoFoto(false));
                }}
              />
            </label>
          </div>
        </section>
      ) : null}
      <Tabs
        value={abaAtiva}
        onValueChange={(v) => setAbaAtiva(v as ProdutoFichaTab)}
        className="w-full"
      >
        <TabsList className="flex flex-nowrap gap-1 w-full justify-start overflow-x-auto overflow-y-hidden whitespace-nowrap">
          <TabsTrigger value="configuracao">Configuração do Produto</TabsTrigger>
          {isEdit && (
            <>
              <TabsTrigger value="painel">Painel operacional</TabsTrigger>
              <TabsTrigger value="rastreabilidade">Rastreabilidade</TabsTrigger>
            </>
          )}
        </TabsList>

        <TabsContent value="configuracao" className="mt-4 space-y-6">
          <ProdutoFormTab
            form={form}
            setForm={setForm}
            preview={preview}
            familiaSelecionada={familiaSelecionada}
            famReq={famReq}
            familias={familias}
            produto={editing}
            produtosOpcoes={produtosOpcoes}
            materiais={materiais}
            carregandoMateriais={carregandoMateriais}
            duplicateCodigo={duplicateCodigo}
            duplicateProdutoId={duplicateProdutoId}
            setModoCodigo={setModoCodigo}
            onNovaFamilia={handleNovaFamilia}
            onRecarregarFamilias={() => void carregarFamilias()}
            carregandoFamilias={carregandoFamilias}
            onAbrirAvancado={carregarProdutosOpcoes}
            editingCodigo={editing?.codigo_completo ?? null}
            campoErro={campoErro}
            herdouFamilia={herdouFamilia}
            ehAdmin={ehAdmin}
          />
        </TabsContent>

        {isEdit && (
          <>
            <TabsContent value="painel" className="mt-4">
              <ProdutoPainelOperacionalTab produtoId={produtoId} active={true} />
            </TabsContent>

            <TabsContent value="rastreabilidade" className="mt-4">
              <ProdutoRastreabilidadeTab produtoId={produtoId} active={true} />
            </TabsContent>
          </>
        )}
      </Tabs>
      <HistoricoNotasSection entityType="produto" entityId={produtoId ?? null} />
    </FormShell>
  );
};

export default ProdutoFormPage;
