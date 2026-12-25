#!/usr/bin/env python3
"""Helper de administração do servidor de e-mail (Nexus/Vex).

Roda NO servidor de e-mail (Postfix + Dovecot passwd-file), atrás de
HTTPS (nginx) ou só localhost, e é chamado pelo ERP com token Bearer.
Gerencia caixas (criar/trocar senha/apagar), redirecionamentos
(virtual_aliases) e uso de espaço — com validação, backup antes de cada
escrita, escrita atômica e postmap. Senha só entra, vira hash
SHA512-CRYPT via doveadm e nunca é logada nem devolvida.

Ambiente:
  MAIL_HELPER_TOKEN   token Bearer (obrigatório, longo e aleatório)
  MAIL_HELPER_BIND    padrão 127.0.0.1
  MAIL_HELPER_PORT    padrão 8765
Somente biblioteca padrão do Python 3.
"""

import hmac
import json
import os
import re
import shutil
import subprocess
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TOKEN = os.environ.get('MAIL_HELPER_TOKEN', '')
BIND = os.environ.get('MAIL_HELPER_BIND', '127.0.0.1')
PORT = int(os.environ.get('MAIL_HELPER_PORT', '8765'))

DOVECOT_USERS = Path('/etc/dovecot/users')
VIRTUAL_DOMAINS = Path('/etc/postfix/virtual_domains')
VIRTUAL_MAILBOXES = Path('/etc/postfix/virtual_mailboxes')
VIRTUAL_ALIASES = Path('/etc/postfix/virtual_aliases')
SENDER_LOGIN_MAPS = Path('/etc/postfix/sender_login_maps')
VHOSTS_BASE = Path('/var/mail/vhosts')
VMAIL_UID = 5000
VMAIL_GID = 5000

RE_ENDERECO = re.compile(r'^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$')


class ErroHelper(Exception):
    def __init__(self, mensagem, status=400):
        super().__init__(mensagem)
        self.status = status


def _ler_linhas(caminho: Path) -> list[str]:
    return caminho.read_text(encoding='utf-8').splitlines() if caminho.exists() else []


def _escrever_atomico(caminho: Path, linhas: list[str]) -> None:
    """Backup + escrita atômica preservando dono/modo do arquivo."""
    stat = caminho.stat()
    backup = caminho.with_name(caminho.name + '.bak-helper')
    shutil.copy2(caminho, backup)
    fd, temporario = tempfile.mkstemp(dir=str(caminho.parent), prefix=caminho.name + '.')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as arquivo:
            arquivo.write('\n'.join(linhas).rstrip('\n') + '\n')
        os.chown(temporario, stat.st_uid, stat.st_gid)
        os.chmod(temporario, stat.st_mode)
        os.replace(temporario, caminho)
    except BaseException:
        if os.path.exists(temporario):
            os.unlink(temporario)
        raise


def _postmap(caminho: Path) -> None:
    subprocess.run(['postmap', str(caminho)], check=True, capture_output=True, timeout=30)


def _dominios() -> list[str]:
    dominios = []
    for linha in _ler_linhas(VIRTUAL_DOMAINS):
        partes = linha.split()
        if partes and not linha.lstrip().startswith('#'):
            dominios.append(partes[0].lower())
    return dominios


def _validar_endereco(endereco: str) -> str:
    endereco = (endereco or '').strip().lower()
    if not RE_ENDERECO.match(endereco):
        raise ErroHelper('Endereço de e-mail inválido.')
    dominio = endereco.rsplit('@', 1)[1]
    if dominio not in _dominios():
        raise ErroHelper(f'Domínio {dominio} não é atendido por este servidor.')
    return endereco


def _caixas() -> list[dict]:
    caixas = []
    for linha in _ler_linhas(DOVECOT_USERS):
        if not linha or linha.startswith('#') or ':' not in linha:
            continue
        campos = linha.split(':')
        endereco = campos[0].strip().lower()
        home = campos[5] if len(campos) > 5 else ''
        uso = None
        if home and Path(home).exists():
            uso = sum(
                arquivo.stat().st_size
                for arquivo in Path(home).rglob('*') if arquivo.is_file()
            )
        caixas.append({
            'endereco': endereco,
            'dominio': endereco.rsplit('@', 1)[-1],
            'uso_bytes': uso,
        })
    return sorted(caixas, key=lambda c: c['endereco'])


