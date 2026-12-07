import { useCallback, useEffect, useRef, useState } from 'react';
import { produtosService } from '@/services/api/produtos';
import { familiasProdutoService } from '@/services/api/produtos';
import { familiaDaFicha } from '@/types';
import type { Produto, FamiliaProduto, ModoCodigoProduto, TipoRegraCodigo, TipoDimensional, TipoFisicoProduto, TipoControleUnidade, RequisitosProdutoDimensionais } from '@/types';
import type { Material } from '@/types/material';
import type { ProdutoFormState, ProdutoFichaTab } from '../types';
import type { CampoFormProdutoInvalido } from '../lib/erroCampo';
import { produtoParaFormState } from '../lib/produtoParaForm';
import { apiErrorMessage } from '@/services/api/config';
import {
  getFamReq,
  getLabelCampoEspessuraOuMenor,
  getLabelCampoOdPrincipal,
  getUsaDimensoesMateriais,
} from '../lib/familiaDerivations';
import {
  aplicarHerancaFamiliaProduto as aplicarHerancaLib,
  familiaEhManualFabricante as familiaEhManualFabricanteLib,
} from '../lib/herancaFamilia';
import type { CampoHerancaVisivel } from '../lib/herancaFamilia';
import {
  codigoProdutoIgual as codigoProdutoIgualLib,
  genCodigoLegadoPreview,
} from '../lib/codigoPreview';

// --- Utilitários copiados de ProdutoList.tsx (não exportados) ---

const emptyForm = (): ProdutoFormState => ({
  modo_codigo: 'INTERNO',
  familia_id: null,
  rosca_conexao_id: null,
  schedule_ref_id: null,
  schedule_secundario_ref_id: null,
  polegada_principal_ref_id: null,
  polegada_secundaria_ref_id: null,
  figura: '',
  sufixo: '',
  schedule: '',
  polegada_principal: '',
  polegada_secundaria: '',
  descricao: '',
  complemento_descricao: '',
  // Material vem da FK material_ref; a string legada é só o espelhamento do nome,
  // gravado pelo onChange do dropdown. Vazio é vazio — sem default fabricado.
  material: '',
  material_ref: null,
  tipo_peca: '',
  pressao_nominal: '',
  norma: '',
  conexao: '',
  ncm: '',
  unidade: '',
  ncm_especifico: '',
  unidade_especifica: '',
  tipo_controle_unidade: '',
  tipo_fisico: '',
  unidade_estoque: '',
  unidade_venda_padrao: '',
  unidade_compra_padrao: '',
  unidade_fiscal: '',
  unidades_venda_permitidas: [],
  unidades_compra_permitidas: [],
  observacoes_conversao: '',
  comprimento_padrao_barra_m: null,
  peso_por_metro_kg: null,
  peso_por_peca_kg: null,
  peso_por_chapa_kg: null,
  densidade: null,
  usa_conversao_dimensional: false,
  controla_composicao_fisica: false,
  exige_certificado_qualidade: false,
  tipo_composicao_fisica: 'BARRA_M' as 'BARRA_M' | 'PECA_KG',
  preco_custo: 0,
  preco_venda: 0,
  estoque_minimo: 0,
  codigo_completo: '',
  od_mm: null,
  diametro_interno_mm: null,
  espessura_mm: null,
  comprimento_mm: null,
  diametro_mostrador_mm: null,
  escala: '',
  unidade_escala: '',
  fluido: '',
  dim_espessura_mm: null,
  dim_largura_mm: null,
  dim_comprimento_mm: null,
  dim_altura_mm: null,
  dim_furo_mm: null,
  dim_aba_mm: null,
  dim_aba_polegada_ref: null,
  dim_espessura_polegada_ref: null,
  dimensao_codigo: '',
  dimensao_descricao: '',
  dimensoes_json: {},
});

// Fonte única: ../lib/herancaFamilia (delegações finas para não duplicar lógica).
const familiaEhManualFabricante = familiaEhManualFabricanteLib;
const aplicarHerancaFamiliaProduto = aplicarHerancaLib;

function coletarMensagensErroCodigo(err: unknown): string {
  const ax = err as { response?: { data?: { non_field_errors?: unknown; codigo_completo?: unknown; detail?: unknown } } };
  const msgs: string[] = [];
  const nfe = ax.response?.data?.non_field_errors;
  if (Array.isArray(nfe)) msgs.push(...nfe.map(String));
  const cc = ax.response?.data?.codigo_completo;
  if (typeof cc === 'string') msgs.push(cc);
  if (Array.isArray(cc)) msgs.push(...cc.map(String));
  return msgs.join(' ');
}

function isErroCodigoDuplicado(err: unknown): boolean {
  const msg = coletarMensagensErroCodigo(err);
  return /j[aá]\s+(existe|cadastrad)|duplicad/i.test(msg);
}

