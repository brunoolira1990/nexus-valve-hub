import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { AlertTriangle, CheckCircle2 } from 'lucide-react';
import { formatCurrencyBRL } from '@/lib/formatBr';
import { formatDateBr } from '@/lib/dateBr';
import { formatApiErrors } from '@/lib/apiErrors';
import type { Valor } from '@/services/api/rh';

/** Helpers compartilhados do Módulo 12 Folha/RH: formatação pt-BR,
 * rótulos de enums do contrato, banners e carregamento com erro elegante. */

export const moeda = (valor: Valor): string => formatCurrencyBRL(valor ?? 0);

export const numero = (valor: Valor): number => {
  const n = Number(valor ?? 0);
  return Number.isFinite(n) ? n : 0;
};

export const dataBr = (valor?: string | null): string => (valor ? formatDateBr(valor) : '—');

export const hora = (valor?: string | null): string => (valor ? valor.slice(0, 5) : '—');

const MESES = [
  'janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho',
  'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro',
];

export function competenciaRotulo(ano?: number, mes?: number): string {
  if (!ano || !mes || mes < 1 || mes > 12) return '—';
  return `${MESES[mes - 1]}/${ano}`;
}

/** Competência vinda como "2026-12" ou "12/2026" vira "dezembro/2026". */
export function competenciaTexto(valor?: string | null): string {
  const s = (valor || '').trim();
  const iso = /^(\d{4})-(\d{1,2})/.exec(s);
  if (iso) return competenciaRotulo(Number(iso[1]), Number(iso[2]));
  const br = /^(\d{1,2})\/(\d{4})$/.exec(s);
  if (br) return competenciaRotulo(Number(br[2]), Number(br[1]));
  return s || '—';
}

const ROTULOS: Record<string, string> = {
  // vínculo
  ATIVO: 'Ativo',
  AFASTADO: 'Afastado',
  FERIAS: 'Em férias',
  DESLIGADO: 'Desligado',
  INATIVO: 'Inativo',
  CLT: 'CLT',
  PJ: 'PJ',
  ESTAGIO: 'Estágio',
  TEMPORARIO: 'Temporário',
  AUTONOMO: 'Autônomo',
  // folha
  MENSAL: 'Mensal',
  DECIMO_TERCEIRO: '13º salário',
  DECIMO_TERCEIRO_1: '13º salário — 1ª parcela',
  DECIMO_TERCEIRO_2: '13º salário — 2ª parcela',
  RESCISAO: 'Rescisão',
  ADIANTAMENTO: 'Adiantamento',
  ABERTA: 'Aberta',
  CALCULADA: 'Calculada',
  FECHADA: 'Fechada',
  PAGA: 'Paga',
  CANCELADA: 'Cancelada',
  // férias
  PROGRAMADA: 'Programada',
  APROVADA: 'Aprovada',
  GOZADA: 'Gozada',
  // obrigações / provisões
  PENDENTE: 'Pendente',
  CONFERIDA: 'Conferida',
  ENTREGUE: 'Entregue',
  ATRASADA: 'Atrasada',
  ESOCIAL_S1200: 'eSocial S-1200 (remuneração)',
  ESOCIAL_S1210: 'eSocial S-1210 (pagamentos)',
  ESOCIAL_S2299: 'eSocial S-2299 (desligamento)',
  REINF_R4010: 'EFD-Reinf R-4010',
  REINF: 'EFD-Reinf',
  DCTFWEB: 'DCTFWeb',
  FGTS_DIGITAL: 'FGTS Digital',
  FERIAS_PROVISAO: 'Provisão de férias',
  DECIMO_TERCEIRO_PROVISAO: 'Provisão de 13º',
  // tabelas / rubricas / benefícios
  INSS: 'INSS',
  IRRF: 'IRRF',
  FGTS: 'FGTS',
  PARAMETROS: 'Parâmetros da folha',
  SALARIO_FAMILIA: 'Salário-família',
  PROVENTO: 'Provento',
  DESCONTO: 'Desconto',
  VT: 'Vale-transporte',
  VR: 'Vale-refeição',
  VA: 'Vale-alimentação',
  SAUDE: 'Plano de saúde',
  ODONTO: 'Plano odontológico',
  SEGURO_VIDA: 'Seguro de vida',
  OUTRO: 'Outro',
  MANUAL: 'Manual',
  IMPORTADO: 'Importado',
  // rescisão
  SEM_JUSTA_CAUSA: 'Sem justa causa',
  COM_JUSTA_CAUSA: 'Com justa causa',
  PEDIDO_DEMISSAO: 'Pedido de demissão',
  ACORDO: 'Acordo entre as partes',
  TERMINO_CONTRATO: 'Término de contrato',
};

export function rotulo(valor?: string | null): string {
  const s = (valor || '').trim();
  if (!s) return '—';
  if (ROTULOS[s]) return ROTULOS[s];
  const limpo = s.replace(/_/g, ' ').toLowerCase();
  return limpo.charAt(0).toUpperCase() + limpo.slice(1);
}

