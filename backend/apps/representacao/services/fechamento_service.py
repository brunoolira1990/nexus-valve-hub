"""Serviço de domínio para Prévia, Fechamento Periódico, Snapshot Imutável e Reabertura."""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.representacao.models import (
    ContratoRepresentacaoVersao,
    EmpresaRepresentada,
    FechamentoComissao,
    FechamentoComissaoEvento,
    FechamentoComissaoItem,
    LancamentoComissao,
    SequenciaRepresentacao,
)
from apps.representacao.services.auditoria_rep import (
    auditar_fechamento_comissao,
    snapshot_fechamento_comissao,
)
from apps.representacao.services.comissao_calculator import (
    CENTAVO,
    ZERO,
    apurar_comissoes_periodo,
)
from apps.representacao.services.contrato_service import (
    resolver_tomador_nfse_versao,
    resolver_versao_vigente,
)
from apps.representacao.services.numeracao import alocar_numero_representacao

TIPOS_CREDITO = {
    LancamentoComissao.TipoLancamento.CREDITO_FATURAMENTO,
    LancamentoComissao.TipoLancamento.CREDITO_LIQUIDACAO,
}
TIPOS_ESTORNO_FISCAL = {
    LancamentoComissao.TipoLancamento.ESTORNO_CANCELAMENTO,
    LancamentoComissao.TipoLancamento.ESTORNO_DEVOLUCAO,
    LancamentoComissao.TipoLancamento.ESTORNO_LIQUIDACAO,
}
TIPOS_COMERCIAL = {
    LancamentoComissao.TipoLancamento.AJUSTE_COMERCIAL_CREDITO,
    LancamentoComissao.TipoLancamento.AJUSTE_COMERCIAL_DEBITO,
    LancamentoComissao.TipoLancamento.GLOSA_COMERCIAL,
}


class FechamentoComissaoError(ValueError):
    """Erro de regra de domínio no ciclo de vida de fechamentos de comissão."""


def _q2(val: Decimal) -> Decimal:
    return (val or ZERO).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def _ator(usuario):
    return usuario if getattr(usuario, 'is_authenticated', False) else None


def _ajustar_para_dia_util(d: date) -> date:
    # Sábado (5) -> Segunda (+2), Domingo (6) -> Segunda (+1)
    if d.weekday() == 5:
        return d + timedelta(days=2)
    if d.weekday() == 6:
        return d + timedelta(days=1)
    return d


def calcular_vencimento_previsto_fechamento(
    versao: ContratoRepresentacaoVersao | None,
    *,
    competencia_fim: date,
    data_fechamento: date | None = None,
) -> date | None:
    """
    Calcula a data de vencimento prevista exclusivamente a partir da versão contratual.
    Nunca utiliza prazos ou dias fixos hardcoded.
    """
    if versao is None or not versao.tipo_regra_vencimento:
        return None

    tipo = versao.tipo_regra_vencimento
    base_ref = data_fechamento or competencia_fim
    venc: date | None = None

    if tipo == ContratoRepresentacaoVersao.TipoRegraVencimento.DIAS_APOS_FECHAMENTO:
        if versao.prazo_vencimento_dias is not None:
            venc = base_ref + timedelta(days=int(versao.prazo_vencimento_dias))
    elif tipo == ContratoRepresentacaoVersao.TipoRegraVencimento.DIA_FIXO_MES_SEGUINTE:
        if versao.dia_fixo_pagamento is not None:
            ano = competencia_fim.year + (1 if competencia_fim.month == 12 else 0)
            mes = 1 if competencia_fim.month == 12 else competencia_fim.month + 1
            ultimo_dia = calendar.monthrange(ano, mes)[1]
            dia = min(int(versao.dia_fixo_pagamento), ultimo_dia)
            venc = date(ano, mes, dia)
    elif tipo == ContratoRepresentacaoVersao.TipoRegraVencimento.DIA_FIXO_MES_ATUAL:
        if versao.dia_fixo_pagamento is not None:
            ultimo_dia = calendar.monthrange(competencia_fim.year, competencia_fim.month)[1]
            dia = min(int(versao.dia_fixo_pagamento), ultimo_dia)
            venc = date(competencia_fim.year, competencia_fim.month, dia)
    # DIAS_APOS_NFSE e PERSONALIZADO dependem da emissão da NFS-e (Etapa 5) -> None aqui

    if venc is not None and versao.ajustar_dia_util:
        venc = _ajustar_para_dia_util(venc)
    return venc