function extractCodigoDuplicado(err: unknown): string | null {
  const msg = coletarMensagensErroCodigo(err);
  if (!/j[aá]\s+(existe|cadastrad)|duplicad/i.test(msg)) return null;
  const m =
    msg.match(/c[oó]digo\s+"([^"]+)"/i) ||
    msg.match(/c[oó]digo\s+([A-Z0-9._-]+)/i) ||
    msg.match(/["']([A-Z0-9._-]+)["']/i);
  return m?.[1]?.trim() || null;
}

// Fonte única: ../lib/codigoPreview
const codigoProdutoIgual = codigoProdutoIgualLib;

interface UseProdutoFormReturn {
  form: ProdutoFormState;
  setForm: React.Dispatch<React.SetStateAction<ProdutoFormState>>;
  salvando: boolean;
  erro: string | null;
  preview: {
    codigo?: string;
    descricao?: string;
    complementoSugerido?: string;
    descricaoTamanho?: number;
    descricaoLimite?: number;
    descricaoContagem?: string;
    descricaoStatus?: 'ok' | 'aviso' | 'bloqueio';
    descricaoAlerta?: string;
    ncm?: string;
    mensagem?: string;
  };
  carregando: boolean;
  salvar: () => Promise<{
    sucesso: boolean;
    id?: number;
    aba?: ProdutoFichaTab;
    campo?: CampoFormProdutoInvalido;
    erro?: string;
  }>;
  limpar: () => void;
  familiaSelecionada: FamiliaProduto | null;
  famReq: RequisitosProdutoDimensionais | null;
  editing: Produto | null;
  duplicateCodigo: string | null;
  duplicateProdutoId: number | null;
  setDuplicateCodigo: React.Dispatch<React.SetStateAction<string | null>>;
  setDuplicateProdutoId: React.Dispatch<React.SetStateAction<number | null>>;
  setModoCodigo: (modo: ModoCodigoProduto) => void;
  /** Campos técnicos preenchidos pela última herança aplicada da família. */
  herdouFamilia: CampoHerancaVisivel[];
  /** Zera o campo herdado para o usuário digitar um override próprio. */
  limparHerdadoCampo: (campo: CampoHerancaVisivel) => void;
}

export function useProdutoForm(
  id?: number,
  familias: FamiliaProduto[] = [],
  onSaveSuccess?: () => void,
  materiais: Material[] = []
): UseProdutoFormReturn {
  const [form, setForm] = useState<ProdutoFormState>(emptyForm());
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(false);
  const [previewCodigo, setPreviewCodigo] = useState('');
  const [previewDesc, setPreviewDesc] = useState('');
  const [previewComp, setPreviewComp] = useState('');
  const [previewDescTamanho, setPreviewDescTamanho] = useState(0);
  const [previewDescLimite, setPreviewDescLimite] = useState(120);
  const [previewDescContagem, setPreviewDescContagem] = useState('0/120');
  const [previewDescStatus, setPreviewDescStatus] = useState<'ok' | 'aviso' | 'bloqueio'>('ok');
  const [previewDescAlerta, setPreviewDescAlerta] = useState('');
  const [previewNcm, setPreviewNcm] = useState('');
  const [previewMsg, setPreviewMsg] = useState('');
  const [editing, setEditing] = useState<Produto | null>(null);
  const [duplicateCodigo, setDuplicateCodigo] = useState<string | null>(null);
  const [duplicateProdutoId, setDuplicateProdutoId] = useState<number | null>(null);
  const previewRequestSeqRef = useRef(0);
  const duplicateRequestSeqRef = useRef(0);
  const lastAutoDescRef = useRef('');
  const lastAutoCompRef = useRef('');
  const [herdouFamilia, setHerdouFamilia] = useState<CampoHerancaVisivel[]>([]);

  // Espelho do form para o efeito de herança, que não pode listar `form` nas
  // deps (re-aplicaria a herança a cada tecla digitada).
  const formRef = useRef(form);
  useEffect(() => {
    formRef.current = form;
  }, [form]);

  const familiaSelecionada =
    familias.find((f) => f.id === form.familia_id) ??
    (editing && form.familia_id != null && form.familia_id === editing.familia_id
      ? familiaDaFicha(editing.familia_detalhes)
      : null);
  const famReq = getFamReq(familiaSelecionada);

  // Carregar produto se id fornecido (com cancelamento contra race condition em troca de rota)
  useEffect(() => {
    let ativo = true;
    lastAutoDescRef.current = '';
    lastAutoCompRef.current = '';
    if (!id) {
      setForm(emptyForm());
      setEditing(null);
      setCarregando(false);
      return () => {
        ativo = false;
      };
    }
    setCarregando(true);
    produtosService
      .getById(id)
      .then((produto) => {
        if (!ativo) return;
        setForm(produtoParaFormState(produto));
        setEditing(produto);
      })
      .catch((e) => {
        if (!ativo) return;
        setErro(apiErrorMessage(e, { fallback: 'Não foi possível carregar o produto.' }));
      })
      .finally(() => {
        if (ativo) setCarregando(false);
      });
    return () => {
      ativo = false;
    };
  }, [id]);

  // Aplicar herança da família quando muda modo_codigo ou familia_id
  useEffect(() => {
    if (!familiaSelecionada) {
      setHerdouFamilia([]);
      return;
    }
    const modo = (form.modo_codigo || 'LEGADO') as ModoCodigoProduto;
    const ehInterno = modo === 'INTERNO';
    const ehManual = modo === 'MANUAL' && familiaEhManualFabricante(familiaSelecionada);
    if (!ehInterno && !ehManual) {
      setHerdouFamilia([]);
      return;
    }
    const { form: proximo, herdou } = aplicarHerancaFamiliaProduto(
      formRef.current,
      familiaSelecionada,
      ehManual ? 'MANUAL' : 'INTERNO',
      // Produto do banco tem código próprio: as medidas do molde não são dele.
      { escreverMedidas: !editing?.id },
    );
    if (!editing?.id && ehInterno) {
      const req = getFamReq(familiaSelecionada);
      if (req) {
        if (!req.usa_rosca_conexao) proximo.rosca_conexao_id = null;
        if (!req.usa_schedule) proximo.schedule_ref_id = null;
        if (!req.usa_schedule_secundario) {
          proximo.schedule_secundario_ref_id = null;
          if (
            proximo.dimensoes_json &&
            ('extremidade_maior' in proximo.dimensoes_json || 'extremidade_menor' in proximo.dimensoes_json)
          ) {
            const { extremidade_maior: _em, extremidade_menor: _en, ...resto } = proximo.dimensoes_json;
            proximo.dimensoes_json = resto;
          }
        }
        if (!req.usa_polegada_principal) proximo.polegada_principal_ref_id = null;
        if (!req.usa_polegada_secundaria) proximo.polegada_secundaria_ref_id = null;
      }
      if (lastAutoDescRef.current && proximo.descricao === lastAutoDescRef.current) {
        proximo.descricao = '';
        lastAutoDescRef.current = '';
      }
      if (lastAutoCompRef.current && proximo.complemento_descricao === lastAutoCompRef.current) {
        proximo.complemento_descricao = '';
        lastAutoCompRef.current = '';
      }
    }
    setForm(proximo);
    setHerdouFamilia(herdou);
  }, [form.modo_codigo, familiaSelecionada, editing?.id]);

  // Manter material_ref (FK) coerente com material (string legado).
  // Dispara após a herança da família, que seta material sem tocar material_ref,
  // e para produtos legados carregados sem FK. Resolve por nome/curto/alias no
  // catálogo; se já houver FK, não faz nada (o onChange do dropdown é dono).
  useEffect(() => {
    if (!materiais || materiais.length === 0) return;
    if (form.material_ref) return;
    const alvo = (form.material || '').trim().toLowerCase();
    if (!alvo) return;
    const mat = materiais.find(
      (m) =>
        m.nome.toLowerCase() === alvo ||
        m.nome_curto.toLowerCase() === alvo ||
        (m.aliases ?? []).some((a) => String(a).toLowerCase() === alvo),
    );
    if (mat) setForm((prev) => (prev.material_ref ? prev : { ...prev, material_ref: mat.id }));
  }, [materiais, form.material, form.material_ref]);

  // Preview de código com debounce e race condition protection
  const refreshPreview = useCallback(async () => {
    if (form.modo_codigo !== 'INTERNO' || !form.familia_id) {
      previewRequestSeqRef.current += 1;
      setPreviewCodigo('');
      setPreviewDesc('');
      setPreviewComp('');
      setPreviewDescTamanho(0);
      setPreviewDescLimite(120);
      setPreviewDescContagem('0/120');
      setPreviewDescStatus('ok');
      setPreviewDescAlerta('');
      setPreviewNcm('');
      setPreviewMsg('');
      return;
    }
    const seq = ++previewRequestSeqRef.current;
    try {
      const usaRosca = famReq ? !!famReq.usa_rosca_conexao : true;
      const usaSch = famReq ? !!famReq.usa_schedule : true;
      const usaSchSec = famReq ? !!famReq.usa_schedule_secundario : false;
      const usaPol1 = famReq ? !!famReq.usa_polegada_principal : true;
      const usaPol2 = famReq ? !!famReq.usa_polegada_secundaria : true;
      const res = await produtosService.previewCodigo({
        familia_id: form.familia_id,
        rosca_conexao_id: usaRosca ? form.rosca_conexao_id : null,
        schedule_ref_id: usaSch ? form.schedule_ref_id : null,
        schedule_secundario_ref_id: usaSchSec ? form.schedule_secundario_ref_id : null,
        polegada_principal_ref_id: usaPol1 ? form.polegada_principal_ref_id : null,
        polegada_secundaria_ref_id: usaPol2 ? form.polegada_secundaria_ref_id : null,
        od_mm: form.od_mm ?? null,
        diametro_interno_mm: form.diametro_interno_mm ?? null,
        espessura_mm: form.espessura_mm ?? null,
        comprimento_mm: form.comprimento_mm ?? null,
        diametro_mostrador_mm: form.diametro_mostrador_mm ?? null,
        dim_espessura_mm: form.dim_espessura_mm ?? null,
        dim_largura_mm: form.dim_largura_mm ?? null,
        dim_comprimento_mm: form.dim_comprimento_mm ?? null,
        dim_altura_mm: form.dim_altura_mm ?? null,
        dim_furo_mm: form.dim_furo_mm ?? null,
        dim_aba_mm: form.dim_aba_mm ?? null,
        dim_aba_polegada_ref_id: form.dim_aba_polegada_ref ?? null,
        dim_espessura_polegada_ref_id: form.dim_espessura_polegada_ref ?? null,
        dimensao_codigo: form.dimensao_codigo || '',
        dimensao_descricao: form.dimensao_descricao || '',
        escala: form.escala || '',
        unidade_escala: form.unidade_escala || '',
        fluido: form.fluido || '',
        dimensoes_json: form.dimensoes_json ?? {},
      });
      if (seq !== previewRequestSeqRef.current) return;
      setPreviewCodigo(res.codigo);
      setPreviewDesc(res.descricao_sugerida);
      setPreviewComp(res.complemento_sugerido ?? '');
      const tam = res.descricao_tamanho ?? (res.descricao_sugerida || '').length;
      const lim = res.descricao_limite ?? 120;
      setPreviewDescTamanho(tam);
      setPreviewDescLimite(lim);
      setPreviewDescContagem(res.descricao_contagem ?? `${tam}/${lim}`);
      setPreviewDescStatus(res.descricao_status ?? (tam > lim ? 'bloqueio' : tam > 100 ? 'aviso' : 'ok'));
      setPreviewDescAlerta(res.descricao_alerta ?? '');
      setPreviewNcm(res.ncm_efetivo || '');
      setPreviewMsg(res.mensagem || '');
      // No cadastro novo (/produtos/novo), aplica automaticamente descrição e complemento
      // sugeridos enquanto o operador não tiver editado manualmente o campo.
      if (!id) {
        const descSug = (res.descricao_sugerida || '').trim();
        const compSug = (res.complemento_sugerido || '').trim();
        setForm((prev) => {
          let changed = false;
          const next = { ...prev };
          if (descSug && (!prev.descricao.trim() || prev.descricao === lastAutoDescRef.current)) {
            if (prev.descricao !== descSug) {
              next.descricao = descSug;
              changed = true;
            }
            lastAutoDescRef.current = descSug;
          }
          const compAtual = (prev.complemento_descricao ?? '').trim();
          if (compSug && (!compAtual || (prev.complemento_descricao ?? '') === lastAutoCompRef.current)) {
            if ((prev.complemento_descricao ?? '') !== compSug) {
              next.complemento_descricao = compSug;
              changed = true;
            }
            lastAutoCompRef.current = compSug;
          } else if (!compSug && lastAutoCompRef.current && (prev.complemento_descricao ?? '') === lastAutoCompRef.current) {
            next.complemento_descricao = '';
            lastAutoCompRef.current = '';
            changed = true;
          }
          return changed ? next : prev;
        });
      }
    } catch {
      if (seq !== previewRequestSeqRef.current) return;
      setPreviewCodigo('');
      setPreviewDesc('');
      setPreviewNcm('');
      setPreviewMsg('Não foi possível calcular a prévia.');
    }
  }, [
    id,
    famReq?.usa_rosca_conexao,
    famReq?.usa_schedule,
    famReq?.usa_schedule_secundario,
    famReq?.usa_polegada_principal,
    famReq?.usa_polegada_secundaria,
    form.familia_id,
    form.modo_codigo,
    form.rosca_conexao_id,
    form.schedule_ref_id,
    form.schedule_secundario_ref_id,
    form.polegada_principal_ref_id,
    form.polegada_secundaria_ref_id,
    form.od_mm,
    form.diametro_interno_mm,
    form.espessura_mm,
    form.comprimento_mm,
    form.diametro_mostrador_mm,
    form.dim_espessura_mm,
    form.dim_largura_mm,
    form.dim_comprimento_mm,
    form.dim_altura_mm,
    form.dim_furo_mm,
    form.dim_aba_mm,
    form.dim_aba_polegada_ref,
    form.dim_espessura_polegada_ref,
    form.dimensao_codigo,
    form.dimensao_descricao,
    form.escala,
    form.unidade_escala,
    form.fluido,
    form.dimensoes_json,
  ]);

  // Debounce do preview
  useEffect(() => {
    if (form.modo_codigo !== 'INTERNO') return;
    const t = setTimeout(() => void refreshPreview(), 300);
    return () => clearTimeout(t);
  }, [
    form.modo_codigo,
    form.familia_id,
    form.rosca_conexao_id,
    form.schedule_ref_id,
    form.schedule_secundario_ref_id,
    form.polegada_principal_ref_id,
    form.polegada_secundaria_ref_id,
    form.od_mm,
    form.diametro_interno_mm,
    form.espessura_mm,
    form.comprimento_mm,
    form.diametro_mostrador_mm,
    form.dim_espessura_mm,
    form.dim_largura_mm,
    form.dim_comprimento_mm,
    form.dim_altura_mm,
    form.dim_furo_mm,
    form.dim_aba_mm,
    form.dim_aba_polegada_ref,
    form.dim_espessura_polegada_ref,
    form.dimensao_codigo,
    form.dimensao_descricao,
    form.escala,
    form.unidade_escala,
    form.fluido,
    form.dimensoes_json,
    refreshPreview,
  ]);

  // Detecção de código duplicado em tempo real (INTERNO, MANUAL e LEGADO)
  const codigoCandidatoDuplicado =
    form.modo_codigo === 'INTERNO'
      ? previewCodigo.trim()
      : form.modo_codigo === 'MANUAL'
        ? form.codigo_completo.trim()
        : genCodigoLegadoPreview(form).trim();

  useEffect(() => {
    const seq = ++duplicateRequestSeqRef.current;
    if (!codigoCandidatoDuplicado) {
      setDuplicateCodigo(null);
      setDuplicateProdutoId(null);
      return;
    }
    let ativo = true;
    const t = setTimeout(() => {
      void produtosService
        .search(codigoCandidatoDuplicado, 50)
        .then((hits) => {
          if (!ativo || seq !== duplicateRequestSeqRef.current) return;
          const hit = hits.find(
            (p) => codigoProdutoIgual(p.codigo_completo, codigoCandidatoDuplicado) && (!id || p.id !== id),
          );
          setDuplicateCodigo(hit ? codigoCandidatoDuplicado : null);
          setDuplicateProdutoId(hit?.id ?? null);
        })
        .catch(() => {
          if (!ativo || seq !== duplicateRequestSeqRef.current) return;
          setDuplicateCodigo(null);
          setDuplicateProdutoId(null);
        });
    }, 250);
    return () => {
      ativo = false;
      clearTimeout(t);
    };
  }, [codigoCandidatoDuplicado, id]);

  const setModoCodigo = useCallback((modo: ModoCodigoProduto) => {
    setForm((prev) => {
      const next = { ...prev, modo_codigo: modo };
      if (modo === 'INTERNO' && prev.familia_id) {
        const fam = familias.find((x) => x.id === prev.familia_id);
        if (fam && familiaEhManualFabricante(fam)) {
          next.familia_id = null;
        }
      }
      return next;
    });
  }, [familias]);

  // "Limpar" da badge: desgruda o campo da família para virar override do produto.
  const limparHerdadoCampo = useCallback((campo: CampoHerancaVisivel) => {
    setForm((prev) =>
      campo === 'material_ref'
        ? { ...prev, material_ref: null, material: '' }
        : Object.assign({}, prev, { [campo]: '' })
    );
    setHerdouFamilia((prev) => prev.filter((c) => c !== campo));
  }, []);

  const salvar = useCallback(async (): Promise<{
    sucesso: boolean;
    id?: number;
    aba?: ProdutoFichaTab;
    campo?: CampoFormProdutoInvalido;
    erro?: string;
  }> => {
    setErro(null);
    setDuplicateCodigo(null);
    setDuplicateProdutoId(null);

    // Blinding de timing: se o efeito de resolução ainda não rodou (catálogo
    // recém-chegado), resolve material_ref a partir de form.material agora,
    // usando o catálogo já em memória. Zero requests extras.
    let materialRefResolvido = form.material_ref ?? null;
    if (!materialRefResolvido && form.material && materiais.length > 0) {
      const alvo = form.material.trim().toLowerCase();
      const mat = materiais.find(
        (m) =>
          m.nome.toLowerCase() === alvo ||
          m.nome_curto.toLowerCase() === alvo ||
          (m.aliases ?? []).some((a) => String(a).toLowerCase() === alvo),
      );
      if (mat) materialRefResolvido = mat.id;
    }
    if (!materialRefResolvido && !form.material.trim() && familiaSelecionada?.material_base_ref) {
      materialRefResolvido = familiaSelecionada.material_base_ref;
    }

    // Validação mínima: sem descrição ou família (no modo INTERNO) o produto nasce sem identidade.
    // material_ref é opcional no backend (pode ser herdado da família ou omitido).
    if (!form.descricao.trim()) {
      const msg = 'Informe a descrição do produto.';
      setErro(msg);
      return { sucesso: false, aba: 'configuracao', campo: 'descricao', erro: msg };
    }
    if (form.modo_codigo === 'INTERNO') {
      if (!form.familia_id) {
        const msg = 'Selecione a Família/Figura — o código interno é derivado dela.';
        setErro(msg);
        return { sucesso: false, aba: 'configuracao', campo: 'familia_id', erro: msg };
      }
    }

    // Regras estruturais da Família/Figura: medida exigida vazia geraria código
    // incompleto no backend, então a tela bloqueia antes do request.
    if (form.modo_codigo === 'INTERNO' && familiaSelecionada && famReq) {
      // As medidas em mm do produto só existem fora do material dimensional (lá a
      // medida é o conjunto dim_*), exatamente como na aba Classificação.
      const mmDoProduto =
        familiaSelecionada.categoria_produto !== 'MATERIAL_DIMENSIONAL' &&
        !getUsaDimensoesMateriais(familiaSelecionada);
      const faltando: Array<{ campo: CampoFormProdutoInvalido; rotulo: string }> = [];
      if (mmDoProduto && famReq.exige_diametro_interno_mm && !form.diametro_interno_mm) {
        faltando.push({ campo: 'diametro_interno_mm', rotulo: 'Diâmetro interno (mm)' });
      }
      if (mmDoProduto && famReq.exige_od_mm && !form.od_mm) {
        faltando.push({ campo: 'od_mm', rotulo: getLabelCampoOdPrincipal(familiaSelecionada) });
      }
      if (mmDoProduto && famReq.exige_espessura_mm && !form.espessura_mm) {
        faltando.push({ campo: 'espessura_mm', rotulo: getLabelCampoEspessuraOuMenor(familiaSelecionada) });
      }
      if (
        mmDoProduto &&
        famReq.exige_comprimento_mm &&
        !form.comprimento_mm &&
        !familiaSelecionada.comprimento_padrao_barra_m
      ) {
        faltando.push({ campo: 'comprimento_mm', rotulo: 'Comprimento (mm)' });
      }
      if (mmDoProduto && famReq.exige_diametro_mostrador_mm && !form.diametro_mostrador_mm) {
        faltando.push({ campo: 'diametro_mostrador_mm', rotulo: 'Diâmetro do mostrador (mm)' });
      }
      if (getUsaDimensoesMateriais(familiaSelecionada)) {
        const td = familiaSelecionada.tipo_dimensional;
        if (td === 'CANTONEIRA_POLEGADA') {
          if (!form.dim_aba_polegada_ref) {
            faltando.push({ campo: 'dim_aba_polegada_ref', rotulo: 'Aba (polegada)' });
          }
          if (!form.dim_espessura_polegada_ref) {
            faltando.push({ campo: 'dim_espessura_polegada_ref', rotulo: 'Espessura (polegada)' });
          }
        } else if (td === 'DIMENSIONAL_LIVRE_CONTROLADO') {
          if (!(form.dimensao_codigo || '').trim()) {
            faltando.push({ campo: 'dimensao_codigo', rotulo: 'Código da dimensão' });
          }
          if (!(form.dimensao_descricao || '').trim()) {
            faltando.push({ campo: 'dimensao_descricao', rotulo: 'Descrição da dimensão' });
          }
        } else {
          if (td === 'CHAPA_FURO_MM' && !form.dim_furo_mm) {
            faltando.push({ campo: 'dim_furo_mm', rotulo: 'Furo (mm)' });
          }
          if ((td === 'METALON_MM' || td === 'PERFIL_RETANGULAR_MM') && !form.dim_altura_mm) {
            faltando.push({ campo: 'dim_altura_mm', rotulo: 'Altura (mm)' });
          }
          if (td === 'CANTONEIRA_MM' && !form.dim_aba_mm) {
            faltando.push({ campo: 'dim_aba_mm', rotulo: 'Aba (mm)' });
          }
          if (
            (td === 'CHAPA_MM' ||
              td === 'CHAPA_FURO_MM' ||
              td === 'BARRA_CHATA_MM' ||
              td === 'METALON_MM' ||
              td === 'PERFIL_RETANGULAR_MM') &&
            !form.dim_largura_mm
          ) {
            faltando.push({ campo: 'dim_largura_mm', rotulo: 'Largura (mm)' });
          }
          if (
            (td === 'CHAPA_MM' ||
              td === 'CHAPA_FURO_MM' ||
              td === 'BARRA_CHATA_MM' ||
              td === 'METALON_MM' ||
              td === 'PERFIL_RETANGULAR_MM' ||
              td === 'CANTONEIRA_MM') &&
            !form.dim_espessura_mm
          ) {
            faltando.push({ campo: 'dim_espessura_mm', rotulo: 'Espessura (mm)' });
          }
          if ((td === 'CHAPA_MM' || td === 'CHAPA_FURO_MM') && !form.dim_comprimento_mm) {
            faltando.push({ campo: 'dim_comprimento_mm', rotulo: 'Comprimento (mm)' });
          }
        }
      }
      if (faltando.length > 0) {
        const msg =
          `A família ${familiaSelecionada.codigo_figura} exige ${faltando.map((f) => f.rotulo).join(', ')}. ` +
          'Preencha as medidas exigidas na seção "Configuração do Produto".';
        setErro(msg);
        return { sucesso: false, aba: 'configuracao', campo: faltando[0].campo, erro: msg };
      }
    }

    setSalvando(true);

    const body: Partial<Produto> = {
      modo_codigo: form.modo_codigo as ModoCodigoProduto,
      descricao: form.descricao,
      complemento_descricao: form.complemento_descricao || '',
      material: form.material,
      material_ref: materialRefResolvido,
      tipo_peca: form.tipo_peca,
      pressao_nominal: form.pressao_nominal,
      norma: form.norma,
      conexao: form.conexao,
      ncm: form.ncm,
      unidade: form.unidade,
      ncm_especifico: form.ncm_especifico,
      unidade_especifica: form.unidade_especifica,
      tipo_controle_unidade: form.tipo_controle_unidade || undefined,
      tipo_fisico: form.tipo_fisico || undefined,
      unidade_estoque: form.unidade_estoque || '',
      unidade_venda_padrao: form.unidade_venda_padrao || '',
      unidade_compra_padrao: form.unidade_compra_padrao || '',
      unidade_fiscal: form.unidade_fiscal || '',
      unidades_venda_permitidas: form.unidades_venda_permitidas || [],
      unidades_compra_permitidas: form.unidades_compra_permitidas || [],
      observacoes_conversao: form.observacoes_conversao || '',
      comprimento_padrao_barra_m: form.comprimento_padrao_barra_m,
      peso_por_metro_kg: form.peso_por_metro_kg,
      peso_por_peca_kg: form.peso_por_peca_kg,
      peso_por_chapa_kg: form.peso_por_chapa_kg,
      densidade: form.densidade,
      usa_conversao_dimensional: !!form.usa_conversao_dimensional,
      controla_composicao_fisica: !!form.controla_composicao_fisica,
      exige_certificado_qualidade: !!form.exige_certificado_qualidade,
      tipo_composicao_fisica: form.tipo_composicao_fisica || 'BARRA_M',
      preco_custo: form.preco_custo,
      preco_venda: form.preco_venda,
      estoque_minimo: form.estoque_minimo,
    };

    if (form.modo_codigo === 'MANUAL') {
      body.codigo_completo = form.codigo_completo.trim();
      body.familia_id = null;
      body.rosca_conexao_id = null;
      body.schedule_ref_id = null;
      body.schedule_secundario_ref_id = null;
      body.polegada_principal_ref_id = null;
      body.polegada_secundaria_ref_id = null;
      body.od_mm = null;
      body.diametro_interno_mm = null;
      body.espessura_mm = null;
      body.comprimento_mm = null;
      body.dim_espessura_mm = null;
      body.dim_largura_mm = null;
      body.dim_comprimento_mm = null;
      body.dim_altura_mm = null;
      body.dim_furo_mm = null;
      body.dim_aba_mm = null;
      body.dim_aba_polegada_ref = null;
      body.dim_espessura_polegada_ref = null;
      body.dimensao_codigo = '';
      body.dimensao_descricao = '';
      body.diametro_mostrador_mm = null;
      body.escala = '';
      body.unidade_escala = '';
      body.fluido = '';
      body.dimensoes_json = {};
    } else if (form.modo_codigo === 'INTERNO') {
      body.familia_id = form.familia_id;
      body.rosca_conexao_id = famReq?.usa_rosca_conexao === false ? null : form.rosca_conexao_id;
      body.schedule_ref_id = famReq?.usa_schedule === false ? null : form.schedule_ref_id;
      body.schedule_secundario_ref_id =
        famReq?.usa_schedule_secundario ? form.schedule_secundario_ref_id : null;
      body.polegada_principal_ref_id =
        famReq?.usa_polegada_principal === false ? null : form.polegada_principal_ref_id;
      body.polegada_secundaria_ref_id =
        famReq?.usa_polegada_secundaria === false ? null : form.polegada_secundaria_ref_id;
      body.od_mm = form.od_mm ?? null;
      body.diametro_interno_mm = form.diametro_interno_mm ?? null;
      body.espessura_mm = form.espessura_mm ?? null;
      body.comprimento_mm = form.comprimento_mm ?? null;
      body.dim_espessura_mm = form.dim_espessura_mm ?? null;
      body.dim_largura_mm = form.dim_largura_mm ?? null;
      body.dim_comprimento_mm = form.dim_comprimento_mm ?? null;
      body.dim_altura_mm = form.dim_altura_mm ?? null;
      body.dim_furo_mm = form.dim_furo_mm ?? null;
      body.dim_aba_mm = form.dim_aba_mm ?? null;
      body.dim_aba_polegada_ref = form.dim_aba_polegada_ref ?? null;
      body.dim_espessura_polegada_ref = form.dim_espessura_polegada_ref ?? null;
      body.dimensao_codigo = (form.dimensao_codigo || '').toUpperCase();
      body.dimensao_descricao = form.dimensao_descricao || '';
      body.diametro_mostrador_mm = form.diametro_mostrador_mm ?? null;
      body.escala = form.escala || '';
      body.unidade_escala = form.unidade_escala || '';
      body.fluido = form.fluido || '';
      body.dimensoes_json = form.dimensoes_json ?? {};
    } else {
      body.figura = form.figura;
      body.sufixo = form.sufixo;
      body.schedule = form.schedule;
      body.polegada_principal = form.polegada_principal;
      body.polegada_secundaria = form.polegada_secundaria;
      body.od_mm = null;
      body.diametro_interno_mm = null;
      body.espessura_mm = null;
      body.comprimento_mm = null;
      body.dim_espessura_mm = null;
      body.dim_largura_mm = null;
      body.dim_comprimento_mm = null;
      body.dim_altura_mm = null;
      body.dim_furo_mm = null;
      body.dim_aba_mm = null;
      body.dim_aba_polegada_ref = null;
      body.dim_espessura_polegada_ref = null;
      body.dimensao_codigo = '';
      body.dimensao_descricao = '';
      body.diametro_mostrador_mm = null;
      body.escala = '';
      body.unidade_escala = '';
      body.fluido = '';
      body.dimensoes_json = {};
    }

    // body.material_ref e body.material já vêm sincronizados do form: o Select
    // de Material grava FK (id) e nome espelhado (material) juntos no onChange.
    try {
      let result: Produto;
      if (id) {
        result = await produtosService.update(id, body);
      } else {
        result = await produtosService.create(body as Omit<Produto, 'id'>);
      }
      setSalvando(false);
      onSaveSuccess?.();
      return { sucesso: true, id: result.id };
    } catch (e) {
      setSalvando(false);
      let codigo = extractCodigoDuplicado(e);
      if (!codigo && isErroCodigoDuplicado(e)) {
        if (form.modo_codigo === 'MANUAL') {
          codigo = form.codigo_completo.trim() || null;
        } else if (form.modo_codigo === 'LEGADO') {
          codigo = genCodigoLegadoPreview(form).trim() || null;
        }
      }
      if (codigo) {
        const msg = `Já existe um produto cadastrado com o código "${codigo}". Verifique o produto existente ou altere os parâmetros do código.`;
        setDuplicateCodigo(codigo);
        setErro(msg);
        void produtosService
          .search(codigo, 50)
          .then((hits) => {
            const match = hits.find((p) => codigoProdutoIgual(p.codigo_completo, codigo)) ?? null;
            setDuplicateProdutoId(match?.id ?? null);
          })
          .catch(() => setDuplicateProdutoId(null));
        return { sucesso: false, erro: msg };
      }
      const msg = apiErrorMessage(e, { fallback: 'Não foi possível salvar o produto.' });
      setErro(msg);
      return { sucesso: false, erro: msg };
    }
  }, [form, id, familiaSelecionada, famReq, onSaveSuccess, materiais]);

  const limpar = useCallback(() => {
    lastAutoDescRef.current = '';
    lastAutoCompRef.current = '';
    setForm(emptyForm());
    setErro(null);
    setDuplicateCodigo(null);
    setDuplicateProdutoId(null);
    setPreviewCodigo('');
    setPreviewDesc('');
    setPreviewComp('');
    setPreviewDescTamanho(0);
    setPreviewDescLimite(120);
    setPreviewDescContagem('0/120');
    setPreviewDescStatus('ok');
    setPreviewDescAlerta('');
    setPreviewNcm('');
    setPreviewMsg('');
    setEditing(null);
    setHerdouFamilia([]);
  }, []);

  return {
    form,
    setForm,
    salvando,
    erro,
    preview: {
      codigo: previewCodigo,
      descricao: previewDesc,
      complementoSugerido: previewComp,
      descricaoTamanho: previewDescTamanho,
      descricaoLimite: previewDescLimite,
      descricaoContagem: previewDescContagem,
      descricaoStatus: previewDescStatus,
      descricaoAlerta: previewDescAlerta,
      ncm: previewNcm,
      mensagem: previewMsg,
    },
    carregando,
    salvar,
    limpar,
    familiaSelecionada,
    famReq,
    editing,
    duplicateCodigo,
    duplicateProdutoId,
    setDuplicateCodigo,
    setDuplicateProdutoId,
    setModoCodigo,
    herdouFamilia,
    limparHerdadoCampo,
  };
}
