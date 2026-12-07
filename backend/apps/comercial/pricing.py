"""Formação de preço da proposta comercial (regra validada: divisor fixo 0,60)."""
from __future__ import annotations

from decimal import Decimal
from typing import Optional, Tuple

from apps.regras_fiscais.models import RegraFiscal

PRECO_BASE_DIVISOR = Decimal('0.60')


def normalize_ncm(ncm: str) -> str:
    return ''.join(c for c in (ncm or '') if c.isdigit())


def ncm_fiscal_valido(ncm: str) -> bool:
    """NCM brasileiro: ao menos 8 dígitos após normalização."""
    return len(normalize_ncm(ncm)) >= 8


def find_regra_fiscal_saida_com_fallback(
    ncm: str,
    uf_origem: str,
    uf_destino: str,
    operacao: str = 'Saída',
    **kwargs,
):
    """Delega ao motor de saída (cenário + fallback legado conforme settings)."""
    from apps.regras_fiscais.saida_fiscal import find_regra_fiscal_saida_com_fallback as _buscar

    return _buscar(ncm, uf_origem, uf_destino, operacao, **kwargs)


def find_regra_fiscal(
    ncm: str,
    uf_origem: str,
    uf_destino: str,
    operacao: str,
) -> Optional[RegraFiscal]:
    uo = (uf_origem or '').strip().upper()[:2]
    ud = (uf_destino or '').strip().upper()[:2]
    op = (operacao or '').strip()
    target = normalize_ncm(ncm)
    if not target or len(uo) != 2 or len(ud) != 2 or not op:
        return None
    qs = RegraFiscal.objects.filter(uf_origem=uo, uf_destino=ud, operacao=op)
    for r in qs.only('id', 'ncm', 'uf_origem', 'uf_destino', 'operacao', 'aliquota_icms', 'aliquota_pis', 'aliquota_cofins', 'aliquota_ipi'):
        if normalize_ncm(r.ncm) == target:
            return r
    return None


def float_to_dec(v) -> Decimal:
    if v is None:
        return Decimal('0')
    return Decimal(str(v))


def compute_ipi_entrada_valor(custo_produto: Decimal, ipi_entrada_percentual: Decimal, ipi_custo_legacy: Decimal) -> Decimal:
    if ipi_entrada_percentual and ipi_entrada_percentual > 0:
        return (custo_produto * (ipi_entrada_percentual / Decimal('100'))).quantize(Decimal('0.01'))
    return ipi_custo_legacy.quantize(Decimal('0.01'))


def compute_custo_carregado(
    custo_produto: Decimal,
    ipi_entrada_valor: Decimal,
    st_valor: Decimal,
    frete_entrada: Decimal,
    despesas_entrada: Decimal,
    outros_entrada: Decimal,
) -> Decimal:
    return (custo_produto + ipi_entrada_valor + st_valor + frete_entrada + despesas_entrada + outros_entrada).quantize(
        Decimal('0.01')
    )


def compute_preco_base(custo_carregado: Decimal) -> Decimal:
    if PRECO_BASE_DIVISOR <= 0:
        return Decimal('0')
    return (custo_carregado / PRECO_BASE_DIVISOR).quantize(Decimal('0.01'))


def percentual_saida_total(
    icms: Decimal,
    pis: Decimal,
    cofins: Decimal,
    ipi_saida: Decimal,
    irpj: Decimal,
    csll: Decimal,
    comissao: Decimal,
) -> Decimal:
    return (icms + pis + cofins + ipi_saida + irpj + csll + comissao).quantize(Decimal('0.01'))


def compute_valor_carga_saida(preco_ref: Decimal, percentual_saida: Decimal) -> Decimal:
    if preco_ref <= 0:
        return Decimal('0')
    return (preco_ref * (percentual_saida / Decimal('100'))).quantize(Decimal('0.01'))


def compute_lucro_margem(
    preco_ref: Decimal,
    custo_carregado: Decimal,
    valor_carga_saida: Decimal,
    frete_saida: Decimal,
    outras_despesas_saida: Decimal,
) -> Tuple[Decimal, Decimal]:
    lucro = (preco_ref - custo_carregado - valor_carga_saida - frete_saida - outras_despesas_saida).quantize(Decimal('0.01'))
    margem = Decimal('0')
    if preco_ref > 0:
        margem = ((lucro / preco_ref) * Decimal('100')).quantize(Decimal('0.01'))
    return lucro, margem


