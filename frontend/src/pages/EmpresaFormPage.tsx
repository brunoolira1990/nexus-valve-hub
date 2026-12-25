import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Save } from 'lucide-react';
import { toast } from 'sonner';
import { FormShell } from '@/components/layout/FormShell';
import { Cadastro360Panel } from '@/components/cadastros/Cadastro360Panel';
import { FormField, FormSection } from '@/components/nexus/FormField';
import { NexusButton } from '@/components/nexus';
import { ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { empresasService } from '@/services/api/empresas';
import { nfeNumeracoesService, type NFeNumeracaoConfig } from '@/services/api/fiscal';
import { consultaCep, consultaCnpj } from '@/services/api/consulta';
import { apiErrorMessage } from '@/services/api/config';
import { EmpresaNfeAmbienteSelector } from '@/components/cadastros/EmpresaNfeAmbienteSelector';
import { NFeInutilizacaoPanel } from '@/components/fiscal/NFeInutilizacaoModal';
import type { NfeAmbienteEmpresa } from '@/lib/empresaNfeAmbiente';
import { isValidCnpj, normalizeCnpj } from '@/lib/cnpj';
import { formatCnpj } from '@/lib/masks';
import type { Empresa } from '@/types';
import { UFS } from '@/types';

const emptyEmpresa: Omit<Empresa, 'id'> = {
  razao_social: '', nome_fantasia: '', cnpj: '', ie: '', im: '',
  regime_tributario: 'Lucro Presumido',
  logradouro: '', numero: '', complemento: '', bairro: '', cidade: '',
  uf: 'SC', cep: '', telefone: '', email: '', site: '',
  empresa_pai_id: null, senha_certificado: '', nfe_ambiente: 'homologacao',
};

/**
 * Criar/editar empresa em página dedicada (Lote 2): FormShell + FormField,
 * certificado e numeração NF-e como seções da própria página. Alteração de
 * numeração em produção e inutilização confirmam em seção dedicada, sem
 * janela sobreposta e sem perder o estado do formulário.
 */
export default function EmpresaFormPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const empresaId = id ? Number(id) : null;
  const isEdit = empresaId != null && Number.isFinite(empresaId);

  const [form, setForm] = useState<Omit<Empresa, 'id'>>({ ...emptyEmpresa });
  const [empresasOptions, setEmpresasOptions] = useState<Empresa[]>([]);
  const [certFile, setCertFile] = useState<File | null>(null);
  const [logoFile, setLogoFile] = useState<File | null>(null);
  const [logoPreview, setLogoPreview] = useState<string | null>(null);
  const [loading, setLoading] = useState(isEdit);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [numeracoes, setNumeracoes] = useState<NFeNumeracaoConfig[]>([]);
  const [numeracaoLoading, setNumeracaoLoading] = useState(false);
  const [confirmandoNumeracaoId, setConfirmandoNumeracaoId] = useState<number | null>(null);
  const [salvandoNumeracaoId, setSalvandoNumeracaoId] = useState<number | null>(null);
  const [inutilizacaoConfigId, setInutilizacaoConfigId] = useState<number | null>(null);

  const f = (key: keyof typeof form, val: string | number | null) =>
    setForm((prev) => ({ ...prev, [key]: val }));

  useEffect(() => {
    empresasService.getAll({ limit: 100 }).then(setEmpresasOptions).catch(() => setEmpresasOptions([]));
  }, []);

  useEffect(() => {
    if (!isEdit || !empresaId) return;
    let active = true;
    setLoading(true);
    empresasService
      .getById(empresaId)
      .then((empresa) => {
        if (!active) return;
        setForm({
          ...empresa,
          cnpj: formatCnpj(empresa.cnpj ?? ''),
          senha_certificado: '',
          nfe_ambiente: (empresa.nfe_ambiente || 'homologacao') as NfeAmbienteEmpresa,
        });
        setLogoPreview(typeof empresa.logotipo === 'string' ? empresa.logotipo : null);
      })
      .catch((err) => {
        if (active) setLoadError(apiErrorMessage(err, { fallback: 'Não foi possível carregar a empresa.' }));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [isEdit, empresaId]);

  const carregarNumeracoes = async () => {
    if (!empresaId) return;
    setNumeracaoLoading(true);
    try {
      setNumeracoes(await nfeNumeracoesService.listByEmpresa(empresaId));
    } catch {
      setNumeracoes([]);
    } finally {
      setNumeracaoLoading(false);
    }
  };

  useEffect(() => {
    if (isEdit) void carregarNumeracoes();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isEdit, empresaId]);

  useEffect(() => {
    if (!logoFile) return;
    const objectUrl = URL.createObjectURL(logoFile);
    setLogoPreview(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [logoFile]);

  const handleSave = async () => {
    setSaving(true);
    setFormError(null);
    try {
      const files = { cert: certFile, logo: logoFile };
      if (isEdit && empresaId) {
        await empresasService.update(empresaId, form, files);
        toast.success('Empresa atualizada com sucesso.');
        navigate('/empresas');
      } else {
        const criada = await empresasService.create(form, files);
        toast.success('Empresa criada com sucesso.');
        navigate(`/empresas/${criada.id}/editar`, { replace: true });
      }
    } catch (error: unknown) {
      setFormError(apiErrorMessage(error));
    } finally {
      setSaving(false);
    }
  };

  const handleCepBlur = async () => {
    const cep = (form.cep || '').replace(/\D/g, '');
    if (cep.length !== 8) return;
    try {
      setFormError(null);
      const { data } = await consultaCep(cep);
      setForm((prev) => ({
        ...prev,
        logradouro: data.logradouro || prev.logradouro,
        bairro: data.bairro || prev.bairro,
        cidade: data.cidade || prev.cidade,
        uf: data.uf || prev.uf,
        cep: data.cep || prev.cep,
      }));
    } catch (error: unknown) {
      setFormError(apiErrorMessage(error));
    }
  };

  const handleCnpjBlur = async () => {
    const cnpj = normalizeCnpj(form.cnpj || '');
    if (cnpj.length !== 14 || !isValidCnpj(cnpj)) return;
    try {
      setFormError(null);
      const { data } = await consultaCnpj(cnpj);
      setForm((prev) => ({
        ...prev,
        razao_social: data.razao_social || prev.razao_social,
        nome_fantasia: data.nome_fantasia || prev.nome_fantasia,
        logradouro: data.logradouro || prev.logradouro,
        numero: data.numero || prev.numero,
        complemento: data.complemento || prev.complemento,
        bairro: data.bairro || prev.bairro,
        cidade: data.cidade || prev.cidade,
        uf: data.uf || prev.uf,
        cep: data.cep || prev.cep,
        telefone: data.telefone || prev.telefone,
      }));
    } catch (error: unknown) {
      setFormError(apiErrorMessage(error));
    }
  };

  const salvarNumeracao = async (cfg: NFeNumeracaoConfig) => {
    if (!empresaId) return;
    setSalvandoNumeracaoId(cfg.id);
    try {
      await nfeNumeracoesService.update(cfg.id, {
        serie: cfg.serie,
        proximo_numero: cfg.proximo_numero,
        ativo: cfg.ativo,
        observacoes: cfg.observacoes,
        ...(cfg.ambiente === 'producao' ? { confirmar_alteracao_producao: true } : {}),
      });
      setConfirmandoNumeracaoId(null);
      await carregarNumeracoes();
      toast.success(
        `Numeração ${cfg.ambiente} salva — série ${cfg.serie}, próximo nº ${cfg.proximo_numero}.`,
      );
    } catch (error: unknown) {
      const msg = apiErrorMessage(error);
      setFormError(msg);
      toast.error(msg);
    } finally {
      setSalvandoNumeracaoId(null);
    }
  };

  if (loading) return <LoadingState variant="page" message="Carregando empresa…" />;
  if (loadError) {
    return (
      <ErrorState
        title="Empresa não carregada"
        message={loadError}
        onRetry={() => navigate('/empresas')}
      />
    );
  }

  const titulo = form.razao_social.trim()
    ? [form.razao_social.trim(), form.cnpj.trim()].filter(Boolean).join(' — ')
    : isEdit
      ? 'Editar empresa'
      : 'Nova empresa';

  return (
    <FormShell
      titulo={titulo}
      subtitulo="Dados da empresa, certificado digital e numeração de NF-e."
      acoesPrincipais={[
        {
          label: 'Salvar empresa',
          icon: <Save className="h-4 w-4 mr-2" aria-hidden />,
          variant: 'primary',
          loading: saving,
          onClick: () => void handleSave(),
        },
      ]}
      onVoltar={() => navigate('/empresas')}
    >
      {isEdit ? <Cadastro360Panel path="empresas/" id={empresaId} /> : null}
      <div className="space-y-8">
        {formError ? (
          <div
            className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            role="alert"
          >
            {formError}
          </div>
        ) : null}

        <FormSection title="Dados principais">
          <FormField label="Razão Social" required>
            <input className="erp-input w-full" value={form.razao_social} onChange={(e) => f('razao_social', e.target.value)} />
          </FormField>
          <FormField label="Nome Fantasia">
            <input className="erp-input w-full" value={form.nome_fantasia} onChange={(e) => f('nome_fantasia', e.target.value)} />
          </FormField>
          <FormField label="CNPJ" required>
            <input
              className="erp-input w-full"
              value={form.cnpj}
              onChange={(e) => f('cnpj', formatCnpj(e.target.value))}
              onBlur={() => void handleCnpjBlur()}
            />
          </FormField>
          <FormField label="IE">
            <input className="erp-input w-full" value={form.ie} onChange={(e) => f('ie', e.target.value)} />
          </FormField>
          <FormField label="IM">
            <input className="erp-input w-full" value={form.im} onChange={(e) => f('im', e.target.value)} />
          </FormField>
          <FormField label="Regime Tributário">
            <select className="erp-select w-full" value={form.regime_tributario} onChange={(e) => f('regime_tributario', e.target.value)}>
              <option>Simples Nacional</option>
              <option>Lucro Presumido</option>
              <option>Lucro Real</option>
            </select>
          </FormField>
          <FormField label="Matriz (preencher só se for filial)">
            <select
              className="erp-select w-full"
              value={form.empresa_pai_id ?? ''}
              onChange={(e) => f('empresa_pai_id', e.target.value ? Number(e.target.value) : null)}
            >
              <option value="">Nenhuma — esta empresa é a matriz</option>
              {empresasOptions
                .filter((i) => i.id !== empresaId && !i.empresa_pai_id)
                .map((i) => (
                  <option key={i.id} value={i.id}>
                    {i.razao_social}
                  </option>
                ))}
            </select>
          </FormField>
          <p className="text-xs text-muted-foreground sm:col-span-2">
            Filial usa a mesma raiz de CNPJ da matriz, com sufixo /0002, /0003...,
            IE própria da UF e endereço/estoque/faturamento próprios.
          </p>
          <FormField label="Logotipo">
            <input
              type="file"
              accept="image/*"
              className="erp-input w-full"
              onChange={(e) => setLogoFile(e.target.files?.[0] ?? null)}
            />
          </FormField>
          {logoPreview ? (
            <img
              src={logoPreview}
              alt="Pré-visualização do logotipo"
              className="h-20 w-20 rounded-md border border-border object-contain bg-background p-1"
            />
          ) : null}
        </FormSection>

        <FormSection title="Endereço">
          <FormField label="Logradouro" className="md:col-span-2">
            <input className="erp-input w-full" value={form.logradouro} onChange={(e) => f('logradouro', e.target.value)} />
          </FormField>
          <FormField label="Número">
            <input className="erp-input w-full" value={form.numero} onChange={(e) => f('numero', e.target.value)} />
          </FormField>
          <FormField label="Complemento">
            <input className="erp-input w-full" value={form.complemento} onChange={(e) => f('complemento', e.target.value)} />
          </FormField>
          <FormField label="Bairro">
            <input className="erp-input w-full" value={form.bairro} onChange={(e) => f('bairro', e.target.value)} />
          </FormField>
          <FormField label="Cidade">
            <input className="erp-input w-full" value={form.cidade} onChange={(e) => f('cidade', e.target.value)} />
          </FormField>
          <FormField label="UF">
            <select className="erp-select w-full" value={form.uf} onChange={(e) => f('uf', e.target.value)}>
              {UFS.map((u) => (
                <option key={u}>{u}</option>
              ))}
            </select>
          </FormField>
          <FormField label="CEP">
            <input
              className="erp-input w-full"
              value={form.cep}
              onChange={(e) => f('cep', e.target.value)}
              onBlur={() => void handleCepBlur()}
            />
          </FormField>
        </FormSection>

        <FormSection title="Contato">
          <FormField label="Telefone">
            <input className="erp-input w-full" value={form.telefone} onChange={(e) => f('telefone', e.target.value)} />
          </FormField>
          <FormField label="E-mail">
            <input type="email" className="erp-input w-full" value={form.email} onChange={(e) => f('email', e.target.value)} />
          </FormField>
          <FormField label="Site">
            <input className="erp-input w-full" value={form.site} onChange={(e) => f('site', e.target.value)} />
          </FormField>
        </FormSection>

        <FormSection title="Certificado digital">
          <FormField label="Arquivo do Certificado (.p12 / .pfx)">
            <input
              type="file"
              accept=".p12,.pfx"
              className="erp-input w-full"
              onChange={(e) => setCertFile(e.target.files?.[0] ?? null)}
            />
          </FormField>
          <FormField label="Senha do Certificado">
            <input
              type="password"
              autoComplete="new-password"
              className="erp-input w-full"
              value={form.senha_certificado ?? ''}
              onChange={(e) => f('senha_certificado', e.target.value)}
            />
          </FormField>
        </FormSection>

        <section className="space-y-4" aria-label="Fiscal / NF-e / Numeração">
          <div>
            <h3 className="nexus-heading-md">Fiscal / NF-e / Numeração</h3>
            <p className="nexus-caption mt-1">Ambiente de emissão e numeração por série.</p>
          </div>
          {!isEdit ? (
            <p className="text-sm text-muted-foreground">Salve a empresa para configurar a numeração NF-e.</p>
          ) : (
            <>
              <EmpresaNfeAmbienteSelector
                value={(form.nfe_ambiente || 'homologacao') as NfeAmbienteEmpresa}
                producaoHabilitada={Boolean(form.nfe_producao_habilitada)}
                onChange={(ambiente) => f('nfe_ambiente', ambiente)}
              />
              <div className="rounded-md border border-warning/40 bg-warning-soft px-3 py-2 text-sm text-warning-soft-foreground">
                A alteração de série ou próximo número pode causar duplicidade, rejeição ou necessidade de
                inutilização. Revise com o contador antes de alterar.
              </div>
              {numeracaoLoading ? (
                <LoadingState message="Carregando numerações…" />
              ) : (
                <div className="space-y-4">
                  {numeracoes.map((cfg) => (
                    <div key={cfg.id} className="rounded-xl border border-border p-6 space-y-5">
                      <div className="grid grid-cols-1 gap-x-8 gap-y-6 sm:grid-cols-2 md:grid-cols-4">
                        <div className="space-y-1.5">
                          <p className="nexus-label">Ambiente</p>
                          <p className="text-sm capitalize">{cfg.ambiente}</p>
                        </div>
                        <div className="space-y-1.5">
                          <p className="nexus-label">Modelo</p>
                          <p className="text-sm">{cfg.modelo_documento}</p>
                        </div>
                        <FormField label="Série">
                          <input
                            className="erp-input w-full"
                            value={cfg.serie}
                            onChange={(e) =>
                              setNumeracoes((prev) =>
                                prev.map((x) => (x.id === cfg.id ? { ...x, serie: e.target.value } : x)),
                              )
                            }
                          />
                        </FormField>
                        <FormField label="Próximo número">
                          <input
                            type="number"
                            className="erp-input w-full"
                            value={cfg.proximo_numero}
                            onChange={(e) =>
                              setNumeracoes((prev) =>
                                prev.map((x) =>
                                  x.id === cfg.id ? { ...x, proximo_numero: Number(e.target.value) } : x,
                                ),
                              )
                            }
                          />
                        </FormField>
                        <div className="space-y-1.5">
                          <p className="nexus-label">Últ. reservado</p>
                          <p className="text-sm">{cfg.ultimo_numero_reservado ?? '—'}</p>
                        </div>
                        <div className="space-y-1.5">
                          <p className="nexus-label">Últ. autorizado</p>
                          <p className="text-sm">{cfg.ultimo_numero_autorizado ?? '—'}</p>
                        </div>
                      </div>

                      {confirmandoNumeracaoId === cfg.id ? (
                        <div
                          className="rounded-md border border-destructive/40 bg-destructive/5 p-3 space-y-3"
                          role="alert"
                        >
                          <p className="text-sm">
                            Confirma a alteração do próximo número em <strong>PRODUÇÃO</strong> para a série{' '}
                            <strong>{cfg.serie}</strong>, próximo nº <strong>{cfg.proximo_numero}</strong>?
                            Revise com o contador: número errado pode causar duplicidade ou rejeição na SEFAZ.
                          </p>
                          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
                            <NexusButton
                              type="button"
                              variant="outline"
                              onClick={() => setConfirmandoNumeracaoId(null)}
                              disabled={salvandoNumeracaoId === cfg.id}
                            >
                              Voltar
                            </NexusButton>
                            <NexusButton
                              type="button"
                              variant="destructive"
                              loading={salvandoNumeracaoId === cfg.id}
                              onClick={() => void salvarNumeracao(cfg)}
                            >
                              Salvar numeração em produção
                            </NexusButton>
                          </div>
                        </div>
                      ) : (
                        <div className="flex flex-col gap-2 sm:flex-row sm:justify-end">
                          {(cfg.tipo_operacao ?? 'saida') === 'saida' ? (
                            <NexusButton
                              type="button"
                              variant="destructive"
                              onClick={() => setInutilizacaoConfigId(cfg.id)}
                            >
                              Inutilizar numeração
                            </NexusButton>
                          ) : null}
                          <NexusButton
                            type="button"
                            variant="outline"
                            loading={salvandoNumeracaoId === cfg.id}
                            onClick={() => {
                              if (cfg.ambiente === 'producao') setConfirmandoNumeracaoId(cfg.id);
                              else void salvarNumeracao(cfg);
                            }}
                          >
                            Salvar numeração
                          </NexusButton>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
              {inutilizacaoConfigId != null ? (
                <NFeInutilizacaoPanel
                  mode="config"
                  configuracaoId={inutilizacaoConfigId}
                  onClose={() => setInutilizacaoConfigId(null)}
                  onInutilizada={() => void carregarNumeracoes()}
                />
              ) : null}
            </>
          )}
        </section>
      </div>
    </FormShell>
  );
}
