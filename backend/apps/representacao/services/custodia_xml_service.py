"""Serviços de custódia imutável de XMLs originais e controle de download auditado."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.representacao.models import (
    ArquivoXmlRepresentacao,
    DocumentoFiscalTerceiro,
    LogImportacaoXmlRepresentacao,
    LoteImportacaoXmlRepresentacao,
)
from apps.representacao.permissions import usuario_tem_alguma_permissao
from apps.representacao.services.auditoria_rep import auditar_documento_terceiro, snapshot_documento_terceiro

_XML_ENCODING_RE = re.compile(rb'encoding\s*=\s*["\']([A-Za-z0-9._-]+)["\']', re.IGNORECASE)


def detectar_encoding_xml(raw_bytes: bytes) -> str:
    if raw_bytes.startswith(b'\xef\xbb\xbf'):
        return 'utf-8-sig'
    head = raw_bytes[:256]
    match = _XML_ENCODING_RE.search(head)
    if match:
        try:
            return match.group(1).decode('ascii').strip().lower()
        except Exception:
            pass
    try:
        raw_bytes.decode('utf-8')
        return 'utf-8'
    except UnicodeDecodeError:
        return 'latin-1'


def calcular_sha256_bytes(raw_bytes: bytes) -> str:
    return hashlib.sha256(raw_bytes).hexdigest()


@transaction.atomic
def armazenar_xml_imutavel(
    *,
    empresa,
    tipo_xml: str,
    nome_arquivo_original: str,
    conteudo_bytes: bytes,
    chave_documento: str = '',
    lote_importacao: LoteImportacaoXmlRepresentacao | None = None,
    usuario=None,
    mime_type: str = 'application/xml',
) -> tuple[ArquivoXmlRepresentacao, bool]:
    """
    Armazena bytes exatos do XML sem re-serialização.

    Retorna `(arquivo, criado)`. Se já existir arquivo idêntico para `(empresa, tipo_xml, sha256)`,
    reaproveita de forma idempotente sem sobrescrever o original.
    """
    if not isinstance(conteudo_bytes, (bytes, bytearray, memoryview)):
        raise ValidationError({'conteudo_bytes': 'Conteúdo do XML deve ser binário (bytes).'})
    raw = bytes(conteudo_bytes)
    if not raw:
        raise ValidationError({'conteudo_bytes': 'O arquivo XML enviado está vazio.'})

    sha256 = calcular_sha256_bytes(raw)
    existente = (
        ArquivoXmlRepresentacao.objects.filter(
            empresa=empresa,
            tipo_xml=tipo_xml,
            sha256=sha256,
        )
        .order_by('id')
        .first()
    )
    if existente is not None:
        return existente, False

    nome_seguro = (nome_arquivo_original or 'documento.xml').strip()[:255] or 'documento.xml'
    arquivo = ArquivoXmlRepresentacao.objects.create(
        empresa=empresa,
        lote_importacao=lote_importacao,
        tipo_xml=tipo_xml,
        nome_arquivo_original=nome_seguro,
        mime_type=(mime_type or 'application/xml')[:80],
        encoding_detectado=detectar_encoding_xml(raw)[:32],
        conteudo_bytes=raw,
        sha256=sha256,
        tamanho_bytes=len(raw),
        chave_documento=(chave_documento or '')[:64],
        enviado_por=usuario,
    )
    return arquivo, True


def verificar_integridade_arquivo_xml(arquivo_xml: ArquivoXmlRepresentacao) -> dict[str, Any]:
    raw = arquivo_xml.raw_bytes()
    sha256_calculado = calcular_sha256_bytes(raw)
    tamanho_calculado = len(raw)
    integro = (
        sha256_calculado == arquivo_xml.sha256
        and tamanho_calculado == arquivo_xml.tamanho_bytes
    )
    return {
        'arquivo_xml_id': arquivo_xml.pk,
        'nome_arquivo_original': arquivo_xml.nome_arquivo_original,
        'sha256_armazenado': arquivo_xml.sha256,
        'sha256_calculado': sha256_calculado,
        'tamanho_armazenado': arquivo_xml.tamanho_bytes,
        'tamanho_calculado': tamanho_calculado,
        'integro': integro,
    }


def registrar_log_importacao_xml(
    *,
    lote: LoteImportacaoXmlRepresentacao,
    nome_arquivo: str,
    resultado: str,
    mensagem: str = '',
    arquivo_xml: ArquivoXmlRepresentacao | None = None,
    sha256: str = '',
    chave_identificada: str = '',
    diagnostico_json: dict[str, Any] | None = None,
    usuario=None,
) -> LogImportacaoXmlRepresentacao:
    return LogImportacaoXmlRepresentacao.objects.create(
        lote=lote,
        arquivo_xml=arquivo_xml,
        nome_arquivo=(nome_arquivo or 'documento.xml')[:255],
        sha256=(sha256 or '')[:64],
        chave_identificada=(chave_identificada or '')[:64],
        resultado=resultado,
        mensagem=(mensagem or '')[:255],
        diagnostico_json=diagnostico_json or {},
        usuario=usuario,
    )


def obter_xml_original_auditado(
    *,
    arquivo_xml: ArquivoXmlRepresentacao,
    usuario,
    documento: DocumentoFiscalTerceiro | None = None,
    motivo: str = '',
) -> tuple[bytes, str, str]:
    """
    Valida permissão dedicada `representacao.acessar_xml_original`, verifica integridade SHA-256
    e grava trilha de auditoria (`acao='download_xml'`) antes de retornar os bytes exatos.
    """
    if not usuario_tem_alguma_permissao(usuario, ('representacao.acessar_xml_original',)):
        raise PermissionDenied(
            'Você não tem permissão para visualizar ou baixar arquivos XML originais da representação.'
        )

    verificacao = verificar_integridade_arquivo_xml(arquivo_xml)
    if not verificacao['integro']:
        raise ValidationError(
            'Falha de integridade: o hash SHA-256 atual do XML diverge do hash custodiado.'
        )

    doc_ref = documento
    if doc_ref is None:
        doc_ref = DocumentoFiscalTerceiro.objects.filter(arquivo_xml=arquivo_xml).first()

    if doc_ref is not None:
        snap = snapshot_documento_terceiro(doc_ref)
        auditar_documento_terceiro(
            usuario=usuario,
            documento=doc_ref,
            operacao='update',
            estado_anterior=snap,
            estado_posterior=snap,
            acao='download_xml',
            anexos={
                'arquivo_xml_id': arquivo_xml.pk,
                'sha256': arquivo_xml.sha256,
                'tamanho_bytes': arquivo_xml.tamanho_bytes,
                'nome_arquivo_original': arquivo_xml.nome_arquivo_original,
                'motivo': (motivo or '').strip()[:255],
            },
            permitir_evento_sem_diff=True,
        )

    return arquivo_xml.raw_bytes(), arquivo_xml.nome_arquivo_original, arquivo_xml.mime_type
