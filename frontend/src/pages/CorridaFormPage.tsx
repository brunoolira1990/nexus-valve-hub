import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { FormShell } from '@/components/layout/FormShell';
import { FormField, FormSection } from '@/components/nexus/FormField';
import { DateInput, NumberInput, SelectInput, TextInput } from '@/components/nexus/inputs';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { ConfirmacaoRegistroPage } from '@/pages/confirmacao/ConfirmacaoRegistroPage';
import { corridasService } from '@/services/api/corridas';
import { apiErrorMessage } from '@/services/api/config';
import type { ComposicaoQuimica, Corrida, Impacto, Tracao } from '@/types';

/** Corrida/lote técnico em página dedicada (Lote 1), sem modal. */

const chemKeys: (keyof ComposicaoQuimica)[] = [
  'C', 'Mn', 'P', 'S', 'Si', 'Ni', 'Cr', 'Mo', 'Cu', 'V', 'Nb', 'Al',
  'Ti', 'N', 'Zn', 'Fe', 'Sn', 'Pb', 'Ca', 'Ta', 'W', 'Li', 'CO',
];

const emptyComp: ComposicaoQuimica = {
  C: 0, Mn: 0, P: 0, S: 0, Si: 0, Ni: 0, Cr: 0, Mo: 0, Cu: 0, V: 0, Nb: 0, Al: 0,
  Ti: 0, N: 0, Zn: 0, Fe: 0, Sn: 0, Pb: 0, Ca: 0, Ta: 0, W: 0, Li: 0, CO: 0,
};
const emptyTrac: Tracao = {
  norma: '', corpo_prova: '', direcao: '', posicao: '', temperatura: 0,
  limite_escoamento: 0, limite_resistencia: 0, alongamento: 0, estriccao: 0,
  dureza: '', tratamento_termico: '',
};
const emptyImp: Impacto = {
  norma: '', corpo_prova: '', direcao: '', posicao: '', temperatura: 0,
  valor_a: 0, valor_b: 0, valor_c: 0, media: 0,
};

