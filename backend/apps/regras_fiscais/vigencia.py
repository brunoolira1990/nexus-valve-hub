"""Helpers puros de validação de vigência temporal e detecção de sobreposição."""

from __future__ import annotations

from datetime import date

from django.core.exceptions import ValidationError


def validar_ordem_vigencia(
    vigencia_inicio: date | None,
    vigencia_fim: date | None,
) -> None:
    """Garante que `vigencia_fim >= vigencia_inicio` quando ambas estiverem informadas."""
    if vigencia_inicio and vigencia_fim and vigencia_fim < vigencia_inicio:
        raise ValidationError(
            {
                'vigencia_fim': (
                    'A data final de vigência não pode ser anterior à data inicial.'
                ),
            },
        )


def faixas_vigencia_sobrepoem(
    inicio_a: date | None,
    fim_a: date | None,
    inicio_b: date | None,
    fim_b: date | None,
) -> bool:
    """
    Retorna True quando duas faixas fechadas/abertas `[inicio, fim]` se intersectam.

    Convenção:
    - `inicio=None` representa `-infinito` (vigente desde sempre).
    - `fim=None` representa `+infinito` (vigência em aberto).
    """
    if inicio_a is not None and fim_b is not None and inicio_a > fim_b:
        return False
    if inicio_b is not None and fim_a is not None and inicio_b > fim_a:
        return False
    return True


def data_dentro_da_vigencia(
    data_ref: date,
    vigencia_inicio: date | None,
    vigencia_fim: date | None,
) -> bool:
    """Retorna True se `data_ref` cai dentro de `[vigencia_inicio, vigencia_fim]`."""
    if vigencia_inicio is not None and data_ref < vigencia_inicio:
        return False
    if vigencia_fim is not None and data_ref > vigencia_fim:
        return False
    return True
