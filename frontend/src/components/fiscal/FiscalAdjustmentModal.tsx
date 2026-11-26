import { useEffect, useId, useMemo, useState } from 'react';
import { toast } from 'sonner';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import {
  badgeClassStatusFiscalEntrada,
  labelStatusFiscalEntrada,
} from '@/lib/conferenciaNfeLabels';
import { apiErrorMessage, getApiErrorStatus } from '@/services/api/config';
import { nfeEntradaConferenciaService } from '@/services/api/nfeEntradaConferencia';
import type {
  AjusteFiscalPayload,
  CampoFiscalAjustavel,
  DiferencaFiscalOverride,
  HistoricoAjustesFiscaisItem,
  ImpostosSnapshotFiscal,
  PreviewFiscalItem,
} from '@/types';

/**
 * Regra casada sem NCM/produto específico: o "esperado" vem do default genérico,
 * então a divergência é indicativa e não deve bloquear o ajuste manual.
 */
const REGRA_GENERICA_TOOLTIP =
  'Esperado vem de regra genérica (sem NCM/produto específico). Valide o XML ou aplique ajuste manual se o cenário fiscal diferir.';

type GrupoId = 'classificacao' | 'icms' | 'icms_st' | 'ipi' | 'pis' | 'cofins';

type LinhaConfig = {
  chave: CampoFiscalAjustavel;
  rotulo: string;
  /** Chave correspondente em impostos_xml/efetivos/esperados, quando exposta. */
  snapshot?: keyof ImpostosSnapshotFiscal;
  /** Chaves possíveis em `preview.divergencias.campo`. */
  divKeys?: string[];
};

type GrupoConfig = {
  id: GrupoId;
  titulo: string;
  linhas: ReadonlyArray<LinhaConfig>;
};

