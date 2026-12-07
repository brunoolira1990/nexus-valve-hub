import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import {
  Boxes,
  ExternalLink,
  Layers,
  Loader2,
  RefreshCw,
  Ruler,
  Save,
  ShieldCheck,
  Sparkles,
  Trash2,
  Wrench,
} from 'lucide-react';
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
import { Textarea } from '@/components/ui/textarea';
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
import { NcmAutocomplete, type NcmOption } from '@/components/produtos/NcmAutocomplete';
import { ConversaoMedidasBlock } from '@/components/produtos/ConversaoMedidasBlock';
import {
  FamiliaDominioCard,
  type FamiliaDominioHandle,
  type FamiliaDominioResumo,
} from '@/components/familias/FamiliaDominioCard';
import type {
  FamiliaProduto,
  TipoControleUnidade,
  TipoDimensional,
  TipoFisicoProduto,
  TipoRegraCodigo,
} from '@/types';
import type { Material } from '@/types/material';
import {
  MENSAGEM_CODIGO_FIGURA_AUTO,
  MENSAGEM_CODIGO_FIGURA_MANUAL,
  MODO_CODIGO_FIGURA_PADRAO,
  alertaCodigoManualRepeteComplementoTemplate,
  campoCodigoFiguraVisivelNaCriacao,
  classificarDuplicidadeDescricaoFamilia,
  deveRecarregarFamiliasAposErroCodigoApi,
  extrairDuplicidadeDescricaoModeloApi,
  validarCodigoFiguraManualLocal,
  validarDescricaoBaseLocal,
  type FamiliaDuplicidadeResumo,
  type ModoCodigoFigura,
} from '@/lib/familiaCodigo';
import {
  OPCOES_CATEGORIA_FAMILIA,
  OPCOES_TIPO_REGRA,
  exemploCodigoRegraFamilia,
  flagsPorTipoRegra,
  hintTipoDimensional,
  labelsCamposObrigatorios,
  orientacaoDescricaoBaseFamilia,
  regrasCodigoCompativeisComDimensional,
  requisitosMedidasPermitidasModal,
  sugerirConfiguracaoFamilia,
  sugerirTipoRegraPorDimensional,
  tiposDimensionaisPorCategoria,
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
  modo_codigo_figura: ModoCodigoFigura;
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
  modo_codigo_figura: MODO_CODIGO_FIGURA_PADRAO,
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
  return (
    <span className="text-destructive" aria-hidden>
      {' '}
      *
    </span>
  );
}

