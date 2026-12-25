"""Cálculo de sobra e fluxo da ordem de corte.

Barra: sobra (mm por barra) = comprimento original
  - soma(comprimento_i x qtd_i) - perda_corte x nº de cortes.
  Nº de cortes = total de peças (cada peça exige um corte; a última
  peça pode aproveitar a ponta, mas a regra conservadora cobra todos).
Chapa: sobra em área (mm² por chapa) = área original
  - soma(largura_i x comprimento_i x qtd_i); kerf não aplicado.
Sobra negativa = plano inviável (ValidationError ao validar/concluir).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import MovimentacaoEstoqueManual, TipoMovimentacaoEstoqueManual
from .models_ordem_corte import OrdemCorte

TRES_CASAS = Decimal('0.001')


def _q(valor: Decimal) -> Decimal:
    return Decimal(valor).quantize(TRES_CASAS, rounding=ROUND_HALF_UP)


def calcular_sobra(ordem: OrdemCorte) -> dict:
    itens = list(ordem.itens.all())
    total_pecas = sum(i.quantidade for i in itens)
    if ordem.tipo_material == OrdemCorte.TipoMaterial.CHAPA:
        area_original = ordem.largura_original_mm * ordem.comprimento_original_mm
        area_cortada = sum(
            (i.largura_mm * i.comprimento_mm * i.quantidade for i in itens),
            Decimal('0'),
        )
        sobra = area_original - area_cortada
        aproveitamento = (
            (area_cortada / area_original * Decimal('100'))
            if area_original else Decimal('0')
        )
        return {
            'tipo_material': ordem.tipo_material,
            'total_pecas': total_pecas,
            'area_original_mm2': _q(area_original),
            'area_cortada_mm2': _q(area_cortada),
            'sobra_mm2': _q(sobra),
            'sobra_total_mm2': _q(sobra * ordem.quantidade_original),
            'aproveitamento_percentual': aproveitamento.quantize(
                Decimal('0.01'), rounding=ROUND_HALF_UP,
            ),
            'viavel': sobra >= 0,
        }
    cortado = sum(
        (i.comprimento_mm * i.quantidade for i in itens), Decimal('0'),
    )
    perda = ordem.perda_corte_mm * total_pecas
    sobra = ordem.comprimento_original_mm - cortado - perda
    aproveitamento = (
        (cortado / ordem.comprimento_original_mm * Decimal('100'))
        if ordem.comprimento_original_mm else Decimal('0')
    )
    return {
        'tipo_material': ordem.tipo_material,
        'total_pecas': total_pecas,
        'comprimento_cortado_mm': _q(cortado),
        'perda_corte_total_mm': _q(perda),
        'sobra_mm': _q(sobra),
        'sobra_total_mm': _q(sobra * ordem.quantidade_original),
        'aproveitamento_percentual': aproveitamento.quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP,
        ),
        'viavel': sobra >= 0,
    }


def validar_plano(ordem: OrdemCorte) -> dict:
    if not ordem.itens.exists():
        raise ValidationError('Ordem de corte sem itens.')
    if ordem.comprimento_original_mm <= 0:
        raise ValidationError(
            {'comprimento_original_mm': 'Informe a medida original.'}
        )
    if (
        ordem.tipo_material == OrdemCorte.TipoMaterial.CHAPA
        and ordem.largura_original_mm <= 0
    ):
        raise ValidationError(
            {'largura_original_mm': 'Chapa exige largura original.'}
        )
    sobra = calcular_sobra(ordem)
    if not sobra['viavel']:
        raise ValidationError(
            'Plano de corte inviável: peças + perda excedem a medida '
            'original (sobra negativa).'
        )
    return sobra


_TRANSICOES = {
    OrdemCorte.Status.ABERTA: {
        OrdemCorte.Status.EM_CORTE, OrdemCorte.Status.CANCELADA,
    },
    OrdemCorte.Status.EM_CORTE: {
        OrdemCorte.Status.CONCLUIDA, OrdemCorte.Status.CANCELADA,
    },
    OrdemCorte.Status.CONCLUIDA: set(),
    OrdemCorte.Status.CANCELADA: set(),
}


@transaction.atomic
def transicionar(ordem: OrdemCorte, *, novo_status: str, usuario=None) -> OrdemCorte:
    if novo_status not in _TRANSICOES.get(ordem.status, set()):
        raise ValidationError(
            f'Transição {ordem.status} -> {novo_status} não permitida.'
        )
    if novo_status in (OrdemCorte.Status.EM_CORTE, OrdemCorte.Status.CONCLUIDA):
        validar_plano(ordem)
    ordem.status = novo_status
    campos = ['status', 'atualizado_em']
    if novo_status == OrdemCorte.Status.CONCLUIDA:
        ordem.concluida_em = timezone.now()
        campos.append('concluida_em')
        if ordem.baixar_estoque and not ordem.estoque_baixado:
            MovimentacaoEstoqueManual.objects.create(
                empresa_id=ordem.empresa_id,
                produto_id=ordem.produto_id,
                tipo=TipoMovimentacaoEstoqueManual.BAIXA_CORTE,
                quantidade_assinada=-ordem.quantidade_original,
                motivo=f'Ordem de corte {ordem.numero}',
                criado_por=usuario,
            )
            ordem.estoque_baixado = True
            campos.append('estoque_baixado')
    ordem.save(update_fields=campos)
    return ordem
