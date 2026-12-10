"""Análise de Margem Realizada × Prevista — Etapa 4 (somente leitura, sem N+1).

Cruza a cadeia comercial/fiscal completa:
  Proposta / ItemProposta -> PedidoVenda / ItemPedidoVenda -> NFeSaida / ItemNFeSaida
confrontando margem/custo previsto com faturamento líquido e custo rastreável
(entrada conferida da corrida + frete rateado do CT-e quando aplicável), declarando
explicitamente a fonte do custo e sinalizando `disponivel: false` quando indisponível
(sem jamais inventar custo zero ou fixar alíquotas/percentuais no código).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from django.db.models import Prefetch, Q
from django.utils import timezone

from apps.financeiro.dre import _extrair_tributos_item_nfe, _ultimo_dia_mes
from apps.financeiro.filtragem import _parse_date, param_flag, resolver_periodo
from apps.financeiro.gestao_resultado import (
    _dec,
    _dec_str,
    _parse_int,
    _parse_limite,
    _pct_str,
)
from apps.fiscal.models import (
    CTeHistoricoImportado,
    ItemNFeEntradaConferencia,
    ItemNFeEntradaConferenciaCorridaSplit,
    ItemNFeSaida,
    NFeEntradaConferencia,
    NFeSaida,
)
from apps.fiscal.nfe_saida_bloqueio import nf_autorizada_producao, nf_cancelada_operacional
from apps.fiscal.snapshot_fiscal_helpers import _dec as _snap_dec

ZERO = Decimal('0.00')
Q4 = Decimal('0.0001')

FONTE_CUSTO_LABELS: dict[str, str] = {
    'ENTRADA_CONFERIDA_COM_CTE': 'Entrada conferida (corrida) + frete CT-e rateado',
    'ENTRADA_CONFERIDA_CORRIDA': 'Entrada conferida (corrida)',
    'ULTIMA_ENTRADA_PRODUTO_COM_CTE': 'Última entrada conferida do produto + frete CT-e rateado',
    'ULTIMA_ENTRADA_PRODUTO': 'Última entrada conferida do produto',
    'SNAPSHOT_COMERCIAL': 'Snapshot comercial da NF-e',
    'CUSTO_CADASTRO_PRODUTO': 'Preço de custo cadastrado no produto',
    'INDISPONIVEL': 'Custo indisponível (sem rastreio ou cadastro)',
}


def _hoje() -> date:
    return timezone.localdate()


def _dec4(v: Decimal | None) -> Decimal:
    return (v or ZERO).quantize(Q4, rounding=ROUND_HALF_UP)


def _dec4_str(v: Decimal | None) -> str:
    return str(_dec4(v))


def _resolver_janela_margem(params) -> tuple[str, date | None, date | None]:
    periodo = (params.get('periodo') or '').strip().lower()
    di = _parse_date(params.get('data_inicio'))
    df = _parse_date(params.get('data_fim'))
    if periodo == 'todos':
        return 'todos', None, None
    if di or df:
        hoje = _hoje()
        ini = di or hoje.replace(day=1)
        fim = df or hoje
        if fim < ini:
            fim = ini
        return 'personalizado', ini, fim
    if periodo == 'anual':
        ano = _parse_int(params.get('ano')) or _hoje().year
        return 'anual', date(ano, 1, 1), date(ano, 12, 31)
    mes_raw = (params.get('mes') or '').strip()
    if len(mes_raw) >= 7 and '-' in mes_raw:
        partes = mes_raw.split('-')
        ano = _parse_int(partes[0])
        mes = _parse_int(partes[1])
        if ano and mes and 1 <= mes <= 12:
            return 'mensal', date(ano, mes, 1), _ultimo_dia_mes(ano, mes)
    if not periodo:
        periodo = 'mes'
    ini, fim = resolver_periodo(periodo)
    return periodo, ini, fim


def _valor_bruto_item_nfe(item: ItemNFeSaida) -> Decimal:
    snap_c = item.snapshot_comercial if isinstance(item.snapshot_comercial, dict) else {}
    if snap_c.get('valor_total') not in (None, ''):
        return _dec(_snap_dec(snap_c.get('valor_total')))
    bruto = _snap_dec(item.quantidade) * _snap_dec(item.valor)
    desconto = _snap_dec(snap_c.get('desconto', 0))
    return _dec(max(bruto - desconto, ZERO))


def _custo_unitario_entrada_conferencia(
    item_conf: ItemNFeEntradaConferencia,
    frete_cte_por_chave: dict[str, Decimal],
    frete_cte_por_doc_id: dict[int, Decimal],
) -> tuple[Decimal | None, Decimal]:
    """Retorna `(custo_unit_mercadoria, frete_cte_unitario)` a partir de `ItemNFeEntradaConferencia`."""
    qtd_base = (
        _snap_dec(item_conf.quantidade_estoque_aplicada)
        or _snap_dec(item_conf.quantidade_estoque_calculada)
        or _snap_dec(item_conf.quantidade_nf)
    )
    custo_merc_unit: Decimal | None = None
    valor_item_nf = _snap_dec(item_conf.valor_total_nf)
    if valor_item_nf > ZERO and qtd_base > ZERO:
        custo_merc_unit = _dec4(valor_item_nf / qtd_base)
    elif _snap_dec(item_conf.valor_unitario_nf) > ZERO:
        custo_merc_unit = _dec4(_snap_dec(item_conf.valor_unitario_nf))

    if custo_merc_unit is None:
        return None, ZERO

    frete_cte_unit = ZERO
    conf = item_conf.conferencia
    nfe_hist = conf.nf_entrada_historica if conf else None
    if nfe_hist is not None and qtd_base > ZERO:
        frete_nf_total = ZERO
        chave = (nfe_hist.chave_acesso or '').strip()
        if chave and chave in frete_cte_por_chave:
            frete_nf_total = frete_cte_por_chave[chave]
        elif nfe_hist.id in frete_cte_por_doc_id:
            frete_nf_total = frete_cte_por_doc_id[nfe_hist.id]

        if frete_nf_total > ZERO:
            base_nf = _snap_dec(nfe_hist.valor_produtos) or _snap_dec(nfe_hist.valor_total_nf)
            if base_nf > ZERO and valor_item_nf > ZERO:
                proporcao = min(valor_item_nf / base_nf, Decimal('1'))
                frete_item = frete_nf_total * proporcao
            else:
                frete_item = frete_nf_total
            frete_cte_unit = _dec4(frete_item / qtd_base)

    return custo_merc_unit, frete_cte_unit


def _resolver_vendedor(nf: NFeSaida, item_proposta) -> tuple[int | None, str]:
    pv = nf.pedido_venda
    if pv is not None:
        if pv.vendedor_ref_id and pv.vendedor_ref:
            return pv.vendedor_ref_id, pv.vendedor_ref.nome
        if (pv.vendedor or '').strip():
            return None, pv.vendedor.strip()
        if pv.proposta_id and pv.proposta:
            if pv.proposta.vendedor_ref_id and pv.proposta.vendedor_ref:
                return pv.proposta.vendedor_ref_id, pv.proposta.vendedor_ref.nome
            if (pv.proposta.vendedor or '').strip():
                return None, pv.proposta.vendedor.strip()
    if item_proposta is not None and item_proposta.proposta_id and item_proposta.proposta:
        prop = item_proposta.proposta
        if prop.vendedor_ref_id and prop.vendedor_ref:
            return prop.vendedor_ref_id, prop.vendedor_ref.nome
        if (prop.vendedor or '').strip():
            return None, prop.vendedor.strip()
    return None, 'Sem vendedor'


def _inicializar_grupo_agregacao(chave: Any, nome: str) -> dict[str, Any]:
    return {
        'id': chave,
        'nome': nome,
        'quantidade_itens': 0,
        'itens_com_custo': 0,
        'itens_sem_custo': 0,
        'receita_bruta': ZERO,
        'tributos': ZERO,
        'receita_liquida': ZERO,
        'receita_liquida_com_custo': ZERO,
        'custo_realizado': ZERO,
        'frete_cte_rateado': ZERO,
        'receita_prevista_comparavel': ZERO,
        'custo_previsto_comparavel': ZERO,
        'lucro_previsto_comparavel': ZERO,
        'itens_com_previsto': 0,
    }


def _finalizar_grupo_agregacao(row: dict[str, Any]) -> dict[str, Any]:
    rl_com_custo = _dec(row['receita_liquida_com_custo'])
    custo_real = _dec(row['custo_realizado'])
    lucro_real = _dec(rl_com_custo - custo_real) if row['itens_com_custo'] > 0 else None
    margem_real_pct = (
        _pct_str(lucro_real, rl_com_custo)
        if lucro_real is not None and rl_com_custo > ZERO
        else None
    )

    rec_prev = _dec(row['receita_prevista_comparavel'])
    lucro_prev = _dec(row['lucro_previsto_comparavel']) if row['itens_com_previsto'] > 0 else None
    margem_prev_pct = (
        _pct_str(lucro_prev, rec_prev)
        if lucro_prev is not None and rec_prev > ZERO
        else None
    )
    desvio_pp = (
        str((Decimal(margem_real_pct) - Decimal(margem_prev_pct)).quantize(Decimal('0.01')))
        if margem_real_pct is not None and margem_prev_pct is not None
        else None
    )
    return {
        'id': row['id'],
        'nome': row['nome'],
        'quantidade_itens': row['quantidade_itens'],
        'itens_com_custo': row['itens_com_custo'],
        'itens_sem_custo': row['itens_sem_custo'],
        'receita_bruta': _dec_str(row['receita_bruta']),
        'tributos': _dec_str(row['tributos']),
        'receita_liquida': _dec_str(row['receita_liquida']),
        'custo_realizado': _dec_str(custo_real) if row['itens_com_custo'] > 0 else None,
        'frete_cte_rateado': _dec_str(row['frete_cte_rateado']),
        'lucro_realizado': _dec_str(lucro_real) if lucro_real is not None else None,
        'margem_realizada_pct': margem_real_pct,
        'margem_prevista_pct': margem_prev_pct,
        'desvio_margem_pp': desvio_pp,
    }


def relatorio_margem_realizada_prevista(params) -> dict[str, Any]:
    """Margem Realizada × Prevista (Proposta → Pedido → NF-e Saída) sem N+1."""
    periodo_codigo, ini, fim = _resolver_janela_margem(params)
    cliente_id = _parse_int(params.get('cliente') or params.get('cliente_id'))
    produto_id = _parse_int(params.get('produto') or params.get('produto_id'))
    vendedor_id = _parse_int(params.get('vendedor') or params.get('vendedor_id'))
    proposta_id = _parse_int(params.get('proposta') or params.get('proposta_id'))
    pedido_venda_id = _parse_int(params.get('pedido_venda') or params.get('pedido_venda_id'))
    nfe_id = _parse_int(params.get('nfe') or params.get('nfe_id'))
    apenas_indisponivel = param_flag(params, 'apenas_com_custo_indisponivel')
    limite_itens = _parse_limite(params.get('limite_itens'), padrao=100, maximo=500)

    # Queries 1 e 2: NF-e Saída autorizadas em produção + prefetch de itens/cadeia comercial (2 queries fixas)
    qs_nfes = (
        NFeSaida.objects.filter(fin_nfe='1')
        .filter(
            Q(status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO)
            | Q(status__iexact='AUTORIZADA_PRODUCAO'),
        )
        .select_related(
            'cliente',
            'pedido_venda',
            'pedido_venda__proposta',
            'pedido_venda__vendedor_ref',
            'pedido_venda__proposta__vendedor_ref',
        )
        .prefetch_related(
            Prefetch(
                'itens',
                queryset=ItemNFeSaida.objects.select_related(
                    'produto',
                    'corrida',
                    'item_faturamento_pedido__item_pedido__pedido',
                    'item_faturamento_pedido__item_pedido__item_proposta__proposta__vendedor_ref',
                ).order_by('id'),
            ),
        )
        .order_by('-data', '-id')
    )
    if ini:
        qs_nfes = qs_nfes.filter(data__gte=ini)
    if fim:
        qs_nfes = qs_nfes.filter(data__lte=fim)
    if cliente_id is not None:
        qs_nfes = qs_nfes.filter(cliente_id=cliente_id)
    if pedido_venda_id is not None:
        qs_nfes = qs_nfes.filter(pedido_venda_id=pedido_venda_id)
    if proposta_id is not None:
        qs_nfes = qs_nfes.filter(pedido_venda__proposta_id=proposta_id)
    if nfe_id is not None:
        qs_nfes = qs_nfes.filter(pk=nfe_id)
    if vendedor_id is not None:
        qs_nfes = qs_nfes.filter(
            Q(pedido_venda__vendedor_ref_id=vendedor_id)
            | Q(pedido_venda__proposta__vendedor_ref_id=vendedor_id),
        )

    nfes_validas: list[NFeSaida] = []
    corrida_ids: set[int] = set()
    produto_ids: set[int] = set()

    for nf in qs_nfes:
        if nf_cancelada_operacional(nf) or not nf_autorizada_producao(nf):
            continue
        nfes_validas.append(nf)
        for item in nf.itens.all():
            if produto_id is not None and item.produto_id != produto_id:
                continue
            if item.corrida_id:
                corrida_ids.add(item.corrida_id)
            if item.produto_id:
                produto_ids.add(item.produto_id)

    # Queries 3 e 4: Entradas conferidas por corrida / produto (em lote, sem N+1)
    entrada_por_corrida: dict[int, ItemNFeEntradaConferencia] = {}
    entrada_por_produto: dict[int, ItemNFeEntradaConferencia] = {}
    chaves_entrada: set[str] = set()
    doc_ids_entrada: set[int] = set()

    if corrida_ids or produto_ids:
        q_ent = Q()
        if corrida_ids:
            q_ent |= Q(corrida_estoque_id__in=corrida_ids)
        if produto_ids:
            q_ent |= Q(produto_id__in=produto_ids)

        qs_entradas = (
            ItemNFeEntradaConferencia.objects.filter(q_ent)
            .exclude(status=ItemNFeEntradaConferencia.Status.IGNORADO)
            .exclude(conferencia__status=NFeEntradaConferencia.Status.CANCELADA)
            .exclude(conferencia__finalidade_entrada=NFeEntradaConferencia.FinalidadeEntrada.DEVOLUCAO_VENDA)
            .select_related('conferencia__nf_entrada_historica')
            .order_by('-conferencia__nf_entrada_historica__dh_emissao', '-id')
        )
        for ic in qs_entradas:
            has_cost = _snap_dec(ic.valor_total_nf) > ZERO or _snap_dec(ic.valor_unitario_nf) > ZERO
            if not has_cost:
                continue
            if ic.corrida_estoque_id and ic.corrida_estoque_id not in entrada_por_corrida:
                entrada_por_corrida[ic.corrida_estoque_id] = ic
            if ic.produto_id and ic.produto_id not in entrada_por_produto:
                entrada_por_produto[ic.produto_id] = ic
            nfe_h = ic.conferencia.nf_entrada_historica if ic.conferencia else None
            if nfe_h is not None:
                if (nfe_h.chave_acesso or '').strip():
                    chaves_entrada.add(nfe_h.chave_acesso.strip())
                doc_ids_entrada.add(nfe_h.id)

        corridas_faltantes = corrida_ids - set(entrada_por_corrida.keys())
        if corridas_faltantes:
            qs_splits = (
                ItemNFeEntradaConferenciaCorridaSplit.objects.filter(
                    corrida_estoque_id__in=corridas_faltantes,
                )
                .exclude(item_conferencia__status=ItemNFeEntradaConferencia.Status.IGNORADO)
                .exclude(item_conferencia__conferencia__status=NFeEntradaConferencia.Status.CANCELADA)
                .select_related('item_conferencia__conferencia__nf_entrada_historica')
                .order_by('-item_conferencia__conferencia__nf_entrada_historica__dh_emissao', '-id')
            )
            for sp in qs_splits:
                ic = sp.item_conferencia
                has_cost = _snap_dec(ic.valor_total_nf) > ZERO or _snap_dec(ic.valor_unitario_nf) > ZERO
                if not has_cost:
                    continue
                if sp.corrida_estoque_id and sp.corrida_estoque_id not in entrada_por_corrida:
                    entrada_por_corrida[sp.corrida_estoque_id] = ic
                    nfe_h = ic.conferencia.nf_entrada_historica if ic.conferencia else None
                    if nfe_h is not None:
                        if (nfe_h.chave_acesso or '').strip():
                            chaves_entrada.add(nfe_h.chave_acesso.strip())
                        doc_ids_entrada.add(nfe_h.id)

    # Query 5: CT-es com rateio de frete salvo (em lote, sem N+1)
    frete_cte_por_chave: dict[str, Decimal] = defaultdict(lambda: ZERO)
    frete_cte_por_doc_id: dict[int, Decimal] = defaultdict(lambda: ZERO)

    if chaves_entrada or doc_ids_entrada:
        qs_ctes = (
            CTeHistoricoImportado.objects.filter(
                ignorado_operacionalmente=False,
                rateado_em__isnull=False,
            )
            .only('id', 'numero', 'rateio_frete_json')
        )
        for cte in qs_ctes:
            rateio = cte.rateio_frete_json if isinstance(cte.rateio_frete_json, dict) else {}
            for ln in rateio.get('linhas') or []:
                if not isinstance(ln, dict):
                    continue
                val_frete = _dec(_snap_dec(ln.get('valor_frete')))
                if val_frete <= ZERO:
                    continue
                ch = str(ln.get('chave_acesso') or '').strip()
                doc_id = _parse_int(ln.get('documento_id'))
                if ch and ch in chaves_entrada:
                    frete_cte_por_chave[ch] += val_frete
                elif doc_id is not None and doc_id in doc_ids_entrada:
                    frete_cte_por_doc_id[doc_id] += val_frete

    # Consolidação item a item em memória (zero queries adicionais)
    total_receita_bruta = ZERO
    total_tributos = ZERO
    total_receita_liquida = ZERO
    total_rl_com_custo = ZERO
    total_custo_realizado = ZERO
    total_frete_cte = ZERO
    total_rec_prev_comp = ZERO
    total_custo_prev_comp = ZERO
    total_lucro_prev_comp = ZERO

    total_itens = 0
    itens_com_custo = 0
    itens_sem_custo = 0
    itens_com_previsto = 0
    itens_com_frete_cte = 0

    por_fonte: dict[str, dict[str, Any]] = defaultdict(
        lambda: {'quantidade': 0, 'custo_total': ZERO, 'frete_cte_total': ZERO},
    )
    por_cliente_map: dict[tuple[int | None, str], dict[str, Any]] = {}
    por_produto_map: dict[tuple[int | None, str], dict[str, Any]] = {}
    por_vendedor_map: dict[tuple[int | None, str], dict[str, Any]] = {}
    itens_saida: list[dict[str, Any]] = []
    total_itens_filtrados = 0

    for nf in nfes_validas:
        cli_nome = nf.cliente.razao_social if (nf.cliente_id and nf.cliente) else 'Sem cliente'
        num_nfe = (nf.numero_nfe or nf.numero or '').strip() or f'NF-{nf.id}'
        pv_num = nf.pedido_venda.numero if (nf.pedido_venda_id and nf.pedido_venda) else None
        prop_num_nf = (
            nf.pedido_venda.proposta.numero
            if (nf.pedido_venda_id and nf.pedido_venda and nf.pedido_venda.proposta_id)
            else None
        )

        for item in nf.itens.all():
            if produto_id is not None and item.produto_id != produto_id:
                continue

            qtd = _snap_dec(item.quantidade)
            rec_bruta = _valor_bruto_item_nfe(item)
            trib = _extrair_tributos_item_nfe(item)['total']
            rec_liq = _dec(rec_bruta - trib)

            item_fat = item.item_faturamento_pedido
            item_ped = item_fat.item_pedido if item_fat else None
            item_prop = item_ped.item_proposta if item_ped else None
            prop_num = (
                item_prop.proposta.numero
                if (item_prop and item_prop.proposta_id and item_prop.proposta)
                else prop_num_nf
            )
            prop_id_item = item_prop.proposta_id if item_prop else (
                nf.pedido_venda.proposta_id if nf.pedido_venda_id else None
            )

            # 1) Margem / Custo Previsto (Proposta -> Pedido)
            prev_disp = False
            fonte_prev = 'SEM_VINCULO_COMERCIAL'
            rec_prev: Decimal | None = None
            custo_prev: Decimal | None = None
            lucro_prev: Decimal | None = None
            margem_prev_pct: str | None = None
            margem_prop_cadastrada_pct: str | None = None

            if item_prop is not None:
                fonte_prev = 'ITEM_PROPOSTA'
                preco_u_prev = (
                    _snap_dec(item_prop.preco_final)
                    if _snap_dec(item_prop.preco_final) > ZERO
                    else _snap_dec(item_prop.valor_unitario)
                )
                rec_prev = _dec(qtd * preco_u_prev)
                custo_u_prev = (
                    _snap_dec(item_prop.custo_final)
                    if _snap_dec(item_prop.custo_final) > ZERO
                    else (
                        _snap_dec(item_prop.custo_utilizado)
                        if _snap_dec(item_prop.custo_utilizado) > ZERO
                        else None
                    )
                )
                if _snap_dec(item_prop.margem_resultante) != ZERO:
                    margem_prop_cadastrada_pct = _dec_str(_snap_dec(item_prop.margem_resultante))
                if custo_u_prev is not None and rec_prev > ZERO:
                    prev_disp = True
                    custo_prev = _dec(qtd * custo_u_prev)
                    lucro_prev = _dec(rec_prev - custo_prev)
                    margem_prev_pct = _pct_str(lucro_prev, rec_prev)
            elif item_ped is not None:
                fonte_prev = 'PEDIDO_SEM_PROPOSTA'
                rec_prev = _dec(qtd * _snap_dec(item_ped.valor_unitario))

            # 2) Custo Realizado Rastreável (Entrada conferida + Frete CT-e -> Produto -> Indisponível)
            custo_disp = False
            fonte_custo = 'INDISPONIVEL'
            custo_merc_unit: Decimal | None = None
            frete_cte_unit = ZERO
            nfe_entrada_ref: str | None = None

            if item.corrida_id and item.corrida_id in entrada_por_corrida:
                ic = entrada_por_corrida[item.corrida_id]
                cm_u, fr_u = _custo_unitario_entrada_conferencia(
                    ic, frete_cte_por_chave, frete_cte_por_doc_id,
                )
                if cm_u is not None:
                    custo_disp = True
                    custo_merc_unit = cm_u
                    frete_cte_unit = fr_u
                    fonte_custo = (
                        'ENTRADA_CONFERIDA_COM_CTE' if fr_u > ZERO else 'ENTRADA_CONFERIDA_CORRIDA'
                    )
                    nfe_h = ic.conferencia.nf_entrada_historica if ic.conferencia else None
                    nfe_entrada_ref = f'NF-e Ent. {nfe_h.numero}' if nfe_h else None

            if not custo_disp and item.produto_id and item.produto_id in entrada_por_produto:
                ic = entrada_por_produto[item.produto_id]
                cm_u, fr_u = _custo_unitario_entrada_conferencia(
                    ic, frete_cte_por_chave, frete_cte_por_doc_id,
                )
                if cm_u is not None:
                    custo_disp = True
                    custo_merc_unit = cm_u
                    frete_cte_unit = fr_u
                    fonte_custo = (
                        'ULTIMA_ENTRADA_PRODUTO_COM_CTE' if fr_u > ZERO else 'ULTIMA_ENTRADA_PRODUTO'
                    )
                    nfe_h = ic.conferencia.nf_entrada_historica if ic.conferencia else None
                    nfe_entrada_ref = f'NF-e Ent. {nfe_h.numero}' if nfe_h else None

            if not custo_disp:
                snap_c = item.snapshot_comercial if isinstance(item.snapshot_comercial, dict) else {}
                custo_snap = _snap_dec(snap_c.get('custo_unitario') or snap_c.get('preco_custo'))
                if custo_snap > ZERO:
                    custo_disp = True
                    custo_merc_unit = _dec4(custo_snap)
                    fonte_custo = 'SNAPSHOT_COMERCIAL'
                elif item.produto_id and item.produto and _snap_dec(item.produto.preco_custo) > ZERO:
                    custo_disp = True
                    custo_merc_unit = _dec4(_snap_dec(item.produto.preco_custo))
                    fonte_custo = 'CUSTO_CADASTRO_PRODUTO'

            if custo_disp and custo_merc_unit is not None:
                custo_unit_total = _dec4(custo_merc_unit + frete_cte_unit)
                custo_merc_total = _dec(qtd * custo_merc_unit)
                frete_cte_total = _dec(qtd * frete_cte_unit)
                custo_real_total = _dec(custo_merc_total + frete_cte_total)
                lucro_real: Decimal | None = _dec(rec_liq - custo_real_total)
                margem_real_pct: str | None = (
                    _pct_str(lucro_real, rec_liq) if rec_liq > ZERO else None
                )
            else:
                custo_unit_total = None
                custo_merc_total = None
                frete_cte_total = ZERO
                custo_real_total = None
                lucro_real = None
                margem_real_pct = None

            desvio_pp: str | None = None
            if margem_real_pct is not None and margem_prev_pct is not None:
                desvio_pp = str(
                    (Decimal(margem_real_pct) - Decimal(margem_prev_pct)).quantize(Decimal('0.01')),
                )

            if apenas_indisponivel and custo_disp:
                continue

            total_itens += 1
            total_receita_bruta += rec_bruta
            total_tributos += trib
            total_receita_liquida += rec_liq

            por_fonte[fonte_custo]['quantidade'] += 1
            if custo_disp and custo_real_total is not None:
                itens_com_custo += 1
                total_rl_com_custo += rec_liq
                total_custo_realizado += custo_real_total
                total_frete_cte += frete_cte_total
                por_fonte[fonte_custo]['custo_total'] += custo_real_total
                por_fonte[fonte_custo]['frete_cte_total'] += frete_cte_total
                if frete_cte_total > ZERO:
                    itens_com_frete_cte += 1
            else:
                itens_sem_custo += 1

            if prev_disp and rec_prev is not None and custo_prev is not None and lucro_prev is not None:
                itens_com_previsto += 1
                total_rec_prev_comp += rec_prev
                total_custo_prev_comp += custo_prev
                total_lucro_prev_comp += lucro_prev

            # Agregações por cliente, produto e vendedor
            vend_id, vend_nome = _resolver_vendedor(nf, item_prop)
            prod_nome = (
                f'{item.produto.codigo_completo} — {item.produto.descricao}'
                if (item.produto_id and item.produto)
                else 'Produto não identificado'
            )

            for mapa, chave_g, nome_g in (
                (por_cliente_map, nf.cliente_id, cli_nome),
                (por_produto_map, item.produto_id, prod_nome),
                (por_vendedor_map, vend_id, vend_nome),
            ):
                k = (chave_g, nome_g)
                grp = mapa.get(k)
                if grp is None:
                    grp = _inicializar_grupo_agregacao(chave_g, nome_g)
                    mapa[k] = grp
                grp['quantidade_itens'] += 1
                grp['receita_bruta'] += rec_bruta
                grp['tributos'] += trib
                grp['receita_liquida'] += rec_liq
                if custo_disp and custo_real_total is not None:
                    grp['itens_com_custo'] += 1
                    grp['receita_liquida_com_custo'] += rec_liq
                    grp['custo_realizado'] += custo_real_total
                    grp['frete_cte_rateado'] += frete_cte_total
                else:
                    grp['itens_sem_custo'] += 1
                if prev_disp and rec_prev is not None and custo_prev is not None and lucro_prev is not None:
                    grp['itens_com_previsto'] += 1
                    grp['receita_prevista_comparavel'] += rec_prev
                    grp['custo_previsto_comparavel'] += custo_prev
                    grp['lucro_previsto_comparavel'] += lucro_prev

            total_itens_filtrados += 1
            if len(itens_saida) < limite_itens:
                itens_saida.append({
                    'item_nfe_id': item.id,
                    'nfe_id': nf.id,
                    'nfe_numero': num_nfe,
                    'data_emissao': nf.data.isoformat(),
                    'proposta_id': prop_id_item,
                    'proposta_numero': prop_num,
                    'pedido_venda_id': nf.pedido_venda_id,
                    'pedido_venda_numero': pv_num,
                    'cliente_id': nf.cliente_id,
                    'cliente_nome': cli_nome,
                    'vendedor_nome': vend_nome,
                    'produto_id': item.produto_id,
                    'produto_codigo': item.produto.codigo_completo if (item.produto_id and item.produto) else None,
                    'produto_descricao': item.produto.descricao if (item.produto_id and item.produto) else '—',
                    'corrida_id': item.corrida_id,
                    'corrida_numero': item.corrida.numero if (item.corrida_id and item.corrida) else None,
                    'quantidade': str(qtd.quantize(Decimal('0.001'))),
                    'receita_bruta': _dec_str(rec_bruta),
                    'tributos_vendas': _dec_str(trib),
                    'receita_liquida': _dec_str(rec_liq),
                    'previsto': {
                        'disponivel': prev_disp,
                        'fonte': fonte_prev,
                        'receita': _dec_str(rec_prev) if rec_prev is not None else None,
                        'custo': _dec_str(custo_prev) if custo_prev is not None else None,
                        'lucro': _dec_str(lucro_prev) if lucro_prev is not None else None,
                        'margem_pct': margem_prev_pct,
                        'margem_proposta_cadastrada_pct': margem_prop_cadastrada_pct,
                    },
                    'custo_realizado': {
                        'disponivel': custo_disp,
                        'fonte': fonte_custo,
                        'fonte_label': FONTE_CUSTO_LABELS[fonte_custo],
                        'nfe_entrada_ref': nfe_entrada_ref,
                        'custo_unitario_mercadoria': _dec4_str(custo_merc_unit) if custo_merc_unit is not None else None,
                        'frete_cte_rateado_unitario': _dec4_str(frete_cte_unit) if custo_disp else None,
                        'custo_unitario_total': _dec4_str(custo_unit_total) if custo_unit_total is not None else None,
                        'custo_mercadoria_total': _dec_str(custo_merc_total) if custo_merc_total is not None else None,
                        'frete_cte_rateado_total': _dec_str(frete_cte_total) if custo_disp else None,
                        'custo_total': _dec_str(custo_real_total) if custo_real_total is not None else None,
                    },
                    'realizado': {
                        'disponivel': custo_disp,
                        'lucro': _dec_str(lucro_real) if lucro_real is not None else None,
                        'margem_pct': margem_real_pct,
                    },
                    'desvio_margem_pp': desvio_pp,
                })

    lucro_real_total = _dec(total_rl_com_custo - total_custo_realizado) if itens_com_custo > 0 else None
    margem_real_geral = (
        _pct_str(lucro_real_total, total_rl_com_custo)
        if lucro_real_total is not None and total_rl_com_custo > ZERO
        else None
    )
    margem_prev_geral = (
        _pct_str(total_lucro_prev_comp, total_rec_prev_comp)
        if itens_com_previsto > 0 and total_rec_prev_comp > ZERO
        else None
    )
    desvio_geral_pp = (
        str((Decimal(margem_real_geral) - Decimal(margem_prev_geral)).quantize(Decimal('0.01')))
        if margem_real_geral is not None and margem_prev_geral is not None
        else None
    )
    cobertura_custo_pct = (
        str((Decimal(itens_com_custo) / Decimal(total_itens) * Decimal('100')).quantize(Decimal('0.01')))
        if total_itens > 0
        else None
    )

    por_fonte_out = [
        {
            'fonte': codigo,
            'label': FONTE_CUSTO_LABELS.get(codigo, codigo),
            'disponivel': codigo != 'INDISPONIVEL',
            'quantidade_itens': vals['quantidade'],
            'custo_total': _dec_str(vals['custo_total']) if codigo != 'INDISPONIVEL' else None,
            'frete_cte_total': _dec_str(vals['frete_cte_total']) if codigo != 'INDISPONIVEL' else None,
        }
        for codigo, vals in sorted(
            por_fonte.items(),
            key=lambda kv: (1 if kv[0] == 'INDISPONIVEL' else 0, -kv[1]['quantidade']),
        )
    ]

    por_cliente = [
        _finalizar_grupo_agregacao(r)
        for r in sorted(por_cliente_map.values(), key=lambda x: (-x['receita_liquida'], x['nome']))
    ]
    por_produto = [
        _finalizar_grupo_agregacao(r)
        for r in sorted(por_produto_map.values(), key=lambda x: (-x['receita_liquida'], x['nome']))
    ]
    por_vendedor = [
        _finalizar_grupo_agregacao(r)
        for r in sorted(por_vendedor_map.values(), key=lambda x: (-x['receita_liquida'], x['nome']))
    ]

    return {
        'tipo': 'margem_realizada_prevista',
        'periodo': {
            'periodo': periodo_codigo,
            'data_inicio': ini.isoformat() if ini else None,
            'data_fim': fim.isoformat() if fim else None,
        },
        'filtros': {
            'cliente_id': cliente_id,
            'produto_id': produto_id,
            'vendedor_id': vendedor_id,
            'proposta_id': proposta_id,
            'pedido_venda_id': pedido_venda_id,
            'nfe_id': nfe_id,
            'apenas_com_custo_indisponivel': apenas_indisponivel,
        },
        'nota_metodologica': (
            'Cruza Proposta → Pedido de Venda → NF-e de Saída de produção autorizada. '
            'Custo realizado prioriza entrada conferida da corrida + frete rateado de CT-e quando salvo; '
            'itens sem custo rastreável são explicitamente marcados como indisponíveis (disponivel: false), '
            'nunca contabilizados como custo zero.'
        ),
        'cards': {
            'receita_bruta_realizada': _dec_str(total_receita_bruta),
            'tributos_vendas': _dec_str(total_tributos),
            'receita_liquida_realizada': _dec_str(total_receita_liquida),
            'receita_liquida_com_custo': _dec_str(total_rl_com_custo),
            'custo_realizado_total': _dec_str(total_custo_realizado) if itens_com_custo > 0 else None,
            'frete_cte_rateado_total': _dec_str(total_frete_cte),
            'lucro_realizado_total': _dec_str(lucro_real_total) if lucro_real_total is not None else None,
            'margem_realizada_pct': margem_real_geral,
            'receita_prevista_comparavel': _dec_str(total_rec_prev_comp),
            'custo_previsto_comparavel': _dec_str(total_custo_prev_comp) if itens_com_previsto > 0 else None,
            'lucro_previsto_comparavel': _dec_str(total_lucro_prev_comp) if itens_com_previsto > 0 else None,
            'margem_prevista_pct': margem_prev_geral,
            'desvio_margem_pp': desvio_geral_pp,
            'cobertura': {
                'total_itens': total_itens,
                'itens_com_custo_realizado': itens_com_custo,
                'itens_sem_custo_realizado': itens_sem_custo,
                'itens_com_previsto': itens_com_previsto,
                'itens_com_frete_cte': itens_com_frete_cte,
                'cobertura_custo_pct': cobertura_custo_pct,
            },
        },
        'por_fonte_custo': por_fonte_out,
        'por_cliente': por_cliente,
        'por_produto': por_produto,
        'por_vendedor': por_vendedor,
        'total_itens': total_itens_filtrados,
        'itens_truncados': total_itens_filtrados > limite_itens,
        'itens': itens_saida,
    }