const GRUPOS: ReadonlyArray<GrupoConfig> = [
  {
    id: 'classificacao',
    titulo: 'Classificação',
    linhas: [
      { chave: 'ncm_efetivo', rotulo: 'NCM' },
      { chave: 'cfop_entrada_efetivo', rotulo: 'CFOP de entrada' },
    ],
  },
  {
    id: 'icms',
    titulo: 'ICMS',
    linhas: [
      { chave: 'cst_icms_efetivo', rotulo: 'CST ICMS', snapshot: 'cst_icms', divKeys: ['cst_icms'] },
      { chave: 'csosn_efetivo', rotulo: 'CSOSN', snapshot: 'csosn', divKeys: ['csosn'] },
      {
        chave: 'origem_mercadoria_efetivo',
        rotulo: 'Origem da mercadoria',
        snapshot: 'origem_mercadoria',
        divKeys: ['origem_mercadoria'],
      },
      {
        chave: 'modalidade_bc_icms_efetivo',
        rotulo: 'Modalidade BC ICMS',
        snapshot: 'modalidade_bc_icms',
        divKeys: ['modalidade_bc_icms'],
      },
      { chave: 'base_icms_efetivo', rotulo: 'Base ICMS', snapshot: 'base_icms', divKeys: ['base_icms'] },
      {
        chave: 'aliquota_icms_efetivo',
        rotulo: 'Alíquota ICMS',
        snapshot: 'aliquota_icms',
        divKeys: ['aliquota_icms'],
      },
      { chave: 'valor_icms_efetivo', rotulo: 'Valor ICMS', snapshot: 'valor_icms', divKeys: ['valor_icms'] },
      {
        chave: 'reducao_bc_icms_efetivo',
        rotulo: 'Redução BC ICMS',
        snapshot: 'reducao_bc_icms',
        divKeys: ['reducao_bc_icms'],
      },
      {
        chave: 'codigo_beneficio_efetivo',
        rotulo: 'Código benefício ICMS',
        snapshot: 'codigo_beneficio_icms',
        divKeys: ['codigo_beneficio_icms'],
      },
      {
        chave: 'motivo_desoneracao_efetivo',
        rotulo: 'Motivo desoneração ICMS',
        snapshot: 'motivo_desoneracao_icms',
        divKeys: ['motivo_desoneracao_icms'],
      },
    ],
  },
  {
    id: 'icms_st',
    titulo: 'ICMS ST / FCP',
    linhas: [
      {
        chave: 'cst_icms_st_efetivo',
        rotulo: 'CST ICMS ST',
        snapshot: 'cst_icms_st',
        divKeys: ['cst_icms_st_nf', 'cst_icms_st'],
      },
      {
        chave: 'base_icms_st_efetivo',
        rotulo: 'Base ICMS ST',
        snapshot: 'base_icms_st',
        divKeys: ['base_icms_st'],
      },
      {
        chave: 'aliquota_icms_st_efetivo',
        rotulo: 'Alíquota ICMS ST',
        snapshot: 'aliquota_icms_st',
        divKeys: ['aliquota_icms_st'],
      },
      {
        chave: 'valor_icms_st_efetivo',
        rotulo: 'Valor ICMS ST',
        snapshot: 'valor_icms_st',
        divKeys: ['valor_icms_st'],
      },
      { chave: 'mva_st_efetivo', rotulo: 'MVA ST', snapshot: 'mva_st', divKeys: ['mva_st'] },
      {
        chave: 'reducao_bc_st_efetivo',
        rotulo: 'Redução BC ST',
        snapshot: 'reducao_bc_st',
        divKeys: ['reducao_bc_st'],
      },
      {
        chave: 'aliquota_fcp_efetivo',
        rotulo: 'Alíquota FCP',
        snapshot: 'aliquota_fcp',
        divKeys: ['aliquota_fcp'],
      },
      {
        chave: 'valor_fcp_efetivo',
        rotulo: 'Valor FCP',
        snapshot: 'valor_fcp',
        divKeys: ['valor_fcp'],
      },
      {
        chave: 'aliquota_fcp_st_efetivo',
        rotulo: 'Alíquota FCP ST',
        snapshot: 'aliquota_fcp_st',
        divKeys: ['aliquota_fcp_st'],
      },
      {
        chave: 'valor_fcp_st_efetivo',
        rotulo: 'Valor FCP ST',
        snapshot: 'valor_fcp_st',
        divKeys: ['valor_fcp_st'],
      },
    ],
  },
  {
    id: 'ipi',
    titulo: 'IPI',
    linhas: [
      { chave: 'cst_ipi_efetivo', rotulo: 'CST IPI', snapshot: 'cst_ipi', divKeys: ['cst_ipi'] },
      { chave: 'base_ipi_efetivo', rotulo: 'Base IPI', snapshot: 'base_ipi', divKeys: ['base_ipi'] },
      {
        chave: 'aliquota_ipi_efetivo',
        rotulo: 'Alíquota IPI',
        snapshot: 'aliquota_ipi',
        divKeys: ['aliquota_ipi'],
      },
      { chave: 'valor_ipi_efetivo', rotulo: 'Valor IPI', snapshot: 'valor_ipi', divKeys: ['valor_ipi'] },
    ],
  },
  {
    id: 'pis',
    titulo: 'PIS',
    linhas: [
      { chave: 'cst_pis_efetivo', rotulo: 'CST PIS', snapshot: 'cst_pis', divKeys: ['cst_pis'] },
      { chave: 'base_pis_efetivo', rotulo: 'Base PIS', snapshot: 'base_pis', divKeys: ['base_pis'] },
      {
        chave: 'aliquota_pis_efetivo',
        rotulo: 'Alíquota PIS',
        snapshot: 'aliquota_pis',
        divKeys: ['aliquota_pis'],
      },
      { chave: 'valor_pis_efetivo', rotulo: 'Valor PIS', snapshot: 'valor_pis', divKeys: ['valor_pis'] },
      {
        chave: 'reducao_base_pis_efetivo',
        rotulo: 'Redução base PIS',
        snapshot: 'reducao_base_pis',
        divKeys: ['reducao_base_pis'],
      },
    ],
  },
  {
    id: 'cofins',
    titulo: 'COFINS',
    linhas: [
      {
        chave: 'cst_cofins_efetivo',
        rotulo: 'CST COFINS',
        snapshot: 'cst_cofins',
        divKeys: ['cst_cofins'],
      },
      {
        chave: 'base_cofins_efetivo',
        rotulo: 'Base COFINS',
        snapshot: 'base_cofins',
        divKeys: ['base_cofins'],
      },
      {
        chave: 'aliquota_cofins_efetivo',
        rotulo: 'Alíquota COFINS',
        snapshot: 'aliquota_cofins',
        divKeys: ['aliquota_cofins'],
      },
      {
        chave: 'valor_cofins_efetivo',
        rotulo: 'Valor COFINS',
        snapshot: 'valor_cofins',
        divKeys: ['valor_cofins'],
      },
      {
        chave: 'reducao_base_cofins_efetivo',
        rotulo: 'Redução base COFINS',
        snapshot: 'reducao_base_cofins',
        divKeys: ['reducao_base_cofins'],
      },
    ],
  },
];

