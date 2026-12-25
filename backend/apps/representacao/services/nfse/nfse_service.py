"""Serviço de domínio para preparação, RPS/DPS, registro externo, custódia e cancelamento de NFS-e."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from apps.representacao.models import (
    ArquivoXmlRepresentacao,
    ConfiguracaoNfseEmpresa,
    FechamentoComissao,
    NfseComissao,
    NfseComissaoEvento,
    ParametroTributarioRepresentacao,
    SequenciaRepresentacao,
)
from apps.representacao.models.nfse import STATUS_NFSE_ATIVOS
from apps.representacao.permissions import usuario_tem_alguma_permissao
from apps.representacao.services.auditoria_rep import (
    auditar_nfse_comissao,
    snapshot_nfse_comissao,
)
from apps.representacao.services.contrato_service import resolver_tomador_nfse_versao
from apps.representacao.services.custodia_xml_service import (
    armazenar_xml_imutavel,
    verificar_integridade_arquivo_xml,
)
from apps.representacao.services.nfse.base import (
    NfseProviderNotImplementedError,
    obter_adapter_nfse,
)
from apps.representacao.services.numeracao import alocar_numero_representacao
from apps.representacao.services.tributacao_service import (
    ZERO,
    calcular_tributos_servico_representacao,
    resolver_parametro_tributario,
)


# Sentinela: distingue "vendedor não informado" de "limpar vínculo" (None).
VENDEDOR_NAO_INFORMADO = object()


class NfseComissaoError(ValueError):
    """Erro de regra de domínio no ciclo de vida da NFS-e de comissões."""


def _ator(usuario):
    return usuario if getattr(usuario, 'is_authenticated', False) else None


def _resolver_tomador_contratual_fechamento(fechamento: FechamentoComissao) -> dict[str, Any]:
    """
    Garante que o tomador da NFS-e venha EXCLUSIVAMENTE do contrato/fechamento
    (Empresa Representada ou tomador contratual customizado) — jamais do cliente comprador.
    """
    snap = fechamento.tomador_nfse_snapshot_json or {}
    if snap.get('razao_social') and snap.get('cnpj'):
        return snap
    if fechamento.contrato_versao_id:
        return resolver_tomador_nfse_versao(fechamento.contrato_versao)
    rep = fechamento.representada
    return {
        'modo': 'REPRESENTADA',
        'origem': 'EMPRESA_REPRESENTADA',
        'razao_social': rep.razao_social,
        'cnpj': rep.cnpj,
        'inscricao_municipal': rep.inscricao_municipal,
        'email_fiscal': rep.email_fiscal or rep.email_financeiro,
        'endereco': {
            'logradouro': rep.logradouro,
            'numero': rep.numero,
            'complemento': rep.complemento,
            'bairro': rep.bairro,
            'cidade': rep.cidade,
            'codigo_municipio_ibge': rep.codigo_municipio_ibge,
            'uf': rep.uf,
            'cep': rep.cep,
        },
    }


def _montar_discriminacao_padrao(
    fechamento: FechamentoComissao,
    config: ConfiguracaoNfseEmpresa | None,
) -> str:
    comp_txt = f'{fechamento.competencia_inicio.isoformat()} a {fechamento.competencia_fim.isoformat()}'
    template = (config.template_discriminacao_padrao if config else '').strip()
    if template:
        try:
            return template.format(
                numero_fechamento=fechamento.numero,
                competencia=comp_txt,
                representada=fechamento.representada.razao_social,
                valor_bruto=f'{fechamento.valor_liquido_comissao:.2f}',
            )
        except Exception:
            pass
    return (
        f'Prestação de serviços de representação comercial conforme fechamento '
        f'{fechamento.numero} (v{fechamento.versao_fechamento}), competência {comp_txt}, '
        f'referente à representada {fechamento.representada.razao_social}.'
    )


def _aplicar_calculo_na_nfse(
    nfse: NfseComissao,
    *,
    parametro: ParametroTributarioRepresentacao | None,
    valor_servicos: Decimal,
    valor_deducoes: Decimal,
    iss_retido_override: bool | None = None,
) -> None:
    if parametro is not None:
        calc = calcular_tributos_servico_representacao(
            parametro=parametro,
            valor_servicos=valor_servicos,
            valor_deducoes=valor_deducoes,
            iss_retido_override=iss_retido_override,
        )
        nfse.codigo_servico_lc116 = parametro.codigo_servico_lc116
        nfse.codigo_tributacao_municipio = parametro.codigo_tributacao_municipio
        nfse.codigo_cnae = parametro.codigo_cnae
        nfse.codigo_nbs = parametro.codigo_nbs
        nfse.municipio_incidencia_ibge = parametro.municipio_incidencia_ibge
        nfse.valor_servicos = calc['valor_servicos']
        nfse.valor_deducoes = calc['valor_deducoes']
        nfse.base_calculo_iss = calc['base_calculo_iss']
        nfse.aliquota_iss = calc['aliquota_iss']
        nfse.valor_iss = calc['valor_iss']
        nfse.iss_retido = calc['iss_retido']
        nfse.valor_irrf_retido = calc['valor_irrf_retido']
        nfse.valor_pis_retido = calc['valor_pis_retido']
        nfse.valor_cofins_retido = calc['valor_cofins_retido']
        nfse.valor_csll_retido = calc['valor_csll_retido']
        nfse.valor_inss_retido = calc['valor_inss_retido']
        nfse.total_retencoes = calc['total_retencoes']
        nfse.valor_ibs_estimado = calc['valor_ibs_estimado']
        nfse.valor_cbs_estimado = calc['valor_cbs_estimado']
        nfse.valor_liquido_nfse = calc['valor_liquido_nfse']
        nfse.calculo_tributario_json = calc['memoria_tributaria']
    else:
        nfse.valor_servicos = valor_servicos
        nfse.valor_deducoes = valor_deducoes
        nfse.base_calculo_iss = max(ZERO, valor_servicos - valor_deducoes)
        nfse.aliquota_iss = ZERO
        nfse.valor_iss = ZERO
        nfse.iss_retido = bool(iss_retido_override) if iss_retido_override is not None else False
        nfse.valor_irrf_retido = ZERO
        nfse.valor_pis_retido = ZERO
        nfse.valor_cofins_retido = ZERO
        nfse.valor_csll_retido = ZERO
        nfse.valor_inss_retido = ZERO
        nfse.total_retencoes = ZERO
        nfse.valor_ibs_estimado = ZERO
        nfse.valor_cbs_estimado = ZERO
        nfse.valor_liquido_nfse = valor_servicos
        nfse.calculo_tributario_json = {
            'aviso': 'Nenhum parâmetro tributário vigente localizado; alíquotas zeradas até parametrização.'
        }


@transaction.atomic
def preparar_nfse_para_fechamento(
    *,
    fechamento: FechamentoComissao,
    usuario=None,
    parametro_tributario: ParametroTributarioRepresentacao | None = None,
    discriminacao_servicos: str = '',
    valor_deducoes: Decimal = ZERO,
    iss_retido_override: bool | None = None,
    observacoes: str = '',
    nfse_substituida: NfseComissao | None = None,
    vendedor=None,
) -> NfseComissao:
    """Cria o rascunho estruturado de NFS-e a partir de um FechamentoComissao encerrado."""
    fech = (
        FechamentoComissao.objects.select_for_update(of=('self',))
        .select_related('empresa', 'representada', 'contrato_versao', 'contrato_versao__contrato')
        .get(pk=fechamento.pk)
    )
    if fech.status != FechamentoComissao.Status.FECHADO:
        raise NfseComissaoError(
            'A NFS-e de comissão só pode ser preparada a partir de um fechamento encerrado (FECHADO).'
        )
    if fech.valor_liquido_comissao <= ZERO:
        raise NfseComissaoError(
            'Não é permitido preparar NFS-e para fechamento com valor líquido menor ou igual a zero.'
        )
    if NfseComissao.objects.filter(fechamento=fech, status__in=STATUS_NFSE_ATIVOS).exists():
        raise NfseComissaoError(
            f'O fechamento {fech.numero} já possui uma NFS-e ativa. '
            f'Cancele ou substitua a NFS-e vigente antes de criar outra.'
        )

    config = ConfiguracaoNfseEmpresa.objects.filter(empresa=fech.empresa, ativo=True).first()
    param = parametro_tributario or resolver_parametro_tributario(
        empresa_id=fech.empresa_id,
        data_referencia=fech.competencia_fim,
        representada_id=fech.representada_id,
    )
    tomador = _resolver_tomador_contratual_fechamento(fech)
    discriminacao = (discriminacao_servicos or '').strip() or _montar_discriminacao_padrao(
        fech, config
    )
    ator = _ator(usuario)

    nfse = NfseComissao(
        empresa=fech.empresa,
        contrato=(
            fech.contrato_versao.contrato
            if fech.contrato_versao_id and fech.contrato_versao
            else None
        ),
        representada=fech.representada,
        fechamento=fech,
        parametro_tributario=param,
        vendedor=vendedor,
        configuracao_nfse=config,
        nfse_substituida=nfse_substituida,
        provedor_utilizado=(
            config.provedor_nfse
            if config is not None
            else ConfiguracaoNfseEmpresa.ProvedorNfse.MANUAL_EXTERNO
        ),
        ambiente=(
            config.ambiente if config is not None else ConfiguracaoNfseEmpresa.Ambiente.HOMOLOGACAO
        ),
        competencia=fech.competencia_fim,
        tomador_modo=tomador.get('modo') or 'REPRESENTADA',
        tomador_razao_social=tomador['razao_social'],
        tomador_cnpj=tomador['cnpj'],
        tomador_im=tomador.get('inscricao_municipal') or '',
        tomador_email=tomador.get('email_fiscal') or '',
        tomador_endereco_json=tomador.get('endereco') or {},
        discriminacao_servicos=discriminacao,
        observacoes=(observacoes or '').strip(),
        status=NfseComissao.Status.RASCUNHO,
        criado_por=ator,
        atualizado_por=ator,
    )
    _aplicar_calculo_na_nfse(
        nfse,
        parametro=param,
        valor_servicos=fech.valor_liquido_comissao,
        valor_deducoes=Decimal(str(valor_deducoes or ZERO)),
        iss_retido_override=iss_retido_override,
    )
    nfse.save()

    NfseComissaoEvento.objects.create(
        nfse=nfse,
        tipo_evento=NfseComissaoEvento.TipoEvento.PREPARACAO,
        status_anterior='',
        status_novo=nfse.status,
        descricao=f'Rascunho de NFS-e preparado para o fechamento {fech.numero}.',
        dados_json={
            'tomador_cnpj': nfse.tomador_cnpj,
            'tomador_modo': nfse.tomador_modo,
            'parametro_tributario_id': param.pk if param else None,
            'valor_servicos': str(nfse.valor_servicos),
            'valor_liquido_nfse': str(nfse.valor_liquido_nfse),
        },
        ator=ator,
    )
    auditar_nfse_comissao(
        usuario=usuario,
        nfse=nfse,
        operacao='create',
        estado_anterior={},
        acao='preparar_nfse',
    )
    return nfse


@transaction.atomic
def atualizar_rascunho_nfse(
    *,
    nfse: NfseComissao,
    usuario=None,
    discriminacao_servicos: str | None = None,
    valor_deducoes: Decimal | None = None,
    iss_retido_override: bool | None = None,
    parametro_tributario: ParametroTributarioRepresentacao | None = None,
    observacoes: str | None = None,
    vendedor=VENDEDOR_NAO_INFORMADO,
) -> NfseComissao:
    nf = NfseComissao.objects.select_for_update().get(pk=nfse.pk)
    if not nf.eh_editavel:
        raise NfseComissaoError(
            f'NFS-e no status {nf.status} não pode mais ser editada. Utilize substituição se necessário.'
        )

    antes = snapshot_nfse_comissao(nf)
    if discriminacao_servicos is not None:
        disc = discriminacao_servicos.strip()
        if not disc:
            raise NfseComissaoError('A discriminação dos serviços não pode ficar vazia.')
        nf.discriminacao_servicos = disc
    if observacoes is not None:
        nf.observacoes = observacoes.strip()
    if vendedor is not VENDEDOR_NAO_INFORMADO:
        nf.vendedor = vendedor

    param = parametro_tributario or nf.parametro_tributario
    if parametro_tributario is not None:
        nf.parametro_tributario = parametro_tributario

    recalc = (
        valor_deducoes is not None
        or iss_retido_override is not None
        or parametro_tributario is not None
    )
    if recalc:
        _aplicar_calculo_na_nfse(
            nf,
            parametro=param,
            valor_servicos=nf.valor_servicos,
            valor_deducoes=(
                Decimal(str(valor_deducoes)) if valor_deducoes is not None else nf.valor_deducoes
            ),
            iss_retido_override=(
                iss_retido_override if iss_retido_override is not None else nf.iss_retido
            ),
        )

    nf.atualizado_por = _ator(usuario)
    nf.save()

    NfseComissaoEvento.objects.create(
        nfse=nf,
        tipo_evento=NfseComissaoEvento.TipoEvento.EDICAO,
        status_anterior=nf.status,
        status_novo=nf.status,
        descricao='Dados/discriminação do rascunho de NFS-e atualizados.',
        ator=_ator(usuario),
    )
    auditar_nfse_comissao(
        usuario=usuario,
        nfse=nf,
        operacao='update',
        estado_anterior=antes,
        acao='editar_nfse',
    )
    return nf


@transaction.atomic
def gerar_rps_dps_nfse(*, nfse: NfseComissao, usuario=None) -> NfseComissao:
    """
    Gera a numeração e o XML estruturado de RPS/DPS via adapter configurado (`MANUAL_EXTERNO`),
    custodiando o XML de forma imutável em `ArquivoXmlRepresentacao`.
    """
    nf = (
        NfseComissao.objects.select_for_update(of=('self',))
        .select_related('empresa', 'representada', 'fechamento', 'configuracao_nfse')
        .get(pk=nfse.pk)
    )
    if nf.status not in (
        NfseComissao.Status.RASCUNHO,
        NfseComissao.Status.RPS_GERADO,
        NfseComissao.Status.AGUARDANDO_EMISSAO_EXTERNA,
    ):
        raise NfseComissaoError(f'Não é possível gerar RPS/DPS no status {nf.status}.')

    config = nf.configuracao_nfse
    if config is None:
        config = ConfiguracaoNfseEmpresa.objects.filter(empresa=nf.empresa, ativo=True).first()
        if config is not None:
            nf.configuracao_nfse = config

    try:
        adapter = obter_adapter_nfse(nf.provedor_utilizado)
    except NfseProviderNotImplementedError as exc:
        raise NfseComissaoError(str(exc)) from exc

    antes = snapshot_nfse_comissao(nf)
    st_ant = nf.status
    ator = _ator(usuario)

    if not nf.numero_rps:
        if config is not None and config.usa_controle_rps_dps:
            cfg_locked = ConfiguracaoNfseEmpresa.objects.select_for_update().get(pk=config.pk)
            nf.numero_rps = str(cfg_locked.proximo_numero_rps)
            nf.serie_rps = cfg_locked.serie_rps or 'RPS'
            cfg_locked.proximo_numero_rps += 1
            cfg_locked.save(update_fields=['proximo_numero_rps', 'atualizado_em'])
        else:
            nf.numero_rps = alocar_numero_representacao(
                SequenciaRepresentacao.Tipo.RPS, empresa=nf.empresa_id
            )
            nf.serie_rps = nf.serie_rps or 'RPS'

    nf.data_emissao_rps = timezone.now()
    res_rps = adapter.gerar_rps_dps(nf, config=config)

    arq_rps, _ = armazenar_xml_imutavel(
        empresa=nf.empresa,
        tipo_xml=ArquivoXmlRepresentacao.TipoXml.NFSE_COMISSAO_RPS,
        nome_arquivo_original=res_rps.nome_arquivo_xml,
        conteudo_bytes=res_rps.xml_bytes,
        chave_documento=nf.numero_rps,
        usuario=ator,
    )

    nf.payload_rps_json = res_rps.payload_rps
    nf.arquivo_xml_rps = arq_rps
    nf.status = res_rps.status_sugerido
    nf.atualizado_por = ator
    nf.save()

    NfseComissaoEvento.objects.create(
        nfse=nf,
        tipo_evento=NfseComissaoEvento.TipoEvento.GERACAO_RPS,
        status_anterior=st_ant,
        status_novo=nf.status,
        descricao=res_rps.mensagem,
        dados_json={
            'numero_rps': nf.numero_rps,
            'serie_rps': nf.serie_rps,
            'arquivo_xml_rps_id': arq_rps.pk,
            'sha256': arq_rps.sha256,
        },
        ator=ator,
    )
    auditar_nfse_comissao(
        usuario=usuario,
        nfse=nf,
        operacao='update',
        estado_anterior=antes,
        acao='gerar_rps_nfse',
        anexos={'numero_rps': nf.numero_rps, 'sha256': arq_rps.sha256},
    )
    return nf


@transaction.atomic
def registrar_emissao_externa_nfse(
    *,
    nfse: NfseComissao,
    numero_nfse: str,
    usuario=None,
    codigo_verificacao: str = '',
    chave_nfse_nacional: str = '',
    data_emissao_nfse: datetime | None = None,
    link_consulta_externa: str = '',
    xml_autorizado_bytes: bytes | None = None,
    xml_nome_arquivo: str = '',
    observacoes: str = '',
) -> NfseComissao:
    """Registra a NFS-e emitida externamente (`MANUAL_EXTERNO`) e custodia o XML autorizado se enviado."""
    nf = NfseComissao.objects.select_for_update().get(pk=nfse.pk)
    if nf.status not in (
        NfseComissao.Status.RASCUNHO,
        NfseComissao.Status.RPS_GERADO,
        NfseComissao.Status.AGUARDANDO_EMISSAO_EXTERNA,
    ):
        raise NfseComissaoError(
            f'NFS-e no status {nf.status} não permite registro de emissão externa.'
        )

    try:
        adapter = obter_adapter_nfse(nf.provedor_utilizado)
        validado = adapter.validar_registro_externo(
            nf,
            {
                'numero_nfse': numero_nfse,
                'codigo_verificacao': codigo_verificacao,
                'chave_nfse_nacional': chave_nfse_nacional,
                'link_consulta_externa': link_consulta_externa,
            },
        )
    except (NfseProviderNotImplementedError, ValueError) as exc:
        raise NfseComissaoError(str(exc)) from exc

    antes = snapshot_nfse_comissao(nf)
    st_ant = nf.status
    ator = _ator(usuario)

    arq_aut = None
    if xml_autorizado_bytes:
        arq_aut, _ = armazenar_xml_imutavel(
            empresa=nf.empresa,
            tipo_xml=ArquivoXmlRepresentacao.TipoXml.NFSE_COMISSAO_AUTORIZADA,
            nome_arquivo_original=xml_nome_arquivo or f'nfse_{validado.numero_nfse}.xml',
            conteudo_bytes=xml_autorizado_bytes,
            chave_documento=validado.chave_nfse_nacional or validado.numero_nfse,
            usuario=ator,
        )
        nf.arquivo_xml_autorizado = arq_aut

    nf.numero_nfse = validado.numero_nfse
    nf.codigo_verificacao = validado.codigo_verificacao
    nf.chave_nfse_nacional = validado.chave_nfse_nacional
    nf.link_consulta_externa = validado.link_consulta_externa
    nf.data_emissao_nfse = data_emissao_nfse or timezone.now()
    nf.status = NfseComissao.Status.AUTORIZADA
    if observacoes:
        nf.observacoes = f'{nf.observacoes}\n{observacoes.strip()}'.strip()
    nf.atualizado_por = ator
    nf.save()

    NfseComissaoEvento.objects.create(
        nfse=nf,
        tipo_evento=NfseComissaoEvento.TipoEvento.REGISTRO_EXTERNO,
        status_anterior=st_ant,
        status_novo=nf.status,
        descricao=validado.mensagem,
        dados_json={
            'numero_nfse': nf.numero_nfse,
            'codigo_verificacao': nf.codigo_verificacao,
            'chave_nfse_nacional': nf.chave_nfse_nacional,
            'arquivo_xml_autorizado_id': arq_aut.pk if arq_aut else None,
        },
        ator=ator,
    )
    auditar_nfse_comissao(
        usuario=usuario,
        nfse=nf,
        operacao='update',
        estado_anterior=antes,
        acao='registrar_nfse_externa',
        anexos={'numero_nfse': nf.numero_nfse},
    )
    return nf


@transaction.atomic
def cancelar_nfse_comissao(
    *,
    nfse: NfseComissao,
    motivo: str,
    usuario=None,
    xml_cancelamento_bytes: bytes | None = None,
    xml_nome_arquivo: str = '',
) -> NfseComissao:
    motivo_limpo = (motivo or '').strip()
    if not motivo_limpo:
        raise NfseComissaoError('Informe o motivo obrigatório para cancelar a NFS-e.')

    nf = NfseComissao.objects.select_for_update().get(pk=nfse.pk)
    if nf.status in (NfseComissao.Status.CANCELADA, NfseComissao.Status.SUBSTITUIDA):
        raise NfseComissaoError(f'NFS-e no status {nf.status} já se encontra encerrada.')

    antes = snapshot_nfse_comissao(nf)
    st_ant = nf.status
    ator = _ator(usuario)

    arq_canc = None
    if xml_cancelamento_bytes:
        arq_canc, _ = armazenar_xml_imutavel(
            empresa=nf.empresa,
            tipo_xml=ArquivoXmlRepresentacao.TipoXml.NFSE_COMISSAO_CANCELAMENTO,
            nome_arquivo_original=xml_nome_arquivo or f'canc_nfse_{nf.numero_nfse or nf.pk}.xml',
            conteudo_bytes=xml_cancelamento_bytes,
            chave_documento=nf.chave_nfse_nacional or nf.numero_nfse or nf.numero_rps,
            usuario=ator,
        )
        nf.arquivo_xml_cancelamento = arq_canc

    nf.status = NfseComissao.Status.CANCELADA
    nf.motivo_cancelamento = motivo_limpo
    nf.cancelada_em = timezone.now()
    nf.cancelada_por = ator
    nf.atualizado_por = ator
    nf.save()

    NfseComissaoEvento.objects.create(
        nfse=nf,
        tipo_evento=NfseComissaoEvento.TipoEvento.CANCELAMENTO,
        status_anterior=st_ant,
        status_novo=nf.status,
        descricao='NFS-e de comissão cancelada.',
        motivo=motivo_limpo,
        dados_json={'arquivo_xml_cancelamento_id': arq_canc.pk if arq_canc else None},
        ator=ator,
    )
    auditar_nfse_comissao(
        usuario=usuario,
        nfse=nf,
        operacao='update',
        estado_anterior=antes,
        acao='cancelar_nfse',
    )
    return nf


@transaction.atomic
def substituir_nfse_comissao(
    *,
    nfse: NfseComissao,
    motivo: str,
    usuario=None,
    discriminacao_servicos: str = '',
    parametro_tributario: ParametroTributarioRepresentacao | None = None,
) -> tuple[NfseComissao, NfseComissao]:
    """Substitui uma NFS-e ativa marcando-a como SUBSTITUIDA e preparando a nova substituta."""
    motivo_limpo = (motivo or '').strip()
    if not motivo_limpo:
        raise NfseComissaoError('Informe o motivo obrigatório para substituir a NFS-e.')

    nf_antiga = (
        NfseComissao.objects.select_for_update(of=('self',))
        .select_related('fechamento')
        .get(pk=nfse.pk)
    )
    if nf_antiga.status != NfseComissao.Status.AUTORIZADA:
        raise NfseComissaoError('Somente NFS-e AUTORIZADA pode ser substituída (para rascunhos, edite ou cancele).')

    antes = snapshot_nfse_comissao(nf_antiga)
    ator = _ator(usuario)
    nf_antiga.status = NfseComissao.Status.SUBSTITUIDA
    nf_antiga.motivo_cancelamento = motivo_limpo
    nf_antiga.atualizado_por = ator
    nf_antiga.save()

    NfseComissaoEvento.objects.create(
        nfse=nf_antiga,
        tipo_evento=NfseComissaoEvento.TipoEvento.SUBSTITUICAO,
        status_anterior=NfseComissao.Status.AUTORIZADA,
        status_novo=NfseComissao.Status.SUBSTITUIDA,
        descricao='NFS-e marcada como substituída para emissão de substituta.',
        motivo=motivo_limpo,
        ator=ator,
    )
    auditar_nfse_comissao(
        usuario=usuario,
        nfse=nf_antiga,
        operacao='update',
        estado_anterior=antes,
        acao='substituir_nfse',
    )

    nova = preparar_nfse_para_fechamento(
        fechamento=nf_antiga.fechamento,
        usuario=usuario,
        parametro_tributario=parametro_tributario or nf_antiga.parametro_tributario,
        discriminacao_servicos=discriminacao_servicos or nf_antiga.discriminacao_servicos,
        valor_deducoes=nf_antiga.valor_deducoes,
        iss_retido_override=nf_antiga.iss_retido,
        observacoes=f'Substituta da NFS-e {nf_antiga.numero_nfse or nf_antiga.pk}. Motivo: {motivo_limpo}',
        nfse_substituida=nf_antiga,
    )
    return nf_antiga, nova


def baixar_xml_nfse_auditado(
    *,
    nfse: NfseComissao,
    tipo: str,
    usuario,
) -> tuple[bytes, str, str, str]:
    """Download autenticado e auditado de XML (rps | autorizado | cancelamento) da NFS-e."""
    if not usuario_tem_alguma_permissao(usuario, ('representacao.acessar_xml_original',)):
        raise PermissionDenied(
            'Você não tem permissão para baixar arquivos XML custodiados da representação.'
        )

    mapa = {
        'rps': nfse.arquivo_xml_rps,
        'autorizado': nfse.arquivo_xml_autorizado,
        'cancelamento': nfse.arquivo_xml_cancelamento,
    }
    arq = mapa.get((tipo or '').lower())
    if arq is None:
        raise NfseComissaoError(f'XML do tipo "{tipo}" não encontrado para esta NFS-e.')

    verif = verificar_integridade_arquivo_xml(arq)
    if not verif['integro']:
        raise NfseComissaoError('Falha de integridade SHA-256 no XML custodiado.')

    snap = snapshot_nfse_comissao(nfse)
    auditar_nfse_comissao(
        usuario=usuario,
        nfse=nfse,
        operacao='update',
        estado_anterior=snap,
        estado_posterior=snap,
        acao='download_xml_nfse',
        anexos={
            'tipo_xml_nfse': tipo,
            'arquivo_xml_id': arq.pk,
            'sha256': arq.sha256,
        },
        permitir_evento_sem_diff=True,
    )
    return arq.raw_bytes(), arq.nome_arquivo_original, arq.mime_type, arq.sha256
