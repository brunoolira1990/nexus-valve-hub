"""Criptografia das senhas de caixa (Fernet).

Chave: ``EMAIL_CAIXA_CHAVE`` do ambiente (recomendado em produção, uma
chave Fernet própria). Sem ela, deriva do ``SECRET_KEY`` — funciona, mas
trocar o SECRET_KEY invalida as senhas guardadas (usuário recadastra).
Nunca logar senha nem chave.
"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


def _fernet() -> Fernet:
    chave = getattr(settings, 'EMAIL_CAIXA_CHAVE', '') or ''
    if chave:
        return Fernet(chave.encode() if isinstance(chave, str) else chave)
    derivada = base64.urlsafe_b64encode(
        hashlib.sha256(f'emails-caixa::{settings.SECRET_KEY}'.encode()).digest()
    )
    return Fernet(derivada)


def criptografar(texto: str) -> str:
    return _fernet().encrypt(texto.encode()).decode()


def descriptografar(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except (InvalidToken, ValueError):
        return ''