const TODAS_LINHAS: ReadonlyArray<LinhaConfig> = GRUPOS.flatMap((grupo) => grupo.linhas);

const CAMPOS_DECIMAIS: ReadonlySet<CampoFiscalAjustavel> = new Set<CampoFiscalAjustavel>([
  'base_icms_efetivo',
  'aliquota_icms_efetivo',
  'valor_icms_efetivo',
  'reducao_bc_icms_efetivo',
  'base_icms_st_efetivo',
  'aliquota_icms_st_efetivo',
  'valor_icms_st_efetivo',
  'mva_st_efetivo',
  'reducao_bc_st_efetivo',
  'aliquota_fcp_efetivo',
  'valor_fcp_efetivo',
  'aliquota_fcp_st_efetivo',
  'valor_fcp_st_efetivo',
  'base_ipi_efetivo',
  'aliquota_ipi_efetivo',
  'valor_ipi_efetivo',
  'base_pis_efetivo',
  'aliquota_pis_efetivo',
  'valor_pis_efetivo',
  'reducao_base_pis_efetivo',
  'base_cofins_efetivo',
  'aliquota_cofins_efetivo',
  'valor_cofins_efetivo',
  'reducao_base_cofins_efetivo',
]);

type LinhaValores = {
  xml: string;
  efetivo: string;
  esperado: string;
  diferenca?: DiferencaFiscalOverride;
  divergente: boolean;
};

/**
 * Resolve os três valores da linha a partir dos snapshots do preview. Base,
 * valor e origem vêm direto do XML (ausente = ''); `diferencas` serve de
 * fallback para overrides ativos.
 */
function resolverLinha(preview: PreviewFiscalItem, linha: LinhaConfig): LinhaValores {
  if (linha.chave === 'ncm_efetivo') {
    return { xml: preview.ncm_xml, efetivo: preview.ncm_efetivo, esperado: '', divergente: false };
  }
  if (linha.chave === 'cfop_entrada_efetivo') {
    return {
      xml: preview.cfop_entrada_xml,
      efetivo: preview.cfop_entrada_efetivo,
      esperado: '',
      divergente: false,
    };
  }
  const snapshot = linha.snapshot;
  const diferenca = preview.diferencas.find((d) => d.campo_modelo === linha.chave);
  const xmlSnapshot = snapshot ? preview.impostos_xml[snapshot] ?? '' : '';
  const efetivoSnapshot = snapshot ? preview.impostos_efetivos[snapshot] ?? '' : '';
  const esperado = snapshot ? preview.impostos_esperados[snapshot] ?? '' : '';
  const divKeys = linha.divKeys ?? (snapshot ? [snapshot] : []);
  const divergente = preview.divergencias.some((d) => divKeys.includes(d.campo));
  return {
    xml: xmlSnapshot || diferenca?.valor_xml || '',
    efetivo: efetivoSnapshot || diferenca?.valor_efetivo || '',
    esperado,
    diferenca,
    divergente,
  };
}

