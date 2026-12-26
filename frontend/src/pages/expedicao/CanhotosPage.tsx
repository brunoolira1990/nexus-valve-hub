import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { canhotosService } from '@/services/api/canhotos';
import type { CanhotoEntrega, ResumoCanhotos, StatusCanhoto } from '@/types';

/**
 * Canhoto digital (Onda 2, Módulo 5) — página dedicada com breadcrumb
 * (via shell), sem modal: busca por NF-e/pedido/cliente/recebedor,
 * filtro por status (pendente/recebido/divergência), registro com
 * foto do canhoto assinado e resumo de pendências.
 *
 * O registro rápido na expedição continua existindo e também gera um
 * canhoto histórico consultável aqui.
 */
const formatarDataHora = (valor: string | null) => {
  if (!valor) return '—';
  const data = new Date(valor);
  if (Number.isNaN(data.getTime())) return valor;
  return data.toLocaleString('pt-BR');
};

export const CanhotosPage = () => {
  const [canhotos, setCanhotos] = useState<CanhotoEntrega[]>([]);
  const [resumo, setResumo] = useState<ResumoCanhotos | null>(null);
  const [busca, setBusca] = useState('');
  const [statusFiltro, setStatusFiltro] = useState<StatusCanhoto | ''>('');
  const [erro, setErro] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [formularioAberto, setFormularioAberto] = useState(false);

  const [editandoId, setEditandoId] = useState<number | null>(null);
  const [status, setStatus] = useState<StatusCanhoto>('PENDENTE');
  const [recebedorNome, setRecebedorNome] = useState('');
  const [recebedorDocumento, setRecebedorDocumento] = useState('');
  const [dataHoraEntrega, setDataHoraEntrega] = useState('');
  const [observacao, setObservacao] = useState('');
  const [expedicaoId, setExpedicaoId] = useState('');
  const [arquivo, setArquivo] = useState<File | null>(null);

  const carregar = useCallback(async () => {
    try {
      const [lista, resumoAtual] = await Promise.all([
        canhotosService.list({ search: busca || undefined, status: statusFiltro }),
        canhotosService.resumo(),
      ]);
      setCanhotos(lista);
      setResumo(resumoAtual);
      setErro('');
    } catch {
      setErro('Não foi possível carregar os canhotos. Tente recarregar a página.');
    }
  }, [busca, statusFiltro]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const limparFormulario = () => {
    setFormularioAberto(false);
    setEditandoId(null);
    setStatus('PENDENTE');
    setRecebedorNome('');
    setRecebedorDocumento('');
    setDataHoraEntrega('');
    setObservacao('');
    setExpedicaoId('');
    setArquivo(null);
  };

  const editar = (canhoto: CanhotoEntrega) => {
    setFormularioAberto(true);
    window.setTimeout(() => document.getElementById('formulario-canhoto')?.scrollIntoView({ behavior: 'smooth' }), 50);
    setEditandoId(canhoto.id);
    setStatus(canhoto.status);
    setRecebedorNome(canhoto.recebedor_nome);
    setRecebedorDocumento(canhoto.recebedor_documento);
    setDataHoraEntrega(
      canhoto.data_hora_entrega ? canhoto.data_hora_entrega.slice(0, 16) : '',
    );
    setObservacao(canhoto.observacao);
    setExpedicaoId(canhoto.expedicao ? String(canhoto.expedicao) : '');
    setArquivo(null);
  };

  const salvar = async () => {
    if (status === 'RECEBIDO' && !recebedorNome.trim()) {
      setErro('Informe quem recebeu a entrega para marcar como recebido.');
      return;
    }
    setSalvando(true);
    try {
      const dados = {
        status,
        recebedor_nome: recebedorNome.trim(),
        recebedor_documento: recebedorDocumento.trim(),
        data_hora_entrega: dataHoraEntrega || null,
        observacao: observacao.trim(),
        expedicao: expedicaoId ? Number(expedicaoId) : null,
        arquivo,
      };
      if (editandoId) {
        await canhotosService.update(editandoId, dados);
      } else {
        await canhotosService.create(dados);
      }
      limparFormulario();
      await carregar();
    } catch {
      setErro('Não foi possível salvar o canhoto. Confira os dados e tente de novo.');
    } finally {
      setSalvando(false);
    }
  };

  const excluir = async (canhoto: CanhotoEntrega) => {
    try {
      await canhotosService.delete(canhoto.id);
      if (editandoId === canhoto.id) limparFormulario();
      await carregar();
    } catch {
      setErro('Não foi possível excluir o canhoto.');
    }
  };

  const inputClass =
    'mt-1 w-full rounded-[10px] border border-border bg-card px-3 py-2 text-[14px]';
  const labelClass = 'block text-[13px] font-semibold text-nexus-ink';

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Canhotos de entrega</h1>
      <p className="mt-1.5 max-w-[760px] text-[15.5px] text-muted-foreground">
        Comprovante de entrega com assinatura na tela do entregador (ou foto do canhoto), quem recebeu e
        quando. Busque por NF-e, pedido, cliente ou recebedor e acompanhe
        pendências e divergências.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}

      {resumo ? (
        <section className="nexus-card mt-6 p-5" aria-label="Resumo de canhotos">
          <div className="flex flex-wrap gap-6 text-[14px]">
            <span><strong>{resumo.pendentes}</strong> pendente(s)</span>
            <span><strong>{resumo.recebidos}</strong> recebido(s)</span>
            <span><strong>{resumo.divergencias}</strong> divergência(s)</span>
            <span><strong>{resumo.total}</strong> no total</span>
          </div>
        </section>
      ) : null}

      <div className="mt-6">
        <button
          type="button"
          aria-expanded={formularioAberto}
          onClick={() => setFormularioAberto((aberto) => !aberto)}
          className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white"
        >
          {formularioAberto ? 'Fechar formulário' : 'Novo canhoto'}
        </button>
      </div>

      <section className="nexus-card mt-6 p-5" aria-label="Canhotos">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">
          Canhotos
        </h2>
        <div className="mt-4 flex flex-wrap gap-3">
          <input aria-label="Buscar canhoto" className={`${inputClass} max-w-[380px]`}
            placeholder="Buscar por NF-e, pedido, cliente ou recebedor…"
            value={busca} onChange={(e) => setBusca(e.target.value)} />
          <select aria-label="Filtrar por status" className={`${inputClass} max-w-[220px]`}
            value={statusFiltro}
            onChange={(e) => setStatusFiltro(e.target.value as StatusCanhoto | '')}>
            <option value="">Todos os status</option>
            <option value="PENDENTE">Pendente</option>
            <option value="RECEBIDO">Recebido</option>
            <option value="DIVERGENCIA">Divergência</option>
          </select>
        </div>
        {canhotos.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            Nenhum canhoto encontrado.
          </p>
        ) : (
          <ul className="mt-3 divide-y divide-border">
            {canhotos.map((canhoto) => (
              <li key={canhoto.id} className="flex flex-wrap items-center gap-3 py-3">
                <div className="min-w-[260px] flex-1">
                  <p className="text-[14px] font-semibold text-nexus-ink">
                    {canhoto.cliente_nome || 'Cliente não informado'}
                    <span className="ml-2 rounded-full border border-border px-2 py-0.5 text-[12px] font-semibold">
                      {canhoto.status_label}
                    </span>
                  </p>
                  <p className="text-[13px] text-muted-foreground">
                    {canhoto.nfe_saida_numero ? `NF-e ${canhoto.nfe_saida_numero} · ` : ''}
                    {canhoto.pedido_venda_numero ? `Pedido ${canhoto.pedido_venda_numero} · ` : ''}
                    {canhoto.expedicao_codigo ? (
                      canhoto.expedicao ? (
                        <>
                          <Link className="text-primary hover:underline" to={`/expedicao/${canhoto.expedicao}`}>
                            Expedição {canhoto.expedicao_codigo}
                          </Link>{' '}
                          ·{' '}
                        </>
                      ) : (
                        `Expedição ${canhoto.expedicao_codigo} · `
                      )
                    ) : (
                      ''
                    )}
                    Recebeu: {canhoto.recebedor_nome || '—'} ·{' '}
                    {formatarDataHora(canhoto.data_hora_entrega)}
                    {canhoto.metodo_label ? ` · ${canhoto.metodo_label}` : ''}
                    {canhoto.local_tipo_label ? ` · ${canhoto.local_tipo_label}` : ''}
                    {canhoto.observacao ? ` · ${canhoto.observacao}` : ''}
                  </p>
                </div>
                {canhoto.assinatura_url ? (
                  <a href={canhoto.assinatura_url} target="_blank" rel="noreferrer"
                    className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold">
                    Ver assinatura
                  </a>
                ) : null}
                {canhoto.foto_url ? (
                  <a href={canhoto.foto_url} target="_blank" rel="noreferrer"
                    className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold">
                    Ver foto da entrega
                  </a>
                ) : null}
                {canhoto.arquivo_url ? (
                  <a href={canhoto.arquivo_url} target="_blank" rel="noreferrer"
                    className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold">
                    Ver foto
                  </a>
                ) : null}
                <button type="button" onClick={() => editar(canhoto)}
                  className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold">
                  Editar
                </button>
                <button type="button" onClick={() => void excluir(canhoto)}
                  className="rounded-[10px] border border-border px-3 py-1.5 text-[13px] font-semibold">
                  Excluir
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      {formularioAberto ? (
        <section id="formulario-canhoto" className="nexus-card mt-6 p-5" aria-label="Formulário de canhoto">
          <h2 className="font-display text-base font-semibold text-nexus-petrol">
            {editandoId ? 'Editar canhoto' : 'Novo canhoto'}
          </h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            <label className={labelClass}>
              Status
              <select aria-label="Status" className={inputClass} value={status}
                onChange={(e) => setStatus(e.target.value as StatusCanhoto)}>
                <option value="PENDENTE">Pendente</option>
                <option value="RECEBIDO">Recebido</option>
                <option value="DIVERGENCIA">Divergência</option>
              </select>
            </label>
            <label className={labelClass}>
              Quem recebeu
              <input aria-label="Quem recebeu" className={inputClass} value={recebedorNome}
                onChange={(e) => setRecebedorNome(e.target.value)} />
            </label>
            <label className={labelClass}>
              Documento do recebedor
              <input aria-label="Documento do recebedor" className={inputClass}
                value={recebedorDocumento}
                onChange={(e) => setRecebedorDocumento(e.target.value)} />
            </label>
            <label className={labelClass}>
              Data e hora da entrega
              <input aria-label="Data e hora da entrega" type="datetime-local"
                className={inputClass} value={dataHoraEntrega}
                onChange={(e) => setDataHoraEntrega(e.target.value)} />
            </label>
            <label className={labelClass}>
              Expedição (opcional)
              <input aria-label="Expedição" className={inputClass} value={expedicaoId}
                inputMode="numeric" placeholder="número da expedição, se houver"
                onChange={(e) => setExpedicaoId(e.target.value)} />
            </label>
            <label className={labelClass}>
              Foto do canhoto assinado
              <input aria-label="Foto do canhoto" type="file"
                accept=".pdf,.png,.jpg,.jpeg,.webp" className={inputClass}
                onChange={(e) => setArquivo(e.target.files?.[0] ?? null)} />
            </label>
            <label className={`${labelClass} sm:col-span-3`}>
              Observações
              <input aria-label="Observações" className={inputClass} value={observacao}
                placeholder="Ex.: entregue sem avaria, faltou 1 volume…"
                onChange={(e) => setObservacao(e.target.value)} />
            </label>
          </div>
          <div className="mt-4 flex gap-3">
            <button type="button" onClick={() => void salvar()} disabled={salvando}
              className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60">
              {salvando ? 'Salvando…' : 'Salvar canhoto'}
            </button>
            {editandoId ? (
              <button type="button" onClick={limparFormulario}
                className="rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold">
                Cancelar edição
              </button>
            ) : null}
          </div>
        </section>
      ) : null}
    </div>
  );
};

export default CanhotosPage;
