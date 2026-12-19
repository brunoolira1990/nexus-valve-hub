import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { FormShell } from '@/components/layout/FormShell';
import { FormField, FormSection } from '@/components/nexus/FormField';
import { TextInput } from '@/components/nexus/inputs';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { appContextoService } from '@/services/api/appContexto';
import { setAppContextoCache } from '@/hooks/useAppContexto';
import { apiErrorMessage } from '@/services/api/config';

/** Editar meus dados em página dedicada (Lote 1), no mesmo padrão de Alterar senha. */
export default function MinhaContaEditar() {
  const navigate = useNavigate();
  const [form, setForm] = useState({ email: '', telefone: '' });
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [emailError, setEmailError] = useState<string | undefined>(undefined);

  useEffect(() => {
    let active = true;
    void appContextoService
      .getMinhaConta()
      .then((data) => {
        if (!active) return;
        setAppContextoCache(data);
        setForm({
          email: data.usuario?.email ?? '',
          telefone: data.colaborador?.telefone ?? '',
        });
      })
      .catch((err) => {
        if (active) {
          setLoadError(
            apiErrorMessage(err, { fallback: 'Não foi possível carregar os seus dados.' }),
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const submit = async () => {
    if (!form.email.trim()) {
      setEmailError('Informe o e-mail.');
      return;
    }
    setEmailError(undefined);
    setSaving(true);
    setError(null);
    try {
      const res = await appContextoService.patchMinhaConta({
        email: form.email.trim(),
        telefone: form.telefone.trim(),
      });
      setAppContextoCache(res);
      toast.success(res.mensagem || 'Seus dados foram atualizados.');
      navigate('/minha-conta');
    } catch (err) {
      setError(apiErrorMessage(err, { fallback: 'Não foi possível salvar os seus dados.' }));
    } finally {
      setSaving(false);
    }
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    void submit();
  };

  if (loading) return <LoadingState variant="page" message="Carregando seus dados…" />;
  if (loadError) {
    return (
      <ErrorState
        title="Dados não carregados"
        message={loadError}
        onRetry={() => navigate('/minha-conta')}
      />
    );
  }

  return (
    <div className="mx-auto w-full max-w-[760px]">
      <FormShell
        titulo="Editar meus dados"
        subtitulo="Você pode atualizar e-mail e telefone. Nome, login, perfil e funções são administrados pelo Admin."
        onVoltar={() => navigate('/minha-conta')}
        acoesPrincipais={[
          {
            label: saving ? 'Salvando…' : 'Salvar meus dados',
            variant: 'primary',
            loading: saving,
            onClick: () => void submit(),
          },
        ]}
      >
        <form
          onSubmit={handleSubmit}
          className="nexus-card space-y-5 p-[var(--card-padding)]"
          noValidate
        >
          {error ? (
            <p
              role="alert"
              className="rounded-md border border-destructive/30 bg-destructive-soft px-3 py-2 text-sm text-destructive-soft-foreground"
            >
              {error}
            </p>
          ) : null}
          <FormSection columns={1}>
            <FormField label="E-mail" required error={emailError}>
              <TextInput
                type="email"
                autoComplete="email"
                value={form.email}
                onChange={(event) => setForm((current) => ({ ...current, email: event.target.value }))}
              />
            </FormField>
            <FormField label="Telefone" helperText="Opcional.">
              <TextInput
                type="tel"
                autoComplete="tel"
                value={form.telefone}
                onChange={(event) =>
                  setForm((current) => ({ ...current, telefone: event.target.value }))
                }
              />
            </FormField>
          </FormSection>
        </form>
      </FormShell>
    </div>
  );
}