const ROTULOS_CAMPOS: Record<string, string> = {
  ncm_efetivo: 'NCM',
  cfop_entrada_efetivo: 'CFOP de entrada',
  cst_icms_efetivo: 'CST ICMS',
  csosn_efetivo: 'CSOSN',
  cst_ipi_efetivo: 'CST IPI',
  cst_pis_efetivo: 'CST PIS',
  cst_cofins_efetivo: 'CST COFINS',
  cst_icms_st_efetivo: 'CST ICMS ST',
  origem_mercadoria_efetivo: 'Origem da mercadoria',
  modalidade_bc_icms_efetivo: 'Modalidade BC ICMS',
  codigo_beneficio_efetivo: 'Código benefício ICMS',
  motivo_desoneracao_efetivo: 'Motivo desoneração ICMS',
  base_icms_efetivo: 'Base ICMS',
  aliquota_icms_efetivo: 'Alíquota ICMS',
  valor_icms_efetivo: 'Valor ICMS',
  reducao_bc_icms_efetivo: 'Redução BC ICMS',
  base_icms_st_efetivo: 'Base ICMS ST',
  aliquota_icms_st_efetivo: 'Alíquota ICMS ST',
  valor_icms_st_efetivo: 'Valor ICMS ST',
  mva_st_efetivo: 'MVA ST',
  reducao_bc_st_efetivo: 'Redução BC ST',
  aliquota_fcp_efetivo: 'Alíquota FCP',
  valor_fcp_efetivo: 'Valor FCP',
  aliquota_fcp_st_efetivo: 'Alíquota FCP ST',
  valor_fcp_st_efetivo: 'Valor FCP ST',
  base_ipi_efetivo: 'Base IPI',
  aliquota_ipi_efetivo: 'Alíquota IPI',
  valor_ipi_efetivo: 'Valor IPI',
  base_pis_efetivo: 'Base PIS',
  aliquota_pis_efetivo: 'Alíquota PIS',
  valor_pis_efetivo: 'Valor PIS',
  reducao_base_pis_efetivo: 'Redução base PIS',
  base_cofins_efetivo: 'Base COFINS',
  aliquota_cofins_efetivo: 'Alíquota COFINS',
  valor_cofins_efetivo: 'Valor COFINS',
  reducao_base_cofins_efetivo: 'Redução base COFINS',
};

function codigoErroApi(error: unknown): string | null {
  const data = (error as { response?: { data?: { code?: unknown } } })?.response?.data;
  return typeof data?.code === 'string' ? data.code : null;
}

function formatarData(iso: string): string {
  const data = new Date(iso);
  if (Number.isNaN(data.getTime())) return iso || '—';
  return data.toLocaleString('pt-BR');
}

type AjusteProps = {
  open: boolean;
  itemId: number | null;
  numeroItem: number | string;
  fornecedor?: string;
  onOpenChange: (open: boolean) => void;
  onApplied: () => void | Promise<void>;
};

type PendenteFiscal = {
  chave: CampoFiscalAjustavel;
  rotulo: string;
  de: string;
  para: string;
  xml: string;
  temOverride: boolean;
};

