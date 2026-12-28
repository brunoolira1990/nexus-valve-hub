import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, PackageCheck, ShieldCheck } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import { estoqueAvancadoService } from '@/services/api/estoqueAvancado';
import { rncRmaService } from '@/services/api/rncRma';
import type { DepositoEstoque } from '@/types/estoqueAvancado';
import type { AutorizacaoDevolucao } from '@/types/rncRma';
import {
  fmtData,
  fmtMoeda,
  fmtQtd,
  inputClass,
  labelClass,
  mensagemErroApi,
} from '../estoque/shared';
import { StatusQualidadeBadge } from './RncRmaPage';

const RmaDetalhePage = () => {
  const { id } = useParams();
  const [rma, setRma] = useState<AutorizacaoDevolucao | null>(null);
  const [depositos, setDepositos] = useState<DepositoEstoque[]>([]);
  const [erro, setErro] = useState('');
  const [aviso, setAviso] = useState('');
  const [salvando, setSalvando] = useState(false);

  const [itemId, setItemId] = useState('');
  const [qtdReceber, setQtdReceber] = useState('');
  const [bom, setBom] = useState('');
  const [retrabalho, setRetrabalho] = useState('');
  const [descarte, setDescarte] = useState('');
  const [devFornecedor, setDevFornecedor] = useState('');
  const [depositoDestino, setDepositoDestino] = useState('');
  const [qtdRetrabalho, setQtdRetrabalho] = useState('');
  const [destinoRetrabalho, setDestinoRetrabalho] = useState('ESTOQUE_BOM');
  const [compensacaoTipo, setCompensacaoTipo] = useState('CREDITO_VALE');
  const [valorCredito, setValorCredito] = useState('');
  const [ressarcimentoStatus, setRessarcimentoStatus] = useState('ACORDADO');
  const [valorRessarcimento, setValorRessarcimento] = useState('');

  const carregar = useCallback(async () => {
    if (!id) return;
    try {
      const [dados, deps] = await Promise.all([
        rncRmaService.getRma(Number(id)),
        estoqueAvancadoService.listDepositos().catch(() => []),
      ]);
      setRma(dados);
      setDepositos(deps);
      if (!itemId && dados.itens.length > 0) setItemId(String(dados.itens[0].id));
      setErro('');
    } catch {
      setErro('Não foi possível carregar a devolução/troca.');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const executar = async (
    fn: () => Promise<AutorizacaoDevolucao>,
    mensagem: string,
  ) => {
    setSalvando(true);
    setAviso('');
    try {
      setRma(await fn());
      setAviso(mensagem);
      setErro('');
    } catch (e) {
      setErro(mensagemErroApi(e, 'Operação recusada. Confira os dados.'));
    } finally {
      setSalvando(false);
    }
  };

  if (!rma) {
    return (
      <div className="w-full">
        <Link to="/qualidade/rnc" className="inline-flex items-center gap-1 text-[13px] font-semibold text-nexus-petrol">
          <ArrowLeft className="h-4 w-4" /> Voltar para Problemas de qualidade e devoluções
        </Link>
        {erro ? (
          <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
            {erro}
          </p>
        ) : (
          <p className="mt-4 text-[14px] text-muted-foreground">Carregando devolução/troca…</p>
        )}
      </div>
    );
  }

  const encerrado = rma.status === 'CONCLUIDA' || rma.status === 'CANCELADA';

  return (
    <div className="w-full">
      <Link to="/qualidade/rnc" className="inline-flex items-center gap-1 text-[13px] font-semibold text-nexus-petrol">
        <ArrowLeft className="h-4 w-4" /> Voltar para Problemas de qualidade e devoluções
      </Link>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <h1 className="nexus-heading-xl">
          {rma.numero} — {rma.tipo_label}
        </h1>
        <StatusQualidadeBadge status={rma.status} label={rma.status_label} />
      </div>
      <p className="mt-1.5 max-w-[880px] text-[15px] text-muted-foreground">
        {rma.cliente_nome ? `Cliente: ${rma.cliente_nome}` : ''}
        {rma.fornecedor_nome ? ` · Fornecedor: ${rma.fornecedor_nome}` : ''}
        {rma.rnc_numero ? (
          <>
            {' · '}
            <Link
              to={`/qualidade/rnc/${rma.rnc}`}
              className="font-semibold text-nexus-petrol"
            >
              {rma.rnc_numero}
            </Link>
          </>
        ) : null}
        {rma.pedido_venda_numero ? ` · pedido ${rma.pedido_venda_numero}` : ''}
        {rma.nfe_saida_numero ? ` · NF-e ${rma.nfe_saida_numero}` : ''}
        {rma.validade_autorizacao
          ? ` · validade ${fmtData(rma.validade_autorizacao)}`
          : ''}
      </p>
      <p className="mt-1 text-[13.5px] text-muted-foreground">
        Quarentena: {rma.deposito_quarentena_nome || '—'}
        {rma.localizacao_quarentena_codigo
          ? ` / ${rma.localizacao_quarentena_codigo}`
          : ''}{' '}
        · {fmtQtd(rma.quantidade_em_quarentena_total)} aguardando destino (
        {fmtMoeda(rma.valor_em_quarentena_total)}) · compensação:{' '}
        {rma.compensacao_label} {fmtMoeda(rma.valor_credito)}
        {rma.ressarcimento_status !== 'NAO_APLICAVEL'
          ? ` · ressarcimento: ${rma.ressarcimento_label} ${fmtMoeda(rma.valor_ressarcimento)}`
          : ''}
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

      <section className="nexus-card mt-6 p-5" aria-label="Itens da devolução/troca">
        <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
          <PackageCheck className="h-4 w-4" /> Itens autorizados
        </h2>
        <div className="mt-3 overflow-x-auto">
          <DataTable className="min-w-[1040px]">
            <thead>
              <tr>
                <th>Produto</th>
                <th>Autorizado / recebido</th>
                <th>Quarentena</th>
                <th>Destinos da inspeção</th>
                <th>Valor</th>
              </tr>
            </thead>
            <tbody>
              {rma.itens.map((item) => (
                <tr
                  key={item.id}
                  className="cursor-pointer"
                  title="Selecionar item para operar"
                  onClick={() => setItemId(String(item.id))}
                >
                  <td>
                    <div className="font-semibold leading-snug">
                      {item.produto_descricao}
                    </div>
                    <div className="mt-0.5 font-mono text-xs text-muted-foreground">
                      {item.produto_codigo}
                      {item.corrida_origem_numero
                        ? ` · corrida origem ${item.corrida_origem_numero}`
                        : ''}
                      {item.corrida_quarentena_numero
                        ? ` · quarentena ${item.corrida_quarentena_numero}`
                        : ''}
                    </div>
                  </td>
                  <td className="tabular-nums">
                    <div className="font-bold">
                      {fmtQtd(item.quantidade_recebida)} /{' '}
                      {fmtQtd(item.quantidade_autorizada)}
                    </div>
                    <div className="text-xs text-muted-foreground">
                      faltam {fmtQtd(item.quantidade_pendente_recebimento)}
                    </div>
                  </td>
                  <td className="tabular-nums">
                    <div className="font-bold">
                      {fmtQtd(item.quantidade_em_quarentena)}
                    </div>
                    <div className="text-xs text-muted-foreground">
                      retrabalho {fmtQtd(item.quantidade_retrabalho)}
                    </div>
                  </td>
                  <td className="tabular-nums text-[13px]">
                    bom {fmtQtd(item.quantidade_estoque_bom)} · descarte{' '}
                    {fmtQtd(item.quantidade_descartada)} · fornecedor{' '}
                    {fmtQtd(item.quantidade_devolvida_fornecedor)}
                    {item.inspecionado_por_nome ? (
                      <div className="text-xs text-muted-foreground">
                        inspecionado por {item.inspecionado_por_nome}
                      </div>
                    ) : null}
                  </td>
                  <td className="tabular-nums">
                    <div className="font-bold">{fmtMoeda(item.valor_em_quarentena)}</div>
                    <div className="text-xs text-muted-foreground">
                      autorizado {fmtMoeda(item.valor_autorizado)}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </DataTable>
        </div>
        <p className="mt-2 text-[12.5px] text-muted-foreground">
          Clique num item para selecioná-lo nas operações abaixo. Material em
          quarentena não entra no disponível nem pode ser reservado.
        </p>
      </section>

      {!encerrado ? (
        <section className="nexus-card mt-6 p-5" aria-label="Operações da devolução/troca">
          <h2 className="font-display flex items-center gap-2 text-base font-semibold text-nexus-petrol">
            <ShieldCheck className="h-4 w-4" /> Receber, inspecionar e compensar
          </h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-4">
            <label className={labelClass}>
              Item
              <select
                aria-label="Item da devolução/troca"
                className={inputClass}
                value={itemId}
                onChange={(e) => setItemId(e.target.value)}
              >
                {rma.itens.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.produto_codigo || item.id} — {item.produto_descricao}
                  </option>
                ))}
              </select>
            </label>
            <label className={labelClass}>
              Quantidade recebida
              <input
                aria-label="Quantidade recebida na devolução/troca"
                className={inputClass}
                inputMode="decimal"
                value={qtdReceber}
                onChange={(e) => setQtdReceber(e.target.value)}
              />
            </label>
            <div className="flex items-end">
              <button
                type="button"
                disabled={salvando || !itemId || !qtdReceber}
                className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
                onClick={() =>
                  void executar(
                    () => rncRmaService.receberRma(rma.id, Number(itemId), qtdReceber),
                    'Material recebido em quarentena.',
                  ).then(() => setQtdReceber(''))
                }
              >
                Receber em quarentena
              </button>
            </div>
          </div>

          <div className="mt-6 grid gap-4 sm:grid-cols-5">
            <label className={labelClass}>
              Aprovado (estoque bom)
              <input
                aria-label="Quantidade aprovada na inspeção"
                className={inputClass}
                inputMode="decimal"
                value={bom}
                onChange={(e) => setBom(e.target.value)}
              />
            </label>
            <label className={labelClass}>
              Retrabalho
              <input
                aria-label="Quantidade para retrabalho"
                className={inputClass}
                inputMode="decimal"
                value={retrabalho}
                onChange={(e) => setRetrabalho(e.target.value)}
              />
            </label>
            <label className={labelClass}>
              Descarte
              <input
                aria-label="Quantidade para descarte"
                className={inputClass}
                inputMode="decimal"
                value={descarte}
                onChange={(e) => setDescarte(e.target.value)}
              />
            </label>
            <label className={labelClass}>
              Devolver ao fornecedor
              <input
                aria-label="Quantidade para devolver ao fornecedor"
                className={inputClass}
                inputMode="decimal"
                value={devFornecedor}
                onChange={(e) => setDevFornecedor(e.target.value)}
              />
            </label>
            <label className={labelClass}>
              Depósito do estoque bom
              <select
                aria-label="Depósito destino do estoque bom"
                className={inputClass}
                value={depositoDestino}
                onChange={(e) => setDepositoDestino(e.target.value)}
              >
                <option value="">Sem depósito</option>
                {depositos.map((deposito) => (
                  <option key={deposito.id} value={deposito.id}>
                    {deposito.codigo} — {deposito.nome}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            <button
              type="button"
              disabled={salvando || !itemId}
              className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
              onClick={() =>
                void executar(
                  () =>
                    rncRmaService.inspecionarRma(rma.id, {
                      item: Number(itemId),
                      estoque_bom: bom || undefined,
                      retrabalho: retrabalho || undefined,
                      descarte: descarte || undefined,
                      devolucao_fornecedor: devFornecedor || undefined,
                      deposito_destino: depositoDestino
                        ? Number(depositoDestino)
                        : null,
                    }),
                  'Inspeção registrada.',
                )
              }
            >
              Registrar inspeção
            </button>
          </div>

          <div className="mt-6 grid gap-4 sm:grid-cols-4">
            <label className={labelClass}>
              Retrabalho concluído (qtd)
              <input
                aria-label="Quantidade de retrabalho concluído"
                className={inputClass}
                inputMode="decimal"
                value={qtdRetrabalho}
                onChange={(e) => setQtdRetrabalho(e.target.value)}
              />
            </label>
            <label className={labelClass}>
              Destino do retrabalho
              <select
                aria-label="Destino do retrabalho"
                className={inputClass}
                value={destinoRetrabalho}
                onChange={(e) => setDestinoRetrabalho(e.target.value)}
              >
                <option value="ESTOQUE_BOM">Estoque bom</option>
                <option value="DESCARTE">Descarte</option>
              </select>
            </label>
            <div className="flex items-end">
              <button
                type="button"
                disabled={salvando || !itemId || !qtdRetrabalho}
                className="rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold disabled:opacity-60"
                onClick={() =>
                  void executar(
                    () =>
                      rncRmaService.concluirRetrabalhoRma(rma.id, {
                        item: Number(itemId),
                        quantidade: qtdRetrabalho,
                        destino: destinoRetrabalho,
                        deposito_destino: depositoDestino
                          ? Number(depositoDestino)
                          : null,
                      }),
                    'Retrabalho concluído.',
                  ).then(() => setQtdRetrabalho(''))
                }
              >
                Concluir retrabalho
              </button>
            </div>
          </div>

          <div className="mt-6 grid gap-4 sm:grid-cols-4">
            <label className={labelClass}>
              Compensação ao cliente
              <select
                aria-label="Tipo de compensação da devolução/troca"
                className={inputClass}
                value={compensacaoTipo}
                onChange={(e) => setCompensacaoTipo(e.target.value)}
              >
                <option value="CREDITO_VALE">Crédito/vale</option>
                <option value="REENVIO">Reenvio de material</option>
                <option value="REEMBOLSO">Reembolso</option>
                <option value="SEM_COMPENSACAO">Sem compensação</option>
              </select>
            </label>
            <label className={labelClass}>
              Valor do crédito (opcional)
              <input
                aria-label="Valor do crédito da devolução/troca"
                className={inputClass}
                inputMode="decimal"
                placeholder="Vazio = sugerido pelo recebido"
                value={valorCredito}
                onChange={(e) => setValorCredito(e.target.value)}
              />
            </label>
            <div className="flex items-end">
              <button
                type="button"
                disabled={salvando}
                className="rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold disabled:opacity-60"
                onClick={() =>
                  void executar(
                    () =>
                      rncRmaService.compensacaoRma(rma.id, {
                        compensacao_tipo: compensacaoTipo,
                        valor_credito: valorCredito || undefined,
                      }),
                    'Compensação registrada (sem emissão de NF-e).',
                  )
                }
              >
                Registrar compensação
              </button>
            </div>
          </div>

          <div className="mt-6 grid gap-4 sm:grid-cols-4">
            <label className={labelClass}>
              Ressarcimento do fornecedor
              <select
                aria-label="Status do ressarcimento do fornecedor"
                className={inputClass}
                value={ressarcimentoStatus}
                onChange={(e) => setRessarcimentoStatus(e.target.value)}
              >
                <option value="PENDENTE">Pendente</option>
                <option value="ACORDADO">Acordado</option>
                <option value="RECEBIDO">Recebido</option>
                <option value="RECUSADO">Recusado</option>
                <option value="NAO_APLICAVEL">Não aplicável</option>
              </select>
            </label>
            <label className={labelClass}>
              Valor do ressarcimento
              <input
                aria-label="Valor do ressarcimento"
                className={inputClass}
                inputMode="decimal"
                value={valorRessarcimento}
                onChange={(e) => setValorRessarcimento(e.target.value)}
              />
            </label>
            <div className="flex items-end">
              <button
                type="button"
                disabled={salvando}
                className="rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold disabled:opacity-60"
                onClick={() =>
                  void executar(
                    () =>
                      rncRmaService.ressarcimentoRma(rma.id, {
                        ressarcimento_status: ressarcimentoStatus,
                        valor_ressarcimento: valorRessarcimento || undefined,
                      }),
                    'Ressarcimento registrado.',
                  )
                }
              >
                Registrar ressarcimento
              </button>
            </div>
          </div>

          <div className="mt-6 flex flex-wrap gap-2">
            <button
              type="button"
              disabled={salvando}
              className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
              onClick={() =>
                void executar(
                  () => rncRmaService.concluirRma(rma.id),
                  'Devolução/troca concluída.',
                )
              }
            >
              Concluir devolução/troca
            </button>
            <button
              type="button"
              disabled={salvando}
              className="rounded-[10px] border border-border px-4 py-2 text-[14px] font-semibold text-destructive disabled:opacity-60"
              onClick={() =>
                void executar(
                  () => rncRmaService.cancelarRma(rma.id, 'Cancelado na tela da devolução/troca'),
                  'Devolução/troca cancelada.',
                )
              }
            >
              Cancelar devolução/troca
            </button>
          </div>
          <p className="mt-3 text-[13px] text-muted-foreground">
            Concluir exige tudo recebido, nada em quarentena/retrabalho e a
            compensação ao cliente registrada. Nenhuma NF-e é emitida aqui.
          </p>
        </section>
      ) : null}

      <section className="nexus-card mt-6 p-5" aria-label="Histórico da devolução/troca">
        <h2 className="font-display text-base font-semibold text-nexus-petrol">
          Histórico (auditoria)
        </h2>
        {rma.eventos.length === 0 ? (
          <p className="mt-3 text-[14px] text-muted-foreground">Sem eventos.</p>
        ) : (
          <ul className="mt-3 divide-y divide-border">
            {rma.eventos.map((evento) => (
              <li key={evento.id} className="py-2.5 text-[13.5px]">
                <span className="font-mono font-semibold">{evento.tipo}</span>{' '}
                <span>{evento.descricao}</span>
                <span className="text-muted-foreground">
                  {' '}
                  · {evento.registrado_por_nome || 'sistema'} ·{' '}
                  {fmtData(evento.registrado_em)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
};

export default RmaDetalhePage;