def _resolver_tomador_fechamento(
    versao: ContratoRepresentacaoVersao | None,
    representada: EmpresaRepresentada,
) -> dict[str, Any]:
    if versao is not None:
        return resolver_tomador_nfse_versao(versao)
    return {
        'modo': ContratoRepresentacaoVersao.TomadorNfseModo.REPRESENTADA,
        'origem': 'EMPRESA_REPRESENTADA',
        'representada_id': representada.pk,
        'razao_social': representada.razao_social,
        'cnpj': representada.cnpj,
        'inscricao_municipal': representada.inscricao_municipal,
        'email_fiscal': representada.email_fiscal or representada.email_financeiro,
    }


def _recalcular_totais_fechamento(fechamento: FechamentoComissao) -> FechamentoComissao:
    itens_ativos = list(
        fechamento.itens.filter(ativo=True).select_related('lancamento')
    )
    total_base = ZERO
    total_creditos = ZERO
    total_estornos = ZERO
    total_comerciais = ZERO
    liquido = ZERO

    for it in itens_ativos:
        lanc = it.lancamento
        total_base += it.valor_base_snapshot
        liquido += it.valor_comissao_snapshot
        if lanc.tipo_lancamento in TIPOS_CREDITO:
            total_creditos += it.valor_comissao_snapshot
        elif lanc.tipo_lancamento in TIPOS_ESTORNO_FISCAL:
            total_estornos += it.valor_comissao_snapshot
        elif lanc.tipo_lancamento in TIPOS_COMERCIAL:
            total_comerciais += it.valor_comissao_snapshot

    fechamento.total_base_calculo = _q2(total_base)
    fechamento.total_creditos = _q2(total_creditos)
    fechamento.total_estornos_fiscais = _q2(total_estornos)
    fechamento.total_ajustes_comerciais = _q2(total_comerciais)
    fechamento.valor_liquido_comissao = _q2(liquido)
    fechamento.save(
        update_fields=[
            'total_base_calculo',
            'total_creditos',
            'total_estornos_fiscais',
            'total_ajustes_comerciais',
            'valor_liquido_comissao',
            'atualizado_em',
        ]
    )
    return fechamento


def _montar_snapshot_fechamento(fechamento: FechamentoComissao) -> dict[str, Any]:
    itens = list(
        fechamento.itens.filter(ativo=True)
        .select_related(
            'lancamento',
            'lancamento__documento',
            'lancamento__documento__cliente',
            'lancamento__pedido',
            'lancamento__contrato_versao',
        )
        .order_by('lancamento__competencia_referencia', 'id')
    )
    versao = fechamento.contrato_versao
    return {
        'schema_version': 1,
        'versao_fechamento': fechamento.versao_fechamento,
        'congelado_em': timezone.now().isoformat(),
        'numero': fechamento.numero,
        'empresa': {
            'id': fechamento.empresa_id,
            'razao_social': fechamento.empresa.razao_social,
            'cnpj': fechamento.empresa.cnpj,
        },
        'representada': {
            'id': fechamento.representada_id,
            'razao_social': fechamento.representada.razao_social,
            'cnpj': fechamento.representada.cnpj,
        },
        'contrato_versao': (
            {
                'id': versao.pk,
                'contrato_numero': versao.contrato.numero,
                'versao': versao.versao,
                'tipo_fato_gerador': versao.tipo_fato_gerador,
                'base_calculo_comissao': versao.base_calculo_comissao,
                'aliquota_comissao_padrao': (
                    str(versao.aliquota_comissao_padrao)
                    if versao.aliquota_comissao_padrao is not None
                    else None
                ),
            }
            if versao is not None
            else None
        ),
        'tomador_nfse': fechamento.tomador_nfse_snapshot_json,
        'competencia_inicio': fechamento.competencia_inicio.isoformat(),
        'competencia_fim': fechamento.competencia_fim.isoformat(),
        'data_corte': fechamento.data_corte.isoformat() if fechamento.data_corte else None,
        'data_vencimento_prevista': (
            fechamento.data_vencimento_prevista.isoformat()
            if fechamento.data_vencimento_prevista
            else None
        ),
        'totais': {
            'total_base_calculo': str(fechamento.total_base_calculo),
            'total_creditos': str(fechamento.total_creditos),
            'total_estornos_fiscais': str(fechamento.total_estornos_fiscais),
            'total_ajustes_comerciais': str(fechamento.total_ajustes_comerciais),
            'valor_liquido_comissao': str(fechamento.valor_liquido_comissao),
            'quantidade_itens': len(itens),
        },
        'itens': [
            {
                'item_id': it.pk,
                'lancamento_id': it.lancamento_id,
                'tipo_lancamento': it.lancamento.tipo_lancamento,
                'competencia_referencia': it.lancamento.competencia_referencia.isoformat(),
                'documento_numero': it.lancamento.documento.numero if it.lancamento.documento_id else '',
                'documento_chave': it.lancamento.documento.chave_acesso if it.lancamento.documento_id else '',
                'cliente_comprador': (
                    it.lancamento.documento.cliente.razao_social
                    if (it.lancamento.documento_id and it.lancamento.documento.cliente_id)
                    else ''
                ),
                'pedido_numero': it.lancamento.pedido.numero if it.lancamento.pedido_id else '',
                'valor_base_calculo': str(it.valor_base_snapshot),
                'aliquota_aplicada': str(it.aliquota_snapshot),
                'valor_comissao': str(it.valor_comissao_snapshot),
                'chave_idempotencia': it.lancamento.chave_idempotencia,
                'memoria_calculo': it.memoria_snapshot_json,
            }
            for it in itens
        ],
    }