export function FiscalAdjustmentModal({
  open,
  itemId,
  numeroItem,
  fornecedor,
  onOpenChange,
  onApplied,
}: AjusteProps) {
  const campoId = useId();
  const [preview, setPreview] = useState<PreviewFiscalItem | null>(null);
  const [iniciais, setIniciais] = useState<Partial<Record<CampoFiscalAjustavel, string>> | null>(null);
  const [valores, setValores] = useState<Partial<Record<CampoFiscalAjustavel, string>>>({});
  const [limparOverride, setLimparOverride] = useState<ReadonlySet<CampoFiscalAjustavel>>(
    () => new Set<CampoFiscalAjustavel>(),
  );
  const [aba, setAba] = useState<GrupoId>('classificacao');
  const [motivo, setMotivo] = useState('');
  const [carregando, setCarregando] = useState(false);
  const [erroCarregamento, setErroCarregamento] = useState('');
  const [aplicando, setAplicando] = useState(false);
  const [erroGeral, setErroGeral] = useState('');
  const [bloqueio, setBloqueio] = useState('');

  useEffect(() => {
    setPreview(null);
    setIniciais(null);
    setValores({});
    setLimparOverride(new Set<CampoFiscalAjustavel>());
    setAba('classificacao');
    setMotivo('');
    setErroCarregamento('');
    setErroGeral('');
    setBloqueio('');
    setCarregando(false);
  }, [open, itemId]);

  // fiscal-preview é GET do estado SALVO; não recalcula proposta.
  useEffect(() => {
    if (!open || !itemId) return;
    let cancelado = false;
    setCarregando(true);
    const timer = window.setTimeout(() => {
      void nfeEntradaConferenciaService
        .previewFiscal(itemId)
        .then((data) => {
          if (cancelado) return;
          setPreview(data);
          setErroCarregamento('');
        })
        .catch((error) => {
          if (!cancelado) setErroCarregamento(apiErrorMessage(error));
        })
        .finally(() => {
          if (!cancelado) setCarregando(false);
        });
    }, 350);
    return () => {
      cancelado = true;
      window.clearTimeout(timer);
    };
  }, [open, itemId]);

  useEffect(() => {
    if (!preview || iniciais) return;
    const base = Object.fromEntries(
      TODAS_LINHAS.map((linha) => [linha.chave, resolverLinha(preview, linha).efetivo]),
    ) as Partial<Record<CampoFiscalAjustavel, string>>;
    setIniciais(base);
    setValores(base);
    setLimparOverride(new Set<CampoFiscalAjustavel>());
  }, [preview, iniciais]);

  const pendentes = useMemo<PendenteFiscal[]>(() => {
    if (!iniciais || !preview) return [];
    return TODAS_LINHAS.flatMap((linha) => {
      const de = (iniciais[linha.chave] ?? '').trim();
      const para = (valores[linha.chave] ?? '').trim();
      if (de === para) return [];
      const resolvidos = resolverLinha(preview, linha);
      return [
        {
          chave: linha.chave,
          rotulo: ROTULOS_CAMPOS[linha.chave] || linha.rotulo,
          de,
          para,
          xml: resolvidos.xml,
          temOverride: Boolean(resolvidos.diferenca),
        },
      ];
    });
  }, [preview, iniciais, valores]);

  const pendentesPorChave = useMemo(
    () => new Set<CampoFiscalAjustavel>(pendentes.map((p) => p.chave)),
    [pendentes],
  );

  const bloqueado = Boolean(preview?.estoque_ja_aplicado || bloqueio);
  const podeAplicar = Boolean(preview) && !aplicando && !bloqueado && pendentes.length > 0;

  const atualizarCampo = (chave: CampoFiscalAjustavel, valor: string) => {
    setValores((atual) => ({ ...atual, [chave]: valor }));
    setLimparOverride((atual) => {
      if (!atual.has(chave)) return atual;
      const proximo = new Set(atual);
      proximo.delete(chave);
      return proximo;
    });
    setErroGeral('');
  };

  const restaurarXml = (linha: LinhaConfig, valoresLinha: LinhaValores) => {
    setValores((atual) => ({ ...atual, [linha.chave]: valoresLinha.xml }));
    setLimparOverride((atual) => {
      const proximo = new Set(atual);
      if (valoresLinha.diferenca) proximo.add(linha.chave);
      else proximo.delete(linha.chave);
      return proximo;
    });
    setErroGeral('');
  };

  const irParaCampo = (chave: CampoFiscalAjustavel) => {
    const grupo = GRUPOS.find((g) => g.linhas.some((l) => l.chave === chave));
    if (!grupo) return;
    setAba(grupo.id);
    window.setTimeout(() => {
      document
        .getElementById(`${campoId}-linha-${chave}`)
        ?.scrollIntoView({ block: 'center', behavior: 'smooth' });
      const input = document.getElementById(`${campoId}-${chave}`);
      if (input instanceof HTMLInputElement) input.focus({ preventScroll: true });
    }, 60);
  };

  const fechar = () => {
    if (aplicando) return;
    onOpenChange(false);
  };

  const aplicar = async () => {
    if (!itemId || !preview) return;
    if (pendentes.length === 0) {
      setErroGeral('Nenhuma alteração fiscal em relação ao XML/regra atual.');
      return;
    }
    const payload: AjusteFiscalPayload = {};
    const texto = motivo.trim();
    if (texto) payload.motivo_ajuste_fiscal = texto;
    for (const pendente of pendentes) {
      // "Restaurar XML" em campo com override ativo limpa o valor efetivo (null).
      const limpar =
        limparOverride.has(pendente.chave) ||
        (pendente.temOverride && Boolean(pendente.xml) && pendente.para === pendente.xml);
      payload[pendente.chave] = limpar || !pendente.para ? null : pendente.para;
    }
    setAplicando(true);
    setErroGeral('');
    setBloqueio('');
    try {
      const resultado = await nfeEntradaConferenciaService.ajustarFiscal(itemId, payload);
      toast.success(
        resultado.total_alteracoes === 1
          ? 'Ajuste fiscal aplicado.'
          : `${resultado.total_alteracoes} ajustes fiscais aplicados.`,
      );
      try {
        await onApplied();
      } catch {
        // O ajuste já foi gravado; a falha foi apenas no refetch do painel.
      }
      onOpenChange(false);
    } catch (error) {
      const codigo = codigoErroApi(error);
      if (getApiErrorStatus(error) === 409 || codigo === 'ESTOQUE_JA_APLICADO') {
        setBloqueio(
          apiErrorMessage(error, {
            fallback: 'Estoque já aplicado; ajuste fiscal bloqueado para preservar o custo da entrada.',
          }),
        );
      } else if (codigo === 'NENHUM_AJUSTE') {
        setErroGeral(
          apiErrorMessage(error, { fallback: 'Nenhuma alteração fiscal em relação ao XML/regra atual.' }),
        );
      } else {
        setErroGeral(apiErrorMessage(error));
      }
    } finally {
      setAplicando(false);
    }
  };

  const motivoSalvo = preview?.motivo_ajuste_fiscal || '';

  return (
    <Dialog open={open} onOpenChange={(value) => (value ? onOpenChange(true) : fechar())}>
      <DialogContent className="sm:max-w-5xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Ajuste Fiscal — Item {numeroItem}</DialogTitle>
          <DialogDescription>
            Altera a classificação fiscal usada na regra de entrada. O ajuste é auditado e passa a
            prevalecer sobre o XML do fornecedor.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4 text-sm">
          {preview ? (
            <div className="grid gap-x-6 gap-y-1 rounded-md border border-border bg-surface-muted p-3 text-xs sm:grid-cols-2">
              <p>
                <span className="text-muted-foreground">Item: </span>
                <span className="font-mono">{numeroItem}</span>
              </p>
              <p>
                <span className="text-muted-foreground">Fornecedor: </span>
                {fornecedor || '—'}
              </p>
              <p>
                <span className="text-muted-foreground">NCM/CFOP do XML: </span>
                <span className="font-mono">
                  {preview.ncm_xml || '—'} / {preview.cfop_entrada_xml || '—'}
                </span>
              </p>
              <p>
                <span className="text-muted-foreground">Regra casada: </span>
                {preview.regra.nome || '—'}
                {preview.regra.codigo ? ` (${preview.regra.codigo})` : ''}
              </p>
              <p>
                <span className="text-muted-foreground">Ajustes ativos: </span>
                {preview.total_ajustes}
              </p>
              <span className="flex flex-wrap items-center gap-2">
                <span
                  className={`${badgeClassStatusFiscalEntrada(preview.status_fiscal || 'SEM_REGRA')} text-[10px]`}
                >
                  Fiscal: {labelStatusFiscalEntrada(preview.status_fiscal || 'SEM_REGRA')}
                </span>
                {preview.regra_generico ? (
                  <span
                    className="erp-badge bg-muted text-muted-foreground text-[10px]"
                    title={REGRA_GENERICA_TOOLTIP}
                  >
                    Regra genérica
                  </span>
                ) : null}
              </span>
            </div>
          ) : null}

          {bloqueado ? (
            <p role="alert" className="rounded-md border border-warning bg-surface-muted px-3 py-2">
              {bloqueio ||
                'Estoque já aplicado; ajuste fiscal bloqueado para preservar o custo da entrada.'}
            </p>
          ) : null}

          {carregando && !preview ? (
            <p className="text-muted-foreground">Carregando preview fiscal…</p>
          ) : null}

          {erroCarregamento && !preview ? (
            <p role="alert" className="text-sm text-destructive">
              {erroCarregamento}
            </p>
          ) : null}

          {preview ? (
            <Tabs value={aba} onValueChange={(value) => setAba(value as GrupoId)}>
              <TabsList className="h-auto w-full flex-wrap justify-start gap-1">
                {GRUPOS.map((grupo) => {
                  const quantidade = grupo.linhas.filter((l) => pendentesPorChave.has(l.chave)).length;
                  return (
                    <TabsTrigger key={grupo.id} value={grupo.id} className="text-xs">
                      {grupo.titulo}
                      {quantidade > 0 ? (
                        <span className="ml-1 rounded-full bg-primary px-1.5 py-0.5 text-[10px] text-primary-foreground">
                          {quantidade}
                        </span>
                      ) : null}
                    </TabsTrigger>
                  );
                })}
              </TabsList>

              {GRUPOS.map((grupo) => (
                <TabsContent key={grupo.id} value={grupo.id}>
                  <div className="overflow-x-auto rounded-md border border-border">
                    <table className="w-full text-xs">
                      <thead className="bg-surface-muted">
                        <tr>
                          <th className="px-2 py-1 text-left font-medium">Tributo</th>
                          <th className="px-2 py-1 text-left font-medium">XML (fornecedor)</th>
                          <th className="px-2 py-1 text-left font-medium">Efetivo</th>
                          <th className="px-2 py-1 text-left font-medium">Esperado (regra)</th>
                          <th className="px-2 py-1 text-left font-medium">Δ</th>
                          <th className="px-2 py-1 text-right font-medium">Ação</th>
                        </tr>
                      </thead>
                      <tbody>
                        {grupo.linhas.map((linha) => {
                          const valoresLinha = resolverLinha(preview, linha);
                          const pendente = pendentesPorChave.has(linha.chave);
                          const valorAtual = valores[linha.chave] ?? '';
                          const valorInicial = iniciais?.[linha.chave] ?? '';
                          const podeRestaurar =
                            !aplicando &&
                            !bloqueado &&
                            (Boolean(valoresLinha.diferenca) || valorAtual !== valorInicial);
                          return (
                            <tr
                              key={linha.chave}
                              id={`${campoId}-linha-${linha.chave}`}
                              className={
                                pendente
                                  ? 'border-t border-border bg-muted/50'
                                  : 'border-t border-border'
                              }
                            >
                              <td className="px-2 py-1">
                                <label
                                  htmlFor={`${campoId}-${linha.chave}`}
                                  className="cursor-pointer"
                                >
                                  {linha.rotulo}
                                </label>
                              </td>
                              <td className="px-2 py-1 font-mono text-muted-foreground">
                                {valoresLinha.xml || '—'}
                              </td>
                              <td className="px-2 py-0.5">
                                <input
                                  id={`${campoId}-${linha.chave}`}
                                  className="erp-input w-full min-w-[7rem] font-mono text-xs"
                                  value={valorAtual}
                                  placeholder={valoresLinha.xml || '—'}
                                  inputMode={
                                    CAMPOS_DECIMAIS.has(linha.chave) ? 'decimal' : undefined
                                  }
                                  disabled={aplicando || bloqueado}
                                  onChange={(event) =>
                                    atualizarCampo(linha.chave, event.target.value)
                                  }
                                />
                              </td>
                              <td className="px-2 py-1 font-mono text-muted-foreground">
                                {valoresLinha.esperado || '—'}
                              </td>
                              <td className="px-2 py-1">
                                <span className="flex flex-wrap items-center gap-1">
                                  {pendente ? (
                                    <span className="erp-badge bg-muted text-muted-foreground text-[9px]">
                                      não salvo
                                    </span>
                                  ) : null}
                                  {valoresLinha.diferenca ? (
                                    <span
                                      className="erp-badge bg-muted text-muted-foreground text-[9px] font-mono"
                                      title={`XML ${valoresLinha.diferenca.valor_xml || '—'} → efetivo ${valoresLinha.diferenca.valor_efetivo || '—'}`}
                                    >
                                      {valoresLinha.diferenca.diferenca || '≠'}
                                    </span>
                                  ) : null}
                                  {valoresLinha.divergente ? (
                                    <span className="erp-badge-warning text-[9px]">vs regra</span>
                                  ) : null}
                                  {!pendente &&
                                  !valoresLinha.diferenca &&
                                  !valoresLinha.divergente ? (
                                    <span className="text-muted-foreground">—</span>
                                  ) : null}
                                </span>
                              </td>
                              <td className="px-2 py-1 text-right">
                                <button
                                  type="button"
                                  className="erp-btn-ghost erp-btn-sm whitespace-nowrap"
                                  disabled={!podeRestaurar}
                                  onClick={() => restaurarXml(linha, valoresLinha)}
                                >
                                  Restaurar XML
                                </button>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </TabsContent>
              ))}
            </Tabs>
          ) : null}

          <div className="space-y-1">
            <label htmlFor={`${campoId}-motivo`} className="text-xs text-muted-foreground">
              Observação (opcional)
            </label>
            <textarea
              id={`${campoId}-motivo`}
              className="erp-input w-full min-h-[68px]"
              value={motivo}
              placeholder={
                motivoSalvo || 'Descreva por que a classificação fiscal do XML será alterada'
              }
              disabled={aplicando || bloqueado}
              onChange={(event) => {
                setMotivo(event.target.value);
                setErroGeral('');
              }}
            />
            <p className="text-[11px] text-muted-foreground">
              Recomendado para auditoria, mas não obrigatório.
            </p>
          </div>

          {erroGeral ? (
            <p role="alert" className="text-sm text-destructive">
              {erroGeral}
            </p>
          ) : null}
        </div>

        <DialogFooter className="gap-2 sm:justify-between">
          <div className="min-w-0 text-xs">
            {pendentes.length > 0 ? (
              <>
                <p className="font-medium">Alterações não salvas ({pendentes.length})</p>
                <ul className="mt-1 flex flex-wrap gap-1">
                  {pendentes.map((pendente) => (
                    <li key={pendente.chave}>
                      <button
                        type="button"
                        className="erp-badge bg-muted text-muted-foreground text-[9px] hover:underline"
                        title={`${pendente.de || 'XML/regra'} → ${pendente.para || 'XML/regra'}`}
                        onClick={() => irParaCampo(pendente.chave)}
                      >
                        {pendente.rotulo}
                      </button>
                    </li>
                  ))}
                </ul>
                <p className="mt-1 text-muted-foreground">
                  Clique para ir ao campo; aplica no servidor ao confirmar.
                </p>
              </>
            ) : (
              <p className="text-muted-foreground">
                A grade mostra o estado salvo. Edite o valor efetivo para propor mudanças.
              </p>
            )}
          </div>
          <div className="flex shrink-0 gap-2">
            <button type="button" className="erp-btn-outline" disabled={aplicando} onClick={fechar}>
              Descartar
            </button>
            <button
              type="button"
              className="erp-btn-primary"
              disabled={!podeAplicar}
              onClick={() => void aplicar()}
            >
              {aplicando ? 'Aplicando…' : 'Aplicar Ajuste'}
            </button>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

type HistoricoProps = {
  open: boolean;
  itemId: number | null;
  numeroItem: number | string;
  onOpenChange: (open: boolean) => void;
};

export function FiscalHistoricoModal({ open, itemId, numeroItem, onOpenChange }: HistoricoProps) {
  const [dados, setDados] = useState<HistoricoAjustesFiscaisItem | null>(null);
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState('');

  useEffect(() => {
    if (!open || !itemId) {
      setDados(null);
      setErro('');
      return;
    }
    let cancelado = false;
    setCarregando(true);
    setErro('');
    void nfeEntradaConferenciaService
      .historicoFiscal(itemId)
      .then((data) => {
        if (!cancelado) setDados(data);
      })
      .catch((error) => {
        if (!cancelado) setErro(apiErrorMessage(error));
      })
      .finally(() => {
        if (!cancelado) setCarregando(false);
      });
    return () => {
      cancelado = true;
    };
  }, [open, itemId]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Histórico de ajustes fiscais — Item {numeroItem}</DialogTitle>
          <DialogDescription>
            Trilha de auditoria das alterações manuais de classificação fiscal deste item.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-3 text-sm">
          {carregando ? <p className="text-muted-foreground">Carregando histórico…</p> : null}

          {erro ? (
            <p role="alert" className="text-sm text-destructive">
              {erro}
            </p>
          ) : null}

          {!carregando && !erro && dados && dados.total === 0 ? (
            <p className="text-muted-foreground">Nenhum ajuste fiscal registrado para este item.</p>
          ) : null}

          {dados && dados.total > 0 ? (
            <ul className="space-y-2">
              {dados.ajustes.map((ajuste) => (
                <li key={ajuste.id} className="rounded-md border border-border p-3 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-medium">
                      {ROTULOS_CAMPOS[ajuste.campo] || ajuste.campo}
                    </span>
                    <span className="text-muted-foreground">
                      {formatarData(ajuste.criado_em)}
                    </span>
                  </div>
                  <p className="mt-1 font-mono">
                    {ajuste.valor_anterior || '—'} → {ajuste.valor_novo || '—'}
                  </p>
                  <p className="mt-1 text-muted-foreground">Motivo: {ajuste.motivo || '—'}</p>
                  <p className="text-muted-foreground">Usuário: {ajuste.usuario_nome || '—'}</p>
                </li>
              ))}
            </ul>
          ) : null}

          {dados?.motivo_ajuste_fiscal ? (
            <p className="text-xs text-muted-foreground">
              Última justificativa registrada: {dados.motivo_ajuste_fiscal}
            </p>
          ) : null}
        </div>

        <DialogFooter>
          <button type="button" className="erp-btn-outline" onClick={() => onOpenChange(false)}>
            Fechar
          </button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