export default function CorridaFormPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const corridaId = id ? Number(id) : null;
  const isEdit = corridaId != null && Number.isFinite(corridaId);

  const [form, setForm] = useState({
    numero: '', produto_id: 1, produto_nome: '', fornecedor_id: 1,
    fornecedor_nome: '', data_recebimento: '', nf_entrada: '',
  });
  const [comp, setComp] = useState<ComposicaoQuimica>({ ...emptyComp });
  const [trac, setTrac] = useState<Tracao>({ ...emptyTrac });
  const [imp, setImp] = useState<Impacto>({ ...emptyImp });
  const [loading, setLoading] = useState(isEdit);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [numeroError, setNumeroError] = useState<string | undefined>(undefined);

  useEffect(() => {
    if (!isEdit || !corridaId) return;
    let active = true;
    setLoading(true);
    void corridasService
      .getById(corridaId)
      .then((corrida) => {
        if (!active) return;
        setForm({
          numero: corrida.numero,
          produto_id: corrida.produto_id,
          produto_nome: corrida.produto_nome,
          fornecedor_id: corrida.fornecedor_id,
          fornecedor_nome: corrida.fornecedor_nome,
          data_recebimento: corrida.data_recebimento,
          nf_entrada: corrida.nf_entrada,
        });
        setComp({ ...emptyComp, ...corrida.composicao_quimica });
        setTrac({ ...emptyTrac, ...corrida.tracao });
        setImp({ ...emptyImp, ...corrida.impacto });
      })
      .catch((err) => {
        if (active) {
          setLoadError(apiErrorMessage(err, { fallback: 'Não foi possível carregar a corrida.' }));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [isEdit, corridaId]);

  const submit = async () => {
    if (!form.numero.trim()) {
      setNumeroError('Informe o número da corrida.');
      return;
    }
    setNumeroError(undefined);
    setSaving(true);
    setSaveError(null);
    const data = { ...form, composicao_quimica: comp, tracao: trac, impacto: imp };
    try {
      if (isEdit && corridaId) {
        await corridasService.update(corridaId, data);
        toast.success('Corrida atualizada.');
      } else {
        await corridasService.create(data as Omit<Corrida, 'id'>);
        toast.success('Corrida criada.');
      }
      navigate('/corridas');
    } catch (err) {
      setSaveError(apiErrorMessage(err, { fallback: 'Não foi possível salvar a corrida.' }));
    } finally {
      setSaving(false);
    }
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    void submit();
  };

  if (loading) return <LoadingState variant="page" message="Carregando corrida…" />;
  if (loadError) {
    return (
      <ErrorState
        title="Corrida não carregada"
        message={loadError}
        onRetry={() => navigate('/corridas')}
      />
    );
  }

  return (
    <FormShell
      titulo={isEdit ? 'Editar corrida' : 'Nova corrida'}
      subtitulo="Corrida/lote técnico, composição química e ensaios de tração e impacto."
      onVoltar={() => navigate('/corridas')}
      acoesPrincipais={[
        {
          label: saving ? 'Salvando…' : isEdit ? 'Salvar corrida' : 'Criar corrida',
          variant: 'primary',
          loading: saving,
          onClick: () => void submit(),
        },
      ]}
    >
      <form onSubmit={handleSubmit} className="space-y-5" noValidate>
        {saveError ? (
          <p
            role="alert"
            className="rounded-md border border-destructive/30 bg-destructive-soft px-3 py-2 text-sm text-destructive-soft-foreground"
          >
            {saveError}
          </p>
        ) : null}

        <section className="nexus-card space-y-5 p-[var(--card-padding)]">
          <FormSection title="Identificação" columns={2}>
            <FormField label="Número da corrida" required error={numeroError}>
              <TextInput
                value={form.numero}
                onChange={(event) => setForm((current) => ({ ...current, numero: event.target.value }))}
              />
            </FormField>
            <FormField label="Produto">
              <SelectInput
                value={form.produto_id}
                onChange={(event) =>
                  setForm((current) => ({ ...current, produto_id: Number(event.target.value) }))
                }
              >
                <option value={1}>Válvula Gaveta 2&quot;</option>
                <option value={2}>Válvula Esfera 4&quot;</option>
                <option value={3}>Conexão WeldoFit 3&quot;x2&quot;</option>
              </SelectInput>
            </FormField>
            <FormField label="Fornecedor">
              <SelectInput
                value={form.fornecedor_id}
                onChange={(event) =>
                  setForm((current) => ({ ...current, fornecedor_id: Number(event.target.value) }))
                }
              >
                <option value={1}>Tupy S.A.</option>
                <option value={2}>Vallourec</option>
              </SelectInput>
            </FormField>
            <FormField label="Data de recebimento">
              <DateInput
                value={form.data_recebimento}
                onChange={(event) =>
                  setForm((current) => ({ ...current, data_recebimento: event.target.value }))
                }
              />
            </FormField>
            <FormField label="NF de entrada">
              <TextInput
                value={form.nf_entrada}
                onChange={(event) =>
                  setForm((current) => ({ ...current, nf_entrada: event.target.value }))
                }
              />
            </FormField>
          </FormSection>
        </section>

        <section className="nexus-card space-y-5 p-[var(--card-padding)]">
          <FormSection title="Composição química" columns={3}>
            {chemKeys.map((key) => (
              <FormField key={key} label={key}>
                <NumberInput
                  step="0.001"
                  value={comp[key]}
                  onChange={(event) =>
                    setComp((current) => ({ ...current, [key]: Number(event.target.value) }))
                  }
                />
              </FormField>
            ))}
          </FormSection>
        </section>

        <section className="nexus-card space-y-5 p-[var(--card-padding)]">
          <FormSection title="Tração" columns={3}>
            <FormField label="Norma">
              <TextInput value={trac.norma} onChange={(e) => setTrac((c) => ({ ...c, norma: e.target.value }))} />
            </FormField>
            <FormField label="Corpo de prova">
              <TextInput value={trac.corpo_prova} onChange={(e) => setTrac((c) => ({ ...c, corpo_prova: e.target.value }))} />
            </FormField>
            <FormField label="Direção">
              <TextInput value={trac.direcao} onChange={(e) => setTrac((c) => ({ ...c, direcao: e.target.value }))} />
            </FormField>
            <FormField label="Posição">
              <TextInput value={trac.posicao} onChange={(e) => setTrac((c) => ({ ...c, posicao: e.target.value }))} />
            </FormField>
            <FormField label="Temperatura">
              <NumberInput value={trac.temperatura} onChange={(e) => setTrac((c) => ({ ...c, temperatura: Number(e.target.value) }))} />
            </FormField>
            <FormField label="Lim. escoamento (MPa)">
              <NumberInput value={trac.limite_escoamento} onChange={(e) => setTrac((c) => ({ ...c, limite_escoamento: Number(e.target.value) }))} />
            </FormField>
            <FormField label="Lim. resistência (MPa)">
              <NumberInput value={trac.limite_resistencia} onChange={(e) => setTrac((c) => ({ ...c, limite_resistencia: Number(e.target.value) }))} />
            </FormField>
            <FormField label="Alongamento %">
              <NumberInput value={trac.alongamento} onChange={(e) => setTrac((c) => ({ ...c, alongamento: Number(e.target.value) }))} />
            </FormField>
            <FormField label="Estricção %">
              <NumberInput value={trac.estriccao} onChange={(e) => setTrac((c) => ({ ...c, estriccao: Number(e.target.value) }))} />
            </FormField>
            <FormField label="Dureza">
              <TextInput value={trac.dureza} onChange={(e) => setTrac((c) => ({ ...c, dureza: e.target.value }))} />
            </FormField>
            <FormField label="Tratamento térmico">
              <TextInput value={trac.tratamento_termico} onChange={(e) => setTrac((c) => ({ ...c, tratamento_termico: e.target.value }))} />
            </FormField>
          </FormSection>
        </section>

        <section className="nexus-card space-y-5 p-[var(--card-padding)]">
          <FormSection title="Impacto" columns={3}>
            <FormField label="Norma">
              <TextInput value={imp.norma} onChange={(e) => setImp((c) => ({ ...c, norma: e.target.value }))} />
            </FormField>
            <FormField label="Corpo de prova">
              <TextInput value={imp.corpo_prova} onChange={(e) => setImp((c) => ({ ...c, corpo_prova: e.target.value }))} />
            </FormField>
            <FormField label="Direção">
              <TextInput value={imp.direcao} onChange={(e) => setImp((c) => ({ ...c, direcao: e.target.value }))} />
            </FormField>
            <FormField label="Posição">
              <TextInput value={imp.posicao} onChange={(e) => setImp((c) => ({ ...c, posicao: e.target.value }))} />
            </FormField>
            <FormField label="Temperatura">
              <NumberInput value={imp.temperatura} onChange={(e) => setImp((c) => ({ ...c, temperatura: Number(e.target.value) }))} />
            </FormField>
            <FormField label="Valor A">
              <NumberInput value={imp.valor_a} onChange={(e) => setImp((c) => ({ ...c, valor_a: Number(e.target.value) }))} />
            </FormField>
            <FormField label="Valor B">
              <NumberInput value={imp.valor_b} onChange={(e) => setImp((c) => ({ ...c, valor_b: Number(e.target.value) }))} />
            </FormField>
            <FormField label="Valor C">
              <NumberInput value={imp.valor_c} onChange={(e) => setImp((c) => ({ ...c, valor_c: Number(e.target.value) }))} />
            </FormField>
            <FormField label="Média">
              <NumberInput value={imp.media} onChange={(e) => setImp((c) => ({ ...c, media: Number(e.target.value) }))} />
            </FormField>
          </FormSection>
        </section>

      </form>
    </FormShell>
  );
}

export function CorridaExcluirPage() {
  return (
    <ConfirmacaoRegistroPage
      title="Excluir corrida"
      confirmLabel="Excluir corrida"
      backPath="/corridas"
      successMessage="Corrida excluída."
      loadErrorFallback="Não foi possível carregar a corrida."
      confirmErrorFallback="Não foi possível excluir a corrida."
      consequences={[
        'A corrida/lote técnico sai do catálogo, com a composição e os ensaios registrados.',
        'Se houver vínculos que impeçam a exclusão, o sistema mostra o erro nesta página e nada é excluído.',
      ]}
      load={async (id) => {
        const corrida = await corridasService.getById(id);
        return {
          titulo: `Corrida ${corrida.numero}`,
          descricao: (
            <dl className="grid gap-1 sm:grid-cols-3">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Produto</dt>
                <dd>{corrida.produto_nome || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">Fornecedor</dt>
                <dd>{corrida.fornecedor_nome || '—'}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide">NF de entrada</dt>
                <dd>{corrida.nf_entrada || '—'}</dd>
              </div>
            </dl>
          ),
        };
      }}
      onConfirm={(id) => corridasService.delete(id)}
    />
  );
}