def _hash_senha(senha: str) -> str:
    if len(senha or '') < 8:
        raise ErroHelper('Senha precisa ter ao menos 8 caracteres.')
    resultado = subprocess.run(
        ['doveadm', 'pw', '-s', 'SHA512-CRYPT', '-p', senha],
        check=True, capture_output=True, text=True, timeout=30,
    )
    return resultado.stdout.strip()


def _linha_usuario(endereco: str, hash_senha: str) -> str:
    local, dominio = endereco.split('@', 1)
    home = VHOSTS_BASE / dominio / local
    return f'{endereco}:{hash_senha}:{VMAIL_UID}:{VMAIL_GID}::{home}::'


def criar_caixa(endereco: str, senha: str) -> dict:
    endereco = _validar_endereco(endereco)
    if any(c['endereco'] == endereco for c in _caixas()):
        raise ErroHelper('Caixa já existe.', status=409)
    local, dominio = endereco.split('@', 1)
    hash_senha = _hash_senha(senha)

    linhas = _ler_linhas(DOVECOT_USERS)
    linhas.append(_linha_usuario(endereco, hash_senha))
    _escrever_atomico(DOVECOT_USERS, linhas)

    mailboxes = _ler_linhas(VIRTUAL_MAILBOXES)
    if not any(l.split()[:1] == [endereco] for l in mailboxes if l.strip()):
        mailboxes.append(f'{endereco} {dominio}/{local}/')
        _escrever_atomico(VIRTUAL_MAILBOXES, mailboxes)
        _postmap(VIRTUAL_MAILBOXES)

    sender = _ler_linhas(SENDER_LOGIN_MAPS)
    if not any(l.split()[:1] == [endereco] for l in sender if l.strip()):
        sender.append(f'{endereco} {endereco}')
        _escrever_atomico(SENDER_LOGIN_MAPS, sender)
        _postmap(SENDER_LOGIN_MAPS)

    home = VHOSTS_BASE / dominio / local
    home.mkdir(parents=True, exist_ok=True)
    for caminho in [home.parent, home]:
        os.chown(caminho, VMAIL_UID, VMAIL_GID)
    return {'ok': True, 'endereco': endereco}


def trocar_senha(endereco: str, senha: str) -> dict:
    endereco = _validar_endereco(endereco)
    hash_senha = _hash_senha(senha)
    linhas = _ler_linhas(DOVECOT_USERS)
    trocou = False
    novas = []
    for linha in linhas:
        if linha.split(':')[0].strip().lower() == endereco and ':' in linha:
            novas.append(_linha_usuario(endereco, hash_senha))
            trocou = True
        else:
            novas.append(linha)
    if not trocou:
        raise ErroHelper('Caixa não encontrada.', status=404)
    _escrever_atomico(DOVECOT_USERS, novas)
    return {'ok': True, 'endereco': endereco}


def apagar_caixa(endereco: str, apagar_mensagens: bool = False) -> dict:
    endereco = _validar_endereco(endereco)
    local, dominio = endereco.split('@', 1)
    linhas = _ler_linhas(DOVECOT_USERS)
    novas = [l for l in linhas if l.split(':')[0].strip().lower() != endereco]
    if len(novas) == len(linhas):
        raise ErroHelper('Caixa não encontrada.', status=404)
    _escrever_atomico(DOVECOT_USERS, novas)
    for caminho in (VIRTUAL_MAILBOXES, SENDER_LOGIN_MAPS):
        linhas_map = _ler_linhas(caminho)
        filtradas = [
            l for l in linhas_map
            if not l.strip() or l.lstrip().startswith('#') or l.split()[0].lower() != endereco
        ]
        if len(filtradas) != len(linhas_map):
            _escrever_atomico(caminho, filtradas)
            _postmap(caminho)
    mensagens_apagadas = False
    if apagar_mensagens:
        home = VHOSTS_BASE / dominio / local
        if home.exists() and VHOSTS_BASE in home.parents:
            shutil.rmtree(home)
            mensagens_apagadas = True
    return {'ok': True, 'endereco': endereco, 'mensagens_apagadas': mensagens_apagadas}


def _redirecionamentos() -> list[dict]:
    resultado = []
    for linha in _ler_linhas(VIRTUAL_ALIASES):
        if not linha.strip() or linha.lstrip().startswith('#'):
            continue
        partes = linha.split(None, 1)
        if len(partes) == 2:
            destinos = [d.strip() for d in partes[1].split(',') if d.strip()]
            resultado.append({'origem': partes[0].lower(), 'destinos': destinos})
    return sorted(resultado, key=lambda r: r['origem'])


