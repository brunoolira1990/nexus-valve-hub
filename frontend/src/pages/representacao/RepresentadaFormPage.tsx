import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Info, Plus, Save, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { Badge, NexusButton, NexusCard } from '@/components/nexus';
import { FormShell } from '@/components/layout/FormShell';
import {
  InlineConfirmationSection,
  type InlineConfirmation,
} from '@/components/pattern/InlineConfirmationSection';
import { RepresentacaoAuditoriaRail } from '@/components/representacao/RepresentacaoAuditoriaRail';
import {
  ClienteRepresentacaoSelect,
  FornecedorRepresentacaoSelect,
} from '@/components/representacao/RepresentacaoEntitySelects';
import { SecaoRecolhivel } from '@/components/representacao/SecaoRecolhivel';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Textarea } from '@/components/ui/textarea';
import { clientesService } from '@/services/api/clientes';
import { apiErrorMessage } from '@/services/api/config';
import { fornecedoresService } from '@/services/api/fornecedores';
import {
  contatosRepresentadaService,
  filiaisRepresentadaService,
  representadasService,
} from '@/services/api/representacao';
import type { Cliente, Fornecedor } from '@/types';
import type {
  ContatoRepresentada,
  ContatoRepresentadaTipo,
  EmpresaRepresentada,
  FilialRepresentadaAutorizada,
} from '@/types/representacao';

type RepresentadaFormState = {
  razao_social: string;
  nome_fantasia: string;
  cnpj: string;
  ie: string;
  inscricao_municipal: string;
  cnae: string;
  regime_tributario: string;
  logradouro: string;
  numero: string;
  complemento: string;
  bairro: string;
  cidade: string;
  codigo_municipio_ibge: string;
  uf: string;
  cep: string;
  telefone: string;
  telefone_alternativo: string;
  email_comercial: string;
  email_financeiro: string;
  email_fiscal: string;
  contato_responsavel: string;
  fornecedor_vinculado: number | null;
  cliente_faturamento: number | null;
  ativo: boolean;
  observacoes: string;
};

const EMPTY_FORM: RepresentadaFormState = {
  razao_social: '',
  nome_fantasia: '',
  cnpj: '',
  ie: '',
  inscricao_municipal: '',
  cnae: '',
  regime_tributario: '',
  logradouro: '',
  numero: '',
  complemento: '',
  bairro: '',
  cidade: '',
  codigo_municipio_ibge: '',
  uf: '',
  cep: '',
  telefone: '',
  telefone_alternativo: '',
  email_comercial: '',
  email_financeiro: '',
  email_fiscal: '',
  contato_responsavel: '',
  fornecedor_vinculado: null,
  cliente_faturamento: null,
  ativo: true,
  observacoes: '',
};

function toFormState(r: EmpresaRepresentada): RepresentadaFormState {
  return {
    razao_social: r.razao_social || '',
    nome_fantasia: r.nome_fantasia || '',
    cnpj: r.cnpj || '',
    ie: r.ie || '',
    inscricao_municipal: r.inscricao_municipal || '',
    cnae: r.cnae || '',
    regime_tributario: r.regime_tributario || '',
    logradouro: r.logradouro || '',
    numero: r.numero || '',
    complemento: r.complemento || '',
    bairro: r.bairro || '',
    cidade: r.cidade || '',
    codigo_municipio_ibge: r.codigo_municipio_ibge || '',
    uf: r.uf || '',
    cep: r.cep || '',
    telefone: r.telefone || '',
    telefone_alternativo: r.telefone_alternativo || '',
    email_comercial: r.email_comercial || '',
    email_financeiro: r.email_financeiro || '',
    email_fiscal: r.email_fiscal || '',
    contato_responsavel: r.contato_responsavel || '',
    fornecedor_vinculado: r.fornecedor_vinculado ?? null,
    cliente_faturamento: r.cliente_faturamento ?? null,
    ativo: r.ativo ?? true,
    observacoes: r.observacoes || '',
  };
}

