import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  PackageSearch,
  ShieldAlert,
} from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { rncRmaService } from '@/services/api/rncRma';
import type {
  AutorizacaoDevolucao,
  PainelRncRma,
  RegistroNaoConformidade,
} from '@/types/rncRma';
import type { Produto } from '@/types';
import {
  KpiCard,
  ProdutoBuscaSelect,
  fmtData,
  fmtMoeda,
  fmtQtd,
  inputClass,
  labelClass,
  mensagemErroApi,
} from '../estoque/shared';

export function StatusQualidadeBadge({
  status,
  label,
}: {
  status: string;
  label: string;
}) {
  const classe =
    status === 'CONCLUIDA'
      ? 'bg-success-soft text-success-soft-foreground'
      : status === 'CANCELADA'
        ? 'bg-muted text-muted-foreground'
        : status === 'EM_INSPECAO' || status === 'EM_CORRECAO' || status === 'EM_ANALISE'
          ? 'bg-info-soft text-info-soft-foreground'
          : 'bg-warning-soft text-warning-soft-foreground';
  return (
    <span
      className={`inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${classe}`}
    >
      {label}
    </span>
  );
}

export function SeveridadeBadge({ severidade, label }: { severidade: string; label: string }) {
  const classe =
    severidade === 'CRITICA' || severidade === 'ALTA'
      ? 'bg-destructive-soft text-destructive-soft-foreground'
      : severidade === 'MEDIA'
        ? 'bg-warning-soft text-warning-soft-foreground'
        : 'bg-muted text-muted-foreground';
  return (
    <span
      className={`inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${classe}`}
    >
      {label}
    </span>
  );
}