def salvar_redirecionamento(origem: str, destinos: list[str]) -> dict:
    origem = _validar_endereco(origem)
    destinos_limpos = []
    for destino in destinos or []:
        destino = (destino or '').strip().lower()
        if not RE_ENDERECO.match(destino):
            raise ErroHelper(f'Destino inválido: {destino}')
        destinos_limpos.append(destino)
    if not destinos_limpos:
        raise ErroHelper('Informe ao menos um destino.')
    linhas = [
        l for l in _ler_linhas(VIRTUAL_ALIASES)
        if not l.strip() or l.lstrip().startswith('#') or l.split()[0].lower() != origem
    ]
    linhas.append(f"{origem} {', '.join(destinos_limpos)}")
    _escrever_atomico(VIRTUAL_ALIASES, linhas)
    _postmap(VIRTUAL_ALIASES)
    return {'ok': True, 'origem': origem, 'destinos': destinos_limpos}


def apagar_redirecionamento(origem: str) -> dict:
    origem = _validar_endereco(origem)
    linhas = _ler_linhas(VIRTUAL_ALIASES)
    novas = [
        l for l in linhas
        if not l.strip() or l.lstrip().startswith('#') or l.split()[0].lower() != origem
    ]
    if len(novas) == len(linhas):
        raise ErroHelper('Redirecionamento não encontrado.', status=404)
    _escrever_atomico(VIRTUAL_ALIASES, novas)
    _postmap(VIRTUAL_ALIASES)
    return {'ok': True, 'origem': origem}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, formato, *args):  # sem corpo/senha no log
        print(f'{self.command} {self.path}')

    def _responder(self, status_http: int, dados: dict) -> None:
        corpo = json.dumps(dados).encode()
        self.send_response(status_http)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _autorizado(self) -> bool:
        if not TOKEN:
            return False
        cabecalho = self.headers.get('Authorization', '')
        return hmac.compare_digest(cabecalho, f'Bearer {TOKEN}')

    def _corpo(self) -> dict:
        tamanho = int(self.headers.get('Content-Length') or 0)
        if tamanho <= 0 or tamanho > 65536:
            return {}
        try:
            return json.loads(self.rfile.read(tamanho).decode() or '{}')
        except (ValueError, UnicodeDecodeError):
            return {}

    def _tratar(self, metodo: str) -> None:
        if not self._autorizado():
            self._responder(401, {'erro': 'Não autorizado.'})
            return
        corpo = self._corpo() if metodo == 'POST' else {}
        try:
            if metodo == 'GET' and self.path == '/status':
                caixas = _caixas()
                self._responder(200, {
                    'dominios': _dominios(),
                    'caixas': len(caixas),
                    'uso_bytes': sum(c['uso_bytes'] or 0 for c in caixas),
                })
            elif metodo == 'GET' and self.path == '/caixas':
                self._responder(200, {'caixas': _caixas(), 'dominios': _dominios()})
            elif metodo == 'POST' and self.path == '/caixas':
                self._responder(201, criar_caixa(corpo.get('endereco', ''), corpo.get('senha', '')))
            elif metodo == 'POST' and self.path == '/caixas/senha':
                self._responder(200, trocar_senha(corpo.get('endereco', ''), corpo.get('senha', '')))
            elif metodo == 'POST' and self.path == '/caixas/apagar':
                self._responder(200, apagar_caixa(
                    corpo.get('endereco', ''), bool(corpo.get('apagar_mensagens')),
                ))
            elif metodo == 'GET' and self.path == '/redirecionamentos':
                self._responder(200, {'redirecionamentos': _redirecionamentos()})
            elif metodo == 'POST' and self.path == '/redirecionamentos':
                self._responder(200, salvar_redirecionamento(
                    corpo.get('origem', ''), corpo.get('destinos') or [],
                ))
            elif metodo == 'POST' and self.path == '/redirecionamentos/apagar':
                self._responder(200, apagar_redirecionamento(corpo.get('origem', '')))
            else:
                self._responder(404, {'erro': 'Rota não encontrada.'})
        except ErroHelper as exc:
            self._responder(exc.status, {'erro': str(exc)})
        except subprocess.CalledProcessError:
            self._responder(500, {'erro': 'Comando do servidor de e-mail falhou.'})

    def do_GET(self):
        self._tratar('GET')

    def do_POST(self):
        self._tratar('POST')


if __name__ == '__main__':
    if not TOKEN:
        raise SystemExit('MAIL_HELPER_TOKEN é obrigatório.')
    ThreadingHTTPServer((BIND, PORT), Handler).serve_forever()
