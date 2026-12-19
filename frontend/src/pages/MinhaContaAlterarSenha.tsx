import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { FormShell } from '@/components/layout/FormShell';
import { FormField, FormSection } from '@/components/nexus/FormField';
import { PasswordInput } from '@/components/nexus/inputs';
import { minhaContaService } from '@/services/api/minhaConta';
import { apiErrorMessage } from '@/services/api/config';

type FieldErrors = Partial<Record<'senha_atual' | 'nova_senha' | 'confirmar_senha', string>>;

/** Formulário de referência: FormShell único + FormField acessível, sem rail. */
export default function MinhaContaAlterarSenha() {
  const navigate = useNavigate();
  const [form, setForm] = useState({ senha_atual: '', nova_senha: '', confirmar_senha: '' });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});

  const submit = async () => {
    const nextErrors: FieldErrors = {};
    if (!form.senha_atual) nextErrors.senha_atual = 'Informe a senha atual.';
    if (!form.nova_senha) nextErrors.nova_senha = 'Informe a nova senha.';
    if (!form.confirmar_senha) {
      nextErrors.confirmar_senha = 'Confirme a nova senha.';
    } else if (form.nova_senha !== form.confirmar_senha) {
      nextErrors.confirmar_senha = 'Nova senha e confirmação não conferem.';
    }
    setFieldErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    setLoading(true);
    setError(null);
    try {
      const response = await minhaContaService.alterarSenha(form);
      toast.success(response.mensagem || 'Senha alterada com sucesso.');
      setForm({ senha_atual: '', nova_senha: '', confirmar_senha: '' });
    } catch (err) {
      setError(apiErrorMessage(err, { fallback: 'Não foi possível alterar a senha.' }));
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    void submit();
  };

  return (
    <div className="mx-auto w-full max-w-[760px]">
      <FormShell
        titulo="Alterar senha"
        subtitulo="Troque sua senha informando a senha atual."
        onVoltar={() => navigate('/minha-conta')}
        acoesPrincipais={[
          {
            label: loading ? 'Alterando…' : 'Alterar senha',
            variant: 'primary',
            loading,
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
            <FormField label="Senha atual" required error={fieldErrors.senha_atual}>
              <PasswordInput
                autoComplete="current-password"
                value={form.senha_atual}
                onChange={(event) =>
                  setForm((current) => ({ ...current, senha_atual: event.target.value }))
                }
              />
            </FormField>
            <FormField
              label="Nova senha"
              required
              error={fieldErrors.nova_senha}
              helperText="Use uma senha que você não usa em outros sistemas."
            >
              <PasswordInput
                autoComplete="new-password"
                value={form.nova_senha}
                onChange={(event) =>
                  setForm((current) => ({ ...current, nova_senha: event.target.value }))
                }
              />
            </FormField>
            <FormField label="Confirmar nova senha" required error={fieldErrors.confirmar_senha}>
              <PasswordInput
                autoComplete="new-password"
                value={form.confirmar_senha}
                onChange={(event) =>
                  setForm((current) => ({ ...current, confirmar_senha: event.target.value }))
                }
              />
            </FormField>
          </FormSection>
          <button type="submit" className="sr-only">
            Alterar senha
          </button>
        </form>
      </FormShell>
    </div>
  );
}
