import { useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Save, Trash2 } from 'lucide-react';
import { Badge } from '@/components/nexus';
import { FormShell } from '@/components/layout/FormShell';
import { Cadastro360Panel } from '@/components/cadastros/Cadastro360Panel';
import { LoadingState } from '@/components/pattern/PageStates';
import { transportadorasService } from '@/services/api/transportadoras';
import { apiErrorMessage } from '@/services/api/config';
import type { Transportadora } from '@/types';
import {
  TransportadoraForm,
  transportadoraToFormValues,
  type TransportadoraFormHandle,
  type TransportadoraFormInput,
} from './TransportadoraForm';

/** Criar/editar transportadora em página dedicada no FormShell oficial. */
const TransportadoraFormPage = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const isEdit = Boolean(id);

  const [loading, setLoading] = useState(isEdit);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [formKey, setFormKey] = useState(0);
  const [defaults, setDefaults] = useState<TransportadoraFormInput>(() => transportadoraToFormValues({}));
  const formRef = useRef<TransportadoraFormHandle>(null);

  useEffect(() => {
    if (!isEdit) {
      setDefaults(transportadoraToFormValues({}));
      setLoading(false);
      return;
    }
    let cancelled = false;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const t = await transportadorasService.getById(Number(id));
        if (!cancelled) {
          setDefaults(transportadoraToFormValues(t));
          setFormKey((k) => k + 1);
        }
      } catch (e) {
        if (!cancelled) setError(apiErrorMessage(e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [id, isEdit]);

  const handleSubmit = async (payload: Omit<Transportadora, 'id'>) => {
    setSaving(true);
    setError(null);
    try {
      if (isEdit) await transportadorasService.update(Number(id), payload);
      else await transportadorasService.create(payload);
      navigate('/transportadoras');
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  const titulo = defaults.razao_social.trim()
    ? [defaults.razao_social.trim(), defaults.cnpj.trim()].filter(Boolean).join(' — ')
    : isEdit
      ? 'Editar transportadora'
      : 'Nova transportadora';

  return (
    <FormShell
      titulo={titulo}
      meta={
        <Badge variant={defaults.ativo ? 'success' : 'neutral'}>
          {defaults.ativo ? 'Ativa' : 'Inativa'}
        </Badge>
      }
      acoesPrincipais={[
        {
          label: 'Salvar',
          icon: <Save className="h-4 w-4 mr-2" aria-hidden />,
          variant: 'primary',
          loading: saving,
          onClick: () => formRef.current?.salvar(),
        },
      ]}
      acoesSecundarias={[
        {
          label: 'Descartar',
          icon: <Trash2 className="h-4 w-4 mr-2" aria-hidden />,
          onClick: () => navigate('/transportadoras'),
        },
      ]}
      onVoltar={() => navigate('/transportadoras')}
    >
      {error && !loading && (
        <div
          className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
          role="alert"
        >
          {error}
        </div>
      )}
      {isEdit && !loading ? (
        <Cadastro360Panel path="transportadoras/" id={Number(id)} />
      ) : null}
      {loading ? (
        <LoadingState message="Carregando transportadora…" />
      ) : (
        <TransportadoraForm
          ref={formRef}
          key={formKey}
          defaultValues={defaults}
          onSubmit={handleSubmit}
        />
      )}
    </FormShell>
  );
};

export default TransportadoraFormPage;
