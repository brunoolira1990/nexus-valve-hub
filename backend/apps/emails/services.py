"""Cliente IMAP/SMTP do módulo de E-mails (somente biblioteca padrão).

Ler, buscar, responder, encaminhar, mover, excluir, estrelar, anexos e
enviar como a caixa do próprio usuário, com assinatura por caixa. As
credenciais são as que o usuário cadastrou na caixa dele (descriptografadas
em memória, nunca logadas).
"""

from __future__ import annotations

import email
import imaplib
import re
import smtplib
import ssl
from datetime import timezone
from email import policy
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.utils import formataddr, getaddresses, parsedate_to_datetime

TIMEOUT = 25
PASTAS_PADRAO = {
    'INBOX': 'Caixa de entrada',
    'Sent': 'Enviados',
    'INBOX.Sent': 'Enviados',
    'Drafts': 'Rascunhos',
    'INBOX.Drafts': 'Rascunhos',
    'Trash': 'Lixeira',
    'INBOX.Trash': 'Lixeira',
    'Junk': 'Spam',
    'INBOX.Junk': 'Spam',
    'Archive': 'Arquivo',
    'INBOX.Archive': 'Arquivo',
}


class ErroEmail(Exception):
    """Erro amigável de IMAP/SMTP (sem credencial na mensagem)."""


def _decodificar(valor) -> str:
    if not valor:
        return ''
    try:
        return str(make_header(decode_header(str(valor))))
    except Exception:
        return str(valor)


def _enderecos(valor) -> list[dict]:
    resultado = []
    for nome, endereco in getaddresses([valor or '']):
        if endereco:
            resultado.append({'nome': _decodificar(nome), 'endereco': endereco})
    return resultado


def _data_iso(msg) -> str | None:
    bruto = msg.get('Date')
    if not bruto:
        return None
    try:
        data = parsedate_to_datetime(bruto)
    except (TypeError, ValueError):
        return None
    if data.tzinfo is None:
        data = data.replace(tzinfo=timezone.utc)
    return data.isoformat()


def conectar_imap(caixa) -> imaplib.IMAP4:
    senha = caixa.senha()
    if not senha:
        raise ErroEmail('Caixa sem senha cadastrada. Informe a senha em Minhas caixas.')
    try:
        if caixa.imap_ssl:
            conexao = imaplib.IMAP4_SSL(
                caixa.imap_host, caixa.imap_porta,
                ssl_context=ssl.create_default_context(), timeout=TIMEOUT,
            )
        else:
            conexao = imaplib.IMAP4(caixa.imap_host, caixa.imap_porta, timeout=TIMEOUT)
            conexao.starttls(ssl.create_default_context())
        conexao.login(caixa.login_efetivo, senha)
    except imaplib.IMAP4.error as exc:
        raise ErroEmail(f'IMAP recusou a conexão/login de {caixa.endereco}: {exc}') from exc
    except OSError as exc:
        raise ErroEmail(f'Não foi possível conectar no IMAP {caixa.imap_host}:{caixa.imap_porta}.') from exc
    return conexao


def _pastas(conexao) -> list[dict]:
    status, linhas = conexao.list()
    pastas = []
    if status != 'OK':
        return [{'nome': 'INBOX', 'rotulo': 'Caixa de entrada', 'nao_lidas': None}]
    for linha in linhas or []:
        texto = linha.decode('utf-8', 'replace') if isinstance(linha, bytes) else str(linha)
        match = re.search(r'"([^"]*)"\s*$', texto) or re.search(r'\s(\S+)\s*$', texto)
        if not match:
            continue
        nome = match.group(1)
        rotulo = PASTAS_PADRAO.get(nome) or nome.rsplit('.', 1)[-1].rsplit('/', 1)[-1]
        pastas.append({'nome': nome, 'rotulo': rotulo, 'nao_lidas': None})
    if not any(p['nome'] == 'INBOX' for p in pastas):
        pastas.insert(0, {'nome': 'INBOX', 'rotulo': 'Caixa de entrada', 'nao_lidas': None})
    ordem = {'INBOX': 0, 'Sent': 1, 'INBOX.Sent': 1, 'Drafts': 2, 'INBOX.Drafts': 2,
             'Trash': 3, 'INBOX.Trash': 3, 'Junk': 4, 'INBOX.Junk': 4}
    pastas.sort(key=lambda p: (ordem.get(p['nome'], 9), p['rotulo'].lower()))
    return pastas


