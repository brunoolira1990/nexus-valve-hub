"""Serviço do Domínio 1 — Eventos Fiscais oficiais SEFAZ/NF-e de terceiros."""

from __future__ import annotations

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum

from apps.representacao.models import (
    ArquivoXmlRepresentacao,
    DocumentoFiscalTerceiro,
    EventoFiscalDocumentoTerceiro,
    LoteImportacaoXmlRepresentacao,
)
from apps.representacao.services.auditoria_rep import (
    auditar_documento_terceiro,
    auditar_evento_fiscal,
    snapshot_documento_terceiro,
    snapshot_evento_fiscal,
)
from apps.representacao.services.custodia_xml_service import armazenar_xml_imutavel
from apps.representacao.services.vinculo_faturamento_service import (
    recalcular_saldos_documento_e_pedidos,
)
from apps.representacao.services.xml_terceiro_parser import (
    ParsedEventoTerceiro,
    detectar_tipo_xml_terceiro,
    parse_evento_sefaz_element,
)

TP_EVENTO_CANCELAMENTO = '110111'
TP_EVENTO_CARTA_CORRECAO = '110110'
TOLERANCIA_CENTAVOS = Decimal('0.05')


def _classificar_tp_evento(tp_evento: str) -> str:
    if tp_evento == TP_EVENTO_CANCELAMENTO:
        return EventoFiscalDocumentoTerceiro.TipoEventoFiscal.CANCELAMENTO_SEFAZ_110111
    if tp_evento == TP_EVENTO_CARTA_CORRECAO:
        return EventoFiscalDocumentoTerceiro.TipoEventoFiscal.CARTA_CORRECAO_110110
    return EventoFiscalDocumentoTerceiro.TipoEventoFiscal.OUTRO_EVENTO_SEFAZ


@transaction.atomic
def importar_xml_evento_sefaz(
    *,
    empresa,
    nome_arquivo: str,
    conteudo_bytes: bytes,
    usuario=None,
    lote_importacao: LoteImportacaoXmlRepresentacao | None = None,
    parsed: ParsedEventoTerceiro | None = None,
) -> tuple[EventoFiscalDocumentoTerceiro, bool]:
    """
    Processa um XML oficial de evento SEFAZ (`procEventoNFe` / `evento`), custodiando
    os bytes originais sem alteração e aplicando o reflexo fiscal no documento original.
    """
    if parsed is None:
        kind, root = detectar_tipo_xml_terceiro(conteudo_bytes)
        if kind != 'EVENTO':
            raise ValidationError({'arquivo': 'O XML informado não é um evento oficial SEFAZ.'})
        parsed = parse_evento_sefaz_element(root)

    documento = (
        DocumentoFiscalTerceiro.objects.select_for_update()
        .filter(empresa=empresa, chave_acesso=parsed.chave_acesso)
        .first()
    )
    if documento is None:
        raise ValidationError(
            {
                'chave_acesso': (
                    f'NF-e original {parsed.chave_acesso} não encontrada nesta empresa. '
                    f'Importe a NF-e de terceiro antes de importar seu evento SEFAZ.'
                )
            }
        )

    existente = EventoFiscalDocumentoTerceiro.objects.filter(
        documento=documento,
        codigo_tp_evento=parsed.tp_evento,
        sequencial_evento=parsed.n_seq_evento,
    ).first()
    if existente is not None:
        return existente, False

    arquivo_xml, _ = armazenar_xml_imutavel(
        empresa=empresa,
        tipo_xml=ArquivoXmlRepresentacao.TipoXml.EVENTO_NFE_TERCEIRO,
        nome_arquivo_original=nome_arquivo,
        conteudo_bytes=conteudo_bytes,
        chave_documento=parsed.chave_acesso,
        lote_importacao=lote_importacao,
        usuario=usuario,
    )

    tipo_evento = _classificar_tp_evento(parsed.tp_evento)
    justificativa = parsed.x_just or parsed.x_correcao or parsed.x_motivo
    valor_impacto = (
        documento.v_nf
        if tipo_evento == EventoFiscalDocumentoTerceiro.TipoEventoFiscal.CANCELAMENTO_SEFAZ_110111
        else Decimal('0')
    )

    evento = EventoFiscalDocumentoTerceiro.objects.create(
        documento=documento,
        arquivo_xml=arquivo_xml,
        tipo_evento_fiscal=tipo_evento,
        codigo_tp_evento=parsed.tp_evento,
        protocolo_evento=parsed.protocolo,
        id_evento=parsed.id_evento,
        sequencial_evento=parsed.n_seq_evento,
        data_evento=parsed.dh_evento,
        descricao_oficial=parsed.desc_evento or tipo_evento,
        justificativa_sefaz=justificativa,
        valor_impacto_fiscal=valor_impacto,
        evento_json=parsed.evento_json,
        registrado_por=usuario,
    )

    if tipo_evento == EventoFiscalDocumentoTerceiro.TipoEventoFiscal.CANCELAMENTO_SEFAZ_110111:
        snap_doc_antes = snapshot_documento_terceiro(documento)
        documento.status_fiscal = DocumentoFiscalTerceiro.StatusFiscal.CANCELADA
        documento.save(update_fields=['status_fiscal', 'atualizado_em'])
        recalcular_saldos_documento_e_pedidos(documento=documento, usuario=usuario)
        auditar_documento_terceiro(
            usuario=usuario,
            documento=documento,
            operacao='update',
            estado_anterior=snap_doc_antes,
            acao='cancelamento_sefaz_110111',
            anexos={'evento_fiscal_id': evento.pk, 'protocolo': parsed.protocolo},
        )

    auditar_evento_fiscal(
        usuario=usuario,
        evento=evento,
        operacao='create',
        estado_anterior={},
        acao='importar_evento_sefaz',
    )
    return evento, True