def gerar_previa_fechamento(
    *,
    empresa,
    representada: EmpresaRepresentada,
    competencia_inicio: date,
    competencia_fim: date,
    incluir_anteriores_em_aberto: bool = True,
    usuario=None,
) -> dict[str, Any]:
    """Gera simulação completa (sem persistir) do fechamento de comissões no período."""
    if competencia_fim < competencia_inicio:
        raise FechamentoComissaoError('A competência final não pode ser anterior à inicial.')

    simulacao = apurar_comissoes_periodo(
        empresa=empresa,
        representada=representada,
        competencia_inicio=competencia_inicio,
        competencia_fim=competencia_fim,
        usuario=usuario,
        dry_run=True,
    )

    qs_disponiveis = LancamentoComissao.objects.filter(
        empresa=empresa,
        representada=representada,
        status=LancamentoComissao.Status.APURADO,
        competencia_referencia__lte=competencia_fim,
    ).exclude(itens_fechamento__ativo=True)
    if not incluir_anteriores_em_aberto:
        qs_disponiveis = qs_disponiveis.filter(competencia_referencia__gte=competencia_inicio)

    disponiveis = list(qs_disponiveis.select_related('documento', 'pedido'))
    chaves_ja_listadas = {l.chave_idempotencia for l in disponiveis}

    linhas_previa: list[dict[str, Any]] = []
    total_base = ZERO
    total_creditos = ZERO
    total_estornos = ZERO
    total_comerciais = ZERO
    liquido = ZERO

    def _acumular(tipo: str, base: Decimal, aliq: Decimal, com: Decimal, ref_dict: dict[str, Any]):
        nonlocal total_base, total_creditos, total_estornos, total_comerciais, liquido
        total_base += base
        liquido += com
        if tipo in TIPOS_CREDITO:
            total_creditos += com
        elif tipo in TIPOS_ESTORNO_FISCAL:
            total_estornos += com
        elif tipo in TIPOS_COMERCIAL:
            total_comerciais += com
        linhas_previa.append(ref_dict)

    for lanc in disponiveis:
        _acumular(
            lanc.tipo_lancamento,
            lanc.valor_base_calculo,
            lanc.aliquota_aplicada,
            lanc.valor_comissao,
            {
                'origem': 'LANCAMENTO_EXISTENTE',
                'lancamento_id': lanc.pk,
                'tipo_lancamento': lanc.tipo_lancamento,
                'competencia_referencia': lanc.competencia_referencia.isoformat(),
                'documento_numero': lanc.documento.numero if lanc.documento_id else '',
                'pedido_numero': lanc.pedido.numero if lanc.pedido_id else '',
                'valor_base_calculo': str(lanc.valor_base_calculo),
                'aliquota_aplicada': str(lanc.aliquota_aplicada),
                'valor_comissao': str(lanc.valor_comissao),
                'chave_idempotencia': lanc.chave_idempotencia,
                'memoria_calculo_json': lanc.memoria_calculo_json,
            },
        )

    for sim in simulacao['criados']:
        if not isinstance(sim, dict):
            continue
        if sim['chave_idempotencia'] in chaves_ja_listadas:
            continue
        if sim['status'] != LancamentoComissao.Status.APURADO:
            continue
        doc = sim.get('documento')
        ped = sim.get('pedido')
        _acumular(
            sim['tipo_lancamento'],
            sim['valor_base_calculo'],
            sim['aliquota_aplicada'],
            sim['valor_comissao'],
            {
                'origem': 'SIMULADO_NOVO',
                'lancamento_id': None,
                'tipo_lancamento': sim['tipo_lancamento'],
                'competencia_referencia': sim['competencia_referencia'].isoformat(),
                'documento_numero': doc.numero if doc is not None else '',
                'pedido_numero': ped.numero if ped is not None else '',
                'valor_base_calculo': str(sim['valor_base_calculo']),
                'aliquota_aplicada': str(sim['aliquota_aplicada']),
                'valor_comissao': str(sim['valor_comissao']),
                'chave_idempotencia': sim['chave_idempotencia'],
                'memoria_calculo_json': sim['memoria_calculo_json'],
            },
        )

    versao = resolver_versao_vigente(
        empresa_id=empresa.pk,
        representada_id=representada.pk,
        data_referencia=competencia_fim,
    )
    vencimento = calcular_vencimento_previsto_fechamento(
        versao, competencia_fim=competencia_fim
    )

    return {
        'empresa_id': empresa.pk,
        'representada_id': representada.pk,
        'representada_nome': representada.razao_social,
        'competencia_inicio': competencia_inicio.isoformat(),
        'competencia_fim': competencia_fim.isoformat(),
        'contrato_versao_id': versao.pk if versao is not None else None,
        'data_vencimento_prevista': vencimento.isoformat() if vencimento else None,
        'tomador_nfse': _resolver_tomador_fechamento(versao, representada),
        'totais': {
            'total_base_calculo': str(_q2(total_base)),
            'total_creditos': str(_q2(total_creditos)),
            'total_estornos_fiscais': str(_q2(total_estornos)),
            'total_ajustes_comerciais': str(_q2(total_comerciais)),
            'valor_liquido_comissao': str(_q2(liquido)),
            'quantidade_itens': len(linhas_previa),
        },
        'itens': linhas_previa,
        'alertas': simulacao['alertas'],
    }


