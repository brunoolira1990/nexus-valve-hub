"""Serviços determinísticos de resolução por vigência (Etapa 1 — Reforma Tributária 2027+).

Nenhuma alíquota, fator de transição ou redução é fixada em código: tudo é resolvido
exclusivamente a partir das tabelas versionadas em banco na `data_referencia`.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from django.db.models import F, Q
from django.utils import timezone

from apps.comercial.pricing import normalize_ncm
from apps.regras_fiscais.models import (
    AliquotaIbsCbsVigencia,
    AliquotaIcmsUF,
    AliquotaImpostoSeletivoVigencia,
    CalendarioTransicaoReforma,
    CatalogoClassificacaoTributaria,
    CatalogoCstIbsCbs,
    RegraFiscalEntrada,
    RegraFiscalSaida,
    RegraReformaTributaria,
)
from apps.regras_fiscais.reforma_tributaria_config import normalizar_reforma_tributaria


def _norm_uf(uf: str | None) -> str:
    return (uf or '').strip().upper()[:2]


def _norm_ibge(cod: str | None) -> str:
    return ''.join(ch for ch in str(cod or '') if ch.isdigit())[:7]


def _q_vigente(data_ref: date) -> Q:
    return (Q(vigencia_inicio__isnull=True) | Q(vigencia_inicio__lte=data_ref)) & (
        Q(vigencia_fim__isnull=True) | Q(vigencia_fim__gte=data_ref)
    )


def resolver_aliquota_icms_uf_vigente(
    uf: str,
    data_referencia: date | None = None,
) -> AliquotaIcmsUF | None:
    """
    Resolve a `AliquotaIcmsUF` ativa vigente para a UF na data de referência.

    Prioridade:
    1. Linha datada (`vigencia_inicio <= data_ref <= vigencia_fim`), mais recente primeiro.
    2. Fallback para linha base (`vigencia_inicio IS NULL`) caso nenhuma linha datada cubra a data.
    """
    uf_norm = _norm_uf(uf)
    if len(uf_norm) != 2:
        return None
    ref = data_referencia or timezone.localdate()
    return (
        AliquotaIcmsUF.objects.filter(uf=uf_norm, ativo=True)
        .filter(_q_vigente(ref))
        .order_by(F('vigencia_inicio').desc(nulls_last=True), '-id')
        .first()
    )


def resolver_cst_ibs_cbs_vigente(
    codigo: str,
    data_referencia: date | None = None,
) -> CatalogoCstIbsCbs | None:
    cod = (codigo or '').strip()
    if not cod:
        return None
    ref = data_referencia or timezone.localdate()
    return (
        CatalogoCstIbsCbs.objects.filter(codigo=cod, ativo=True)
        .filter(_q_vigente(ref))
        .order_by('-vigencia_inicio', '-id')
        .first()
    )


def resolver_classificacao_tributaria_vigente(
    codigo: str,
    data_referencia: date | None = None,
) -> CatalogoClassificacaoTributaria | None:
    cod = (codigo or '').strip()
    if not cod:
        return None
    ref = data_referencia or timezone.localdate()
    return (
        CatalogoClassificacaoTributaria.objects.select_related('cst')
        .filter(codigo=cod, ativo=True, cst__ativo=True)
        .filter(_q_vigente(ref))
        .order_by('-vigencia_inicio', '-id')
        .first()
    )


def resolver_calendario_transicao_vigente(
    data_referencia: date | None = None,
    *,
    empresa_id: int | None = None,
) -> CalendarioTransicaoReforma | None:
    """
    Resolve o `CalendarioTransicaoReforma` vigente na data.
    Prioriza o calendário específico da empresa (quando cadastrado) sobre o nacional (`empresa=None`).
    """
    ref = data_referencia or timezone.localdate()
    base_qs = CalendarioTransicaoReforma.objects.filter(ativo=True).filter(_q_vigente(ref))
    if empresa_id:
        especifico = base_qs.filter(empresa_id=empresa_id).order_by('-vigencia_inicio', '-id').first()
        if especifico is not None:
            return especifico
    return base_qs.filter(empresa__isnull=True).order_by('-vigencia_inicio', '-id').first()


def resolver_aliquotas_ibs_cbs_vigentes(
    data_referencia: date | None = None,
    *,
    uf_destino: str = '',
    codigo_municipio_destino_ibge: str = '',
) -> dict[str, AliquotaIbsCbsVigencia | None]:
    """Resolve separadamente as alíquotas de referência CBS (BR), IBS UF e IBS Municipal vigentes."""
    ref = data_referencia or timezone.localdate()
    uf = _norm_uf(uf_destino)
    ibge = _norm_ibge(codigo_municipio_destino_ibge)

    base = AliquotaIbsCbsVigencia.objects.filter(ativo=True).filter(_q_vigente(ref))

    cbs = (
        base.filter(tributo=AliquotaIbsCbsVigencia.Tributo.CBS)
        .order_by('-vigencia_inicio', '-id')
        .first()
    )
    ibs_uf = None
    if len(uf) == 2:
        ibs_uf = (
            base.filter(tributo=AliquotaIbsCbsVigencia.Tributo.IBS_UF, uf=uf)
            .order_by('-vigencia_inicio', '-id')
            .first()
        )
    ibs_mun = None
    if len(ibge) == 7:
        qs_mun = base.filter(
            tributo=AliquotaIbsCbsVigencia.Tributo.IBS_MUNICIPAL,
            codigo_municipio_ibge=ibge,
        )
        if len(uf) == 2:
            qs_mun = qs_mun.filter(uf=uf)
        ibs_mun = qs_mun.order_by('-vigencia_inicio', '-id').first()

    return {
        'cbs': cbs,
        'ibs_uf': ibs_uf,
        'ibs_municipal': ibs_mun,
    }


def resolver_aliquota_is_vigente(
    data_referencia: date | None = None,
    *,
    produto_id: int | None = None,
    ncm: str = '',
) -> AliquotaImpostoSeletivoVigencia | None:
    """Resolve `AliquotaImpostoSeletivoVigencia` por especificidade: PRODUTO > NCM > NCM_PREFIXO > GERAL."""
    ref = data_referencia or timezone.localdate()
    ncm_norm = normalize_ncm(ncm)
    candidatas = list(
        AliquotaImpostoSeletivoVigencia.objects.filter(ativo=True)
        .filter(_q_vigente(ref))
        .order_by('-vigencia_inicio', '-id')
    )
    melhor: tuple[int, AliquotaImpostoSeletivoVigencia] | None = None

    for item in candidatas:
        score: int | None = None
        if item.tipo_escopo == AliquotaImpostoSeletivoVigencia.TipoEscopo.PRODUTO:
            if produto_id and item.produto_id == produto_id:
                score = 1000
        elif item.tipo_escopo == AliquotaImpostoSeletivoVigencia.TipoEscopo.NCM:
            if ncm_norm and normalize_ncm(item.ncm) == ncm_norm:
                score = 500
        elif item.tipo_escopo == AliquotaImpostoSeletivoVigencia.TipoEscopo.NCM_PREFIXO:
            pref = normalize_ncm(item.ncm)
            if ncm_norm and pref and ncm_norm.startswith(pref):
                score = 300 + len(pref)
        elif item.tipo_escopo == AliquotaImpostoSeletivoVigencia.TipoEscopo.GERAL:
            score = 10

        if score is not None and (melhor is None or score > melhor[0]):
            melhor = (score, item)

    return melhor[1] if melhor else None


def projetar_regra_reforma_para_json_compat(
    regra: RegraReformaTributaria,
    *,
    data_referencia: date | None = None,
    uf_destino: str = '',
    codigo_municipio_destino_ibge: str = '',
) -> dict[str, Any]:
    """
    Projeta uma `RegraReformaTributaria` estruturada para o formato de chaves compatível com
    `reforma_tributaria_config.REFORMA_TRIBUTARIA_KEYS`, resolvendo alíquotas vigentes quando
    não houver override explícito na regra.
    """
    ref = data_referencia or timezone.localdate()
    uf = _norm_uf(uf_destino or regra.uf_destino)
    ibge = _norm_ibge(codigo_municipio_destino_ibge or regra.codigo_municipio_destino_ibge)
    aliq_ref = resolver_aliquotas_ibs_cbs_vigentes(
        ref,
        uf_destino=uf,
        codigo_municipio_destino_ibge=ibge,
    )

    ali_cbs = (
        regra.aliquota_cbs_override
        if regra.aliquota_cbs_override is not None
        else (aliq_ref['cbs'].aliquota if aliq_ref['cbs'] else None)
    )
    ali_ibs_uf = (
        regra.aliquota_ibs_uf_override
        if regra.aliquota_ibs_uf_override is not None
        else (aliq_ref['ibs_uf'].aliquota if aliq_ref['ibs_uf'] else None)
    )
    ali_ibs_mun = (
        regra.aliquota_ibs_municipal_override
        if regra.aliquota_ibs_municipal_override is not None
        else (aliq_ref['ibs_municipal'].aliquota if aliq_ref['ibs_municipal'] else None)
    )

    red_cbs = (
        regra.reducao_cbs_override
        if regra.reducao_cbs_override is not None
        else (
            regra.classificacao_tributaria.percentual_reducao_cbs
            if regra.classificacao_tributaria_id
            else None
        )
    )
    red_ibs = (
        regra.reducao_ibs_override
        if regra.reducao_ibs_override is not None
        else (
            regra.classificacao_tributaria.percentual_reducao_ibs
            if regra.classificacao_tributaria_id
            else None
        )
    )

    bruto: dict[str, Any] = {
        'cst_ibs_cbs': regra.cst.codigo,
        'classificacao_tributaria': (
            regra.classificacao_tributaria.codigo if regra.classificacao_tributaria_id else ''
        ),
        'aliquota_cbs': ali_cbs,
        'aliquota_ibs_estadual': ali_ibs_uf,
        'aliquota_ibs_municipal': ali_ibs_mun,
        'reducao_cbs': red_cbs,
        'reducao_ibs': red_ibs,
        'diferimento_cbs': regra.diferimento_cbs,
        'diferimento_ibs': regra.diferimento_ibs,
        'credito_presumido_cbs': regra.credito_presumido_cbs,
        'credito_presumido_ibs': regra.credito_presumido_ibs,
        'modo_base_ibs_cbs': regra.modo_base_ibs_cbs,
        'deduzir_icms_base_ibs_cbs': regra.deduzir_icms_base,
        'deduzir_pis_base_ibs_cbs': regra.deduzir_pis_base,
        'deduzir_cofins_base_ibs_cbs': regra.deduzir_cofins_base,
        'deduzir_ipi_base_ibs_cbs': regra.deduzir_ipi_base,
        'deduzir_iss_base_ibs_cbs': regra.deduzir_iss_base,
        'fonte_regra_base_ibs_cbs': regra.fonte_regra_base,
        'observacoes': regra.observacoes,
    }
    return normalizar_reforma_tributaria(bruto) or {}


def resolver_regra_reforma_vigente(
    *,
    data_referencia: date | None = None,
    direcao: str = RegraReformaTributaria.Direcao.SAIDA,
    empresa_id: int | None = None,
    regra_saida: RegraFiscalSaida | None = None,
    regra_entrada: RegraFiscalEntrada | None = None,
    produto_id: int | None = None,
    ncm: str = '',
    uf_origem: str = '',
    uf_destino: str = '',
    codigo_municipio_destino_ibge: str = '',
    regime_tributario: str = '',
    tipo_operacao: str = '',
) -> dict[str, Any]:
    """
    Resolve a `RegraReformaTributaria` estruturada vigente por data + especificidade,
    com fallback retrocompatível para o campo `reforma_tributaria` (`JSONField`) legado.
    """
    ref = data_referencia or timezone.localdate()
    ncm_norm = normalize_ncm(ncm)
    ufo = _norm_uf(uf_origem)
    ufd = _norm_uf(uf_destino)
    ibge = _norm_ibge(codigo_municipio_destino_ibge)
    reg_trib = (regime_tributario or '').strip().lower()
    tp_op = (tipo_operacao or '').strip().upper()

    qs = (
        RegraReformaTributaria.objects.select_related(
            'cst',
            'classificacao_tributaria',
            'aliquota_is',
        )
        .filter(
            ativo=True,
            direcao__in=(direcao, RegraReformaTributaria.Direcao.AMBAS),
        )
        .filter(_q_vigente(ref))
    )
    if empresa_id:
        qs = qs.filter(Q(empresa_id=empresa_id) | Q(empresa__isnull=True))
    else:
        qs = qs.filter(empresa__isnull=True)

    melhor: tuple[tuple[int, int, int], RegraReformaTributaria] | None = None
    for r in qs:
        # Se vinculada a uma regra específica de saída/entrada, só casa quando for essa regra
        if r.regra_saida_id and (regra_saida is None or r.regra_saida_id != regra_saida.pk):
            continue
        if r.regra_entrada_id and (regra_entrada is None or r.regra_entrada_id != regra_entrada.pk):
            continue
        if r.uf_origem and _norm_uf(r.uf_origem) != ufo:
            continue
        if r.uf_destino and _norm_uf(r.uf_destino) != ufd:
            continue
        if r.codigo_municipio_destino_ibge and _norm_ibge(r.codigo_municipio_destino_ibge) != ibge:
            continue
        if r.regime_tributario and r.regime_tributario.strip().lower() != reg_trib:
            continue
        if r.tipo_operacao and r.tipo_operacao.strip().upper() != tp_op:
            continue

        score = 0
        if r.tipo_escopo == RegraReformaTributaria.TipoEscopo.PRODUTO:
            if not produto_id or r.produto_id != produto_id:
                continue
            score += 1000
        elif r.tipo_escopo == RegraReformaTributaria.TipoEscopo.NCM:
            if not ncm_norm or normalize_ncm(r.ncm) != ncm_norm:
                continue
            score += 500
        elif r.tipo_escopo == RegraReformaTributaria.TipoEscopo.NCM_PREFIXO:
            pref = normalize_ncm(r.ncm)
            if not ncm_norm or not pref or not ncm_norm.startswith(pref):
                continue
            score += 300 + len(pref)
        else:
            score += 10

        if r.regra_saida_id or r.regra_entrada_id:
            score += 400
        if r.empresa_id:
            score += 150
        if r.codigo_municipio_destino_ibge:
            score += 120
        if r.uf_destino:
            score += 80
        if r.uf_origem:
            score += 60
        if r.regime_tributario:
            score += 50
        if r.tipo_operacao:
            score += 40

        chave = (score, r.prioridade, -r.pk)
        if melhor is None or chave > melhor[0]:
            melhor = (chave, r)

    calendario = resolver_calendario_transicao_vigente(ref, empresa_id=empresa_id)
    if melhor is not None:
        regra_vencedora = melhor[1]
        is_vig = regra_vencedora.aliquota_is or resolver_aliquota_is_vigente(
            ref,
            produto_id=produto_id,
            ncm=ncm_norm,
        )
        return {
            'origem': 'ESTRUTURADA',
            'data_referencia': ref.isoformat(),
            'regra_reforma_id': regra_vencedora.pk,
            'regra_reforma_nome': regra_vencedora.nome,
            'score': melhor[0][0],
            'calendario_transicao_id': calendario.pk if calendario else None,
            'calendario_transicao_fase': calendario.fase if calendario else '',
            'aliquota_is_id': is_vig.pk if is_vig else None,
            'reforma_json_compat': projetar_regra_reforma_para_json_compat(
                regra_vencedora,
                data_referencia=ref,
                uf_destino=ufd,
                codigo_municipio_destino_ibge=ibge,
            ),
        }

    # Fallback 100% retrocompatível com o JSONField legado na regra de saída/entrada
    legado = None
    if regra_saida is not None and regra_saida.reforma_tributaria:
        legado = normalizar_reforma_tributaria(regra_saida.reforma_tributaria)
    elif regra_entrada is not None and regra_entrada.reforma_tributaria:
        legado = normalizar_reforma_tributaria(regra_entrada.reforma_tributaria)

    if legado:
        return {
            'origem': 'JSON_LEGADO',
            'data_referencia': ref.isoformat(),
            'regra_reforma_id': None,
            'regra_reforma_nome': '',
            'score': 0,
            'calendario_transicao_id': calendario.pk if calendario else None,
            'calendario_transicao_fase': calendario.fase if calendario else '',
            'aliquota_is_id': None,
            'reforma_json_compat': legado,
        }

    return {
        'origem': 'NAO_ENCONTRADA',
        'data_referencia': ref.isoformat(),
        'regra_reforma_id': None,
        'regra_reforma_nome': '',
        'score': 0,
        'calendario_transicao_id': calendario.pk if calendario else None,
        'calendario_transicao_fase': calendario.fase if calendario else '',
        'aliquota_is_id': None,
        'reforma_json_compat': {},
    }
