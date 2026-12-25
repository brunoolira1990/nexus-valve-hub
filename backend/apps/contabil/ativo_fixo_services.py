"""Cálculo de depreciação linear mensal e baixa de ativo fixo."""

from __future__ import annotations

from calendar import monthrange
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from .models_ativo_fixo import AtivoFixo, DepreciacaoAtivoFixo

CENTAVO = Decimal('0.01')


def _q(valor: Decimal) -> Decimal:
    return Decimal(valor).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def depreciacao_mensal(ativo: AtivoFixo) -> Decimal:
    """Parcela linear mensal (última parcela absorve o arredondamento)."""
    if ativo.vida_util_meses <= 0:
        return Decimal('0.00')
    return _q(ativo.valor_depreciavel / ativo.vida_util_meses)


def meses_depreciados(ativo: AtivoFixo, *, ano: int, mes: int) -> int:
    """Meses de depreciação do início até a competência (inclusive)."""
    inicio = ativo.data_inicio_depreciacao
    total = (ano - inicio.year) * 12 + (mes - inicio.month) + 1
    limite = ativo.vida_util_meses
    if ativo.data_baixa:
        baixa = ativo.data_baixa
        total_baixa = (baixa.year - inicio.year) * 12 + (baixa.month - inicio.month) + 1
        limite = min(limite, max(total_baixa, 0))
    return max(0, min(total, limite))


def acumulado_ate(ativo: AtivoFixo, *, ano: int, mes: int) -> Decimal:
    meses = meses_depreciados(ativo, ano=ano, mes=mes)
    if meses >= ativo.vida_util_meses:
        return _q(ativo.valor_depreciavel)
    return _q(depreciacao_mensal(ativo) * meses)


def valor_contabil_em(ativo: AtivoFixo, *, ano: int, mes: int) -> Decimal:
    return _q(ativo.valor_aquisicao - acumulado_ate(ativo, ano=ano, mes=mes))


def _competencias(ativo: AtivoFixo, ano: int, mes: int):
    inicio = ativo.data_inicio_depreciacao
    ano_atual, mes_atual = inicio.year, inicio.month
    while (ano_atual, mes_atual) <= (ano, mes):
        yield ano_atual, mes_atual
        mes_atual += 1
        if mes_atual > 12:
            ano_atual, mes_atual = ano_atual + 1, 1


def _gerar_lancamento_rascunho(parcela: DepreciacaoAtivoFixo):
    """Lançamento contábil em rascunho da parcela (idempotente).

    Débito na conta de despesa de depreciação, crédito na conta de
    depreciação acumulada. Sem as duas contas no cadastro, não gera
    (retorna None) — a parcela continua válida para conferência.
    """
    ativo = parcela.ativo
    if not (ativo.conta_despesa_depreciacao_id
            and ativo.conta_depreciacao_acumulada_id):
        return None
    if parcela.lancamento_contabil_id:
        return parcela.lancamento_contabil
    from .models import LancamentoContabil, PartidaContabil

    referencia = f'ATIVO-{ativo.pk}-{parcela.ano:04d}{parcela.mes:02d}'
    lancamento, _ = LancamentoContabil.objects.get_or_create(
        empresa_id=ativo.empresa_id,
        origem=LancamentoContabil.Origem.ATIVO_FIXO,
        referencia=referencia,
        defaults={
            'data': fim_do_mes(parcela.ano, parcela.mes),
            'historico': (
                f'Depreciação {parcela.competencia} - '
                f'{ativo.codigo} {ativo.descricao}'
            )[:512],
            'status': LancamentoContabil.Status.RASCUNHO,
        },
    )
    if not lancamento.partidas.exists():
        centro = ativo.centro_custo.nome if ativo.centro_custo_id else ''
        PartidaContabil.objects.create(
            lancamento=lancamento,
            conta_id=ativo.conta_despesa_depreciacao_id,
            tipo=PartidaContabil.Tipo.DEBITO,
            valor=parcela.valor,
            historico=lancamento.historico,
            centro_custo=centro,
        )
        PartidaContabil.objects.create(
            lancamento=lancamento,
            conta_id=ativo.conta_depreciacao_acumulada_id,
            tipo=PartidaContabil.Tipo.CREDITO,
            valor=parcela.valor,
            historico=lancamento.historico,
            centro_custo=centro,
        )
    parcela.lancamento_contabil = lancamento
    parcela.save(update_fields=['lancamento_contabil'])
    return lancamento