export function mensagemErro(err: unknown, fallback = 'Não foi possível concluir. Tente de novo.'): string {
  try {
    const mensagens = formatApiErrors(err).filter(Boolean);
    if (mensagens.length > 0) return mensagens.join(' ');
  } catch {
    /* cai no fallback */
  }
  return fallback;
}

/** Carrega dados tratando erro sem quebrar a tela. */
export function useDados<T>(buscar: () => Promise<T>, deps: unknown[] = []) {
  const [dados, setDados] = useState<T | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);

  const recarregar = useCallback(async () => {
    setCarregando(true);
    try {
      setDados(await buscar());
      setErro(null);
    } catch (err) {
      setErro(mensagemErro(err, 'Não foi possível carregar os dados. Tente recarregar.'));
    } finally {
      setCarregando(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => {
    void recarregar();
  }, [recarregar]);

  return { dados, carregando, erro, recarregar, setDados };
}

export function BannerErro({ mensagem }: { mensagem?: string | null }) {
  if (!mensagem) return null;
  return (
    <div role="alert" className="mb-3.5 flex gap-2.5 rounded-2xl border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
      <span>{mensagem}</span>
    </div>
  );
}

export function BannerSucesso({ mensagem }: { mensagem?: string | null }) {
  if (!mensagem) return null;
  return (
    <div role="status" className="mb-3.5 flex gap-2.5 rounded-2xl border border-primary/30 bg-primary/10 px-4 py-3 text-sm text-nexus-petrol">
      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden />
      <span>{mensagem}</span>
    </div>
  );
}

export function BannerAviso({ children }: { children: ReactNode }) {
  return (
    <div className="mb-3.5 flex gap-2.5 rounded-2xl border border-warning/50 bg-warning-soft px-4 py-3 text-sm text-warning-soft-foreground">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
      <span>{children}</span>
    </div>
  );
}

/** Cartão de seção das telas de detalhe (360) e painéis. */
export function SecaoCard({
  titulo,
  descricao,
  acoes,
  children,
  className = '',
}: {
  titulo: string;
  descricao?: string;
  acoes?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`nexus-card p-5 ${className}`} aria-label={titulo}>
      <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-display text-[15px] font-semibold text-nexus-petrol">{titulo}</h2>
          {descricao ? <p className="mt-0.5 text-xs text-muted-foreground">{descricao}</p> : null}
        </div>
        {acoes}
      </div>
      {children}
    </section>
  );
}

export function CampoDetalhe({ rotulo: nome, valor }: { rotulo: string; valor: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">{nome}</dt>
      <dd className="mt-0.5 truncate text-sm font-medium text-nexus-petrol" title={typeof valor === 'string' ? valor : undefined}>
        {valor ?? '—'}
      </dd>
    </div>
  );
}

export const OPCOES_STATUS_VINCULO = [
  { value: 'ATIVO', label: 'Ativos' },
  { value: 'AFASTADO', label: 'Afastados' },
  { value: 'FERIAS', label: 'Em férias' },
  { value: 'DESLIGADO', label: 'Desligados' },
];

export const OPCOES_TIPO_CONTRATO = ['CLT', 'PJ', 'ESTAGIO', 'TEMPORARIO', 'AUTONOMO'].map((v) => ({
  value: v,
  label: rotulo(v),
}));

export const OPCOES_TIPO_FOLHA = ['MENSAL', 'ADIANTAMENTO', 'DECIMO_TERCEIRO_1', 'DECIMO_TERCEIRO_2', 'FERIAS', 'RESCISAO'].map(
  (v) => ({ value: v, label: rotulo(v) }),
);

export const OPCOES_STATUS_FOLHA = ['ABERTA', 'CALCULADA', 'FECHADA'].map((v) => ({
  value: v,
  label: rotulo(v),
}));

export const OPCOES_TIPO_BENEFICIO = ['VT', 'VR', 'VA', 'SAUDE', 'ODONTO', 'SEGURO_VIDA', 'OUTRO'].map((v) => ({
  value: v,
  label: rotulo(v),
}));

export const OPCOES_TIPO_TABELA = ['INSS', 'IRRF', 'FGTS', 'PARAMETROS'].map((v) => ({
  value: v,
  label: rotulo(v),
}));

export const OPCOES_TIPO_OBRIGACAO = ['ESOCIAL_S1200', 'ESOCIAL_S1210', 'ESOCIAL_S2299', 'REINF_R4010', 'FGTS_DIGITAL', 'DCTFWEB'].map(
  (v) => ({ value: v, label: rotulo(v) }),
);

export const competenciaAtual = () => {
  const hoje = new Date();
  return { ano: hoje.getFullYear(), mes: hoje.getMonth() + 1 };
};

/** "1234,56" ou "1.234,56" digitado -> "1234.56" para a API. */
export function decimalApi(valor: string): string {
  const limpo = valor.trim().replace(/\./g, '').replace(',', '.');
  return limpo === '' ? '0' : limpo;
}

export function decimalCampo(valor: Valor): string {
  if (valor === null || valor === undefined || valor === '') return '';
  return String(valor).replace('.', ',');
}
