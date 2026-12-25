"""Cliente do helper de administração do servidor de e-mail.

O ERP nunca mexe direto nos arquivos do Postfix/Dovecot nem guarda a
senha mestra do servidor. Quem gerencia caixas do servidor (criar, trocar
senha, apagar, redirecionamentos, uso) é um helper pequeno rodando NO
servidor de e-mail (código em ``deploy/email-helper/``), chamado por HTTPS
com token (``EMAIL_HELPER_URL`` / ``EMAIL_HELPER_TOKEN`` no ambiente).

Sem helper configurado, a tela admin mostra o estado e as ações retornam
503 com instrução — nada é fingido.
"""

import json
import urllib.error
import urllib.request

from django.conf import settings


class HelperNaoConfigurado(Exception):
    pass


class ErroHelper(Exception):
    pass


def configurado() -> bool:
    return bool(getattr(settings, 'EMAIL_HELPER_URL', '') and getattr(settings, 'EMAIL_HELPER_TOKEN', ''))


def _chamar(metodo: str, caminho: str, corpo: dict | None = None) -> dict:
    if not configurado():
        raise HelperNaoConfigurado(
            'Helper do servidor de e-mail não configurado neste ambiente '
            '(EMAIL_HELPER_URL/EMAIL_HELPER_TOKEN). Instale deploy/email-helper '
            'no servidor de e-mail e configure o ambiente do ERP.'
        )
    url = settings.EMAIL_HELPER_URL.rstrip('/') + caminho
    dados = json.dumps(corpo).encode() if corpo is not None else None
    requisicao = urllib.request.Request(url, data=dados, method=metodo)
    requisicao.add_header('Authorization', f'Bearer {settings.EMAIL_HELPER_TOKEN}')
    requisicao.add_header('Content-Type', 'application/json')
    try:
        with urllib.request.urlopen(requisicao, timeout=20) as resposta:
            return json.loads(resposta.read().decode() or '{}')
    except urllib.error.HTTPError as exc:
        try:
            detalhe = json.loads(exc.read().decode() or '{}').get('erro', '')
        except Exception:
            detalhe = ''
        raise ErroHelper(detalhe or f'Helper respondeu HTTP {exc.code}.') from exc
    except OSError as exc:
        raise ErroHelper('Não foi possível falar com o helper do servidor de e-mail.') from exc


def status_servidor() -> dict:
    if not configurado():
        return {'configurado': False, 'online': False}
    try:
        dados = _chamar('GET', '/status')
        return {'configurado': True, 'online': True, **dados}
    except ErroHelper as exc:
        return {'configurado': True, 'online': False, 'erro': str(exc)}


def listar_caixas_servidor() -> dict:
    return _chamar('GET', '/caixas')


def criar_caixa_servidor(endereco: str, senha: str) -> dict:
    return _chamar('POST', '/caixas', {'endereco': endereco, 'senha': senha})


def trocar_senha_servidor(endereco: str, senha: str) -> dict:
    return _chamar('POST', '/caixas/senha', {'endereco': endereco, 'senha': senha})


def apagar_caixa_servidor(endereco: str, apagar_mensagens: bool = False) -> dict:
    return _chamar('POST', '/caixas/apagar', {
        'endereco': endereco, 'apagar_mensagens': apagar_mensagens,
    })


def listar_redirecionamentos() -> dict:
    return _chamar('GET', '/redirecionamentos')


def salvar_redirecionamento(origem: str, destinos: list[str]) -> dict:
    return _chamar('POST', '/redirecionamentos', {'origem': origem, 'destinos': destinos})


def apagar_redirecionamento(origem: str) -> dict:
    return _chamar('POST', '/redirecionamentos/apagar', {'origem': origem})