def _vincular_lancamentos_disponiveis(
    *,
    fechamento: FechamentoComissao,
    incluir_anteriores_em_aberto: bool,
    usuario=None,
) -> list[FechamentoComissaoItem]:
    qs = (
        LancamentoComissao.objects.select_for_update()
        .filter(
            empresa_id=fechamento.empresa_id,
            representada_id=fechamento.representada_id,
            status=LancamentoComissao.Status.APURADO,
            competencia_referencia__lte=fechamento.competencia_fim,
        )
        .exclude(itens_fechamento__ativo=True)
        .order_by('competencia_referencia', 'id')
    )
    if not incluir_anteriores_em_aberto:
        qs = qs.filter(competencia_referencia__gte=fechamento.competencia_inicio)

    ator = _ator(usuario)
    criados: list[FechamentoComissaoItem] = []
    for lanc in qs:
        item = FechamentoComissaoItem.objects.create(
            fechamento=fechamento,
            lancamento=lanc,
            ativo=True,
            valor_base_snapshot=lanc.valor_base_calculo,
            aliquota_snapshot=lanc.aliquota_aplicada,
            valor_comissao_snapshot=lanc.valor_comissao,
            memoria_snapshot_json=dict(lanc.memoria_calculo_json or {}),
            incluido_por=ator,
        )
        lanc.status = LancamentoComissao.Status.EM_FECHAMENTO
        lanc.save(update_fields=['status', 'atualizado_em'])
        criados.append(item)

    _recalcular_totais_fechamento(fechamento)
    return criados