function aplicarDadosFornecedor(
  prev: RepresentadaFormState,
  fornecedor: Fornecedor & { codigo_municipio_ibge?: string },
): RepresentadaFormState {
  return {
    ...prev,
    fornecedor_vinculado: fornecedor.id,
    razao_social: fornecedor.razao_social || prev.razao_social,
    nome_fantasia: fornecedor.nome_fantasia || prev.nome_fantasia,
    cnpj: fornecedor.cnpj || prev.cnpj,
    ie: fornecedor.ie || prev.ie,
    inscricao_municipal: fornecedor.inscricao_municipal || prev.inscricao_municipal,
    cnae: fornecedor.cnae || prev.cnae,
    regime_tributario: fornecedor.regime_tributario || prev.regime_tributario,
    logradouro: fornecedor.logradouro || prev.logradouro,
    numero: fornecedor.numero || prev.numero,
    complemento: fornecedor.complemento || prev.complemento,
    bairro: fornecedor.bairro || prev.bairro,
    cidade: fornecedor.cidade || prev.cidade,
    codigo_municipio_ibge: fornecedor.codigo_municipio_ibge || prev.codigo_municipio_ibge,
    uf: (fornecedor.uf || prev.uf || '').toUpperCase(),
    cep: fornecedor.cep || prev.cep,
    telefone: fornecedor.telefone || prev.telefone,
    telefone_alternativo: fornecedor.telefone_alternativo || prev.telefone_alternativo,
    contato_responsavel: fornecedor.contato_responsavel || prev.contato_responsavel,
    email_comercial: fornecedor.email || prev.email_comercial,
    email_financeiro: fornecedor.email || prev.email_financeiro,
    email_fiscal: fornecedor.email_nf || fornecedor.email || prev.email_fiscal,
  };
}

