"""Serviço de importação contextual de XMLs de terceiros e aprovação auditada de exceções."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.cadastros.models import Cliente
from apps.representacao.models import (
    ArquivoXmlRepresentacao,
    DocumentoFiscalTerceiro,
    EmpresaRepresentada,
    EventoComercialRepresentacao,
    FilialRepresentadaAutorizada,
    ItemDocumentoFiscalTerceiro,
    LogImportacaoXmlRepresentacao,
    LoteImportacaoXmlRepresentacao,
    PedidoRepresentacao,
)
from apps.representacao.services.auditoria_rep import (
    auditar_documento_terceiro,
    snapshot_documento_terceiro,
)
from apps.representacao.services.custodia_xml_service import (
    armazenar_xml_imutavel,
    calcular_sha256_bytes,
    registrar_log_importacao_xml,
)
from apps.representacao.services.evento_fiscal_service import (
    importar_xml_evento_sefaz,
    registrar_correlacao_nfe_fiscal,
)
from apps.representacao.services.xml_terceiro_parser import (
    ParsedNFeTerceiro,
    XmlTerceiroParseError,
    detectar_tipo_xml_terceiro,
    parse_evento_sefaz_element,
    parse_nfe_terceiro_element,
)

CSTATS_DENEGADOS = {'110', '301', '302', '303'}


def _digits(value: str | None) -> str:
    return ''.join(ch for ch in (value or '') if ch.isdigit())


def _buscar_representada_por_cnpj(cnpj_digits: str) -> tuple[EmpresaRepresentada | None, str]:
    if not cnpj_digits:
        return None, ''
    for rep in EmpresaRepresentada.objects.filter(ativo=True).only('id', 'cnpj', 'razao_social'):
        if _digits(rep.cnpj) == cnpj_digits:
            return rep, 'MATRIZ'
    for filial in FilialRepresentadaAutorizada.objects.filter(
        ativo=True, representada__ativo=True
    ).select_related('representada'):
        if _digits(filial.cnpj) == cnpj_digits:
            return filial.representada, 'FILIAL_AUTORIZADA'
    return None, ''


def _cnpjs_autorizados_representada(representada: EmpresaRepresentada) -> set[str]:
    cnpjs = {_digits(representada.cnpj)}
    for filial in representada.filiais_autorizadas.filter(ativo=True).only('cnpj'):
        dig = _digits(filial.cnpj)
        if dig:
            cnpjs.add(dig)
    return {c for c in cnpjs if c}


def _buscar_cliente_por_cnpj(cnpj_digits: str) -> Cliente | None:
    if not cnpj_digits:
        return None
    for cli in Cliente.objects.only('id', 'cnpj', 'razao_social'):
        if _digits(cli.cnpj) == cnpj_digits:
            return cli
    return None


def _classificar_tipo_documento(finalidade_nfe: str) -> str:
    if finalidade_nfe == '4':
        return DocumentoFiscalTerceiro.TipoDocumento.NFE_DEVOLUCAO
    if finalidade_nfe == '2':
        return DocumentoFiscalTerceiro.TipoDocumento.NFE_COMPLEMENTAR
    if finalidade_nfe == '3':
        return DocumentoFiscalTerceiro.TipoDocumento.NFE_AJUSTE
    return DocumentoFiscalTerceiro.TipoDocumento.NFE_FATURAMENTO


@dataclass
class AvaliacaoContextoXml:
    representada: EmpresaRepresentada | None
    cliente: Cliente | None
    documento_referenciado: DocumentoFiscalTerceiro | None
    status_validacao_operacional: str
    validacoes_json: dict[str, Any]


def avaliar_contexto_nfe_terceiro(
    *,
    empresa,
    parsed: ParsedNFeTerceiro,
    representada_informada: EmpresaRepresentada | None = None,
    pedido_informado: PedidoRepresentacao | None = None,
) -> AvaliacaoContextoXml:
    """
    Valida papéis (emitente, destinatário, refNFe, valores e itens) à luz da operação,
    da representada (incluindo filiais autorizadas), do cliente comprador e do pedido.

    Em vez de bloqueio genérico cego, classifica divergências contextuais em
    `PENDENTE_AUTORIZACAO_EXCECAO` para deliberação auditada quando legítimas.
    """
    divergencias: list[dict[str, Any]] = []
    alertas: list[dict[str, Any]] = []

    tipo_doc = _classificar_tipo_documento(parsed.finalidade_nfe)

    doc_ref = None
    for chave_ref in parsed.chaves_referenciadas:
        doc_ref = DocumentoFiscalTerceiro.objects.filter(
            empresa=empresa, chave_acesso=chave_ref
        ).select_related('representada', 'cliente').first()
        if doc_ref is not None:
            break

    # Resolução de emitente/destinatário considerando devolução emitida pelo cliente
    rep_emit, origem_emit = _buscar_representada_por_cnpj(parsed.cnpj_emitente)
    rep_dest, origem_dest = _buscar_representada_por_cnpj(parsed.cnpj_destinatario)

    devolucao_emitida_pelo_cliente = (
        tipo_doc == DocumentoFiscalTerceiro.TipoDocumento.NFE_DEVOLUCAO
        and rep_emit is None
        and rep_dest is not None
    )

    if devolucao_emitida_pelo_cliente:
        representada_resolvida = rep_dest
        origem_match = f'DEVOLUCAO_DEST_{origem_dest}'
        cliente_resolvido = _buscar_cliente_por_cnpj(parsed.cnpj_emitente)
        cnpj_cliente_xml = parsed.cnpj_emitente
    else:
        representada_resolvida = rep_emit
        origem_match = origem_emit
        cliente_resolvido = _buscar_cliente_por_cnpj(parsed.cnpj_destinatario)
        cnpj_cliente_xml = parsed.cnpj_destinatario

    if representada_resolvida is None and doc_ref is not None and doc_ref.representada_id:
        representada_resolvida = doc_ref.representada
        origem_match = 'REFERENCIA_REFNFE'

    representada_final = representada_informada or representada_resolvida

    if representada_informada is not None:
        autorizados = _cnpjs_autorizados_representada(representada_informada)
        cnpj_papel_rep = (
            parsed.cnpj_destinatario if devolucao_emitida_pelo_cliente else parsed.cnpj_emitente
        )
        if cnpj_papel_rep not in autorizados:
            divergencias.append(
                {
                    'codigo': 'EMITENTE_DIVERGENTE_REPRESENTADA',
                    'severidade': 'EXCECAO',
                    'mensagem': (
                        f'CNPJ {cnpj_papel_rep} do XML não pertence à representada selecionada '
                        f'({representada_informada.razao_social}) nem às suas filiais autorizadas.'
                    ),
                }
            )
    elif representada_resolvida is None:
        divergencias.append(
            {
                'codigo': 'EMITENTE_NAO_RECONHECIDO',
                'severidade': 'EXCECAO',
                'mensagem': (
                    f'CNPJ emitente {parsed.cnpj_emitente} ({parsed.razao_emitente}) não corresponde '
                    f'a nenhuma empresa representada ativa ou filial autorizada cadastrada.'
                ),
            }
        )

    if cliente_resolvido is None:
        divergencias.append(
            {
                'codigo': 'DESTINATARIO_NAO_CADASTRADO',
                'severidade': 'EXCECAO',
                'mensagem': (
                    f'CNPJ/CPF {cnpj_cliente_xml} ({parsed.razao_destinatario}) não encontrado no '
                    f'cadastro de clientes compradores do ERP.'
                ),
            }
        )

    if pedido_informado is not None:
        if (
            representada_final is not None
            and pedido_informado.representada_id != representada_final.pk
        ):
            divergencias.append(
                {
                    'codigo': 'REPRESENTADA_DIVERGENTE_PEDIDO',
                    'severidade': 'EXCECAO',
                    'mensagem': (
                        f'O pedido {pedido_informado.numero} pertence a outra representada '
                        f'({pedido_informado.representada.razao_social}).'
                    ),
                }
            )
        cnpj_cli_pedido = _digits(pedido_informado.cliente.cnpj)
        if cnpj_cli_pedido and cnpj_cliente_xml and cnpj_cli_pedido != cnpj_cliente_xml:
            divergencias.append(
                {
                    'codigo': 'DESTINATARIO_DIVERGENTE_PEDIDO',
                    'severidade': 'EXCECAO',
                    'mensagem': (
                        f'Destinatário do XML ({cnpj_cliente_xml}) difere do cliente comprador do '
                        f'pedido {pedido_informado.numero} ({cnpj_cli_pedido}). '
                        f'Se for operação legítima (ex.: entrega em obra/filial/triangulação), '
                        f'autorize a exceção com justificativa auditada.'
                    ),
                }
            )
        if pedido_informado.valor_total_estimado > 0 and parsed.v_nf > pedido_informado.valor_total_estimado:
            alertas.append(
                {
                    'codigo': 'VALOR_XML_ACIMA_PEDIDO',
                    'mensagem': (
                        f'Valor total da NF-e ({parsed.v_nf:.2f}) superior ao valor estimado do '
                        f'pedido {pedido_informado.numero} ({pedido_informado.valor_total_estimado:.2f}).'
                    ),
                }
            )

    if tipo_doc in (
        DocumentoFiscalTerceiro.TipoDocumento.NFE_DEVOLUCAO,
        DocumentoFiscalTerceiro.TipoDocumento.NFE_COMPLEMENTAR,
    ) and doc_ref is None:
        alertas.append(
            {
                'codigo': 'NFE_REFERENCIADA_NAO_IMPORTADA',
                'mensagem': (
                    'NF-e de devolução/complementar sem NF-e original localizada na base pela tag refNFe.'
                ),
            }
        )

    status_validacao = (
        DocumentoFiscalTerceiro.StatusValidacaoOperacional.PENDENTE_AUTORIZACAO_EXCECAO
        if divergencias
        else DocumentoFiscalTerceiro.StatusValidacaoOperacional.VALIDO
    )

    return AvaliacaoContextoXml(
        representada=representada_final,
        cliente=cliente_resolvido,
        documento_referenciado=doc_ref,
        status_validacao_operacional=status_validacao,
        validacoes_json={
            'origem_match_representada': origem_match,
            'devolucao_emitida_pelo_cliente': devolucao_emitida_pelo_cliente,
            'pedido_contexto_id': pedido_informado.pk if pedido_informado else None,
            'chaves_referenciadas': parsed.chaves_referenciadas,
            'divergencias': divergencias,
            'alertas': alertas,
        },
    )


def importar_xmls_terceiros(
    *,
    empresa,
    arquivos: list[tuple[str, bytes]],
    usuario=None,
    representada: EmpresaRepresentada | None = None,
    pedido: PedidoRepresentacao | None = None,
    origem: str = LoteImportacaoXmlRepresentacao.Origem.UPLOAD_MANUAL,
    observacoes: str = '',
) -> dict[str, Any]:
    """
    Importa 1 ou N arquivos XML (NF-e de terceiros ou eventos SEFAZ `procEventoNFe`) em lote.

    Preserva bytes originais sem re-serialização, aplica deduplicação idempotente, executa
    validação contextual e registra logs append-only para cada arquivo do lote.
    """
    if not arquivos:
        raise ValidationError({'arquivos': 'Envie ao menos um arquivo XML para importação.'})

    lote = LoteImportacaoXmlRepresentacao.objects.create(
        empresa=empresa,
        representada=representada,
        origem=(
            LoteImportacaoXmlRepresentacao.Origem.UPLOAD_LOTE
            if len(arquivos) > 1 and origem == LoteImportacaoXmlRepresentacao.Origem.UPLOAD_MANUAL
            else origem
        ),
        total_arquivos=len(arquivos),
        observacoes=(observacoes or '').strip(),
        importado_por=usuario,
    )

    resultados: list[dict[str, Any]] = []

    for nome_arquivo, raw_bytes in arquivos:
        sha256 = calcular_sha256_bytes(raw_bytes) if raw_bytes else ''
        try:
            kind, root = detectar_tipo_xml_terceiro(raw_bytes)
        except XmlTerceiroParseError as exc:
            lote.erros += 1
            registrar_log_importacao_xml(
                lote=lote,
                nome_arquivo=nome_arquivo,
                sha256=sha256,
                resultado=LogImportacaoXmlRepresentacao.Resultado.ERRO_VALIDACAO,
                mensagem=str(exc),
                diagnostico_json={'erro': str(exc)},
                usuario=usuario,
            )
            resultados.append(
                {
                    'nome_arquivo': nome_arquivo,
                    'resultado': LogImportacaoXmlRepresentacao.Resultado.ERRO_VALIDACAO,
                    'mensagem': str(exc),
                }
            )
            continue

        if kind == 'EVENTO':
            try:
                parsed_ev = parse_evento_sefaz_element(root)
                evento, criado = importar_xml_evento_sefaz(
                    empresa=empresa,
                    nome_arquivo=nome_arquivo,
                    conteudo_bytes=raw_bytes,
                    usuario=usuario,
                    lote_importacao=lote,
                    parsed=parsed_ev,
                )
                if criado:
                    lote.importados += 1
                    res_tipo = LogImportacaoXmlRepresentacao.Resultado.EVENTO_PROCESSADO
                    msg = f'Evento fiscal {evento.get_tipo_evento_fiscal_display()} processado.'
                else:
                    lote.duplicados += 1
                    res_tipo = LogImportacaoXmlRepresentacao.Resultado.DUPLICADO_IGNORADO
                    msg = 'Evento SEFAZ já importado anteriormente (idempotente).'
                registrar_log_importacao_xml(
                    lote=lote,
                    arquivo_xml=evento.arquivo_xml,
                    nome_arquivo=nome_arquivo,
                    sha256=sha256,
                    chave_identificada=parsed_ev.chave_acesso,
                    resultado=res_tipo,
                    mensagem=msg,
                    diagnostico_json={
                        'evento_fiscal_id': evento.pk,
                        'documento_id': evento.documento_id,
                        'tp_evento': parsed_ev.tp_evento,
                    },
                    usuario=usuario,
                )
                resultados.append(
                    {
                        'nome_arquivo': nome_arquivo,
                        'resultado': res_tipo,
                        'mensagem': msg,
                        'chave_acesso': parsed_ev.chave_acesso,
                        'evento_fiscal_id': evento.pk,
                        'documento_id': evento.documento_id,
                    }
                )
            except (XmlTerceiroParseError, ValidationError) as exc:
                lote.erros += 1
                msg_err = (
                    '; '.join(exc.messages) if isinstance(exc, ValidationError) else str(exc)
                )
                registrar_log_importacao_xml(
                    lote=lote,
                    nome_arquivo=nome_arquivo,
                    sha256=sha256,
                    resultado=LogImportacaoXmlRepresentacao.Resultado.ERRO_VALIDACAO,
                    mensagem=msg_err,
                    diagnostico_json={'erro': msg_err},
                    usuario=usuario,
                )
                resultados.append(
                    {
                        'nome_arquivo': nome_arquivo,
                        'resultado': LogImportacaoXmlRepresentacao.Resultado.ERRO_VALIDACAO,
                        'mensagem': msg_err,
                    }
                )
            continue

        # Fluxo NF-e de terceiro
        try:
            parsed = parse_nfe_terceiro_element(root)
        except XmlTerceiroParseError as exc:
            lote.erros += 1
            registrar_log_importacao_xml(
                lote=lote,
                nome_arquivo=nome_arquivo,
                sha256=sha256,
                resultado=LogImportacaoXmlRepresentacao.Resultado.ERRO_VALIDACAO,
                mensagem=str(exc),
                diagnostico_json={'erro': str(exc)},
                usuario=usuario,
            )
            resultados.append(
                {
                    'nome_arquivo': nome_arquivo,
                    'resultado': LogImportacaoXmlRepresentacao.Resultado.ERRO_VALIDACAO,
                    'mensagem': str(exc),
                }
            )
            continue

        existente = DocumentoFiscalTerceiro.objects.filter(
            empresa=empresa, chave_acesso=parsed.chave_acesso
        ).select_related('arquivo_xml').first()
        if existente is not None:
            lote.duplicados += 1
            msg = (
                f'NF-e {existente.numero}/{existente.serie} (chave {parsed.chave_acesso}) '
                f'já importada anteriormente.'
            )
            registrar_log_importacao_xml(
                lote=lote,
                arquivo_xml=existente.arquivo_xml,
                nome_arquivo=nome_arquivo,
                sha256=sha256,
                chave_identificada=parsed.chave_acesso,
                resultado=LogImportacaoXmlRepresentacao.Resultado.DUPLICADO_IGNORADO,
                mensagem=msg,
                diagnostico_json={'documento_id': existente.pk, 'idempotente': True},
                usuario=usuario,
            )
            resultados.append(
                {
                    'nome_arquivo': nome_arquivo,
                    'resultado': LogImportacaoXmlRepresentacao.Resultado.DUPLICADO_IGNORADO,
                    'mensagem': msg,
                    'chave_acesso': parsed.chave_acesso,
                    'documento_id': existente.pk,
                }
            )
            continue

        with transaction.atomic():
            arquivo_xml, _ = armazenar_xml_imutavel(
                empresa=empresa,
                tipo_xml=ArquivoXmlRepresentacao.TipoXml.NFE_TERCEIRO,
                nome_arquivo_original=nome_arquivo,
                conteudo_bytes=raw_bytes,
                chave_documento=parsed.chave_acesso,
                lote_importacao=lote,
                usuario=usuario,
            )

            avaliacao = avaliar_contexto_nfe_terceiro(
                empresa=empresa,
                parsed=parsed,
                representada_informada=representada,
                pedido_informado=pedido,
            )

            tipo_doc = _classificar_tipo_documento(parsed.finalidade_nfe)
            status_fiscal = (
                DocumentoFiscalTerceiro.StatusFiscal.DENEGADA
                if parsed.cstat in CSTATS_DENEGADOS
                else DocumentoFiscalTerceiro.StatusFiscal.AUTORIZADA
            )

            documento = DocumentoFiscalTerceiro.objects.create(
                empresa=empresa,
                representada=avaliacao.representada,
                cliente=avaliacao.cliente,
                arquivo_xml=arquivo_xml,
                tipo_documento=tipo_doc,
                chave_acesso=parsed.chave_acesso,
                numero=parsed.numero,
                serie=parsed.serie,
                modelo=parsed.modelo,
                data_emissao=parsed.data_emissao,
                natureza_operacao=parsed.natureza_operacao,
                finalidade_nfe=parsed.finalidade_nfe,
                tipo_nf=parsed.tipo_nf,
                chave_referenciada=parsed.chaves_referenciadas[0]
                if parsed.chaves_referenciadas
                else '',
                documento_referenciado=avaliacao.documento_referenciado,
                cnpj_emitente=parsed.cnpj_emitente,
                razao_emitente=parsed.razao_emitente,
                cnpj_destinatario=parsed.cnpj_destinatario,
                razao_destinatario=parsed.razao_destinatario,
                numero_pedido_xml=parsed.numero_pedido_xml,
                v_prod=parsed.v_prod,
                v_nf=parsed.v_nf,
                v_ipi=parsed.v_ipi,
                v_icms=parsed.v_icms,
                v_icms_st=parsed.v_icms_st,
                v_frete=parsed.v_frete,
                v_seg=parsed.v_seg,
                v_desc=parsed.v_desc,
                v_outro=parsed.v_outro,
                v_pis=parsed.v_pis,
                v_cofins=parsed.v_cofins,
                v_ibs=parsed.v_ibs,
                v_cbs=parsed.v_cbs,
                totais_json=parsed.totais_json,
                duplicatas_json=parsed.duplicatas,
                prot_json=parsed.prot_json,
                status_fiscal=status_fiscal,
                status_validacao_operacional=avaliacao.status_validacao_operacional,
                validacoes_json=avaliacao.validacoes_json,
                importado_por=usuario,
            )

            ItemDocumentoFiscalTerceiro.objects.bulk_create(
                [
                    ItemDocumentoFiscalTerceiro(
                        documento=documento,
                        n_item=item.n_item,
                        c_prod=item.c_prod,
                        x_prod=item.x_prod,
                        ncm=item.ncm,
                        cfop=item.cfop,
                        u_com=item.u_com,
                        q_com=item.q_com,
                        v_un_com=item.v_un_com,
                        v_prod=item.v_prod,
                        v_desc=item.v_desc,
                        v_frete=item.v_frete,
                        v_seg=item.v_seg,
                        v_outro=item.v_outro,
                        v_ipi=item.v_ipi,
                        v_icms=item.v_icms,
                        v_icms_st=item.v_icms_st,
                        v_pis=item.v_pis,
                        v_cofins=item.v_cofins,
                        v_ibs=item.v_ibs,
                        v_cbs=item.v_cbs,
                        x_ped=item.x_ped,
                        n_item_ped=item.n_item_ped,
                        prod_json=item.prod_json,
                        imposto_json=item.imposto_json,
                    )
                    for item in parsed.itens
                ]
            )

            if (
                avaliacao.documento_referenciado is not None
                and tipo_doc
                in (
                    DocumentoFiscalTerceiro.TipoDocumento.NFE_DEVOLUCAO,
                    DocumentoFiscalTerceiro.TipoDocumento.NFE_COMPLEMENTAR,
                )
            ):
                registrar_correlacao_nfe_fiscal(
                    documento_original=avaliacao.documento_referenciado,
                    documento_correlato=documento,
                    usuario=usuario,
                )

            auditar_documento_terceiro(
                usuario=usuario,
                documento=documento,
                operacao='create',
                estado_anterior={},
                acao='importar_xml_terceiro',
                anexos={
                    'lote_id': lote.pk,
                    'sha256': arquivo_xml.sha256,
                    'status_validacao_operacional': documento.status_validacao_operacional,
                },
            )

            if (
                documento.status_validacao_operacional
                == DocumentoFiscalTerceiro.StatusValidacaoOperacional.PENDENTE_AUTORIZACAO_EXCECAO
            ):
                lote.pendentes_excecao += 1
                res_tipo = LogImportacaoXmlRepresentacao.Resultado.PENDENTE_EXCECAO
                msg = (
                    f'NF-e {documento.numero}/{documento.serie} custodiada, aguardando '
                    f'autorização de exceção operacional.'
                )
            else:
                lote.importados += 1
                res_tipo = LogImportacaoXmlRepresentacao.Resultado.IMPORTADO
                msg = f'NF-e {documento.numero}/{documento.serie} importada e validada.'

            registrar_log_importacao_xml(
                lote=lote,
                arquivo_xml=arquivo_xml,
                nome_arquivo=nome_arquivo,
                sha256=arquivo_xml.sha256,
                chave_identificada=documento.chave_acesso,
                resultado=res_tipo,
                mensagem=msg,
                diagnostico_json={
                    'documento_id': documento.pk,
                    'status_validacao_operacional': documento.status_validacao_operacional,
                    'validacoes': avaliacao.validacoes_json,
                },
                usuario=usuario,
            )
            resultados.append(
                {
                    'nome_arquivo': nome_arquivo,
                    'resultado': res_tipo,
                    'mensagem': msg,
                    'chave_acesso': documento.chave_acesso,
                    'documento_id': documento.pk,
                    'status_validacao_operacional': documento.status_validacao_operacional,
                    'divergencias': avaliacao.validacoes_json.get('divergencias', []),
                }
            )

    lote.finalizado_em = timezone.now()
    lote.save(
        update_fields=[
            'importados',
            'duplicados',
            'pendentes_excecao',
            'erros',
            'finalizado_em',
        ]
    )

    return {
        'lote': lote,
        'resultados': resultados,
    }


@transaction.atomic
def autorizar_excecao_xml(
    *,
    documento: DocumentoFiscalTerceiro,
    categoria_excecao: str,
    justificativa: str,
    usuario,
    representada: EmpresaRepresentada | None = None,
    cliente: Cliente | None = None,
) -> DocumentoFiscalTerceiro:
    """
    Aprova de forma auditada uma divergência contextual em XML de terceiro
    (ex.: filial ainda não cadastrada, triangulação/entrega a terceiro, remessa autorizada),
    liberando o documento para vinculação e registrando EventoComercialRepresentacao.
    """
    just_limpa = (justificativa or '').strip()
    if not just_limpa:
        raise ValidationError(
            {'justificativa': 'A justificativa é obrigatória para autorizar exceção de XML.'}
        )
    cat_limpa = (categoria_excecao or 'EXCECAO_OPERACIONAL_AUTORIZADA').strip()[:64]

    documento = DocumentoFiscalTerceiro.objects.select_for_update().get(pk=documento.pk)
    if (
        documento.status_validacao_operacional
        != DocumentoFiscalTerceiro.StatusValidacaoOperacional.PENDENTE_AUTORIZACAO_EXCECAO
    ):
        raise ValidationError(
            {
                'status_validacao_operacional': (
                    'Somente documentos pendentes de autorização de exceção podem ser liberados.'
                )
            }
        )

    snap_antes = snapshot_documento_terceiro(documento)
    if representada is not None:
        documento.representada = representada
    if cliente is not None:
        documento.cliente = cliente

    documento.status_validacao_operacional = (
        DocumentoFiscalTerceiro.StatusValidacaoOperacional.EXCECAO_AUTORIZADA
    )
    documento.excecao_categoria = cat_limpa
    documento.excecao_justificativa = just_limpa
    documento.excecao_autorizada_por = usuario
    documento.excecao_autorizada_em = timezone.now()
    documento.save(
        update_fields=[
            'representada',
            'cliente',
            'status_validacao_operacional',
            'excecao_categoria',
            'excecao_justificativa',
            'excecao_autorizada_por',
            'excecao_autorizada_em',
            'atualizado_em',
        ]
    )

    EventoComercialRepresentacao.objects.create(
        empresa=documento.empresa,
        representada=documento.representada,
        documento=documento,
        tipo_evento_comercial=(
            EventoComercialRepresentacao.TipoEventoComercial.AUTORIZACAO_EXCECAO_XML
        ),
        categoria_motivo=cat_limpa,
        justificativa=just_limpa,
        dados_antes_json={
            'status_validacao_operacional': snap_antes.get('status_validacao_operacional'),
            'divergencias': (documento.validacoes_json or {}).get('divergencias', []),
        },
        dados_depois_json={
            'status_validacao_operacional': documento.status_validacao_operacional,
            'representada_id': documento.representada_id,
            'cliente_id': documento.cliente_id,
        },
        status=EventoComercialRepresentacao.Status.APROVADO,
        registrado_por=usuario,
        aprovado_por=usuario,
        aprovado_em=documento.excecao_autorizada_em,
    )

    auditar_documento_terceiro(
        usuario=usuario,
        documento=documento,
        operacao='update',
        estado_anterior=snap_antes,
        acao='autorizar_excecao_xml',
        anexos={'categoria_excecao': cat_limpa},
    )
    return documento