@transaction.atomic
def criar_fechamento_comissao(
    *,
    empresa,
    representada: EmpresaRepresentada,
    competencia_inicio: date,
    competencia_fim: date,
    data_corte: date | None = None,
    observacoes: str = '',
    incluir_anteriores_em_aberto: bool = True,
    apurar_automaticamente: bool = True,
    usuario=None,
) -> FechamentoComissao:
    if competencia_fim < competencia_inicio:
        raise FechamentoComissaoError('A competência final não pode ser anterior à inicial.')

    if apurar_automaticamente:
        apurar_comissoes_periodo(
            empresa=empresa,
            representada=representada,
            competencia_inicio=competencia_inicio,
            competencia_fim=competencia_fim,
            usuario=usuario,
            dry_run=False,
        )

    versao = resolver_versao_vigente(
        empresa_id=empresa.pk,
        representada_id=representada.pk,
        data_referencia=competencia_fim,
    )
    numero = alocar_numero_representacao(
        SequenciaRepresentacao.Tipo.FECHAMENTO,
        data_referencia=competencia_fim,
        empresa=empresa,
    )
    vencimento = calcular_vencimento_previsto_fechamento(
        versao, competencia_fim=competencia_fim
    )
    tomador_snap = _resolver_tomador_fechamento(versao, representada)
    ator = _ator(usuario)

    fechamento = FechamentoComissao.objects.create(
        numero=numero,
        empresa=empresa,
        representada=representada,
        contrato_versao=versao,
        competencia_inicio=competencia_inicio,
        competencia_fim=competencia_fim,
        data_corte=data_corte or competencia_fim,
        data_vencimento_prevista=vencimento,
        tomador_nfse_snapshot_json=tomador_snap,
        status=FechamentoComissao.Status.PREVIA,
        observacoes=(observacoes or '').strip(),
        criado_por=ator,
        atualizado_por=ator,
    )

    itens_incluidos = _vincular_lancamentos_disponiveis(
        fechamento=fechamento,
        incluir_anteriores_em_aberto=incluir_anteriores_em_aberto,
        usuario=usuario,
    )

    FechamentoComissaoEvento.objects.create(
        fechamento=fechamento,
        tipo_evento=FechamentoComissaoEvento.TipoEvento.CRIACAO,
        status_anterior='',
        status_novo=fechamento.status,
        descricao=(
            f'Fechamento {fechamento.numero} criado em prévia com {len(itens_incluidos)} '
            f'lançamento(s) (líquido R$ {fechamento.valor_liquido_comissao}).'
        ),
        dados_json={'quantidade_itens': len(itens_incluidos)},
        ator=ator,
    )

    auditar_fechamento_comissao(
        usuario=usuario,
        fechamento=fechamento,
        operacao='create',
        estado_anterior={},
        acao='criar_fechamento',
    )
    return fechamento


@transaction.atomic
def atualizar_itens_fechamento(
    *,
    fechamento: FechamentoComissao,
    incluir_anteriores_em_aberto: bool = True,
    usuario=None,
) -> tuple[FechamentoComissao, int]:
    """Incorpora novos lançamentos apurados em fechamento ainda aberto (nunca em FECHADO)."""
    fech = FechamentoComissao.objects.select_for_update().get(pk=fechamento.pk)
    if fech.status not in (
        FechamentoComissao.Status.PREVIA,
        FechamentoComissao.Status.EM_CONFERENCIA,
        FechamentoComissao.Status.CONTESTADO,
        FechamentoComissao.Status.REABERTO,
    ):
        raise FechamentoComissaoError(
            f'Fechamento no status {fech.status} não permite atualização de lançamentos.'
        )

    antes = snapshot_fechamento_comissao(fech)
    apurar_comissoes_periodo(
        empresa=fech.empresa,
        representada=fech.representada,
        competencia_inicio=fech.competencia_inicio,
        competencia_fim=fech.competencia_fim,
        usuario=usuario,
        dry_run=False,
    )
    novos = _vincular_lancamentos_disponiveis(
        fechamento=fech,
        incluir_anteriores_em_aberto=incluir_anteriores_em_aberto,
        usuario=usuario,
    )
    FechamentoComissaoEvento.objects.create(
        fechamento=fech,
        tipo_evento=FechamentoComissaoEvento.TipoEvento.ATUALIZACAO_ITENS,
        status_anterior=fech.status,
        status_novo=fech.status,
        descricao=f'Sincronização de lançamentos: {len(novos)} novo(s) item(ns) incluído(s).',
        dados_json={'novos_itens': len(novos)},
        ator=_ator(usuario),
    )
    auditar_fechamento_comissao(
        usuario=usuario,
        fechamento=fech,
        operacao='update',
        estado_anterior=antes,
        acao='atualizar_itens_fechamento',
        anexos={'novos_itens': len(novos)},
        permitir_evento_sem_diff=True,
    )
    return fech, len(novos)