@transaction.atomic
def gerar_depreciacoes(ativo: AtivoFixo, *, ano: int, mes: int) -> list:
    """Gera (idempotente) as parcelas do início até a competência.

    Parcela do mês = acumulado até o mês - acumulado até o mês anterior,
    o que faz a última parcela absorver o arredondamento e o acumulado
    fechar exatamente no valor depreciável.
    """
    if ativo.status == AtivoFixo.Status.BAIXADO and ativo.data_baixa:
        # Não deprecia depois da baixa.
        if (ano, mes) > (ativo.data_baixa.year, ativo.data_baixa.month):
            ano, mes = ativo.data_baixa.year, ativo.data_baixa.month
    criadas = []
    anterior = Decimal('0.00')
    for ano_c, mes_c in _competencias(ativo, ano, mes):
        acumulado = acumulado_ate(ativo, ano=ano_c, mes=mes_c)
        valor = _q(acumulado - anterior)
        anterior = acumulado
        if valor <= 0:
            continue
        parcela, criada = DepreciacaoAtivoFixo.objects.get_or_create(
            ativo=ativo, ano=ano_c, mes=mes_c,
            defaults={
                'valor': valor,
                'acumulado': acumulado,
                'valor_contabil': _q(ativo.valor_aquisicao - acumulado),
            },
        )
        _gerar_lancamento_rascunho(parcela)
        if criada:
            criadas.append(parcela)
    if (
        ativo.status == AtivoFixo.Status.ATIVO
        and meses_depreciados(ativo, ano=ano, mes=mes) >= ativo.vida_util_meses
    ):
        ativo.status = AtivoFixo.Status.TOTALMENTE_DEPRECIADO
        ativo.save(update_fields=['status', 'atualizado_em'])
    return criadas


@transaction.atomic
def gerar_depreciacoes_empresa(*, empresa_id, ano: int, mes: int) -> dict:
    """Gera a depreciação do mês para todos os ativos da empresa."""
    ativos = AtivoFixo.objects.filter(empresa_id=empresa_id).exclude(
        status=AtivoFixo.Status.BAIXADO,
    )
    total_parcelas = 0
    total_valor = Decimal('0.00')
    lancamentos = 0
    for ativo in ativos:
        gerar_depreciacoes(ativo, ano=ano, mes=mes)
        parcela = ativo.depreciacoes.filter(ano=ano, mes=mes).first()
        if parcela is not None:
            total_parcelas += 1
            total_valor += parcela.valor
            if parcela.lancamento_contabil_id:
                lancamentos += 1
    return {
        'competencia': f'{ano:04d}-{mes:02d}',
        'parcelas_do_mes': total_parcelas,
        'valor_do_mes': _q(total_valor),
        'lancamentos_rascunho_do_mes': lancamentos,
    }


@transaction.atomic
def baixar_ativo(ativo: AtivoFixo, *, data_baixa: date, motivo: str,
                 valor_alienacao=Decimal('0')) -> AtivoFixo:
    if ativo.status == AtivoFixo.Status.BAIXADO:
        raise ValidationError('Ativo já baixado.')
    if data_baixa < ativo.data_aquisicao:
        raise ValidationError({'data_baixa': 'Anterior à aquisição.'})
    if motivo not in AtivoFixo.MotivoBaixa.values:
        raise ValidationError({'motivo_baixa': 'Motivo de baixa inválido.'})
    ativo.data_baixa = data_baixa
    ativo.motivo_baixa = motivo
    ativo.valor_alienacao = Decimal(valor_alienacao)
    ativo.status = AtivoFixo.Status.BAIXADO
    ativo.save(update_fields=[
        'data_baixa', 'motivo_baixa', 'valor_alienacao', 'status',
        'atualizado_em',
    ])
    # Fecha a depreciação até o mês da baixa.
    gerar_depreciacoes(ativo, ano=data_baixa.year, mes=data_baixa.month)
    return ativo


def resultado_baixa(ativo: AtivoFixo) -> Decimal | None:
    """Ganho/perda na baixa: alienação - valor contábil na baixa."""
    if not ativo.data_baixa:
        return None
    contabil = valor_contabil_em(
        ativo, ano=ativo.data_baixa.year, mes=ativo.data_baixa.month,
    )
    return _q(ativo.valor_alienacao - contabil)


def fim_do_mes(ano: int, mes: int) -> date:
    return date(ano, mes, monthrange(ano, mes)[1])
