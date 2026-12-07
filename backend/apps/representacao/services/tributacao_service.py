"""Serviço de parametrização tributária por vigência e cálculo para serviços de representação.

Totalmente segregado de `apps.regras_fiscais` e `apps.apuracao_fiscal`.
Zero alíquotas ou limites mínimos fixados no código.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from django.db.models import Q

from apps.representacao.models import ParametroTributarioRepresentacao

CENTAVO = Decimal('0.01')
CEM = Decimal('100')
ZERO = Decimal('0.00')


class TributacaoRepresentacaoError(ValueError):
    """Erro de regra tributária no módulo de Representação Comercial."""


def _q2(val: Decimal | None) -> Decimal:
    return (val or ZERO).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def _pct(base: Decimal, aliquota: Decimal | None) -> Decimal:
    if aliquota is None or aliquota <= ZERO or base <= ZERO:
        return ZERO
    return _q2(base * (aliquota / CEM))


def resolver_parametro_tributario(
    *,
    empresa_id: int,
    data_referencia: date,
    representada_id: int | None = None,
) -> ParametroTributarioRepresentacao | None:
    """
    Resolve deterministicamente o parâmetro tributário vigente na `data_referencia`.
    Prioridade:
      1) Parâmetro ativo específico para `(empresa_id, representada_id)`.
      2) Parâmetro ativo geral da empresa `(empresa_id, representada=None)`.
    """
    base_qs = ParametroTributarioRepresentacao.objects.filter(
        empresa_id=empresa_id,
        ativo=True,
        vigencia_inicio__lte=data_referencia,
    ).filter(Q(vigencia_fim__isnull=True) | Q(vigencia_fim__gte=data_referencia))

    if representada_id is not None:
        especifico = (
            base_qs.filter(representada_id=representada_id)
            .order_by('-vigencia_inicio', '-id')
            .first()
        )
        if especifico is not None:
            return especifico

    return (
        base_qs.filter(representada__isnull=True)
        .order_by('-vigencia_inicio', '-id')
        .first()
    )


def _atingiu_minimo(
    *,
    valor_apurado: Decimal,
    valor_servico: Decimal,
    valor_minimo: Decimal | None,
    criterio: str,
) -> tuple[bool, str]:
    if valor_minimo is None or valor_minimo <= ZERO:
        return True, 'sem_limite_minimo_configurado'
    if criterio == ParametroTributarioRepresentacao.CriterioMinimoRetencao.VALOR_SERVICO:
        if valor_servico >= valor_minimo:
            return True, f'valor_servico ({valor_servico}) >= minimo ({valor_minimo})'
        return False, f'dispensada: valor_servico ({valor_servico}) < minimo ({valor_minimo})'
    if valor_apurado >= valor_minimo:
        return True, f'valor_retido ({valor_apurado}) >= minimo ({valor_minimo})'
    return False, f'dispensada: valor_retido ({valor_apurado}) < minimo ({valor_minimo})'


def calcular_tributos_servico_representacao(
    *,
    parametro: ParametroTributarioRepresentacao,
    valor_servicos: Decimal,
    valor_deducoes: Decimal = ZERO,
    iss_retido_override: bool | None = None,
) -> dict[str, Any]:
    """
    Calcula ISS, tributos federais estimados (Lucro Presumido / configurável), retenções
    na fonte com limites mínimos configurados e camada preparatória IBS/CBS para serviços.
    """
    vl_serv = _q2(Decimal(str(valor_servicos)))
    vl_ded = _q2(Decimal(str(valor_deducoes or ZERO)))
    if vl_serv <= ZERO:
        raise TributacaoRepresentacaoError('O valor dos serviços deve ser maior que zero.')
    if vl_ded < ZERO or vl_ded > vl_serv:
        raise TributacaoRepresentacaoError('O valor de deduções deve estar entre 0 e o valor dos serviços.')

    # 1) ISS
    base_iss = _q2(vl_serv - vl_ded)
    aliq_iss = parametro.aliquota_iss or ZERO
    valor_iss = _pct(base_iss, parametro.aliquota_iss)
    iss_retido = parametro.iss_retido_padrao if iss_retido_override is None else bool(iss_retido_override)

    # 2) Tributos federais próprios estimados (ex.: Lucro Presumido — informativos)
    pis_proprio = _pct(vl_serv, parametro.aliquota_pis)
    cofins_proprio = _pct(vl_serv, parametro.aliquota_cofins)
    base_irpj = (
        _pct(vl_serv, parametro.base_presuncao_irpj_percentual)
        if parametro.base_presuncao_irpj_percentual is not None
        else ZERO
    )
    irpj_proprio = _pct(base_irpj, parametro.aliquota_irpj)
    base_csll = (
        _pct(vl_serv, parametro.base_presuncao_csll_percentual)
        if parametro.base_presuncao_csll_percentual is not None
        else ZERO
    )
    csll_proprio = _pct(base_csll, parametro.aliquota_csll)

    # 3) Retenções na fonte (com limites mínimos configuráveis na vigência)
    diagnostico_retencoes: dict[str, Any] = {}

    # 3a) IRRF
    valor_irrf_retido = ZERO
    if parametro.reter_irrf and parametro.aliquota_irrf:
        irrf_bruto = _pct(vl_serv, parametro.aliquota_irrf)
        aplicar, motivo = _atingiu_minimo(
            valor_apurado=irrf_bruto,
            valor_servico=vl_serv,
            valor_minimo=parametro.valor_minimo_retencao_irrf,
            criterio=parametro.criterio_minimo_irrf,
        )
        valor_irrf_retido = irrf_bruto if aplicar else ZERO
        diagnostico_retencoes['irrf'] = {
            'habilitado': True,
            'aliquota': str(parametro.aliquota_irrf),
            'valor_apurado_bruto': str(irrf_bruto),
            'aplicado': aplicar,
            'valor_retido': str(valor_irrf_retido),
            'detalhe': motivo,
        }
    else:
        diagnostico_retencoes['irrf'] = {'habilitado': False, 'valor_retido': '0.00'}

    # 3b) PCC / CSRF (PIS + COFINS + CSLL retidos)
    valor_pis_retido = ZERO
    valor_cofins_retido = ZERO
    valor_csll_retido = ZERO
    if parametro.reter_pcc:
        pis_r_bruto = _pct(vl_serv, parametro.aliquota_pis_retido)
        cofins_r_bruto = _pct(vl_serv, parametro.aliquota_cofins_retido)
        csll_r_bruto = _pct(vl_serv, parametro.aliquota_csll_retido)
        pcc_bruto = _q2(pis_r_bruto + cofins_r_bruto + csll_r_bruto)
        aplicar_pcc, motivo_pcc = _atingiu_minimo(
            valor_apurado=pcc_bruto,
            valor_servico=vl_serv,
            valor_minimo=parametro.valor_minimo_retencao_pcc,
            criterio=parametro.criterio_minimo_pcc,
        )
        if aplicar_pcc:
            valor_pis_retido = pis_r_bruto
            valor_cofins_retido = cofins_r_bruto
            valor_csll_retido = csll_r_bruto
        diagnostico_retencoes['pcc'] = {
            'habilitado': True,
            'pcc_bruto': str(pcc_bruto),
            'aplicado': aplicar_pcc,
            'valor_pis_retido': str(valor_pis_retido),
            'valor_cofins_retido': str(valor_cofins_retido),
            'valor_csll_retido': str(valor_csll_retido),
            'detalhe': motivo_pcc,
        }
    else:
        diagnostico_retencoes['pcc'] = {'habilitado': False, 'pcc_bruto': '0.00'}

    # 3c) INSS
    valor_inss_retido = ZERO
    if parametro.reter_inss and parametro.aliquota_inss_retido:
        inss_bruto = _pct(vl_serv, parametro.aliquota_inss_retido)
        aplicar_inss, motivo_inss = _atingiu_minimo(
            valor_apurado=inss_bruto,
            valor_servico=vl_serv,
            valor_minimo=parametro.valor_minimo_retencao_inss,
            criterio=parametro.criterio_minimo_inss,
        )
        valor_inss_retido = inss_bruto if aplicar_inss else ZERO
        diagnostico_retencoes['inss'] = {
            'habilitado': True,
            'aliquota': str(parametro.aliquota_inss_retido),
            'valor_apurado_bruto': str(inss_bruto),
            'aplicado': aplicar_inss,
            'valor_retido': str(valor_inss_retido),
            'detalhe': motivo_inss,
        }
    else:
        diagnostico_retencoes['inss'] = {'habilitado': False, 'valor_retido': '0.00'}

    # 4) Camada preparatória IBS / CBS para serviços
    valor_ibs_estadual = ZERO
    valor_ibs_municipal = ZERO
    valor_ibs_estimado = ZERO
    valor_cbs_estimado = ZERO
    base_ibs_cbs = ZERO
    if parametro.habilitar_ibs_cbs_servicos:
        red_pct = parametro.reducao_base_ibs_cbs_percentual or ZERO
        fator_red = max(ZERO, Decimal('1') - (red_pct / CEM))
        base_ibs_cbs = _q2(vl_serv * fator_red)
        valor_ibs_estadual = _pct(base_ibs_cbs, parametro.aliquota_ibs_estadual)
        valor_ibs_municipal = _pct(base_ibs_cbs, parametro.aliquota_ibs_municipal)
        valor_ibs_estimado = _q2(valor_ibs_estadual + valor_ibs_municipal)
        valor_cbs_estimado = _pct(base_ibs_cbs, parametro.aliquota_cbs)

    total_retencoes = _q2(
        (valor_iss if iss_retido else ZERO)
        + valor_irrf_retido
        + valor_pis_retido
        + valor_cofins_retido
        + valor_csll_retido
        + valor_inss_retido
    )
    valor_liquido = max(ZERO, _q2(vl_serv - total_retencoes))

    return {
        'parametro_tributario_id': parametro.pk,
        'parametro_descricao': parametro.descricao,
        'regime_tributario': parametro.regime_tributario,
        'classificacao_servico': {
            'codigo_servico_lc116': parametro.codigo_servico_lc116,
            'codigo_tributacao_municipio': parametro.codigo_tributacao_municipio,
            'codigo_cnae': parametro.codigo_cnae,
            'codigo_nbs': parametro.codigo_nbs,
            'municipio_incidencia_ibge': parametro.municipio_incidencia_ibge,
        },
        'valor_servicos': vl_serv,
        'valor_deducoes': vl_ded,
        'base_calculo_iss': base_iss,
        'aliquota_iss': aliq_iss,
        'valor_iss': valor_iss,
        'iss_retido': iss_retido,
        'valor_irrf_retido': valor_irrf_retido,
        'valor_pis_retido': valor_pis_retido,
        'valor_cofins_retido': valor_cofins_retido,
        'valor_csll_retido': valor_csll_retido,
        'valor_inss_retido': valor_inss_retido,
        'total_retencoes': total_retencoes,
        'valor_ibs_estimado': valor_ibs_estimado,
        'valor_cbs_estimado': valor_cbs_estimado,
        'valor_liquido_nfse': valor_liquido,
        'memoria_tributaria': {
            'parametro_id': parametro.pk,
            'vigencia_inicio': parametro.vigencia_inicio.isoformat(),
            'vigencia_fim': parametro.vigencia_fim.isoformat() if parametro.vigencia_fim else None,
            'regime_tributario': parametro.regime_tributario,
            'iss': {
                'base': str(base_iss),
                'aliquota': str(aliq_iss),
                'valor': str(valor_iss),
                'retido': iss_retido,
            },
            'tributos_federais_proprios_estimados': {
                'pis': str(pis_proprio),
                'cofins': str(cofins_proprio),
                'base_presuncao_irpj': str(base_irpj),
                'irpj': str(irpj_proprio),
                'base_presuncao_csll': str(base_csll),
                'csll': str(csll_proprio),
            },
            'retencoes': diagnostico_retencoes,
            'reforma_ibs_cbs': {
                'habilitado': parametro.habilitar_ibs_cbs_servicos,
                'cst': parametro.cst_ibs_cbs_servico,
                'classificacao_tributaria': parametro.classificacao_tributaria_ibs_cbs,
                'base_ibs_cbs': str(base_ibs_cbs),
                'ibs_estadual': str(valor_ibs_estadual),
                'ibs_municipal': str(valor_ibs_municipal),
                'ibs_total': str(valor_ibs_estimado),
                'cbs_total': str(valor_cbs_estimado),
            },
            'resumo': {
                'valor_servicos': str(vl_serv),
                'total_retencoes': str(total_retencoes),
                'valor_liquido_nfse': str(valor_liquido),
            },
        },
    }