function GrupoResumo({
  titulo,
  grupos,
}: {
  titulo: string;
  grupos: PainelRncRma['por_motivo'];
}) {
  if (grupos.length === 0) return null;
  const maximo = Math.max(...grupos.map((g) => g.total), 1);
  return (
    <div>
      <h3 className="text-[13px] font-semibold text-nexus-ink">{titulo}</h3>
      <ul className="mt-2 space-y-1.5">
        {grupos.slice(0, 5).map((grupo) => (
          <li key={grupo.chave} className="text-[13px]">
            <div className="flex items-baseline justify-between gap-2">
              <span className="truncate font-medium">{grupo.rotulo}</span>
              <span className="tabular-nums text-muted-foreground">
                {grupo.total} ({grupo.abertos} abertos)
              </span>
            </div>
            <div className="mt-0.5 h-1.5 rounded-full bg-muted">
              <div
                className="h-1.5 rounded-full bg-nexus-petrol"
                style={{ width: `${(grupo.total / maximo) * 100}%` }}
              />
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

/**
 * RNC/RMA (Onda 2, Modulo 10) — nao conformidades, plano de acao e
 * devolucoes/trocas com quarentena e inspecao, no hub de Qualidade.
 */
const RncRmaPage = () => {
  const navigate = useNavigate();
  const [rncs, setRncs] = useState<RegistroNaoConformidade[]>([]);
  const [rmas, setRmas] = useState<AutorizacaoDevolucao[]>([]);
  const [painel, setPainel] = useState<PainelRncRma | null>(null);
  const [busca, setBusca] = useState('');
  const [statusFiltro, setStatusFiltro] = useState('');
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [salvando, setSalvando] = useState(false);

  const [produto, setProduto] = useState<Produto | null>(null);
  const [origem, setOrigem] = useState('CLIENTE');
  const [titulo, setTitulo] = useState('');
  const [clienteId, setClienteId] = useState('');
  const [fornecedorId, setFornecedorId] = useState('');
  const [quantidade, setQuantidade] = useState('');
  const [motivo, setMotivo] = useState('DEFEITO_PRODUTO');
  const [severidade, setSeveridade] = useState('MEDIA');
  const [responsavel, setResponsavel] = useState('');
  const [prazo, setPrazo] = useState('');
  const [descricao, setDescricao] = useState('');

  const carregar = useCallback(async () => {
    try {
      const [listaRnc, listaRma, painelAtual] = await Promise.all([
        rncRmaService.listRncs({ search: busca || undefined, status: statusFiltro }),
        rncRmaService.listRmas({ search: busca || undefined }),
        rncRmaService.painel(),
      ]);
      setRncs(listaRnc);
      setRmas(listaRma);
      setPainel(painelAtual);
      setErro('');
    } catch {
      setErro('Não foi possível carregar problemas de qualidade e devoluções. Tente recarregar a página.');
    }
  }, [busca, statusFiltro]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const criarRnc = async () => {
    setSalvando(true);
    setAviso('');
    try {
      const rnc = await rncRmaService.createRnc({
        origem,
        produto: produto?.id,
        titulo: titulo.trim(),
        cliente: clienteId ? Number(clienteId) : null,
        fornecedor: fornecedorId ? Number(fornecedorId) : null,
        quantidade_afetada: quantidade || '0',
        motivo,
        severidade,
        responsavel: responsavel.trim(),
        prazo_resolucao: prazo || null,
        descricao: descricao.trim(),
      });
      setAviso(`Problema de qualidade ${rnc.numero} aberto.`);
      setTitulo('');
      setDescricao('');
      await carregar();
      navigate(`/qualidade/rnc/${rnc.id}`);
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível abrir o problema de qualidade.'));
    } finally {
      setSalvando(false);
    }
  };

  const kpis = painel?.kpis;

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Problemas de qualidade e devoluções</h1>
      <p className="mt-1.5 max-w-[880px] text-[15.5px] text-muted-foreground">
        Registre a não conformidade (cliente, fornecedor ou interna), trate com plano
        de ação e verificação de eficácia e autorize a devolução/troca: o material
        entra em quarentena, é inspecionado e só volta ao estoque bom se aprovado.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}
      {aviso ? (
        <p className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-success">
          {aviso}
        </p>
      ) : null}

      {kpis ? (
        <section aria-label="Resumo de qualidade" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard
            icon={<ShieldAlert className="h-4 w-4" />}
            label="Problemas de qualidade abertos"
            value={String(kpis.rnc_abertos)}
            detail={`${kpis.rnc_criticos} alta/crítica · ${kpis.rnc_atrasados} atrasados`}
            tom={kpis.rnc_criticos > 0 ? 'erro' : undefined}
          />
          <KpiCard
            icon={<PackageSearch className="h-4 w-4" />}
            label="Em quarentena"
            value={fmtMoeda(kpis.valor_em_quarentena)}
            detail={`${fmtQtd(kpis.quantidade_em_quarentena)} aguardando inspeção · ${kpis.rma_abertos} devoluções/trocas abertas`}
            tom={Number(kpis.valor_em_quarentena) > 0 ? 'alerta' : undefined}
          />
          <KpiCard
            icon={<ClipboardList className="h-4 w-4" />}
            label="Ações do plano"
            value={String(kpis.acoes_abertas)}
            detail={`${kpis.acoes_vencidas} vencidas · ${kpis.acoes_eficacia_pendente} aguardando eficácia`}
            tom={kpis.acoes_vencidas > 0 ? 'erro' : undefined}
          />
          <KpiCard
            icon={<CheckCircle2 className="h-4 w-4" />}
            label="Resolução"
            value={`${kpis.tempo_medio_resolucao_dias.replace('.', ',')} dias`}
            detail={`${kpis.rnc_concluidos_mes} problemas de qualidade concluídos no mês · ressarcimento pendente ${fmtMoeda(kpis.ressarcimento_pendente)}`}
            tom="positivo"
          />
        </section>
      ) : null}

      {painel && (painel.proximos_prazos.length > 0 || painel.acoes_proximas.length > 0) ? (
        <section className="nexus-card mt-6 p-5" aria-label="Prazos de qualidade">
          <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
            <CalendarClock className="h-4 w-4" /> Próximos prazos
          </h2>
          <ul className="mt-3 divide-y divide-border">
            {painel.proximos_prazos.map((prazoItem) => (
              <li key={`rnc-${prazoItem.id}`}>
                <button
                  type="button"
                  className="flex w-full flex-wrap items-center gap-x-3 gap-y-1 py-2.5 text-left text-[13.5px] hover:bg-muted/40"
                  onClick={() => navigate(`/qualidade/rnc/${prazoItem.id}`)}
                >
                  <span className="font-mono font-semibold">{prazoItem.numero}</span>
                  <span className="font-medium">{prazoItem.titulo}</span>
                  <span className="text-muted-foreground">{prazoItem.produto_descricao}</span>
                  <SeveridadeBadge severidade={prazoItem.severidade} label={prazoItem.severidade_label} />
                  <span className={prazoItem.atrasado ? 'font-semibold text-destructive' : 'text-muted-foreground'}>
                    {prazoItem.atrasado ? (
                      <span className="inline-flex items-center gap-1">
                        <AlertTriangle className="h-3.5 w-3.5" /> atrasado ·{' '}
                      </span>
                    ) : null}
                    {fmtData(prazoItem.prazo_resolucao)}
                  </span>
                </button>
              </li>
            ))}
            {painel.acoes_proximas.map((acao) => (
              <li key={`acao-${acao.id}`}>
                <button
                  type="button"
                  className="flex w-full flex-wrap items-center gap-x-3 gap-y-1 py-2.5 text-left text-[13.5px] hover:bg-muted/40"
                  onClick={() => navigate(`/qualidade/rnc/${acao.rnc_id}`)}
                >
                  <span className="font-mono font-semibold">{acao.rnc_numero}</span>
                  <span className="font-medium">
                    {acao.tipo_label}: {acao.descricao}
                  </span>
                  <span className="text-muted-foreground">{acao.responsavel}</span>
                  <span className={acao.vencida ? 'font-semibold text-destructive' : 'text-muted-foreground'}>
                    {acao.vencida ? 'vencida · ' : ''}
                    {fmtData(acao.prazo)}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {painel ? (
        <section className="nexus-card mt-6 p-5" aria-label="Indicadores de não conformidade">
          <h2 className="font-display text-base font-semibold text-nexus-petrol">
            Onde a não conformidade nasce
          </h2>
          <div className="mt-4 grid gap-6 md:grid-cols-2 xl:grid-cols-4">
            <GrupoResumo titulo="Por motivo" grupos={painel.por_motivo} />
            <GrupoResumo titulo="Por origem" grupos={painel.por_origem} />
            <GrupoResumo titulo="Por fornecedor" grupos={painel.por_fornecedor} />
            <GrupoResumo titulo="Por produto" grupos={painel.por_produto} />
          </div>
        </section>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Novo problema de qualidade">
        <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
          <ShieldAlert className="h-4 w-4" /> Abrir problema de qualidade
        </h2>
        <p className="mt-1 text-[13px] text-muted-foreground">
          Origem cliente exige o cliente; origem fornecedor exige o fornecedor.
          Pedido, NF-e, expedição, canhoto e certificado podem ser vinculados depois
          no detalhe (IDs), como nos demais módulos.
        </p>
        <div className="mt-4 grid gap-4 sm:grid-cols-3">
          <label className={labelClass}>
            Origem
            <select
              aria-label="Origem do problema de qualidade"
              className={inputClass}
              value={origem}
              onChange={(e) => setOrigem(e.target.value)}
            >
              <option value="CLIENTE">Cliente</option>
              <option value="FORNECEDOR">Fornecedor</option>
              <option value="INTERNO">Interno</option>
            </select>
          </label>
          <ProdutoBuscaSelect label="Produto" valueId={produto?.id ?? null} onSelect={setProduto} />
          <label className={labelClass}>
            Título da ocorrência
            <input
              aria-label="Título da ocorrência"
              className={inputClass}
              placeholder="Ex.: válvula com vazamento na haste"
              value={titulo}
              onChange={(e) => setTitulo(e.target.value)}
            />
          </label>
          <label className={labelClass}>
            Cliente (ID)
            <input
              aria-label="Cliente do problema de qualidade"
              className={inputClass}
              inputMode="numeric"
              value={clienteId}
              onChange={(e) => setClienteId(e.target.value)}
            />
          </label>
          <label className={labelClass}>
            Fornecedor (ID)
            <input
              aria-label="Fornecedor do problema de qualidade"
              className={inputClass}
              inputMode="numeric"
              value={fornecedorId}
              onChange={(e) => setFornecedorId(e.target.value)}
            />
          </label>
          <label className={labelClass}>
            Quantidade afetada
            <input
              aria-label="Quantidade afetada"
              className={inputClass}
              inputMode="decimal"
              value={quantidade}
              onChange={(e) => setQuantidade(e.target.value)}
            />
          </label>
          <label className={labelClass}>
            Motivo
            <select
              aria-label="Motivo do problema de qualidade"
              className={inputClass}
              value={motivo}
              onChange={(e) => setMotivo(e.target.value)}
            >
              <option value="DEFEITO_PRODUTO">Defeito do produto</option>
              <option value="DIVERGENCIA_ESPECIFICACAO">Divergência de especificação</option>
              <option value="AVARIA_TRANSPORTE">Avaria no transporte</option>
              <option value="EMBALAGEM">Embalagem</option>
              <option value="QUANTIDADE_DIVERGENTE">Quantidade divergente</option>
              <option value="DOCUMENTACAO_CERTIFICADO">Documentação/certificado</option>
              <option value="ATRASO_ENTREGA">Atraso de entrega</option>
              <option value="OUTRO">Outro</option>
            </select>
          </label>
          <label className={labelClass}>
            Severidade
            <select
              aria-label="Severidade do problema de qualidade"
              className={inputClass}
              value={severidade}
              onChange={(e) => setSeveridade(e.target.value)}
            >
              <option value="BAIXA">Baixa</option>
              <option value="MEDIA">Média</option>
              <option value="ALTA">Alta</option>
              <option value="CRITICA">Crítica</option>
            </select>
          </label>
          <label className={labelClass}>
            Prazo de resolução
            <input
              aria-label="Prazo de resolução do problema de qualidade"
              type="date"
              className={inputClass}
              value={prazo}
              onChange={(e) => setPrazo(e.target.value)}
            />
          </label>
          <label className={labelClass}>
            Responsável
            <input
              aria-label="Responsável pelo problema de qualidade"
              className={inputClass}
              value={responsavel}
              onChange={(e) => setResponsavel(e.target.value)}
            />
          </label>
          <label className={`${labelClass} sm:col-span-2`}>
            Descrição
            <input
              aria-label="Descrição do problema de qualidade"
              className={inputClass}
              placeholder="O que aconteceu, onde foi detectado…"
              value={descricao}
              onChange={(e) => setDescricao(e.target.value)}
            />
          </label>
        </div>
        <div className="mt-4">
          <button
            type="button"
            disabled={salvando || !produto || !titulo.trim()}
            className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
            onClick={() => void criarRnc()}
          >
            Abrir problema de qualidade
          </button>
        </div>
      </section>

      <section className="nexus-card mt-6 p-5" aria-label="Registros de não conformidade">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">
          Problemas de qualidade
        </h2>
        <div className="mt-4 flex flex-wrap gap-3">
          <input
            aria-label="Buscar problema de qualidade ou devolução/troca"
            className={`${inputClass} max-w-[380px]`}
            placeholder="Buscar por número, produto, cliente ou fornecedor…"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
          />
          <select
            aria-label="Filtrar problemas de qualidade por status"
            className={`${inputClass} max-w-[240px]`}
            value={statusFiltro}
            onChange={(e) => setStatusFiltro(e.target.value)}
          >
            <option value="">Todos os status</option>
            <option value="ABERTA">Aberta</option>
            <option value="EM_ANALISE">Em análise</option>
            <option value="AGUARDANDO_CLIENTE">Aguardando cliente</option>
            <option value="AGUARDANDO_FORNECEDOR">Aguardando fornecedor</option>
            <option value="EM_CORRECAO">Em correção</option>
            <option value="CONCLUIDA">Concluída</option>
            <option value="CANCELADA">Cancelada</option>
          </select>
        </div>
        {rncs.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            Nenhum problema de qualidade encontrado.
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <DataTable className="min-w-[1080px]">
              <thead>
                <tr>
                  <th>Problema de qualidade / ocorrência</th>
                  <th>Origem / envolvido</th>
                  <th>Produto</th>
                  <th>Plano de ação</th>
                  <th>Prazo</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {rncs.map((rnc) => (
                  <tr
                    key={rnc.id}
                    className="cursor-pointer"
                    title={`Abrir ${rnc.numero}`}
                    onClick={() => navigate(`/qualidade/rnc/${rnc.id}`)}
                  >
                    <td>
                      <div className="font-semibold leading-snug">{rnc.titulo}</div>
                      <div className="mt-0.5 font-mono text-xs text-muted-foreground">
                        {rnc.numero} · {rnc.motivo_label}
                        {rnc.responsavel ? ` · ${rnc.responsavel}` : ''}
                      </div>
                    </td>
                    <td>
                      <div className="font-medium">
                        {rnc.origem_label}
                        {rnc.cliente_nome || rnc.fornecedor_nome
                          ? `: ${rnc.cliente_nome || rnc.fornecedor_nome}`
                          : ''}
                      </div>
                      <div className="text-xs text-muted-foreground">
                        {rnc.pedido_venda_numero
                          ? `Pedido ${rnc.pedido_venda_numero}`
                          : 'Sem pedido vinculado'}
                        {rnc.cliente_cnpj_mascarado || rnc.fornecedor_cnpj_mascarado
                          ? ` · CNPJ ${rnc.cliente_cnpj_mascarado || rnc.fornecedor_cnpj_mascarado}`
                          : ''}
                      </div>
                    </td>
                    <td>
                      <div className="font-medium">{rnc.produto_descricao}</div>
                      <div className="text-xs tabular-nums text-muted-foreground">
                        {rnc.produto_codigo} · {fmtQtd(rnc.quantidade_afetada)} afetadas
                      </div>
                    </td>
                    <td className="tabular-nums">
                      {rnc.acoes_abertas}/{rnc.acoes_total} ações abertas
                      {rnc.rmas_total > 0 ? (
                        <div className="text-xs text-muted-foreground">
                          {rnc.rmas_total} devolução/troca vinculada(s)
                        </div>
                      ) : null}
                    </td>
                    <td className={`tabular-nums ${rnc.atrasado ? 'font-semibold text-destructive' : ''}`}>
                      {fmtData(rnc.prazo_resolucao)}
                      {rnc.atrasado ? ' · atrasado' : ''}
                      <div className="mt-1">
                        <SeveridadeBadge severidade={rnc.severidade} label={rnc.severidade_label} />
                      </div>
                    </td>
                    <td>
                      <StatusQualidadeBadge status={rnc.status} label={rnc.status_label} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </div>
        )}
      </section>

      <section className="nexus-card mt-6 p-5" aria-label="Autorizações de devolução">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">
          Devoluções e trocas
        </h2>
        {rmas.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">
            Nenhuma devolução/troca encontrada. Autorize a partir de um problema de qualidade.
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <DataTable className="min-w-[980px]">
              <thead>
                <tr>
                  <th>Devolução/troca / tipo</th>
                  <th>Cliente / fornecedor</th>
                  <th>Recebimento</th>
                  <th>Quarentena</th>
                  <th>Compensação</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {rmas.map((rma) => (
                  <tr
                    key={rma.id}
                    className="cursor-pointer"
                    title={`Abrir ${rma.numero}`}
                    onClick={() => navigate(`/qualidade/rma/${rma.id}`)}
                  >
                    <td>
                      <div className="font-semibold leading-snug">{rma.tipo_label}</div>
                      <div className="mt-0.5 font-mono text-xs text-muted-foreground">
                        {rma.numero}
                        {rma.rnc_numero ? ` · ${rma.rnc_numero}` : ''}
                        {rma.pedido_venda_numero ? ` · pedido ${rma.pedido_venda_numero}` : ''}
                      </div>
                    </td>
                    <td>
                      <div className="font-medium">
                        {rma.cliente_nome || rma.fornecedor_nome || '—'}
                      </div>
                      <div className="text-xs text-muted-foreground">
                        {rma.cliente_cnpj_mascarado || rma.fornecedor_cnpj_mascarado
                          ? `CNPJ ${rma.cliente_cnpj_mascarado || rma.fornecedor_cnpj_mascarado}`
                          : ''}
                        {rma.fornecedor_nome && rma.cliente_nome
                          ? ` · ressarcimento: ${rma.fornecedor_nome}`
                          : ''}
                      </div>
                    </td>
                    <td className="tabular-nums">
                      <div className="font-bold">
                        {fmtQtd(rma.quantidade_recebida_total)} /{' '}
                        {fmtQtd(rma.quantidade_autorizada_total)}
                      </div>
                      <div className="text-xs text-muted-foreground">
                        {rma.itens_total} item(ns)
                        {rma.validade_autorizacao
                          ? ` · validade ${fmtData(rma.validade_autorizacao)}`
                          : ''}
                      </div>
                    </td>
                    <td className="tabular-nums">
                      <div className="font-bold">{fmtMoeda(rma.valor_em_quarentena_total)}</div>
                      <div className="text-xs text-muted-foreground">
                        {fmtQtd(rma.quantidade_em_quarentena_total)} em{' '}
                        {rma.deposito_quarentena_nome || 'quarentena'}
                      </div>
                    </td>
                    <td>
                      <div className="font-medium">{rma.compensacao_label}</div>
                      <div className="text-xs tabular-nums text-muted-foreground">
                        {fmtMoeda(rma.valor_credito)}
                        {rma.ressarcimento_status !== 'NAO_APLICAVEL'
                          ? ` · fornecedor: ${rma.ressarcimento_label}`
                          : ''}
                      </div>
                    </td>
                    <td>
                      <StatusQualidadeBadge status={rma.status} label={rma.status_label} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </div>
        )}
      </section>
    </div>
  );
};

export default RncRmaPage;
