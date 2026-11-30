import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { Boxes, Layers, Loader2, Receipt, RefreshCw, Ruler, Save, ShieldCheck, Sparkles, Trash2, Wrench } from 'lucide-react';
import { Badge, NexusButton } from '@/components/nexus';
import { FormShell } from '@/components/layout/FormShell';
import { Chatter } from '@/components/layout/Chatter';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Switch } from '@/components/ui/switch';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { DecimalPtBrInput } from '@/components/produtos/DecimalPtBrInput';
import {
  familiasProdutoService,
  ncmApiService,
  type PropagacaoDescricaoResponse,
} from '@/services/api/produtos';
import {
  LIMITE_COMPLEMENTO_INF_AD_PROD,
  analisarLimiteDescricaoXProd,
  montarPreviaMoldeFamilia,
  normalizarComplementoTecnico,
} from '@/lib/familiaMoldeDescricao';
import { materiaisService } from '@/services/api/materiais';
import { apiErrorMessage } from '@/services/api/config';
import { Textarea } from '@/components/ui/textarea';
import { NcmAutocomplete, type NcmOption } from '@/components/produtos/NcmAutocomplete';
import {
  FamiliaDominioCard,
  type FamiliaDominioHandle,
  type FamiliaDominioResumo,
} from '@/components/familias/FamiliaDominioCard';
import {
  TIPO_CONTROLE_OPTIONS,
  TIPO_FISICO_OPTIONS,
  UNIDADES_CATALOGO,
  toggleUnidadeLista,
} from '@/lib/conversaoMedidasUx';
import type {
  FamiliaProduto,
  TipoControleUnidade,
  TipoDimensional,
  TipoFisicoProduto,
  TipoRegraCodigo,
} from '@/types';
import type { Material } from '@/types/material';
import { MENSAGEM_CODIGO_FIGURA_AUTO, validarDescricaoBaseLocal } from '@/lib/familiaCodigo';
import {
  OPCOES_CATEGORIA_FAMILIA,
  OPCOES_TIPO_REGRA,
  exemploCodigoRegraFamilia,
  hintTipoDimensional,
  labelsCamposObrigatorios,
  regrasCodigoCompativeisComDimensional,
  sugerirConfiguracaoFamilia,
  sugerirTipoRegraPorDimensional,
  tiposDimensionaisPorCategoria,
  flagsPorTipoRegra,
  type CategoriaProdutoSugestao,
} from '@/lib/familiaRegra';
import {
  OPCOES_MATERIAL_VEDACAO_FAMILIA,
  OPCOES_TIPO_PECA_FAMILIA,
  opcoesComValorSalvo,
} from '@/lib/familiaClassificacao';

/** Sentinela do Select — o Radix não aceita value="". */
const SEM_MATERIAL = '__none__';

type FamiliaFormState = {
  codigo_figura: string;
  descricao_base: string;
  ativo: boolean;
  tipo_regra_codigo: TipoRegraCodigo;
  tipo_dimensional: TipoDimensional;
  categoria_produto: CategoriaProdutoSugestao;
  separador_base_medidas: string;
  ncm_padrao: number | null;
  unidade_estoque_padrao: string;
  unidade_venda_padrao: string;
  unidade_compra_padrao: string;
  unidade_fiscal_padrao: string;
  tipo_fisico: TipoFisicoProduto;
  tipo_controle_unidade: TipoControleUnidade;
  unidades_venda_permitidas: string[];
  unidades_compra_permitidas: string[];
  comprimento_padrao_barra_m: number | null;
  peso_por_metro_kg: number | null;
  peso_por_peca_kg: number | null;
  peso_por_chapa_kg: number | null;
  densidade: number | null;
  usa_conversao_dimensional: boolean;
  controla_composicao_fisica: boolean;
  exige_certificado_qualidade: boolean;
  tipo_composicao_fisica: string;
  observacoes_conversao: string;
  material_base: string;
  material_base_ref: number | null;
  tipo_peca: string;
  material_vedacao: string;
  complemento_descricao_padrao: string;
  norma_base: string;
  pressao_base: string;
  conexao_base: string;
};

const emptyForm = (): FamiliaFormState => ({
  codigo_figura: '',
  descricao_base: '',
  ativo: true,
  tipo_regra_codigo: 'BASE_POLEGADA',
  tipo_dimensional: 'SIMPLES',
  categoria_produto: 'PRODUTO_TECNICO',
  separador_base_medidas: '.',
  ncm_padrao: null,
  unidade_estoque_padrao: '',
  unidade_venda_padrao: '',
  unidade_compra_padrao: '',
  unidade_fiscal_padrao: '',
  tipo_fisico: 'PECA',
  tipo_controle_unidade: 'PECA',
  unidades_venda_permitidas: [],
  unidades_compra_permitidas: [],
  comprimento_padrao_barra_m: null,
  peso_por_metro_kg: null,
  peso_por_peca_kg: null,
  peso_por_chapa_kg: null,
  densidade: null,
  usa_conversao_dimensional: false,
  controla_composicao_fisica: false,
  exige_certificado_qualidade: false,
  tipo_composicao_fisica: 'BARRA_M',
  observacoes_conversao: '',
  material_base: '',
  material_base_ref: null,
  tipo_peca: '',
  material_vedacao: '',
  complemento_descricao_padrao: '',
  norma_base: '',
  pressao_base: '',
  conexao_base: '',
});

function CampoLabel({ children }: { children: React.ReactNode }) {
  return <Label className="text-sm font-medium mb-1.5 block">{children}</Label>;
}

function Obrigatorio() {
  return <span className="text-destructive" aria-hidden> *</span>;
}

/** Os 5 números de peso ficam fora do caminho de preenchimento até a flag ligar. */
function PainelAvancado({ children }: { children: React.ReactNode }) {
  return (
    <div className="space-y-5 rounded-md border border-border bg-muted/30 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="neutral" className="text-[10px] uppercase tracking-wide">
          Configuração avançada
        </Badge>
        <p className="text-xs text-muted-foreground">
          Preencha apenas quando a conversão de medida ou a conferência da NF-e precisar destes valores.
        </p>
      </div>
      {children}
    </div>
  );
}