def listar_pastas(caixa) -> list[dict]:
    conexao = conectar_imap(caixa)
    try:
        pastas = _pastas(conexao)
        for pasta in pastas:
            try:
                status, dados = conexao.status(f'"{pasta["nome"]}"', '(UNSEEN MESSAGES)')
                if status == 'OK' and dados and dados[0]:
                    texto = dados[0].decode('utf-8', 'replace')
                    unseen = re.search(r'UNSEEN\s+(\d+)', texto)
                    total = re.search(r'MESSAGES\s+(\d+)', texto)
                    pasta['nao_lidas'] = int(unseen.group(1)) if unseen else 0
                    pasta['total'] = int(total.group(1)) if total else 0
            except imaplib.IMAP4.error:
                pasta['nao_lidas'] = None
        return pastas
    finally:
        _fechar(conexao)


def _fechar(conexao) -> None:
    try:
        conexao.logout()
    except Exception:
        pass


def _resumo_mensagem(caixa, pasta: str, uid: str, bruto: bytes, flags: str) -> dict:
    msg = email.message_from_bytes(bruto, policy=policy.default)
    anexos = 0
    trecho = ''
    if msg.is_multipart():
        for parte in msg.walk():
            disp = str(parte.get_content_disposition() or '')
            if disp == 'attachment':
                anexos += 1
            elif parte.get_content_type() == 'text/plain' and not trecho:
                try:
                    trecho = parte.get_content()
                except Exception:
                    trecho = ''
    else:
        try:
            trecho = msg.get_content() if msg.get_content_type() == 'text/plain' else ''
        except Exception:
            trecho = ''
    trecho = re.sub(r'\s+', ' ', trecho or '').strip()[:220]
    remetentes = _enderecos(str(msg.get('From', '')))
    return {
        'caixa_id': caixa.pk,
        'caixa_endereco': caixa.endereco,
        'caixa_cor': caixa.cor,
        'empresa_id': caixa.empresa_id,
        'pasta': pasta,
        'uid': uid,
        'assunto': _decodificar(str(msg.get('Subject', '') or '(sem assunto)')),
        'remetente': remetentes[0] if remetentes else {'nome': '', 'endereco': ''},
        'destinatarios': _enderecos(str(msg.get('To', ''))),
        'data': _data_iso(msg),
        'trecho': trecho,
        'lida': '\\Seen' in flags,
        'estrela': '\\Flagged' in flags,
        'respondida': '\\Answered' in flags,
        'anexos': anexos,
        'message_id': str(msg.get('Message-ID', '') or ''),
    }


def listar_mensagens(caixa, pasta='INBOX', busca='', limite=50, deslocamento=0) -> dict:
    conexao = conectar_imap(caixa)
    try:
        status, _ = conexao.select(f'"{pasta}"', readonly=True)
        if status != 'OK':
            raise ErroEmail(f'Pasta não encontrada: {pasta}')
        criterio = ['ALL']
        if busca:
            termo = busca.replace('"', ' ').strip()
            criterio = ['OR', 'OR', 'SUBJECT', f'"{termo}"', 'FROM', f'"{termo}"', 'TEXT', f'"{termo}"']
        status, dados = conexao.uid('SEARCH', None, *criterio)
        if status != 'OK':
            raise ErroEmail('Busca IMAP falhou.')
        uids = (dados[0] or b'').decode().split()
        uids.reverse()  # mais recentes primeiro
        total = len(uids)
        pagina = uids[deslocamento:deslocamento + limite]
        mensagens = []
        for uid in pagina:
            status, fetched = conexao.uid(
                'FETCH', uid, '(FLAGS BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT DATE MESSAGE-ID)] BODY.PEEK[TEXT]<0.2048>)'
            )
            if status != 'OK' or not fetched:
                continue
            flags = ''
            bruto = b''
            for item in fetched:
                if isinstance(item, tuple):
                    meta = item[0].decode('utf-8', 'replace') if isinstance(item[0], bytes) else str(item[0])
                    flags_match = re.search(r'FLAGS \(([^)]*)\)', meta)
                    if flags_match:
                        flags = flags_match.group(1)
                    bruto += item[1] or b''
            if bruto:
                mensagens.append(_resumo_mensagem(caixa, pasta, uid, bruto, flags))
        return {'total': total, 'mensagens': mensagens}
    finally:
        _fechar(conexao)


