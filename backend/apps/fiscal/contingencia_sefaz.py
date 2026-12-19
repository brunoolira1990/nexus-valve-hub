"""Contingência SEFAZ — NF-e (modelo 55).

Modalidades previstas no Manual de Operações (MOC), tpEmis oficial:
- tpEmis=4  EPEC   — Evento Prévio de Emissão em Contingência
- tpEmis=6  SVC-AN — SEFAZ Virtual de Contingência Ambiente Nacional
- tpEmis=7  SVC-RS — SEFAZ Virtual de Contingência operada pela SEFAZ-RS

tpEmis=2 (FS-IA), 3 (SCAN), 5 (FS-DA) são descontinuados para NF-e e
tpEmis=9 é off-line exclusivo da NFC-e; todos bloqueados aqui.

Fluxo de uso:
1. SEFAZ indisponível -> `registrar_contingencia(empresa, motivo, tp_emis)`
   (padrão SVC-AN, tpEmis=6 — contingência oficial da SEFAZ-SP).
2. NF com erro de transmissão -> `emitir_em_contingencia(nf, usuario)`:
   - SVC-AN/SVC-RS: gera XML assinado com tpEmis de contingência, dhCont e
     xJust, recomputa a chave e TRANSMITE para a SVC correspondente
     (produção ou homologação), aplicando o resultado na NF.
   - EPEC: gera XML assinado com tpEmis=4 sem transmitir a NF completa;
     fica pendente de transmissão em até 168h.
3. Com contingência ativa, a emissão normal em produção
   (`emitir_nfe_producao`) delega para este fluxo — nunca transmite direto
   para a SEFAZ de origem.
4. Encerrar: `encerrar_contingencia(empresa)`.

NF autorizada na SVC já está autorizada com validade jurídica; não precisa
de transmissão complementar quando a SEFAZ de origem voltar.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone

logger = logging.getLogger(__name__)

TP_EMIS_NORMAL = '1'
TP_EMIS_EPEC = '4'
TP_EMIS_SVC_AN = '6'
TP_EMIS_SVC_RS = '7'

TP_EMIS_PERMITIDOS_NFE = {
    TP_EMIS_NORMAL: 'Emissão normal',
    TP_EMIS_EPEC: 'EPEC — Contingência',
    TP_EMIS_SVC_AN: 'SVC-AN — Contingência',
    TP_EMIS_SVC_RS: 'SVC-RS — Contingência',
}

TP_EMIS_BLOQUEADOS = {
    '2': 'FS-IA (formulário de segurança, descontinuado para NF-e)',
    '3': 'SCAN (descontinuado)',
    '5': 'FS-DA (descontinuado)',
    '9': 'Off-line NFC-e (rejeição 711 SEFAZ)',
}

TP_EMIS_SVC = frozenset({TP_EMIS_SVC_AN, TP_EMIS_SVC_RS})

PRAZO_CONTINGENCIA_HORAS = 168

JUSTIFICATIVA_PADRAO_CONTINGENCIA = (
    'Indisponibilidade da SEFAZ de origem; emissão em contingência SVC-AN ativada.'
)


class ContingenciaSefazError(RuntimeError):
    """Erro de contingência SEFAZ (registro, emissão ou transmissão)."""


@dataclass(frozen=True)
class StatusContingencia:
    empresa_id: int
    ativa: bool
    tp_emis: str
    motivo: str
    inicio: str | None
    tempo_ativo_horas: float | None
    nfe_pendentes: int


def _empresa_emitente(nfe_saida) -> 'Empresa':
    from apps.fiscal.nfe_emissao.empresa_emitente import resolver_empresa_emitente_nfe

    return resolver_empresa_emitente_nfe(nfe_saida)


def obter_contingencia_ativa(empresa) -> 'ContingenciaSefaz' | None:
    from apps.fiscal.models import ContingenciaSefaz

    return (
        ContingenciaSefaz.objects.filter(empresa=empresa, ativa=True)
        .order_by('-inicio')
        .first()
    )


def registrar_contingencia(empresa, *, motivo: str, tp_emis: str = TP_EMIS_SVC_AN) -> 'ContingenciaSefaz':
    """Ativa o modo de contingência da empresa. Retorna o registro criado."""
    tp = ''.join(c for c in str(tp_emis) if c.isdigit())[:1] or '1'
    if tp == TP_EMIS_NORMAL:
        raise ContingenciaSefazError(
            'tpEmis=1 não é um modo de contingência. Use 4 (EPEC), 6 (SVC-AN) ou 7 (SVC-RS).',
        )
    if tp in TP_EMIS_BLOQUEADOS:
        raise ContingenciaSefazError(
            f'tpEmis={tp} não é suportado para NF-e modelo 55: {TP_EMIS_BLOQUEADOS[tp]}.',
        )
    if tp not in TP_EMIS_PERMITIDOS_NFE:
        raise ContingenciaSefazError(f'tpEmis={tp} inválido para NF-e.')

    from apps.fiscal.models import ContingenciaSefaz

    with transaction.atomic():
        existente = obter_contingencia_ativa(empresa)
        if existente:
            raise ContingenciaSefazError(
                f'Contingência já ativa desde {existente.inicio:%d/%m/%Y %H:%M} '
                f'({TP_EMIS_PERMITIDOS_NFE.get(existente.tp_emis, existente.tp_emis)}). '
                'Encerre a contingência atual antes de iniciar uma nova.',
            )
        registro = ContingenciaSefaz.objects.create(
            empresa=empresa,
            tp_emis=tp,
            motivo=(motivo or '').strip()[:500],
            inicio=timezone.now(),
            ativa=True,
        )
    logger.warning(
        'CONTINGENCIA_ATIVADA empresa_id=%s tp_emis=%s motivo=%s',
        empresa.pk,
        tp,
        motivo,
    )
    return registro


def encerrar_contingencia(empresa) -> 'ContingenciaSefaz | None':
    """Encerra a contingência ativa. Retorna o registro encerrado ou None."""
    with transaction.atomic():
        registro = obter_contingencia_ativa(empresa)
        if registro:
            registro.encerrada_em = timezone.now()
            registro.ativa = False
            registro.save(update_fields=['encerrada_em', 'ativa', 'atualizado_em'])
            logger.info('CONTINGENCIA_ENCERRADA empresa_id=%s', empresa.pk)
    return registro


def _formatar_dh_cont(inicio) -> str:
    """dhCont no formato do leiaute 4.00 (AAAA-MM-DDThh:mm:ss-03:00)."""
    return timezone.localtime(inicio).isoformat(timespec='seconds')


def _justificativa_contingencia(registro) -> str:
    """xJust: obrigatório em contingência, entre 15 e 256 caracteres."""
    texto = (registro.motivo or '').strip()
    if len(texto) < 15:
        texto = JUSTIFICATIVA_PADRAO_CONTINGENCIA
    return texto[:256]


def emitir_em_contingencia(nfe_saida, *, usuario=None) -> dict:
    """Emite a NF-e em contingência conforme o registro ativo da empresa.

    SVC-AN/SVC-RS: gera XML assinado (tpEmis, dhCont, xJust, chave
    recomputada), transmite para a SVC e aplica o resultado — a NF pode
    sair autorizada, rejeitada ou com erro de comunicação (nesse caso fica
    pronta para retransmissão com a mesma chave, sem duplicar documento).
    EPEC: gera o XML assinado e transmite o evento EPEC (110140) ao AN.
    Vale para homologação e produção.
    """
    from apps.fiscal.models import NFeSaida
    from apps.fiscal.nfe_saida_efeitos import _lock_nfe_saida

    # Fase 1 — preparar/assinar (transação curta, sem rede).
    with transaction.atomic():
        nf = _lock_nfe_saida(nfe_saida.pk)
        empresa = _empresa_emitente(nf)
        registro = obter_contingencia_ativa(empresa)
        if not registro:
            raise ContingenciaSefazError(
                'Nenhuma contingência SEFAZ ativa para a empresa emitente. '
                'Ative a contingência antes de emitir em contingência.',
            )

        if nf.status_emissao_sefaz in (
            NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
            NFeSaida.StatusEmissaoSefaz.AUTORIZADA_HOMOLOGACAO,
        ):
            raise ContingenciaSefazError('NF-e já autorizada; não emitir em contingência.')

        if nf.ambiente_emissao == NFeSaida.AmbienteEmissao.PRODUCAO:
            from apps.fiscal.nfe_emissao.config_producao import exigir_producao_habilitada

            exigir_producao_habilitada()

        retransmitir_epec = (
            nf.tipo_emissao == TP_EMIS_EPEC
            and registro.tp_emis == TP_EMIS_EPEC
            and bool(nf.xml_assinado)
            and nf.status_emissao_sefaz in (
                NFeSaida.StatusEmissaoSefaz.XML_ASSINADO,
                NFeSaida.StatusEmissaoSefaz.ERRO_TRANSMISSAO,
                NFeSaida.StatusEmissaoSefaz.ERRO_RETORNO_SEFAZ,
            )
            and not _epec_ja_registrado(nf)
        )
        if (
            nf.tipo_emissao == TP_EMIS_EPEC
            and registro.tp_emis == TP_EMIS_EPEC
            and _epec_ja_registrado(nf)
        ):
            raise ContingenciaSefazError(
                'Evento EPEC já registrado para esta NF-e; aguardando transmissão '
                'da NF completa em até 168h.',
            )

        retransmitir = (
            nf.tipo_emissao == registro.tp_emis
            and registro.tp_emis in TP_EMIS_SVC
            and bool(nf.xml_assinado)
            and nf.status_emissao_sefaz in (
                NFeSaida.StatusEmissaoSefaz.XML_ASSINADO,
                NFeSaida.StatusEmissaoSefaz.ERRO_TRANSMISSAO,
                NFeSaida.StatusEmissaoSefaz.ERRO_RETORNO_SEFAZ,
                # cStat 999 (falha nao tratada da SVC) nao e rejeicao por dado:
                # retransmitir o mesmo XML/chave e seguro.
                NFeSaida.StatusEmissaoSefaz.REJEITADA_PRODUCAO,
                NFeSaida.StatusEmissaoSefaz.REJEITADA_HOMOLOGACAO,
            )
        )

        if not retransmitir and not retransmitir_epec:
            if nf.tipo_emissao != TP_EMIS_NORMAL:
                raise ContingenciaSefazError('NF-e já emitida em modo de contingência.')
            if nf.status_emissao_sefaz not in (
                NFeSaida.StatusEmissaoSefaz.NUMERACAO_RESERVADA,
                NFeSaida.StatusEmissaoSefaz.XML_GERADO,
                NFeSaida.StatusEmissaoSefaz.XML_ASSINADO,
                NFeSaida.StatusEmissaoSefaz.ERRO_TRANSMISSAO,
                NFeSaida.StatusEmissaoSefaz.ERRO_RETORNO_SEFAZ,
            ):
                raise ContingenciaSefazError(
                    f'NF-e em status {nf.get_status_emissao_sefaz_display()} não pode entrar em contingência. '
                    'Emita em contingência quando a NF estiver com erro de transmissão.',
                )
            if not nf.chave_acesso or not nf.numero_nfe:
                raise ContingenciaSefazError(
                    'NF-e sem numeração/chave reservada; reserve a numeração antes da contingência.',
                )

            nova_chave = _recomputar_chave_com_tp_emis(nf, registro.tp_emis)
            # A assinatura valida Id infNFe contra nf.chave_acesso: apontar
            # para a chave de contingência antes de gerar/assinar (a gravação
            # definitiva acontece abaixo, na mesma transação).
            nf.tipo_emissao = registro.tp_emis
            nf.chave_acesso = nova_chave.chave_44
            nf.digito_verificador = nova_chave.digito_verificador
            xml_pre, xml_assinado = _gerar_xml_contingencia(
                nf,
                tp_emis=registro.tp_emis,
                chave_nova=nova_chave,
                dh_cont=_formatar_dh_cont(registro.inicio),
                x_just=_justificativa_contingencia(registro),
            )

            from apps.fiscal.nfe_emissao.envi_nfe import montar_envi_nfe_xml

            xml_envio_lote = montar_envi_nfe_xml(xml_assinado, id_lote=int(nf.pk), ind_sinc=1)
            _validar_xml_contingencia(nf, xml_pre, xml_assinado, xml_envio_lote)

            nf.xml_nfe_gerado = xml_pre
            nf.xml_assinado = xml_assinado
            nf.xml_envio_lote = xml_envio_lote
            nf.status_emissao_sefaz = NFeSaida.StatusEmissaoSefaz.XML_ASSINADO
            nf.motivo_autorizacao = (nf.motivo_autorizacao or '') + (
                f' | Contingência: {registro.get_tp_emis_display()} — {registro.motivo}'
            )
            nf.save(
                update_fields=[
                    'tipo_emissao',
                    'chave_acesso',
                    'digito_verificador',
                    'xml_nfe_gerado',
                    'xml_assinado',
                    'xml_envio_lote',
                    'status_emissao_sefaz',
                    'motivo_autorizacao',
                ],
            )
            _registrar_evento_contingencia(
                nf,
                tipo='CONTINGENCIA_EMITIDA',
                resumo={
                    'tp_emis': registro.tp_emis,
                    'motivo': registro.motivo,
                    'chave_acesso_nova': nova_chave.chave_44,
                    'ambiente': nf.ambiente_emissao,
                },
                observacao=(
                    f'Emitida em contingência ({registro.get_tp_emis_display()}).'
                ),
                usuario=usuario,
            )
            logger.warning(
                'CONTINGENCIA_EMITIDA nfe_id=%s tp_emis=%s chave=%s',
                nf.pk,
                registro.tp_emis,
                nova_chave.chave_44,
            )

        resultado_base = {
            'nfe_id': nf.pk,
            'tp_emis': registro.tp_emis,
            'tp_emis_label': registro.get_tp_emis_display(),
            'chave_acesso': nf.chave_acesso,
            'numero_nfe': nf.numero_nfe,
            'serie_nfe': nf.serie_nfe,
            'prazo_horas': PRAZO_CONTINGENCIA_HORAS,
            'autorizado': False,
            'protocolo': '',
            'cstat': '',
            'xmotivo': '',
            'status_emissao_sefaz': nf.status_emissao_sefaz,
        }
        tp_emis = registro.tp_emis
        ambiente = nf.ambiente_emissao
        xml_assinado = nf.xml_assinado
        xml_envio_lote = nf.xml_envio_lote or ''

    if tp_emis not in TP_EMIS_SVC:
        # EPEC: transmitir o evento (110140) ao Ambiente Nacional. A NF
        # completa continua pendente de transmissão em até 168h, com o
        # mesmo XML assinado (sem regenerar).
        nf_epec = NFeSaida.objects.get(pk=nfe_saida.pk)
        evento = _transmitir_evento_epec(nf_epec, empresa, usuario=usuario)
        resultado_base.update(evento)
        resultado_base['pendente_transmissao'] = True
        resultado_base['mensagem'] = (
            'NF-e emitida em contingência EPEC (evento registrado no Ambiente '
            f'Nacional, protocolo {evento.get("protocolo") or "-"}). '
            f'Transmitir a NF completa em até {PRAZO_CONTINGENCIA_HORAS}h.'
        )
        return resultado_base

    # Fase 2 — transmitir para a SVC (fora de transação).
    nf = NFeSaida.objects.get(pk=nfe_saida.pk)
    try:
        resultado = _transmitir_svc(
            nf,
            empresa,
            tp_emis=tp_emis,
            xml_assinado=xml_assinado,
        )
    except ContingenciaSefazError as exc:
        with transaction.atomic():
            nf = _lock_nfe_saida(nfe_saida.pk)
            nf.status_emissao_sefaz = NFeSaida.StatusEmissaoSefaz.ERRO_TRANSMISSAO
            nf.motivo_autorizacao = str(exc)
            nf.cstat_autorizacao = ''
            nf.save(update_fields=['status_emissao_sefaz', 'motivo_autorizacao', 'cstat_autorizacao'])
            _registrar_evento_contingencia(
                nf,
                tipo='ERRO_TRANSMISSAO_SEFAZ',
                resumo={'tp_emis': tp_emis, 'erro': str(exc), 'ambiente': ambiente},
                observacao=str(exc),
                usuario=usuario,
            )
        raise

    # Fase 3 — aplicar resultado (protocolo/cStat/XML autorizado).
    with transaction.atomic():
        nf = _lock_nfe_saida(nfe_saida.pk)
        if ambiente == NFeSaida.AmbienteEmissao.PRODUCAO:
            from apps.fiscal.nfe_emissao.aplicar_resultado import aplicar_resultado_sefaz_producao

            nf = aplicar_resultado_sefaz_producao(
                nf, resultado, empresa=empresa, usuario=usuario, xml_envio=xml_envio_lote,
            )
        else:
            from apps.fiscal.nfe_emissao.aplicar_resultado import aplicar_resultado_sefaz_homologacao

            nf = aplicar_resultado_sefaz_homologacao(
                nf, resultado, empresa=empresa, usuario=usuario, xml_envio=xml_envio_lote,
            )
        _registrar_evento_contingencia(
            nf,
            tipo='CONTINGENCIA_TRANSMITIDA',
            resumo={
                'tp_emis': tp_emis,
                'autorizado': resultado.autorizado,
                'cStat': resultado.nfe.c_stat if resultado.nfe else '',
                'xMotivo': resultado.nfe.x_motivo if resultado.nfe else '',
                'protocolo': resultado.protocolo,
                'ambiente': ambiente,
            },
            observacao=f'Transmitida via {TP_EMIS_PERMITIDOS_NFE[tp_emis]}.',
            usuario=usuario,
        )

    financeiro_auto = None
    if resultado.autorizado and ambiente == NFeSaida.AmbienteEmissao.PRODUCAO:
        from apps.fiscal.nfe_saida_financeiro import (
            gerar_contas_receber_automatico_apos_autorizacao_producao,
        )

        nf.refresh_from_db()
        financeiro_auto = gerar_contas_receber_automatico_apos_autorizacao_producao(
            nf, usuario=usuario,
        )

    nf.refresh_from_db()
    resultado_base.update(
        {
            'autorizado': bool(resultado.autorizado),
            'protocolo': nf.protocolo_autorizacao or resultado.protocolo or '',
            'cstat': nf.cstat_autorizacao or '',
            'xmotivo': nf.motivo_autorizacao or '',
            'status_emissao_sefaz': nf.status_emissao_sefaz,
            'pendente_transmissao': False,
            'mensagem': (
                f'NF-e autorizada em contingência ({TP_EMIS_PERMITIDOS_NFE[tp_emis]}).'
                if resultado.autorizado
                else f'Retorno da contingência: cStat {resultado_base["cstat"] or nf.cstat_autorizacao} '
                f'— {nf.motivo_autorizacao}'
            ),
        },
    )
    if financeiro_auto is not None:
        resultado_base['financeiro'] = financeiro_auto
    return resultado_base


TP_EVENTO_EPEC = '110140'


def _epec_ja_registrado(nf) -> bool:
    """True se o evento EPEC já foi registrado (protocolo gravado no histórico)."""
    return bool(_protocolo_epec_registrado(nf))


def _protocolo_epec_registrado(nf) -> str:
    """Protocolo do evento EPEC gravado no histórico ('' se não registrado)."""
    from apps.fiscal.models import NFeSaidaEvento

    eventos = nf.eventos.filter(
        tipo_evento=NFeSaidaEvento.TipoEvento.CONTINGENCIA_EPEC_ATIVADA,
    ).order_by('-id')
    for evento in eventos:
        resumo = evento.resumo or {}
        protocolo = str(resumo.get('protocolo') or resumo.get('protocolo_epec') or '').strip()
        if protocolo:
            return protocolo
    return ''


def _texto_xml_local(root, caminho: str) -> str:
    """Texto do primeiro elemento cujo caminho local (sem namespace) casa."""
    partes = caminho.split('/')
    atual = [root]
    for parte in partes:
        proximos = []
        for el in atual:
            for filho in el:
                if filho.tag.rsplit('}', 1)[-1] == parte:
                    proximos.append(filho)
        atual = proximos
        if not atual:
            return ''
    return (atual[0].text or '').strip()


def _montar_xml_evento_epec(nf, empresa, *, homologacao: bool):
    """Monta o XML do evento EPEC (tpEvento 110140) a partir do XML assinado.

    Estrutura do detEvento conforme MOC/NT do EPEC: descEvento, cOrgaoAutor
    (UF do emitente), tpAutor=1 (empresa emitente), verAplic, dhEmi e tpNF
    da NF, IE do emitente e bloco dest (documento, UF, vNF, vICMS, vST).
    Retorna o elemento <evento> ainda sem assinatura.
    """
    from lxml import etree

    if not nf.xml_assinado:
        raise ContingenciaSefazError('NF-e EPEC sem XML assinado para montar o evento.')
    root = etree.fromstring(nf.xml_assinado.encode('utf-8'))
    inf = root
    if root.tag.rsplit('}', 1)[-1] != 'infNFe':
        for filho in root:
            if filho.tag.rsplit('}', 1)[-1] == 'infNFe':
                inf = filho
                break

    chave = (nf.chave_acesso or '').strip()
    if len(chave) != 44:
        raise ContingenciaSefazError('NF-e EPEC sem chave de acesso válida.')
    cnpj_emit = ''.join(c for c in (empresa.cnpj or '') if c.isdigit())
    doc_dest = (
        _texto_xml_local(inf, 'dest/CNPJ')
        or _texto_xml_local(inf, 'dest/CPF')
        or _texto_xml_local(inf, 'dest/idEstrangeiro')
    )
    tag_doc_dest = 'CNPJ' if len(doc_dest) == 14 else ('CPF' if len(doc_dest) == 11 else 'idEstrangeiro')

    ns = 'http://www.portalfiscal.inf.br/nfe'
    evento = etree.Element('evento', versao='1.00', xmlns=ns)
    inf_evento = etree.SubElement(evento, 'infEvento', Id=f'ID{TP_EVENTO_EPEC}{chave}01')

    def _sub(pai, tag, texto):
        el = etree.SubElement(pai, tag)
        el.text = str(texto)
        return el

    _sub(inf_evento, 'cOrgao', '91')  # Ambiente Nacional
    _sub(inf_evento, 'tpAmb', '2' if homologacao else '1')
    _sub(inf_evento, 'CNPJ' if len(cnpj_emit) == 14 else 'CPF', cnpj_emit)
    _sub(inf_evento, 'chNFe', chave)
    _sub(inf_evento, 'dhEvento', _formatar_dh_cont(timezone.now()))
    _sub(inf_evento, 'tpEvento', TP_EVENTO_EPEC)
    _sub(inf_evento, 'nSeqEvento', '1')
    _sub(inf_evento, 'verEvento', '1.00')

    det = etree.SubElement(inf_evento, 'detEvento', versao='1.00')
    _sub(det, 'descEvento', 'EPEC')
    _sub(det, 'cOrgaoAutor', chave[:2])  # cUF do emitente (início da chave)
    _sub(det, 'tpAutor', '1')  # empresa emitente
    _sub(det, 'verAplic', 'NexusERP')
    _sub(det, 'dhEmi', _texto_xml_local(inf, 'ide/dhEmi'))
    _sub(det, 'tpNF', _texto_xml_local(inf, 'ide/tpNF') or '1')
    ie_emit = _texto_xml_local(inf, 'emit/IE') or ''.join(
        c for c in (empresa.ie or '') if c.isalnum()
    )
    if ie_emit:
        _sub(det, 'IE', ie_emit)
    dest = etree.SubElement(det, 'dest')
    _sub(dest, tag_doc_dest, doc_dest)
    _sub(dest, 'UF', _texto_xml_local(inf, 'dest/enderDest/UF'))
    _sub(dest, 'vNF', _texto_xml_local(inf, 'total/ICMSTot/vNF') or '0.00')
    _sub(dest, 'vICMS', _texto_xml_local(inf, 'total/ICMSTot/vICMS') or '0.00')
    _sub(dest, 'vST', _texto_xml_local(inf, 'total/ICMSTot/vST') or '0.00')
    return evento


def _transmitir_evento_epec(nf, empresa, *, usuario=None) -> dict:
    """Transmite o evento EPEC ao Ambiente Nacional e grava o protocolo.

    cStat 135/136 = evento registrado (136 é o esperado no EPEC, pois a NF
    ainda não foi transmitida). Recusa/comunicação levanta
    ContingenciaSefazError e a NF continua XML_ASSINADO, pronta para nova
    tentativa do evento sem regenerar o XML.
    """
    from apps.fiscal.models import NFeSaida
    from apps.fiscal.nfe_integracao.adapters.carta_correcao_parser import (
        parse_carta_correcao_resposta,
    )
    from apps.fiscal.nfe_integracao.adapters.certificado_a1 import (
        carregar_certificado_empresa,
    )
    from apps.fiscal.nfe_integracao.adapters.exceptions import (
        CertificadoA1Error,
        PyNFeComunicacaoError,
    )
    from apps.fiscal.nfe_integracao.adapters.pynfe_adapter import (
        criar_comunicacao_evento_an,
        extrair_xml_resposta,
        transmitir_evento_nfe,
    )
    from apps.fiscal.nfe_saida_efeitos import _lock_nfe_saida

    homologacao = nf.ambiente_emissao != NFeSaida.AmbienteEmissao.PRODUCAO
    try:
        cert = carregar_certificado_empresa(empresa)
    except CertificadoA1Error as exc:
        raise ContingenciaSefazError(str(exc)) from exc
    senha = (empresa.senha_certificado or '').strip()
    uf = (empresa.uf or 'SP').strip()

    evento = _montar_xml_evento_epec(nf, empresa, homologacao=homologacao)
    try:
        from pynfe.processamento.assinatura import AssinaturaA1
    except ImportError as exc:
        raise ContingenciaSefazError(f'PyNFe indisponível ({exc}).') from exc
    evento_assinado = AssinaturaA1(cert.caminho, senha).assinar(evento)

    logger.warning(
        'CONTINGENCIA_EPEC_EVENTO_INICIO nfe_id=%s chave=%s homologacao=%s',
        nf.pk,
        nf.chave_acesso,
        homologacao,
    )
    try:
        comunicacao = criar_comunicacao_evento_an(
            uf,
            cert.caminho,
            senha,
            homologacao=homologacao,
        )
        resposta_bruta = transmitir_evento_nfe(comunicacao, evento_assinado, id_lote=nf.pk)
        xml_retorno = extrair_xml_resposta(resposta_bruta)
        resultado = parse_carta_correcao_resposta(xml_retorno)
    except PyNFeComunicacaoError as exc:
        with transaction.atomic():
            nf_lock = _lock_nfe_saida(nf.pk)
            _registrar_evento_contingencia(
                nf_lock,
                tipo='ERRO_TRANSMISSAO_SEFAZ',
                resumo={'tp_emis': TP_EMIS_EPEC, 'tp_evento': TP_EVENTO_EPEC, 'erro': str(exc)},
                observacao=f'Falha ao transmitir evento EPEC: {exc}',
                usuario=usuario,
            )
        raise ContingenciaSefazError(
            f'Falha de comunicação ao transmitir o evento EPEC: {exc}',
        ) from exc

    logger.warning(
        'CONTINGENCIA_EPEC_EVENTO_RETORNO nfe_id=%s cStat=%s protocolo=%s ok=%s',
        nf.pk,
        resultado.c_stat,
        resultado.protocolo,
        resultado.ok,
    )
    if not resultado.ok:
        with transaction.atomic():
            nf_lock = _lock_nfe_saida(nf.pk)
            _registrar_evento_contingencia(
                nf_lock,
                tipo='ERRO_TRANSMISSAO_SEFAZ',
                resumo={
                    'tp_emis': TP_EMIS_EPEC,
                    'tp_evento': TP_EVENTO_EPEC,
                    'cStat': resultado.c_stat,
                    'xMotivo': resultado.x_motivo,
                },
                observacao=(
                    f'Evento EPEC recusado: cStat {resultado.c_stat} - {resultado.x_motivo}'
                ),
                usuario=usuario,
            )
        raise ContingenciaSefazError(
            f'Evento EPEC recusado pela SEFAZ: cStat {resultado.c_stat} - '
            f'{resultado.x_motivo}. A NF continua assinada; corrija e tente '
            'emitir em contingência novamente.',
        )

    with transaction.atomic():
        nf_lock = _lock_nfe_saida(nf.pk)
        nf_lock.protocolo_autorizacao = resultado.protocolo or nf_lock.protocolo_autorizacao
        nf_lock.cstat_autorizacao = resultado.c_stat
        nf_lock.motivo_autorizacao = (
            f'EPEC registrado no Ambiente Nacional (cStat {resultado.c_stat} - '
            f'{resultado.x_motivo}). Transmitir a NF completa em até '
            f'{PRAZO_CONTINGENCIA_HORAS}h.'
        )
        nf_lock.xml_retorno = resultado.xml_retorno or nf_lock.xml_retorno
        nf_lock.save(
            update_fields=[
                'protocolo_autorizacao',
                'cstat_autorizacao',
                'motivo_autorizacao',
                'xml_retorno',
            ],
        )
        _registrar_evento_contingencia(
            nf_lock,
            tipo='CONTINGENCIA_EPEC_ATIVADA',
            resumo={
                'tp_emis': TP_EMIS_EPEC,
                'tp_evento': TP_EVENTO_EPEC,
                'chave_acesso': nf_lock.chave_acesso,
                'cStat': resultado.c_stat,
                'xMotivo': resultado.x_motivo,
                'protocolo': resultado.protocolo,
                'dh_reg_evento': resultado.dh_reg_evento,
                'ambiente': nf_lock.ambiente_emissao,
            },
            observacao=(
                'Evento EPEC registrado no Ambiente Nacional. '
                f'Transmitir a NF completa em até {PRAZO_CONTINGENCIA_HORAS}h, '
                'sem alterar o XML assinado.'
            ),
            usuario=usuario,
        )

    return {
        'autorizado': False,
        'protocolo': resultado.protocolo or '',
        'cstat': resultado.c_stat,
        'xmotivo': resultado.x_motivo,
        'status_emissao_sefaz': nf.status_emissao_sefaz,
    }


def _transmitir_svc(nf, empresa, *, tp_emis: str, xml_assinado: str):
    """Transmite o XML assinado para a SVC-AN/SVC-RS e parseia o retorno."""
    from apps.fiscal.nfe_emissao.pynfe_retorno import desempacotar_retorno_autorizacao_pynfe
    from apps.fiscal.nfe_emissao.retorno_sefaz import parse_resposta_autorizacao_pynfe
    from apps.fiscal.nfe_emissao.transmissao import _local_tag
    from apps.fiscal.nfe_integracao.adapters.certificado_a1 import carregar_certificado_empresa
    from apps.fiscal.nfe_integracao.adapters.exceptions import CertificadoA1Error
    from apps.fiscal.nfe_integracao.adapters.pynfe_adapter import (
        criar_comunicacao_contingencia,
        requests_sem_proxy_ambiente,
    )
    from apps.fiscal.models import NFeSaida

    homologacao = nf.ambiente_emissao != NFeSaida.AmbienteEmissao.PRODUCAO
    try:
        cert = carregar_certificado_empresa(empresa)
    except CertificadoA1Error as exc:
        raise ContingenciaSefazError(str(exc)) from exc

    senha = (empresa.senha_certificado or '').strip()
    uf = (empresa.uf or 'SP').strip()
    comunicacao = criar_comunicacao_contingencia(
        uf,
        cert.caminho,
        senha,
        homologacao=homologacao,
        tp_emis=tp_emis,
    )

    from lxml import etree

    root = etree.fromstring(xml_assinado.encode('utf-8'))
    nfe_el = root
    if _local_tag(root.tag) != 'NFe':
        for child in root:
            if _local_tag(child.tag) == 'NFe':
                nfe_el = child
                break

    logger.warning(
        'CONTINGENCIA_TRANSMISSAO_INICIO nfe_id=%s tp_emis=%s chave=%s homologacao=%s',
        nf.pk,
        tp_emis,
        nf.chave_acesso,
        homologacao,
    )
    # Assincrono (indSinc=0): a SVC-AN respondeu cStat 999 no sincrono
    # (11/12/2026); lote assincrono + consulta de recibo e o caminho padrao.
    import time as _time

    def _parse(retorno):
        parsed = desempacotar_retorno_autorizacao_pynfe(retorno)
        return parse_resposta_autorizacao_pynfe(
            parsed.codigo,
            parsed.resultado,
            xml_enviado=xml_assinado,
        )

    try:
        with requests_sem_proxy_ambiente():
            retorno_bruto = comunicacao.autorizacao(
                modelo='nfe',
                nota_fiscal=nfe_el,
                id_lote=int(_time.time()) % 1000000000,
                ind_sinc=1,
                timeout=180,
            )
            resultado = _parse(retorno_bruto)
            recibo = resultado.recibo or (resultado.lote.recibo if resultado.lote else '')
            logger.warning(
                'CONTINGENCIA_LOTE nfe_id=%s cStatLote=%s recibo=%s',
                nf.pk,
                resultado.lote.c_stat if resultado.lote else '',
                recibo,
            )
            tentativas = 0
            while recibo and not resultado.autorizado and not (resultado.nfe and resultado.nfe.c_stat) and tentativas < 12:
                _time.sleep(10)
                tentativas += 1
                retorno_recibo = comunicacao.consulta_recibo('nfe', recibo)
                resultado = _parse(retorno_recibo)
                logger.warning(
                    'CONTINGENCIA_RECIBO nfe_id=%s tentativa=%s cStatLote=%s cStatNfe=%s',
                    nf.pk,
                    tentativas,
                    resultado.lote.c_stat if resultado.lote else '',
                    resultado.nfe.c_stat if resultado.nfe else '',
                )
                if resultado.lote and resultado.lote.c_stat not in ('105', '103'):
                    break
    except ContingenciaSefazError:
        raise
    except Exception as exc:
        raise ContingenciaSefazError(
            f'Falha de comunicação com a {TP_EMIS_PERMITIDOS_NFE[tp_emis]}: {exc}',
        ) from exc
    logger.warning(
        'CONTINGENCIA_TRANSMISSAO_RETORNO nfe_id=%s tp_emis=%s autorizado=%s cStat=%s',
        nf.pk,
        tp_emis,
        resultado.autorizado,
        resultado.nfe.c_stat if resultado.nfe else '',
    )
    return resultado


def _validar_xml_contingencia(nf, xml_pre: str, xml_assinado: str, xml_envio_lote: str) -> None:
    from apps.fiscal.nfe_emissao.schema_validacao import validar_emissao_completa

    validacao = validar_emissao_completa(
        xml_assinado,
        xml_envio_lote,
        validar_assinado=True,
        xml_pre_assinatura=xml_pre,
    )
    if not validacao.get('ok'):
        erros = validacao.get('erros') or []
        detalhe = erros[0].get('mensagem') if erros and isinstance(erros[0], dict) else ''
        raise ContingenciaSefazError(
            f'XML de contingência inválido na validação local (XSD): {detalhe or validacao.get("tipo")}',
        )


def transmitir_pendentes_contingencia(empresa, *, usuario=None) -> dict:
    """Transmite as NFs de contingência ainda não autorizadas.

    SVC pendente retransmite para a própria SVC (mesma chave). EPEC pendente
    transmite a NF completa na numeração normal quando a SEFAZ restabelecer.
    """
    from apps.fiscal.models import ContingenciaSefaz, NFeSaida

    pendentes = list(
        NFeSaida.objects.filter(
            empresa_emitente=empresa,
            tipo_emissao__in=(TP_EMIS_EPEC, TP_EMIS_SVC_AN, TP_EMIS_SVC_RS),
            status_emissao_sefaz__in=(
                NFeSaida.StatusEmissaoSefaz.XML_ASSINADO,
                NFeSaida.StatusEmissaoSefaz.XML_GERADO,
                NFeSaida.StatusEmissaoSefaz.ERRO_TRANSMISSAO,
                NFeSaida.StatusEmissaoSefaz.ERRO_RETORNO_SEFAZ,
                NFeSaida.StatusEmissaoSefaz.ENVIADA_HOMOLOGACAO,
                # Rejeicao transitoria (ex.: 468 EPEC ainda nao replicado na UF
                # de origem) nao encerra a pendencia: retransmitir o mesmo XML.
                NFeSaida.StatusEmissaoSefaz.REJEITADA_PRODUCAO,
                NFeSaida.StatusEmissaoSefaz.REJEITADA_HOMOLOGACAO,
            ),
        ),
    )

    resultados: list[dict] = []
    for nf in pendentes:
        try:
            if nf.tipo_emissao in TP_EMIS_SVC:
                emitir_em_contingencia(nf, usuario=usuario)
            else:
                _transmitir_nf_contingencia(nf, usuario=usuario)
            resultados.append({'nfe_id': nf.pk, 'numero': nf.numero_nfe, 'sucesso': True})
        except Exception as exc:  # noqa: BLE001 — agregar erros por NF
            resultados.append({'nfe_id': nf.pk, 'numero': nf.numero_nfe, 'sucesso': False, 'erro': str(exc)})
            logger.exception('CONTINGENCIA_TRANSMISSAO_FALHOU nfe_id=%s', nf.pk)

    encerradas = not ContingenciaSefaz.objects.filter(empresa=empresa, ativa=True).exists()
    return {
        'empresa_id': empresa.pk,
        'total': len(pendentes),
        'sucesso': [r for r in resultados if r['sucesso']],
        'falhas': [r for r in resultados if not r['sucesso']],
        'contingencia_encerrada': encerradas,
    }


def _recomputar_chave_com_tp_emis(nf, tp_emis: str):
    """Recomputa a chave oficial trocando o tpEmis (composição da chave)."""
    from apps.fiscal.nfe_integracao.nfe_chave_acesso import montar_chave_acesso_nfe

    base = nf.chave_acesso[:43]
    # cUF(2) + aamm(4) + CNPJ(14) + mod(2) + serie(3) + nNF(9) = 34 dígitos;
    # tpEmis é o dígito seguinte (índice 34), seguido do cNF(8).
    chave_sem_tpe = base[:34] + base[35:]
    return montar_chave_acesso_nfe(
        cuf=chave_sem_tpe[:2],
        aamm=chave_sem_tpe[2:6],
        cnpj_emitente=chave_sem_tpe[6:20],
        modelo=chave_sem_tpe[20:22],
        serie=chave_sem_tpe[22:25],
        nnf=chave_sem_tpe[25:34],
        tp_emis=tp_emis,
        codigo_numerico=chave_sem_tpe[34:],
    )


def _gerar_xml_contingencia(nf, *, tp_emis: str, chave_nova, dh_cont: str, x_just: str) -> tuple[str, str]:
    """Gera o XML oficial de contingência (chave nova, dhCont, xJust) e assina.

    Retorna (xml_pre_assinatura, xml_assinado).
    """
    from apps.fiscal.nfe_emissao.assinatura import assinar_xml_nfe
    from apps.fiscal.nfe_emissao.xml_compactacao import normalizar_xml_para_assinatura_nfe
    from apps.fiscal.nfe_emissao.xml_oficial import montar_tnfe_emissao
    from apps.fiscal.nfe_emissao.xml_serializacao import serializar_tnfe_nfe

    empresa = _empresa_emitente(nf)
    dados = _preparar_dados_emissao_contingencia(nf)
    tp_amb = '1' if nf.ambiente_emissao == 'producao' else '2'

    try:
        tnfe = montar_tnfe_emissao(
            dados,
            nfe_saida=nf,
            chave=chave_nova,
            serie=nf.serie_nfe,
            nnf=nf.numero_nfe,
            codigo_numerico=nf.codigo_numerico,
            tp_amb=tp_amb,
        )
    except Exception as exc:
        raise ContingenciaSefazError(f'Falha ao montar XML de contingência: {exc}') from exc

    tnfe.infNFe.ide.tpEmis = tp_emis
    tnfe.infNFe.ide.dhCont = dh_cont
    tnfe.infNFe.ide.xJust = x_just
    xml_pre = normalizar_xml_para_assinatura_nfe(
        serializar_tnfe_nfe(tnfe).encode('utf-8'),
    ).decode('utf-8')

    try:
        xml_assinado = assinar_xml_nfe(xml_pre.encode('utf-8'), empresa, nfe_saida=nf)
    except Exception as exc:
        raise ContingenciaSefazError(f'Falha ao assinar XML de contingência: {exc}') from exc
    if isinstance(xml_assinado, bytes):
        xml_assinado = xml_assinado.decode('utf-8')
    return xml_pre, xml_assinado


def _preparar_dados_emissao_contingencia(nf) -> dict:
    from apps.fiscal.nfe_emissao.xml_oficial import _preparar_dados_emissao

    dados = _preparar_dados_emissao(nf, incluir_validacao_emissao=False)
    if dados.get('bloqueado'):
        raise ContingenciaSefazError(dados.get('mensagem') or 'NF-e bloqueada para emissão.')
    if not dados.get('emitente'):
        dados['emitente'] = {}
    return dados


def _transmitir_nf_contingencia(nf, *, usuario=None) -> dict:
    """Transmite a NF completa de um EPEC pendente (SEFAZ restabelecida).

    Regra do EPEC: o XML assinado NÃO pode ser alterado — transmite-se o
    ``xml_assinado`` gravado, direto para a SEFAZ de origem, sem passar pelo
    fluxo normal de emissão (que regeneraria o XML e quebraria o vínculo
    com o evento EPEC já registrado).
    """
    from apps.fiscal.models import NFeSaida
    from apps.fiscal.nfe_saida_efeitos import _lock_nfe_saida

    with transaction.atomic():
        nf = _lock_nfe_saida(nf.pk)
        if nf.status_emissao_sefaz in (
            NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO,
            NFeSaida.StatusEmissaoSefaz.AUTORIZADA_HOMOLOGACAO,
        ):
            raise ContingenciaSefazError('NF-e já autorizada; nada a transmitir.')
        if not nf.xml_assinado:
            raise ContingenciaSefazError(
                'NF-e de contingência sem XML assinado; transmissão impossível '
                'sem regenerar o documento.',
            )
        xml_assinado = nf.xml_assinado
        xml_envio_lote = nf.xml_envio_lote or ''
        ambiente = nf.ambiente_emissao
        empresa = _empresa_emitente(nf)

    if ambiente == NFeSaida.AmbienteEmissao.PRODUCAO:
        from apps.fiscal.nfe_emissao.config_producao import exigir_producao_habilitada
        from apps.fiscal.nfe_emissao.transmissao_producao import transmitir_nfe_producao

        exigir_producao_habilitada()
        resultado = transmitir_nfe_producao(nf, xml_assinado, empresa)
    else:
        from apps.fiscal.nfe_emissao.transmissao import transmitir_nfe_homologacao

        resultado = transmitir_nfe_homologacao(nf, xml_assinado, empresa)

    with transaction.atomic():
        nf = _lock_nfe_saida(nf.pk)
        if ambiente == NFeSaida.AmbienteEmissao.PRODUCAO:
            from apps.fiscal.nfe_emissao.aplicar_resultado import (
                aplicar_resultado_sefaz_producao,
            )

            nf = aplicar_resultado_sefaz_producao(
                nf, resultado, empresa=empresa, usuario=usuario,
                xml_envio=xml_envio_lote or xml_assinado,
            )
        else:
            from apps.fiscal.nfe_emissao.aplicar_resultado import (
                aplicar_resultado_sefaz_homologacao,
            )

            nf = aplicar_resultado_sefaz_homologacao(
                nf, resultado, empresa=empresa, usuario=usuario,
                xml_envio=xml_envio_lote or xml_assinado,
            )
        _registrar_evento_contingencia(
            nf,
            tipo='CONTINGENCIA_TRANSMITIDA',
            resumo={
                'tp_emis': nf.tipo_emissao,
                'autorizado': resultado.autorizado,
                'cStat': resultado.nfe.c_stat if resultado.nfe else '',
                'xMotivo': resultado.nfe.x_motivo if resultado.nfe else '',
                'protocolo': resultado.protocolo,
                'ambiente': ambiente,
                'xml_preservado': True,
            },
            observacao=(
                'NF completa do EPEC transmitida à SEFAZ de origem com o '
                'XML assinado original (sem regeneração).'
            ),
            usuario=usuario,
        )

    financeiro_auto = None
    if resultado.autorizado and ambiente == NFeSaida.AmbienteEmissao.PRODUCAO:
        from apps.fiscal.nfe_saida_financeiro import (
            gerar_contas_receber_automatico_apos_autorizacao_producao,
        )

        nf.refresh_from_db()
        financeiro_auto = gerar_contas_receber_automatico_apos_autorizacao_producao(
            nf, usuario=usuario,
        )

    nf.refresh_from_db()
    retorno = {
        'nfe_id': nf.pk,
        'tp_emis': nf.tipo_emissao,
        'chave_acesso': nf.chave_acesso,
        'autorizado': bool(resultado.autorizado),
        'protocolo': nf.protocolo_autorizacao or resultado.protocolo or '',
        'cstat': nf.cstat_autorizacao or '',
        'xmotivo': nf.motivo_autorizacao or '',
        'status_emissao_sefaz': nf.status_emissao_sefaz,
        'pendente_transmissao': not resultado.autorizado,
        'mensagem': (
            'NF-e do EPEC autorizada pela SEFAZ de origem.'
            if resultado.autorizado
            else f'Retorno da transmissão do EPEC: cStat {nf.cstat_autorizacao} '
            f'- {nf.motivo_autorizacao}'
        ),
    }
    if financeiro_auto is not None:
        retorno['financeiro'] = financeiro_auto
    if not resultado.autorizado:
        # Preservar o protocolo do evento EPEC no campo (a rejeicao transitoria,
        # ex. 468, limpa o campo); a rejeicao fica registrada no evento acima.
        protocolo_epec = _protocolo_epec_registrado(nf)
        if protocolo_epec:
            nf.protocolo_autorizacao = protocolo_epec
            nf.cstat_autorizacao = '136'
            nf.save(update_fields=['protocolo_autorizacao', 'cstat_autorizacao'])
        raise ContingenciaSefazError(retorno['mensagem'])
    return retorno


def _registrar_evento_contingencia(nf, *, tipo: str, resumo: dict, observacao: str, usuario=None) -> None:
    from apps.fiscal.nfe_saida_efeitos import _registrar_evento

    _registrar_evento(
        nf,
        tipo=tipo,
        status_anterior=nf.status_emissao_sefaz or '',
        status_novo=nf.status_emissao_sefaz or '',
        resumo=resumo,
        observacao=observacao,
        usuario=usuario,
    )