@transaction.atomic
def registrar_correlacao_nfe_fiscal(
    *,
    documento_original: DocumentoFiscalTerceiro,
    documento_correlato: DocumentoFiscalTerceiro,
    usuario=None,
) -> tuple[EventoFiscalDocumentoTerceiro, bool]:
    """
    Vincula uma NF-e de devolução (`finNFe=4`) ou complementar (`finNFe=2`) à NF-e original,
    registrando o evento fiscal oficial e atualizando o status fiscal e saldos dos pedidos.
    """
    documento_original = DocumentoFiscalTerceiro.objects.select_for_update().get(
        pk=documento_original.pk
    )
    if documento_correlato.pk == documento_original.pk:
        raise ValidationError(
            {'documento_correlato': 'Um documento fiscal não pode referenciar a si mesmo.'}
        )
    if documento_correlato.empresa_id != documento_original.empresa_id:
        raise ValidationError(
            {'documento_correlato': 'O documento correlato pertence a outra empresa.'}
        )

    if documento_correlato.tipo_documento == DocumentoFiscalTerceiro.TipoDocumento.NFE_DEVOLUCAO:
        tipo_ev = EventoFiscalDocumentoTerceiro.TipoEventoFiscal.NFE_DEVOLUCAO_VINCULADA
        desc = f'NF-e de devolução #{documento_correlato.numero}/{documento_correlato.serie}'
    elif (
        documento_correlato.tipo_documento == DocumentoFiscalTerceiro.TipoDocumento.NFE_COMPLEMENTAR
    ):
        tipo_ev = EventoFiscalDocumentoTerceiro.TipoEventoFiscal.NFE_COMPLEMENTAR_VINCULADA
        desc = f'NF-e complementar #{documento_correlato.numero}/{documento_correlato.serie}'
    else:
        raise ValidationError(
            {
                'documento_correlato': (
                    'Informe uma NF-e de devolução (finNFe=4) ou NF-e complementar (finNFe=2).'
                )
            }
        )

    existente = EventoFiscalDocumentoTerceiro.objects.filter(
        documento=documento_original,
        documento_correlato=documento_correlato,
        tipo_evento_fiscal=tipo_ev,
    ).first()
    if existente is not None:
        return existente, False

    if documento_correlato.documento_referenciado_id != documento_original.pk:
        documento_correlato.documento_referenciado = documento_original
        if not documento_correlato.chave_referenciada:
            documento_correlato.chave_referenciada = documento_original.chave_acesso
        documento_correlato.save(
            update_fields=['documento_referenciado', 'chave_referenciada', 'atualizado_em']
        )

    evento = EventoFiscalDocumentoTerceiro.objects.create(
        documento=documento_original,
        arquivo_xml=documento_correlato.arquivo_xml,
        documento_correlato=documento_correlato,
        tipo_evento_fiscal=tipo_ev,
        codigo_tp_evento=f'finNFe:{documento_correlato.finalidade_nfe}',
        data_evento=documento_correlato.data_emissao,
        descricao_oficial=desc[:255],
        justificativa_sefaz=documento_correlato.natureza_operacao,
        valor_impacto_fiscal=documento_correlato.v_nf,
        evento_json={
            'chave_correlata': documento_correlato.chave_acesso,
            'numero_correlato': documento_correlato.numero,
            'finalidade_nfe': documento_correlato.finalidade_nfe,
            'v_nf': str(documento_correlato.v_nf),
        },
        registrado_por=usuario,
    )

    if tipo_ev == EventoFiscalDocumentoTerceiro.TipoEventoFiscal.NFE_DEVOLUCAO_VINCULADA:
        snap_antes = snapshot_documento_terceiro(documento_original)
        total_devolvido = (
            EventoFiscalDocumentoTerceiro.objects.filter(
                documento=documento_original,
                tipo_evento_fiscal=EventoFiscalDocumentoTerceiro.TipoEventoFiscal.NFE_DEVOLUCAO_VINCULADA,
            ).aggregate(total=Sum('valor_impacto_fiscal'))['total']
            or Decimal('0')
        )
        if documento_original.status_fiscal != DocumentoFiscalTerceiro.StatusFiscal.CANCELADA:
            if (
                documento_original.v_nf > Decimal('0')
                and total_devolvido >= (documento_original.v_nf - TOLERANCIA_CENTAVOS)
            ):
                documento_original.status_fiscal = (
                    DocumentoFiscalTerceiro.StatusFiscal.DEVOLVIDA_TOTAL
                )
            else:
                documento_original.status_fiscal = (
                    DocumentoFiscalTerceiro.StatusFiscal.DEVOLVIDA_PARCIAL
                )
            documento_original.save(update_fields=['status_fiscal', 'atualizado_em'])
        recalcular_saldos_documento_e_pedidos(documento=documento_original, usuario=usuario)
        auditar_documento_terceiro(
            usuario=usuario,
            documento=documento_original,
            operacao='update',
            estado_anterior=snap_antes,
            acao='vincular_devolucao_fiscal',
            anexos={
                'evento_fiscal_id': evento.pk,
                'documento_correlato_id': documento_correlato.pk,
                'valor_devolucao': str(documento_correlato.v_nf),
            },
        )

    auditar_evento_fiscal(
        usuario=usuario,
        evento=evento,
        operacao='create',
        estado_anterior={},
        estado_posterior=snapshot_evento_fiscal(evento),
        acao='correlacao_nfe_fiscal',
    )
    return evento, True
