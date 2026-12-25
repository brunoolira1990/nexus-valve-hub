"""Dados unificados de prévia/comprovante — Carta de Correção (CC-e) NF-e Saída."""

from __future__ import annotations

from typing import Any

from django.utils import timezone

from apps.core.pdf.formatters import endereco_cadastro, fmt_cnpj, format_phone
from apps.fiscal.models import NFeSaida, NFeSaidaEvento
from apps.fiscal.nfe_emissao.consulta_situacao import _homologacao_da_nfe
from apps.fiscal.nfe_emissao.empresa_emitente import resolver_empresa_emitente_nfe
from apps.fiscal.nfe_integracao.adapters.carta_correcao_parser import CSTAT_EVENTO_REGISTRADO

MSG_O_QUE_NAO_PODE_CORRIGIR = (
    'A CC-e não pode corrigir: valores ou bases de impostos; alíquotas; quantidades ou preços que alterem o total; '
    'dados cadastrais que mudem emitente ou destinatário; data de emissão ou saída; numeração da NF-e.'
)

MSG_CONSOLIDAR_CORRECOES = (
    'Uma nova CC-e deve consolidar todas as correções anteriores que continuam válidas. '
    'Revise o texto abaixo, mantenha as correções já registradas e adicione novas correções conforme necessário '
    '(use Enter para separar correções e linhas em branco entre elas).'
)


class NFeCartaCorrecaoDadosError(ValueError):
    pass


def _cstat_registrado(resumo: dict[str, Any] | None) -> bool:
    if not resumo:
        return False
    cstat = str(resumo.get('cStat') or resumo.get('cstat') or '').strip()
    return cstat in CSTAT_EVENTO_REGISTRADO


def _nome_usuario(usuario) -> str:
    if not usuario:
        return ''
    nome = (getattr(usuario, 'get_full_name', lambda: '')() or '').strip()
    if nome:
        return nome
    return (getattr(usuario, 'username', None) or getattr(usuario, 'email', None) or '').strip()


def _fmt_nnf(numero: str | None) -> str:
    digits = ''.join(c for c in str(numero or '').upper() if c.isalnum())
    if not digits:
        return str(numero or '').strip()
    return digits.lstrip('0') or '0'


def _fmt_serie(serie: str | None) -> str:
    digits = ''.join(c for c in str(serie or '').upper() if c.isalnum())
    return str(int(digits)) if digits else str(serie or '').strip()


def _fmt_chave(chave: str | None) -> str:
    digits = ''.join(c for c in str(chave or '').upper() if c.isalnum())
    if len(digits) != 44:
        return str(chave or '').strip()
    return ' '.join(digits[i : i + 4] for i in range(0, 44, 4))


def resolver_barcode_cce(*, chave_acesso: str, autorizada: bool = True) -> tuple[str, str, str]:
    """Code128 da chave NF-e (somente CC-e autorizada), rótulo e chave formatada abaixo."""
    if not autorizada:
        return '', '', ''
    digits = ''.join(c for c in str(chave_acesso or '').upper() if c.isalnum())
    if len(digits) == 44:
        return digits, 'Chave de acesso da NF-e', _fmt_chave(digits)
    return '', '', ''


def resolver_id_evento_cce(
    resumo: dict[str, Any],
    *,
    chave_acesso: str,
    sequencia: int | None,
) -> str:
    """ID infEvento persistido ou montado a partir de chave/sequência/tpEvento reais."""
    direct = str(resumo.get('id_evento') or '').strip()
    if direct:
        return direct
    tp = str(resumo.get('tp_evento') or '110110').strip()
    digits = ''.join(c for c in str(chave_acesso or '').upper() if c.isalnum())
    if sequencia is None or len(digits) != 44:
        return ''
    try:
        seq = int(sequencia)
    except (TypeError, ValueError):
        return ''
    if seq < 1 or seq > 99:
        return ''
    tp_digits = ''.join(c for c in tp if c.isdigit()).zfill(6)[-6:]
    return f'ID{tp_digits}{digits}{seq:02d}'


def _identidade_nfe(nf: NFeSaida) -> dict[str, str]:
    from apps.fiscal.nfe_saida_apresentacao import montar_apresentacao_nfe_saida

    ap = montar_apresentacao_nfe_saida(nf)
    numero = _fmt_nnf(nf.numero_nfe) or str(ap.get('numero_fiscal') or nf.numero or '').strip()
    serie = _fmt_serie(nf.serie_nfe) or str(ap.get('serie_fiscal') or '').strip()
    chave = (nf.chave_acesso or ap.get('chave_acesso') or '').strip()
    return {
        'numero_nfe': numero or '—',
        'serie_nfe': serie or '—',
        'chave_acesso': chave,
        'chave_acesso_fmt': _fmt_chave(chave),
    }


