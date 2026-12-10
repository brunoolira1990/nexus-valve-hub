"""Saldos de Contas Financeiras e Fluxo de Caixa Previsto × Realizado (Etapa 2).

Serviços somente leitura e sem N+1:
- Cálculo de saldo de ContaFinanceira respeitando `saldo_inicial` e `data_saldo_inicial`,
  considerando apenas movimentações reais de caixa não estornadas (recebimentos, pagamentos
  e reembolsos de crédito).
- Fluxo de Caixa Previsto × Realizado reconciliando entradas/saídas efetivadas (`BaixaFinanceira`)
  com saldo em aberto pendente (`TituloFinanceiro.valor_aberto`), sem duplicar valores já baixados.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.db.models import DecimalField, F, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.financeiro.constants import (
    FormaPagamentoCodigo,
    TipoMovimentoFinanceiro,
    label_forma_pagamento,
    label_tipo_movimento,
)
from apps.financeiro.filtragem import _parse_date, param_flag, resolver_periodo
from apps.financeiro.gestao_resultado import (
    SEM_CLASSIFICACAO_TOKENS,
    _dec,
    _dec_str,
    _parse_int,
    _parse_limite,
)
from apps.financeiro.models import BaixaFinanceira, ContaFinanceira, TituloFinanceiro
from apps.financeiro.status import CENTAVO

ZERO = Decimal('0.00')

TIPOS_ENTRADA_CAIXA = (
    TipoMovimentoFinanceiro.RECEBIMENTO,
    TipoMovimentoFinanceiro.RECEBIMENTO_PARCIAL,
    TipoMovimentoFinanceiro.REEMBOLSO_FORNECEDOR,
)

TIPOS_SAIDA_CAIXA = (
    TipoMovimentoFinanceiro.PAGAMENTO,
    TipoMovimentoFinanceiro.PAGAMENTO_PARCIAL,
    TipoMovimentoFinanceiro.REEMBOLSO_CLIENTE,
)

_STATUS_TITULO_FECHADO = (
    TituloFinanceiro.Status.RECEBIDO,
    TituloFinanceiro.Status.PAGO,
    TituloFinanceiro.Status.CANCELADO,
)


def _hoje() -> date:
    return timezone.localdate()


def q_baixa_caixa_real(prefixo: str = '') -> Q:
    """Filtro Q para movimentações reais de caixa (exclui estornos, abatimentos e uso de crédito)."""
    p = f'{prefixo}__' if prefixo else ''
    return (
        Q(**{f'{p}estornada': False})
        & Q(**{f'{p}conta_financeira__isnull': False})
        & ~Q(**{f'{p}forma_pagamento_codigo': FormaPagamentoCodigo.SEM_MOVIMENTACAO_FINANCEIRA})
        & ~Q(**{f'{p}tipo_movimento__in': TipoMovimentoFinanceiro.SEM_MOVIMENTACAO_CAIXA})
        & (Q(**{f'{p}titulo__isnull': True}) | Q(**{f'{p}titulo__cancelado': False}))
        & (Q(**{f'{p}credito__isnull': True}) | Q(**{f'{p}credito__cancelado': False}))
    )


def anotar_saldos_contas_queryset(
    qs: QuerySet[ContaFinanceira],
    *,
    data_referencia: date | None = None,
) -> QuerySet[ContaFinanceira]:
    """Anota `_entradas_reais` e `_saidas_reais` em 1 única query SQL (sem N+1)."""
    filtro_base = q_baixa_caixa_real(prefixo='baixas') & (
        Q(data_saldo_inicial__isnull=True) | Q(baixas__data_baixa__gte=F('data_saldo_inicial'))
    )
    if data_referencia is not None:
        filtro_base &= Q(baixas__data_baixa__lte=data_referencia)

    return qs.annotate(
        _entradas_reais=Coalesce(
            Sum(
                'baixas__valor',
                filter=filtro_base & Q(baixas__tipo_movimento__in=TIPOS_ENTRADA_CAIXA),
            ),
            Value(ZERO),
            output_field=DecimalField(max_digits=14, decimal_places=2),
        ),
        _saidas_reais=Coalesce(
            Sum(
                'baixas__valor',
                filter=filtro_base & Q(baixas__tipo_movimento__in=TIPOS_SAIDA_CAIXA),
            ),
            Value(ZERO),
            output_field=DecimalField(max_digits=14, decimal_places=2),
        ),
    )


def calcular_resumo_saldo_conta(
    conta: ContaFinanceira,
    *,
    data_referencia: date | None = None,
) -> dict[str, Any]:
    """Calcula entradas, saídas e saldo calculado de uma ContaFinanceira (usa anotações quando presentes)."""
    if (
        data_referencia is None
        and hasattr(conta, '_entradas_reais')
        and hasattr(conta, '_saidas_reais')
    ):
        entradas = _dec(getattr(conta, '_entradas_reais'))
        saidas = _dec(getattr(conta, '_saidas_reais'))
    else:
        qs = BaixaFinanceira.objects.filter(
            q_baixa_caixa_real(),
            conta_financeira_id=conta.pk,
        )
        if conta.data_saldo_inicial is not None:
            qs = qs.filter(data_baixa__gte=conta.data_saldo_inicial)
        if data_referencia is not None:
            qs = qs.filter(data_baixa__lte=data_referencia)
        agg = qs.aggregate(
            entradas=Coalesce(
                Sum('valor', filter=Q(tipo_movimento__in=TIPOS_ENTRADA_CAIXA)),
                Value(ZERO),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            saidas=Coalesce(
                Sum('valor', filter=Q(tipo_movimento__in=TIPOS_SAIDA_CAIXA)),
                Value(ZERO),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
        )
        entradas = _dec(agg['entradas'])
        saidas = _dec(agg['saidas'])

    saldo_base = _dec(conta.saldo_inicial)
    if (
        data_referencia is not None
        and conta.data_saldo_inicial is not None
        and data_referencia < conta.data_saldo_inicial
    ):
        saldo_base = ZERO
        entradas = ZERO
        saidas = ZERO

    saldo_calculado = _dec(saldo_base + entradas - saidas)
    return {
        'possui_saldo_inicial': conta.saldo_inicial is not None,
        'entradas_realizadas': _dec_str(entradas),
        'saidas_realizadas': _dec_str(saidas),
        'saldo_calculado': _dec_str(saldo_calculado),
    }


def resumo_saldos_contas(params) -> dict[str, Any]:
    """Resumo consolidado dos saldos das contas financeiras até `data_referencia` (1 query)."""
    data_ref = _parse_date(params.get('data_referencia')) or _hoje()
    incluir_inativas = param_flag(params, 'incluir_inativas')

    qs = ContaFinanceira.objects.all()
    if not incluir_inativas:
        qs = qs.filter(ativo=True)
    qs = anotar_saldos_contas_queryset(qs, data_referencia=data_ref)

    contas_payload: list[dict[str, Any]] = []
    total_saldo_inicial = ZERO
    total_entradas = ZERO
    total_saidas = ZERO
    total_saldo_calculado = ZERO

    for conta in qs:
        entradas = _dec(getattr(conta, '_entradas_reais', ZERO))
        saidas = _dec(getattr(conta, '_saidas_reais', ZERO))
        saldo_base = _dec(conta.saldo_inicial)
        if conta.data_saldo_inicial is not None and data_ref < conta.data_saldo_inicial:
            saldo_base = ZERO
            entradas = ZERO
            saidas = ZERO
        saldo_calc = _dec(saldo_base + entradas - saidas)

        total_saldo_inicial += saldo_base
        total_entradas += entradas
        total_saidas += saidas
        total_saldo_calculado += saldo_calc

        contas_payload.append({
            'id': conta.id,
            'nome': conta.nome,
            'tipo': conta.tipo,
            'tipo_label': conta.get_tipo_display(),
            'banco': conta.banco or '',
            'ativo': conta.ativo,
            'saldo_inicial': _dec_str(conta.saldo_inicial) if conta.saldo_inicial is not None else None,
            'data_saldo_inicial': conta.data_saldo_inicial.isoformat() if conta.data_saldo_inicial else None,
            'possui_saldo_inicial': conta.saldo_inicial is not None,
            'entradas_realizadas': _dec_str(entradas),
            'saidas_realizadas': _dec_str(saidas),
            'saldo_calculado': _dec_str(saldo_calc),
        })

    return {
        'data_referencia': data_ref.isoformat(),
        'totais': {
            'quantidade_contas': len(contas_payload),
            'saldo_inicial_total': _dec_str(total_saldo_inicial),
            'entradas_realizadas': _dec_str(total_entradas),
            'saidas_realizadas': _dec_str(total_saidas),
            'saldo_calculado_total': _dec_str(total_saldo_calculado),
        },
        'contas': contas_payload,
    }


def _resolver_janela_fluxo_caixa(params) -> tuple[str, date, date]:
    periodo = (params.get('periodo') or '').strip().lower()
    di_raw = params.get('data_inicio')
    df_raw = params.get('data_fim')
    if not periodo and (di_raw or df_raw):
        periodo = 'personalizado'
    if not periodo:
        periodo = 'mes'
    ini, fim = resolver_periodo(periodo, data_inicio=di_raw, data_fim=df_raw)
    if fim < ini:
        fim = ini
    return periodo, ini, fim


def _aplicar_filtros_classificacao_baixa(qs: QuerySet, params) -> QuerySet:
    cat_id = _parse_int(params.get('categoria') or params.get('categoria_id'))
    if cat_id is not None:
        qs = qs.filter(titulo__categoria_id=cat_id)
    cc_id = _parse_int(params.get('centro_custo') or params.get('centro_custo_id'))
    if cc_id is not None:
        qs = qs.filter(titulo__centro_custo_id=cc_id)
    grupo_dre = (params.get('grupo_dre') or '').strip().upper()
    if grupo_dre:
        if grupo_dre in SEM_CLASSIFICACAO_TOKENS:
            qs = qs.filter(
                Q(titulo__categoria__isnull=True)
                | Q(titulo__categoria__grupo_dre__isnull=True)
                | Q(titulo__categoria__grupo_dre=''),
            )
        else:
            qs = qs.filter(titulo__categoria__grupo_dre=grupo_dre)
    return qs


def _aplicar_filtros_classificacao_titulo(qs: QuerySet, params) -> QuerySet:
    cat_id = _parse_int(params.get('categoria') or params.get('categoria_id'))
    if cat_id is not None:
        qs = qs.filter(categoria_id=cat_id)
    cc_id = _parse_int(params.get('centro_custo') or params.get('centro_custo_id'))
    if cc_id is not None:
        qs = qs.filter(centro_custo_id=cc_id)
    grupo_dre = (params.get('grupo_dre') or '').strip().upper()
    if grupo_dre:
        if grupo_dre in SEM_CLASSIFICACAO_TOKENS:
            qs = qs.filter(
                Q(categoria__isnull=True)
                | Q(categoria__grupo_dre__isnull=True)
                | Q(categoria__grupo_dre=''),
            )
        else:
            qs = qs.filter(categoria__grupo_dre=grupo_dre)
    return qs


def _contraparte_baixa(b: BaixaFinanceira) -> str:
    if b.titulo_id and b.titulo:
        t = b.titulo
        if t.tipo == TituloFinanceiro.Tipo.RECEBER:
            return (t.cliente.razao_social if t.cliente_id and t.cliente else '') or (t.descricao or '').strip() or 'Sem cliente'
        return (t.fornecedor.razao_social if t.fornecedor_id and t.fornecedor else '') or (t.descricao or '').strip() or 'Sem fornecedor'
    if b.credito_id and b.credito:
        c = b.credito
        if c.cliente_id and c.cliente:
            return c.cliente.razao_social
        if c.fornecedor_id and c.fornecedor:
            return c.fornecedor.razao_social
    return '—'


def _contraparte_titulo(t: TituloFinanceiro) -> str:
    if t.tipo == TituloFinanceiro.Tipo.RECEBER:
        return (t.cliente.razao_social if t.cliente_id and t.cliente else '') or (t.descricao or '').strip() or 'Sem cliente'
    return (t.fornecedor.razao_social if t.fornecedor_id and t.fornecedor else '') or (t.descricao or '').strip() or 'Sem fornecedor'


def relatorio_fluxo_caixa_previsto_realizado(params) -> dict[str, Any]:
    """Fluxo de Caixa Previsto × Realizado com saldos de contas e sem duplicação (4 queries fixas)."""
    periodo_codigo, ini, fim = _resolver_janela_fluxo_caixa(params)
    agrupamento = (params.get('agrupamento') or 'diario').strip().lower()
    if agrupamento not in ('diario', 'mensal'):
        agrupamento = 'diario'

    projetar_vencidos = True
    if 'projetar_vencidos_no_inicio' in params:
        projetar_vencidos = param_flag(params, 'projetar_vencidos_no_inicio')

    incluir_inativas = param_flag(params, 'incluir_inativas')
    conta_id = _parse_int(params.get('conta_financeira') or params.get('conta_financeira_id'))
    cat_id = _parse_int(params.get('categoria') or params.get('categoria_id'))
    cc_id = _parse_int(params.get('centro_custo') or params.get('centro_custo_id'))
    grupo_dre = (params.get('grupo_dre') or '').strip().upper() or None
    limite_itens = _parse_limite(params.get('limite_itens'), padrao=100, maximo=500)

    # Saldo inicial bancário só é aplicável quando não há filtro de categoria/centro de custo/grupo DRE
    filtro_gerencial_ativo = any([cat_id is not None, cc_id is not None, grupo_dre is not None])
    saldo_inicial_aplicavel = not filtro_gerencial_ativo

    # Query 1: Contas financeiras no escopo
    qs_contas = ContaFinanceira.objects.all()
    if conta_id is not None:
        qs_contas = qs_contas.filter(pk=conta_id)
    elif not incluir_inativas:
        qs_contas = qs_contas.filter(ativo=True)
    contas_lista = list(qs_contas)
    contas_by_id = {c.id: c for c in contas_lista}
    conta_ids = list(contas_by_id.keys())

    # Acumuladores por conta
    acc_conta: dict[int, dict[str, Any]] = {}
    ajustes_por_dia: dict[date, Decimal] = defaultdict(lambda: ZERO)
    saldo_inicial_periodo = ZERO
    ajustes_saldo_inicial_periodo = ZERO

    for c in contas_lista:
        s_init = _dec(c.saldo_inicial)
        d_init = c.data_saldo_inicial
        saldo_abertura_conta = ZERO
        ajuste_no_periodo = ZERO

        if saldo_inicial_aplicavel:
            if d_init is None or d_init <= ini:
                saldo_abertura_conta = s_init
                saldo_inicial_periodo += s_init
            elif ini < d_init <= fim:
                ajuste_no_periodo = s_init
                ajustes_por_dia[d_init] += s_init
                ajustes_saldo_inicial_periodo += s_init
            # Se d_init > fim, conta ainda não iniciou saldo na janela histórica consultada

        acc_conta[c.id] = {
            'conta_id': c.id,
            'conta_nome': c.nome,
            'tipo': c.tipo,
            'tipo_label': c.get_tipo_display(),
            'saldo_inicial_cadastrado': _dec_str(c.saldo_inicial) if c.saldo_inicial is not None else None,
            'data_saldo_inicial': d_init.isoformat() if d_init else None,
            'saldo_inicial_periodo': saldo_abertura_conta,
            'ajuste_saldo_inicial_periodo': ajuste_no_periodo,
            'entradas_realizadas': ZERO,
            'saidas_realizadas': ZERO,
            'entradas_previstas': ZERO,
            'saidas_previstas': ZERO,
        }

    # Query 2: Movimentos reais anteriores ao início do período (compõem saldo_inicial_periodo)
    if saldo_inicial_aplicavel and conta_ids:
        qs_hist = (
            BaixaFinanceira.objects.filter(
                q_baixa_caixa_real(),
                conta_financeira_id__in=conta_ids,
                data_baixa__lt=ini,
            )
            .filter(
                Q(conta_financeira__data_saldo_inicial__isnull=True)
                | Q(data_baixa__gte=F('conta_financeira__data_saldo_inicial')),
            )
            .values('conta_financeira_id', 'tipo_movimento')
            .annotate(total=Sum('valor'))
        )
        for row in qs_hist:
            cid = row['conta_financeira_id']
            if cid not in acc_conta:
                continue
            val = _dec(row['total'])
            tmov = row['tipo_movimento']
            if tmov in TIPOS_ENTRADA_CAIXA:
                acc_conta[cid]['saldo_inicial_periodo'] += val
                saldo_inicial_periodo += val
            elif tmov in TIPOS_SAIDA_CAIXA:
                acc_conta[cid]['saldo_inicial_periodo'] -= val
                saldo_inicial_periodo -= val

    # Query 3: Movimentos reais dentro do período [ini, fim] (Realizado)
    por_dia: dict[date, dict[str, Decimal]] = defaultdict(
        lambda: {
            'entradas_realizadas': ZERO,
            'saidas_realizadas': ZERO,
            'entradas_previstas': ZERO,
            'saidas_previstas': ZERO,
        },
    )
    movimentos_realizados: list[dict[str, Any]] = []
    total_movimentos_realizados = 0
    total_entradas_realizadas = ZERO
    total_saidas_realizadas = ZERO

    if conta_ids or conta_id is None:
        qs_real = (
            BaixaFinanceira.objects.filter(
                q_baixa_caixa_real(),
                data_baixa__gte=ini,
                data_baixa__lte=fim,
            )
            .filter(
                Q(conta_financeira__data_saldo_inicial__isnull=True)
                | Q(data_baixa__gte=F('conta_financeira__data_saldo_inicial')),
            )
            .select_related(
                'conta_financeira',
                'titulo',
                'titulo__cliente',
                'titulo__fornecedor',
                'titulo__categoria',
                'titulo__centro_custo',
                'credito',
                'credito__cliente',
                'credito__fornecedor',
            )
            .order_by('data_baixa', 'id')
        )
        if conta_id is not None:
            qs_real = qs_real.filter(conta_financeira_id=conta_id)
        elif conta_ids:
            qs_real = qs_real.filter(conta_financeira_id__in=conta_ids)
        else:
            qs_real = qs_real.none()
        qs_real = _aplicar_filtros_classificacao_baixa(qs_real, params)

        for b in qs_real:
            val = _dec(b.valor)
            if val <= ZERO:
                continue
            if b.tipo_movimento in TIPOS_ENTRADA_CAIXA:
                direcao = 'ENTRADA'
                por_dia[b.data_baixa]['entradas_realizadas'] += val
                total_entradas_realizadas += val
                if b.conta_financeira_id in acc_conta:
                    acc_conta[b.conta_financeira_id]['entradas_realizadas'] += val
            elif b.tipo_movimento in TIPOS_SAIDA_CAIXA:
                direcao = 'SAIDA'
                por_dia[b.data_baixa]['saidas_realizadas'] += val
                total_saidas_realizadas += val
                if b.conta_financeira_id in acc_conta:
                    acc_conta[b.conta_financeira_id]['saidas_realizadas'] += val
            else:
                continue

            total_movimentos_realizados += 1
            if len(movimentos_realizados) < limite_itens:
                movimentos_realizados.append({
                    'id': b.id,
                    'data_baixa': b.data_baixa.isoformat(),
                    'direcao': direcao,
                    'tipo_movimento': b.tipo_movimento,
                    'tipo_movimento_label': label_tipo_movimento(b.tipo_movimento),
                    'forma_pagamento_codigo': b.forma_pagamento_codigo,
                    'forma_pagamento_label': label_forma_pagamento(b.forma_pagamento_codigo),
                    'conta_financeira_id': b.conta_financeira_id,
                    'conta_financeira_nome': b.conta_financeira.nome if b.conta_financeira_id else None,
                    'titulo_id': b.titulo_id,
                    'numero_documento': (b.titulo.numero if b.titulo_id and b.titulo else f'CRÉD-{b.credito_id}' if b.credito_id else '—'),
                    'contraparte_nome': _contraparte_baixa(b),
                    'valor': _dec_str(val),
                })

    # Query 4: Títulos em aberto (somente valor_aberto — ZERO duplicação com baixas realizadas)
    qs_prev = (
        TituloFinanceiro.objects.filter(
            cancelado=False,
            valor_aberto__gt=CENTAVO,
            data_vencimento__lte=fim,
        )
        .exclude(status__in=_STATUS_TITULO_FECHADO)
        .select_related(
            'cliente',
            'fornecedor',
            'conta_financeira_prevista',
            'categoria',
            'centro_custo',
        )
        .order_by('data_vencimento', 'id')
    )
    if conta_id is not None:
        qs_prev = qs_prev.filter(conta_financeira_prevista_id=conta_id)
    qs_prev = _aplicar_filtros_classificacao_titulo(qs_prev, params)

    total_entradas_previstas = ZERO
    total_saidas_previstas = ZERO
    vencidos_ant_entradas = ZERO
    vencidos_ant_saidas = ZERO
    vencidos_ant_qtd = 0
    sem_conta_entradas = ZERO
    sem_conta_saidas = ZERO
    sem_conta_qtd = 0
    titulos_previstos: list[dict[str, Any]] = []
    total_titulos_previstos = 0

    for t in qs_prev:
        val = _dec(t.valor_aberto)
        if val <= ZERO:
            continue
        vencido_anterior = t.data_vencimento < ini
        if vencido_anterior:
            vencidos_ant_qtd += 1
            if t.tipo == TituloFinanceiro.Tipo.RECEBER:
                vencidos_ant_entradas += val
            else:
                vencidos_ant_saidas += val
            if not projetar_vencidos:
                continue
            data_proj = ini
        else:
            data_proj = t.data_vencimento

        if t.tipo == TituloFinanceiro.Tipo.RECEBER:
            por_dia[data_proj]['entradas_previstas'] += val
            total_entradas_previstas += val
            if t.conta_financeira_prevista_id in acc_conta:
                acc_conta[t.conta_financeira_prevista_id]['entradas_previstas'] += val
            elif t.conta_financeira_prevista_id is None:
                sem_conta_entradas += val
                sem_conta_qtd += 1
        else:
            por_dia[data_proj]['saidas_previstas'] += val
            total_saidas_previstas += val
            if t.conta_financeira_prevista_id in acc_conta:
                acc_conta[t.conta_financeira_prevista_id]['saidas_previstas'] += val
            elif t.conta_financeira_prevista_id is None:
                sem_conta_saidas += val
                sem_conta_qtd += 1

        total_titulos_previstos += 1
        if len(titulos_previstos) < limite_itens:
            titulos_previstos.append({
                'id': t.id,
                'tipo': t.tipo,
                'numero': (t.numero or '').strip() or '—',
                'contraparte_nome': _contraparte_titulo(t),
                'data_vencimento': t.data_vencimento.isoformat(),
                'data_projetada': data_proj.isoformat(),
                'vencido_anterior': vencido_anterior,
                'valor_original': _dec_str(t.valor_original),
                'valor_baixado': _dec_str(t.valor_baixado),
                'valor_aberto': _dec_str(val),
                'conta_financeira_prevista_id': t.conta_financeira_prevista_id,
                'conta_financeira_prevista_nome': (
                    t.conta_financeira_prevista.nome if t.conta_financeira_prevista_id else None
                ),
                'categoria_nome': t.categoria.nome if t.categoria_id else None,
                'centro_custo_nome': t.centro_custo.nome if t.centro_custo_id else None,
            })

    # Série cronológica (diária ou agrupada mensalmente)
    linhas_brutas: list[dict[str, Any]] = []
    acum_real = saldo_inicial_periodo
    acum_proj = saldo_inicial_periodo

    cur = ini
    while cur <= fim:
        ajuste = ajustes_por_dia.get(cur, ZERO)
        d = por_dia.get(cur)
        ent_real = d['entradas_realizadas'] if d else ZERO
        sai_real = d['saidas_realizadas'] if d else ZERO
        ent_prev = d['entradas_previstas'] if d else ZERO
        sai_prev = d['saidas_previstas'] if d else ZERO

        saldo_real_dia = _dec(ent_real - sai_real)
        saldo_prev_dia = _dec(ent_prev - sai_prev)
        ent_proj = _dec(ent_real + ent_prev)
        sai_proj = _dec(sai_real + sai_prev)
        saldo_proj_dia = _dec(ent_proj - sai_proj)

        acum_real = _dec(acum_real + ajuste + saldo_real_dia)
        acum_proj = _dec(acum_proj + ajuste + saldo_proj_dia)

        linhas_brutas.append({
            'data': cur,
            'mes': cur.strftime('%Y-%m'),
            'ajuste_saldo_inicial': ajuste,
            'entradas_realizadas': ent_real,
            'saidas_realizadas': sai_real,
            'saldo_realizado_periodo': saldo_real_dia,
            'saldo_acumulado_realizado': acum_real,
            'entradas_previstas': ent_prev,
            'saidas_previstas': sai_prev,
            'saldo_previsto_periodo': saldo_prev_dia,
            'entradas_projetadas': ent_proj,
            'saidas_projetadas': sai_proj,
            'saldo_projetado_periodo': saldo_proj_dia,
            'saldo_acumulado_projetado': acum_proj,
            'diferenca_realizado_vs_projetado': _dec(saldo_real_dia - saldo_proj_dia),
        })
        cur += timedelta(days=1)

    if agrupamento == 'mensal':
        meses_ordem: list[str] = []
        meses_acc: dict[str, dict[str, Any]] = {}
        for row in linhas_brutas:
            m = row['mes']
            if m not in meses_acc:
                meses_ordem.append(m)
                meses_acc[m] = {
                    'chave': m,
                    'label': m,
                    'ajuste_saldo_inicial': ZERO,
                    'entradas_realizadas': ZERO,
                    'saidas_realizadas': ZERO,
                    'saldo_realizado_periodo': ZERO,
                    'saldo_acumulado_realizado': ZERO,
                    'entradas_previstas': ZERO,
                    'saidas_previstas': ZERO,
                    'saldo_previsto_periodo': ZERO,
                    'entradas_projetadas': ZERO,
                    'saidas_projetadas': ZERO,
                    'saldo_projetado_periodo': ZERO,
                    'saldo_acumulado_projetado': ZERO,
                }
            agg_m = meses_acc[m]
            agg_m['ajuste_saldo_inicial'] += row['ajuste_saldo_inicial']
            agg_m['entradas_realizadas'] += row['entradas_realizadas']
            agg_m['saidas_realizadas'] += row['saidas_realizadas']
            agg_m['saldo_realizado_periodo'] += row['saldo_realizado_periodo']
            agg_m['saldo_acumulado_realizado'] = row['saldo_acumulado_realizado']
            agg_m['entradas_previstas'] += row['entradas_previstas']
            agg_m['saidas_previstas'] += row['saidas_previstas']
            agg_m['saldo_previsto_periodo'] += row['saldo_previsto_periodo']
            agg_m['entradas_projetadas'] += row['entradas_projetadas']
            agg_m['saidas_projetadas'] += row['saidas_projetadas']
            agg_m['saldo_projetado_periodo'] += row['saldo_projetado_periodo']
            agg_m['saldo_acumulado_projetado'] = row['saldo_acumulado_projetado']

        linhas_out = [
            {
                'chave': meses_acc[m]['chave'],
                'label': meses_acc[m]['label'],
                'ajuste_saldo_inicial': _dec_str(meses_acc[m]['ajuste_saldo_inicial']),
                'entradas_realizadas': _dec_str(meses_acc[m]['entradas_realizadas']),
                'saidas_realizadas': _dec_str(meses_acc[m]['saidas_realizadas']),
                'saldo_realizado_periodo': _dec_str(meses_acc[m]['saldo_realizado_periodo']),
                'saldo_acumulado_realizado': _dec_str(meses_acc[m]['saldo_acumulado_realizado']),
                'entradas_previstas': _dec_str(meses_acc[m]['entradas_previstas']),
                'saidas_previstas': _dec_str(meses_acc[m]['saidas_previstas']),
                'saldo_previsto_periodo': _dec_str(meses_acc[m]['saldo_previsto_periodo']),
                'entradas_projetadas': _dec_str(meses_acc[m]['entradas_projetadas']),
                'saidas_projetadas': _dec_str(meses_acc[m]['saidas_projetadas']),
                'saldo_projetado_periodo': _dec_str(meses_acc[m]['saldo_projetado_periodo']),
                'saldo_acumulado_projetado': _dec_str(meses_acc[m]['saldo_acumulado_projetado']),
                'diferenca_realizado_vs_projetado': _dec_str(
                    meses_acc[m]['saldo_realizado_periodo'] - meses_acc[m]['saldo_projetado_periodo'],
                ),
            }
            for m in meses_ordem
        ]
    else:
        linhas_out = [
            {
                'chave': row['data'].isoformat(),
                'label': row['data'].isoformat(),
                'ajuste_saldo_inicial': _dec_str(row['ajuste_saldo_inicial']),
                'entradas_realizadas': _dec_str(row['entradas_realizadas']),
                'saidas_realizadas': _dec_str(row['saidas_realizadas']),
                'saldo_realizado_periodo': _dec_str(row['saldo_realizado_periodo']),
                'saldo_acumulado_realizado': _dec_str(row['saldo_acumulado_realizado']),
                'entradas_previstas': _dec_str(row['entradas_previstas']),
                'saidas_previstas': _dec_str(row['saidas_previstas']),
                'saldo_previsto_periodo': _dec_str(row['saldo_previsto_periodo']),
                'entradas_projetadas': _dec_str(row['entradas_projetadas']),
                'saidas_projetadas': _dec_str(row['saidas_projetadas']),
                'saldo_projetado_periodo': _dec_str(row['saldo_projetado_periodo']),
                'saldo_acumulado_projetado': _dec_str(row['saldo_acumulado_projetado']),
                'diferenca_realizado_vs_projetado': _dec_str(row['diferenca_realizado_vs_projetado']),
            }
            for row in linhas_brutas
        ]

    por_conta_out = []
    for c_acc in acc_conta.values():
        s_real_fim = _dec(
            c_acc['saldo_inicial_periodo']
            + c_acc['ajuste_saldo_inicial_periodo']
            + c_acc['entradas_realizadas']
            - c_acc['saidas_realizadas'],
        )
        s_proj_fim = _dec(
            s_real_fim + c_acc['entradas_previstas'] - c_acc['saidas_previstas'],
        )
        por_conta_out.append({
            'conta_id': c_acc['conta_id'],
            'conta_nome': c_acc['conta_nome'],
            'tipo': c_acc['tipo'],
            'tipo_label': c_acc['tipo_label'],
            'saldo_inicial_cadastrado': c_acc['saldo_inicial_cadastrado'],
            'data_saldo_inicial': c_acc['data_saldo_inicial'],
            'saldo_inicial_periodo': _dec_str(c_acc['saldo_inicial_periodo']),
            'ajuste_saldo_inicial_periodo': _dec_str(c_acc['ajuste_saldo_inicial_periodo']),
            'entradas_realizadas': _dec_str(c_acc['entradas_realizadas']),
            'saidas_realizadas': _dec_str(c_acc['saidas_realizadas']),
            'saldo_final_realizado': _dec_str(s_real_fim),
            'entradas_previstas': _dec_str(c_acc['entradas_previstas']),
            'saidas_previstas': _dec_str(c_acc['saidas_previstas']),
            'saldo_final_projetado': _dec_str(s_proj_fim),
        })

    saldo_realizado_periodo = _dec(total_entradas_realizadas - total_saidas_realizadas)
    saldo_previsto_periodo = _dec(total_entradas_previstas - total_saidas_previstas)
    entradas_projetadas = _dec(total_entradas_realizadas + total_entradas_previstas)
    saidas_projetadas = _dec(total_saidas_realizadas + total_saidas_previstas)
    saldo_final_realizado = _dec(
        saldo_inicial_periodo + ajustes_saldo_inicial_periodo + saldo_realizado_periodo,
    )
    saldo_final_projetado = _dec(saldo_final_realizado + saldo_previsto_periodo)

    nota = (
        'Realizado considera exclusivamente baixas efetivadas com movimentação real de caixa '
        '(recebimentos, pagamentos e reembolsos não estornados). Previsto considera apenas o '
        'saldo em aberto (valor_aberto) de títulos ativos, evitando duplicação com valores já baixados.'
    )
    if not saldo_inicial_aplicavel:
        nota += ' Saldo inicial de contas não é somado quando há filtro por categoria, centro de custo ou Grupo DRE.'

    return {
        'tipo': 'fluxo_caixa_previsto_realizado',
        'periodo': {
            'periodo': periodo_codigo,
            'data_inicio': ini.isoformat(),
            'data_fim': fim.isoformat(),
            'agrupamento': agrupamento,
        },
        'filtros': {
            'conta_financeira_id': conta_id,
            'categoria_id': cat_id,
            'centro_custo_id': cc_id,
            'grupo_dre': grupo_dre,
            'projetar_vencidos_no_inicio': projetar_vencidos,
            'saldo_inicial_aplicavel': saldo_inicial_aplicavel,
        },
        'nota_reconciliacao': nota,
        'cards': {
            'saldo_inicial_periodo': _dec_str(saldo_inicial_periodo),
            'ajustes_saldo_inicial_periodo': _dec_str(ajustes_saldo_inicial_periodo),
            'entradas_realizadas': _dec_str(total_entradas_realizadas),
            'saidas_realizadas': _dec_str(total_saidas_realizadas),
            'saldo_realizado_periodo': _dec_str(saldo_realizado_periodo),
            'saldo_final_realizado': _dec_str(saldo_final_realizado),
            'entradas_previstas': _dec_str(total_entradas_previstas),
            'saidas_previstas': _dec_str(total_saidas_previstas),
            'saldo_previsto_periodo': _dec_str(saldo_previsto_periodo),
            'entradas_projetadas': _dec_str(entradas_projetadas),
            'saidas_projetadas': _dec_str(saidas_projetadas),
            'saldo_final_projetado': _dec_str(saldo_final_projetado),
            'vencidos_anteriores': {
                'quantidade': vencidos_ant_qtd,
                'entradas': _dec_str(vencidos_ant_entradas),
                'saidas': _dec_str(vencidos_ant_saidas),
                'liquido': _dec_str(vencidos_ant_entradas - vencidos_ant_saidas),
                'projetado_no_inicio': projetar_vencidos,
            },
        },
        'por_conta': por_conta_out,
        'sem_conta_prevista': {
            'quantidade': sem_conta_qtd,
            'entradas_previstas': _dec_str(sem_conta_entradas),
            'saidas_previstas': _dec_str(sem_conta_saidas),
        },
        'linhas': linhas_out,
        'total_movimentos_realizados': total_movimentos_realizados,
        'movimentos_truncados': total_movimentos_realizados > limite_itens,
        'movimentos_realizados': movimentos_realizados,
        'total_titulos_previstos': total_titulos_previstos,
        'titulos_truncados': total_titulos_previstos > limite_itens,
        'titulos_previstos': titulos_previstos,
    }