@transaction.atomic
def enviar_fechamento_conferencia(
    *, fechamento: FechamentoComissao, usuario=None, observacao: str = ''
) -> FechamentoComissao:
    fech = FechamentoComissao.objects.select_for_update().get(pk=fechamento.pk)
    if fech.status not in (
        FechamentoComissao.Status.PREVIA,
        FechamentoComissao.Status.REABERTO,
        FechamentoComissao.Status.CONTESTADO,
    ):
        raise FechamentoComissaoError(
            f'Não é possível enviar para conferência a partir do status {fech.status}.'
        )
    antes = snapshot_fechamento_comissao(fech)
    st_ant = fech.status
    fech.status = FechamentoComissao.Status.EM_CONFERENCIA
    fech.atualizado_por = _ator(usuario)
    fech.save(update_fields=['status', 'atualizado_por', 'atualizado_em'])
    FechamentoComissaoEvento.objects.create(
        fechamento=fech,
        tipo_evento=FechamentoComissaoEvento.TipoEvento.CONFERENCIA,
        status_anterior=st_ant,
        status_novo=fech.status,
        descricao='Fechamento enviado para conferência interna.',
        motivo=(observacao or '').strip(),
        ator=_ator(usuario),
    )
    auditar_fechamento_comissao(
        usuario=usuario,
        fechamento=fech,
        operacao='update',
        estado_anterior=antes,
        acao='conferir_fechamento',
    )
    return fech


@transaction.atomic
def aprovar_interno_fechamento(
    *, fechamento: FechamentoComissao, usuario=None, observacao: str = ''
) -> FechamentoComissao:
    fech = FechamentoComissao.objects.select_for_update().get(pk=fechamento.pk)
    if fech.status not in (
        FechamentoComissao.Status.PREVIA,
        FechamentoComissao.Status.EM_CONFERENCIA,
        FechamentoComissao.Status.REABERTO,
    ):
        raise FechamentoComissaoError(
            f'Não é possível aprovar internamente a partir do status {fech.status}.'
        )
    if not fech.itens.filter(ativo=True).exists():
        raise FechamentoComissaoError(
            'Não é permitido aprovar fechamento sem lançamentos ativos vinculados.'
        )

    antes = snapshot_fechamento_comissao(fech)
    st_ant = fech.status
    ator = _ator(usuario)
    fech.status = FechamentoComissao.Status.APROVADO_INTERNO
    fech.aprovado_em = timezone.now()
    fech.aprovado_por = ator
    fech.atualizado_por = ator
    fech.save(
        update_fields=['status', 'aprovado_em', 'aprovado_por', 'atualizado_por', 'atualizado_em']
    )
    FechamentoComissaoEvento.objects.create(
        fechamento=fech,
        tipo_evento=FechamentoComissaoEvento.TipoEvento.APROVACAO_INTERNA,
        status_anterior=st_ant,
        status_novo=fech.status,
        descricao='Fechamento aprovado internamente.',
        motivo=(observacao or '').strip(),
        ator=ator,
    )
    auditar_fechamento_comissao(
        usuario=usuario,
        fechamento=fech,
        operacao='update',
        estado_anterior=antes,
        acao='aprovar_fechamento',
    )
    return fech


@transaction.atomic
def enviar_fechamento_representada(
    *, fechamento: FechamentoComissao, usuario=None, observacao: str = ''
) -> FechamentoComissao:
    fech = FechamentoComissao.objects.select_for_update().get(pk=fechamento.pk)
    if fech.status not in (
        FechamentoComissao.Status.APROVADO_INTERNO,
        FechamentoComissao.Status.EM_CONFERENCIA,
    ):
        raise FechamentoComissaoError(
            f'Não é possível enviar à representada a partir do status {fech.status}.'
        )
    antes = snapshot_fechamento_comissao(fech)
    st_ant = fech.status
    ator = _ator(usuario)
    fech.status = FechamentoComissao.Status.ENVIADO_REPRESENTADA
    fech.enviado_em = timezone.now()
    fech.atualizado_por = ator
    fech.save(update_fields=['status', 'enviado_em', 'atualizado_por', 'atualizado_em'])
    FechamentoComissaoEvento.objects.create(
        fechamento=fech,
        tipo_evento=FechamentoComissaoEvento.TipoEvento.ENVIO_REPRESENTADA,
        status_anterior=st_ant,
        status_novo=fech.status,
        descricao='Demonstrativo de fechamento enviado à empresa representada.',
        motivo=(observacao or '').strip(),
        ator=ator,
    )
    auditar_fechamento_comissao(
        usuario=usuario,
        fechamento=fech,
        operacao='update',
        estado_anterior=antes,
        acao='enviar_fechamento_representada',
    )
    return fech