def listar_cce_anteriores(nf: NFeSaida) -> list[dict[str, Any]]:
    """CC-e já registradas na SEFAZ (cStat 135/136) — ordem cronológica."""
    qs = (
        NFeSaidaEvento.objects.filter(
            nfe_saida=nf,
            tipo_evento=NFeSaidaEvento.TipoEvento.CARTA_CORRECAO_EMITIDA,
        )
        .select_related('criado_por')
        .order_by('criado_em', 'id')
    )
    out: list[dict[str, Any]] = []
    for ev in qs:
        resumo = ev.resumo if isinstance(ev.resumo, dict) else {}
        if not _cstat_registrado(resumo):
            continue
        seq_raw = resumo.get('sequencia_evento') or resumo.get('n_seq_evento') or (len(out) + 1)
        try:
            sequencia = int(seq_raw)
        except (TypeError, ValueError):
            sequencia = len(out) + 1
        texto = str(resumo.get('texto_correcao') or '').strip()
        emitido = str(resumo.get('emitido_em') or ev.criado_em.isoformat())
        chave_ev = str(resumo.get('chave_acesso') or getattr(ev.nfe_saida, 'chave_acesso', '') or '')
        out.append(
            {
                'evento_id': ev.pk,
                'sequencia': sequencia,
                'cstat': str(resumo.get('cStat') or resumo.get('cstat') or ''),
                'xmotivo': str(resumo.get('xMotivo') or resumo.get('xmotivo') or ''),
                'protocolo': str(resumo.get('protocolo') or ''),
                'id_evento': resolver_id_evento_cce(
                    resumo,
                    chave_acesso=chave_ev,
                    sequencia=sequencia,
                ),
                'emitido_em': emitido,
                'texto_correcao': texto,
                'texto_resumo': (texto[:120] + '…') if len(texto) > 120 else texto,
                'usuario_nome': _nome_usuario(ev.criado_por),
                'ambiente': str(resumo.get('ambiente') or ''),
                'tem_comprovante': True,
                'vigente': False,
            },
        )
    if out:
        out[-1]['vigente'] = True
    return out


def obter_ultima_cce_vigente(anteriores: list[dict[str, Any]] | None) -> dict[str, Any] | None:
    """Última CC-e autorizada (cStat 135/136) — vigente para consolidação."""
    if not anteriores:
        return None
    return anteriores[-1]


def proxima_sequencia_cce(nf: NFeSaida) -> int:
    return len(listar_cce_anteriores(nf)) + 1


def montar_identidade_emitente(nf: NFeSaida) -> dict[str, str]:
    from apps.fiscal.nfe_integracao.danfe_empresa_logo import get_empresa_logo_path_or_none

    empresa = resolver_empresa_emitente_nfe(nf)
    razao = (empresa.razao_social or '').strip()
    fantasia = (empresa.nome_fantasia or '').strip()
    emitente = razao or fantasia
    if not emitente:
        raise NFeCartaCorrecaoDadosError('Empresa emitente não identificada para a NF-e.')
    endereco = endereco_cadastro(
        empresa.logradouro or '',
        empresa.numero or '',
        empresa.complemento or '',
        empresa.bairro or '',
        empresa.cidade or '',
        empresa.uf or '',
        empresa.cep or '',
    )
    logo_path = get_empresa_logo_path_or_none(empresa) or ''
    return {
        'emitente': emitente,
        'emitente_fantasia': fantasia,
        'emitente_cnpj': fmt_cnpj(empresa.cnpj or ''),
        'emitente_ie': (empresa.ie or '').strip(),
        'emitente_endereco': endereco,
        'emitente_cidade': (empresa.cidade or '').strip(),
        'emitente_uf': (empresa.uf or '').strip(),
        'emitente_cep': (empresa.cep or '').strip(),
        'emitente_telefone': format_phone(empresa.telefone or ''),
        'emitente_email': (empresa.email or '').strip(),
        'emitente_logo_path': logo_path,
    }


def montar_dados_contexto_cce(nf: NFeSaida) -> dict[str, Any]:
    """Contexto read-only da NF-e para CC-e (sem texto, sem transmissão)."""
    homolog = _homologacao_da_nfe(nf)
    ambiente = 'homologacao' if homolog else 'producao'
    ident = _identidade_nfe(nf)
    emit = montar_identidade_emitente(nf)
    destinatario = ''
    if nf.cliente_id and getattr(nf, 'cliente', None):
        destinatario = ((nf.cliente.razao_social if nf.cliente_id else '') or '').strip()
    anteriores = listar_cce_anteriores(nf)
    vigente = obter_ultima_cce_vigente(anteriores)
    texto_base = str(vigente.get('texto_correcao') or '') if vigente else ''
    seq = proxima_sequencia_cce(nf)
    total = len(anteriores)
    mensagem_multiplas = ''
    if total:
        mensagem_multiplas = (
            f'Esta NF-e já possui {total} Carta(s) de Correção. '
            f'Uma nova CC-e será emitida como sequência {seq}.'
        )
    return {
        'ok': True,
        'nfe_saida_id': nf.pk,
        'ambiente': ambiente,
        'ambiente_label': 'Homologação' if homolog else 'Produção',
        'homologacao': homolog,
        **emit,
        'destinatario': destinatario or '—',
        'chave_acesso': ident['chave_acesso'],
        'chave_acesso_fmt': ident['chave_acesso_fmt'],
        'numero_nfe': ident['numero_nfe'],
        'serie_nfe': ident['serie_nfe'],
        'sequencia_prevista': seq,
        'total_cce_anteriores': total,
        'mensagem_multiplas': mensagem_multiplas,
        'mensagem_consolidar': MSG_CONSOLIDAR_CORRECOES if vigente else '',
        'texto_consolidado_base': texto_base,
        'cce_vigente': vigente,
        'cce_anteriores': anteriores,
        'o_que_nao_pode_corrigir': MSG_O_QUE_NAO_PODE_CORRIGIR,
    }


