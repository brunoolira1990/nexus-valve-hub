"""CNPJ alfanumérico no módulo Fiscal (redesenho Onda 2).

Novos CNPJs têm letras nas 12 primeiras posições (padrão Receita 2026).
Nada no fiscal pode assumir "só dígitos" para CNPJ nem para a chave de
acesso (44 posições, com o CNPJ do emitente dentro): normalização mantém
[0-9A-Z], validação usa o cálculo oficial ASCII-48 módulo 11 e o dígito
verificador da chave usa o mesmo valor por caractere (para chave só
numérica o resultado é idêntico ao cálculo clássico).
"""

from __future__ import annotations

import re

from apps.cadastros.utils import normalizar_cnpj, validar_cnpj

__all__ = [
    'normalizar_cnpj',
    'validar_cnpj',
    'normalizar_chave_acesso',
    'chave_acesso_valida',
    'digito_verificador_chave',
    'cnpj_da_chave',
    'formatar_cnpj',
]


def normalizar_chave_acesso(valor: str | None) -> str:
    """44 posições [0-9A-Z] maiúsculas, sem separadores."""
    return re.sub(r'[^0-9A-Za-z]', '', str(valor or '')).upper()[:44]


def _valor(caractere: str) -> int:
    return ord(caractere) - 48


def digito_verificador_chave(chave_43: str) -> str:
    base = normalizar_chave_acesso(chave_43)
    if len(base) != 43:
        raise ValueError('Base da chave deve ter 43 posições.')
    pesos = (2, 3, 4, 5, 6, 7, 8, 9)
    soma = sum(
        _valor(c) * pesos[i % len(pesos)] for i, c in enumerate(reversed(base))
    )
    resto = soma % 11
    return '0' if resto in (0, 1) else str(11 - resto)


def chave_acesso_valida(valor: str | None) -> bool:
    chave = normalizar_chave_acesso(valor)
    if len(chave) != 44 or not chave[-1].isdigit():
        return False
    try:
        return digito_verificador_chave(chave[:43]) == chave[-1]
    except ValueError:
        return False


def cnpj_da_chave(valor: str | None) -> str:
    """CNPJ do emitente (posições 7-20) da chave de acesso."""
    chave = normalizar_chave_acesso(valor)
    return chave[6:20] if len(chave) == 44 else ''


def formatar_cnpj(valor: str | None) -> str:
    cnpj = normalizar_cnpj(str(valor or ''))
    if len(cnpj) != 14:
        return str(valor or '').strip() or '—'
    return f'{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}'