function MensagemAviso({ children }: { children: React.ReactNode }) {
  return (
    <div className="rounded-md border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-sm text-amber-950 dark:text-amber-100">
      {children}
    </div>
  );
}

const FamiliaFormPage = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const isEdit = Boolean(id);
  const familiaId = id ? Number(id) : undefined;

  const [form, setForm] = useState<FamiliaFormState>(emptyForm);
  const [carregando, setCarregando] = useState(isEdit);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [materiais, setMateriais] = useState<Material[]>([]);
  const [ncmOption, setNcmOption] = useState<NcmOption | null>(null);
  const [dominio, setResumoDominio] = useState<FamiliaDominioResumo>({
    carregado: false,
    salvando: false,
    roscas: 0,
    schedules: 0,
    polegadas: 0,
  });
  const [previaPropagacao, setPreviaPropagacao] = useState<PropagacaoDescricaoResponse | null>(null);
  const [carregandoPropagacao, setCarregandoPropagacao] = useState(false);
  const [aplicandoPropagacao, setAplicandoPropagacao] = useState(false);
  const [erroPropagacao, setErroPropagacao] = useState<string | null>(null);

  // O "Salvar" da tela (cabeçalho, e o rodapé mobile que o FormShell replica) grava o domínio por aqui.
  const dominioRef = useRef<FamiliaDominioHandle | null>(null);
  // Identidade estável: callback novo a cada render faria o card recomeçar a carga em loop.
  const reportarErro = useCallback((mensagem: string | null) => setErro(mensagem), []);

  useEffect(() => {
    let ativo = true;
    materiaisService
      .getAll({ ativo: 'true' })
      .then((rows) => {
        if (ativo) setMateriais(rows);
      })
      .catch(() => {
        if (ativo) setMateriais([]);
      });
    return () => {
      ativo = false;
    };
  }, []);

  useEffect(() => {
    if (!familiaId) return;
    let ativo = true;
    setCarregando(true);
    familiasProdutoService
      .getById(familiaId)
      .then((fam) => {
        if (!ativo) return;
        setForm({
          codigo_figura: fam.codigo_figura ?? '',
          descricao_base: fam.descricao_base ?? '',
          ativo: fam.ativo,
          tipo_regra_codigo: fam.tipo_regra_codigo ?? 'BASE_POLEGADA',
          tipo_dimensional: fam.tipo_dimensional ?? 'SIMPLES',
          categoria_produto: fam.categoria_produto ?? 'PRODUTO_TECNICO',
          separador_base_medidas: fam.separador_base_medidas || '.',
          ncm_padrao: fam.ncm_padrao ?? fam.ncm_padrao_id ?? null,
          unidade_estoque_padrao: fam.unidade_estoque_padrao ?? '',
          unidade_venda_padrao: fam.unidade_venda_padrao ?? '',
          unidade_compra_padrao: fam.unidade_compra_padrao ?? '',
          unidade_fiscal_padrao: fam.unidade_fiscal_padrao ?? '',
          tipo_fisico: fam.tipo_fisico ?? 'PECA',
          tipo_controle_unidade: fam.tipo_controle_unidade ?? 'PECA',
          unidades_venda_permitidas: fam.unidades_venda_permitidas ?? [],
          unidades_compra_permitidas: fam.unidades_compra_permitidas ?? [],
          comprimento_padrao_barra_m: fam.comprimento_padrao_barra_m ?? null,
          peso_por_metro_kg: fam.peso_por_metro_kg ?? null,
          peso_por_peca_kg: fam.peso_por_peca_kg ?? null,
          peso_por_chapa_kg: fam.peso_por_chapa_kg ?? null,
          densidade: fam.densidade ?? null,
          usa_conversao_dimensional: !!fam.usa_conversao_dimensional,
          controla_composicao_fisica: !!fam.controla_composicao_fisica,
          exige_certificado_qualidade: !!fam.exige_certificado_qualidade,
          tipo_composicao_fisica: fam.tipo_composicao_fisica || 'BARRA_M',
          observacoes_conversao: fam.observacoes_conversao ?? '',
          material_base: fam.material_base ?? '',
          material_base_ref: fam.material_base_ref ?? null,
          tipo_peca: fam.tipo_peca ?? '',
          material_vedacao: fam.material_vedacao ?? '',
          complemento_descricao_padrao: fam.complemento_descricao_padrao ?? '',
          norma_base: fam.norma_base ?? '',
          pressao_base: fam.pressao_base ?? '',
          conexao_base: fam.conexao_base ?? '',
        });
        setNcmOption(
          fam.ncm_padrao_info
            ? {
                id: fam.ncm_padrao_info.id,
                codigo: fam.ncm_padrao_info.codigo,
                descricao: fam.ncm_padrao_info.descricao,
              }
            : null,
        );
      })
      .catch((e) => {
        if (ativo) setErro(apiErrorMessage(e, { fallback: 'Não foi possível carregar a família.' }));
      })
      .finally(() => {
        if (ativo) setCarregando(false);
      });
    return () => {
      ativo = false;
    };
  }, [familiaId]);

  const handleField = <K extends keyof FamiliaFormState>(key: K, value: FamiliaFormState[K]) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  // Mesma cadeia do modal legado: categoria restringe os tipos dimensionais e o tipo sugere a regra.
  const handleCategoriaChange = (categoria: CategoriaProdutoSugestao) => {
    setForm((prev) => {
      if (categoria === 'MANUAL_FABRICANTE') {
        return {
          ...prev,
          categoria_produto: categoria,
          tipo_dimensional: 'MANUAL',
          tipo_regra_codigo: 'MANUAL_FABRICANTE',
        };
      }
      const tiposPermitidos = tiposDimensionaisPorCategoria(categoria).map((t) => t.value);
      const tipo = tiposPermitidos.includes(prev.tipo_dimensional)
        ? prev.tipo_dimensional
        : tiposPermitidos[0] ?? 'SIMPLES';
      return {
        ...prev,
        categoria_produto: categoria,
        tipo_dimensional: tipo,
        tipo_regra_codigo: prev.categoria_produto === 'MANUAL_FABRICANTE' ? 'BASE_POLEGADA' : prev.tipo_regra_codigo,
      };
    });
  };

  const handleTipoDimensionalChange = (tipo: TipoDimensional) => {
    setForm((prev) => ({ ...prev, tipo_dimensional: tipo, tipo_regra_codigo: sugerirTipoRegraPorDimensional(tipo) }));
  };

  const handleMaterialChange = (v: string) => {
    if (v === SEM_MATERIAL) {
      setForm((prev) => ({ ...prev, material_base_ref: null, material_base: '' }));
      return;
    }
    const materialId = Number(v);
    const mat = materiais.find((m) => m.id === materialId) ?? null;
    setForm((prev) => ({
      ...prev,
      material_base_ref: materialId,
      material_base: mat?.nome ?? prev.material_base,
    }));
  };

  const handleSugerirConfiguracao = () => {
    const sugestao = sugerirConfiguracaoFamilia(form.descricao_base);
    setForm((prev) => ({
      ...prev,
      categoria_produto: sugestao.categoria_produto,
      tipo_dimensional: sugestao.tipo_dimensional,
      tipo_regra_codigo: sugestao.tipo_regra_codigo,
    }));
    if (sugestao.observacao) toast.info(sugestao.observacao);
    else toast.success('Configuração sugerida. Revise antes de salvar.');
  };

  const flagsRegraAtual = flagsPorTipoRegra(form.tipo_regra_codigo);
  const regraUsaDominio =
    flagsRegraAtual.usa_rosca_conexao ||
    flagsRegraAtual.usa_schedule ||
    flagsRegraAtual.usa_polegada_principal ||
    flagsRegraAtual.usa_polegada_secundaria;
  const dominioVazio =
    dominio.carregado && dominio.roscas === 0 && dominio.schedules === 0 && dominio.polegadas === 0;

  const handleSubmit = async () => {
    setErro(null);
    const erroDescricao = validarDescricaoBaseLocal(form.descricao_base);
    if (erroDescricao) {
      setErro(erroDescricao);
      return;
    }
    if (form.ncm_padrao == null) {
      setErro('NCM é obrigatório para esta família.');
      return;
    }

    // Payload parcial: esta tela é dona da estrutura do molde (regra, NCM), da
    // classificação técnica e do molde de medidas/unidades da Sprint 3.6 — o produto
    // apenas herda tudo isto ao ser cadastrado com a família. `unidade_padrao` saiu da
    // tela e do payload: o update é PATCH, então o valor já gravado permanece intacto.
    const payload: Partial<FamiliaProduto> = {
      descricao_base: form.descricao_base.trim(),
      ativo: form.ativo,
      tipo_regra_codigo: form.tipo_regra_codigo,
      tipo_dimensional: form.tipo_dimensional,
      categoria_produto: form.categoria_produto,
      separador_base_medidas: form.separador_base_medidas || '.',
      ncm_padrao: form.ncm_padrao,
      unidade_estoque_padrao: form.unidade_estoque_padrao,
      unidade_venda_padrao: form.unidade_venda_padrao,
      unidade_compra_padrao: form.unidade_compra_padrao,
      unidade_fiscal_padrao: form.unidade_fiscal_padrao,
      tipo_fisico: form.tipo_fisico,
      tipo_controle_unidade: form.tipo_controle_unidade,
      unidades_venda_permitidas: form.unidades_venda_permitidas,
      unidades_compra_permitidas: form.unidades_compra_permitidas,
      comprimento_padrao_barra_m: form.comprimento_padrao_barra_m,
      peso_por_metro_kg: form.peso_por_metro_kg,
      peso_por_peca_kg: form.peso_por_peca_kg,
      peso_por_chapa_kg: form.peso_por_chapa_kg,
      densidade: form.densidade,
      usa_conversao_dimensional: form.usa_conversao_dimensional,
      controla_composicao_fisica: form.controla_composicao_fisica,
      exige_certificado_qualidade: form.exige_certificado_qualidade,
      tipo_composicao_fisica: form.tipo_composicao_fisica,
      observacoes_conversao: form.observacoes_conversao,
      material_base: form.material_base,
      material_base_ref: form.material_base_ref,
      tipo_peca: form.tipo_peca,
      material_vedacao: form.material_vedacao,
      complemento_descricao_padrao: form.complemento_descricao_padrao.trim(),
      norma_base: form.norma_base,
      pressao_base: form.pressao_base,
      conexao_base: form.conexao_base,
    };

    setSalvando(true);
    try {
      if (isEdit && familiaId) {
        await familiasProdutoService.update(familiaId, payload);
        const dominioOk = (await dominioRef.current?.salvarDominio()) ?? true;
        if (!dominioOk) {
          toast.error('A família foi atualizada, mas as medidas permitidas não foram salvas. Tente salvar de novo.');
          return;
        }
        if (regraUsaDominio && dominioVazio) {
          toast.warning('Família salva sem medidas permitidas — o cadastro do produto ficará sem opções.');
        }
        toast.success('Família atualizada com sucesso.');
        navigate('/familias');
      } else {
        const created = await familiasProdutoService.create({
          modo_codigo: 'AUTOMATICO',
          ...payload,
        });
        toast.success('Família criada com sucesso. Agora marque as medidas, roscas e espessuras dela.');
        navigate(`/familias/${created.id}/editar`, { replace: true });
      }
    } catch (e) {
      const msg = apiErrorMessage(e, { fallback: 'Não foi possível salvar a família.' });
      setErro(msg);
      toast.error(msg);
    } finally {
      setSalvando(false);
    }
  };

  const handleCancel = () => navigate('/familias');

  const handleCarregarPreviaPropagacao = async () => {
    if (!familiaId) return;
    setErroPropagacao(null);
    setCarregandoPropagacao(true);
    try {
      const res = await familiasProdutoService.propagarDescricoes(familiaId, false);
      setPreviaPropagacao(res);
    } catch (e) {
      const msg = apiErrorMessage(e, { fallback: 'Não foi possível calcular a prévia das descrições.' });
      setErroPropagacao(msg);
      toast.error(msg);
    } finally {
      setCarregandoPropagacao(false);
    }
  };

  const handleConfirmarPropagacao = async () => {
    if (!familiaId) return;
    setErroPropagacao(null);
    setAplicandoPropagacao(true);
    try {
      const res = await familiasProdutoService.propagarDescricoes(familiaId, true);
      toast.success(
        res.atualizados > 0
          ? `${res.atualizados} SKU(s) tiveram a descrição atualizada.`
          : 'Nenhum SKU precisava de atualização.',
      );
      const atualizada = await familiasProdutoService.propagarDescricoes(familiaId, false);
      setPreviaPropagacao(atualizada);
    } catch (e) {
      const msg = apiErrorMessage(e, { fallback: 'Não foi possível atualizar as descrições dos SKUs.' });
      setErroPropagacao(msg);
      toast.error(msg);
    } finally {
      setAplicandoPropagacao(false);
    }
  };

  if (carregando) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="flex flex-col items-center gap-3 text-muted-foreground">
          <Loader2 className="h-8 w-8 animate-spin" />
          <span>Carregando família…</span>
        </div>
      </div>
    );
  }

  const tipoPecaOpcoes = opcoesComValorSalvo(OPCOES_TIPO_PECA_FAMILIA, form.tipo_peca, SEM_MATERIAL);
  const materialVedacaoOpcoes = opcoesComValorSalvo(
    OPCOES_MATERIAL_VEDACAO_FAMILIA,
    form.material_vedacao,
    SEM_MATERIAL,
  );
  const exibirPesos = form.usa_conversao_dimensional || form.controla_composicao_fisica;

  const materialSelecionado = materiais.find((m) => m.id === form.material_base_ref) ?? null;
  const previaMoldeBase = montarPreviaMoldeFamilia({
    descricao_base: form.descricao_base,
    tipo_peca: form.tipo_peca,
    material_nome: materialSelecionado?.nome ?? '',
    pressao_base: form.pressao_base,
    norma_base: form.norma_base,
    conexao_base: form.conexao_base,
  });
  const analiseMoldeBase = analisarLimiteDescricaoXProd(previaMoldeBase);

  const titulo = isEdit
    ? `${form.codigo_figura} — ${form.descricao_base}`
    : form.descricao_base.trim() || 'Nova família';

  return (
    <FormShell
      titulo={titulo}
      meta={<Badge variant={form.ativo ? 'success' : 'neutral'}>{form.ativo ? 'Ativa' : 'Inativa'}</Badge>}
      acoesPrincipais={[
        {
          label: 'Salvar',
          icon: <Save className="h-4 w-4 mr-2" />,
          variant: 'primary',
          loading: salvando || dominio.salvando,
          onClick: handleSubmit,
        },
      ]}
      acoesSecundarias={[
        {
          label: 'Descartar',
          icon: <Trash2 className="h-4 w-4 mr-2" />,
          onClick: handleCancel,
        },
      ]}
      onVoltar={() => navigate('/familias')}
      rail={<Chatter entityType="familia" entityId={familiaId ?? null} />}
    >
      {erro && (
        <div
          role="alert"
          className="rounded-md border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
        >
          {erro}
        </div>
      )}

      <div className="mt-1 space-y-6">
        {/* ===== 1. Identificação ===== */}
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2">
              <Layers className="h-4 w-4 text-muted-foreground" />
              <CardTitle className="text-base">Identificação</CardTitle>
            </div>
            <CardDescription className="text-xs">
              O que é esta família e de qual material ela parte
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              <div className="lg:col-span-2">
                <CampoLabel>
                  Nome / descrição base
                  <Obrigatorio />
                </CampoLabel>
                <Input
                  className="h-10"
                  value={form.descricao_base}
                  onChange={(e) => handleField('descricao_base', e.target.value)}
                  placeholder={'Ex.: Válvula de esfera inox 316L 2"'}
                />
              </div>

              {isEdit ? (
                <div>
                  <CampoLabel>Código / figura</CampoLabel>
                  <Input className="h-10 font-mono" value={form.codigo_figura} readOnly disabled />
                  <p className="text-xs text-muted-foreground mt-1">
                    Gerado pela regra da família; não é editável aqui.
                  </p>
                </div>
              ) : (
                <div>
                  <CampoLabel>Código / figura</CampoLabel>
                  <div className="h-10 rounded-md border border-input bg-muted/40 px-3 py-2 text-sm text-muted-foreground">
                    {MENSAGEM_CODIGO_FIGURA_AUTO}
                  </div>
                </div>
              )}

              <div>
                <CampoLabel>Material base</CampoLabel>
                <Select value={form.material_base_ref?.toString() ?? SEM_MATERIAL} onValueChange={handleMaterialChange}>
                  <SelectTrigger className="h-10 w-full">
                    <SelectValue placeholder="Selecione…" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value={SEM_MATERIAL}>— Sem material —</SelectItem>
                    {materiais.map((m) => (
                      <SelectItem key={m.id} value={m.id.toString()}>
                        {m.nome}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="flex items-center gap-3 pt-6">
                <Switch
                  id="familia-ativa"
                  checked={form.ativo}
                  onCheckedChange={(v) => handleField('ativo', v)}
                />
                <Label htmlFor="familia-ativa" className="cursor-pointer text-sm font-medium">
                  {form.ativo ? 'Ativa' : 'Inativa'}
                </Label>
              </div>
            </div>

            {previaMoldeBase && (
              <div
                data-testid="familia-molde-preview"
                className="rounded-md border border-border bg-muted/30 px-3.5 py-2.5 space-y-1"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-medium text-muted-foreground">
                    Prévia do molde da descrição (atributos fixos + normalização)
                  </span>
                  <span
                    className={
                      analiseMoldeBase.nivel === 'bloqueio'
                        ? 'text-xs font-mono font-semibold text-destructive'
                        : analiseMoldeBase.nivel === 'aviso'
                          ? 'text-xs font-mono font-semibold text-amber-700 dark:text-amber-300'
                          : 'text-xs font-mono text-muted-foreground'
                    }
                  >
                    {analiseMoldeBase.contagem}
                  </span>
                </div>
                <p className="font-mono text-xs text-foreground break-words">{previaMoldeBase}</p>
                <p className="text-[11px] text-muted-foreground">
                  Placeholders opcionais no molde: [TIPO_PECA], [MATERIAL], [PRESSAO], [NORMA], [ROSCA], [SCHEDULE], [SCH1], [SCH2], [P1] X [P2].
                </p>
                {analiseMoldeBase.mensagem && (
                  <p
                    className={
                      analiseMoldeBase.nivel === 'bloqueio'
                        ? 'text-xs font-medium text-destructive'
                        : 'text-xs text-amber-700 dark:text-amber-300'
                    }
                  >
                    {analiseMoldeBase.mensagem}
                  </p>
                )}
              </div>
            )}
          </CardContent>
        </Card>

        {/* ===== 2. Como o código é montado ===== */}
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <Boxes className="h-4 w-4 text-muted-foreground" />
                <CardTitle className="text-base">Como o código é montado</CardTitle>
              </div>
              <NexusButton
                type="button"
                variant="outline"
                size="sm"
                onClick={handleSugerirConfiguracao}
                disabled={!form.descricao_base.trim()}
              >
                <Sparkles className="h-4 w-4 mr-2" />
                Sugerir configuração pela descrição
              </NexusButton>
            </div>
            <CardDescription className="text-xs">
              Estes 3 campos definem o código do produto e o que ele precisa preencher
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              <div>
                <CampoLabel>
                  O que é esta família?
                  <Obrigatorio />
                </CampoLabel>
                <Select
                  value={form.categoria_produto}
                  onValueChange={(v) => handleCategoriaChange(v as CategoriaProdutoSugestao)}
                >
                  <SelectTrigger className="h-10 w-full">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {OPCOES_CATEGORIA_FAMILIA.map((c) => (
                      <SelectItem key={c.value} value={c.value}>
                        {c.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div>
                <CampoLabel>
                  Como as medidas são definidas?
                  <Obrigatorio />
                </CampoLabel>
                <Select
                  value={form.tipo_dimensional}
                  onValueChange={(v) => handleTipoDimensionalChange(v as TipoDimensional)}
                >
                  <SelectTrigger className="h-10 w-full">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {tiposDimensionaisPorCategoria(form.categoria_produto).map((t) => (
                      <SelectItem key={t.value} value={t.value}>
                        {t.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <p className="text-xs text-muted-foreground mt-1">{hintTipoDimensional(form.tipo_dimensional)}</p>
              </div>

              <div>
                <CampoLabel>
                  Regra do código
                  <Obrigatorio />
                </CampoLabel>
                {(() => {
                  const compativeis = regrasCodigoCompativeisComDimensional(form.tipo_dimensional);
                  const opcoesRegra = compativeis
                    ? OPCOES_TIPO_REGRA.filter(
                        (r) => compativeis.includes(r.value) || r.value === form.tipo_regra_codigo,
                      )
                    : OPCOES_TIPO_REGRA;
                  return (
                    <Select
                      value={form.tipo_regra_codigo}
                      onValueChange={(v) => handleField('tipo_regra_codigo', v as TipoRegraCodigo)}
                    >
                      <SelectTrigger className="h-10 w-full">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {opcoesRegra.map((r) => (
                          <SelectItem key={r.value} value={r.value}>
                            {r.label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  );
                })()}
              </div>
            </div>

            <div
              data-testid="familia-codigo-resumo"
              className="rounded-md border border-border bg-muted/30 px-3.5 py-2.5 space-y-2"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-medium text-muted-foreground">
                  Exemplo de código gerado por esta configuração
                </span>
                <span className="font-mono text-xs font-semibold text-foreground">
                  {exemploCodigoRegraFamilia({
                    codigoFigura: form.codigo_figura,
                    tipoRegraCodigo: form.tipo_regra_codigo,
                    tipoDimensional: form.tipo_dimensional,
                    separador: form.separador_base_medidas,
                  })}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-[11px] text-muted-foreground mr-1">Campos exigidos no SKU:</span>
                {labelsCamposObrigatorios(flagsRegraAtual, form.tipo_dimensional, form.tipo_regra_codigo).map((lbl) => (
                  <Badge key={lbl} variant="neutral" className="text-[10px]">
                    {lbl}
                  </Badge>
                ))}
              </div>
            </div>

            <PainelAvancado>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
                <div>
                  <CampoLabel>Separador do código</CampoLabel>
                  <Input
                    className="h-10 w-16 font-mono"
                    maxLength={1}
                    value={form.separador_base_medidas}
                    onChange={(e) => handleField('separador_base_medidas', e.target.value.slice(-1) || '.')}
                  />
                  <p className="text-xs text-muted-foreground mt-1">
                    Em UNDERSCORE_POLEGADA o código usa &quot;_&quot; fixo; o separador acima afeta as demais regras.
                  </p>
                </div>
              </div>
            </PainelAvancado>
          </CardContent>
        </Card>

        {/* ===== 3. Classificação técnica ===== */}
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2">
              <Wrench className="h-4 w-4 text-muted-foreground" />
              <CardTitle className="text-base">Classificação técnica</CardTitle>
            </div>
            <CardDescription className="text-xs">
              Características fixas desta família — o produto herda estes valores
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              <div>
                <CampoLabel>Tipo de peça</CampoLabel>
                <Select value={form.tipo_peca || SEM_MATERIAL} onValueChange={(v) => handleField('tipo_peca', v === SEM_MATERIAL ? '' : v)}>
                  <SelectTrigger className="h-10 w-full">
                    <SelectValue placeholder="Selecione…" />
                  </SelectTrigger>
                  <SelectContent>
                    {tipoPecaOpcoes.map((opcao) => (
                      <SelectItem key={opcao} value={opcao}>
                        {opcao}
                      </SelectItem>
                    ))}
                    <SelectItem value={SEM_MATERIAL}>— Sem tipo —</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <CampoLabel>Material de vedação</CampoLabel>
                <Select
                  value={form.material_vedacao || SEM_MATERIAL}
                  onValueChange={(v) => handleField('material_vedacao', v === SEM_MATERIAL ? '' : v)}
                >
                  <SelectTrigger className="h-10 w-full">
                    <SelectValue placeholder="Selecione…" />
                  </SelectTrigger>
                  <SelectContent>
                    {materialVedacaoOpcoes.map((opcao) => (
                      <SelectItem key={opcao} value={opcao}>
                        {opcao}
                      </SelectItem>
                    ))}
                    <SelectItem value={SEM_MATERIAL}>— Sem vedação —</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <CampoLabel>Norma</CampoLabel>
                <Input
                  className="h-10"
                  maxLength={50}
                  value={form.norma_base}
                  onChange={(e) => handleField('norma_base', e.target.value)}
                  placeholder="Ex.: ANSI B16.34"
                />
              </div>
              <div>
                <CampoLabel>Pressão nominal</CampoLabel>
                <Input
                  className="h-10"
                  maxLength={50}
                  value={form.pressao_base}
                  onChange={(e) => handleField('pressao_base', e.target.value)}
                  placeholder="Ex.: 150 lbs"
                />
              </div>
              <div>
                <CampoLabel>Conexão</CampoLabel>
                <Input
                  className="h-10"
                  maxLength={50}
                  value={form.conexao_base}
                  onChange={(e) => handleField('conexao_base', e.target.value)}
                  placeholder="Ex.: BW X SW ou Solda BW"
                />
              </div>
            </div>

            <div className="mt-5">
              <PainelAvancado>
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <CampoLabel>Complemento técnico opcional (infAdProd — fora do &lt;xProd&gt;)</CampoLabel>
                    <span className="text-xs font-mono text-muted-foreground">
                      {form.complemento_descricao_padrao.trim().length}/{LIMITE_COMPLEMENTO_INF_AD_PROD}
                    </span>
                  </div>
                  <Textarea
                    className="min-h-[72px] text-sm"
                    maxLength={LIMITE_COMPLEMENTO_INF_AD_PROD}
                    value={form.complemento_descricao_padrao}
                    onChange={(e) => handleField('complemento_descricao_padrao', e.target.value)}
                    placeholder="Observação técnica opcional excedente (fora dos 120 caracteres do <xProd>; não exigida pela regra do código)"
                  />
                  <p className="text-xs text-muted-foreground mt-1">
                    Recurso auxiliar para informações excedentes fora do &lt;xProd&gt; (destino infAdProd). A montagem do código e da descrição segue exclusivamente a regra do código.
                  </p>
                  {form.complemento_descricao_padrao.trim() && (
                    <p
                      data-testid="familia-complemento-preview"
                      className="mt-1.5 font-mono text-[11px] text-muted-foreground break-words"
                    >
                      Normalizado: {normalizarComplementoTecnico(form.complemento_descricao_padrao)}
                    </p>
                  )}
                </div>
              </PainelAvancado>
            </div>
          </CardContent>
        </Card>

        {/* ===== 3B. Propagação explícita de descrições dos SKUs ===== */}
        {isEdit && familiaId ? (
          <Card data-testid="familia-propagacao-card">
            <CardHeader className="pb-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <RefreshCw className="h-4 w-4 text-muted-foreground" />
                  <CardTitle className="text-base">Descrições dos SKUs desta família</CardTitle>
                </div>
                <NexusButton
                  type="button"
                  variant="outline"
                  size="sm"
                  loading={carregandoPropagacao}
                  onClick={handleCarregarPreviaPropagacao}
                >
                  <RefreshCw className="h-4 w-4 mr-2" />
                  Atualizar descrições dos SKUs
                </NexusButton>
              </div>
              <CardDescription className="text-xs">
                Salvar a família nunca altera SKUs automaticamente. Clique acima para gerar a prévia de divergências e confirmar a atualização em lote.
              </CardDescription>
            </CardHeader>
            {(erroPropagacao || previaPropagacao) && (
              <CardContent className="space-y-4">
                {erroPropagacao && (
                  <div
                    role="alert"
                    className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
                  >
                    {erroPropagacao}
                  </div>
                )}

                {previaPropagacao && (
                  <>
                    <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
                      <span>
                        SKUs analisados: <strong className="text-foreground">{previaPropagacao.total_skus}</strong>
                      </span>
                      <span>·</span>
                      <span>
                        Divergentes:{' '}
                        <strong className="text-foreground">{previaPropagacao.total_divergentes}</strong>
                      </span>
                      {previaPropagacao.total_bloqueados_120 > 0 && (
                        <>
                          <span>·</span>
                          <span className="font-semibold text-destructive">
                            Bloqueados (&gt;120 chars): {previaPropagacao.total_bloqueados_120}
                          </span>
                        </>
                      )}
                    </div>

                    {previaPropagacao.divergentes.length === 0 ? (
                      <div className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-900 dark:text-emerald-200">
                        Todos os {previaPropagacao.total_skus} SKU(s) desta família já estão alinhados ao molde atual.
                      </div>
                    ) : (
                      <div className="overflow-x-auto rounded-md border border-border">
                        <table className="w-full text-left text-xs">
                          <thead className="bg-muted/50 text-muted-foreground">
                            <tr>
                              <th className="px-3 py-2 font-medium">SKU</th>
                              <th className="px-3 py-2 font-medium">Descrição atual</th>
                              <th className="px-3 py-2 font-medium">Descrição sugerida</th>
                              <th className="px-3 py-2 font-medium text-right">&lt;xProd&gt;</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-border">
                            {previaPropagacao.divergentes.map((item) => (
                              <tr key={item.produto_id} className="align-top">
                                <td className="px-3 py-2 font-mono font-medium whitespace-nowrap">
                                  {item.sku || `#${item.produto_id}`}
                                </td>
                                <td className="px-3 py-2 text-muted-foreground">{item.descricao_atual || '—'}</td>
                                <td className="px-3 py-2 font-medium text-foreground">
                                  {item.descricao_sugerida}
                                  {item.alerta_xprod && (
                                    <p
                                      className={
                                        item.excede_limite_xprod
                                          ? 'mt-1 text-[11px] font-semibold text-destructive'
                                          : 'mt-1 text-[11px] text-amber-700 dark:text-amber-300'
                                      }
                                    >
                                      {item.alerta_xprod}
                                    </p>
                                  )}
                                </td>
                                <td className="px-3 py-2 text-right font-mono whitespace-nowrap">
                                  <span
                                    className={
                                      item.excede_limite_xprod
                                        ? 'font-semibold text-destructive'
                                        : item.status_xprod === 'aviso'
                                          ? 'font-semibold text-amber-700 dark:text-amber-300'
                                          : 'text-muted-foreground'
                                    }
                                  >
                                    {item.contagem}
                                  </span>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}

                    <div className="flex flex-wrap items-center justify-end gap-2">
                      <NexusButton
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => setPreviaPropagacao(null)}
                      >
                        Fechar prévia
                      </NexusButton>
                      {previaPropagacao.total_divergentes > 0 && (
                        <NexusButton
                          type="button"
                          variant="default"
                          size="sm"
                          loading={aplicandoPropagacao}
                          disabled={previaPropagacao.total_bloqueados_120 > 0}
                          onClick={handleConfirmarPropagacao}
                        >
                          Confirmar atualização ({previaPropagacao.total_divergentes})
                        </NexusButton>
                      )}
                    </div>
                  </>
                )}
              </CardContent>
            )}
          </Card>
        ) : null}

        {/* ===== 4. Domínio ===== */}
        {isEdit && familiaId ? (
          <>
            {regraUsaDominio && dominioVazio ? (
              <MensagemAviso>
                A regra do código desta família usa rosca, espessura (schedule) ou medida. Nenhuma opção está
                marcada abaixo — sem elas, o cadastro de um produto desta família fica sem o que escolher.
              </MensagemAviso>
            ) : null}
            <FamiliaDominioCard
              ref={dominioRef}
              familiaId={familiaId}
              onResumoChange={setResumoDominio}
              onErroChange={reportarErro}
            />
          </>
        ) : (
          <p className="text-xs text-muted-foreground">
            Salve esta família para liberar o card “Medidas, roscas e espessuras desta família”, onde você marca
            o que o produto pode escolher.
          </p>
        )}

        {/* ===== 5. Como esta família se converte ===== */}
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2">
              <Ruler className="h-4 w-4 text-muted-foreground" />
              <CardTitle className="text-base">Como esta família se converte</CardTitle>
            </div>
            <CardDescription className="text-xs">
              Unidades, pesos e conversão dimensional que os produtos desta família herdam
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <div>
              <CampoLabel>Como esta família é contada?</CampoLabel>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
                <div>
                  <Label className="text-xs text-muted-foreground mb-1.5 block">Forma física</Label>
                  <Select
                    value={form.tipo_fisico}
                    onValueChange={(v) => handleField('tipo_fisico', v as TipoFisicoProduto)}
                  >
                    <SelectTrigger className="h-10 w-full">
                      <SelectValue placeholder="Selecione…" />
                    </SelectTrigger>
                    <SelectContent>
                      {TIPO_FISICO_OPTIONS.map((o) => (
                        <SelectItem key={o.value} value={o.value}>
                          {o.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div>
                  <Label className="text-xs text-muted-foreground mb-1.5 block">Controle de unidade</Label>
                  <Select
                    value={form.tipo_controle_unidade}
                    onValueChange={(v) => handleField('tipo_controle_unidade', v as TipoControleUnidade)}
                  >
                    <SelectTrigger className="h-10 w-full">
                      <SelectValue placeholder="Selecione…" />
                    </SelectTrigger>
                    <SelectContent>
                      {TIPO_CONTROLE_OPTIONS.map((o) => (
                        <SelectItem key={o.value} value={o.value}>
                          {o.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div>
                  <Label className="text-xs text-muted-foreground mb-1.5 block">Composição física</Label>
                  <Select
                    value={form.tipo_composicao_fisica}
                    onValueChange={(v) => handleField('tipo_composicao_fisica', v)}
                    disabled={!form.controla_composicao_fisica}
                  >
                    <SelectTrigger className="h-10 w-full">
                      <SelectValue placeholder="Selecione…" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="BARRA_M">Barra — comprimento em metros (tubo)</SelectItem>
                      <SelectItem value="PECA_KG">Peça/chapa — peso real em kg</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
              <div>
                <CampoLabel>Unidade de estoque</CampoLabel>
                <Input
                  className="h-10"
                  maxLength={16}
                  value={form.unidade_estoque_padrao}
                  onChange={(e) => handleField('unidade_estoque_padrao', e.target.value)}
                  placeholder="Ex.: M"
                />
              </div>
              <div>
                <CampoLabel>Unidade de venda</CampoLabel>
                <Input
                  className="h-10"
                  maxLength={16}
                  value={form.unidade_venda_padrao}
                  onChange={(e) => handleField('unidade_venda_padrao', e.target.value)}
                  placeholder="Ex.: PC"
                />
              </div>
              <div>
                <CampoLabel>Unidade de compra</CampoLabel>
                <Input
                  className="h-10"
                  maxLength={16}
                  value={form.unidade_compra_padrao}
                  onChange={(e) => handleField('unidade_compra_padrao', e.target.value)}
                  placeholder="Ex.: M"
                />
              </div>
              <div>
                <CampoLabel>Unidade fiscal</CampoLabel>
                <Input
                  className="h-10"
                  maxLength={16}
                  value={form.unidade_fiscal_padrao}
                  onChange={(e) => handleField('unidade_fiscal_padrao', e.target.value)}
                  placeholder="Ex.: M"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-x-8 gap-y-3">
              <div className="flex items-center gap-3">
                <Switch
                  id="fam-usa-conversao"
                  checked={form.usa_conversao_dimensional}
                  onCheckedChange={(v) => handleField('usa_conversao_dimensional', v)}
                />
                <Label htmlFor="fam-usa-conversao" className="cursor-pointer text-sm font-medium">
                  Converter medida em estoque
                </Label>
              </div>
              <div className="flex items-center gap-3">
                <Switch
                  id="fam-controla-composicao"
                  checked={form.controla_composicao_fisica}
                  onCheckedChange={(v) => handleField('controla_composicao_fisica', v)}
                />
                <Label htmlFor="fam-controla-composicao" className="cursor-pointer text-sm font-medium">
                  Exigir medida na conferência da NF-e
                </Label>
              </div>
            </div>
            {form.controla_composicao_fisica ? (
              <p className="text-xs text-muted-foreground">
                {form.tipo_composicao_fisica === 'PECA_KG'
                  ? 'Na conferência, informe o peso real de cada peça/chapa. O estoque base fica em KG.'
                  : 'Na conferência, informe quantidade de barras e comprimento unitário em metros. O estoque base fica em M.'}
              </p>
            ) : null}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div>
                <CampoLabel>Unidades permitidas para venda</CampoLabel>
                <div className="flex flex-wrap gap-3">
                  {UNIDADES_CATALOGO.map((u) => (
                    <label key={u} className="flex items-center gap-1.5 text-sm cursor-pointer">
                      <input
                        type="checkbox"
                        checked={form.unidades_venda_permitidas.includes(u)}
                        onChange={() =>
                          handleField(
                            'unidades_venda_permitidas',
                            toggleUnidadeLista(form.unidades_venda_permitidas, u),
                          )
                        }
                      />
                      {u}
                    </label>
                  ))}
                </div>
              </div>
              <div>
                <CampoLabel>Unidades permitidas para compra</CampoLabel>
                <div className="flex flex-wrap gap-3">
                  {UNIDADES_CATALOGO.map((u) => (
                    <label key={u} className="flex items-center gap-1.5 text-sm cursor-pointer">
                      <input
                        type="checkbox"
                        checked={form.unidades_compra_permitidas.includes(u)}
                        onChange={() =>
                          handleField(
                            'unidades_compra_permitidas',
                            toggleUnidadeLista(form.unidades_compra_permitidas, u),
                          )
                        }
                      />
                      {u}
                    </label>
                  ))}
                </div>
              </div>
            </div>

            {exibirPesos ? (
              <PainelAvancado>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
                  <div>
                    <CampoLabel>Comprimento padrão da barra (m)</CampoLabel>
                    <DecimalPtBrInput
                      className="h-10"
                      value={form.comprimento_padrao_barra_m}
                      onChange={(v) => handleField('comprimento_padrao_barra_m', v)}
                    />
                  </div>
                  <div>
                    <CampoLabel>Peso por metro (kg/m)</CampoLabel>
                    <DecimalPtBrInput
                      className="h-10"
                      value={form.peso_por_metro_kg}
                      onChange={(v) => handleField('peso_por_metro_kg', v)}
                    />
                  </div>
                  <div>
                    <CampoLabel>Peso por peça (kg)</CampoLabel>
                    <DecimalPtBrInput
                      className="h-10"
                      value={form.peso_por_peca_kg}
                      onChange={(v) => handleField('peso_por_peca_kg', v)}
                    />
                  </div>
                  <div>
                    <CampoLabel>Peso por chapa (kg)</CampoLabel>
                    <DecimalPtBrInput
                      className="h-10"
                      value={form.peso_por_chapa_kg}
                      onChange={(v) => handleField('peso_por_chapa_kg', v)}
                    />
                  </div>
                  <div>
                    <CampoLabel>Densidade do material (g/cm³)</CampoLabel>
                    <DecimalPtBrInput
                      className="h-10"
                      value={form.densidade}
                      onChange={(v) => handleField('densidade', v)}
                    />
                  </div>
                </div>
              </PainelAvancado>
            ) : null}

            <div>
              <CampoLabel>Observações da conversão</CampoLabel>
              <Textarea
                className="min-h-[72px] text-sm"
                maxLength={512}
                value={form.observacoes_conversao}
                onChange={(e) => handleField('observacoes_conversao', e.target.value)}
                placeholder="Notas internas sobre conversão, tolerâncias, fornecedor, etc."
              />
            </div>
          </CardContent>
        </Card>

        {/* ===== 6. Qualidade ===== */}
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-muted-foreground" />
              <CardTitle className="text-base">Qualidade</CardTitle>
            </div>
            <CardDescription className="text-xs">
              Requisito herdado pelos produtos desta família
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-center gap-3">
              <Switch
                id="fam-exige-certificado"
                checked={form.exige_certificado_qualidade}
                onCheckedChange={(v) => handleField('exige_certificado_qualidade', v)}
              />
              <Label htmlFor="fam-exige-certificado" className="cursor-pointer text-sm font-medium">
                Exige Certificado de Qualidade
              </Label>
            </div>
            <p className="text-xs text-muted-foreground mt-3">
              Com esta opção ligada, os produtos desta família precisam de Certificado de Qualidade (CQ) com
              corrida/lote e dados técnicos. O módulo de Qualidade usa esse requisito para saber o que
              rastreabilizar; desligado, o produto desta família não exige CQ.
            </p>
          </CardContent>
        </Card>

        {/* ===== 7. Fiscal ===== */}
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2">
              <Receipt className="h-4 w-4 text-muted-foreground" />
              <CardTitle className="text-base">Fiscal</CardTitle>
            </div>
            <CardDescription className="text-xs">
              NCM aplicado aos produtos desta família quando eles não informam um específico
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              <div className="lg:col-span-2">
                <CampoLabel>
                  NCM obrigatório (fiscal)
                  <Obrigatorio />
                </CampoLabel>
                <NcmAutocomplete
                  value={ncmOption}
                  onChange={(opt) => {
                    setNcmOption(opt);
                    handleField('ncm_padrao', opt?.id ?? null);
                  }}
                  searchNcm={(term, limit) => ncmApiService.search(term, limit)}
                />
                <p className="text-xs text-muted-foreground mt-1">
                  O produto usa este NCM quando não informa um específico. Se não encontrar resultados,
                  verifique se a lista TIPI/NCM foi importada.
                </p>
              </div>
            </div>
          </CardContent>
        </Card>

      </div>
    </FormShell>
  );
};

export default FamiliaFormPage;