function PainelAvancado({ children }: { children: React.ReactNode }) {
  return (
    <div className="space-y-5 rounded-md border border-border bg-muted/30 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="neutral" className="text-[10px] uppercase tracking-wide">
          Configuração avançada
        </Badge>
        <p className="text-xs text-muted-foreground">
          Opções complementares para cenários específicos de código e descrição.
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

function PreviaMoldeBox({
  previa,
  analise,
  testId,
  compacto = false,
}: {
  previa: string;
  analise: ReturnType<typeof analisarLimiteDescricaoXProd>;
  testId: string;
  compacto?: boolean;
}) {
  if (!previa) return null;
  return (
    <div
      data-testid={testId}
      className="rounded-md border border-border bg-muted/30 px-3.5 py-2.5 space-y-1"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-medium text-muted-foreground">
          Prévia do molde da descrição (atributos fixos + normalização)
        </span>
        <span
          className={
            analise.nivel === 'bloqueio'
              ? 'text-xs font-mono font-semibold text-destructive'
              : analise.nivel === 'aviso'
                ? 'text-xs font-mono font-semibold text-amber-700 dark:text-amber-300'
                : 'text-xs font-mono text-muted-foreground'
          }
        >
          {analise.contagem}
        </span>
      </div>
      <p className="font-mono text-xs text-foreground break-words">{previa}</p>
      {!compacto && (
        <p className="text-[11px] text-muted-foreground">
          Placeholders opcionais no molde: [TIPO_PECA], [MATERIAL], [PRESSAO], [NORMA], [CONEXAO],
          [ROSCA], [SCHEDULE], [SCH1], [SCH2], [P1] X [P2].
        </p>
      )}
      {analise.mensagem && (
        <p
          className={
            analise.nivel === 'bloqueio'
              ? 'text-xs font-medium text-destructive'
              : 'text-xs text-amber-700 dark:text-amber-300'
          }
        >
          {analise.mensagem}
        </p>
      )}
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
  const [erroCodigoFigura, setErroCodigoFigura] = useState<string | null>(null);
  const [duplicidadeApiExistente, setDuplicidadeApiExistente] =
    useState<FamiliaDuplicidadeResumo | null>(null);
  const [modeloConfirmado, setModeloConfirmado] = useState(isEdit);
  const [familiasCatalogo, setFamiliasCatalogo] = useState<FamiliaProduto[]>([]);
  const [materiais, setMateriais] = useState<Material[]>([]);
  const [ncmOption, setNcmOption] = useState<NcmOption | null>(null);
  const [dominio, setResumoDominio] = useState<FamiliaDominioResumo>({
    carregado: false,
    salvando: false,
    roscas: 0,
    schedules: 0,
    polegadas: 0,
  });
  const [previaPropagacao, setPreviaPropagacao] = useState<PropagacaoDescricaoResponse | null>(
    null,
  );
  const [carregandoPropagacao, setCarregandoPropagacao] = useState(false);
  const [aplicandoPropagacao, setAplicandoPropagacao] = useState(false);
  const [erroPropagacao, setErroPropagacao] = useState<string | null>(null);

  const dominioRef = useRef<FamiliaDominioHandle | null>(null);
  const reportarErro = useCallback((mensagem: string | null) => setErro(mensagem), []);

  const recarregarCatalogoFamilias = useCallback(async () => {
    if (typeof familiasProdutoService.getAll !== 'function') return;
    try {
      const rows = await familiasProdutoService.getAll();
      setFamiliasCatalogo(Array.isArray(rows) ? rows : []);
    } catch {
      setFamiliasCatalogo([]);
    }
  }, []);

  useEffect(() => {
    void recarregarCatalogoFamilias();
  }, [recarregarCatalogoFamilias]);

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
    if (!familiaId) {
      setModeloConfirmado(false);
      return;
    }
    let ativo = true;
    setCarregando(true);
    setModeloConfirmado(true);
    familiasProdutoService
      .getById(familiaId)
      .then((fam) => {
        if (!ativo) return;
        setForm({
          modo_codigo_figura: MODO_CODIGO_FIGURA_PADRAO,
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

  const limparDuplicidadeDescricao = () => {
    setDuplicidadeApiExistente(null);
  };

  const handleCategoriaChange = (categoria: CategoriaProdutoSugestao) => {
    limparDuplicidadeDescricao();
    setModeloConfirmado(true);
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
        tipo_regra_codigo:
          prev.categoria_produto === 'MANUAL_FABRICANTE'
            ? sugerirTipoRegraPorDimensional(tipo)
            : prev.tipo_regra_codigo,
      };
    });
  };

  const handleTipoDimensionalChange = (tipo: TipoDimensional) => {
    limparDuplicidadeDescricao();
    setModeloConfirmado(true);
    setForm((prev) => ({
      ...prev,
      tipo_dimensional: tipo,
      tipo_regra_codigo: sugerirTipoRegraPorDimensional(tipo),
    }));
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
    limparDuplicidadeDescricao();
    setModeloConfirmado(true);
    setForm((prev) => ({
      ...prev,
      categoria_produto: sugestao.categoria_produto,
      tipo_dimensional: sugestao.tipo_dimensional,
      tipo_regra_codigo: sugestao.tipo_regra_codigo,
    }));
    if (sugestao.observacao) toast.info(sugestao.observacao);
    else toast.success('Configuração sugerida. Revise antes de salvar.');
  };

  const sugestaoAuto = useMemo(
    () => sugerirConfiguracaoFamilia(form.descricao_base),
    [form.descricao_base],
  );

  const classificacaoDupDescricao = useMemo(
    () =>
      classificarDuplicidadeDescricaoFamilia({
        descricaoBase: form.descricao_base,
        tipoRegraFormulario: form.tipo_regra_codigo,
        tipoRegraSugerido: sugestaoAuto.tipo_regra_codigo,
        modeloConfirmado: modeloConfirmado || isEdit,
        familias: familiasCatalogo,
        editingId: familiaId ?? null,
      }),
    [
      form.descricao_base,
      form.tipo_regra_codigo,
      sugestaoAuto.tipo_regra_codigo,
      modeloConfirmado,
      isEdit,
      familiasCatalogo,
      familiaId,
    ],
  );

  const codigoFiguraNorm = (form.codigo_figura || '').trim().toLowerCase();
  const familiaCodigoDuplicada = useMemo(() => {
    if (isEdit || form.modo_codigo_figura !== 'MANUAL' || !codigoFiguraNorm) return null;
    return (
      familiasCatalogo.find(
        (x) => x.codigo_figura.trim().toLowerCase() === codigoFiguraNorm,
      ) ?? null
    );
  }, [isEdit, form.modo_codigo_figura, codigoFiguraNorm, familiasCatalogo]);

  const alertaOdManualCriacao = useMemo(() => {
    if (isEdit) return null;
    return alertaCodigoManualRepeteComplementoTemplate(
      form.modo_codigo_figura,
      form.codigo_figura,
      form.tipo_regra_codigo,
    );
  }, [isEdit, form.modo_codigo_figura, form.codigo_figura, form.tipo_regra_codigo]);

  const flagsRegraAtual = flagsPorTipoRegra(form.tipo_regra_codigo);
  const requisitosEfetivos = requisitosMedidasPermitidasModal(
    form.tipo_dimensional,
    form.tipo_regra_codigo,
  );
  const regraUsaDominio =
    requisitosEfetivos.usa_rosca_conexao ||
    requisitosEfetivos.usa_schedule ||
    requisitosEfetivos.usa_polegada_principal ||
    requisitosEfetivos.usa_polegada_secundaria;
  const dominioVazio =
    dominio.carregado && dominio.roscas === 0 && dominio.schedules === 0 && dominio.polegadas === 0;

  const handleSubmit = async () => {
    setErro(null);
    setErroCodigoFigura(null);
    setDuplicidadeApiExistente(null);

    const erroDescricao = validarDescricaoBaseLocal(form.descricao_base);
    if (erroDescricao) {
      setErro(erroDescricao);
      return;
    }
    if (!isEdit && classificacaoDupDescricao.tipo === 'exata') {
      setErro(classificacaoDupDescricao.mensagem);
      setDuplicidadeApiExistente(classificacaoDupDescricao.existente);
      return;
    }
    if (!isEdit) {
      const errCod = validarCodigoFiguraManualLocal(form.modo_codigo_figura, form.codigo_figura);
      if (errCod) {
        setErroCodigoFigura(errCod);
        setErro(errCod);
        return;
      }
      if (form.modo_codigo_figura === 'MANUAL' && familiaCodigoDuplicada) {
        const msgDup = `Já existe uma Família/Figura com este código (${familiaCodigoDuplicada.codigo_figura}).`;
        setErroCodigoFigura(msgDup);
        setErro(msgDup);
        return;
      }
    }
    if (form.ncm_padrao == null) {
      setErro('NCM é obrigatório para esta família.');
      return;
    }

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
          toast.error(
            'A família foi atualizada, mas as medidas de atalho não foram salvas. Tente salvar de novo.',
          );
          return;
        }
        if (regraUsaDominio && dominioVazio) {
          toast.warning(
            'Família salva sem padrões de medidas marcados — o cadastro de produto continua livre, mas sem atalhos pré-definidos.',
          );
        }
        toast.success('Família atualizada com sucesso.');
        navigate('/familias');
      } else {
        const createPayload: Partial<FamiliaProduto> & { modo_codigo: ModoCodigoFigura } = {
          modo_codigo: form.modo_codigo_figura,
          ...payload,
        };
        if (form.modo_codigo_figura === 'MANUAL') {
          createPayload.codigo_figura = form.codigo_figura.trim();
        }
        const created = await familiasProdutoService.create(createPayload);
        toast.success(
          `Família ${created.codigo_figura || ''} criada com sucesso. Agora você pode definir padrões/atalhos de medidas.`,
        );
        navigate(`/familias/${created.id}/editar`, { replace: true });
      }
    } catch (e) {
      const errObj = e as { response?: { status?: number; data?: Record<string, unknown> } };
      const status = errObj.response?.status;
      const data = errObj.response?.data;
      if (status === 400 && data && typeof data === 'object') {
        const dup = extrairDuplicidadeDescricaoModeloApi(data);
        if (dup) {
          setErro(dup.mensagem);
          setDuplicidadeApiExistente(dup.existente);
          toast.error(dup.mensagem);
          return;
        }
        const codErr = (data as Record<string, unknown>).codigo_figura;
        if (codErr != null) {
          const msgCod = Array.isArray(codErr) ? String(codErr[0]) : String(codErr);
          setErroCodigoFigura(msgCod);
          setErro(msgCod);
          toast.error(msgCod);
          if (deveRecarregarFamiliasAposErroCodigoApi(msgCod)) {
            void recarregarCatalogoFamilias();
          }
          return;
        }
      }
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
      const msg = apiErrorMessage(e, {
        fallback: 'Não foi possível calcular a prévia das descrições.',
      });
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
          ? `${res.atualizados} SKU(s) tiveram descrição/complemento atualizados.`
          : 'Nenhum SKU precisava de atualização.',
      );
      const atualizada = await familiasProdutoService.propagarDescricoes(familiaId, false);
      setPreviaPropagacao(atualizada);
    } catch (e) {
      const msg = apiErrorMessage(e, {
        fallback: 'Não foi possível atualizar as descrições dos SKUs.',
      });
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

  const duplicidadeExibida =
    duplicidadeApiExistente && classificacaoDupDescricao.tipo !== 'exata'
      ? {
          tipo: 'exata' as const,
          existente: duplicidadeApiExistente,
          mensagem:
            erro ||
            `Já existe a Família/Figura ${duplicidadeApiExistente.codigo_figura} com o mesmo modelo de formação.`,
        }
      : classificacaoDupDescricao;

  const titulo = isEdit
    ? `${form.codigo_figura} — ${form.descricao_base}`
    : form.descricao_base.trim() || 'Nova família';

  return (
    <FormShell
      titulo={titulo}
      meta={
        <Badge variant={form.ativo ? 'success' : 'neutral'}>
          {form.ativo ? 'Ativa' : 'Inativa'}
        </Badge>
      }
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
        {/* ===== 1. Identificação e Fiscal Base ===== */}
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2">
              <Layers className="h-4 w-4 text-muted-foreground" />
              <CardTitle className="text-base">Identificação</CardTitle>
            </div>
            <CardDescription className="text-xs">
              Nome base, código/figura, NCM obrigatório e material principal desta família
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
                  className={`h-10${
                    duplicidadeExibida.tipo === 'exata' ? ' border-destructive' : ''
                  }`}
                  value={form.descricao_base}
                  onChange={(e) => {
                    limparDuplicidadeDescricao();
                    handleField('descricao_base', e.target.value);
                  }}
                  placeholder={
                    form.tipo_dimensional === 'MANOMETRO'
                      ? 'Ex.: MANOMETRO TOTAL INOX 304 CAIXA SECA'
                      : 'Ex.: Válvula de esfera inox 316L 2"'
                  }
                />
                {orientacaoDescricaoBaseFamilia(form.tipo_dimensional) && (
                  <p className="text-xs text-muted-foreground mt-1">
                    {orientacaoDescricaoBaseFamilia(form.tipo_dimensional)}
                  </p>
                )}

                {duplicidadeExibida.tipo !== 'nenhuma' && (
                  <div
                    role={duplicidadeExibida.tipo === 'exata' ? 'alert' : 'status'}
                    data-testid="familia-duplicidade-alerta"
                    className={
                      duplicidadeExibida.tipo === 'exata'
                        ? 'mt-2 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-xs text-destructive space-y-1.5'
                        : 'mt-2 rounded-md border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-900 dark:text-amber-200 space-y-1.5'
                    }
                  >
                    <p>{duplicidadeExibida.mensagem}</p>
                    <Link
                      to={`/familias/${duplicidadeExibida.existente.id}/editar`}
                      className="inline-flex items-center gap-1 font-medium underline underline-offset-2 hover:opacity-80"
                    >
                      Abrir família existente ({duplicidadeExibida.existente.codigo_figura})
                      <ExternalLink className="h-3 w-3" />
                    </Link>
                  </div>
                )}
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
                <div className="space-y-2">
                  <CampoLabel>Código / figura</CampoLabel>
                  <div className="flex flex-wrap gap-4">
                    <label className="inline-flex items-center gap-1.5 text-xs cursor-pointer">
                      <input
                        type="radio"
                        name="modo_codigo_figura"
                        checked={form.modo_codigo_figura === 'AUTOMATICO'}
                        onChange={() => {
                          setErroCodigoFigura(null);
                          setForm((prev) => ({
                            ...prev,
                            modo_codigo_figura: 'AUTOMATICO',
                            codigo_figura: '',
                          }));
                        }}
                      />
                      Automático
                    </label>
                    <label className="inline-flex items-center gap-1.5 text-xs cursor-pointer">
                      <input
                        type="radio"
                        name="modo_codigo_figura"
                        checked={form.modo_codigo_figura === 'MANUAL'}
                        onChange={() => {
                          setErroCodigoFigura(null);
                          handleField('modo_codigo_figura', 'MANUAL');
                        }}
                      />
                      Informar manualmente
                    </label>
                  </div>
                  {campoCodigoFiguraVisivelNaCriacao(form.modo_codigo_figura) ? (
                    <div className="space-y-1">
                      <Input
                        className={`h-10 font-mono${erroCodigoFigura || familiaCodigoDuplicada ? ' border-destructive' : ''}`}
                        maxLength={32}
                        value={form.codigo_figura}
                        onChange={(e) => {
                          setErroCodigoFigura(null);
                          handleField('codigo_figura', e.target.value);
                        }}
                        placeholder="Ex.: 0023OD ou FLEG01"
                      />
                      {erroCodigoFigura && (
                        <p className="text-xs text-destructive" role="alert">
                          {erroCodigoFigura}
                        </p>
                      )}
                      {familiaCodigoDuplicada && (
                        <div className="rounded-md border border-amber-500/40 bg-amber-500/10 px-2.5 py-1.5 text-xs text-amber-900 dark:text-amber-200 space-y-1">
                          <p>
                            Código já cadastrado:{' '}
                            <strong className="font-mono">
                              {familiaCodigoDuplicada.codigo_figura}
                            </strong>{' '}
                            — {familiaCodigoDuplicada.descricao_base}
                          </p>
                          <Link
                            to={`/familias/${familiaCodigoDuplicada.id}/editar`}
                            className="inline-flex items-center gap-1 font-medium underline underline-offset-2"
                          >
                            Abrir família existente
                            <ExternalLink className="h-3 w-3" />
                          </Link>
                        </div>
                      )}
                      <p className="text-[11px] text-muted-foreground">
                        {MENSAGEM_CODIGO_FIGURA_MANUAL}
                      </p>
                      {alertaOdManualCriacao && (
                        <p className="text-xs text-amber-800 dark:text-amber-200" role="status">
                          {alertaOdManualCriacao}
                        </p>
                      )}
                    </div>
                  ) : (
                    <div className="h-10 rounded-md border border-input bg-muted/40 px-3 py-2 text-xs text-muted-foreground flex items-center">
                      {MENSAGEM_CODIGO_FIGURA_AUTO}
                    </div>
                  )}
                </div>
              )}

              <div className="lg:col-span-2" data-testid="familia-ncm-destaque">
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
                  Aplicado automaticamente aos produtos desta família quando não houver override
                  específico.
                </p>
              </div>

              <div className="space-y-4">
                <div>
                  <CampoLabel>Material base</CampoLabel>
                  <Select
                    value={form.material_base_ref?.toString() ?? SEM_MATERIAL}
                    onValueChange={handleMaterialChange}
                  >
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

                <div className="flex items-center gap-3">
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
            </div>

            <PreviaMoldeBox
              previa={previaMoldeBase}
              analise={analiseMoldeBase}
              testId="familia-molde-preview"
            />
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
                <p className="text-xs text-muted-foreground mt-1">
                  {hintTipoDimensional(form.tipo_dimensional)}
                </p>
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
                      onValueChange={(v) => {
                        limparDuplicidadeDescricao();
                        setModeloConfirmado(true);
                        handleField('tipo_regra_codigo', v as TipoRegraCodigo);
                      }}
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
                <span className="text-[11px] text-muted-foreground mr-1">
                  Campos exigidos no SKU:
                </span>
                {labelsCamposObrigatorios(
                  flagsRegraAtual,
                  form.tipo_dimensional,
                  form.tipo_regra_codigo,
                ).map((lbl) => (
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
                    onChange={(e) =>
                      handleField('separador_base_medidas', e.target.value.slice(-1) || '.')
                    }
                  />
                  <p className="text-xs text-muted-foreground mt-1">
                    Em UNDERSCORE_POLEGADA o código usa &quot;_&quot; fixo; o separador acima afeta
                    as demais regras.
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
          <CardContent className="space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              <div>
                <CampoLabel>Tipo de peça</CampoLabel>
                <Select
                  value={form.tipo_peca || SEM_MATERIAL}
                  onValueChange={(v) => handleField('tipo_peca', v === SEM_MATERIAL ? '' : v)}
                >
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
                  onValueChange={(v) =>
                    handleField('material_vedacao', v === SEM_MATERIAL ? '' : v)
                  }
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
                  maxLength={128}
                  value={form.norma_base}
                  onChange={(e) => handleField('norma_base', e.target.value)}
                  placeholder="Ex.: ANSI B16.34"
                />
              </div>
              <div>
                <CampoLabel>Pressão nominal</CampoLabel>
                <Input
                  className="h-10"
                  maxLength={64}
                  value={form.pressao_base}
                  onChange={(e) => handleField('pressao_base', e.target.value)}
                  placeholder="Ex.: 150 lbs"
                />
              </div>
              <div>
                <CampoLabel>Conexão</CampoLabel>
                <Input
                  className="h-10"
                  maxLength={128}
                  value={form.conexao_base}
                  onChange={(e) => handleField('conexao_base', e.target.value)}
                  placeholder="Ex.: BW X SW ou Solda BW"
                />
              </div>
            </div>

            <PreviaMoldeBox
              previa={previaMoldeBase}
              analise={analiseMoldeBase}
              testId="familia-molde-preview-classificacao"
              compacto
            />

            <PainelAvancado>
              <div>
                <div className="flex items-center justify-between gap-2">
                  <CampoLabel>
                    Complemento técnico opcional (infAdProd — fora do &lt;xProd&gt;)
                  </CampoLabel>
                  <span className="text-xs font-mono text-muted-foreground">
                    {form.complemento_descricao_padrao.trim().length}/
                    {LIMITE_COMPLEMENTO_INF_AD_PROD}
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
                  Recurso auxiliar para informações excedentes fora do &lt;xProd&gt; (destino
                  infAdProd). A montagem do código e da descrição segue exclusivamente a regra do
                  código.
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
                Salvar a família nunca altera SKUs automaticamente. Clique acima para gerar a prévia
                de divergências (descrição e complemento técnico infAdProd) e confirmar a atualização em lote.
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
                        SKUs analisados:{' '}
                        <strong className="text-foreground">{previaPropagacao.total_skus}</strong>
                      </span>
                      <span>·</span>
                      <span>
                        Divergentes:{' '}
                        <strong className="text-foreground">
                          {previaPropagacao.total_divergentes}
                        </strong>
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
                        Todos os {previaPropagacao.total_skus} SKU(s) desta família já estão
                        alinhados ao molde atual.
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
                            {previaPropagacao.divergentes.map((item) => {
                              const compAtual = (item.complemento_atual || '').trim();
                              const compSug = (item.complemento_sugerido || '').trim();
                              const mostraComp = Boolean(
                                item.diverge_complemento || (compSug && compSug !== compAtual),
                              );
                              return (
                                <tr key={item.produto_id} className="align-top">
                                  <td className="px-3 py-2 font-mono font-medium whitespace-nowrap">
                                    {item.sku || `#${item.produto_id}`}
                                  </td>
                                  <td className="px-3 py-2 text-muted-foreground">
                                    <div>{item.descricao_atual || '—'}</div>
                                    {mostraComp && (
                                      <p className="mt-1 text-[11px] text-muted-foreground/90">
                                        <span className="font-medium">Complemento (infAdProd):</span>{' '}
                                        {compAtual || '—'}
                                      </p>
                                    )}
                                  </td>
                                  <td className="px-3 py-2 font-medium text-foreground">
                                    <div>{item.descricao_sugerida}</div>
                                    {mostraComp && (
                                      <p className="mt-1 text-[11px] font-normal text-primary">
                                        <span className="font-medium">Complemento (infAdProd):</span>{' '}
                                        {compSug}{' '}
                                        <span className="font-mono text-[10px] text-muted-foreground">
                                          ({compSug.length}/500)
                                        </span>
                                      </p>
                                    )}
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
                              );
                            })}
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

        {/* ===== 4. Domínio (padrões e atalhos) ===== */}
        {isEdit && familiaId ? (
          <>
            {regraUsaDominio && dominioVazio ? (
              <MensagemAviso>
                A regra do código desta família usa rosca, espessura (schedule) ou medida. Nenhuma
                opção padrão está marcada abaixo — o cadastro do produto continua livre, mas marcar
                opções aqui define padrões e atalhos para o operador.
              </MensagemAviso>
            ) : null}
            <FamiliaDominioCard
              ref={dominioRef}
              familiaId={familiaId}
              tipoRegraCodigo={form.tipo_regra_codigo}
              tipoDimensional={form.tipo_dimensional}
              onResumoChange={setResumoDominio}
              onErroChange={reportarErro}
            />
          </>
        ) : (
          <p className="text-xs text-muted-foreground">
            Salve esta família para liberar o card &ldquo;Medidas, roscas e espessuras desta
            família&rdquo;, onde você define os padrões e atalhos para o cadastro do produto.
          </p>
        )}

        {/* ===== 5. Como esta família se converte (reutiliza ConversaoMedidasBlock) ===== */}
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2">
              <Ruler className="h-4 w-4 text-muted-foreground" />
              <CardTitle className="text-base">Como esta família se converte</CardTitle>
            </div>
            <CardDescription className="text-xs">
              Unidades comerciais, composição física, fatores e prévia de conversão herdados pelos
              produtos desta família
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ConversaoMedidasBlock
              ocultarHerancaPadrao
              ocultarCabecalho
              usaConversao={form.usa_conversao_dimensional}
              onUsaConversaoChange={(v) => handleField('usa_conversao_dimensional', v)}
              controlaComposicaoFisica={form.controla_composicao_fisica}
              onControlaComposicaoFisicaChange={(v) =>
                setForm((prev) => ({
                  ...prev,
                  controla_composicao_fisica: v,
                  usa_conversao_dimensional:
                    v && (prev.tipo_composicao_fisica || 'BARRA_M') === 'BARRA_M'
                      ? true
                      : prev.usa_conversao_dimensional,
                  unidade_estoque_padrao: v
                    ? (prev.tipo_composicao_fisica || 'BARRA_M') === 'PECA_KG'
                      ? 'KG'
                      : 'M'
                    : prev.unidade_estoque_padrao,
                }))
              }
              tipoComposicaoFisica={form.tipo_composicao_fisica || 'BARRA_M'}
              onTipoComposicaoFisicaChange={(v) =>
                setForm((prev) => ({
                  ...prev,
                  tipo_composicao_fisica: v,
                  unidade_estoque_padrao: prev.controla_composicao_fisica
                    ? v === 'PECA_KG'
                      ? 'KG'
                      : 'M'
                    : prev.unidade_estoque_padrao,
                  usa_conversao_dimensional:
                    prev.controla_composicao_fisica && v === 'BARRA_M'
                      ? true
                      : prev.usa_conversao_dimensional,
                }))
              }
              tipoFisicoEfetivo={form.tipo_fisico || 'PECA'}
              tipoFisicoProduto={form.tipo_fisico}
              onTipoFisicoProdutoChange={(v) =>
                handleField('tipo_fisico', (v || 'PECA') as TipoFisicoProduto)
              }
              tipoControleProduto={form.tipo_controle_unidade}
              onTipoControleProdutoChange={(v) =>
                handleField('tipo_controle_unidade', (v || 'PECA') as TipoControleUnidade)
              }
              unidadeEstoque={form.unidade_estoque_padrao}
              onUnidadeEstoqueChange={(v) => handleField('unidade_estoque_padrao', v)}
              unidadeVenda={form.unidade_venda_padrao}
              onUnidadeVendaChange={(v) => handleField('unidade_venda_padrao', v)}
              unidadeCompra={form.unidade_compra_padrao}
              onUnidadeCompraChange={(v) => handleField('unidade_compra_padrao', v)}
              unidadeFiscal={form.unidade_fiscal_padrao}
              onUnidadeFiscalChange={(v) => handleField('unidade_fiscal_padrao', v)}
              unidadesVenda={form.unidades_venda_permitidas}
              onUnidadesVendaChange={(list) => handleField('unidades_venda_permitidas', list)}
              unidadesCompra={form.unidades_compra_permitidas}
              onUnidadesCompraChange={(list) => handleField('unidades_compra_permitidas', list)}
              comprimentoBarra={form.comprimento_padrao_barra_m}
              onComprimentoBarraChange={(v) => handleField('comprimento_padrao_barra_m', v)}
              pesoMetro={form.peso_por_metro_kg}
              onPesoMetroChange={(v) => handleField('peso_por_metro_kg', v)}
              pesoPeca={form.peso_por_peca_kg}
              onPesoPecaChange={(v) => handleField('peso_por_peca_kg', v)}
              pesoChapa={form.peso_por_chapa_kg}
              onPesoChapaChange={(v) => handleField('peso_por_chapa_kg', v)}
              densidade={form.densidade}
              onDensidadeChange={(v) => handleField('densidade', v)}
              observacoes={form.observacoes_conversao}
              onObservacoesChange={(v) => handleField('observacoes_conversao', v)}
              rotulos={{ limparUnidades: 'Limpar seleção' }}
            />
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
              <Label
                htmlFor="fam-exige-certificado"
                className="cursor-pointer text-sm font-medium"
              >
                Exige Certificado de Qualidade
              </Label>
            </div>
            <p className="text-xs text-muted-foreground mt-3">
              Com esta opção ligada, os produtos desta família precisam de Certificado de Qualidade
              (CQ) com corrida/lote e dados técnicos. O módulo de Qualidade usa esse requisito para
              saber o que rastreabilizar; desligado, o produto desta família não exige CQ.
            </p>
          </CardContent>
        </Card>
      </div>
    </FormShell>
  );
};

export default FamiliaFormPage;