@transaction.atomic
def contestar_fechamento(
    *, fechamento: FechamentoComissao, motivo: str, usuario=None
) -> FechamentoComissao:
    motivo_limpo = (motivo or '').strip()
    if not motivo_limpo:
        raise FechamentoComissaoError('Informe o motivo obrigatório para contestar o fechamento.')

    fech = FechamentoComissao.objects.select_for_update().get(pk=fechamento.pk)
    if fech.status not in (
        FechamentoComissao.Status.EM_CONFERENCIA,
        FechamentoComissao.Status.APROVADO_INTERNO,
        FechamentoComissao.Status.ENVIADO_REPRESENTADA,
    ):
        raise FechamentoComissaoError(
            f'Não é possível contestar fechamento a partir do status {fech.status}.'
        )

    antes = snapshot_fechamento_comissao(fech)
    st_ant = fech.status
    ator = _ator(usuario)
    fech.status = FechamentoComissao.Status.CONTESTADO
    fech.motivo_contestacao = motivo_limpo
    fech.atualizado_por = ator
    fech.save(
        update_fields=['status', 'motivo_contestacao', 'atualizado_por', 'atualizado_em']
    )
    FechamentoComissaoEvento.objects.create(
        fechamento=fech,
        tipo_evento=FechamentoComissaoEvento.TipoEvento.CONTESTACAO,
        status_anterior=st_ant,
        status_novo=fech.status,
        descricao='Fechamento contestado para revisão.',
        motivo=motivo_limpo,
        ator=ator,
    )
    auditar_fechamento_comissao(
        usuario=usuario,
        fechamento=fech,
        operacao='update',
        estado_anterior=antes,
        acao='contestar_fechamento',
    )
    return fech


@transaction.atomic
def fechar_fechamento_comissao(
    *, fechamento: FechamentoComissao, usuario=None, observacao: str = ''
) -> FechamentoComissao:
    """
    Encerra e congela o fechamento gravando `snapshot_fechamento_json` imutável.
    Alterações futuras em versões contratuais jamais recalculam fechamentos encerrados.
    """
    fech = FechamentoComissao.objects.select_for_update().get(pk=fechamento.pk)
    if fech.status not in (
        FechamentoComissao.Status.EM_CONFERENCIA,
        FechamentoComissao.Status.APROVADO_INTERNO,
        FechamentoComissao.Status.ENVIADO_REPRESENTADA,
    ):
        raise FechamentoComissaoError(
            f'Fechamento no status {fech.status} não pode ser encerrado. Aprove ou envie para conferência primeiro.'
        )
    itens_ativos = list(fech.itens.filter(ativo=True).select_related('lancamento'))
    if not itens_ativos:
        raise FechamentoComissaoError('Não é possível encerrar um fechamento sem lançamentos ativos.')

    antes = snapshot_fechamento_comissao(fech)
    st_ant = fech.status
    ator = _ator(usuario)
    agora = timezone.now()

    _recalcular_totais_fechamento(fech)
    if fech.contrato_versao_id:
        fech.tomador_nfse_snapshot_json = _resolver_tomador_fechamento(
            fech.contrato_versao, fech.representada
        )
        fech.data_vencimento_prevista = calcular_vencimento_previsto_fechamento(
            fech.contrato_versao,
            competencia_fim=fech.competencia_fim,
            data_fechamento=agora.date(),
        )

    fech.status = FechamentoComissao.Status.FECHADO
    fech.fechado_em = agora
    fech.fechado_por = ator
    fech.atualizado_por = ator
    fech.snapshot_fechamento_json = _montar_snapshot_fechamento(fech)
    fech.save(
        update_fields=[
            'tomador_nfse_snapshot_json',
            'data_vencimento_prevista',
            'status',
            'fechado_em',
            'fechado_por',
            'atualizado_por',
            'snapshot_fechamento_json',
            'atualizado_em',
        ]
    )

    lanc_ids = [it.lancamento_id for it in itens_ativos]
    LancamentoComissao.objects.filter(pk__in=lanc_ids).update(
        status=LancamentoComissao.Status.FECHADO
    )

    FechamentoComissaoEvento.objects.create(
        fechamento=fech,
        tipo_evento=FechamentoComissaoEvento.TipoEvento.FECHAMENTO,
        status_anterior=st_ant,
        status_novo=fech.status,
        descricao=(
            f'Fechamento v{fech.versao_fechamento} congelado (líquido R$ {fech.valor_liquido_comissao}).'
        ),
        motivo=(observacao or '').strip(),
        dados_json={'versao_fechamento': fech.versao_fechamento, 'quantidade_itens': len(itens_ativos)},
        ator=ator,
    )
    auditar_fechamento_comissao(
        usuario=usuario,
        fechamento=fech,
        operacao='update',
        estado_anterior=antes,
        acao='fechar_fechamento',
        anexos={'versao_fechamento': fech.versao_fechamento},
    )
    return fech


