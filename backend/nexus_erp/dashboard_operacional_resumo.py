"""Agregações leves para pendências operacionais no BI (Qualidade e Estoque)."""

from __future__ import annotations

from decimal import Decimal

from django.db.models import Q, Sum

from apps.corridas.models import Corrida
from apps.fiscal.models import EstoqueCorrida
from apps.produtos.models import Produto, q_produto_sem_ncm_efetivo
from apps.qualidade.models import CertificadoFornecedorEntrada, CertificadoQualidade, ItemCertificadoQualidade
from apps.qualidade.rastreabilidade_cq import (
    avaliar_rastreabilidade_item_certificado_qualidade,
    montar_resumo_rastreabilidade_certificado,
)


def _escopo(qs, empresas_ids, campo='empresa', *, sem_empresa_eh_padrao=False):
    if empresas_ids is None:
        return qs
    if sem_empresa_eh_padrao:
        from apps.core.empresa_escopo import empresa_padrao_pk

        padrao = empresa_padrao_pk()
        if padrao is not None and padrao in tuple(empresas_ids):
            return qs.filter(Q(**{f'{campo}_id__in': tuple(empresas_ids)}) | Q(**{f'{campo}__isnull': True}))
    return qs.filter(**{f'{campo}_id__in': tuple(empresas_ids)})


def resumo_pendencias_qualidade(empresas_ids=None) -> dict[str, int]:
    cq_rascunho = _escopo(CertificadoQualidade.objects.filter(status=CertificadoQualidade.Status.RASCUNHO), empresas_ids).count()
    cf_rascunho = _escopo(CertificadoFornecedorEntrada.objects.filter(
        status=CertificadoFornecedorEntrada.Status.RASCUNHO,
    ), empresas_ids, 'empresa_destinataria').count()
    cf_registrados = _escopo(CertificadoFornecedorEntrada.objects.filter(
        status=CertificadoFornecedorEntrada.Status.REGISTRADO,
    ), empresas_ids, 'empresa_destinataria').count()
    corridas = _escopo(Corrida.objects.all(), empresas_ids).count()

    cq_rastreabilidade_pendente = 0
    for cq in (
        _escopo(CertificadoQualidade.objects.filter(status=CertificadoQualidade.Status.RASCUNHO), empresas_ids)
        .prefetch_related('itens')
        .order_by('-criado_em')[:200]
    ):
        itens = [item for item in cq.itens.all() if item.incluir_no_certificado]
        if not itens:
            continue
        resumo = montar_resumo_rastreabilidade_certificado(itens)
        if resumo['pendentes'] > 0:
            cq_rastreabilidade_pendente += 1

    itens_rastreabilidade_pendente = 0
    for item in (
        _escopo(ItemCertificadoQualidade.objects.filter(
            certificado__status=CertificadoQualidade.Status.RASCUNHO,
            incluir_no_certificado=True,
        ), empresas_ids, 'certificado__empresa')
        .select_related('certificado')
        .order_by('-id')[:500]
    ):
        if avaliar_rastreabilidade_item_certificado_qualidade(item)['status'] == 'PENDENTE':
            itens_rastreabilidade_pendente += 1

    return {
        'cq_emitidos': _escopo(CertificadoQualidade.objects.filter(status=CertificadoQualidade.Status.EMITIDO), empresas_ids).count(),
        'cq_rascunho': cq_rascunho,
        'cq_rastreabilidade_pendente': cq_rastreabilidade_pendente,
        'itens_rastreabilidade_pendente': itens_rastreabilidade_pendente,
        'cf_rascunho': cf_rascunho,
        'cf_registrados': cf_registrados,
        'corridas': corridas,
        'pendencias_total': cq_rascunho + cf_rascunho + cq_rastreabilidade_pendente,
    }


def resumo_pendencias_produto_estoque(empresas_ids=None) -> dict[str, int]:
    saldo_map = {
        row['produto_id']: Decimal(str(row['total'] or 0))
        for row in _escopo(EstoqueCorrida.objects.all(), empresas_ids, sem_empresa_eh_padrao=True).values('produto_id').annotate(total=Sum('saldo'))
    }
    produtos_com_saldo = {pid for pid, saldo in saldo_map.items() if saldo > Decimal('0')}
    produtos_com_corrida = set(_escopo(Corrida.objects.all(), empresas_ids).values_list('produto_id', flat=True))
    produtos_sem_corrida = Produto.objects.exclude(pk__in=produtos_com_corrida).count()
    sem_corrida_com_saldo = len(produtos_com_saldo - produtos_com_corrida)

    sem_ncm_qs = Produto.objects.filter(q_produto_sem_ncm_efetivo())
    sem_ncm = sem_ncm_qs.count()
    sem_ncm_com_saldo = sem_ncm_qs.filter(pk__in=produtos_com_saldo).count()

    return {
        'produtos_sem_corrida': produtos_sem_corrida,
        'sem_corrida_com_saldo': sem_corrida_com_saldo,
        'sem_ncm_com_saldo': sem_ncm_com_saldo,
        'sem_ncm': sem_ncm,
        'produtos_com_saldo': len(produtos_com_saldo),
    }
