"""DRE Gerencial e Hub Gestão de Resultado V1 — Etapa 3 (somente leitura, sem N+1).

Suporta regimes `competencia` e `caixa`, visão `mensal` ou `anual`, filtros por
centro de custo e empresa emitente, segregação de Receita Bruta (NF-e produção +
comissões/outras receitas sem duplicar vendas a prazo/à vista), Deduções/Tributos
(incluindo IBS/CBS quando presentes no snapshot, sem regras/alíquotas fixas),
CMV rastreável, Despesas por `grupo_dre` e `CentroCusto`, Resultado Financeiro
(`juros`, `multa`, `desconto`, `tarifa`), drill-down e exportação PDF.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.db.models import Prefetch, Q
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.financeiro.constants import TipoMovimentoFinanceiro
from apps.financeiro.filtragem import _parse_date
from apps.financeiro.fluxo_caixa import (
    TIPOS_ENTRADA_CAIXA,
    TIPOS_SAIDA_CAIXA,
    q_baixa_caixa_real,
)
from apps.financeiro.gestao_resultado import (
    GRUPO_DRE_LABELS,
    SEM_CENTRO_TOKENS,
    _contraparte_nome,
    _dec,
    _dec_str,
    _parse_int,
    _parse_limite,
    _pct_str,
)
from apps.financeiro.models import BaixaFinanceira, CategoriaFinanceira, TituloFinanceiro
from apps.financeiro.services.rateio import (
    fatia_corresponde_classificacao,
    fatias_rateio,
    prefetch_rateios,
    prefetch_rateios_titulo,
)
from apps.fiscal.models import ItemNFeSaida, NFeEntradaConferencia, NFeSaida
from apps.fiscal.nfe_saida_bloqueio import nf_autorizada_producao, nf_cancelada_operacional
from apps.fiscal.nfe_saida_condicao_pagamento import nfe_venda_integralmente_a_vista
from apps.fiscal.snapshot_fiscal_helpers import (
    _dec as _snap_dec,
    get_cofins_snapshot,
    get_difal_snapshot,
    get_icms_snapshot,
    get_ipi_snapshot,
    get_pis_snapshot,
    get_reforma_tributaria_snapshot,
    montar_reforma_item_exibicao,
    reforma_configurada_no_snapshot,
)

ZERO = Decimal('0.00')
G = CategoriaFinanceira.GrupoDRE


def _hoje() -> date:
    return timezone.localdate()


def _ultimo_dia_mes(ano: int, mes: int) -> date:
    if mes == 12:
        return date(ano, 12, 31)
    return date(ano, mes + 1, 1) - timedelta(days=1)


def _resolver_janela_dre(params) -> tuple[str, date, date, str]:
    hoje = _hoje()
    visao = (params.get('visao') or 'mensal').strip().lower()
    if visao not in ('mensal', 'anual'):
        visao = 'mensal'

    di = _parse_date(params.get('data_inicio'))
    df = _parse_date(params.get('data_fim'))
    if di and df:
        if df < di:
            df = di
        label = f'{di.strftime("%d/%m/%Y")} a {df.strftime("%d/%m/%Y")}'
        return visao, di, df, label

    if visao == 'anual':
        ano = _parse_int(params.get('ano')) or hoje.year
        ini = date(ano, 1, 1)
        fim = date(ano, 12, 31)
        return visao, ini, fim, str(ano)

    mes_raw = (params.get('mes') or '').strip()
    if len(mes_raw) >= 7 and '-' in mes_raw:
        partes = mes_raw.split('-')
        ano = _parse_int(partes[0])
        mes = _parse_int(partes[1])
        if ano and mes and 1 <= mes <= 12:
            ini = date(ano, mes, 1)
            fim = _ultimo_dia_mes(ano, mes)
            return visao, ini, fim, f'{mes:02d}/{ano}'

    ano = _parse_int(params.get('ano')) or hoje.year
    mes = _parse_int(params.get('mes_numero')) or hoje.month
    if not (1 <= mes <= 12):
        mes = hoje.month
    ini = date(ano, mes, 1)
    fim = _ultimo_dia_mes(ano, mes)
    return visao, ini, fim, f'{mes:02d}/{ano}'


def _extrair_tributos_item_nfe(item) -> dict[str, Decimal]:
    snap = item.snapshot_fiscal if isinstance(item.snapshot_fiscal, dict) else {}
    v_prod = _dec(_snap_dec(item.quantidade) * _snap_dec(item.valor))

    icms_s = get_icms_snapshot(snap)
    difal_s = get_difal_snapshot(snap)
    ipi_s = get_ipi_snapshot(snap)
    pis_s = get_pis_snapshot(snap)
    cofins_s = get_cofins_snapshot(snap)

    icms = _dec(_snap_dec(icms_s.get('valor')) + _snap_dec(icms_s.get('fcp')) + _snap_dec(icms_s.get('valor_icms_st')))
    difal = _dec(_snap_dec(difal_s.get('v_icms_uf_dest')) + _snap_dec(difal_s.get('v_fcp_uf_dest')))
    ipi = _dec(_snap_dec(ipi_s.get('valor')))
    pis = _dec(_snap_dec(pis_s.get('valor')))
    cofins = _dec(_snap_dec(cofins_s.get('valor')))

    ibs_est = ZERO
    ibs_mun = ZERO
    cbs = ZERO
    if reforma_configurada_no_snapshot(snap):
        reforma_raw = get_reforma_tributaria_snapshot(snap)
        ex = montar_reforma_item_exibicao(reforma_raw, valor_produto=v_prod)
        cbs = _dec(_snap_dec(ex.get('valor_cbs')))
        ibs_est = _dec(_snap_dec(ex.get('valor_ibs_estadual')))
        ibs_mun = _dec(_snap_dec(ex.get('valor_ibs_municipal')))

    total = _dec(icms + difal + ipi + pis + cofins + ibs_est + ibs_mun + cbs)
    return {
        'icms': icms,
        'difal': difal,
        'ipi': ipi,
        'pis': pis,
        'cofins': cofins,
        'ibs_estadual': ibs_est,
        'ibs_municipal': ibs_mun,
        'cbs': cbs,
        'total': total,
    }


def _custo_unitario_item_nfe(item) -> Decimal | None:
    snap_c = item.snapshot_comercial if isinstance(item.snapshot_comercial, dict) else {}
    snap_p = item.snapshot_produto if isinstance(item.snapshot_produto, dict) else {}
    for cand in (
        snap_c.get('custo_unitario'),
        snap_c.get('preco_custo'),
        snap_p.get('preco_custo'),
        getattr(item.produto, 'preco_custo', None) if item.produto_id else None,
    ):
        if cand not in (None, ''):
            val = _snap_dec(cand)
            if val > ZERO:
                return val
    return None


def _meses_no_intervalo(ini: date, fim: date) -> list[str]:
    meses: list[str] = []
    ano, mes = ini.year, ini.month
    while (ano, mes) <= (fim.year, fim.month):
        meses.append(f'{ano:04d}-{mes:02d}')
        if mes == 12:
            ano += 1
            mes = 1
        else:
            mes += 1
    return meses


def _registrar_drilldown(
    bucket: dict[str, list[dict[str, Any]]],
    contadores: dict[str, int],
    codigo: str,
    item: dict[str, Any],
    limite: int,
) -> None:
    contadores[codigo] += 1
    if len(bucket[codigo]) < limite:
        bucket[codigo].append(item)


def relatorio_dre_gerencial(params) -> dict[str, Any]:
    """Calcula a DRE Gerencial (competência ou caixa) sem N+1, com drill-down e evolução mensal."""
    regime = (params.get('regime') or 'competencia').strip().lower()
    if regime not in ('competencia', 'caixa'):
        regime = 'competencia'

    visao, ini, fim, periodo_label = _resolver_janela_dre(params)
    cc_raw = (params.get('centro_custo') or params.get('centro_custo_id') or '').strip()
    cc_sem_centro = cc_raw.upper() in SEM_CENTRO_TOKENS if cc_raw else False
    cc_id = None if cc_sem_centro else _parse_int(cc_raw)
    empresa_id = _parse_int(params.get('empresa_id') or params.get('empresa'))
    limite_itens = _parse_limite(params.get('limite_itens'), padrao=100, maximo=500)

    filtro_cc_ativo = cc_sem_centro or (cc_id is not None)

    # Acumuladores estruturais da DRE
    rec_nfe_vendas = ZERO
    rec_nfe_a_vista = ZERO
    rec_rep_comissao = ZERO
    rec_outras_brutas = ZERO
    rec_sem_classificacao = ZERO

    ded_tributos_nfe = {
        'icms': ZERO,
        'difal': ZERO,
        'ipi': ZERO,
        'pis': ZERO,
        'cofins': ZERO,
        'ibs_estadual': ZERO,
        'ibs_municipal': ZERO,
        'cbs': ZERO,
        'total': ZERO,
    }
    ded_devolucoes = ZERO
    ded_outras = ZERO

    cmv_nfe = ZERO
    custos_diretos_cp = ZERO
    cmv_itens_com_custo = 0
    cmv_itens_sem_custo = 0

    desp_grupos: dict[str, Decimal] = {
        G.DESPESA_COMERCIAL: ZERO,
        G.DESPESA_ADMINISTRATIVA: ZERO,
        G.DESPESA_OPERACIONAL_LOGISTICA: ZERO,
        G.OUTRAS_DESPESAS: ZERO,
        'SEM_CLASSIFICACAO': ZERO,
    }
    outras_receitas_op = ZERO

    rec_financeira_titulos = ZERO
    desp_financeira_titulos = ZERO
    rec_financeira_baixas = ZERO
    desp_financeira_baixas = ZERO
    fin_detalhe = {
        'juros_recebidos': ZERO,
        'multas_recebidas': ZERO,
        'descontos_obtidos': ZERO,
        'juros_pagos': ZERO,
        'multas_pagas': ZERO,
        'descontos_concedidos': ZERO,
        'tarifas_bancarias': ZERO,
    }

    nao_operacional_rec = ZERO
    nao_operacional_desp = ZERO

    titulos_nfe_reconciliados = 0
    qtd_titulos_sem_grupo_dre = 0
    valor_titulos_sem_grupo_dre = ZERO

    despesas_cc_map: dict[tuple[int | None, str], dict[str, Any]] = {}
    drilldown: dict[str, list[dict[str, Any]]] = defaultdict(list)
    drilldown_totais: dict[str, int] = defaultdict(int)

    meses_chaves = _meses_no_intervalo(ini, fim)
    mensal: dict[str, dict[str, Decimal]] = {
        m: {
            'receita_bruta': ZERO,
            'deducoes': ZERO,
            'custos': ZERO,
            'despesas_operacionais': ZERO,
            'outras_receitas': ZERO,
            'resultado_financeiro': ZERO,
        }
        for m in meses_chaves
    }

    def _add_mensal(dt: date | None, campo: str, val: Decimal) -> None:
        if not dt or val == ZERO:
            return
        chave = dt.strftime('%Y-%m')
        if chave in mensal:
            mensal[chave][campo] += val

    def _add_despesa_cc(cid: int | None, cnome: str | None, valor: Decimal) -> None:
        key = (cid, cnome or 'Sem centro de custo')
        row = despesas_cc_map.get(key)
        if row is None:
            row = {
                'centro_custo_id': cid,
                'centro_custo_nome': cnome or 'Sem centro de custo',
                'valor': ZERO,
                'quantidade': 0,
            }
            despesas_cc_map[key] = row
        row['valor'] += valor
        row['quantidade'] += 1

    def _fatias_cc(titulo, valor):
        fatias = fatias_rateio(titulo, valor)
        if not filtro_cc_ativo:
            return fatias
        return [
            f
            for f in fatias
            if fatia_corresponde_classificacao(
                f, centro_custo_id=None if cc_sem_centro else cc_id
            )
        ]

    if regime == 'competencia':
        nfe_ids_computadas: set[int] = set()

        # Queries 1 e 2: NF-e Saída autorizada em produção + itens/produto (sem N+1)
        # Se houver filtro de centro de custo específico, NF-e de venda não possui CC direto;
        # mantém transparência não distorcendo com NF-e fora do CC.
        if not filtro_cc_ativo:
            qs_nfes = (
                NFeSaida.objects.filter(
                    data__gte=ini,
                    data__lte=fim,
                    fin_nfe='1',
                )
                .filter(
                    Q(status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO)
                    | Q(status__iexact='AUTORIZADA_PRODUCAO'),
                )
                .select_related('cliente')
                .prefetch_related(
                    Prefetch('itens', queryset=ItemNFeSaida.objects.select_related('produto')),
                )
                .order_by('data', 'id')
            )
            if empresa_id is not None:
                qs_nfes = qs_nfes.filter(empresa_emitente_id=empresa_id)

            for nf in qs_nfes:
                if nf_cancelada_operacional(nf) or not nf_autorizada_producao(nf):
                    continue
                nfe_ids_computadas.add(nf.id)
                val_nf = _dec(nf.valor_total)
                a_vista = nfe_venda_integralmente_a_vista(nf)
                rec_nfe_vendas += val_nf
                if a_vista:
                    rec_nfe_a_vista += val_nf
                _add_mensal(nf.data, 'receita_bruta', val_nf)

                cli_nome = nf.cliente.razao_social if (nf.cliente_id and nf.cliente) else 'Sem cliente'
                num_exib = (nf.numero_nfe or nf.numero or '').strip() or f'NF-{nf.id}'
                _registrar_drilldown(
                    drilldown,
                    drilldown_totais,
                    'RECEITA_BRUTA_VENDAS',
                    {
                        'origem': 'NFE_SAIDA',
                        'id': nf.id,
                        'data': nf.data.isoformat(),
                        'documento': f'NF-e {num_exib}',
                        'contraparte': cli_nome,
                        'descricao': 'Venda à vista (NF-e Produção)' if a_vista else 'Venda NF-e Produção',
                        'valor': _dec_str(val_nf),
                    },
                    limite_itens,
                )

                trib_nf_total = ZERO
                cmv_nf_total = ZERO
                for item in nf.itens.all():
                    t_item = _extrair_tributos_item_nfe(item)
                    for k, v in t_item.items():
                        ded_tributos_nfe[k] += v
                    trib_nf_total += t_item['total']

                    custo_unit = _custo_unitario_item_nfe(item)
                    if custo_unit is not None:
                        cmv_itens_com_custo += 1
                        cmv_item = _dec(_snap_dec(item.quantidade) * custo_unit)
                        cmv_nfe += cmv_item
                        cmv_nf_total += cmv_item
                    else:
                        cmv_itens_sem_custo += 1

                if trib_nf_total > ZERO:
                    _add_mensal(nf.data, 'deducoes', trib_nf_total)
                    _registrar_drilldown(
                        drilldown,
                        drilldown_totais,
                        'DEDUCOES_TRIBUTOS',
                        {
                            'origem': 'NFE_SAIDA',
                            'id': nf.id,
                            'data': nf.data.isoformat(),
                            'documento': f'NF-e {num_exib}',
                            'contraparte': cli_nome,
                            'descricao': 'Tributos destacados no snapshot fiscal da NF-e',
                            'valor': _dec_str(trib_nf_total),
                        },
                        limite_itens,
                    )

                if cmv_nf_total > ZERO:
                    _add_mensal(nf.data, 'custos', cmv_nf_total)
                    _registrar_drilldown(
                        drilldown,
                        drilldown_totais,
                        'CMV',
                        {
                            'origem': 'NFE_SAIDA',
                            'id': nf.id,
                            'data': nf.data.isoformat(),
                            'documento': f'NF-e {num_exib}',
                            'contraparte': cli_nome,
                            'descricao': 'CMV rastreável dos itens faturados',
                            'valor': _dec_str(cmv_nf_total),
                        },
                        limite_itens,
                    )

            # Query 3: Devoluções de Venda (NFeEntradaConferencia com finalidade DEVOLUCAO_VENDA)
            qs_dev = (
                NFeEntradaConferencia.objects.filter(
                    finalidade_entrada=NFeEntradaConferencia.FinalidadeEntrada.DEVOLUCAO_VENDA,
                    nf_entrada_historica__dh_emissao__date__gte=ini,
                    nf_entrada_historica__dh_emissao__date__lte=fim,
                )
                .exclude(status=NFeEntradaConferencia.Status.CANCELADA)
                .select_related('nf_entrada_historica')
                .order_by('nf_entrada_historica__dh_emissao', 'id')
            )
            if empresa_id is not None:
                qs_dev = qs_dev.filter(nf_entrada_historica__empresa_destinataria_id=empresa_id)

            for conf in qs_dev:
                nfe_ent = conf.nf_entrada_historica
                val_dev = _dec(nfe_ent.valor_total_nf)
                if val_dev <= ZERO:
                    continue
                ded_devolucoes += val_dev
                dt_dev = nfe_ent.dh_emissao.date() if nfe_ent.dh_emissao else ini
                _add_mensal(dt_dev, 'deducoes', val_dev)
                _registrar_drilldown(
                    drilldown,
                    drilldown_totais,
                    'DEDUCOES_DEVOLUCOES',
                    {
                        'origem': 'NFE_ENTRADA_DEVOLUCAO',
                        'id': conf.id,
                        'data': dt_dev.isoformat(),
                        'documento': f'NF-e Dev. {nfe_ent.numero}',
                        'contraparte': (nfe_ent.emit_json or {}).get('xNome') or 'Cliente',
                        'descricao': 'Devolução de venda conferida',
                        'valor': _dec_str(val_dev),
                    },
                    limite_itens,
                )

        # Query 4: Títulos financeiros ativos no período de competência (sem N+1)
        qs_titulos = (
            TituloFinanceiro.objects.filter(cancelado=False)
            .exclude(status=TituloFinanceiro.Status.CANCELADO)
            .annotate(data_comp=Coalesce('competencia', 'data_emissao'))
            .filter(data_comp__gte=ini, data_comp__lte=fim)
            .select_related('categoria', 'centro_custo', 'cliente', 'fornecedor')
            .prefetch_related(prefetch_rateios())
            .order_by('data_comp', 'id')
        )

        for t in qs_titulos:
            dt_ref = t.competencia or t.data_emissao
            if _dec(t.valor_original) <= ZERO:
                continue
            if (
                t.tipo == TituloFinanceiro.Tipo.RECEBER
                and t.origem_tipo == TituloFinanceiro.OrigemTipo.NFE_SAIDA
                and t.origem_id in nfe_ids_computadas
            ):
                titulos_nfe_reconciliados += 1
                continue
            cp_nome = _contraparte_nome(t)
            sem_grupo_no_titulo = False
            for fatia in _fatias_cc(t, t.valor_original):
                val = _dec(fatia['valor'])
                if val <= ZERO:
                    continue
                gd = fatia['grupo_dre']
                cc_nome = fatia['centro_custo_nome'] or 'Sem centro de custo'
                cat_nome = fatia['categoria_nome'] or 'Sem categoria'
                base_item = {
                    'origem': 'TITULO_FINANCEIRO',
                    'id': t.id,
                    'data': dt_ref.isoformat(),
                    'documento': (t.numero or '').strip() or f'TIT-{t.id}',
                    'contraparte': cp_nome,
                    'categoria': cat_nome,
                    'centro_custo': cc_nome,
                    'descricao': t.descricao or cat_nome,
                    'valor': _dec_str(val),
                    'rateio_percentual': str(fatia['percentual']),
                }
                if t.tipo == TituloFinanceiro.Tipo.RECEBER:
                    if gd == G.RECEITA_FINANCEIRA:
                        rec_financeira_titulos += val
                        _add_mensal(dt_ref, 'resultado_financeiro', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'RECEITA_FINANCEIRA', base_item, limite_itens)
                    elif gd == G.OUTRAS_RECEITAS:
                        outras_receitas_op += val
                        _add_mensal(dt_ref, 'outras_receitas', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'OUTRAS_RECEITAS', base_item, limite_itens)
                    elif gd == G.NAO_OPERACIONAL:
                        nao_operacional_rec += val
                        _registrar_drilldown(drilldown, drilldown_totais, 'NAO_OPERACIONAL', base_item, limite_itens)
                    elif t.origem_tipo == TituloFinanceiro.OrigemTipo.REP_COMISSAO:
                        rec_rep_comissao += val
                        _add_mensal(dt_ref, 'receita_bruta', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'RECEITA_BRUTA_COMISSOES', base_item, limite_itens)
                    elif gd == G.RECEITA_BRUTA:
                        rec_outras_brutas += val
                        _add_mensal(dt_ref, 'receita_bruta', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'RECEITA_BRUTA_OUTRAS', base_item, limite_itens)
                    else:
                        rec_sem_classificacao += val
                        sem_grupo_no_titulo = True
                        valor_titulos_sem_grupo_dre += val
                        _add_mensal(dt_ref, 'receita_bruta', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'RECEITA_BRUTA_OUTRAS', base_item, limite_itens)
                else:
                    if gd == G.DEDUCOES_RECEITA:
                        ded_outras += val
                        _add_mensal(dt_ref, 'deducoes', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'DEDUCOES_OUTRAS', base_item, limite_itens)
                    elif gd == G.CUSTO_PRODUTOS_SERVICOS:
                        custos_diretos_cp += val
                        _add_mensal(dt_ref, 'custos', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'CUSTOS_DIRETOS', base_item, limite_itens)
                    elif gd == G.DESPESA_FINANCEIRA:
                        desp_financeira_titulos += val
                        _add_mensal(dt_ref, 'resultado_financeiro', -val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'DESPESA_FINANCEIRA', base_item, limite_itens)
                    elif gd == G.NAO_OPERACIONAL:
                        nao_operacional_desp += val
                        _registrar_drilldown(drilldown, drilldown_totais, 'NAO_OPERACIONAL', base_item, limite_itens)
                    elif gd in desp_grupos:
                        desp_grupos[gd] += val
                        _add_mensal(dt_ref, 'despesas_operacionais', val)
                        _add_despesa_cc(fatia['centro_custo_id'], cc_nome, val)
                        _registrar_drilldown(drilldown, drilldown_totais, gd, base_item, limite_itens)
                    else:
                        desp_grupos['SEM_CLASSIFICACAO'] += val
                        sem_grupo_no_titulo = True
                        valor_titulos_sem_grupo_dre += val
                        _add_mensal(dt_ref, 'despesas_operacionais', val)
                        _add_despesa_cc(fatia['centro_custo_id'], cc_nome, val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'DESPESA_SEM_CLASSIFICACAO', base_item, limite_itens)
            if sem_grupo_no_titulo:
                qtd_titulos_sem_grupo_dre += 1

        # Query 5: Resultado Financeiro de baixas reais (juros, multa, desconto, tarifa) sem N+1
        qs_fin_baixas = (
            BaixaFinanceira.objects.filter(
                q_baixa_caixa_real(),
                data_baixa__gte=ini,
                data_baixa__lte=fim,
            )
            .filter(
                Q(juros__gt=ZERO) | Q(multa__gt=ZERO) | Q(desconto__gt=ZERO) | Q(tarifa__gt=ZERO),
            )
            .select_related('titulo', 'titulo__categoria', 'titulo__centro_custo', 'titulo__cliente', 'titulo__fornecedor')
            .prefetch_related(prefetch_rateios_titulo())
            .order_by('data_baixa', 'id')
        )

        for b in qs_fin_baixas:
            t = b.titulo
            def _componente(valor_componente):
                return _dec(sum((f['valor'] for f in _fatias_cc(t, valor_componente)), ZERO))
            j = _componente(b.juros)
            m = _componente(b.multa)
            d = _componente(b.desconto)
            tar = _componente(b.tarifa)
            eh_rec = bool(t and t.tipo == TituloFinanceiro.Tipo.RECEBER)
            eh_pag = bool(t and t.tipo == TituloFinanceiro.Tipo.PAGAR)
            ganho = ZERO
            custo_fin = ZERO
            if eh_rec:
                fin_detalhe['juros_recebidos'] += j
                fin_detalhe['multas_recebidas'] += m
                fin_detalhe['descontos_concedidos'] += d
                ganho += j + m
                custo_fin += d
            elif eh_pag:
                fin_detalhe['juros_pagos'] += j
                fin_detalhe['multas_pagas'] += m
                fin_detalhe['descontos_obtidos'] += d
                ganho += d
                custo_fin += j + m
            fin_detalhe['tarifas_bancarias'] += tar
            custo_fin += tar
            doc_ref = (t.numero if t else f'BAIXA-{b.id}') or f'BAIXA-{b.id}'
            cp_ref = _contraparte_nome(t) if t else '—'
            if ganho > ZERO:
                rec_financeira_baixas += ganho
                _add_mensal(b.data_baixa, 'resultado_financeiro', ganho)
                _registrar_drilldown(drilldown, drilldown_totais, 'RECEITA_FINANCEIRA', {'origem': 'BAIXA_FINANCEIRA', 'id': b.id, 'data': b.data_baixa.isoformat(), 'documento': doc_ref, 'contraparte': cp_ref, 'descricao': 'Juros/multas recebidos ou desconto obtido na baixa', 'valor': _dec_str(ganho)}, limite_itens)
            if custo_fin > ZERO:
                desp_financeira_baixas += custo_fin
                _add_mensal(b.data_baixa, 'resultado_financeiro', -custo_fin)
                _registrar_drilldown(drilldown, drilldown_totais, 'DESPESA_FINANCEIRA', {'origem': 'BAIXA_FINANCEIRA', 'id': b.id, 'data': b.data_baixa.isoformat(), 'documento': doc_ref, 'contraparte': cp_ref, 'descricao': 'Juros/multas pagos, desconto concedido ou tarifa bancária', 'valor': _dec_str(custo_fin)}, limite_itens)

    else:
        # REGIME CAIXA: 1 query para baixas reais no período + 1 query para NF-e à vista sem CR
        qs_baixas = (
            BaixaFinanceira.objects.filter(
                q_baixa_caixa_real(),
                data_baixa__gte=ini,
                data_baixa__lte=fim,
            )
            .select_related(
                'titulo',
                'titulo__categoria',
                'titulo__centro_custo',
                'titulo__cliente',
                'titulo__fornecedor',
                'credito',
                'credito__cliente',
                'credito__fornecedor',
                'conta_financeira',
            )
            .prefetch_related(prefetch_rateios_titulo())
            .order_by('data_baixa', 'id')
        )

        nfe_ids_com_baixa_caixa: set[int] = set()

        for b in qs_baixas:
            if _dec(b.valor) <= ZERO:
                continue
            t = b.titulo
            if t and t.origem_tipo == TituloFinanceiro.OrigemTipo.NFE_SAIDA and t.origem_id:
                nfe_ids_com_baixa_caixa.add(t.origem_id)
            cp_nome = _contraparte_nome(t) if t else (
                b.credito.cliente.razao_social if (b.credito_id and b.credito and b.credito.cliente_id)
                else b.credito.fornecedor.razao_social if (b.credito_id and b.credito and b.credito.fornecedor_id)
                else '—'
            )
            sem_grupo_na_baixa = False
            for fatia in _fatias_cc(t, b.valor):
                val = _dec(fatia['valor'])
                if val <= ZERO:
                    continue
                gd = fatia['grupo_dre']
                cc_nome = fatia['centro_custo_nome'] or 'Sem centro de custo'
                cat_nome = fatia['categoria_nome'] or 'Sem categoria'
                base_item = {
                    'origem': 'BAIXA_FINANCEIRA',
                    'id': b.id,
                    'data': b.data_baixa.isoformat(),
                    'documento': (t.numero if t else f'CRÉD-{b.credito_id}') or f'BAIXA-{b.id}',
                    'contraparte': cp_nome,
                    'categoria': cat_nome,
                    'centro_custo': cc_nome,
                    'descricao': f'{b.get_tipo_movimento_display()} ({b.conta_financeira.nome if b.conta_financeira_id else "—"})',
                    'valor': _dec_str(val),
                    'rateio_percentual': str(fatia['percentual']),
                }
                if b.tipo_movimento in TIPOS_ENTRADA_CAIXA:
                    if gd == G.RECEITA_FINANCEIRA:
                        rec_financeira_titulos += val
                        _add_mensal(b.data_baixa, 'resultado_financeiro', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'RECEITA_FINANCEIRA', base_item, limite_itens)
                    elif gd == G.OUTRAS_RECEITAS:
                        outras_receitas_op += val
                        _add_mensal(b.data_baixa, 'outras_receitas', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'OUTRAS_RECEITAS', base_item, limite_itens)
                    elif gd == G.NAO_OPERACIONAL:
                        nao_operacional_rec += val
                        _registrar_drilldown(drilldown, drilldown_totais, 'NAO_OPERACIONAL', base_item, limite_itens)
                    elif t and t.origem_tipo == TituloFinanceiro.OrigemTipo.REP_COMISSAO:
                        rec_rep_comissao += val
                        _add_mensal(b.data_baixa, 'receita_bruta', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'RECEITA_BRUTA_COMISSOES', base_item, limite_itens)
                    elif t and t.origem_tipo == TituloFinanceiro.OrigemTipo.NFE_SAIDA:
                        rec_nfe_vendas += val
                        _add_mensal(b.data_baixa, 'receita_bruta', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'RECEITA_BRUTA_VENDAS', base_item, limite_itens)
                    elif gd == G.RECEITA_BRUTA:
                        rec_outras_brutas += val
                        _add_mensal(b.data_baixa, 'receita_bruta', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'RECEITA_BRUTA_OUTRAS', base_item, limite_itens)
                    else:
                        rec_sem_classificacao += val
                        sem_grupo_na_baixa = True
                        valor_titulos_sem_grupo_dre += val
                        _add_mensal(b.data_baixa, 'receita_bruta', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'RECEITA_BRUTA_OUTRAS', base_item, limite_itens)
                elif b.tipo_movimento in TIPOS_SAIDA_CAIXA:
                    if b.tipo_movimento == TipoMovimentoFinanceiro.REEMBOLSO_CLIENTE:
                        ded_devolucoes += val
                        _add_mensal(b.data_baixa, 'deducoes', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'DEDUCOES_DEVOLUCOES', base_item, limite_itens)
                    elif gd == G.DEDUCOES_RECEITA:
                        ded_outras += val
                        _add_mensal(b.data_baixa, 'deducoes', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'DEDUCOES_OUTRAS', base_item, limite_itens)
                    elif gd == G.CUSTO_PRODUTOS_SERVICOS:
                        custos_diretos_cp += val
                        _add_mensal(b.data_baixa, 'custos', val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'CUSTOS_DIRETOS', base_item, limite_itens)
                    elif gd == G.DESPESA_FINANCEIRA:
                        desp_financeira_titulos += val
                        _add_mensal(b.data_baixa, 'resultado_financeiro', -val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'DESPESA_FINANCEIRA', base_item, limite_itens)
                    elif gd == G.NAO_OPERACIONAL:
                        nao_operacional_desp += val
                        _registrar_drilldown(drilldown, drilldown_totais, 'NAO_OPERACIONAL', base_item, limite_itens)
                    elif gd in desp_grupos:
                        desp_grupos[gd] += val
                        _add_mensal(b.data_baixa, 'despesas_operacionais', val)
                        _add_despesa_cc(fatia['centro_custo_id'], cc_nome, val)
                        _registrar_drilldown(drilldown, drilldown_totais, gd, base_item, limite_itens)
                    else:
                        desp_grupos['SEM_CLASSIFICACAO'] += val
                        sem_grupo_na_baixa = True
                        valor_titulos_sem_grupo_dre += val
                        _add_mensal(b.data_baixa, 'despesas_operacionais', val)
                        _add_despesa_cc(fatia['centro_custo_id'], cc_nome, val)
                        _registrar_drilldown(drilldown, drilldown_totais, 'DESPESA_SEM_CLASSIFICACAO', base_item, limite_itens)
            if sem_grupo_na_baixa:
                qtd_titulos_sem_grupo_dre += 1
            def _componente_caixa(valor_componente):
                return _dec(sum((f['valor'] for f in _fatias_cc(t, valor_componente)), ZERO))
            j = _componente_caixa(b.juros)
            m = _componente_caixa(b.multa)
            d = _componente_caixa(b.desconto)
            tar = _componente_caixa(b.tarifa)
            if tar > ZERO:
                fin_detalhe['tarifas_bancarias'] += tar
                desp_financeira_baixas += tar
                _add_mensal(b.data_baixa, 'resultado_financeiro', -tar)
            if b.tipo_movimento in TIPOS_ENTRADA_CAIXA:
                fin_detalhe['juros_recebidos'] += j
                fin_detalhe['multas_recebidas'] += m
                fin_detalhe['descontos_concedidos'] += d
            elif b.tipo_movimento in TIPOS_SAIDA_CAIXA:
                fin_detalhe['juros_pagos'] += j
                fin_detalhe['multas_pagas'] += m
                fin_detalhe['descontos_obtidos'] += d

        # Query 2 (caixa): Reconciliar vendas integralmente à vista (NF-e produção sem CR/baixa)
        if not filtro_cc_ativo:
            qs_nfes_avista = (
                NFeSaida.objects.filter(
                    data__gte=ini,
                    data__lte=fim,
                    fin_nfe='1',
                )
                .filter(
                    Q(status_emissao_sefaz=NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO)
                    | Q(status__iexact='AUTORIZADA_PRODUCAO'),
                )
                .select_related('cliente')
                .order_by('data', 'id')
            )
            if empresa_id is not None:
                qs_nfes_avista = qs_nfes_avista.filter(empresa_emitente_id=empresa_id)

            for nf in qs_nfes_avista:
                if nf_cancelada_operacional(nf) or not nf_autorizada_producao(nf):
                    continue
                if nf.id in nfe_ids_com_baixa_caixa:
                    continue
                if not nfe_venda_integralmente_a_vista(nf):
                    continue
                val_nf = _dec(nf.valor_total)
                if val_nf <= ZERO:
                    continue
                rec_nfe_vendas += val_nf
                rec_nfe_a_vista += val_nf
                _add_mensal(nf.data, 'receita_bruta', val_nf)
                num_exib = (nf.numero_nfe or nf.numero or '').strip() or f'NF-{nf.id}'
                cli_nome = nf.cliente.razao_social if (nf.cliente_id and nf.cliente) else 'Sem cliente'
                _registrar_drilldown(
                    drilldown,
                    drilldown_totais,
                    'RECEITA_BRUTA_VENDAS',
                    {
                        'origem': 'NFE_SAIDA_A_VISTA',
                        'id': nf.id,
                        'data': nf.data.isoformat(),
                        'documento': f'NF-e {num_exib}',
                        'contraparte': cli_nome,
                        'descricao': 'Venda integralmente à vista (NF-e Produção sem CR)',
                        'valor': _dec_str(val_nf),
                    },
                    limite_itens,
                )

    # Consolidação final da DRE
    receita_bruta_total = _dec(
        rec_nfe_vendas + rec_rep_comissao + rec_outras_brutas + rec_sem_classificacao,
    )
    deducoes_total = _dec(ded_tributos_nfe['total'] + ded_devolucoes + ded_outras)
    receita_liquida = _dec(receita_bruta_total - deducoes_total)

    custos_total = _dec(cmv_nfe + custos_diretos_cp)
    lucro_bruto = _dec(receita_liquida - custos_total)

    despesas_op_total = _dec(sum(desp_grupos.values(), ZERO))
    resultado_operacional = _dec(lucro_bruto - despesas_op_total + outras_receitas_op)

    receitas_financeiras_total = _dec(rec_financeira_titulos + rec_financeira_baixas)
    despesas_financeiras_total = _dec(desp_financeira_titulos + desp_financeira_baixas)
    resultado_financeiro = _dec(receitas_financeiras_total - despesas_financeiras_total)

    resultado_liquido = _dec(resultado_operacional + resultado_financeiro)
    nao_operacional_liquido = _dec(nao_operacional_rec - nao_operacional_desp)

    base_av = receita_liquida if receita_liquida > ZERO else receita_bruta_total

    def _av(v: Decimal) -> str:
        return _pct_str(abs(v), base_av)

    linhas_dre = [
        {
            'codigo': 'RECEITA_BRUTA',
            'label': '(+) Receita Bruta',
            'nivel': 0,
            'tipo': 'subtotal',
            'valor': _dec_str(receita_bruta_total),
            'av_pct': _pct_str(receita_bruta_total, receita_bruta_total) if receita_bruta_total > ZERO else '0.00',
            'drilldown_key': None,
        },
        {
            'codigo': 'RECEITA_BRUTA_VENDAS',
            'label': 'Vendas de produtos (NF-e Produção)',
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(rec_nfe_vendas),
            'av_pct': _av(rec_nfe_vendas),
            'drilldown_key': 'RECEITA_BRUTA_VENDAS',
        },
        {
            'codigo': 'RECEITA_BRUTA_COMISSOES',
            'label': 'Comissões de representação (REP_COMISSAO)',
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(rec_rep_comissao),
            'av_pct': _av(rec_rep_comissao),
            'drilldown_key': 'RECEITA_BRUTA_COMISSOES',
        },
        {
            'codigo': 'RECEITA_BRUTA_OUTRAS',
            'label': 'Outras receitas / receitas sem classificação DRE',
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(rec_outras_brutas + rec_sem_classificacao),
            'av_pct': _av(rec_outras_brutas + rec_sem_classificacao),
            'drilldown_key': 'RECEITA_BRUTA_OUTRAS',
        },
        {
            'codigo': 'DEDUCOES',
            'label': '(-) Deduções, Devoluções e Tributos sobre Vendas',
            'nivel': 0,
            'tipo': 'subtotal',
            'valor': _dec_str(-deducoes_total),
            'av_pct': _av(deducoes_total),
            'drilldown_key': None,
        },
        {
            'codigo': 'DEDUCOES_TRIBUTOS',
            'label': 'Tributos sobre vendas (ICMS, DIFAL, IPI, PIS, COFINS, IBS/CBS)',
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(-ded_tributos_nfe['total']),
            'av_pct': _av(ded_tributos_nfe['total']),
            'drilldown_key': 'DEDUCOES_TRIBUTOS',
        },
        {
            'codigo': 'DEDUCOES_DEVOLUCOES',
            'label': 'Devoluções de vendas / reembolsos a clientes',
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(-ded_devolucoes),
            'av_pct': _av(ded_devolucoes),
            'drilldown_key': 'DEDUCOES_DEVOLUCOES',
        },
        {
            'codigo': 'DEDUCOES_OUTRAS',
            'label': 'Outras deduções classificadas no financeiro',
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(-ded_outras),
            'av_pct': _av(ded_outras),
            'drilldown_key': 'DEDUCOES_OUTRAS',
        },
        {
            'codigo': 'RECEITA_LIQUIDA',
            'label': '(=) Receita Líquida',
            'nivel': 0,
            'tipo': 'total',
            'valor': _dec_str(receita_liquida),
            'av_pct': '100.00' if receita_liquida > ZERO else '0.00',
            'drilldown_key': None,
        },
        {
            'codigo': 'CUSTOS',
            'label': '(-) Custos das Mercadorias e Serviços (CMV / CSP)',
            'nivel': 0,
            'tipo': 'subtotal',
            'valor': _dec_str(-custos_total),
            'av_pct': _av(custos_total),
            'drilldown_key': None,
        },
        {
            'codigo': 'CMV',
            'label': 'CMV rastreável dos itens faturados (NF-e)',
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(-cmv_nfe),
            'av_pct': _av(cmv_nfe),
            'drilldown_key': 'CMV',
        },
        {
            'codigo': 'CUSTOS_DIRETOS',
            'label': 'Custos diretos classificados em Contas a Pagar',
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(-custos_diretos_cp),
            'av_pct': _av(custos_diretos_cp),
            'drilldown_key': 'CUSTOS_DIRETOS',
        },
        {
            'codigo': 'LUCRO_BRUTO',
            'label': '(=) Lucro Bruto',
            'nivel': 0,
            'tipo': 'total',
            'valor': _dec_str(lucro_bruto),
            'av_pct': _av(lucro_bruto),
            'drilldown_key': None,
        },
        {
            'codigo': 'DESPESAS_OPERACIONAIS',
            'label': '(-) Despesas Operacionais',
            'nivel': 0,
            'tipo': 'subtotal',
            'valor': _dec_str(-despesas_op_total),
            'av_pct': _av(despesas_op_total),
            'drilldown_key': None,
        },
        {
            'codigo': G.DESPESA_COMERCIAL,
            'label': GRUPO_DRE_LABELS[G.DESPESA_COMERCIAL],
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(-desp_grupos[G.DESPESA_COMERCIAL]),
            'av_pct': _av(desp_grupos[G.DESPESA_COMERCIAL]),
            'drilldown_key': G.DESPESA_COMERCIAL,
        },
        {
            'codigo': G.DESPESA_ADMINISTRATIVA,
            'label': GRUPO_DRE_LABELS[G.DESPESA_ADMINISTRATIVA],
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(-desp_grupos[G.DESPESA_ADMINISTRATIVA]),
            'av_pct': _av(desp_grupos[G.DESPESA_ADMINISTRATIVA]),
            'drilldown_key': G.DESPESA_ADMINISTRATIVA,
        },
        {
            'codigo': G.DESPESA_OPERACIONAL_LOGISTICA,
            'label': GRUPO_DRE_LABELS[G.DESPESA_OPERACIONAL_LOGISTICA],
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(-desp_grupos[G.DESPESA_OPERACIONAL_LOGISTICA]),
            'av_pct': _av(desp_grupos[G.DESPESA_OPERACIONAL_LOGISTICA]),
            'drilldown_key': G.DESPESA_OPERACIONAL_LOGISTICA,
        },
        {
            'codigo': G.OUTRAS_DESPESAS,
            'label': GRUPO_DRE_LABELS[G.OUTRAS_DESPESAS],
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(-desp_grupos[G.OUTRAS_DESPESAS]),
            'av_pct': _av(desp_grupos[G.OUTRAS_DESPESAS]),
            'drilldown_key': G.OUTRAS_DESPESAS,
        },
        {
            'codigo': 'DESPESA_SEM_CLASSIFICACAO',
            'label': 'Despesas sem classificação DRE',
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(-desp_grupos['SEM_CLASSIFICACAO']),
            'av_pct': _av(desp_grupos['SEM_CLASSIFICACAO']),
            'drilldown_key': 'DESPESA_SEM_CLASSIFICACAO',
        },
        {
            'codigo': 'OUTRAS_RECEITAS',
            'label': '(+) Outras Receitas Operacionais',
            'nivel': 0,
            'tipo': 'detalhe',
            'valor': _dec_str(outras_receitas_op),
            'av_pct': _av(outras_receitas_op),
            'drilldown_key': 'OUTRAS_RECEITAS',
        },
        {
            'codigo': 'RESULTADO_OPERACIONAL',
            'label': '(=) Resultado Operacional (EBIT Gerencial)',
            'nivel': 0,
            'tipo': 'total',
            'valor': _dec_str(resultado_operacional),
            'av_pct': _av(resultado_operacional),
            'drilldown_key': None,
        },
        {
            'codigo': 'RESULTADO_FINANCEIRO',
            'label': '(±) Resultado Financeiro',
            'nivel': 0,
            'tipo': 'subtotal',
            'valor': _dec_str(resultado_financeiro),
            'av_pct': _av(resultado_financeiro),
            'drilldown_key': None,
        },
        {
            'codigo': 'RECEITA_FINANCEIRA',
            'label': '(+) Receitas financeiras (juros/multas recebidos, descontos obtidos)',
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(receitas_financeiras_total),
            'av_pct': _av(receitas_financeiras_total),
            'drilldown_key': 'RECEITA_FINANCEIRA',
        },
        {
            'codigo': 'DESPESA_FINANCEIRA',
            'label': '(-) Despesas financeiras (juros/multas pagos, descontos concedidos, tarifas)',
            'nivel': 1,
            'tipo': 'detalhe',
            'valor': _dec_str(-despesas_financeiras_total),
            'av_pct': _av(despesas_financeiras_total),
            'drilldown_key': 'DESPESA_FINANCEIRA',
        },
        {
            'codigo': 'RESULTADO_LIQUIDO',
            'label': '(=) Resultado Líquido Gerencial',
            'nivel': 0,
            'tipo': 'resultado_final',
            'valor': _dec_str(resultado_liquido),
            'av_pct': _av(resultado_liquido),
            'drilldown_key': None,
        },
    ]

    evolucao_mensal = []
    for m in meses_chaves:
        mm = mensal[m]
        rb = _dec(mm['receita_bruta'])
        ded = _dec(mm['deducoes'])
        rl = _dec(rb - ded)
        cst = _dec(mm['custos'])
        lb = _dec(rl - cst)
        dop = _dec(mm['despesas_operacionais'])
        ore = _dec(mm['outras_receitas'])
        rop = _dec(lb - dop + ore)
        rfin = _dec(mm['resultado_financeiro'])
        rliq = _dec(rop + rfin)
        evolucao_mensal.append({
            'mes': m,
            'receita_bruta': _dec_str(rb),
            'deducoes': _dec_str(ded),
            'receita_liquida': _dec_str(rl),
            'custos': _dec_str(cst),
            'lucro_bruto': _dec_str(lb),
            'despesas_operacionais': _dec_str(dop),
            'resultado_operacional': _dec_str(rop),
            'resultado_financeiro': _dec_str(rfin),
            'resultado_liquido': _dec_str(rliq),
        })

    despesas_por_centro_custo = [
        {
            'centro_custo_id': r['centro_custo_id'],
            'centro_custo_nome': r['centro_custo_nome'],
            'valor': _dec_str(r['valor']),
            'quantidade': r['quantidade'],
            'participacao_pct': _pct_str(r['valor'], despesas_op_total),
        }
        for r in sorted(
            despesas_cc_map.values(),
            key=lambda x: (-x['valor'], x['centro_custo_nome']),
        )
    ]

    total_itens_cmv = cmv_itens_com_custo + cmv_itens_sem_custo
    cobertura_cmv_pct = (
        str((Decimal(cmv_itens_com_custo) / Decimal(total_itens_cmv) * Decimal('100')).quantize(Decimal('0.01')))
        if total_itens_cmv > 0
        else None
    )

    margem_bruta_pct = _pct_str(lucro_bruto, receita_liquida) if receita_liquida > ZERO else None
    margem_operacional_pct = _pct_str(resultado_operacional, receita_liquida) if receita_liquida > ZERO else None
    margem_liquida_pct = _pct_str(resultado_liquido, receita_liquida) if receita_liquida > ZERO else None

    return {
        'tipo': 'dre_gerencial',
        'regime': regime,
        'visao': visao,
        'periodo': {
            'label': periodo_label,
            'data_inicio': ini.isoformat(),
            'data_fim': fim.isoformat(),
        },
        'filtros': {
            'centro_custo': cc_raw or None,
            'empresa_id': empresa_id,
        },
        'nota_metodologica': (
            'DRE gerencial (não substitui escrituração contábil oficial). '
            'No regime competência, receitas de NF-e de produção autorizadas incluem vendas à vista '
            'e deduplicam automaticamente títulos de Contas a Receber vinculados às mesmas NF-e; '
            'tributos (incluindo IBS/CBS quando presentes) são lidos diretamente dos snapshots fiscais emitidos.'
        ),
        'cards': {
            'receita_bruta': _dec_str(receita_bruta_total),
            'deducoes': _dec_str(deducoes_total),
            'receita_liquida': _dec_str(receita_liquida),
            'custos_cmv': _dec_str(custos_total),
            'lucro_bruto': _dec_str(lucro_bruto),
            'despesas_operacionais': _dec_str(despesas_op_total),
            'resultado_operacional': _dec_str(resultado_operacional),
            'resultado_financeiro': _dec_str(resultado_financeiro),
            'resultado_liquido': _dec_str(resultado_liquido),
            'margem_bruta_pct': margem_bruta_pct,
            'margem_operacional_pct': margem_operacional_pct,
            'margem_liquida_pct': margem_liquida_pct,
        },
        'reconciliacao': {
            'vendas_nfe_a_vista': _dec_str(rec_nfe_a_vista),
            'titulos_nfe_reconciliados_sem_duplicidade': titulos_nfe_reconciliados,
            'pendencias_classificacao_dre': {
                'quantidade': qtd_titulos_sem_grupo_dre,
                'valor': _dec_str(valor_titulos_sem_grupo_dre),
            },
            'cmv_rastreabilidade': {
                'itens_com_custo': cmv_itens_com_custo,
                'itens_sem_custo': cmv_itens_sem_custo,
                'cobertura_pct': cobertura_cmv_pct,
            },
            'nao_operacional': {
                'receitas': _dec_str(nao_operacional_rec),
                'despesas': _dec_str(nao_operacional_desp),
                'liquido': _dec_str(nao_operacional_liquido),
            },
        },
        'tributos_sobre_vendas': {k: _dec_str(v) for k, v in ded_tributos_nfe.items()},
        'resultado_financeiro_detalhe': {k: _dec_str(v) for k, v in fin_detalhe.items()},
        'linhas': linhas_dre,
        'despesas_por_centro_custo': despesas_por_centro_custo,
        'evolucao_mensal': evolucao_mensal,
        'drilldown': {
            codigo: {
                'total': drilldown_totais[codigo],
                'truncado': drilldown_totais[codigo] > len(itens),
                'itens': itens,
            }
            for codigo, itens in drilldown.items()
        },
    }


def pdf_dre_gerencial(params, user=None) -> bytes:
    """Gera PDF da DRE Gerencial reutilizando o motor `apps.relatorios` (sem novas dependências)."""
    from apps.core.pdf.formatters import format_currency_br
    from apps.financeiro.relatorios_pdf import _empresa_contexto, _export, _pdf_filename, _usuario_nome
    from apps.relatorios.definitions import (
        ReportColumn,
        ReportData,
        ReportDefinition,
        ReportFilterLine,
        ReportMetric,
    )

    data = relatorio_dre_gerencial(params)
    empresa, _ = _empresa_contexto()
    cards = data['cards']

    rows = []
    for ln in data['linhas']:
        prefixo = '    ' if ln['nivel'] == 1 else ''
        rows.append({
            'descricao': f"{prefixo}{ln['label']}",
            'valor': format_currency_br(Decimal(str(ln['valor']))),
            'av_pct': f"{ln['av_pct']}%",
        })

    filtros_pdf = [
        ReportFilterLine('Regime', 'Competência' if data['regime'] == 'competencia' else 'Caixa'),
        ReportFilterLine('Visão', 'Anual' if data['visao'] == 'anual' else 'Mensal'),
    ]
    if data['filtros'].get('centro_custo'):
        filtros_pdf.append(ReportFilterLine('Centro de custo', str(data['filtros']['centro_custo'])))

    defn = ReportDefinition(
        module='financeiro',
        report_id='dre-gerencial',
        title='DRE Gerencial — Gestão de Resultado',
        company_name=empresa,
        period_label=data['periodo']['label'],
        filters=filtros_pdf,
        metrics=[
            ReportMetric('Receita Bruta', format_currency_br(Decimal(cards['receita_bruta']))),
            ReportMetric('Receita Líquida', format_currency_br(Decimal(cards['receita_liquida']))),
            ReportMetric('Lucro Bruto', format_currency_br(Decimal(cards['lucro_bruto']))),
            ReportMetric('Resultado Operacional', format_currency_br(Decimal(cards['resultado_operacional']))),
            ReportMetric('Resultado Líquido', format_currency_br(Decimal(cards['resultado_liquido']))),
        ],
        columns=[
            ReportColumn('descricao', 'Linha gerencial', width_mm=110),
            ReportColumn('valor', 'Valor (R$)', align='right', width_mm=38),
            ReportColumn('av_pct', 'AV %', align='right', width_mm=24),
        ],
        data=ReportData(rows=rows),
        filename=_pdf_filename('dre-gerencial'),
        generated_by=_usuario_nome(user),
        aviso_historico=data['nota_metodologica'],
    )
    return _export(defn)
