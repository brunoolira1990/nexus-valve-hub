"""Serviços gerenciais somente leitura — Financeiro / Gestão de Resultado (Etapa 1).

Inclui:
- Aging de Contas a Receber e Contas a Pagar (faixas configuráveis, PMR/PMP,
  segregação venda própria vs. REP_COMISSAO).
- Análise consolidada por Centro de Custo (regimes competência, vencimento e caixa),
  com agrupamento explícito para lançamentos sem centro de custo e sem N+1.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any

from django.db.models import Count, Q, QuerySet, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.financeiro.constants import TipoMovimentoFinanceiro
from apps.financeiro.filtragem import _parse_date, param_flag, resolver_periodo
from apps.financeiro.models import BaixaFinanceira, CategoriaFinanceira, TituloFinanceiro
from apps.financeiro.services.rateio import (
    fatia_corresponde_classificacao,
    fatias_rateio,
    prefetch_rateios,
    prefetch_rateios_titulo,
)
from apps.financeiro.status import CENTAVO

ZERO = Decimal('0.00')
CORTES_AGING_PADRAO = (30, 60, 90)
GRUPO_DRE_LABELS = dict(CategoriaFinanceira.GrupoDRE.choices)
SEM_CLASSIFICACAO_TOKENS = frozenset({'SEM_CLASSIFICACAO', 'SEM_GRUPO', 'VAZIO', 'NONE'})
SEM_CENTRO_TOKENS = frozenset({'SEM_CENTRO', 'SEM_CENTRO_CUSTO', 'VAZIO', 'NONE'})


def _hoje() -> date:
    return timezone.localdate()


def _dec(v: Decimal | None) -> Decimal:
    return (v or ZERO).quantize(Decimal('0.01'))


def _dec_str(v: Decimal | None) -> str:
    return str(_dec(v))


def _pct_str(parte: Decimal, total: Decimal) -> str:
    if total <= ZERO:
        return '0.00'
    return str(((parte / total) * Decimal('100')).quantize(Decimal('0.01')))


def _parse_int(value: Any) -> int | None:
    if value in (None, ''):
        return None
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _parse_limite(value: Any, *, padrao: int = 100, maximo: int = 500) -> int:
    n = _parse_int(value)
    if n is None or n <= 0:
        return padrao
    return min(n, maximo)


def _parse_cortes_aging(raw: str | None) -> tuple[int, ...]:
    if not raw or not str(raw).strip():
        return CORTES_AGING_PADRAO
    valores: list[int] = []
    for parte in str(raw).split(','):
        n = _parse_int(parte)
        if n is not None and n > 0:
            valores.append(n)
    unicos = sorted(set(valores))
    return tuple(unicos) if unicos else CORTES_AGING_PADRAO


def _construir_definicoes_faixas_vencido(cortes: tuple[int, ...]) -> list[dict[str, Any]]:
    faixas: list[dict[str, Any]] = []
    anterior = 0
    for limite in cortes:
        inicio = anterior + 1
        faixas.append({
            'codigo': f'VENCIDO_{inicio}_{limite}',
            'label': f'Vencido {inicio} a {limite} dias',
            'tipo_faixa': 'vencido',
            'dias_min': inicio,
            'dias_max': limite,
        })
        anterior = limite
    faixas.append({
        'codigo': f'VENCIDO_ACIMA_{anterior}',
        'label': f'Vencido acima de {anterior} dias',
        'tipo_faixa': 'vencido',
        'dias_min': anterior + 1,
        'dias_max': None,
    })
    return faixas


def _construir_definicoes_faixas_a_vencer(cortes: tuple[int, ...]) -> list[dict[str, Any]]:
    faixas: list[dict[str, Any]] = []
    anterior = -1
    for limite in cortes:
        inicio = 0 if anterior < 0 else anterior + 1
        faixas.append({
            'codigo': f'A_VENCER_{inicio}_{limite}',
            'label': f'A vencer {inicio} a {limite} dias',
            'tipo_faixa': 'a_vencer',
            'dias_min': inicio,
            'dias_max': limite,
        })
        anterior = limite
    faixas.append({
        'codigo': f'A_VENCER_ACIMA_{anterior}',
        'label': f'A vencer acima de {anterior} dias',
        'tipo_faixa': 'a_vencer',
        'dias_min': anterior + 1,
        'dias_max': None,
    })
    return faixas


def _classificar_faixa(dias: int, definicoes: list[dict[str, Any]]) -> dict[str, Any]:
    for faixa in definicoes:
        d_min = faixa['dias_min']
        d_max = faixa['dias_max']
        if dias >= d_min and (d_max is None or dias <= d_max):
            return faixa
    return definicoes[-1]


def _segmento_titulo(origem_tipo: str | None) -> str:
    if origem_tipo == TituloFinanceiro.OrigemTipo.REP_COMISSAO:
        return 'REP_COMISSAO'
    return 'VENDA_PROPRIA'


def _label_segmento(codigo: str) -> str:
    if codigo == 'REP_COMISSAO':
        return 'Comissão de Representação'
    return 'Venda própria / Operação geral'


def _contraparte_nome(titulo: TituloFinanceiro) -> str:
    if titulo.tipo == TituloFinanceiro.Tipo.RECEBER:
        if titulo.cliente_id and titulo.cliente:
            return titulo.cliente.razao_social
        return (titulo.descricao or '').strip() or 'Sem cliente'
    if titulo.fornecedor_id and titulo.fornecedor:
        return titulo.fornecedor.razao_social
    return (titulo.descricao or '').strip() or 'Sem fornecedor'


def _aplicar_filtros_comuns_titulo(qs: QuerySet, params, *, prefixo: str = '') -> QuerySet:
    """Aplica filtros comuns de classificação/contraparte a queryset de Titulo ou Baixa."""
    p = f'{prefixo}__' if prefixo else ''

    segmento = (params.get('segmento') or 'TODOS').strip().upper()
    if segmento == 'REP_COMISSAO':
        qs = qs.filter(**{f'{p}origem_tipo': TituloFinanceiro.OrigemTipo.REP_COMISSAO})
    elif segmento == 'VENDA_PROPRIA':
        qs = qs.exclude(**{f'{p}origem_tipo': TituloFinanceiro.OrigemTipo.REP_COMISSAO})

    cc_raw = (params.get('centro_custo') or params.get('centro_custo_id') or '').strip()
    if cc_raw:
        if cc_raw.upper() in SEM_CENTRO_TOKENS:
            qs = qs.filter(
                Q(**{f'{p}rateios__centro_custo__isnull': True, f'{p}centro_custo__isnull': True})
            ).distinct()
        else:
            cc_id = _parse_int(cc_raw)
            if cc_id is not None:
                qs = qs.filter(
                    Q(**{f'{p}rateios__centro_custo_id': cc_id})
                    | Q(**{f'{p}rateios__centro_custo__isnull': True, f'{p}centro_custo_id': cc_id})
                ).distinct()

    cat_id = _parse_int(params.get('categoria') or params.get('categoria_id'))
    if cat_id is not None:
        qs = qs.filter(
            Q(**{f'{p}rateios__categoria_id': cat_id})
            | Q(**{f'{p}rateios__categoria__isnull': True, f'{p}categoria_id': cat_id})
        ).distinct()

    cli_id = _parse_int(params.get('cliente') or params.get('cliente_id'))
    if cli_id is not None:
        qs = qs.filter(**{f'{p}cliente_id': cli_id})

    forn_id = _parse_int(params.get('fornecedor') or params.get('fornecedor_id'))
    if forn_id is not None:
        qs = qs.filter(**{f'{p}fornecedor_id': forn_id})

    grupo_dre = (params.get('grupo_dre') or '').strip().upper()
    if grupo_dre:
        if grupo_dre in SEM_CLASSIFICACAO_TOKENS:
            qs = qs.filter(
                Q(**{f'{p}rateios__categoria__isnull': True, f'{p}categoria__isnull': True})
                | Q(**{f'{p}rateios__categoria__grupo_dre__isnull': True})
                | Q(**{f'{p}rateios__categoria__grupo_dre': ''})
                | Q(
                    **{
                        f'{p}rateios__categoria__isnull': True,
                        f'{p}categoria__grupo_dre__isnull': True,
                    }
                )
                | Q(**{f'{p}rateios__categoria__isnull': True, f'{p}categoria__grupo_dre': ''}),
            ).distinct()
        else:
            qs = qs.filter(
                Q(**{f'{p}rateios__categoria__grupo_dre': grupo_dre})
                | Q(
                    **{
                        f'{p}rateios__categoria__isnull': True,
                        f'{p}categoria__grupo_dre': grupo_dre,
                    }
                )
            ).distinct()

    return qs


def _fatias_filtradas(titulo, valor, params) -> list[dict[str, Any]]:
    """Fatias do título que correspondem aos filtros de classificação."""
    cc_raw = (params.get('centro_custo') or params.get('centro_custo_id') or '').strip()
    kwargs: dict[str, Any] = {
        'categoria_id': _parse_int(params.get('categoria') or params.get('categoria_id')),
        'grupo_dre': (params.get('grupo_dre') or '').strip().upper() or None,
    }
    if cc_raw:
        kwargs['centro_custo_id'] = None if cc_raw.upper() in SEM_CENTRO_TOKENS else _parse_int(cc_raw)
    return [
        fatia
        for fatia in fatias_rateio(titulo, valor)
        if fatia_corresponde_classificacao(fatia, **kwargs)
    ]


def _inicializar_acumulador_aging(
    faixas_vencido: list[dict[str, Any]],
    faixas_a_vencer: list[dict[str, Any]],
) -> dict[str, Any]:
    faixas_map: dict[str, dict[str, Any]] = {
        'A_VENCER': {
            'codigo': 'A_VENCER',
            'label': 'A vencer',
            'tipo_faixa': 'a_vencer',
            'dias_min': None,
            'dias_max': 0,
            'quantidade': 0,
            'valor': ZERO,
        },
    }
    for f in faixas_vencido:
        faixas_map[f['codigo']] = {
            **f,
            'quantidade': 0,
            'valor': ZERO,
        }
    a_vencer_map: dict[str, dict[str, Any]] = {
        f['codigo']: {**f, 'quantidade': 0, 'valor': ZERO}
        for f in faixas_a_vencer
    }
    return {
        'total_em_aberto': ZERO,
        'total_vencido': ZERO,
        'total_a_vencer': ZERO,
        'quantidade_abertos': 0,
        'quantidade_vencidos': 0,
        'quantidade_a_vencer': 0,
        'soma_dias_vencido_ponderada': ZERO,
        'faixas_map': faixas_map,
        'a_vencer_map': a_vencer_map,
    }


def _registrar_em_acumulador(
    acc: dict[str, Any],
    *,
    valor: Decimal,
    dias_atraso: int,
    faixas_vencido: list[dict[str, Any]],
    faixas_a_vencer: list[dict[str, Any]],
) -> tuple[str, str]:
    acc['total_em_aberto'] += valor
    acc['quantidade_abertos'] += 1
    if dias_atraso > 0:
        acc['total_vencido'] += valor
        acc['quantidade_vencidos'] += 1
        acc['soma_dias_vencido_ponderada'] += Decimal(dias_atraso) * valor
        faixa = _classificar_faixa(dias_atraso, faixas_vencido)
        bucket = acc['faixas_map'][faixa['codigo']]
        bucket['quantidade'] += 1
        bucket['valor'] += valor
        return faixa['codigo'], faixa['label']

    acc['total_a_vencer'] += valor
    acc['quantidade_a_vencer'] += 1
    bucket_av = acc['faixas_map']['A_VENCER']
    bucket_av['quantidade'] += 1
    bucket_av['valor'] += valor
    dias_para_vencer = abs(dias_atraso)
    faixa_av = _classificar_faixa(dias_para_vencer, faixas_a_vencer)
    sub_av = acc['a_vencer_map'][faixa_av['codigo']]
    sub_av['quantidade'] += 1
    sub_av['valor'] += valor
    return 'A_VENCER', 'A vencer'


def _serializar_acumulador(acc: dict[str, Any]) -> dict[str, Any]:
    total_aberto = _dec(acc['total_em_aberto'])
    total_vencido = _dec(acc['total_vencido'])
    total_a_vencer = _dec(acc['total_a_vencer'])
    atraso_medio = None
    if total_vencido > ZERO:
        atraso_medio = float(
            (acc['soma_dias_vencido_ponderada'] / total_vencido).quantize(Decimal('0.1')),
        )

    faixas = [
        {
            'codigo': f['codigo'],
            'label': f['label'],
            'tipo_faixa': f['tipo_faixa'],
            'dias_min': f['dias_min'],
            'dias_max': f['dias_max'],
            'quantidade': f['quantidade'],
            'valor': _dec_str(f['valor']),
            'percentual': _pct_str(f['valor'], total_aberto),
        }
        for f in acc['faixas_map'].values()
    ]
    a_vencer_faixas = [
        {
            'codigo': f['codigo'],
            'label': f['label'],
            'tipo_faixa': f['tipo_faixa'],
            'dias_min': f['dias_min'],
            'dias_max': f['dias_max'],
            'quantidade': f['quantidade'],
            'valor': _dec_str(f['valor']),
            'percentual': _pct_str(f['valor'], total_a_vencer),
        }
        for f in acc['a_vencer_map'].values()
    ]
    return {
        'total_em_aberto': _dec_str(total_aberto),
        'total_vencido': _dec_str(total_vencido),
        'total_a_vencer': _dec_str(total_a_vencer),
        'quantidade_abertos': acc['quantidade_abertos'],
        'quantidade_vencidos': acc['quantidade_vencidos'],
        'quantidade_a_vencer': acc['quantidade_a_vencer'],
        'percentual_vencido': _pct_str(total_vencido, total_aberto),
        'atraso_medio_vencidos_dias': atraso_medio,
        'faixas': faixas,
        'a_vencer_faixas': a_vencer_faixas,
    }


def _calcular_prazo_medio(soma_ponderada: Decimal, total_valor: Decimal) -> float | None:
    if total_valor <= ZERO:
        return None
    return float((soma_ponderada / total_valor).quantize(Decimal('0.1')))


def relatorio_aging_cr_cp(params) -> dict[str, Any]:
    """Aging de Contas a Receber e Contas a Pagar + PMR/PMP sem N+1."""
    data_base = _parse_date(params.get('data_base')) or _hoje()
    tipo_param = (params.get('tipo') or 'AMBOS').strip().upper()
    if tipo_param not in ('RECEBER', 'PAGAR', 'AMBOS'):
        tipo_param = 'AMBOS'
    segmento_param = (params.get('segmento') or 'TODOS').strip().upper()
    if segmento_param not in ('TODOS', 'VENDA_PROPRIA', 'REP_COMISSAO'):
        segmento_param = 'TODOS'
    cortes = _parse_cortes_aging(params.get('cortes'))
    limite_titulos = _parse_limite(params.get('limite_titulos'), padrao=100, maximo=500)

    faixas_vencido = _construir_definicoes_faixas_vencido(cortes)
    faixas_a_vencer = _construir_definicoes_faixas_a_vencer(cortes)

    # Query 1: todos os títulos em aberto filtrados com select_related (sem N+1)
    qs_abertos = (
        TituloFinanceiro.objects.filter(
            cancelado=False,
            valor_aberto__gt=CENTAVO,
        )
        .exclude(status=TituloFinanceiro.Status.CANCELADO)
        .select_related('cliente', 'fornecedor', 'categoria', 'centro_custo')
        .prefetch_related(prefetch_rateios())
        .only(
            'id',
            'tipo',
            'numero',
            'descricao',
            'origem_tipo',
            'origem_numero',
            'data_emissao',
            'data_vencimento',
            'valor_original',
            'valor_aberto',
            'status',
            'cliente_id',
            'cliente__razao_social',
            'fornecedor_id',
            'fornecedor__razao_social',
            'categoria_id',
            'categoria__nome',
            'categoria__grupo_dre',
            'centro_custo_id',
            'centro_custo__nome',
        )
    )
    if tipo_param in ('RECEBER', 'PAGAR'):
        qs_abertos = qs_abertos.filter(tipo=tipo_param)
    qs_abertos = _aplicar_filtros_comuns_titulo(qs_abertos, params)

    acc_lados = {
        'RECEBER': _inicializar_acumulador_aging(faixas_vencido, faixas_a_vencer),
        'PAGAR': _inicializar_acumulador_aging(faixas_vencido, faixas_a_vencer),
    }
    acc_segmentos_receber = {
        'VENDA_PROPRIA': _inicializar_acumulador_aging(faixas_vencido, faixas_a_vencer),
        'REP_COMISSAO': _inicializar_acumulador_aging(faixas_vencido, faixas_a_vencer),
    }
    acc_segmentos_pagar = {
        'VENDA_PROPRIA': _inicializar_acumulador_aging(faixas_vencido, faixas_a_vencer),
        'REP_COMISSAO': _inicializar_acumulador_aging(faixas_vencido, faixas_a_vencer),
    }
    contrapartes: dict[tuple[str, int | None, str], dict[str, Any]] = {}
    titulos_abertos_raw: list[dict[str, Any]] = []

    for t in qs_abertos:
        fatias_aberto = _fatias_filtradas(t, t.valor_aberto, params)
        if not fatias_aberto:
            continue
        valor_aberto = _dec(sum((f['valor'] for f in fatias_aberto), ZERO))
        fatias_original = _fatias_filtradas(t, t.valor_original, params)
        valor_original_filtrado = _dec(sum((f['valor'] for f in fatias_original), ZERO))
        dias_atraso = (data_base - t.data_vencimento).days
        seg = _segmento_titulo(t.origem_tipo)

        faixa_codigo, faixa_label = _registrar_em_acumulador(
            acc_lados[t.tipo],
            valor=valor_aberto,
            dias_atraso=dias_atraso,
            faixas_vencido=faixas_vencido,
            faixas_a_vencer=faixas_a_vencer,
        )
        if t.tipo == TituloFinanceiro.Tipo.RECEBER:
            _registrar_em_acumulador(
                acc_segmentos_receber[seg],
                valor=valor_aberto,
                dias_atraso=dias_atraso,
                faixas_vencido=faixas_vencido,
                faixas_a_vencer=faixas_a_vencer,
            )
            cp_id = t.cliente_id
        else:
            _registrar_em_acumulador(
                acc_segmentos_pagar[seg],
                valor=valor_aberto,
                dias_atraso=dias_atraso,
                faixas_vencido=faixas_vencido,
                faixas_a_vencer=faixas_a_vencer,
            )
            cp_id = t.fornecedor_id

        cp_nome = _contraparte_nome(t)
        cp_key = (t.tipo, cp_id, cp_nome)
        cp_row = contrapartes.get(cp_key)
        if cp_row is None:
            cp_row = {
                'tipo': t.tipo,
                'contraparte_id': cp_id,
                'contraparte_nome': cp_nome,
                'total_em_aberto': ZERO,
                'total_vencido': ZERO,
                'total_a_vencer': ZERO,
                'quantidade_abertos': 0,
                'quantidade_vencidos': 0,
                'maior_atraso_dias': 0,
            }
            contrapartes[cp_key] = cp_row
        cp_row['total_em_aberto'] += valor_aberto
        cp_row['quantidade_abertos'] += 1
        if dias_atraso > 0:
            cp_row['total_vencido'] += valor_aberto
            cp_row['quantidade_vencidos'] += 1
            if dias_atraso > cp_row['maior_atraso_dias']:
                cp_row['maior_atraso_dias'] = dias_atraso
        else:
            cp_row['total_a_vencer'] += valor_aberto

        grupos_fatias = {f['grupo_dre'] for f in fatias_aberto}
        grupo_dre = grupos_fatias.pop() if len(grupos_fatias) == 1 else None
        categorias_fatias = {f['categoria_nome'] for f in fatias_aberto if f['categoria_nome']}
        categoria_nome = (
            categorias_fatias.pop()
            if len(categorias_fatias) == 1
            else ('Rateado' if categorias_fatias else None)
        )
        centros_fatias = {
            (f['centro_custo_id'], f['centro_custo_nome']) for f in fatias_aberto
        }
        centro_id_detalhe, centro_nome_detalhe = (
            next(iter(centros_fatias)) if len(centros_fatias) == 1 else (None, 'Rateado')
        )
        titulos_abertos_raw.append({
            'id': t.id,
            'tipo': t.tipo,
            'numero': (t.numero or '').strip() or '—',
            'contraparte_id': cp_id,
            'contraparte_nome': cp_nome,
            'origem_tipo': t.origem_tipo,
            'segmento': seg,
            'segmento_label': _label_segmento(seg),
            'data_emissao': t.data_emissao.isoformat(),
            'data_vencimento': t.data_vencimento.isoformat(),
            'dias_atraso': dias_atraso,
            'vencido': dias_atraso > 0,
            'faixa_codigo': faixa_codigo,
            'faixa_label': faixa_label,
            'valor_original': _dec_str(valor_original_filtrado),
            'valor_aberto': _dec_str(valor_aberto),
            'valor_aberto_num': valor_aberto,
            'categoria_nome': categoria_nome,
            'grupo_dre': grupo_dre,
            'grupo_dre_label': GRUPO_DRE_LABELS.get(grupo_dre) if grupo_dre else None,
            'centro_custo_id': centro_id_detalhe,
            'centro_custo_nome': centro_nome_detalhe,
        })

    titulos_abertos_raw.sort(
        key=lambda item: (-item['dias_atraso'], -item['valor_aberto_num'], item['id']),
    )
    total_titulos_listados = len(titulos_abertos_raw)
    titulos_abertos = [
        {k: v for k, v in item.items() if k != 'valor_aberto_num'}
        for item in titulos_abertos_raw[:limite_titulos]
    ]

    top_contrapartes_receber = sorted(
        (r for r in contrapartes.values() if r['tipo'] == TituloFinanceiro.Tipo.RECEBER),
        key=lambda r: (-r['total_vencido'], -r['total_em_aberto'], r['contraparte_nome']),
    )[:10]
    top_contrapartes_pagar = sorted(
        (r for r in contrapartes.values() if r['tipo'] == TituloFinanceiro.Tipo.PAGAR),
        key=lambda r: (-r['total_vencido'], -r['total_em_aberto'], r['contraparte_nome']),
    )[:10]

    def _fmt_cp(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {
                'contraparte_id': r['contraparte_id'],
                'contraparte_nome': r['contraparte_nome'],
                'total_em_aberto': _dec_str(r['total_em_aberto']),
                'total_vencido': _dec_str(r['total_vencido']),
                'total_a_vencer': _dec_str(r['total_a_vencer']),
                'quantidade_abertos': r['quantidade_abertos'],
                'quantidade_vencidos': r['quantidade_vencidos'],
                'maior_atraso_dias': r['maior_atraso_dias'],
            }
            for r in rows
        ]

    # Query 2: baixas reais não estornadas para PMR / PMP (sem N+1)
    qs_baixas = (
        BaixaFinanceira.objects.filter(
            estornada=False,
            titulo__cancelado=False,
        )
        .exclude(tipo_movimento__in=TipoMovimentoFinanceiro.SEM_MOVIMENTACAO_CAIXA)
    )
    if tipo_param in ('RECEBER', 'PAGAR'):
        qs_baixas = qs_baixas.filter(titulo__tipo=tipo_param)
    qs_baixas = _aplicar_filtros_comuns_titulo(qs_baixas, params, prefixo='titulo')

    pm_ini = _parse_date(params.get('data_inicio') or params.get('baixa_de'))
    pm_fim = _parse_date(params.get('data_fim') or params.get('baixa_ate'))
    if pm_ini:
        qs_baixas = qs_baixas.filter(data_baixa__gte=pm_ini)
    if pm_fim:
        qs_baixas = qs_baixas.filter(data_baixa__lte=pm_fim)

    pmr_soma = ZERO
    pmr_valor = ZERO
    pmr_qtd = 0
    pmr_vp_soma = ZERO
    pmr_vp_valor = ZERO
    pmr_vp_qtd = 0
    pmr_rep_soma = ZERO
    pmr_rep_valor = ZERO
    pmr_rep_qtd = 0
    pmp_soma = ZERO
    pmp_valor = ZERO
    pmp_qtd = 0

    qs_baixas = qs_baixas.select_related('titulo', 'titulo__categoria', 'titulo__centro_custo').prefetch_related(
        prefetch_rateios_titulo()
    )
    for baixa in qs_baixas:
        b_tipo = baixa.titulo.tipo
        b_origem = baixa.titulo.origem_tipo
        data_emissao = baixa.titulo.data_emissao
        data_baixa = baixa.data_baixa
        fatias_baixa = _fatias_filtradas(baixa.titulo, baixa.valor, params)
        v = _dec(sum((f['valor'] for f in fatias_baixa), ZERO))
        if v <= ZERO or not data_emissao or not data_baixa:
            continue
        dias = max((data_baixa - data_emissao).days, 0)
        ponderado = Decimal(dias) * v
        if b_tipo == TituloFinanceiro.Tipo.RECEBER:
            pmr_soma += ponderado
            pmr_valor += v
            pmr_qtd += 1
            if _segmento_titulo(b_origem) == 'REP_COMISSAO':
                pmr_rep_soma += ponderado
                pmr_rep_valor += v
                pmr_rep_qtd += 1
            else:
                pmr_vp_soma += ponderado
                pmr_vp_valor += v
                pmr_vp_qtd += 1
        elif b_tipo == TituloFinanceiro.Tipo.PAGAR:
            pmp_soma += ponderado
            pmp_valor += v
            pmp_qtd += 1

    pmr_dias = _calcular_prazo_medio(pmr_soma, pmr_valor)
    pmr_vp_dias = _calcular_prazo_medio(pmr_vp_soma, pmr_vp_valor)
    pmr_rep_dias = _calcular_prazo_medio(pmr_rep_soma, pmr_rep_valor)
    pmp_dias = _calcular_prazo_medio(pmp_soma, pmp_valor)
    ciclo_financeiro_dias = (
        round(pmr_dias - pmp_dias, 1)
        if pmr_dias is not None and pmp_dias is not None
        else None
    )

    receber_serializado = _serializar_acumulador(acc_lados['RECEBER'])
    receber_serializado['por_segmento'] = {
        'venda_propria': {
            'codigo': 'VENDA_PROPRIA',
            'label': _label_segmento('VENDA_PROPRIA'),
            **_serializar_acumulador(acc_segmentos_receber['VENDA_PROPRIA']),
        },
        'rep_comissao': {
            'codigo': 'REP_COMISSAO',
            'label': _label_segmento('REP_COMISSAO'),
            **_serializar_acumulador(acc_segmentos_receber['REP_COMISSAO']),
        },
    }
    receber_serializado['top_contrapartes'] = _fmt_cp(top_contrapartes_receber)

    pagar_serializado = _serializar_acumulador(acc_lados['PAGAR'])
    pagar_serializado['por_segmento'] = {
        'venda_propria': {
            'codigo': 'VENDA_PROPRIA',
            'label': _label_segmento('VENDA_PROPRIA'),
            **_serializar_acumulador(acc_segmentos_pagar['VENDA_PROPRIA']),
        },
        'rep_comissao': {
            'codigo': 'REP_COMISSAO',
            'label': _label_segmento('REP_COMISSAO'),
            **_serializar_acumulador(acc_segmentos_pagar['REP_COMISSAO']),
        },
    }
    pagar_serializado['top_contrapartes'] = _fmt_cp(top_contrapartes_pagar)

    saldo_liquido_aberto = _dec(
        acc_lados['RECEBER']['total_em_aberto'] - acc_lados['PAGAR']['total_em_aberto'],
    )

    return {
        'tipo': 'aging_cr_cp',
        'data_base': data_base.isoformat(),
        'filtros': {
            'tipo': tipo_param,
            'segmento': segmento_param,
            'cortes_dias': list(cortes),
            'data_inicio_pm': pm_ini.isoformat() if pm_ini else None,
            'data_fim_pm': pm_fim.isoformat() if pm_fim else None,
        },
        'indicadores': {
            'pmr_dias': pmr_dias,
            'pmr_venda_propria_dias': pmr_vp_dias,
            'pmr_rep_comissao_dias': pmr_rep_dias,
            'pmp_dias': pmp_dias,
            'ciclo_financeiro_dias': ciclo_financeiro_dias,
            'base_baixas_pmr': pmr_qtd,
            'base_baixas_pmr_venda_propria': pmr_vp_qtd,
            'base_baixas_pmr_rep_comissao': pmr_rep_qtd,
            'valor_base_pmr': _dec_str(pmr_valor),
            'base_baixas_pmp': pmp_qtd,
            'valor_base_pmp': _dec_str(pmp_valor),
            'saldo_liquido_em_aberto': _dec_str(saldo_liquido_aberto),
        },
        'receber': receber_serializado,
        'pagar': pagar_serializado,
        'total_titulos_abertos': total_titulos_listados,
        'titulos_truncados': total_titulos_listados > limite_titulos,
        'titulos': titulos_abertos,
    }


def _resolver_janela_centros_custo(params) -> tuple[str, date | None, date | None]:
    periodo_raw = (params.get('periodo') or '').strip().lower()
    di_raw = params.get('data_inicio')
    df_raw = params.get('data_fim')
    if periodo_raw == 'todos':
        return 'todos', None, None
    if not periodo_raw and (di_raw or df_raw):
        periodo_raw = 'personalizado'
    if not periodo_raw:
        periodo_raw = 'mes'
    ini, fim = resolver_periodo(periodo_raw, data_inicio=di_raw, data_fim=df_raw)
    return periodo_raw, ini, fim


def relatorio_centros_custo(params) -> dict[str, Any]:
    """Consolidação gerencial por Centro de Custo nos regimes competência, vencimento ou caixa, sem N+1."""
    regime = (params.get('regime') or 'competencia').strip().lower()
    if regime not in ('competencia', 'vencimento', 'caixa'):
        regime = 'competencia'

    tipo_param = (params.get('tipo') or 'AMBOS').strip().upper()
    if tipo_param not in ('RECEBER', 'PAGAR', 'AMBOS'):
        tipo_param = 'AMBOS'

    incluir_sem_centro = True
    if 'incluir_sem_centro' in params:
        incluir_sem_centro = param_flag(params, 'incluir_sem_centro')

    periodo_codigo, data_ini, data_fim = _resolver_janela_centros_custo(params)
    limite_itens = _parse_limite(params.get('limite_itens'), padrao=100, maximo=500)

    grupos: dict[int | None, dict[str, Any]] = {}

    def _obter_grupo(cc_id: int | None, cc_nome: str | None) -> dict[str, Any]:
        g = grupos.get(cc_id)
        if g is None:
            g = {
                'centro_custo_id': cc_id,
                'centro_custo_nome': cc_nome if cc_id is not None else 'Sem centro de custo',
                'sem_centro_custo': cc_id is None,
                'receitas': ZERO,
                'despesas': ZERO,
                'em_aberto_receber': ZERO,
                'em_aberto_pagar': ZERO,
                'realizado_receitas': ZERO,
                'realizado_despesas': ZERO,
                'qtd_titulos': 0,
                'qtd_baixas': 0,
                'titulos_ids': set(),
                'grupos_dre': defaultdict(lambda: {'receitas': ZERO, 'despesas': ZERO, 'quantidade': 0}),
            }
            grupos[cc_id] = g
        return g

    titulos_detalhe: list[dict[str, Any]] = []
    baixas_detalhe: list[dict[str, Any]] = []
    total_itens_vinculados = 0

    if regime in ('competencia', 'vencimento'):
        qs_titulos = (
            TituloFinanceiro.objects.filter(cancelado=False)
            .exclude(status=TituloFinanceiro.Status.CANCELADO)
            .select_related('centro_custo', 'categoria', 'cliente', 'fornecedor')
            .prefetch_related(prefetch_rateios())
        )
        if tipo_param in ('RECEBER', 'PAGAR'):
            qs_titulos = qs_titulos.filter(tipo=tipo_param)
        qs_titulos = _aplicar_filtros_comuns_titulo(qs_titulos, params)

        if regime == 'competencia':
            qs_titulos = qs_titulos.annotate(
                data_ref=Coalesce('competencia', 'data_emissao'),
            )
            if data_ini:
                qs_titulos = qs_titulos.filter(data_ref__gte=data_ini)
            if data_fim:
                qs_titulos = qs_titulos.filter(data_ref__lte=data_fim)
            qs_titulos = qs_titulos.order_by('-data_ref', '-id')
        else:
            if data_ini:
                qs_titulos = qs_titulos.filter(data_vencimento__gte=data_ini)
            if data_fim:
                qs_titulos = qs_titulos.filter(data_vencimento__lte=data_fim)
            qs_titulos = qs_titulos.order_by('data_vencimento', '-id')

        # Query 1: títulos filtrados; cada título é expandido nas fatias do rateio.
        for t in qs_titulos:
            fatias_original = _fatias_filtradas(t, t.valor_original, params)
            fatias_aberto = _fatias_filtradas(t, t.valor_aberto, params)
            aberto_por_ordem = {f['ordem']: f['valor'] for f in fatias_aberto}
            fatias_validas = [
                f for f in fatias_original if incluir_sem_centro or f['centro_custo_id'] is not None
            ]
            if not fatias_validas:
                continue
            total_itens_vinculados += 1
            centros_titulo: set[int | None] = set()
            for fatia in fatias_validas:
                cc_id = fatia['centro_custo_id']
                cc_nome = fatia['centro_custo_nome']
                g = _obter_grupo(cc_id, cc_nome)
                if cc_id not in centros_titulo:
                    g['qtd_titulos'] += 1
                    centros_titulo.add(cc_id)
                valor = _dec(fatia['valor'])
                aberto = _dec(aberto_por_ordem.get(fatia['ordem'], ZERO))
                grupo_dre = fatia['grupo_dre'] or 'SEM_CLASSIFICACAO'
                if t.tipo == TituloFinanceiro.Tipo.RECEBER:
                    g['receitas'] += valor
                    g['em_aberto_receber'] += aberto
                    g['grupos_dre'][grupo_dre]['receitas'] += valor
                else:
                    g['despesas'] += valor
                    g['em_aberto_pagar'] += aberto
                    g['grupos_dre'][grupo_dre]['despesas'] += valor
                g['grupos_dre'][grupo_dre]['quantidade'] += 1

                if len(titulos_detalhe) < limite_itens:
                    data_ref_val = (
                        (t.competencia or t.data_emissao)
                        if regime == 'competencia'
                        else t.data_vencimento
                    )
                    titulos_detalhe.append({
                        'id': t.id,
                        'tipo': t.tipo,
                        'numero': (t.numero or '').strip() or '—',
                        'contraparte_nome': _contraparte_nome(t),
                        'origem_tipo': t.origem_tipo,
                        'data_referencia': data_ref_val.isoformat() if data_ref_val else None,
                        'data_emissao': t.data_emissao.isoformat(),
                        'data_vencimento': t.data_vencimento.isoformat(),
                        'competencia': t.competencia.isoformat() if t.competencia else None,
                        'valor_original': _dec_str(valor),
                        'valor_aberto': _dec_str(aberto),
                        'valor_baixado': _dec_str(max(valor - aberto, ZERO)),
                        'status': t.status,
                        'categoria_nome': fatia['categoria_nome'],
                        'grupo_dre': grupo_dre if grupo_dre != 'SEM_CLASSIFICACAO' else None,
                        'grupo_dre_label': GRUPO_DRE_LABELS.get(grupo_dre) if grupo_dre != 'SEM_CLASSIFICACAO' else None,
                        'centro_custo_id': cc_id,
                        'centro_custo_nome': cc_nome or 'Sem centro de custo',
                        'rateio_percentual': str(fatia['percentual']),
                    })

        # Query 2: baixas reais no período, expandidas pelas fatias do rateio.
        qs_baixas_agg = (
            BaixaFinanceira.objects.filter(
                estornada=False,
                titulo__cancelado=False,
            )
            .exclude(tipo_movimento__in=TipoMovimentoFinanceiro.SEM_MOVIMENTACAO_CAIXA)
            .select_related('titulo', 'titulo__categoria', 'titulo__centro_custo')
            .prefetch_related(prefetch_rateios_titulo())
        )
        if tipo_param in ('RECEBER', 'PAGAR'):
            qs_baixas_agg = qs_baixas_agg.filter(titulo__tipo=tipo_param)
        qs_baixas_agg = _aplicar_filtros_comuns_titulo(qs_baixas_agg, params, prefixo='titulo')
        if data_ini:
            qs_baixas_agg = qs_baixas_agg.filter(data_baixa__gte=data_ini)
        if data_fim:
            qs_baixas_agg = qs_baixas_agg.filter(data_baixa__lte=data_fim)

        for baixa in qs_baixas_agg:
            centros_baixa: set[int | None] = set()
            for fatia in _fatias_filtradas(baixa.titulo, baixa.valor, params):
                cc_id = fatia['centro_custo_id']
                if cc_id not in grupos:
                    continue
                if not incluir_sem_centro and cc_id is None:
                    continue
                g = grupos[cc_id]
                if cc_id not in centros_baixa:
                    g['qtd_baixas'] += 1
                    centros_baixa.add(cc_id)
                val = _dec(fatia['valor'])
                if baixa.titulo.tipo == TituloFinanceiro.Tipo.RECEBER:
                    g['realizado_receitas'] += val
                else:
                    g['realizado_despesas'] += val

    else:
        # Regime CAIXA — Query 1: baixas reais não estornadas com select_related
        qs_baixas = (
            BaixaFinanceira.objects.filter(
                estornada=False,
                titulo__cancelado=False,
            )
            .exclude(tipo_movimento__in=TipoMovimentoFinanceiro.SEM_MOVIMENTACAO_CAIXA)
            .select_related(
                'titulo',
                'titulo__centro_custo',
                'titulo__categoria',
                'titulo__cliente',
                'titulo__fornecedor',
                'conta_financeira',
            )
        )
        if tipo_param in ('RECEBER', 'PAGAR'):
            qs_baixas = qs_baixas.filter(titulo__tipo=tipo_param)
        qs_baixas = _aplicar_filtros_comuns_titulo(qs_baixas, params, prefixo='titulo')
        if data_ini:
            qs_baixas = qs_baixas.filter(data_baixa__gte=data_ini)
        if data_fim:
            qs_baixas = qs_baixas.filter(data_baixa__lte=data_fim)
        qs_baixas = qs_baixas.prefetch_related(prefetch_rateios_titulo()).order_by('-data_baixa', '-id')

        for b in qs_baixas:
            t = b.titulo
            fatias_validas = [
                f
                for f in _fatias_filtradas(t, b.valor, params)
                if incluir_sem_centro or f['centro_custo_id'] is not None
            ]
            if not fatias_validas:
                continue
            total_itens_vinculados += 1
            centros_baixa: set[int | None] = set()
            for fatia in fatias_validas:
                cc_id = fatia['centro_custo_id']
                cc_nome = fatia['centro_custo_nome']
                g = _obter_grupo(cc_id, cc_nome)
                valor = _dec(fatia['valor'])
                if cc_id not in centros_baixa:
                    g['qtd_baixas'] += 1
                    centros_baixa.add(cc_id)
                g['titulos_ids'].add(t.id)
                grupo_dre = fatia['grupo_dre'] or 'SEM_CLASSIFICACAO'
                if t.tipo == TituloFinanceiro.Tipo.RECEBER:
                    g['receitas'] += valor
                    g['realizado_receitas'] += valor
                    g['grupos_dre'][grupo_dre]['receitas'] += valor
                else:
                    g['despesas'] += valor
                    g['realizado_despesas'] += valor
                    g['grupos_dre'][grupo_dre]['despesas'] += valor
                g['grupos_dre'][grupo_dre]['quantidade'] += 1

                if len(baixas_detalhe) < limite_itens:
                    baixas_detalhe.append({
                        'id': b.id,
                        'titulo_id': t.id,
                        'tipo': t.tipo,
                        'numero_titulo': (t.numero or '').strip() or '—',
                        'contraparte_nome': _contraparte_nome(t),
                        'data_baixa': b.data_baixa.isoformat(),
                        'valor': _dec_str(valor),
                        'forma_pagamento_codigo': b.forma_pagamento_codigo,
                        'conta_financeira_nome': b.conta_financeira.nome if b.conta_financeira_id else None,
                        'categoria_nome': fatia['categoria_nome'],
                        'grupo_dre': grupo_dre if grupo_dre != 'SEM_CLASSIFICACAO' else None,
                        'grupo_dre_label': GRUPO_DRE_LABELS.get(grupo_dre) if grupo_dre != 'SEM_CLASSIFICACAO' else None,
                        'centro_custo_id': cc_id,
                        'centro_custo_nome': cc_nome or 'Sem centro de custo',
                        'rateio_percentual': str(fatia['percentual']),
                    })

        for g in grupos.values():
            g['qtd_titulos'] = len(g['titulos_ids'])

    total_receitas = sum((g['receitas'] for g in grupos.values()), ZERO)
    total_despesas = sum((g['despesas'] for g in grupos.values()), ZERO)
    resultado_liquido = _dec(total_receitas - total_despesas)

    centros_ordenados = sorted(
        grupos.values(),
        key=lambda g: (
            1 if g['sem_centro_custo'] else 0,
            -(g['receitas'] + g['despesas']),
            g['centro_custo_nome'],
        ),
    )

    linhas = []
    sem_centro_qtd = 0
    sem_centro_movimentado = ZERO
    for g in centros_ordenados:
        rec = _dec(g['receitas'])
        desp = _dec(g['despesas'])
        res = _dec(rec - desp)
        if g['sem_centro_custo']:
            sem_centro_qtd = g['qtd_baixas'] if regime == 'caixa' else g['qtd_titulos']
            sem_centro_movimentado = _dec(rec + desp)
        grupos_dre_lista = [
            {
                'grupo_dre': gd if gd != 'SEM_CLASSIFICACAO' else None,
                'grupo_dre_label': GRUPO_DRE_LABELS.get(gd, 'Sem classificação DRE'),
                'receitas': _dec_str(vals['receitas']),
                'despesas': _dec_str(vals['despesas']),
                'resultado': _dec_str(vals['receitas'] - vals['despesas']),
                'quantidade': vals['quantidade'],
            }
            for gd, vals in sorted(
                g['grupos_dre'].items(),
                key=lambda kv: (1 if kv[0] == 'SEM_CLASSIFICACAO' else 0, kv[0]),
            )
        ]
        linhas.append({
            'centro_custo_id': g['centro_custo_id'],
            'centro_custo_nome': g['centro_custo_nome'],
            'sem_centro_custo': g['sem_centro_custo'],
            'receitas': _dec_str(rec),
            'despesas': _dec_str(desp),
            'resultado': _dec_str(res),
            'em_aberto_receber': _dec_str(g['em_aberto_receber']),
            'em_aberto_pagar': _dec_str(g['em_aberto_pagar']),
            'realizado_receitas': _dec_str(g['realizado_receitas']),
            'realizado_despesas': _dec_str(g['realizado_despesas']),
            'qtd_titulos': g['qtd_titulos'],
            'qtd_baixas': g['qtd_baixas'],
            'participacao_receitas_pct': _pct_str(rec, total_receitas),
            'participacao_despesas_pct': _pct_str(desp, total_despesas),
            'grupos_dre': grupos_dre_lista,
        })

    return {
        'tipo': 'centros_custo',
        'regime': regime,
        'periodo': {
            'periodo': periodo_codigo,
            'data_inicio': data_ini.isoformat() if data_ini else None,
            'data_fim': data_fim.isoformat() if data_fim else None,
        },
        'filtros': {
            'tipo': tipo_param,
            'incluir_sem_centro': incluir_sem_centro,
            'grupo_dre': (params.get('grupo_dre') or '').strip().upper() or None,
            'centro_custo': (params.get('centro_custo') or params.get('centro_custo_id') or '').strip() or None,
        },
        'cards': {
            'total_receitas': _dec_str(total_receitas),
            'total_despesas': _dec_str(total_despesas),
            'resultado_liquido': _dec_str(resultado_liquido),
            'centros_com_movimento': sum(1 for g in centros_ordenados if not g['sem_centro_custo']),
            'sem_centro_custo': {
                'quantidade': sem_centro_qtd,
                'valor_movimentado': _dec_str(sem_centro_movimentado),
            },
        },
        'linhas': linhas,
        'total_itens_vinculados': total_itens_vinculados,
        'itens_truncados': total_itens_vinculados > limite_itens,
        'titulos': titulos_detalhe,
        'baixas': baixas_detalhe,
    }