def _partes_anexo(msg):
    anexos = []
    indice = 0
    for parte in msg.walk():
        if parte.get_content_maintype() == 'multipart':
            continue
        disp = str(parte.get_content_disposition() or '')
        nome = parte.get_filename()
        if disp == 'attachment' or nome:
            anexos.append((indice, parte))
        indice += 1
    return anexos


def obter_mensagem(caixa, pasta: str, uid: str, marcar_lida=True) -> dict:
    conexao = conectar_imap(caixa)
    try:
        status, _ = conexao.select(f'"{pasta}"', readonly=not marcar_lida)
        if status != 'OK':
            raise ErroEmail(f'Pasta não encontrada: {pasta}')
        status, fetched = conexao.uid('FETCH', uid, '(FLAGS RFC822)')
        if status != 'OK' or not fetched or not isinstance(fetched[0], tuple):
            raise ErroEmail('Mensagem não encontrada.')
        bruto = fetched[0][1]
        msg = email.message_from_bytes(bruto, policy=policy.default)
        texto = ''
        html = ''
        if msg.is_multipart():
            for parte in msg.walk():
                if str(parte.get_content_disposition() or '') == 'attachment':
                    continue
                try:
                    if parte.get_content_type() == 'text/plain' and not texto:
                        texto = parte.get_content()
                    elif parte.get_content_type() == 'text/html' and not html:
                        html = parte.get_content()
                except Exception:
                    continue
        else:
            try:
                if msg.get_content_type() == 'text/html':
                    html = msg.get_content()
                else:
                    texto = msg.get_content()
            except Exception:
                texto = ''
        anexos = [
            {
                'indice': indice,
                'nome': _decodificar(parte.get_filename() or f'anexo-{indice}'),
                'tipo': parte.get_content_type(),
                'tamanho': len(parte.get_payload(decode=True) or b''),
            }
            for indice, parte in _partes_anexo(msg)
        ]
        if marcar_lida:
            conexao.uid('STORE', uid, '+FLAGS', '(\\Seen)')
        resumo = _resumo_mensagem(caixa, pasta, uid, bruto, '\\Seen')
        resumo.update({
            'cc': _enderecos(str(msg.get('Cc', ''))),
            'responder_para': _enderecos(str(msg.get('Reply-To', ''))),
            'texto': texto,
            'html': html,
            'anexos_lista': anexos,
            'referencias': str(msg.get('References', '') or ''),
        })
        return resumo
    finally:
        _fechar(conexao)


def baixar_anexo(caixa, pasta: str, uid: str, indice: int):
    conexao = conectar_imap(caixa)
    try:
        conexao.select(f'"{pasta}"', readonly=True)
        status, fetched = conexao.uid('FETCH', uid, '(RFC822)')
        if status != 'OK' or not fetched or not isinstance(fetched[0], tuple):
            raise ErroEmail('Mensagem não encontrada.')
        msg = email.message_from_bytes(fetched[0][1], policy=policy.default)
        for idx, parte in _partes_anexo(msg):
            if idx == indice:
                conteudo = parte.get_payload(decode=True) or b''
                nome = _decodificar(parte.get_filename() or f'anexo-{indice}')
                return nome, parte.get_content_type(), conteudo
        raise ErroEmail('Anexo não encontrado.')
    finally:
        _fechar(conexao)