def simular_comparativo_reforma_precificacao(
    *,
    preco_referencia: Decimal,
    custo_carregado: Decimal,
    ncm: str,
    uf_origem: str,
    uf_destino: str,
    datas_comparacao: list,
    quantidade: Decimal = Decimal('1'),
    produto_id: int | None = None,
    empresa_id: int | None = None,
    cenario_id: int | None = None,
    regime_emitente: str = '',
    regime_destinatario: str = '',
    municipio_destino_ibge: str = '',
    destinatario_contribuinte: str = '',
    consumidor_final: bool | None = None,
    irpj: Decimal = Decimal('0'),
    csll: Decimal = Decimal('0'),
    comissao: Decimal = Decimal('0'),
    frete_saida: Decimal = Decimal('0'),
    outras_despesas_saida: Decimal = Decimal('0'),
) -> dict:
    """
    Simulação opt-in (100% read-only) comparando carga tributária e margem da proposta
    nas datas/anos informados usando o Motor Dual-Tax parametrizado em banco.

    NÃO altera a formação de preço vigente de 2026 (`compute_preco_base` / `compute_lucro_margem`).
    """
    from datetime import date
    from apps.regras_fiscais.motor_dual_tax import (
        ContextoOperacaoDualTax,
        ItemOperacaoDualTax,
        simular_operacao_dual_tax_multi_ano,
    )

    datas_norm: list[date] = [
        d if isinstance(d, date) else date.fromisoformat(str(d)[:10])
        for d in datas_comparacao
    ]
    if not datas_norm:
        raise ValueError('Informe ao menos uma data para simulação comparativa.')

    preco_dec = float_to_dec(preco_referencia)
    custo_dec = float_to_dec(custo_carregado)
    qtd_dec = float_to_dec(quantidade) or Decimal('1')
    valor_total_item = (preco_dec * qtd_dec).quantize(Decimal('0.01'))
    custo_total_item = (custo_dec * qtd_dec).quantize(Decimal('0.01'))
    frete_dec = float_to_dec(frete_saida)
    outras_dec = float_to_dec(outras_despesas_saida)
    pct_nao_indiretos = (
        float_to_dec(irpj) + float_to_dec(csll) + float_to_dec(comissao)
    ).quantize(Decimal('0.01'))
    valor_nao_indiretos = compute_valor_carga_saida(valor_total_item, pct_nao_indiretos)

    ctx = ContextoOperacaoDualTax(
        data_operacao=datas_norm[0],
        direcao='SAIDA',
        empresa_id=empresa_id,
        cenario_id=cenario_id,
        regime_emitente=regime_emitente,
        regime_destinatario=regime_destinatario,
        uf_origem=uf_origem,
        uf_destino=uf_destino,
        municipio_destino_ibge=municipio_destino_ibge,
        destinatario_contribuinte=destinatario_contribuinte,
        consumidor_final=consumidor_final,
        tipo_operacao='VENDA',
        itens=[
            ItemOperacaoDualTax(
                referencia='PROPOSTA-ITEM',
                produto_id=produto_id,
                ncm=ncm,
                quantidade=qtd_dec,
                valor_produtos=valor_total_item,
            )
        ],
    )
    sim = simular_operacao_dual_tax_multi_ano(
        base_contexto=ctx,
        datas_comparacao=datas_norm,
    )

    cenarios_margem: list[dict] = []
    for row in sim['comparativo_resumo']:
        carga_indireta = Decimal(str(row['carga_tributaria_efetiva']))
        carga_total_saida = (carga_indireta + valor_nao_indiretos).quantize(Decimal('0.01'))
        lucro, margem = compute_lucro_margem(
            valor_total_item,
            custo_total_item,
            carga_total_saida,
            frete_dec,
            outras_dec,
        )
        cenarios_margem.append(
            {
                'data_operacao': row['data_operacao'],
                'ano': row['ano'],
                'calendario_fase': row['calendario_fase'],
                'valor_operacao': f'{valor_total_item:.2f}',
                'custo_carregado_total': f'{custo_total_item:.2f}',
                'carga_tributos_indiretos': f'{carga_indireta:.2f}',
                'carga_tributos_atuais': row['total_tributos_atuais'],
                'carga_tributos_reforma_efetivo': row['total_tributos_reforma_efetivo'],
                'carga_irpj_csll_comissao': f'{valor_nao_indiretos:.2f}',
                'carga_saida_total': f'{carga_total_saida:.2f}',
                'lucro_estimado': f'{lucro:.2f}',
                'margem_estimada_percentual': f'{margem:.2f}',
                'delta_carga_indireta_vs_base': row['delta_carga_vs_primeira_data'],
            }
        )

    return {
        'modo': sim['modo'],
        'formacao_preco_vigente_alterada': False,
        'cenarios': cenarios_margem,
        'simulacao_detalhada': sim,
    }

