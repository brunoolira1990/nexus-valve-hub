import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { FileUp, Plus, ScrollText } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { CadastroAvatar } from '@/components/cadastros/CadastroResumo';
import {
  fiscalRedesenhoService,
  type Mdfe,
  type MdfeResumo,
} from '@/services/api/fiscalRedesenho';
import { KpiCard, fmtData, fmtMoeda, mensagemErroApi } from '../estoque/shared';
import { TrilhaFiscal } from '@/components/fiscal/TrilhaFiscal';
import { expedicaoService } from '@/services/api/expedicao';
import { StatusFiscalBadge, chaveResumida } from './fiscalShared';

const FILTROS = [
  { valor: '', rotulo: 'Todos' },
  { valor: 'AUTORIZADO', rotulo: 'Abertos' },
  { valor: 'RASCUNHO', rotulo: 'Rascunhos' },
  { valor: 'ENCERRADO', rotulo: 'Encerrados' },
  { valor: 'CANCELADO', rotulo: 'Cancelados' },
];

/** Lista de MDF-e no padrão de lista Onda 2 (KPIs, chips, linha clicável). */
export function MdfeListaPage() {
  const navigate = useNavigate();
  const [resumo, setResumo] = useState<MdfeResumo | null>(null);
  const [itens, setItens] = useState<Mdfe[]>([]);
  const [busca, setBusca] = useState('');
  const [status, setStatus] = useState('');
  const [erro, setErro] = useState('');
  const [carregando, setCarregando] = useState(true);

  const carregar = useCallback(async () => {
    setCarregando(true);
    try {
      const [novoResumo, lista] = await Promise.all([
        fiscalRedesenhoService.mdfeResumo(),
        fiscalRedesenhoService.mdfeLista({ search: busca, status }),
      ]);
      setResumo(novoResumo);
      setItens(lista.results);
      setErro('');
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível carregar os MDF-e.'));
    } finally {
      setCarregando(false);
    }
  }, [busca, status]);

  useEffect(() => {
    const timer = setTimeout(() => void carregar(), 250);
    return () => clearTimeout(timer);
  }, [carregar]);

  return (
    <div className="w-full">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="nexus-heading-xl">Manifesto de transporte (MDF-e)</h1>
          <p className="mt-1.5 max-w-[760px] text-[15.5px] text-muted-foreground">
            Manifesto de documentos fiscais: cadastro, importação do XML
            autorizado, vínculo com NF-e/CT-e e encerramento. A transmissão
            à SEFAZ continua fora do ERP nesta fase.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className="inline-flex items-center gap-2 rounded-[10px] border border-border bg-card px-4 py-2 text-[14px] font-semibold"
            onClick={() => navigate('/fiscal/mdfe/importar-xml')}
          >
            <FileUp className="h-4 w-4" aria-hidden /> Importar XML
          </button>
          <button
            type="button"
            className="inline-flex items-center gap-2 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white"
            onClick={() => navigate('/fiscal/mdfe/novo')}
          >
            <Plus className="h-4 w-4" aria-hidden /> Novo MDF-e
          </button>
        </div>
      </div>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}

      {resumo ? (
        <section aria-label="Indicadores de MDF-e" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard icon={<ScrollText className="h-4 w-4" />} label="Abertos" value={String(resumo.autorizados_abertos)} detail="autorizados sem encerramento" />
          <KpiCard icon={<ScrollText className="h-4 w-4" />} label="Rascunhos" value={String(resumo.rascunhos)} detail="ainda não autorizados" />
          <KpiCard icon={<ScrollText className="h-4 w-4" />} label="Encerrados" value={String(resumo.encerrados)} detail="viagem concluída" tom="positivo" />
          <KpiCard icon={<ScrollText className="h-4 w-4" />} label="Carga em aberto" value={fmtMoeda(resumo.valor_carga_aberta)} detail="valor dos MDF-e abertos" />
        </section>
      ) : null}

      <div className="mt-6 flex flex-wrap items-center gap-2">
        <input
          className="erp-input min-w-[240px] flex-1"
          placeholder="Buscar por número, chave, placa ou motorista…"
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
          aria-label="Buscar MDF-e"
        />
        {FILTROS.map((filtro) => (
          <button
            key={filtro.valor}
            type="button"
            className={`rounded-full px-3.5 py-1.5 text-[13px] font-semibold ${
              status === filtro.valor
                ? 'bg-nexus-petrol text-white'
                : 'border border-border bg-card'
            }`}
            onClick={() => setStatus(filtro.valor)}
          >
            {filtro.rotulo}
          </button>
        ))}
      </div>

      <section className="nexus-card mt-4 p-2 sm:p-4" aria-label="Lista de MDF-e">
        {carregando ? (
          <p className="p-4 text-[14px] text-muted-foreground">Carregando…</p>
        ) : itens.length === 0 ? (
          <p className="p-4 text-[14px] text-muted-foreground">
            Nenhum MDF-e encontrado. Cadastre um novo ou importe o XML autorizado.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <DataTable mobileMode="cards">
              <thead>
                <tr>
                  <th>MDF-e</th>
                  <th>Empresa</th>
                  <th>Rota</th>
                  <th>Veículo / motorista</th>
                  <th className="text-right">Carga</th>
                  <th>Emissão</th>
                  <th>Status</th>
                  <th aria-label="Abrir" />
                </tr>
              </thead>
              <tbody>
                {itens.map((mdfe) => (
                  <tr
                    key={mdfe.id}
                    className="cursor-pointer"
                    onClick={() => navigate(`/fiscal/mdfe/${mdfe.id}`)}
                  >
                    <td>
                      <span className="flex items-center gap-2.5">
                        <CadastroAvatar nome={mdfe.empresa_nome} />
                        <span>
                          <b className="block text-[14.5px]">
                            {mdfe.numero ? `Nº ${mdfe.numero}` : 'Sem número'}
                            {mdfe.serie ? `/${mdfe.serie}` : ''}
                          </b>
                          <span className="block text-[12.5px] tabular-nums text-muted-foreground">
                            {chaveResumida(mdfe.chave_acesso)}
                          </span>
                        </span>
                      </span>
                    </td>
                    <td className="max-w-[220px] truncate">{mdfe.empresa_nome}</td>
                    <td className="whitespace-nowrap">
                      {mdfe.uf_inicio || '—'} → {mdfe.uf_fim || '—'}
                    </td>
                    <td>
                      <b className="block text-[14px]">{mdfe.placa_veiculo || '—'}</b>
                      <span className="block text-[12.5px] text-muted-foreground">
                        {mdfe.motorista_nome || 'sem motorista'}
                        {mdfe.expedicao_resumo
                          ? ` · Expedição ${mdfe.expedicao_resumo.codigo}`
                          : ' · sem expedição ligada'}
                      </span>
                    </td>
                    <td className="whitespace-nowrap text-right font-bold tabular-nums">
                      {fmtMoeda(mdfe.valor_carga)}
                    </td>
                    <td className="whitespace-nowrap tabular-nums">{fmtData(mdfe.data_emissao)}</td>
                    <td>
                      <StatusFiscalBadge status={mdfe.status} label={mdfe.status_label} />
                    </td>
                    <td className="text-muted-foreground/50">›</td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </div>
        )}
      </section>
    </div>
  );
}

const CAMPOS: { nome: keyof Mdfe; rotulo: string; tipo?: string }[] = [
  { nome: 'numero', rotulo: 'Número' },
  { nome: 'serie', rotulo: 'Série' },
  { nome: 'chave_acesso', rotulo: 'Chave de acesso (44 posições)' },
  { nome: 'data_emissao', rotulo: 'Data de emissão', tipo: 'date' },
  { nome: 'uf_inicio', rotulo: 'UF início' },
  { nome: 'municipio_inicio', rotulo: 'Município início' },
  { nome: 'uf_fim', rotulo: 'UF fim' },
  { nome: 'municipio_fim', rotulo: 'Município fim' },
  { nome: 'placa_veiculo', rotulo: 'Placa do veículo' },
  { nome: 'motorista_nome', rotulo: 'Motorista' },
  { nome: 'motorista_cpf', rotulo: 'CPF do motorista' },
  { nome: 'valor_carga', rotulo: 'Valor da carga (R$)', tipo: 'number' },
  { nome: 'peso_bruto_kg', rotulo: 'Peso bruto (kg)', tipo: 'number' },
  { nome: 'protocolo_autorizacao', rotulo: 'Protocolo de autorização' },
];

/** Detalhe/novo/importar MDF-e — página dedicada, sem modal. */
export function MdfeDetalhePage({ modo }: { modo: 'novo' | 'detalhe' | 'importar' }) {
  const navigate = useNavigate();
  const { id } = useParams();
  const [form, setForm] = useState<Partial<Mdfe>>({ status: 'RASCUNHO' });
  const [xml, setXml] = useState('');
  const [motivo, setMotivo] = useState('');
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [expedicoes, setExpedicoes] = useState<
    { id: number; codigo: string; motorista_nome: string }[]
  >([]);

  useEffect(() => {
    if (modo === 'importar') return;
    expedicaoService
      .listPaginated({ page_size: 50 })
      .then((lista) =>
        setExpedicoes(
          (lista.results ?? []).map((expedicao) => ({
            id: expedicao.id,
            codigo: expedicao.codigo,
            motorista_nome: expedicao.motorista_nome || '',
          })),
        ),
      )
      .catch(() => setExpedicoes([]));
  }, [modo]);

  useEffect(() => {
    if (modo !== 'detalhe' || !id) return;
    fiscalRedesenhoService
      .mdfeDetalhe(Number(id))
      .then(setForm)
      .catch((e) => setErro(mensagemErroApi(e, 'Não foi possível abrir o MDF-e.')));
  }, [modo, id]);

  const salvar = async () => {
    setSalvando(true);
    setErro('');
    try {
      const salvo = await fiscalRedesenhoService.mdfeSalvar(
        modo === 'detalhe' && id ? Number(id) : null,
        form,
      );
      setAviso('MDF-e salvo.');
      navigate(`/fiscal/mdfe/${salvo.id}`);
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível salvar o MDF-e.'));
    } finally {
      setSalvando(false);
    }
  };

  const importar = async () => {
    setSalvando(true);
    setErro('');
    try {
      const mdfe = await fiscalRedesenhoService.mdfeImportarXml(xml);
      setAviso(mdfe.ja_existia ? 'XML já importado antes.' : 'XML importado.');
      navigate(`/fiscal/mdfe/${mdfe.id}`);
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível importar o XML.'));
    } finally {
      setSalvando(false);
    }
  };

  const acao = async (tipo: 'encerrar' | 'cancelar') => {
    if (!id) return;
    setSalvando(true);
    setErro('');
    try {
      const mdfe =
        tipo === 'encerrar'
          ? await fiscalRedesenhoService.mdfeEncerrar(Number(id))
          : await fiscalRedesenhoService.mdfeCancelar(Number(id), motivo);
      setForm(mdfe);
      setAviso(tipo === 'encerrar' ? 'MDF-e encerrado.' : 'MDF-e cancelado.');
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível concluir a ação.'));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div className="w-full">
      <button
        type="button"
        className="text-[13.5px] font-semibold text-nexus-petrol"
        onClick={() => navigate('/fiscal/mdfe')}
      >
        ‹ Voltar para MDF-e
      </button>
      <h1 className="nexus-heading-xl mt-2">
        {modo === 'importar'
          ? 'Importar XML de MDF-e'
          : modo === 'novo'
            ? 'Novo MDF-e'
            : `MDF-e ${form.numero ? `nº ${form.numero}` : ''}`}
      </h1>
      {form.status_label ? (
        <p className="mt-2">
          <StatusFiscalBadge status={form.status ?? ''} label={form.status_label} />
        </p>
      ) : null}
      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}
      {aviso ? (
        <p className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px]">
          {aviso}
        </p>
      ) : null}

      {modo === 'detalhe' && id ? (
        <div className="mt-6">
          <TrilhaFiscal tipo="mdfe" documentoId={Number(id)} />
        </div>
      ) : null}

      {modo === 'importar' ? (
        <section className="nexus-card mt-6 p-5" aria-label="Importar XML">
          <label className="erp-label" htmlFor="mdfe-xml">
            Conteúdo XML do MDF-e autorizado
          </label>
          <textarea
            id="mdfe-xml"
            className="erp-input mt-1 min-h-[220px] font-mono text-[12px]"
            value={xml}
            onChange={(e) => setXml(e.target.value)}
            placeholder="Cole o XML completo (mdfeProc)…"
          />
          <button
            type="button"
            className="mt-4 inline-flex items-center gap-2 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
            disabled={salvando || !xml.trim()}
            onClick={() => void importar()}
          >
            <FileUp className="h-4 w-4" aria-hidden /> Importar
          </button>
        </section>
      ) : (
        <section className="nexus-card mt-6 p-5" aria-label="Dados do MDF-e">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <label className="erp-label" htmlFor="mdfe-status">Status</label>
              <select
                id="mdfe-status"
                className="erp-input mt-1"
                value={form.status ?? 'RASCUNHO'}
                onChange={(e) =>
                  setForm((atual) => ({ ...atual, status: e.target.value as Mdfe['status'] }))
                }
              >
                <option value="RASCUNHO">Rascunho</option>
                <option value="AUTORIZADO">Autorizado</option>
                <option value="ENCERRADO">Encerrado</option>
                <option value="CANCELADO">Cancelado</option>
              </select>
            </div>
            <div>
              <label className="erp-label" htmlFor="mdfe-expedicao">
                Expedição da viagem
              </label>
              <select
                id="mdfe-expedicao"
                className="erp-input mt-1"
                value={form.expedicao ?? ''}
                onChange={(e) =>
                  setForm((atual) => ({
                    ...atual,
                    expedicao: e.target.value ? Number(e.target.value) : null,
                  }))
                }
              >
                <option value="">Sem expedição ligada</option>
                {expedicoes.map((expedicao) => (
                  <option key={expedicao.id} value={expedicao.id}>
                    {expedicao.codigo}
                    {expedicao.motorista_nome
                      ? ` · ${expedicao.motorista_nome}`
                      : ''}
                  </option>
                ))}
              </select>
              {form.expedicao_resumo ? (
                <p className="mt-1.5 text-[13px]">
                  <Link
                    to={form.expedicao_resumo.rota}
                    className="font-semibold text-nexus-petrol hover:underline"
                  >
                    Abrir expedição {form.expedicao_resumo.codigo} ›
                  </Link>
                  {form.expedicao_resumo.motorista_nome ? (
                    <>
                      {' · '}
                      <Link
                        to={`/expedicao?motorista=${encodeURIComponent(form.expedicao_resumo.motorista_nome)}`}
                        className="font-semibold text-nexus-petrol hover:underline"
                      >
                        Motorista {form.expedicao_resumo.motorista_nome} ›
                      </Link>
                    </>
                  ) : null}
                </p>
              ) : null}
            </div>
            {CAMPOS.map((campo) => (
              <div key={campo.nome}>
                <label className="erp-label" htmlFor={`mdfe-${campo.nome}`}>
                  {campo.rotulo}
                </label>
                <input
                  id={`mdfe-${campo.nome}`}
                  type={campo.tipo ?? 'text'}
                  step={campo.tipo === 'number' ? '0.01' : undefined}
                  className="erp-input mt-1"
                  value={String(form[campo.nome] ?? '')}
                  onChange={(e) =>
                    setForm((atual) => ({ ...atual, [campo.nome]: e.target.value }))
                  }
                />
              </div>
            ))}
          </div>
          <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div>
              <label className="erp-label" htmlFor="mdfe-chaves-nfe">
                Chaves de NF-e vinculadas (uma por linha)
              </label>
              <textarea
                id="mdfe-chaves-nfe"
                className="erp-input mt-1 min-h-[90px] font-mono text-[12px]"
                value={(form.chaves_nfe_vinculadas ?? []).join('\n')}
                onChange={(e) =>
                  setForm((atual) => ({
                    ...atual,
                    chaves_nfe_vinculadas: e.target.value
                      .split('\n')
                      .map((linha) => linha.trim())
                      .filter(Boolean),
                  }))
                }
              />
            </div>
            <div>
              <label className="erp-label" htmlFor="mdfe-chaves-cte">
                Chaves de CT-e vinculadas (uma por linha)
              </label>
              <textarea
                id="mdfe-chaves-cte"
                className="erp-input mt-1 min-h-[90px] font-mono text-[12px]"
                value={(form.chaves_cte_vinculadas ?? []).join('\n')}
                onChange={(e) =>
                  setForm((atual) => ({
                    ...atual,
                    chaves_cte_vinculadas: e.target.value
                      .split('\n')
                      .map((linha) => linha.trim())
                      .filter(Boolean),
                  }))
                }
              />
            </div>
          </div>
          <div className="mt-5 flex flex-wrap gap-2">
            <button
              type="button"
              className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
              disabled={salvando}
              onClick={() => void salvar()}
            >
              Salvar MDF-e
            </button>
            {modo === 'detalhe' && form.status === 'AUTORIZADO' ? (
              <button
                type="button"
                className="rounded-[10px] border border-border bg-card px-4 py-2 text-[14px] font-semibold disabled:opacity-60"
                disabled={salvando}
                onClick={() => void acao('encerrar')}
              >
                Encerrar viagem
              </button>
            ) : null}
          </div>
          {modo === 'detalhe' && form.status !== 'CANCELADO' && form.status !== 'ENCERRADO' ? (
            <div className="mt-6 border-t border-border pt-4">
              <label className="erp-label" htmlFor="mdfe-motivo">
                Motivo do cancelamento (mínimo 15 caracteres)
              </label>
              <div className="mt-1 flex flex-wrap gap-2">
                <input
                  id="mdfe-motivo"
                  className="erp-input min-w-[280px] flex-1"
                  value={motivo}
                  onChange={(e) => setMotivo(e.target.value)}
                />
                <button
                  type="button"
                  className="rounded-[10px] border border-destructive/40 bg-card px-4 py-2 text-[14px] font-semibold text-destructive disabled:opacity-60"
                  disabled={salvando || motivo.trim().length < 15}
                  onClick={() => void acao('cancelar')}
                >
                  Cancelar MDF-e
                </button>
              </div>
            </div>
          ) : null}
        </section>
      )}
    </div>
  );
}
