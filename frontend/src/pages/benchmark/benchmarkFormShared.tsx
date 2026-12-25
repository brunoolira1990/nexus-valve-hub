import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Trash2 } from 'lucide-react';
import { FormField, NexusButton } from '@/components/nexus';
import {
  DateInput,
  SelectInput,
  TextInput,
  TextareaInput,
} from '@/components/nexus/inputs';
import type { OpcaoLookup } from '@/services/api/benchmark';
import { mensagemErro } from './benchmarkShared';

/**
 * Formulários completos das funções benchmark: criar/editar/detalhe em
 * página dedicada, sem modal e sem submenu (padrão Onda 2). Empresa é
 * campo do formulário (multiempresa); RBAC é aplicado no backend.
 */

export const hojeIso = () => new Date().toISOString().slice(0, 10);

/** "1.234,56" -> 1234.56 (NaN se inválido). */
export function numeroCampo(valor: string): number {
  const limpo = valor.trim().replace(/\./g, '').replace(',', '.');
  return limpo === '' ? NaN : Number(limpo);
}

export function decimalCampo(valor: unknown): string {
  if (valor === null || valor === undefined || valor === '') return '';
  return String(valor).replace('.', ',');
}

export function useLookups(
  carregadores: Record<string, () => Promise<OpcaoLookup[]>>,
): Record<string, OpcaoLookup[]> {
  const [opcoes, setOpcoes] = useState<Record<string, OpcaoLookup[]>>({});
  useEffect(() => {
    let ativo = true;
    void Promise.all(
      Object.entries(carregadores).map(async ([chave, carregar]) => {
        try {
          return [chave, await carregar()] as const;
        } catch {
          return [chave, []] as const;
        }
      }),
    ).then((entradas) => {
      if (ativo) setOpcoes(Object.fromEntries(entradas));
    });
    return () => {
      ativo = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return opcoes;
}

export function CampoSelect({
  rotulo,
  valor,
  aoMudar,
  opcoes,
  obrigatorio,
  vazioLabel = 'Selecione…',
  ajuda,
}: {
  rotulo: string;
  valor: string;
  aoMudar: (valor: string) => void;
  opcoes: OpcaoLookup[];
  obrigatorio?: boolean;
  vazioLabel?: string;
  ajuda?: string;
}) {
  return (
    <FormField label={rotulo} required={obrigatorio} helperText={ajuda}>
      <SelectInput
        value={valor}
        onChange={(e) => aoMudar(e.target.value)}
        required={obrigatorio}
      >
        <option value="">{vazioLabel}</option>
        {opcoes.map((opcao) => (
          <option key={opcao.id} value={opcao.id}>
            {opcao.rotulo}
          </option>
        ))}
      </SelectInput>
    </FormField>
  );
}

export function CampoTexto({
  rotulo,
  valor,
  aoMudar,
  obrigatorio,
  ajuda,
  placeholder,
  maxLength,
}: {
  rotulo: string;
  valor: string;
  aoMudar: (valor: string) => void;
  obrigatorio?: boolean;
  ajuda?: string;
  placeholder?: string;
  maxLength?: number;
}) {
  return (
    <FormField label={rotulo} required={obrigatorio} helperText={ajuda}>
      <TextInput
        value={valor}
        onChange={(e) => aoMudar(e.target.value)}
        required={obrigatorio}
        placeholder={placeholder}
        maxLength={maxLength}
      />
    </FormField>
  );
}

export function CampoDecimal({
  rotulo,
  valor,
  aoMudar,
  obrigatorio,
  ajuda,
  placeholder = '0,00',
}: {
  rotulo: string;
  valor: string;
  aoMudar: (valor: string) => void;
  obrigatorio?: boolean;
  ajuda?: string;
  placeholder?: string;
}) {
  return (
    <FormField label={rotulo} required={obrigatorio} helperText={ajuda}>
      <TextInput
        value={valor}
        onChange={(e) => aoMudar(e.target.value)}
        required={obrigatorio}
        inputMode="decimal"
        placeholder={placeholder}
      />
    </FormField>
  );
}

export function CampoData({
  rotulo,
  valor,
  aoMudar,
  obrigatorio,
  ajuda,
}: {
  rotulo: string;
  valor: string;
  aoMudar: (valor: string) => void;
  obrigatorio?: boolean;
  ajuda?: string;
}) {
  return (
    <FormField label={rotulo} required={obrigatorio} helperText={ajuda}>
      <DateInput
        value={valor}
        onChange={(e) => aoMudar(e.target.value)}
        required={obrigatorio}
      />
    </FormField>
  );
}

export function CampoSimNao({
  rotulo,
  valor,
  aoMudar,
  ajuda,
}: {
  rotulo: string;
  valor: boolean;
  aoMudar: (valor: boolean) => void;
  ajuda?: string;
}) {
  return (
    <FormField label={rotulo} helperText={ajuda}>
      <SelectInput
        value={valor ? 'sim' : 'nao'}
        onChange={(e) => aoMudar(e.target.value === 'sim')}
      >
        <option value="sim">Sim</option>
        <option value="nao">Não</option>
      </SelectInput>
    </FormField>
  );
}

export function CampoObservacoes({
  valor,
  aoMudar,
}: {
  valor: string;
  aoMudar: (valor: string) => void;
}) {
  return (
    <FormField label="Observações" className="md:col-span-2">
      <TextareaInput value={valor} onChange={(e) => aoMudar(e.target.value)} rows={3} />
    </FormField>
  );
}

export function ResumoDetalhe({
  itens,
}: {
  itens: Array<{ rotulo: string; valor: ReactNode }>;
}) {
  return (
    <section className="nexus-card mb-4 p-5" aria-label="Resumo">
      <dl className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {itens.map((item) => (
          <div key={item.rotulo} className="min-w-0">
            <dt className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              {item.rotulo}
            </dt>
            <dd className="mt-0.5 truncate text-sm font-semibold text-nexus-petrol">
              {item.valor ?? '—'}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export function RodapeFormulario({
  listaHref,
  salvando,
  rotuloSalvar = 'Salvar',
  aoExcluir,
  excluindo,
}: {
  listaHref: string;
  salvando: boolean;
  rotuloSalvar?: string;
  aoExcluir?: () => void;
  excluindo?: boolean;
}) {
  return (
    <div className="mt-4 flex flex-wrap items-center gap-2.5">
      <NexusButton type="submit" variant="primary" disabled={salvando}>
        {salvando ? 'Salvando…' : rotuloSalvar}
      </NexusButton>
      <Link to={listaHref}>
        <NexusButton type="button" variant="outline">
          Voltar para a lista
        </NexusButton>
      </Link>
      {aoExcluir ? (
        <NexusButton
          type="button"
          variant="outline"
          className="ml-auto text-destructive"
          disabled={excluindo}
          onClick={aoExcluir}
        >
          <Trash2 className="h-4 w-4" /> {excluindo ? 'Excluindo…' : 'Excluir cadastro'}
        </NexusButton>
      ) : null}
    </div>
  );
}

export function useIdRota(): number | undefined {
  const { id } = useParams();
  const numero = id ? Number(id) : NaN;
  return Number.isFinite(numero) && numero > 0 ? numero : undefined;
}

export function useExcluir(
  excluir: (id: number) => Promise<void>,
  listaHref: string,
  confirmar: string,
) {
  const navigate = useNavigate();
  const [excluindo, setExcluindo] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const aoExcluir = async (id: number) => {
    if (!window.confirm(confirmar)) return;
    setExcluindo(true);
    setErro(null);
    try {
      await excluir(id);
      navigate(listaHref);
    } catch (err) {
      setErro(mensagemErro(err, 'Não foi possível excluir.'));
      setExcluindo(false);
    }
  };
  return { excluindo, erroExcluir: erro, aoExcluir };
}