def _pasta_especial(conexao, candidatos, padrao):
    nomes = {p['nome'] for p in _pastas(conexao)}
    for candidato in candidatos:
        if candidato in nomes:
            return candidato
    return padrao


def acao_mensagem(caixa, pasta: str, uid: str, acao: str, destino: str = '') -> str:
    conexao = conectar_imap(caixa)
    try:
        status, _ = conexao.select(f'"{pasta}"')
        if status != 'OK':
            raise ErroEmail(f'Pasta não encontrada: {pasta}')
        if acao == 'marcar_lida':
            conexao.uid('STORE', uid, '+FLAGS', '(\\Seen)')
        elif acao == 'marcar_nao_lida':
            conexao.uid('STORE', uid, '-FLAGS', '(\\Seen)')
        elif acao == 'estrelar':
            conexao.uid('STORE', uid, '+FLAGS', '(\\Flagged)')
        elif acao == 'desestrelar':
            conexao.uid('STORE', uid, '-FLAGS', '(\\Flagged)')
        elif acao in ('mover', 'excluir', 'arquivar'):
            if acao == 'excluir':
                destino = _pasta_especial(conexao, ['INBOX.Trash', 'Trash'], 'INBOX.Trash')
            elif acao == 'arquivar':
                destino = _pasta_especial(conexao, ['INBOX.Archive', 'Archive'], 'INBOX.Archive')
            if not destino:
                raise ErroEmail('Informe a pasta de destino.')
            if destino == pasta:
                return destino
            status, _ = conexao.uid('COPY', uid, f'"{destino}"')
            if status != 'OK':
                # Pasta destino pode não existir (ex.: Archive): cria e tenta de novo.
                conexao.create(f'"{destino}"')
                status, _ = conexao.uid('COPY', uid, f'"{destino}"')
                if status != 'OK':
                    raise ErroEmail(f'Não foi possível mover para {destino}.')
            conexao.uid('STORE', uid, '+FLAGS', '(\\Deleted)')
            conexao.expunge()
            return destino
        else:
            raise ErroEmail(f'Ação desconhecida: {acao}')
        return pasta
    finally:
        _fechar(conexao)


def _com_assinatura(caixa, corpo_texto: str, corpo_html: str):
    texto = corpo_texto or ''
    html = corpo_html or ''
    if caixa.assinatura_texto:
        texto = f'{texto.rstrip()}\n\n-- \n{caixa.assinatura_texto.strip()}\n'
    if caixa.assinatura_html:
        html = f'{html}<br><br>-- <br>{caixa.assinatura_html}'
    elif caixa.assinatura_texto and html:
        assinatura = caixa.assinatura_texto.strip().replace('\n', '<br>')
        html = f'{html}<br><br>-- <br>{assinatura}'
    return texto, html


def montar_mensagem(caixa, *, para, cc, assunto, corpo_texto, corpo_html, anexos,
                    em_resposta_a='', referencias='') -> EmailMessage:
    texto, html = _com_assinatura(caixa, corpo_texto, corpo_html)
    msg = EmailMessage(policy=policy.SMTP)
    msg['From'] = formataddr((caixa.nome_exibicao or '', caixa.endereco))
    msg['To'] = ', '.join(para)
    if cc:
        msg['Cc'] = ', '.join(cc)
    msg['Subject'] = assunto or '(sem assunto)'
    if em_resposta_a:
        msg['In-Reply-To'] = em_resposta_a
        msg['References'] = f'{referencias} {em_resposta_a}'.strip()
    msg.set_content(texto or ' ')
    if html:
        msg.add_alternative(html, subtype='html')
    for anexo in anexos or []:
        conteudo = anexo['conteudo']
        tipo = anexo.get('tipo') or 'application/octet-stream'
        maintype, _, subtype = tipo.partition('/')
        msg.add_attachment(
            conteudo, maintype=maintype or 'application',
            subtype=subtype or 'octet-stream', filename=anexo['nome'],
        )
    return msg