def montar_dados_previa_cce(nf: NFeSaida, *, texto_correcao: str) -> dict[str, Any]:
    from apps.fiscal.nfe_emissao.carta_correcao import validar_texto_correcao

    texto = validar_texto_correcao(texto_correcao)
    base = montar_dados_contexto_cce(nf)
    base['texto_correcao'] = texto
    base['previa_em'] = timezone.now().isoformat()
    base['somente_leitura'] = True
    base['transmitido'] = False
    base['modo'] = 'previa'
    return base


def montar_dados_comprovante_cce(evento: NFeSaidaEvento) -> dict[str, Any]:
    if evento.tipo_evento != NFeSaidaEvento.TipoEvento.CARTA_CORRECAO_EMITIDA:
        raise NFeCartaCorrecaoDadosError('Evento informado não é Carta de Correção.')
    nf = evento.nfe_saida
    resumo = evento.resumo if isinstance(evento.resumo, dict) else {}
    if not _cstat_registrado(resumo):
        raise NFeCartaCorrecaoDadosError('CC-e ainda não registrada na SEFAZ — comprovante indisponível.')
    homolog = _homologacao_da_nfe(nf)
    ambiente = str(resumo.get('ambiente') or ('homologacao' if homolog else 'producao'))
    if ambiente.lower() in ('homologação', 'homologacao'):
        ambiente = 'homologacao'
    ident = _identidade_nfe(nf)
    emit = montar_identidade_emitente(nf)
    destinatario = ''
    if nf.cliente_id and getattr(nf, 'cliente', None):
        destinatario = ((nf.cliente.razao_social if nf.cliente_id else '') or '').strip()
    seq_raw = resumo.get('sequencia_evento') or resumo.get('n_seq_evento') or ''
    try:
        sequencia = int(seq_raw)
    except (TypeError, ValueError):
        sequencia = None
    anteriores = listar_cce_anteriores(nf)
    vigente = obter_ultima_cce_vigente(anteriores)
    cstat = str(resumo.get('cStat') or resumo.get('cstat') or '')
    chave_bruta = ident['chave_acesso'] or str(resumo.get('chave_acesso') or '')
    id_evento = resolver_id_evento_cce(resumo, chave_acesso=chave_bruta, sequencia=sequencia)
    bc_valor, bc_rotulo, bc_texto = resolver_barcode_cce(chave_acesso=chave_bruta, autorizada=True)
    return {
        'ok': True,
        'evento_id': evento.pk,
        'nfe_saida_id': nf.pk,
        'ambiente': ambiente,
        'ambiente_label': 'Homologação' if ambiente == 'homologacao' else 'Produção',
        'homologacao': ambiente == 'homologacao',
        **emit,
        'destinatario': destinatario or '—',
        'chave_acesso': chave_bruta,
        'chave_acesso_fmt': ident['chave_acesso_fmt'] or _fmt_chave(resumo.get('chave_acesso')),
        'numero_nfe': ident['numero_nfe'],
        'serie_nfe': ident['serie_nfe'],
        'sequencia_evento': sequencia,
        'sequencia_prevista': sequencia,
        'texto_correcao': str(resumo.get('texto_correcao') or ''),
        'cstat': cstat,
        'xmotivo': str(resumo.get('xMotivo') or resumo.get('xmotivo') or ''),
        'protocolo': str(resumo.get('protocolo') or ''),
        'id_evento': id_evento,
        'status_evento': f'Registrado — cStat {cstat}' if cstat else 'Registrado na SEFAZ',
        'emitido_em': str(resumo.get('emitido_em') or evento.criado_em.isoformat()),
        'criado_em_evento': evento.criado_em.isoformat(),
        'dh_reg_evento': str(resumo.get('dh_reg_evento') or ''),
        'barcode_valor': bc_valor,
        'barcode_rotulo': bc_rotulo,
        'barcode_texto_fmt': bc_texto,
        'usuario_nome': _nome_usuario(evento.criado_por),
        'transmitido': True,
        'modo': 'autorizada',
        'vigente': bool(vigente and vigente.get('evento_id') == evento.pk),
        'o_que_nao_pode_corrigir': MSG_O_QUE_NAO_PODE_CORRIGIR,
    }
