"""Painel financeiro, inadimplência/régua e alçadas — redesenho Onda 2."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.db.models import Count, Sum
from django.utils import timezone

from apps.financeiro.fluxo_caixa import anotar_saldos_contas_queryset
from apps.financeiro.models import (
    AprovacaoPagamento,
    ConfiguracaoFinanceira,
    ContaFinanceira,
    ContratoFinanceiro,
    PoliticaAprovacaoPagamento,
    TituloFinanceiro,
)
from apps.financeiro.status import CENTAVO

ZERO = Decimal('0')
_FECHADO = frozenset({TituloFinanceiro.Status.RECEBIDO, TituloFinanceiro.Status.PAGO, TituloFinanceiro.Status.CANCELADO})


def _d(v) -> str:
    return str((v or ZERO).quantize(Decimal('0.01')))


def _escopo(qs, empresas_ids):
    if empresas_ids is None:
        return qs
    return qs.filter(empresa_id__in=tuple(empresas_ids))


def _aberto(tipo, empresas_ids):
    return _escopo(
        TituloFinanceiro.objects.filter(tipo=tipo, cancelado=False, valor_aberto__gt=CENTAVO),
        empresas_ids,
    ).exclude(status__in=_FECHADO)


def _metrica(qs) -> dict[str, Any]:
    agg = qs.aggregate(total=Sum('valor_aberto'), quantidade=Count('id'))
    return {'valor': _d(agg['total']), 'quantidade': agg['quantidade'] or 0}


def config_cobranca(empresa_id) -> dict[str, Any]:
    cfg = ConfiguracaoFinanceira.objects.filter(empresa_id=empresa_id).first()
    if cfg is None:
        return {'multa_percentual': Decimal('2.00'), 'juros_mes_percentual': Decimal('1.00'),
                'dias_cobranca': [1, 5, 15, 30], 'dias_protesto': 30, 'dias_lembrete_antes': 3}
    return {'multa_percentual': cfg.multa_percentual, 'juros_mes_percentual': cfg.juros_mes_percentual,
            'dias_cobranca': cfg.dias_cobranca or [1, 5, 15, 30], 'dias_protesto': cfg.dias_protesto,
            'dias_lembrete_antes': cfg.dias_lembrete_antes}


def encargos_atraso(valor_aberto: Decimal, dias_atraso: int, cfg: dict) -> tuple[Decimal, Decimal]:
    if dias_atraso <= 0 or valor_aberto <= 0:
        return ZERO, ZERO
    multa = (valor_aberto * cfg['multa_percentual'] / Decimal('100')).quantize(CENTAVO, rounding=ROUND_HALF_UP)
    juros = (valor_aberto * cfg['juros_mes_percentual'] / Decimal('100') * Decimal(dias_atraso) / Decimal('30')).quantize(
        CENTAVO, rounding=ROUND_HALF_UP)
    return multa, juros


def etapa_regua(dias_atraso: int, cfg: dict) -> str:
    if dias_atraso <= 0:
        return 'A vencer'
    if dias_atraso >= cfg['dias_protesto']:
        return 'Protesto/jurídico'
    dias = sorted(cfg['dias_cobranca'])
    etapa = 'Cobrança'
    for i, d in enumerate(dias, start=1):
        if dias_atraso >= d:
            etapa = f'Cobrança {i} (D+{d})'
    return etapa


def montar_painel(empresas_ids=None) -> dict[str, Any]:
    hoje = timezone.localdate()
    receber, pagar = _aberto('RECEBER', empresas_ids), _aberto('PAGAR', empresas_ids)

    def janela(qs, dias):
        return _metrica(qs.filter(data_vencimento__gte=hoje, data_vencimento__lte=hoje + timedelta(days=dias)))

    contas = anotar_saldos_contas_queryset(_escopo(ContaFinanceira.objects.filter(ativo=True), empresas_ids))
    saldo_bancos = ZERO
    contas_payload = []
    for c in contas:
        saldo = (c.saldo_inicial or ZERO) + (getattr(c, '_entradas_reais', ZERO) or ZERO) - (getattr(c, '_saidas_reais', ZERO) or ZERO)
        saldo_bancos += saldo
        contas_payload.append({'id': c.id, 'nome': c.nome, 'banco': c.banco or '', 'tipo': c.tipo,
                               'empresa_id': c.empresa_id, 'saldo': _d(saldo)})
    fluxo = []
    acumulado = saldo_bancos
    for i in range(0, 31):
        dia = hoje + timedelta(days=i)
        entra = receber.filter(data_vencimento=dia).aggregate(t=Sum('valor_aberto'))['t'] or ZERO
        sai = pagar.filter(data_vencimento=dia).aggregate(t=Sum('valor_aberto'))['t'] or ZERO
        acumulado += entra - sai
        fluxo.append({'data': dia.isoformat(), 'entradas': _d(entra), 'saidas': _d(sai), 'saldo_projetado': _d(acumulado)})

    vencido_rec = _metrica(receber.filter(data_vencimento__lt=hoje))
    aberto_rec = _metrica(receber)
    inadimplencia_pct = (Decimal(vencido_rec['valor']) / Decimal(aberto_rec['valor']) * 100) if Decimal(aberto_rec['valor']) > 0 else ZERO
    contratos = _escopo(ContratoFinanceiro.objects.filter(status='ATIVO'), empresas_ids)
    return {
        'referencia_data': hoje.isoformat(),
        'saldo_bancos': _d(saldo_bancos),
        'contas': contas_payload,
        'receber': {'hoje': _metrica(receber.filter(data_vencimento=hoje)), 'proximos_7': janela(receber, 7),
                    'proximos_30': janela(receber, 30), 'vencido': vencido_rec, 'em_aberto': aberto_rec},
        'pagar': {'hoje': _metrica(pagar.filter(data_vencimento=hoje)), 'proximos_7': janela(pagar, 7),
                  'proximos_30': janela(pagar, 30), 'vencido': _metrica(pagar.filter(data_vencimento__lt=hoje)),
                  'em_aberto': _metrica(pagar)},
        'inadimplencia_percentual': _d(inadimplencia_pct),
        'fluxo_30_dias': fluxo,
        'aprovacoes_pendentes': _escopo(
            AprovacaoPagamento.objects.filter(status='PENDENTE'), empresas_ids).count(),
        'aplicacoes_saldo': _d(contratos.filter(tipo='APLICACAO').aggregate(t=Sum('saldo_atual'))['t']),
        'emprestimos_saldo': _d(contratos.exclude(tipo='APLICACAO').aggregate(t=Sum('saldo_atual'))['t']),
    }


def montar_inadimplencia(empresas_ids=None) -> dict[str, Any]:
    hoje = timezone.localdate()
    qs = _aberto('RECEBER', empresas_ids).filter(data_vencimento__lt=hoje).select_related(
        'cliente', 'empresa').prefetch_related('acoes_cobranca').order_by('data_vencimento')
    faixas = {'1_30': ZERO, '31_60': ZERO, '61_90': ZERO, 'acima_90': ZERO}
    itens, devedores = [], {}
    total = total_encargos = ZERO
    cfgs: dict[int, dict] = {}
    for t in qs:
        dias = (hoje - t.data_vencimento).days
        cfg = cfgs.setdefault(t.empresa_id, config_cobranca(t.empresa_id))
        multa, juros = encargos_atraso(t.valor_aberto, dias, cfg)
        total += t.valor_aberto
        total_encargos += multa + juros
        chave = '1_30' if dias <= 30 else '31_60' if dias <= 60 else '61_90' if dias <= 90 else 'acima_90'
        faixas[chave] += t.valor_aberto
        nome = t.cliente.razao_social if t.cliente_id else (t.descricao or 'Sem cliente')
        dev = devedores.setdefault(nome, {'cliente': nome, 'valor': ZERO, 'titulos': 0, 'maior_atraso_dias': 0})
        dev['valor'] += t.valor_aberto
        dev['titulos'] += 1
        dev['maior_atraso_dias'] = max(dev['maior_atraso_dias'], dias)
        ultima = t.acoes_cobranca.first()
        itens.append({
            'titulo_id': t.id, 'numero': t.numero, 'cliente': nome, 'empresa_id': t.empresa_id,
            'vencimento': t.data_vencimento.isoformat(), 'dias_atraso': dias,
            'valor_aberto': _d(t.valor_aberto), 'multa': _d(multa), 'juros': _d(juros),
            'valor_atualizado': _d(t.valor_aberto + multa + juros),
            'etapa_regua': etapa_regua(dias, cfg),
            'ultima_acao': ({'tipo': ultima.tipo, 'canal': ultima.canal, 'data': ultima.data.isoformat(),
                             'proxima_acao_em': ultima.proxima_acao_em.isoformat() if ultima.proxima_acao_em else None}
                            if ultima else None),
        })
    top = sorted(devedores.values(), key=lambda x: x['valor'], reverse=True)[:10]
    for d in top:
        d['valor'] = _d(d['valor'])
    return {
        'referencia_data': hoje.isoformat(),
        'total_vencido': _d(total), 'total_encargos': _d(total_encargos),
        'total_atualizado': _d(total + total_encargos), 'quantidade': len(itens),
        'faixas': {k: _d(v) for k, v in faixas.items()},
        'top_devedores': top, 'itens': itens,
    }


def aprovacao_exigida(titulo: TituloFinanceiro, valor: Decimal) -> PoliticaAprovacaoPagamento | None:
    """Política ativa da empresa cujo valor mínimo foi atingido (maior alçada)."""
    return (PoliticaAprovacaoPagamento.objects.filter(
        empresa_id=titulo.empresa_id, ativa=True, valor_minimo__lte=valor)
        .order_by('-valor_minimo').first())


def pagamento_aprovado(titulo: TituloFinanceiro, valor: Decimal) -> bool:
    return titulo.aprovacoes_pagamento.filter(status='APROVADA', valor__gte=valor).exists()