@transaction.atomic
def reabrir_fechamento_comissao(
    *, fechamento: FechamentoComissao, motivo: str, usuario=None
) -> FechamentoComissao:
    """Reabre controladamente um fechamento `FECHADO`, exigindo motivo e versionando o histórico."""
    motivo_limpo = (motivo or '').strip()
    if not motivo_limpo:
        raise FechamentoComissaoError('Informe o motivo obrigatório para reabrir o fechamento.')

    fech = FechamentoComissao.objects.select_for_update().get(pk=fechamento.pk)
    if fech.status != FechamentoComissao.Status.FECHADO:
        raise FechamentoComissaoError('Somente fechamentos encerrados (FECHADO) podem ser reabertos.')

    antes = snapshot_fechamento_comissao(fech)
    snapshot_anterior = dict(fech.snapshot_fechamento_json or {})
    ator = _ator(usuario)

    fech.status = FechamentoComissao.Status.REABERTO
    fech.versao_fechamento = (fech.versao_fechamento or 1) + 1
    fech.motivo_reabertura = motivo_limpo
    fech.reaberto_em = timezone.now()
    fech.reaberto_por = ator
    fech.atualizado_por = ator
    fech.save(
        update_fields=[
            'status',
            'versao_fechamento',
            'motivo_reabertura',
            'reaberto_em',
            'reaberto_por',
            'atualizado_por',
            'atualizado_em',
        ]
    )

    lanc_ids = list(fech.itens.filter(ativo=True).values_list('lancamento_id', flat=True))
    LancamentoComissao.objects.filter(pk__in=lanc_ids).update(
        status=LancamentoComissao.Status.EM_FECHAMENTO
    )

    FechamentoComissaoEvento.objects.create(
        fechamento=fech,
        tipo_evento=FechamentoComissaoEvento.TipoEvento.REABERTURA,
        status_anterior=FechamentoComissao.Status.FECHADO,
        status_novo=fech.status,
        descricao=f'Reabertura controlada para versão v{fech.versao_fechamento}.',
        motivo=motivo_limpo,
        dados_json={
            'versao_anterior': fech.versao_fechamento - 1,
            'versao_nova': fech.versao_fechamento,
            'snapshot_anterior': snapshot_anterior,
        },
        ator=ator,
    )
    auditar_fechamento_comissao(
        usuario=usuario,
        fechamento=fech,
        operacao='update',
        estado_anterior=antes,
        acao='reabrir_fechamento',
        anexos={'versao_fechamento': fech.versao_fechamento},
    )
    return fech


@transaction.atomic
def cancelar_fechamento_comissao(
    *, fechamento: FechamentoComissao, motivo: str, usuario=None
) -> FechamentoComissao:
    motivo_limpo = (motivo or '').strip()
    if not motivo_limpo:
        raise FechamentoComissaoError('Informe o motivo obrigatório para cancelar o fechamento.')

    fech = FechamentoComissao.objects.select_for_update().get(pk=fechamento.pk)
    if fech.status in (FechamentoComissao.Status.FECHADO, FechamentoComissao.Status.CANCELADO):
        raise FechamentoComissaoError(
            'Fechamentos já congelados (use Reabrir antes) ou já cancelados não podem ser cancelados.'
        )

    antes = snapshot_fechamento_comissao(fech)
    st_ant = fech.status
    ator = _ator(usuario)

    itens_ativos = list(fech.itens.filter(ativo=True))
    lanc_ids = [it.lancamento_id for it in itens_ativos]
    fech.itens.filter(ativo=True).update(ativo=False)
    LancamentoComissao.objects.filter(pk__in=lanc_ids).update(
        status=LancamentoComissao.Status.APURADO
    )

    fech.status = FechamentoComissao.Status.CANCELADO
    fech.atualizado_por = ator
    fech.save(update_fields=['status', 'atualizado_por', 'atualizado_em'])
    _recalcular_totais_fechamento(fech)

    FechamentoComissaoEvento.objects.create(
        fechamento=fech,
        tipo_evento=FechamentoComissaoEvento.TipoEvento.CANCELAMENTO,
        status_anterior=st_ant,
        status_novo=fech.status,
        descricao=f'Fechamento cancelado e {len(lanc_ids)} lançamento(s) liberado(s).',
        motivo=motivo_limpo,
        dados_json={'lancamentos_liberados': len(lanc_ids)},
        ator=ator,
    )
    auditar_fechamento_comissao(
        usuario=usuario,
        fechamento=fech,
        operacao='update',
        estado_anterior=antes,
        acao='cancelar_fechamento',
    )
    return fech