def enviar_email(caixa, *, para, cc, assunto, corpo_texto, corpo_html, anexos,
                 em_resposta_a='', referencias='', salvar_enviados=True) -> dict:
    senha = caixa.senha()
    if not senha:
        raise ErroEmail('Caixa sem senha cadastrada. Informe a senha em Minhas caixas.')
    msg = montar_mensagem(
        caixa, para=para, cc=cc, assunto=assunto, corpo_texto=corpo_texto,
        corpo_html=corpo_html, anexos=anexos, em_resposta_a=em_resposta_a,
        referencias=referencias,
    )
    destinatarios = list(para) + list(cc or [])
    try:
        if caixa.smtp_ssl:
            servidor = smtplib.SMTP_SSL(
                caixa.smtp_host, caixa.smtp_porta,
                context=ssl.create_default_context(), timeout=TIMEOUT,
            )
        else:
            servidor = smtplib.SMTP(caixa.smtp_host, caixa.smtp_porta, timeout=TIMEOUT)
            servidor.ehlo()
            if caixa.smtp_starttls:
                servidor.starttls(context=ssl.create_default_context())
                servidor.ehlo()
        with servidor:
            servidor.login(caixa.login_efetivo, senha)
            recusados = servidor.send_message(msg, from_addr=caixa.endereco, to_addrs=destinatarios)
    except smtplib.SMTPAuthenticationError as exc:
        raise ErroEmail(f'SMTP recusou o login de {caixa.endereco}. Confira a senha da caixa.') from exc
    except (smtplib.SMTPException, OSError) as exc:
        raise ErroEmail(f'Falha no envio SMTP por {caixa.endereco}: {exc}') from exc
    salvo = False
    if salvar_enviados:
        try:
            conexao = conectar_imap(caixa)
            try:
                destino = _pasta_especial(conexao, ['INBOX.Sent', 'Sent'], 'INBOX.Sent')
                status, _ = conexao.append(
                    f'"{destino}"', '(\\Seen)', imaplib.Time2Internaldate(email.utils.localtime()),
                    msg.as_bytes(policy=policy.SMTP),
                )
                salvo = status == 'OK'
            finally:
                _fechar(conexao)
        except ErroEmail:
            salvo = False
    return {'enviado': True, 'recusados': list((recusados or {}).keys()), 'salvo_enviados': salvo}


def salvar_rascunho(caixa, *, para, cc, assunto, corpo_texto, corpo_html, anexos) -> dict:
    msg = montar_mensagem(
        caixa, para=para or [caixa.endereco], cc=cc, assunto=assunto,
        corpo_texto=corpo_texto, corpo_html=corpo_html, anexos=anexos,
    )
    conexao = conectar_imap(caixa)
    try:
        destino = _pasta_especial(conexao, ['INBOX.Drafts', 'Drafts'], 'INBOX.Drafts')
        status, _ = conexao.append(
            f'"{destino}"', '(\\Draft \\Seen)',
            imaplib.Time2Internaldate(email.utils.localtime()),
            msg.as_bytes(policy=policy.SMTP),
        )
        if status != 'OK':
            raise ErroEmail('Não foi possível salvar o rascunho no servidor.')
        return {'salvo': True, 'pasta': destino}
    finally:
        _fechar(conexao)


def testar_conexao(caixa) -> dict:
    conexao = conectar_imap(caixa)
    try:
        pastas = _pastas(conexao)
    finally:
        _fechar(conexao)
    senha = caixa.senha()
    try:
        if caixa.smtp_ssl:
            servidor = smtplib.SMTP_SSL(
                caixa.smtp_host, caixa.smtp_porta,
                context=ssl.create_default_context(), timeout=TIMEOUT,
            )
        else:
            servidor = smtplib.SMTP(caixa.smtp_host, caixa.smtp_porta, timeout=TIMEOUT)
            servidor.ehlo()
            if caixa.smtp_starttls:
                servidor.starttls(context=ssl.create_default_context())
                servidor.ehlo()
        with servidor:
            servidor.login(caixa.login_efetivo, senha)
    except (smtplib.SMTPException, OSError) as exc:
        raise ErroEmail(f'IMAP ok, mas SMTP falhou para {caixa.endereco}: {exc}') from exc
    return {'ok': True, 'pastas': len(pastas)}