const RepresentadaFormPage = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const isEdit = Boolean(id);
  const representadaId = isEdit ? Number(id) : null;

  const [form, setForm] = useState<RepresentadaFormState>(EMPTY_FORM);
  const [selectedFornecedor, setSelectedFornecedor] = useState<Fornecedor | null>(null);
  const [selectedClienteFaturamento, setSelectedClienteFaturamento] = useState<Cliente | null>(null);
  const [avisoPreenchidoFornecedor, setAvisoPreenchidoFornecedor] = useState<string | null>(null);
  const [filiais, setFiliais] = useState<FilialRepresentadaAutorizada[]>([]);
  const [contatos, setContatos] = useState<ContatoRepresentada[]>([]);
  const [loading, setLoading] = useState(isEdit);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [auditReloadKey, setAuditReloadKey] = useState(0);
  const [confirmacao, setConfirmacao] = useState<InlineConfirmation | null>(null);

  const [novaFilial, setNovaFilial] = useState({
    identificacao: '',
    razao_social: '',
    cnpj: '',
    ie: '',
    cidade: '',
    uf: '',
  });
  const [novoContato, setNovoContato] = useState<{
    tipo: ContatoRepresentadaTipo;
    nome: string;
    cargo: string;
    email: string;
    telefone: string;
    recebe_fechamento: boolean;
    recebe_nfse: boolean;
  }>({
    tipo: 'COMERCIAL',
    nome: '',
    cargo: '',
    email: '',
    telefone: '',
    recebe_fechamento: false,
    recebe_nfse: false,
  });

  const carregar = useCallback(async (repId: number) => {
    setLoading(true);
    setError(null);
    try {
      const data = await representadasService.getById(repId);
      setForm(toFormState(data));
      setFiliais(data.filiais_autorizadas ?? []);
      setContatos(data.contatos ?? []);

      if (data.fornecedor_vinculado) {
        fornecedoresService
          .getById(data.fornecedor_vinculado)
          .then(setSelectedFornecedor)
          .catch(() =>
            setSelectedFornecedor({
              id: data.fornecedor_vinculado as number,
              razao_social: data.fornecedor_vinculado_nome || `Fornecedor #${data.fornecedor_vinculado}`,
              cnpj: data.cnpj,
            } as Fornecedor),
          );
      } else {
        setSelectedFornecedor(null);
      }

      if (data.cliente_faturamento) {
        clientesService
          .getById(data.cliente_faturamento)
          .then(setSelectedClienteFaturamento)
          .catch(() =>
            setSelectedClienteFaturamento({
              id: data.cliente_faturamento as number,
              razao_social: data.cliente_faturamento_nome || `Cliente #${data.cliente_faturamento}`,
              cnpj: '',
            } as Cliente),
          );
      } else {
        setSelectedClienteFaturamento(null);
      }
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (representadaId) {
      void carregar(representadaId);
    } else {
      setForm(EMPTY_FORM);
      setSelectedFornecedor(null);
      setSelectedClienteFaturamento(null);
      setAvisoPreenchidoFornecedor(null);
      setFiliais([]);
      setContatos([]);
      setLoading(false);
    }
  }, [representadaId, carregar]);

  const handleSelectFornecedor = async (fornecedorResumo: Fornecedor) => {
    setSelectedFornecedor(fornecedorResumo);
    let completo = fornecedorResumo;
    try {
      const detalhado = await fornecedoresService.getById(fornecedorResumo.id);
      if (detalhado) {
        completo = detalhado;
        setSelectedFornecedor(detalhado);
      }
    } catch {
      // Usa resumo caso detalhe falhe.
    }
    setForm((prev) => aplicarDadosFornecedor(prev, completo));
    setAvisoPreenchidoFornecedor(
      `Dados herdados de "${completo.razao_social}". Ajuste apenas o que for específico da representação.`,
    );
  };

  const handleRefreshFornecedor = useCallback(async () => {
    if (!form.fornecedor_vinculado) return;
    try {
      const detalhado = await fornecedoresService.getById(form.fornecedor_vinculado);
      setSelectedFornecedor(detalhado);
      setForm((prev) => aplicarDadosFornecedor(prev, detalhado));
      toast.success('Dados do fornecedor atualizados.');
    } catch {
      // Silencioso no retorno de aba.
    }
  }, [form.fornecedor_vinculado]);

  const handleSave = async () => {
    if (!form.razao_social.trim() || !form.cnpj.trim()) {
      setError('Informe ao menos Razão Social e CNPJ (ou selecione um fornecedor já cadastrado).');
      return;
    }
    setSaving(true);
    setError(null);
    const payload: Partial<EmpresaRepresentada> = {
      ...form,
      fornecedor_vinculado: form.fornecedor_vinculado,
      cliente_faturamento: form.cliente_faturamento,
    };
    try {
      if (representadaId) {
        await representadasService.update(representadaId, payload);
        toast.success('Empresa representada atualizada.');
        setAuditReloadKey((k) => k + 1);
        void carregar(representadaId);
      } else {
        const criada = await representadasService.create(payload);
        toast.success('Empresa representada cadastrada.');
        navigate(`/representacao/representadas/${criada.id}`, { replace: true });
      }
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  const handleAddFilial = async () => {
    if (!representadaId) return;
    if (!novaFilial.razao_social.trim() || !novaFilial.cnpj.trim()) {
      toast.error('Informe razão social e CNPJ da filial autorizada.');
      return;
    }
    try {
      await filiaisRepresentadaService.create({
        representada: representadaId,
        identificacao: novaFilial.identificacao,
        razao_social: novaFilial.razao_social,
        cnpj: novaFilial.cnpj,
        ie: novaFilial.ie,
        cidade: novaFilial.cidade,
        uf: novaFilial.uf,
        ativo: true,
        observacoes: '',
      });
      toast.success('Filial autorizada adicionada.');
      setNovaFilial({ identificacao: '', razao_social: '', cnpj: '', ie: '', cidade: '', uf: '' });
      setAuditReloadKey((k) => k + 1);
      void carregar(representadaId);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  const handleDeleteFilial = async (filialId: number) => {
    if (!representadaId) return;
    try {
      await filiaisRepresentadaService.delete(filialId);
      toast.success('Filial removida.');
      setAuditReloadKey((k) => k + 1);
      void carregar(representadaId);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  const handleAddContato = async () => {
    if (!representadaId) return;
    if (!novoContato.nome.trim()) {
      toast.error('Informe o nome do contato.');
      return;
    }
    try {
      await contatosRepresentadaService.create({
        representada: representadaId,
        tipo: novoContato.tipo,
        nome: novoContato.nome,
        cargo: novoContato.cargo,
        email: novoContato.email,
        telefone: novoContato.telefone,
        celular: '',
        principal: false,
        recebe_fechamento: novoContato.recebe_fechamento,
        recebe_nfse: novoContato.recebe_nfse,
        ativo: true,
      });
      toast.success('Contato adicionado.');
      setNovoContato({
        tipo: 'COMERCIAL',
        nome: '',
        cargo: '',
        email: '',
        telefone: '',
        recebe_fechamento: false,
        recebe_nfse: false,
      });
      void carregar(representadaId);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  const handleDeleteContato = async (contatoId: number) => {
    if (!representadaId) return;
    try {
      await contatosRepresentadaService.delete(contatoId);
      toast.success('Contato removido.');
      void carregar(representadaId);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    }
  };

  const titulo = form.razao_social.trim()
    ? [form.razao_social.trim(), form.cnpj.trim()].filter(Boolean).join(' — ')
    : isEdit
      ? 'Editar empresa representada'
      : 'Nova empresa representada';

  const resumoComplementar = [
    form.ie ? `IE ${form.ie}` : null,
    form.inscricao_municipal ? `IM ${form.inscricao_municipal}` : null,
    form.logradouro ? `${form.logradouro}${form.numero ? `, ${form.numero}` : ''}` : null,
    form.telefone || null,
    form.codigo_municipio_ibge ? `IBGE ${form.codigo_municipio_ibge}` : null,
  ]
    .filter(Boolean)
    .join(' · ');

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
          loading: saving,
          onClick: () => void handleSave(),
        },
      ]}
      onVoltar={() => navigate('/representacao/representadas')}
    >
      {error && !loading ? (
        <div className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </div>
      ) : null}

      <div className="mb-4">
        <InlineConfirmationSection
          confirmation={confirmacao}
          onCancel={() => setConfirmacao(null)}
        />
      </div>

      {loading ? (
        <p className="text-muted-foreground">Carregando…</p>
      ) : (
        <Tabs defaultValue="cadastro" className="space-y-4">
          <TabsList className="w-full justify-start overflow-x-auto overflow-y-hidden whitespace-nowrap">
            <TabsTrigger value="cadastro">Cadastro</TabsTrigger>
            <TabsTrigger value="filiais" disabled={!representadaId}>
              Filiais Autorizadas ({filiais.length})
            </TabsTrigger>
            <TabsTrigger value="contatos" disabled={!representadaId}>
              Contatos ({contatos.length})
            </TabsTrigger>
          </TabsList>

          <TabsContent value="cadastro" className="space-y-4">
            <NexusCard
              title="Selecionar Fornecedor já cadastrado no ERP"
              subtitle="Reaproveite o cadastro do fornecedor para preencher automaticamente os dados fiscais e de contato."
            >
              <div className="space-y-2">
                <FornecedorRepresentacaoSelect
                  valueId={form.fornecedor_vinculado}
                  selectedFornecedor={selectedFornecedor}
                  onSelect={(f) => void handleSelectFornecedor(f)}
                  onClear={() => {
                    setSelectedFornecedor(null);
                    setForm((prev) => ({ ...prev, fornecedor_vinculado: null }));
                    setAvisoPreenchidoFornecedor(null);
                  }}
                  onRefreshSelected={() => void handleRefreshFornecedor()}
                />
                {avisoPreenchidoFornecedor ? (
                  <div className="flex items-start gap-2 rounded-md border border-info/40 bg-info-soft px-3 py-2 text-xs text-info-soft-foreground">
                    <Info className="h-4 w-4 shrink-0 mt-0.5" />
                    <span>{avisoPreenchidoFornecedor}</span>
                  </div>
                ) : null}
              </div>
            </NexusCard>

            <NexusCard title="Dados Essenciais da Representada">
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="rep-razao-social">Razão Social *</Label>
                  <Input
                    id="rep-razao-social"
                    value={form.razao_social}
                    onChange={(e) => setForm({ ...form, razao_social: e.target.value })}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="rep-cnpj">CNPJ *</Label>
                  <Input
                    id="rep-cnpj"
                    value={form.cnpj}
                    onChange={(e) => setForm({ ...form, cnpj: e.target.value })}
                    placeholder="00.000.000/0000-00"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="rep-nome-fantasia">Nome Fantasia</Label>
                  <Input
                    id="rep-nome-fantasia"
                    value={form.nome_fantasia}
                    onChange={(e) => setForm({ ...form, nome_fantasia: e.target.value })}
                  />
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <div className="col-span-2 space-y-1.5">
                    <Label htmlFor="rep-cidade">Cidade</Label>
                    <Input
                      id="rep-cidade"
                      value={form.cidade}
                      onChange={(e) => setForm({ ...form, cidade: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="rep-uf">UF</Label>
                    <Input
                      id="rep-uf"
                      maxLength={2}
                      value={form.uf}
                      onChange={(e) => setForm({ ...form, uf: e.target.value.toUpperCase() })}
                    />
                  </div>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="rep-email-comercial">E-mail Comercial</Label>
                  <Input
                    id="rep-email-comercial"
                    type="email"
                    value={form.email_comercial}
                    onChange={(e) => setForm({ ...form, email_comercial: e.target.value })}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="rep-email-fiscal">E-mail Fiscal (NFS-e)</Label>
                  <Input
                    id="rep-email-fiscal"
                    type="email"
                    value={form.email_fiscal}
                    onChange={(e) => setForm({ ...form, email_fiscal: e.target.value })}
                  />
                </div>
              </div>
              <div className="mt-4 flex items-center gap-2">
                <input
                  id="rep-ativo"
                  type="checkbox"
                  checked={form.ativo}
                  onChange={(e) => setForm({ ...form, ativo: e.target.checked })}
                  className="h-4 w-4 rounded border-border"
                />
                <Label htmlFor="rep-ativo">Empresa representada ativa</Label>
              </div>
            </NexusCard>

            <SecaoRecolhivel
              title="Dados fiscais, endereço completo e vínculo financeiro (opcional)"
              summary={
                resumoComplementar ||
                'IE, Inscrição Municipal, Código IBGE, endereço fiscal completo, telefones, tomador/sacado e observações'
              }
            >
              <div className="space-y-5">
                <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                  <div className="space-y-1.5">
                    <Label htmlFor="rep-ie">Inscrição Estadual</Label>
                    <Input
                      id="rep-ie"
                      value={form.ie}
                      onChange={(e) => setForm({ ...form, ie: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="rep-im">Inscrição Municipal (NFS-e)</Label>
                    <Input
                      id="rep-im"
                      value={form.inscricao_municipal}
                      onChange={(e) => setForm({ ...form, inscricao_municipal: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="rep-ibge">Código IBGE Município (7 dígitos)</Label>
                    <Input
                      id="rep-ibge"
                      maxLength={7}
                      value={form.codigo_municipio_ibge}
                      onChange={(e) => setForm({ ...form, codigo_municipio_ibge: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="rep-cnae">CNAE</Label>
                    <Input
                      id="rep-cnae"
                      value={form.cnae}
                      onChange={(e) => setForm({ ...form, cnae: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="rep-regime">Regime Tributário</Label>
                    <Input
                      id="rep-regime"
                      value={form.regime_tributario}
                      onChange={(e) => setForm({ ...form, regime_tributario: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="rep-contato-resp">Contato Responsável</Label>
                    <Input
                      id="rep-contato-resp"
                      value={form.contato_responsavel}
                      onChange={(e) => setForm({ ...form, contato_responsavel: e.target.value })}
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-4 border-t border-border/60 pt-4 md:grid-cols-3">
                  <div className="space-y-1.5 md:col-span-2">
                    <Label htmlFor="rep-logradouro">Logradouro</Label>
                    <Input
                      id="rep-logradouro"
                      value={form.logradouro}
                      onChange={(e) => setForm({ ...form, logradouro: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="rep-numero">Número</Label>
                    <Input
                      id="rep-numero"
                      value={form.numero}
                      onChange={(e) => setForm({ ...form, numero: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="rep-complemento">Complemento</Label>
                    <Input
                      id="rep-complemento"
                      value={form.complemento}
                      onChange={(e) => setForm({ ...form, complemento: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="rep-bairro">Bairro</Label>
                    <Input
                      id="rep-bairro"
                      value={form.bairro}
                      onChange={(e) => setForm({ ...form, bairro: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="rep-cep">CEP</Label>
                    <Input
                      id="rep-cep"
                      value={form.cep}
                      onChange={(e) => setForm({ ...form, cep: e.target.value })}
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-4 border-t border-border/60 pt-4 md:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="rep-telefone">Telefone</Label>
                    <Input
                      id="rep-telefone"
                      value={form.telefone}
                      onChange={(e) => setForm({ ...form, telefone: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="rep-email-financeiro">E-mail Financeiro</Label>
                    <Input
                      id="rep-email-financeiro"
                      type="email"
                      value={form.email_financeiro}
                      onChange={(e) => setForm({ ...form, email_financeiro: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1.5 md:col-span-2">
                    <Label>Cadastro tomador/sacado no ERP (opcional — própria representada)</Label>
                    <ClienteRepresentacaoSelect
                      valueId={form.cliente_faturamento}
                      selectedCliente={selectedClienteFaturamento}
                      placeholder="Buscar cadastro da representada como tomador/sacado..."
                      shortcutLabel="Cadastrar tomador/cliente"
                      onSelect={(c) => {
                        setSelectedClienteFaturamento(c);
                        setForm((prev) => ({ ...prev, cliente_faturamento: c.id }));
                      }}
                      onClear={() => {
                        setSelectedClienteFaturamento(null);
                        setForm((prev) => ({ ...prev, cliente_faturamento: null }));
                      }}
                    />
                  </div>
                  <div className="space-y-1.5 md:col-span-2">
                    <Label htmlFor="rep-obs">Observações</Label>
                    <Textarea
                      id="rep-obs"
                      rows={2}
                      value={form.observacoes}
                      onChange={(e) => setForm({ ...form, observacoes: e.target.value })}
                    />
                  </div>
                </div>
              </div>
            </SecaoRecolhivel>
          </TabsContent>

          <TabsContent value="filiais" className="space-y-4">
            <NexusCard
              title="Filiais / Unidades Fabris Autorizadas"
              subtitle="CNPJs adicionais da representada autorizados a emitir NF-e de faturamento sob seus contratos."
            >
              <div className="grid grid-cols-1 gap-3 md:grid-cols-3 mb-4">
                <Input
                  placeholder="Identificação (ex.: Unidade Sul)"
                  value={novaFilial.identificacao}
                  onChange={(e) => setNovaFilial({ ...novaFilial, identificacao: e.target.value })}
                />
                <Input
                  placeholder="Razão Social *"
                  value={novaFilial.razao_social}
                  onChange={(e) => setNovaFilial({ ...novaFilial, razao_social: e.target.value })}
                />
                <Input
                  placeholder="CNPJ *"
                  value={novaFilial.cnpj}
                  onChange={(e) => setNovaFilial({ ...novaFilial, cnpj: e.target.value })}
                />
                <Input
                  placeholder="IE"
                  value={novaFilial.ie}
                  onChange={(e) => setNovaFilial({ ...novaFilial, ie: e.target.value })}
                />
                <Input
                  placeholder="Cidade"
                  value={novaFilial.cidade}
                  onChange={(e) => setNovaFilial({ ...novaFilial, cidade: e.target.value })}
                />
                <div className="flex gap-2">
                  <Input
                    placeholder="UF"
                    maxLength={2}
                    value={novaFilial.uf}
                    onChange={(e) => setNovaFilial({ ...novaFilial, uf: e.target.value.toUpperCase() })}
                  />
                  <NexusButton type="button" onClick={() => void handleAddFilial()}>
                    <Plus className="h-4 w-4 mr-1" /> Adicionar
                  </NexusButton>
                </div>
              </div>
              {filiais.length === 0 ? (
                <p className="text-sm text-muted-foreground">Nenhuma filial autorizada cadastrada.</p>
              ) : (
                <ul className="divide-y divide-border">
                  {filiais.map((f) => (
                    <li key={f.id} className="flex items-center justify-between py-2.5 text-sm">
                      <div>
                        <div className="font-medium">
                          {f.razao_social}
                          {f.identificacao ? ` (${f.identificacao})` : ''}
                        </div>
                        <div className="text-xs text-muted-foreground font-mono">
                          CNPJ: {f.cnpj} {f.cidade || f.uf ? `· ${f.cidade}/${f.uf}` : ''}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          setConfirmacao({
                            title: 'Remover filial autorizada',
                            message: `A filial ${f.razao_social} (CNPJ ${f.cnpj}) deixa de ser filial autorizada desta representada. XMLs já custodiados não são alterados.`,
                            confirmLabel: 'Remover filial autorizada',
                            destructive: true,
                            onConfirm: () => {
                              setConfirmacao(null);
                              void handleDeleteFilial(f.id);
                            },
                          })
                        }
                        className="erp-btn-ghost erp-btn-sm text-destructive"
                        title="Remover filial"
                        aria-label={`Remover filial ${f.razao_social}`}
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </NexusCard>
          </TabsContent>

          <TabsContent value="contatos" className="space-y-4">
            <NexusCard title="Contatos da Empresa Representada">
              <div className="grid grid-cols-1 gap-3 md:grid-cols-3 mb-4">
                <select
                  value={novoContato.tipo}
                  onChange={(e) =>
                    setNovoContato({ ...novoContato, tipo: e.target.value as ContatoRepresentadaTipo })
                  }
                  className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                >
                  <option value="COMERCIAL">Comercial</option>
                  <option value="FINANCEIRO">Financeiro</option>
                  <option value="FISCAL">Fiscal</option>
                  <option value="FATURAMENTO">Faturamento</option>
                  <option value="OUTRO">Outro</option>
                </select>
                <Input
                  placeholder="Nome *"
                  value={novoContato.nome}
                  onChange={(e) => setNovoContato({ ...novoContato, nome: e.target.value })}
                />
                <Input
                  placeholder="Cargo"
                  value={novoContato.cargo}
                  onChange={(e) => setNovoContato({ ...novoContato, cargo: e.target.value })}
                />
                <Input
                  placeholder="E-mail"
                  type="email"
                  value={novoContato.email}
                  onChange={(e) => setNovoContato({ ...novoContato, email: e.target.value })}
                />
                <Input
                  placeholder="Telefone"
                  value={novoContato.telefone}
                  onChange={(e) => setNovoContato({ ...novoContato, telefone: e.target.value })}
                />
                <div className="flex items-center justify-between gap-2">
                  <label className="flex items-center gap-1.5 text-xs">
                    <input
                      type="checkbox"
                      checked={novoContato.recebe_fechamento}
                      onChange={(e) =>
                        setNovoContato({ ...novoContato, recebe_fechamento: e.target.checked })
                      }
                    />
                    Fechamento
                  </label>
                  <label className="flex items-center gap-1.5 text-xs">
                    <input
                      type="checkbox"
                      checked={novoContato.recebe_nfse}
                      onChange={(e) => setNovoContato({ ...novoContato, recebe_nfse: e.target.checked })}
                    />
                    NFS-e
                  </label>
                  <NexusButton type="button" onClick={() => void handleAddContato()}>
                    <Plus className="h-4 w-4 mr-1" /> Adicionar
                  </NexusButton>
                </div>
              </div>
              {contatos.length === 0 ? (
                <p className="text-sm text-muted-foreground">Nenhum contato cadastrado.</p>
              ) : (
                <ul className="divide-y divide-border">
                  {contatos.map((c) => (
                    <li key={c.id} className="flex items-center justify-between py-2.5 text-sm">
                      <div>
                        <div className="font-medium">
                          {c.nome} <span className="text-xs text-muted-foreground">({c.tipo_label || c.tipo})</span>
                        </div>
                        <div className="text-xs text-muted-foreground">
                          {[c.cargo, c.email, c.telefone].filter(Boolean).join(' · ') || '—'}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          setConfirmacao({
                            title: 'Remover contato',
                            message: `O contato ${c.nome} é removido desta representada.`,
                            confirmLabel: 'Remover contato',
                            destructive: true,
                            onConfirm: () => {
                              setConfirmacao(null);
                              void handleDeleteContato(c.id);
                            },
                          })
                        }
                        className="erp-btn-ghost erp-btn-sm text-destructive"
                        title="Remover contato"
                        aria-label={`Remover contato ${c.nome}`}
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </NexusCard>
          </TabsContent>
        </Tabs>
      )}
      {representadaId != null ? (
        <details className="group mt-8 rounded-xl border border-border bg-card shadow-sm">
          <summary className="cursor-pointer list-none px-6 py-5 text-base font-semibold md:px-8 [&::-webkit-details-marker]:hidden">
            Histórico de alterações
            <span className="block text-sm font-normal text-muted-foreground">
              Auditoria deste cadastro — abra só quando precisar.
            </span>
          </summary>
          <div className="border-t border-border px-6 py-6 md:px-8">
            <RepresentacaoAuditoriaRail
              modelName="empresarepresentada"
              objectId={representadaId}
              reloadKey={auditReloadKey}
            />
          </div>
        </details>
      ) : null}
    </FormShell>
  );
};

export default RepresentadaFormPage;
