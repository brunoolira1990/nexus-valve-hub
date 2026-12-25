"""Serviços de domínio para Contratos de Representação, Versões com Vigência e Tomador de NFS-e."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Max, Q
from django.utils import timezone

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.utils import normalizar_cnpj, validar_cnpj
from apps.representacao.models import (
    ContratoRepresentacao,
    ContratoRepresentacaoVersao,
    RegraComissaoFaixa,
    SequenciaRepresentacao,
)
from apps.representacao.services.auditoria_rep import (
    auditar_contrato,
    auditar_versao_contrato,
    snapshot_contrato,
    snapshot_versao_contrato,
)
from apps.representacao.services.numeracao import alocar_numero_representacao

STATUS_VERSAO_COM_VIGENCIA = (
    ContratoRepresentacaoVersao.Status.VIGENTE,
    ContratoRepresentacaoVersao.Status.SUBSTITUIDA,
    ContratoRepresentacaoVersao.Status.ENCERRADA,
)

CAMPOS_CLONAVEIS_VERSAO = (
    'tomador_nfse_modo',
    'tomador_custom_razao_social',
    'tomador_custom_cnpj',
    'tomador_custom_im',
    'tomador_custom_email_fiscal',
    'tomador_custom_endereco_json',
    'tomador_custom_cliente_erp_id',
    'tipo_fato_gerador',
    'referencia_vigencia_regra',
    'base_calculo_comissao',
    'incluir_ipi',
    'incluir_icms_st',
    'incluir_frete',
    'incluir_seguro',
    'incluir_outras_despesas',
    'abater_desconto',
    'abater_icms',
    'abater_pis_cofins',
    'abater_ibs_cbs',
    'aliquota_comissao_padrao',
    'periodicidade_fechamento',
    'dia_corte_fechamento',
    'dia_fechamento',
    'tipo_regra_vencimento',
    'prazo_vencimento_dias',
    'dia_fixo_pagamento',
    'ajustar_dia_util',
    'regra_calendario_json',
    'regra_estorno_devolucao',
    'regra_cancelamento_pos_fechamento',
    'exige_nfse_para_pagamento',
    'regras_extras_json',
    'observacoes',
)


class ContratoRepresentacaoError(ValueError):
    """Erro de regra de domínio em contratos/versões de representação."""


def _intervalos_sobrepoem(
    inicio_a: date,
    fim_a: date | None,
    inicio_b: date,
    fim_b: date | None,
) -> bool:
    cond_a = fim_a is None or fim_a >= inicio_b
    cond_b = fim_b is None or fim_b >= inicio_a
    return cond_a and cond_b


def sincronizar_territorio_contrato(contrato) -> None:
    """Território automático a partir de país/estados cadastrados.

    Mantém os campos legados (`territorio`, `ufs_atendidas`) em
    sincronia com o vínculo M2M para relatórios/filtros existentes.
    """
    siglas = sorted(contrato.estados.values_list('sigla', flat=True))
    if siglas:
        contrato.ufs_atendidas = siglas
        contrato.territorio = contrato.territorio_automatico
        contrato.save(update_fields=['territorio', 'ufs_atendidas', 'atualizado_em'])


CAMPOS_CADASTRO_CONTRATO = (
    'objeto',
    'territorio',
    'ufs_atendidas',
    'exclusividade',
    'data_assinatura',
    'renovacao_automatica',
    'renovacao_prazo_meses',
    'aviso_previo_rescisao_dias',
    'condicoes_rescisao',
    'foro',
)


@transaction.atomic
def criar_contrato_representacao(
    *,
    empresa_id: int,
    representada_id: int,
    titulo: str,
    numero: str = '',
    observacoes: str = '',
    usuario=None,
    **cadastro,
) -> ContratoRepresentacao:
    num = (numero or '').strip()
    if not num:
        num = alocar_numero_representacao(
            SequenciaRepresentacao.Tipo.CONTRATO, empresa=empresa_id
        )
    pais = cadastro.pop('pais', None)
    estados = cadastro.pop('estados', None)
    extras = {k: v for k, v in cadastro.items() if k in CAMPOS_CADASTRO_CONTRATO}
    if pais is not None:
        extras['pais'] = pais
    contrato = ContratoRepresentacao(
        numero=num,
        empresa_id=empresa_id,
        representada_id=representada_id,
        titulo=(titulo or '').strip(),
        status=ContratoRepresentacao.Status.RASCUNHO,
        observacoes=observacoes or '',
        **extras,
        criado_por=usuario if getattr(usuario, 'is_authenticated', False) else None,
        atualizado_por=usuario if getattr(usuario, 'is_authenticated', False) else None,
    )
    try:
        contrato.full_clean(exclude=['numero'])
    except DjangoValidationError as exc:
        raise ContratoRepresentacaoError('; '.join(exc.messages)) from exc
    contrato.save()
    if estados is not None:
        estado_ids = [getattr(e, 'pk', e) for e in estados]
        if contrato.pais_id and estado_ids:
            from apps.cadastros.models import Estado

            fora = Estado.objects.filter(pk__in=estado_ids).exclude(
                pais_id=contrato.pais_id
            )
            if fora.exists():
                raise ContratoRepresentacaoError(
                    'Estados selecionados pertencem a outro país.'
                )
        contrato.estados.set(estado_ids)
        sincronizar_territorio_contrato(contrato)
    auditar_contrato(
        usuario=usuario,
        contrato=contrato,
        operacao=RegistroAuditoria.Operacao.CREATE,
        estado_anterior={},
    )
    return contrato


@transaction.atomic
def criar_nova_versao_contrato(
    contrato: ContratoRepresentacao,
    *,
    vigencia_inicio: date,
    vigencia_fim: date | None = None,
    clonar_de_versao: ContratoRepresentacaoVersao | None = None,
    dados_extras: dict[str, Any] | None = None,
    usuario=None,
) -> ContratoRepresentacaoVersao:
    """Cria nova versão em RASCUNHO, clonando opcionalmente regras e faixas de versão anterior."""
    contrato_locked = ContratoRepresentacao.objects.select_for_update().get(pk=contrato.pk)
    if contrato_locked.status == ContratoRepresentacao.Status.ENCERRADO:
        raise ContratoRepresentacaoError('Não é possível criar nova versão em contrato encerrado.')
    if vigencia_fim is not None and vigencia_fim < vigencia_inicio:
        raise ContratoRepresentacaoError('A data final de vigência não pode ser anterior à data inicial.')

    max_v = contrato_locked.versoes.aggregate(m=Max('versao'))['m'] or 0
    payload: dict[str, Any] = {
        'contrato': contrato_locked,
        'versao': max_v + 1,
        'vigencia_inicio': vigencia_inicio,
        'vigencia_fim': vigencia_fim,
        'status': ContratoRepresentacaoVersao.Status.RASCUNHO,
        'criado_por': usuario if getattr(usuario, 'is_authenticated', False) else None,
    }

    if clonar_de_versao is not None:
        if clonar_de_versao.contrato_id != contrato_locked.pk:
            raise ContratoRepresentacaoError('A versão de origem informada pertence a outro contrato.')
        for campo in CAMPOS_CLONAVEIS_VERSAO:
            val = getattr(clonar_de_versao, campo)
            if isinstance(val, dict):
                val = dict(val)
            payload[campo] = val

    if dados_extras:
        for chave, valor in dados_extras.items():
            if chave in CAMPOS_CLONAVEIS_VERSAO:
                payload[chave] = valor

    nova_versao = ContratoRepresentacaoVersao(**payload)
    try:
        nova_versao.full_clean()
    except DjangoValidationError as exc:
        raise ContratoRepresentacaoError('; '.join(exc.messages)) from exc
    nova_versao.save()

    if clonar_de_versao is not None:
        faixas_origem = list(clonar_de_versao.faixas_comissao.all())
        for fx in faixas_origem:
            RegraComissaoFaixa.objects.create(
                contrato_versao=nova_versao,
                prioridade=fx.prioridade,
                descricao=fx.descricao,
                desconto_min_percentual=fx.desconto_min_percentual,
                desconto_max_percentual=fx.desconto_max_percentual,
                valor_minimo=fx.valor_minimo,
                valor_maximo=fx.valor_maximo,
                familia_produto_id=fx.familia_produto_id,
                ncm_prefixo=fx.ncm_prefixo,
                uf_destino=fx.uf_destino,
                cliente_especifico_id=fx.cliente_especifico_id,
                aliquota_comissao=fx.aliquota_comissao,
                ativo=fx.ativo,
            )

    auditar_versao_contrato(
        usuario=usuario,
        versao=nova_versao,
        operacao=RegistroAuditoria.Operacao.CREATE,
        estado_anterior={},
        acao='criar_versao',
        anexos={'_clonada_de_versao_id': clonar_de_versao.pk} if clonar_de_versao else None,
    )
    return nova_versao


def _validar_completude_para_ativacao(versao: ContratoRepresentacaoVersao) -> None:
    erros: list[str] = []
    if not versao.tipo_fato_gerador:
        erros.append('Informe o tipo de fato gerador da comissão antes de ativar.')
    if not versao.base_calculo_comissao:
        erros.append('Informe a base de cálculo da comissão antes de ativar.')

    tem_faixa_ativa = versao.faixas_comissao.filter(ativo=True).exists()
    if versao.aliquota_comissao_padrao is None and not tem_faixa_ativa:
        erros.append(
            'Informe a alíquota padrão de comissão ou cadastre ao menos uma faixa ativa de comissão antes de ativar.'
        )

    if versao.tomador_nfse_modo == ContratoRepresentacaoVersao.TomadorNfseModo.REPRESENTADA:
        rep = versao.contrato.representada
        if not rep.ativo:
            erros.append('A empresa representada está inativa e não pode ser ativada como tomadora.')
        if not validar_cnpj(rep.cnpj):
            erros.append('A empresa representada não possui CNPJ válido para figurar como tomadora da NFS-e.')
    elif versao.tomador_nfse_modo == ContratoRepresentacaoVersao.TomadorNfseModo.TOMADOR_CONTRATUAL_CUSTOMIZADO:
        if not (versao.tomador_custom_razao_social or '').strip():
            erros.append('Informe a razão social do tomador contratual customizado da NFS-e.')
        if not validar_cnpj(versao.tomador_custom_cnpj):
            erros.append('Informe um CNPJ válido para o tomador contratual customizado da NFS-e.')
    else:
        erros.append('Modo de tomador da NFS-e inválido.')

    if erros:
        raise ContratoRepresentacaoError(' '.join(erros))


@transaction.atomic
def ativar_versao_contrato(
    versao: ContratoRepresentacaoVersao,
    *,
    encerrar_anterior_automaticamente: bool = False,
    usuario=None,
) -> ContratoRepresentacaoVersao:
    """
    Ativa uma versão em RASCUNHO tornando-a VIGENTE e imutável.

    Bloqueia qualquer sobreposição de vigência com versões vigentes/históricas do mesmo contrato.
    Quando `encerrar_anterior_automaticamente=True`, se houver uma versão VIGENTE com vigência
    aberta (`vigencia_fim is None`) iniciada estritamente antes da nova `vigencia_inicio`, encerra
    essa versão anterior na véspera (`vigencia_inicio - 1 dia`) e marca como SUBSTITUIDA.
    """
    contrato = ContratoRepresentacao.objects.select_for_update(of=('self',)).select_related('representada').get(
        pk=versao.contrato_id
    )
    versao_locked = ContratoRepresentacaoVersao.objects.select_for_update().get(pk=versao.pk)

    if versao_locked.status != ContratoRepresentacaoVersao.Status.RASCUNHO:
        raise ContratoRepresentacaoError('Somente versões em rascunho podem ser ativadas.')

    try:
        versao_locked.full_clean()
    except DjangoValidationError as exc:
        raise ContratoRepresentacaoError('; '.join(exc.messages)) from exc

    _validar_completude_para_ativacao(versao_locked)

    existentes = list(
        ContratoRepresentacaoVersao.objects.select_for_update()
        .filter(contrato=contrato, status__in=STATUS_VERSAO_COM_VIGENCIA)
        .exclude(pk=versao_locked.pk)
        .order_by('vigencia_inicio', 'versao')
    )

    agora = timezone.now()
    ator = usuario if getattr(usuario, 'is_authenticated', False) else None

    for outra in existentes:
        if not _intervalos_sobrepoem(
            versao_locked.vigencia_inicio,
            versao_locked.vigencia_fim,
            outra.vigencia_inicio,
            outra.vigencia_fim,
        ):
            continue

        pode_encerrar_aberta = (
            encerrar_anterior_automaticamente
            and outra.status == ContratoRepresentacaoVersao.Status.VIGENTE
            and outra.vigencia_fim is None
            and outra.vigencia_inicio < versao_locked.vigencia_inicio
        )
        if pode_encerrar_aberta:
            antes_outra = snapshot_versao_contrato(outra)
            outra.vigencia_fim = versao_locked.vigencia_inicio - timedelta(days=1)
            outra.status = ContratoRepresentacaoVersao.Status.SUBSTITUIDA
            outra.encerrado_em = agora
            outra.encerrado_por = ator
            outra.save(
                update_fields=[
                    'vigencia_fim',
                    'status',
                    'encerrado_em',
                    'encerrado_por',
                    'atualizado_em',
                ]
            )
            auditar_versao_contrato(
                usuario=usuario,
                versao=outra,
                operacao=RegistroAuditoria.Operacao.UPDATE,
                estado_anterior=antes_outra,
                acao='substituir_versao',
                anexos={'_substituida_por_versao_id': versao_locked.pk},
            )
            continue

        fim_label = outra.vigencia_fim.isoformat() if outra.vigencia_fim else 'em aberto'
        raise ContratoRepresentacaoError(
            f'Sobreposição de vigência detectada com a versão v{outra.versao} '
            f'({outra.vigencia_inicio.isoformat()} até {fim_label}). '
            'Ajuste as datas ou encerre a versão anterior antes de ativar.'
        )

    antes_versao = snapshot_versao_contrato(versao_locked)
    versao_locked.status = ContratoRepresentacaoVersao.Status.VIGENTE
    versao_locked.ativado_em = agora
    versao_locked.ativado_por = ator
    versao_locked.save(
        update_fields=['status', 'ativado_em', 'ativado_por', 'atualizado_em']
    )
    auditar_versao_contrato(
        usuario=usuario,
        versao=versao_locked,
        operacao=RegistroAuditoria.Operacao.UPDATE,
        estado_anterior=antes_versao,
        acao='ativar_versao',
    )

    if contrato.status == ContratoRepresentacao.Status.RASCUNHO:
        antes_contrato = snapshot_contrato(contrato)
        contrato.status = ContratoRepresentacao.Status.ATIVO
        contrato.atualizado_por = ator
        contrato.save(update_fields=['status', 'atualizado_por', 'atualizado_em'])
        auditar_contrato(
            usuario=usuario,
            contrato=contrato,
            operacao=RegistroAuditoria.Operacao.UPDATE,
            estado_anterior=antes_contrato,
            acao='ativar_contrato',
        )

    return versao_locked


@transaction.atomic
def encerrar_versao_contrato(
    versao: ContratoRepresentacaoVersao,
    *,
    data_encerramento: date | None = None,
    usuario=None,
) -> ContratoRepresentacaoVersao:
    versao_locked = ContratoRepresentacaoVersao.objects.select_for_update().get(pk=versao.pk)
    if versao_locked.status != ContratoRepresentacaoVersao.Status.VIGENTE:
        raise ContratoRepresentacaoError('Somente versões vigentes podem ser encerradas.')

    fim = data_encerramento or versao_locked.vigencia_fim or timezone.localdate()
    if fim < versao_locked.vigencia_inicio:
        raise ContratoRepresentacaoError(
            'A data de encerramento não pode ser anterior à data inicial de vigência.'
        )

    antes = snapshot_versao_contrato(versao_locked)
    ator = usuario if getattr(usuario, 'is_authenticated', False) else None
    versao_locked.vigencia_fim = fim
    versao_locked.status = ContratoRepresentacaoVersao.Status.ENCERRADA
    versao_locked.encerrado_em = timezone.now()
    versao_locked.encerrado_por = ator
    versao_locked.save(
        update_fields=['vigencia_fim', 'status', 'encerrado_em', 'encerrado_por', 'atualizado_em']
    )
    auditar_versao_contrato(
        usuario=usuario,
        versao=versao_locked,
        operacao=RegistroAuditoria.Operacao.UPDATE,
        estado_anterior=antes,
        acao='encerrar_versao',
    )
    return versao_locked


def resolver_versao_vigente(
    *,
    empresa_id: int,
    representada_id: int,
    data_referencia: date,
    contrato_id: int | None = None,
) -> ContratoRepresentacaoVersao | None:
    """Resolve deterministicamente a versão contratual aplicável para uma data de referência."""
    qs = ContratoRepresentacaoVersao.objects.select_related(
        'contrato',
        'contrato__empresa',
        'contrato__representada',
    ).filter(
        contrato__empresa_id=empresa_id,
        contrato__representada_id=representada_id,
        status__in=STATUS_VERSAO_COM_VIGENCIA,
        vigencia_inicio__lte=data_referencia,
    ).filter(
        Q(vigencia_fim__isnull=True) | Q(vigencia_fim__gte=data_referencia)
    )
    if contrato_id is not None:
        qs = qs.filter(contrato_id=contrato_id)
    return qs.order_by('-vigencia_inicio', '-versao').first()


def resolver_tomador_nfse_versao(versao: ContratoRepresentacaoVersao) -> dict[str, Any]:
    """
    Resolve explicitamente o tomador do serviço na NFS-e de comissão.

    Regra arquitetural: o tomador NUNCA é inferido do cliente comprador da mercadoria.
    Ele provém exclusivamente da configuração explícita na versão contratual:
      - REPRESENTADA (padrão): Empresa Representada contratante.
      - TOMADOR_CONTRATUAL_CUSTOMIZADO: tomador explicitamente configurado na versão.
    """
    if versao.tomador_nfse_modo == ContratoRepresentacaoVersao.TomadorNfseModo.TOMADOR_CONTRATUAL_CUSTOMIZADO:
        endereco = dict(versao.tomador_custom_endereco_json or {})
        return {
            'modo': versao.tomador_nfse_modo,
            'origem': 'TOMADOR_CONTRATUAL_CUSTOMIZADO',
            'razao_social': versao.tomador_custom_razao_social,
            'cnpj': normalizar_cnpj(versao.tomador_custom_cnpj),
            'inscricao_municipal': versao.tomador_custom_im,
            'email_fiscal': versao.tomador_custom_email_fiscal,
            'endereco': endereco,
            'cliente_faturamento_erp_id': versao.tomador_custom_cliente_erp_id,
        }

    rep = versao.contrato.representada
    return {
        'modo': ContratoRepresentacaoVersao.TomadorNfseModo.REPRESENTADA,
        'origem': 'EMPRESA_REPRESENTADA',
        'representada_id': rep.pk,
        'razao_social': rep.razao_social,
        'nome_fantasia': rep.nome_fantasia,
        'cnpj': normalizar_cnpj(rep.cnpj),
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
        'cliente_faturamento_erp_id': rep.cliente_faturamento_id,
    }
