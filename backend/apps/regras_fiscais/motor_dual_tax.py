"""Motor Dual-Tax Unificado e Memória de Cálculo Auditável (Etapa 2 — Reforma Tributária 2027+).

Princípios invioláveis:
1. ZERO alíquotas, fatores de transição, reduções ou valores mínimos fixos em código:
   todos os parâmetros são lidos dos modelos versionados em banco na `data_operacao`.
2. 100% read-only e isolado: não altera NF-e, estoque, compras, apuração fiscal,
   precificação comercial ou financeiro.
3. Rastreabilidade integral: devolve trace de todas as regras avaliadas, descartadas
   (com motivo explícito) e vencedora, além de memória de cálculo detalhada por tributo/item.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from django.db.models import F, Q
from django.utils import timezone

from apps.comercial.pricing import find_regra_fiscal, normalize_ncm
from apps.regras_fiscais.models import (
    AliquotaIbsCbsVigencia,
    AliquotaIcmsUF,
    AliquotaImpostoSeletivoVigencia,
    CalendarioTransicaoReforma,
    CenarioFiscalEntrada,
    CenarioFiscalEntradaEscopo,
    CenarioFiscalSaida,
    CenarioFiscalSaidaEscopo,
    RegraFiscalEntrada,
    RegraFiscalSaida,
    RegraReformaTributaria,
)
from apps.regras_fiscais.reforma_2027_service import (
    resolver_aliquota_icms_uf_vigente,
    resolver_aliquotas_ibs_cbs_vigentes,
)
from apps.regras_fiscais.reforma_tributaria_config import (
    normalizar_percentual_reforma,
    normalizar_reforma_tributaria,
)
from apps.regras_fiscais.vigencia import data_dentro_da_vigencia

ZERO = Decimal('0')
CEM = Decimal('100')
Q2 = Decimal('0.01')
Q4 = Decimal('0.0001')

# Pesos determinísticos de especificidade (espelham saida_fiscal / entrada_fiscal / reforma_2027_service)
SCORE_BASE_GERAL = 10
SCORE_PRODUTO = 1000
SCORE_NCM_EXATO = 500
SCORE_NCM_PREFIXO = 300
SCORE_REGRA_VINCULADA = 400
SCORE_FORNECEDOR = 200
SCORE_CFOP_ORIGEM = 150
SCORE_EMPRESA = 150
SCORE_MUNICIPIO_IBGE = 120
SCORE_TIPO_OPERACAO = 100
SCORE_UF_ORIGEM = 80
SCORE_UF_DESTINO = 80
SCORE_DESTINATARIO = 60
SCORE_REGIME = 50
SCORE_CONSUMIDOR_FINAL = 40


def _d(valor: Any, default: Decimal = ZERO) -> Decimal:
    if valor is None or valor == '':
        return default
    if isinstance(valor, Decimal):
        return valor
    return Decimal(str(valor))


def _q2(valor: Decimal) -> Decimal:
    return valor.quantize(Q2, rounding=ROUND_HALF_UP)


def _q4(valor: Decimal) -> Decimal:
    return valor.quantize(Q4, rounding=ROUND_HALF_UP)


def _fmt2(valor: Decimal) -> str:
    return f'{_q2(valor):.2f}'


def _fmt4(valor: Decimal) -> str:
    return f'{_q4(valor):.4f}'


def _norm_uf(uf: str | None) -> str:
    return (uf or '').strip().upper()[:2]


def _norm_ibge(cod: str | None) -> str:
    return ''.join(ch for ch in str(cod or '') if ch.isdigit())[:7]


def _norm_digits(val: str | None) -> str:
    return ''.join(ch for ch in str(val or '') if ch.isdigit())


def _norm_regime(regime: str | None) -> str:
    return (regime or '').strip().lower()


def _vigencia_dict(inicio: date | None, fim: date | None) -> dict[str, str | None]:
    return {
        'vigencia_inicio': inicio.isoformat() if inicio else None,
        'vigencia_fim': fim.isoformat() if fim else None,
    }


def _regra_tem_vigencia_datada(obj: Any) -> bool:
    return getattr(obj, 'vigencia_inicio', None) is not None or getattr(obj, 'vigencia_fim', None) is not None


@dataclass(frozen=True)
class ItemOperacaoDualTax:
    ncm: str = ''
    produto_id: int | None = None
    referencia: str = ''
    quantidade: Decimal = Decimal('1')
    valor_produtos: Decimal = ZERO
    valor_frete: Decimal = ZERO
    valor_seguro: Decimal = ZERO
    valor_outras_despesas: Decimal = ZERO
    valor_desconto: Decimal = ZERO
    valor_iss: Decimal = ZERO


@dataclass(frozen=True)
class ContextoOperacaoDualTax:
    data_operacao: date
    direcao: str = 'SAIDA'
    empresa_id: int | None = None
    cenario_id: int | None = None
    regime_emitente: str = ''
    regime_destinatario: str = ''
    uf_origem: str = ''
    uf_destino: str = ''
    municipio_destino_ibge: str = ''
    destinatario_contribuinte: str = ''
    consumidor_final: bool | None = None
    tipo_operacao: str = 'VENDA'
    fornecedor_id: int | None = None
    cfop_origem: str = ''
    itens: list[ItemOperacaoDualTax] = field(default_factory=list)


def _selecionar_calendario_com_trace(
    data_op: date,
    empresa_id: int | None,
) -> tuple[CalendarioTransicaoReforma | None, dict[str, Any]]:
    todos = list(CalendarioTransicaoReforma.objects.order_by('-vigencia_inicio', '-id'))
    avaliados: list[dict[str, Any]] = []
    descartados: list[dict[str, Any]] = []
    elegiveis_emp: list[CalendarioTransicaoReforma] = []
    elegiveis_nac: list[CalendarioTransicaoReforma] = []

    for cal in todos:
        entry = {
            'id': cal.pk,
            'nome': cal.nome,
            'fase': cal.fase,
            'empresa_id': cal.empresa_id,
            **_vigencia_dict(cal.vigencia_inicio, cal.vigencia_fim),
            'ativo': cal.ativo,
        }
        avaliados.append(entry)
        if not cal.ativo:
            descartados.append({**entry, 'motivo': 'INATIVO'})
            continue
        if not data_dentro_da_vigencia(data_op, cal.vigencia_inicio, cal.vigencia_fim):
            descartados.append({**entry, 'motivo': 'FORA_DE_VIGENCIA'})
            continue
        if cal.empresa_id is not None:
            if empresa_id and cal.empresa_id == empresa_id:
                elegiveis_emp.append(cal)
            else:
                descartados.append({**entry, 'motivo': 'EMPRESA_DIVERGENTE'})
        else:
            elegiveis_nac.append(cal)

    vencedor: CalendarioTransicaoReforma | None = None
    if elegiveis_emp:
        vencedor = elegiveis_emp[0]
        for outro in elegiveis_emp[1:]:
            descartados.append(
                {
                    'id': outro.pk,
                    'nome': outro.nome,
                    'fase': outro.fase,
                    'empresa_id': outro.empresa_id,
                    **_vigencia_dict(outro.vigencia_inicio, outro.vigencia_fim),
                    'ativo': outro.ativo,
                    'motivo': 'PRETERIDO_POR_VIGENCIA_MAIS_RECENTE',
                },
            )
        for nac in elegiveis_nac:
            descartados.append(
                {
                    'id': nac.pk,
                    'nome': nac.nome,
                    'fase': nac.fase,
                    'empresa_id': None,
                    **_vigencia_dict(nac.vigencia_inicio, nac.vigencia_fim),
                    'ativo': nac.ativo,
                    'motivo': 'PRETERIDO_POR_OVERRIDE_EMPRESA',
                },
            )
    elif elegiveis_nac:
        vencedor = elegiveis_nac[0]
        for outro in elegiveis_nac[1:]:
            descartados.append(
                {
                    'id': outro.pk,
                    'nome': outro.nome,
                    'fase': outro.fase,
                    'empresa_id': None,
                    **_vigencia_dict(outro.vigencia_inicio, outro.vigencia_fim),
                    'ativo': outro.ativo,
                    'motivo': 'PRETERIDO_POR_VIGENCIA_MAIS_RECENTE',
                },
            )

    vencedor_dict = None
    if vencedor is not None:
        vencedor_dict = {
            'id': vencedor.pk,
            'nome': vencedor.nome,
            'fase': vencedor.fase,
            'empresa_id': vencedor.empresa_id,
            **_vigencia_dict(vencedor.vigencia_inicio, vencedor.vigencia_fim),
            'cbs_ativa': vencedor.cbs_ativa,
            'ibs_ativo': vencedor.ibs_ativo,
            'is_ativo': vencedor.is_ativo,
            'compensavel_com_tributos_atuais': vencedor.compensavel_com_tributos_atuais,
            'fatores': {
                'pis_cofins': _fmt4(vencedor.fator_pis_cofins) if vencedor.fator_pis_cofins is not None else None,
                'icms': _fmt4(vencedor.fator_icms) if vencedor.fator_icms is not None else None,
                'iss': _fmt4(vencedor.fator_iss) if vencedor.fator_iss is not None else None,
                'ipi': _fmt4(vencedor.fator_ipi) if vencedor.fator_ipi is not None else None,
                'cbs': _fmt4(vencedor.fator_cbs) if vencedor.fator_cbs is not None else None,
                'ibs_uf': _fmt4(vencedor.fator_ibs_uf) if vencedor.fator_ibs_uf is not None else None,
                'ibs_municipal': (
                    _fmt4(vencedor.fator_ibs_municipal) if vencedor.fator_ibs_municipal is not None else None
                ),
            },
            'fundamento_legal': vencedor.fundamento_legal,
        }

    return vencedor, {
        'total_avaliados': len(avaliados),
        'vencedor': vencedor_dict,
        'descartados': descartados,
    }


def _selecionar_cenario_tradicional_com_trace(
    ctx: ContextoOperacaoDualTax,
) -> tuple[CenarioFiscalSaida | CenarioFiscalEntrada | None, dict[str, Any]]:
    model_cls = CenarioFiscalSaida if ctx.direcao == 'SAIDA' else CenarioFiscalEntrada
    todos = list(model_cls.objects.order_by('-padrao', '-vigencia_inicio', 'id'))
    regime_ctx = _norm_regime(ctx.regime_emitente)

    descartados: list[dict[str, Any]] = []
    elegiveis: list[tuple[tuple[int, int, int, int, int], Any]] = []

    for cen in todos:
        entry = {
            'id': cen.pk,
            'nome': cen.nome,
            'empresa_id': cen.empresa_id,
            'regime_tributario': cen.regime_tributario,
            'padrao': cen.padrao,
            **_vigencia_dict(cen.vigencia_inicio, cen.vigencia_fim),
            'ativo': cen.ativo,
        }
        if ctx.cenario_id is not None and cen.pk != ctx.cenario_id:
            descartados.append({**entry, 'motivo': 'CENARIO_EXPLICITO_DIFERENTE'})
            continue
        if not cen.ativo:
            descartados.append({**entry, 'motivo': 'INATIVO'})
            continue
        if not data_dentro_da_vigencia(ctx.data_operacao, cen.vigencia_inicio, cen.vigencia_fim):
            descartados.append({**entry, 'motivo': 'FORA_DE_VIGENCIA'})
            continue
        if cen.empresa_id is not None and (not ctx.empresa_id or cen.empresa_id != ctx.empresa_id):
            descartados.append({**entry, 'motivo': 'EMPRESA_DIVERGENTE'})
            continue
        reg_cen = _norm_regime(cen.regime_tributario)
        if ctx.cenario_id is None and reg_cen and regime_ctx and reg_cen != regime_ctx:
            descartados.append({**entry, 'motivo': 'REGIME_TRIBUTARIO_DIVERGENTE'})
            continue

        score_emp = 1 if (ctx.empresa_id and cen.empresa_id == ctx.empresa_id) else 0
        score_reg = 1 if (reg_cen and regime_ctx and reg_cen == regime_ctx) else 0
        score_datada = 1 if _regra_tem_vigencia_datada(cen) else 0
        score_padrao = 1 if cen.padrao else 0
        elegiveis.append(((score_emp, score_reg, score_datada, score_padrao, -cen.pk), cen))

    vencedor = None
    if elegiveis:
        elegiveis.sort(key=lambda pair: pair[0], reverse=True)
        vencedor = elegiveis[0][1]
        for _, outro in elegiveis[1:]:
            descartados.append(
                {
                    'id': outro.pk,
                    'nome': outro.nome,
                    'empresa_id': outro.empresa_id,
                    'regime_tributario': outro.regime_tributario,
                    'padrao': outro.padrao,
                    **_vigencia_dict(outro.vigencia_inicio, outro.vigencia_fim),
                    'ativo': outro.ativo,
                    'motivo': 'PRETERIDO_POR_ESPECIFICIDADE_OU_VIGENCIA',
                },
            )

    return vencedor, {
        'total_avaliados': len(todos),
        'vencedor': (
            {
                'id': vencedor.pk,
                'nome': vencedor.nome,
                'empresa_id': vencedor.empresa_id,
                'regime_tributario': vencedor.regime_tributario,
                'padrao': vencedor.padrao,
                **_vigencia_dict(vencedor.vigencia_inicio, vencedor.vigencia_fim),
            }
            if vencedor
            else None
        ),
        'descartados': descartados,
    }


def _selecionar_regra_saida_com_trace(
    ctx: ContextoOperacaoDualTax,
    item: ItemOperacaoDualTax,
    cenario: CenarioFiscalSaida | None,
) -> tuple[RegraFiscalSaida | None, dict[str, Any]]:
    qs = RegraFiscalSaida.objects.select_related('cenario', 'escopo', 'escopo__produto').order_by(
        '-prioridade', 'id'
    )
    if cenario is not None:
        qs = qs.filter(Q(cenario_id=cenario.pk) | Q(cenario__isnull=True))
    regras = list(qs)

    ncm_item = normalize_ncm(item.ncm)
    ufo = _norm_uf(ctx.uf_origem)
    ufd = _norm_uf(ctx.uf_destino)
    dest_ctx = (ctx.destinatario_contribuinte or '').strip().upper()
    tp_ctx = (ctx.tipo_operacao or 'VENDA').strip().upper()

    descartadas: list[dict[str, Any]] = []
    elegiveis: list[tuple[tuple[int, int, int, int], RegraFiscalSaida, list[str]]] = []

    for regra in regras:
        escopo = regra.escopo
        base_entry = {
            'id': regra.pk,
            'nome': str(regra),
            'cenario_id': regra.cenario_id,
            'prioridade': regra.prioridade,
            **_vigencia_dict(regra.vigencia_inicio, regra.vigencia_fim),
            'ativo': regra.ativo,
        }
        if not regra.ativo:
            descartadas.append({**base_entry, 'motivo': 'INATIVA'})
            continue
        if not data_dentro_da_vigencia(ctx.data_operacao, regra.vigencia_inicio, regra.vigencia_fim):
            descartadas.append({**base_entry, 'motivo': 'FORA_DE_VIGENCIA'})
            continue
        if escopo is not None and not escopo.ativo:
            descartadas.append({**base_entry, 'motivo': 'ESCOPO_INATIVO'})
            continue
        if (regra.uf_origem or '').strip() and _norm_uf(regra.uf_origem) != ufo:
            descartadas.append({**base_entry, 'motivo': 'UF_ORIGEM_DIVERGENTE'})
            continue
        if (regra.uf_destino or '').strip() and _norm_uf(regra.uf_destino) != ufd:
            descartadas.append({**base_entry, 'motivo': 'UF_DESTINO_DIVERGENTE'})
            continue
        regra_dest = (regra.destinatario_contribuinte or RegraFiscalSaida.DestinatarioContribuinte.QUALQUER).strip().upper()
        if regra_dest != RegraFiscalSaida.DestinatarioContribuinte.QUALQUER and dest_ctx and regra_dest != dest_ctx:
            descartadas.append({**base_entry, 'motivo': 'DESTINATARIO_CONTRIBUINTE_DIVERGENTE'})
            continue
        if regra.consumidor_final is not None and ctx.consumidor_final is not None and regra.consumidor_final is not ctx.consumidor_final:
            descartadas.append({**base_entry, 'motivo': 'CONSUMIDOR_FINAL_DIVERGENTE'})
            continue
        regra_tp = (regra.tipo_operacao or '').strip().upper()
        if regra_tp and tp_ctx and regra_tp != tp_ctx:
            descartadas.append({**base_entry, 'motivo': 'TIPO_OPERACAO_DIVERGENTE'})
            continue

        score = SCORE_BASE_GERAL
        motivos: list[str] = []
        if escopo is not None:
            if escopo.tipo_escopo == CenarioFiscalSaidaEscopo.TipoEscopo.PRODUTO:
                if not item.produto_id or escopo.produto_id != item.produto_id:
                    descartadas.append({**base_entry, 'motivo': 'ESCOPO_PRODUTO_NAO_CORRESPONDE'})
                    continue
                score = SCORE_PRODUTO
                motivos.append('Produto específico')
            elif escopo.tipo_escopo == CenarioFiscalSaidaEscopo.TipoEscopo.NCM:
                if not ncm_item or normalize_ncm(escopo.ncm) != ncm_item:
                    descartadas.append({**base_entry, 'motivo': 'ESCOPO_NCM_NAO_CORRESPONDE'})
                    continue
                score = SCORE_NCM_EXATO
                motivos.append('NCM exato')
            elif escopo.tipo_escopo == CenarioFiscalSaidaEscopo.TipoEscopo.NCM_PREFIXO:
                pref = normalize_ncm(escopo.ncm)
                if not ncm_item or not pref or not ncm_item.startswith(pref):
                    descartadas.append({**base_entry, 'motivo': 'ESCOPO_NCM_PREFIXO_NAO_CORRESPONDE'})
                    continue
                score = SCORE_NCM_PREFIXO + len(pref)
                motivos.append('NCM prefixo')
            else:
                score = SCORE_BASE_GERAL
                motivos.append('Regra geral')
        else:
            motivos.append('Regra sem escopo explícito')

        if (regra.uf_origem or '').strip():
            score += SCORE_UF_ORIGEM
            motivos.append('UF origem')
        if (regra.uf_destino or '').strip():
            score += SCORE_UF_DESTINO
            motivos.append('UF destino')
        if regra_dest not in ('', RegraFiscalSaida.DestinatarioContribuinte.QUALQUER):
            score += SCORE_DESTINATARIO
            motivos.append('Destinatário')
        if regra_tp:
            score += SCORE_TIPO_OPERACAO
            motivos.append('Tipo operação')
        if regra.consumidor_final is not None and ctx.consumidor_final is not None:
            score += SCORE_CONSUMIDOR_FINAL
            motivos.append('Consumidor final')

        datada = 1 if _regra_tem_vigencia_datada(regra) else 0
        elegiveis.append(((score, regra.prioridade, datada, -regra.pk), regra, motivos))

    vencedora: RegraFiscalSaida | None = None
    vencedora_meta: dict[str, Any] | None = None
    if elegiveis:
        elegiveis.sort(key=lambda x: x[0], reverse=True)
        chave_v, vencedora, motivos_v = elegiveis[0]
        vencedora_meta = {
            'id': vencedora.pk,
            'origem': 'CENARIO_SAIDA',
            'nome': str(vencedora),
            'cfop': _norm_digits(vencedora.cfop_venda),
            'score': chave_v[0],
            'prioridade': vencedora.prioridade,
            'motivos_match': motivos_v,
            **_vigencia_dict(vencedora.vigencia_inicio, vencedora.vigencia_fim),
        }
        for chave_o, outro, motivos_o in elegiveis[1:]:
            descartadas.append(
                {
                    'id': outro.pk,
                    'nome': str(outro),
                    'cenario_id': outro.cenario_id,
                    'prioridade': outro.prioridade,
                    'score': chave_o[0],
                    'motivos_match': motivos_o,
                    **_vigencia_dict(outro.vigencia_inicio, outro.vigencia_fim),
                    'ativo': outro.ativo,
                    'motivo': 'PRETERIDA_POR_ESPECIFICIDADE_OU_PRIORIDADE',
                },
            )

    return vencedora, {
        'total_avaliadas': len(regras),
        'vencedora': vencedora_meta,
        'descartadas': descartadas,
    }


def _selecionar_regra_entrada_com_trace(
    ctx: ContextoOperacaoDualTax,
    item: ItemOperacaoDualTax,
    cenario: CenarioFiscalEntrada | None,
) -> tuple[RegraFiscalEntrada | None, dict[str, Any]]:
    qs = RegraFiscalEntrada.objects.select_related('cenario', 'escopo', 'produto', 'fornecedor').order_by(
        '-prioridade', 'id'
    )
    if cenario is not None:
        qs = qs.filter(Q(cenario_id=cenario.pk) | Q(cenario__isnull=True))
    regras = list(qs)

    ncm_item = normalize_ncm(item.ncm)
    ufo = _norm_uf(ctx.uf_origem)
    ufd = _norm_uf(ctx.uf_destino)
    cfop_ctx = _norm_digits(ctx.cfop_origem)
    tp_ctx = (ctx.tipo_operacao or '').strip().upper()

    descartadas: list[dict[str, Any]] = []
    elegiveis: list[tuple[tuple[int, int, int, int], RegraFiscalEntrada, list[str]]] = []

    for regra in regras:
        escopo = regra.escopo
        base_entry = {
            'id': regra.pk,
            'nome': str(regra),
            'cenario_id': regra.cenario_id,
            'prioridade': regra.prioridade,
            **_vigencia_dict(regra.vigencia_inicio, regra.vigencia_fim),
            'ativo': regra.ativo,
        }
        if not regra.ativo:
            descartadas.append({**base_entry, 'motivo': 'INATIVA'})
            continue
        if not data_dentro_da_vigencia(ctx.data_operacao, regra.vigencia_inicio, regra.vigencia_fim):
            descartadas.append({**base_entry, 'motivo': 'FORA_DE_VIGENCIA'})
            continue
        if escopo is not None and not escopo.ativo:
            descartadas.append({**base_entry, 'motivo': 'ESCOPO_INATIVO'})
            continue
        if (regra.uf_origem or '').strip() and _norm_uf(regra.uf_origem) != ufo:
            descartadas.append({**base_entry, 'motivo': 'UF_ORIGEM_DIVERGENTE'})
            continue
        if (regra.uf_destino or '').strip() and _norm_uf(regra.uf_destino) != ufd:
            descartadas.append({**base_entry, 'motivo': 'UF_DESTINO_DIVERGENTE'})
            continue
        cfop_r = _norm_digits(regra.cfop_origem or regra.cfop)
        if cfop_r and cfop_ctx and cfop_r != cfop_ctx:
            descartadas.append({**base_entry, 'motivo': 'CFOP_ORIGEM_DIVERGENTE'})
            continue
        if regra.fornecedor_id and (not ctx.fornecedor_id or regra.fornecedor_id != ctx.fornecedor_id):
            descartadas.append({**base_entry, 'motivo': 'FORNECEDOR_DIVERGENTE'})
            continue
        tp_r = (regra.tipo_operacao_fiscal or '').strip().upper()
        if tp_r and tp_ctx and tp_r != tp_ctx:
            descartadas.append({**base_entry, 'motivo': 'TIPO_OPERACAO_DIVERGENTE'})
            continue

        score = SCORE_BASE_GERAL
        motivos: list[str] = []
        if escopo is not None:
            if escopo.tipo_escopo == CenarioFiscalEntradaEscopo.TipoEscopo.PRODUTO:
                if not item.produto_id or escopo.produto_id != item.produto_id:
                    descartadas.append({**base_entry, 'motivo': 'ESCOPO_PRODUTO_NAO_CORRESPONDE'})
                    continue
                score = SCORE_PRODUTO
                motivos.append('Produto específico')
            elif escopo.tipo_escopo == CenarioFiscalEntradaEscopo.TipoEscopo.NCM:
                if not ncm_item or normalize_ncm(escopo.ncm) != ncm_item:
                    descartadas.append({**base_entry, 'motivo': 'ESCOPO_NCM_NAO_CORRESPONDE'})
                    continue
                score = SCORE_NCM_EXATO
                motivos.append('NCM exato')
            elif escopo.tipo_escopo == CenarioFiscalEntradaEscopo.TipoEscopo.NCM_PREFIXO:
                pref = normalize_ncm(escopo.ncm)
                if not ncm_item or not pref or not ncm_item.startswith(pref):
                    descartadas.append({**base_entry, 'motivo': 'ESCOPO_NCM_PREFIXO_NAO_CORRESPONDE'})
                    continue
                score = SCORE_NCM_PREFIXO + len(pref)
                motivos.append('NCM prefixo')
            else:
                motivos.append('Regra geral')
        else:
            if regra.produto_id:
                if not item.produto_id or regra.produto_id != item.produto_id:
                    descartadas.append({**base_entry, 'motivo': 'PRODUTO_DIVERGENTE'})
                    continue
                score = SCORE_PRODUTO
                motivos.append('Produto específico')
            elif (regra.ncm or '').strip():
                r_ncm = normalize_ncm(regra.ncm)
                if regra.ncm_prefixo:
                    if not ncm_item or not ncm_item.startswith(r_ncm):
                        descartadas.append({**base_entry, 'motivo': 'NCM_PREFIXO_DIVERGENTE'})
                        continue
                    score = SCORE_NCM_PREFIXO + len(r_ncm)
                    motivos.append('NCM prefixo')
                else:
                    if not ncm_item or ncm_item != r_ncm:
                        descartadas.append({**base_entry, 'motivo': 'NCM_DIVERGENTE'})
                        continue
                    score = SCORE_NCM_EXATO
                    motivos.append('NCM exato')

        if cfop_r:
            score += SCORE_CFOP_ORIGEM
            motivos.append('CFOP origem')
        if regra.fornecedor_id:
            score += SCORE_FORNECEDOR
            motivos.append('Fornecedor')
        if (regra.uf_origem or '').strip():
            score += SCORE_UF_ORIGEM
            motivos.append('UF origem')
        if (regra.uf_destino or '').strip():
            score += SCORE_UF_DESTINO
            motivos.append('UF destino')
        if tp_r:
            score += SCORE_TIPO_OPERACAO
            motivos.append('Tipo operação')

        datada = 1 if _regra_tem_vigencia_datada(regra) else 0
        elegiveis.append(((score, regra.prioridade, datada, -regra.pk), regra, motivos))

    vencedora: RegraFiscalEntrada | None = None
    vencedora_meta: dict[str, Any] | None = None
    if elegiveis:
        elegiveis.sort(key=lambda x: x[0], reverse=True)
        chave_v, vencedora, motivos_v = elegiveis[0]
        vencedora_meta = {
            'id': vencedora.pk,
            'origem': 'CENARIO_ENTRADA',
            'nome': str(vencedora),
            'cfop_origem': _norm_digits(vencedora.cfop_origem or vencedora.cfop),
            'cfop_entrada': _norm_digits(vencedora.cfop_entrada),
            'score': chave_v[0],
            'prioridade': vencedora.prioridade,
            'motivos_match': motivos_v,
            **_vigencia_dict(vencedora.vigencia_inicio, vencedora.vigencia_fim),
        }
        for chave_o, outro, motivos_o in elegiveis[1:]:
            descartadas.append(
                {
                    'id': outro.pk,
                    'nome': str(outro),
                    'cenario_id': outro.cenario_id,
                    'prioridade': outro.prioridade,
                    'score': chave_o[0],
                    'motivos_match': motivos_o,
                    **_vigencia_dict(outro.vigencia_inicio, outro.vigencia_fim),
                    'ativo': outro.ativo,
                    'motivo': 'PRETERIDA_POR_ESPECIFICIDADE_OU_PRIORIDADE',
                },
            )

    return vencedora, {
        'total_avaliadas': len(regras),
        'vencedora': vencedora_meta,
        'descartadas': descartadas,
    }


def _selecionar_regra_reforma_com_trace(
    ctx: ContextoOperacaoDualTax,
    item: ItemOperacaoDualTax,
    regra_saida: RegraFiscalSaida | None,
    regra_entrada: RegraFiscalEntrada | None,
) -> tuple[RegraReformaTributaria | None, dict[str, Any]]:
    todas = list(
        RegraReformaTributaria.objects.select_related(
            'cst',
            'classificacao_tributaria',
            'aliquota_is',
        ).order_by('-prioridade', '-vigencia_inicio', 'id')
    )

    ncm_item = normalize_ncm(item.ncm)
    ufo = _norm_uf(ctx.uf_origem)
    ufd = _norm_uf(ctx.uf_destino)
    ibge = _norm_ibge(ctx.municipio_destino_ibge)
    reg_emit = _norm_regime(ctx.regime_emitente)
    tp_op = (ctx.tipo_operacao or '').strip().upper()

    descartadas: list[dict[str, Any]] = []
    elegiveis: list[tuple[tuple[int, int, int], RegraReformaTributaria, list[str]]] = []

    for r in todas:
        base_entry = {
            'id': r.pk,
            'nome': r.nome,
            'direcao': r.direcao,
            'cst': r.cst.codigo if r.cst_id else '',
            'classificacao_tributaria': (
                r.classificacao_tributaria.codigo if r.classificacao_tributaria_id else ''
            ),
            'prioridade': r.prioridade,
            **_vigencia_dict(r.vigencia_inicio, r.vigencia_fim),
            'ativo': r.ativo,
        }
        if not r.ativo:
            descartadas.append({**base_entry, 'motivo': 'INATIVA'})
            continue
        if r.direcao not in (ctx.direcao, RegraReformaTributaria.Direcao.AMBAS):
            descartadas.append({**base_entry, 'motivo': 'DIRECAO_DIVERGENTE'})
            continue
        if not data_dentro_da_vigencia(ctx.data_operacao, r.vigencia_inicio, r.vigencia_fim):
            descartadas.append({**base_entry, 'motivo': 'FORA_DE_VIGENCIA'})
            continue
        if r.empresa_id and (not ctx.empresa_id or r.empresa_id != ctx.empresa_id):
            descartadas.append({**base_entry, 'motivo': 'EMPRESA_DIVERGENTE'})
            continue
        if r.regra_saida_id and (regra_saida is None or r.regra_saida_id != regra_saida.pk):
            descartadas.append({**base_entry, 'motivo': 'REGRA_SAIDA_VINCULADA_DIVERGENTE'})
            continue
        if r.regra_entrada_id and (regra_entrada is None or r.regra_entrada_id != regra_entrada.pk):
            descartadas.append({**base_entry, 'motivo': 'REGRA_ENTRADA_VINCULADA_DIVERGENTE'})
            continue
        if r.uf_origem and _norm_uf(r.uf_origem) != ufo:
            descartadas.append({**base_entry, 'motivo': 'UF_ORIGEM_DIVERGENTE'})
            continue
        if r.uf_destino and _norm_uf(r.uf_destino) != ufd:
            descartadas.append({**base_entry, 'motivo': 'UF_DESTINO_DIVERGENTE'})
            continue
        if r.codigo_municipio_destino_ibge and _norm_ibge(r.codigo_municipio_destino_ibge) != ibge:
            descartadas.append({**base_entry, 'motivo': 'MUNICIPIO_IBGE_DIVERGENTE'})
            continue
        if r.regime_tributario and _norm_regime(r.regime_tributario) != reg_emit:
            descartadas.append({**base_entry, 'motivo': 'REGIME_EMITENTE_DIVERGENTE'})
            continue
        if r.tipo_operacao and r.tipo_operacao.strip().upper() != tp_op:
            descartadas.append({**base_entry, 'motivo': 'TIPO_OPERACAO_DIVERGENTE'})
            continue

        score = 0
        motivos: list[str] = []
        if r.tipo_escopo == RegraReformaTributaria.TipoEscopo.PRODUTO:
            if not item.produto_id or r.produto_id != item.produto_id:
                descartadas.append({**base_entry, 'motivo': 'ESCOPO_PRODUTO_NAO_CORRESPONDE'})
                continue
            score += SCORE_PRODUTO
            motivos.append('Produto específico')
        elif r.tipo_escopo == RegraReformaTributaria.TipoEscopo.NCM:
            if not ncm_item or normalize_ncm(r.ncm) != ncm_item:
                descartadas.append({**base_entry, 'motivo': 'ESCOPO_NCM_NAO_CORRESPONDE'})
                continue
            score += SCORE_NCM_EXATO
            motivos.append('NCM exato')
        elif r.tipo_escopo == RegraReformaTributaria.TipoEscopo.NCM_PREFIXO:
            pref = normalize_ncm(r.ncm)
            if not ncm_item or not pref or not ncm_item.startswith(pref):
                descartadas.append({**base_entry, 'motivo': 'ESCOPO_NCM_PREFIXO_NAO_CORRESPONDE'})
                continue
            score += SCORE_NCM_PREFIXO + len(pref)
            motivos.append('NCM prefixo')
        else:
            score += SCORE_BASE_GERAL
            motivos.append('Regra geral')

        if r.regra_saida_id or r.regra_entrada_id:
            score += SCORE_REGRA_VINCULADA
            motivos.append('Vínculo direto à regra tradicional')
        if r.empresa_id:
            score += SCORE_EMPRESA
            motivos.append('Empresa específica')
        if r.codigo_municipio_destino_ibge:
            score += SCORE_MUNICIPIO_IBGE
            motivos.append('Município IBGE')
        if r.uf_destino:
            score += SCORE_UF_DESTINO
            motivos.append('UF destino')
        if r.uf_origem:
            score += SCORE_UF_ORIGEM
            motivos.append('UF origem')
        if r.regime_tributario:
            score += SCORE_REGIME
            motivos.append('Regime tributário')
        if r.tipo_operacao:
            score += SCORE_TIPO_OPERACAO
            motivos.append('Tipo operação')

        elegiveis.append(((score, r.prioridade, -r.pk), r, motivos))

    vencedora: RegraReformaTributaria | None = None
    vencedora_meta: dict[str, Any] | None = None
    if elegiveis:
        elegiveis.sort(key=lambda x: x[0], reverse=True)
        chave_v, vencedora, motivos_v = elegiveis[0]
        vencedora_meta = {
            'id': vencedora.pk,
            'origem': 'ESTRUTURADA',
            'nome': vencedora.nome,
            'cst': vencedora.cst.codigo,
            'classificacao_tributaria': (
                vencedora.classificacao_tributaria.codigo
                if vencedora.classificacao_tributaria_id
                else ''
            ),
            'score': chave_v[0],
            'prioridade': vencedora.prioridade,
            'motivos_match': motivos_v,
            'fundamento_legal': vencedora.fundamento_legal,
            **_vigencia_dict(vencedora.vigencia_inicio, vencedora.vigencia_fim),
        }
        for chave_o, outro, motivos_o in elegiveis[1:]:
            descartadas.append(
                {
                    'id': outro.pk,
                    'nome': outro.nome,
                    'direcao': outro.direcao,
                    'cst': outro.cst.codigo if outro.cst_id else '',
                    'classificacao_tributaria': (
                        outro.classificacao_tributaria.codigo
                        if outro.classificacao_tributaria_id
                        else ''
                    ),
                    'prioridade': outro.prioridade,
                    'score': chave_o[0],
                    'motivos_match': motivos_o,
                    **_vigencia_dict(outro.vigencia_inicio, outro.vigencia_fim),
                    'ativo': outro.ativo,
                    'motivo': 'PRETERIDA_POR_ESPECIFICIDADE_OU_PRIORIDADE',
                },
            )

    return vencedora, {
        'total_avaliadas': len(todas),
        'vencedora': vencedora_meta,
        'descartadas': descartadas,
    }


def _selecionar_aliquota_is_com_trace(
    data_op: date,
    item: ItemOperacaoDualTax,
    regra_reforma: RegraReformaTributaria | None,
) -> tuple[AliquotaImpostoSeletivoVigencia | None, dict[str, Any]]:
    if (
        regra_reforma is not None
        and regra_reforma.aliquota_is_id
        and regra_reforma.aliquota_is.ativo
        and data_dentro_da_vigencia(
            data_op,
            regra_reforma.aliquota_is.vigencia_inicio,
            regra_reforma.aliquota_is.vigencia_fim,
        )
    ):
        is_obj = regra_reforma.aliquota_is
        return is_obj, {
            'total_avaliadas': 1,
            'vencedora': {
                'id': is_obj.pk,
                'descricao': is_obj.descricao,
                'origem': 'VINCULADA_NA_REGRA_REFORMA',
                'modalidade_calculo': is_obj.modalidade_calculo,
                **_vigencia_dict(is_obj.vigencia_inicio, is_obj.vigencia_fim),
            },
            'descartadas': [],
        }

    todas = list(AliquotaImpostoSeletivoVigencia.objects.order_by('-vigencia_inicio', '-id'))
    ncm_item = normalize_ncm(item.ncm)
    descartadas: list[dict[str, Any]] = []
    elegiveis: list[tuple[tuple[int, int], AliquotaImpostoSeletivoVigencia]] = []

    for cand in todas:
        base_entry = {
            'id': cand.pk,
            'descricao': cand.descricao,
            'tipo_escopo': cand.tipo_escopo,
            'ncm': cand.ncm,
            'produto_id': cand.produto_id,
            **_vigencia_dict(cand.vigencia_inicio, cand.vigencia_fim),
            'ativo': cand.ativo,
        }
        if not cand.ativo:
            descartadas.append({**base_entry, 'motivo': 'INATIVA'})
            continue
        if not data_dentro_da_vigencia(data_op, cand.vigencia_inicio, cand.vigencia_fim):
            descartadas.append({**base_entry, 'motivo': 'FORA_DE_VIGENCIA'})
            continue

        score: int | None = None
        if cand.tipo_escopo == AliquotaImpostoSeletivoVigencia.TipoEscopo.PRODUTO:
            if item.produto_id and cand.produto_id == item.produto_id:
                score = SCORE_PRODUTO
            else:
                descartadas.append({**base_entry, 'motivo': 'ESCOPO_PRODUTO_NAO_CORRESPONDE'})
                continue
        elif cand.tipo_escopo == AliquotaImpostoSeletivoVigencia.TipoEscopo.NCM:
            if ncm_item and normalize_ncm(cand.ncm) == ncm_item:
                score = SCORE_NCM_EXATO
            else:
                descartadas.append({**base_entry, 'motivo': 'ESCOPO_NCM_NAO_CORRESPONDE'})
                continue
        elif cand.tipo_escopo == AliquotaImpostoSeletivoVigencia.TipoEscopo.NCM_PREFIXO:
            pref = normalize_ncm(cand.ncm)
            if ncm_item and pref and ncm_item.startswith(pref):
                score = SCORE_NCM_PREFIXO + len(pref)
            else:
                descartadas.append({**base_entry, 'motivo': 'ESCOPO_NCM_PREFIXO_NAO_CORRESPONDE'})
                continue
        else:
            score = SCORE_BASE_GERAL

        elegiveis.append(((score, -cand.pk), cand))

    vencedora: AliquotaImpostoSeletivoVigencia | None = None
    if elegiveis:
        elegiveis.sort(key=lambda x: x[0], reverse=True)
        vencedora = elegiveis[0][1]
        for _, outro in elegiveis[1:]:
            descartadas.append(
                {
                    'id': outro.pk,
                    'descricao': outro.descricao,
                    'tipo_escopo': outro.tipo_escopo,
                    'ncm': outro.ncm,
                    'produto_id': outro.produto_id,
                    **_vigencia_dict(outro.vigencia_inicio, outro.vigencia_fim),
                    'ativo': outro.ativo,
                    'motivo': 'PRETERIDA_POR_ESPECIFICIDADE',
                },
            )

    return vencedora, {
        'total_avaliadas': len(todas),
        'vencedora': (
            {
                'id': vencedora.pk,
                'descricao': vencedora.descricao,
                'origem': 'TABELA_IS_VIGENTE',
                'modalidade_calculo': vencedora.modalidade_calculo,
                **_vigencia_dict(vencedora.vigencia_inicio, vencedora.vigencia_fim),
            }
            if vencedora
            else None
        ),
        'descartadas': descartadas,
    }


def _fator_calendario(
    calendario: CalendarioTransicaoReforma | None,
    campo_fator: str,
) -> tuple[Decimal, str]:
    """Retorna `(fator_percentual_0_100, origem)` sem jamais fixar tabela de transição em código."""
    if calendario is None:
        return CEM, 'SEM_CALENDARIO_CADASTRADO'
    val = getattr(calendario, campo_fator, None)
    if val is None:
        return CEM, 'FATOR_NAO_INFORMADO_NO_CALENDARIO'
    return _d(val), f'CalendarioTransicaoReforma#{calendario.pk}.{campo_fator}'


def _entrada_memoria(
    *,
    tributo: str,
    bloco: str,
    aplicavel: bool,
    motivo_nao_aplicacao: str = '',
    cst: str = '',
    classificacao_tributaria: str = '',
    base_bruta: Decimal = ZERO,
    deducoes_exclusoes: list[dict[str, str]] | None = None,
    total_deducoes: Decimal = ZERO,
    base_calculo: Decimal = ZERO,
    aliquota_nominal: Decimal = ZERO,
    fator_transicao_percentual: Decimal = CEM,
    reducao_percentual: Decimal = ZERO,
    aliquota_efetiva: Decimal = ZERO,
    valor_bruto_tributo: Decimal = ZERO,
    diferimento_percentual: Decimal = ZERO,
    valor_diferido: Decimal = ZERO,
    credito_presumido_percentual: Decimal = ZERO,
    valor_credito_presumido: Decimal = ZERO,
    valor_tributo: Decimal = ZERO,
    valor_credito_destinatario_estimado: Decimal = ZERO,
    valor_especifico_unidade: Decimal | None = None,
    unidade_tributavel: str = '',
    compensavel_com_tributos_atuais: bool = False,
    referencia_origem: str = '',
    fundamento_legal: str = '',
    vigencia_inicio: date | None = None,
    vigencia_fim: date | None = None,
) -> dict[str, Any]:
    return {
        'tributo': tributo,
        'bloco': bloco,
        'aplicavel': aplicavel,
        'motivo_nao_aplicacao': motivo_nao_aplicacao,
        'cst': cst,
        'classificacao_tributaria': classificacao_tributaria,
        'base_bruta': _fmt2(base_bruta),
        'deducoes_exclusoes': deducoes_exclusoes or [],
        'total_deducoes': _fmt2(total_deducoes),
        'base_calculo': _fmt2(base_calculo),
        'aliquota_nominal': _fmt4(aliquota_nominal),
        'fator_transicao_percentual': _fmt4(fator_transicao_percentual),
        'reducao_percentual': _fmt4(reducao_percentual),
        'aliquota_efetiva': _fmt4(aliquota_efetiva),
        'valor_bruto_tributo': _fmt2(valor_bruto_tributo),
        'diferimento_percentual': _fmt4(diferimento_percentual),
        'valor_diferido': _fmt2(valor_diferido),
        'credito_presumido_percentual': _fmt4(credito_presumido_percentual),
        'valor_credito_presumido': _fmt2(valor_credito_presumido),
        'valor_tributo': _fmt2(valor_tributo),
        'valor_credito_destinatario_estimado': _fmt2(valor_credito_destinatario_estimado),
        'valor_especifico_unidade': (
            _fmt4(valor_especifico_unidade) if valor_especifico_unidade is not None else None
        ),
        'unidade_tributavel': unidade_tributavel,
        'compensavel_com_tributos_atuais': compensavel_com_tributos_atuais,
        'referencia_origem': referencia_origem,
        'fundamento_legal': fundamento_legal,
        **_vigencia_dict(vigencia_inicio, vigencia_fim),
    }


def _calcular_tributo_reforma_ad_valorem(
    *,
    tributo: str,
    ativo_no_calendario: bool,
    isento_ou_imune: bool,
    calendario: CalendarioTransicaoReforma | None,
    campo_fator: str,
    base_bruta: Decimal,
    deducoes: list[dict[str, str]],
    total_deducoes: Decimal,
    aliquota_nominal: Decimal | None,
    reducao_pct: Decimal,
    diferimento_pct: Decimal,
    credito_presumido_pct: Decimal,
    cst_codigo: str,
    cclass_codigo: str,
    permite_credito_dest: bool,
    compensavel: bool,
    referencia_origem: str,
    fundamento_legal: str,
    vigencia_inicio: date | None,
    vigencia_fim: date | None,
) -> dict[str, Any]:
    base_calc = max(ZERO, base_bruta - total_deducoes)
    if isento_ou_imune:
        return _entrada_memoria(
            tributo=tributo,
            bloco='REFORMA',
            aplicavel=False,
            motivo_nao_aplicacao='CST_ISENTO_OU_IMUNE',
            cst=cst_codigo,
            classificacao_tributaria=cclass_codigo,
            base_bruta=base_bruta,
            deducoes_exclusoes=deducoes,
            total_deducoes=total_deducoes,
            base_calculo=base_calc,
            aliquota_nominal=aliquota_nominal or ZERO,
            fator_transicao_percentual=ZERO,
            reducao_percentual=reducao_pct,
            aliquota_efetiva=ZERO,
            compensavel_com_tributos_atuais=compensavel,
            referencia_origem=referencia_origem,
            fundamento_legal=fundamento_legal,
            vigencia_inicio=vigencia_inicio,
            vigencia_fim=vigencia_fim,
        )
    if not ativo_no_calendario:
        return _entrada_memoria(
            tributo=tributo,
            bloco='REFORMA',
            aplicavel=False,
            motivo_nao_aplicacao='INATIVO_NO_CALENDARIO_TRANSICAO',
            cst=cst_codigo,
            classificacao_tributaria=cclass_codigo,
            base_bruta=base_bruta,
            deducoes_exclusoes=deducoes,
            total_deducoes=total_deducoes,
            base_calculo=base_calc,
            aliquota_nominal=aliquota_nominal or ZERO,
            fator_transicao_percentual=ZERO,
            reducao_percentual=reducao_pct,
            aliquota_efetiva=ZERO,
            compensavel_com_tributos_atuais=compensavel,
            referencia_origem=referencia_origem,
            fundamento_legal=fundamento_legal,
            vigencia_inicio=vigencia_inicio,
            vigencia_fim=vigencia_fim,
        )

    if aliquota_nominal is None:
        return _entrada_memoria(
            tributo=tributo,
            bloco='REFORMA',
            aplicavel=False,
            motivo_nao_aplicacao='ALIQUOTA_NAO_PARAMETRIZADA_PARA_VIGENCIA',
            cst=cst_codigo,
            classificacao_tributaria=cclass_codigo,
            base_bruta=base_bruta,
            deducoes_exclusoes=deducoes,
            total_deducoes=total_deducoes,
            base_calculo=base_calc,
            compensavel_com_tributos_atuais=compensavel,
            referencia_origem=referencia_origem,
            fundamento_legal=fundamento_legal,
            vigencia_inicio=vigencia_inicio,
            vigencia_fim=vigencia_fim,
        )

    fator_pct, _ = _fator_calendario(calendario, campo_fator)
    aliq_pos_reducao = aliquota_nominal * (CEM - reducao_pct) / CEM
    aliq_efetiva = aliq_pos_reducao * fator_pct / CEM
    valor_bruto = _q2(base_calc * aliq_efetiva / CEM)
    valor_diferido = _q2(valor_bruto * diferimento_pct / CEM) if diferimento_pct > ZERO else ZERO
    valor_pos_dif = max(ZERO, valor_bruto - valor_diferido)
    valor_cred_pres = (
        _q2(valor_pos_dif * credito_presumido_pct / CEM)
        if credito_presumido_pct > ZERO
        else ZERO
    )
    valor_final = max(ZERO, valor_pos_dif - valor_cred_pres)
    credito_dest = valor_final if permite_credito_dest else ZERO

    return _entrada_memoria(
        tributo=tributo,
        bloco='REFORMA',
        aplicavel=valor_final > ZERO or aliq_efetiva > ZERO,
        motivo_nao_aplicacao='' if aliq_efetiva > ZERO else 'ALIQUOTA_EFETIVA_ZERO',
        cst=cst_codigo,
        classificacao_tributaria=cclass_codigo,
        base_bruta=base_bruta,
        deducoes_exclusoes=deducoes,
        total_deducoes=total_deducoes,
        base_calculo=base_calc,
        aliquota_nominal=aliquota_nominal,
        fator_transicao_percentual=fator_pct,
        reducao_percentual=reducao_pct,
        aliquota_efetiva=aliq_efetiva,
        valor_bruto_tributo=valor_bruto,
        diferimento_percentual=diferimento_pct,
        valor_diferido=valor_diferido,
        credito_presumido_percentual=credito_presumido_pct,
        valor_credito_presumido=valor_cred_pres,
        valor_tributo=valor_final,
        valor_credito_destinatario_estimado=credito_dest,
        compensavel_com_tributos_atuais=compensavel,
        referencia_origem=referencia_origem,
        fundamento_legal=fundamento_legal,
        vigencia_inicio=vigencia_inicio,
        vigencia_fim=vigencia_fim,
    )


def _avaliar_item_dual_tax(
    ctx: ContextoOperacaoDualTax,
    item: ItemOperacaoDualTax,
    *,
    indice: int,
    cenario: CenarioFiscalSaida | CenarioFiscalEntrada | None,
    calendario: CalendarioTransicaoReforma | None,
    aliquota_uf_dest: AliquotaIcmsUF | None,
) -> dict[str, Any]:
    base_operacao = max(
        ZERO,
        item.valor_produtos
        + item.valor_frete
        + item.valor_seguro
        + item.valor_outras_despesas
        - item.valor_desconto,
    )

    regra_saida: RegraFiscalSaida | None = None
    regra_entrada: RegraFiscalEntrada | None = None
    regra_legada = None

    if ctx.direcao == 'SAIDA':
        regra_saida, trace_trad = _selecionar_regra_saida_com_trace(ctx, item, cenario)
        if regra_saida is None:
            regra_legada = find_regra_fiscal(
                item.ncm,
                _norm_uf(ctx.uf_origem),
                _norm_uf(ctx.uf_destino),
                ctx.tipo_operacao or 'VENDA',
            )
            if regra_legada is not None:
                trace_trad['vencedora'] = {
                    'id': regra_legada.pk,
                    'origem': 'LEGADO',
                    'nome': f'RegraFiscal#{regra_legada.pk} ({regra_legada.cfop})',
                    'cfop': _norm_digits(regra_legada.cfop),
                    'score': 0,
                    'prioridade': 0,
                    'motivos_match': ['Fallback tabela fiscal legada'],
                    **_vigencia_dict(None, None),
                }
    else:
        regra_entrada, trace_trad = _selecionar_regra_entrada_com_trace(ctx, item, cenario)

    regra_reforma, trace_reforma = _selecionar_regra_reforma_com_trace(
        ctx,
        item,
        regra_saida,
        regra_entrada,
    )
    aliquota_is_obj, trace_is = _selecionar_aliquota_is_com_trace(
        ctx.data_operacao,
        item,
        regra_reforma,
    )

    aliquotas_ref = resolver_aliquotas_ibs_cbs_vigentes(
        ctx.data_operacao,
        uf_destino=_norm_uf(ctx.uf_destino),
        codigo_municipio_destino_ibge=_norm_ibge(ctx.municipio_destino_ibge),
    )

    # ------------------------------------------------------------------
    # 1) BLOCO DE TRIBUTOS ATUAIS (ICMS, DIFAL, FCP, IPI, PIS, COFINS, ISS)
    # ------------------------------------------------------------------
    memoria_tributos: list[dict[str, Any]] = []
    fator_icms, _ = _fator_calendario(calendario, 'fator_icms')
    fator_pis_cof, _ = _fator_calendario(calendario, 'fator_pis_cofins')
    fator_ipi, _ = _fator_calendario(calendario, 'fator_ipi')
    fator_iss, _ = _fator_calendario(calendario, 'fator_iss')

    fonte_trad = regra_saida or regra_entrada or regra_legada
    ref_trad = (
        f'{fonte_trad.__class__.__name__}#{fonte_trad.pk}' if fonte_trad is not None else 'SEM_REGRA_TRADICIONAL'
    )
    vig_ini_trad = getattr(fonte_trad, 'vigencia_inicio', None)
    vig_fim_trad = getattr(fonte_trad, 'vigencia_fim', None)

    # ICMS próprio
    aliq_icms_nom = _d(getattr(fonte_trad, 'aliquota_icms', None))
    red_icms = _d(getattr(fonte_trad, 'reducao_bc_icms', None))
    cst_icms = (
        getattr(fonte_trad, 'cst_icms', '')
        or getattr(fonte_trad, 'cst_icms_esperado', '')
        or getattr(fonte_trad, 'csosn', '')
        or getattr(fonte_trad, 'csosn_esperado', '')
        or ''
    ).strip()
    base_icms = _q2(base_operacao * (CEM - red_icms) / CEM) if red_icms > ZERO else base_operacao
    aliq_icms_efet = aliq_icms_nom * fator_icms / CEM
    valor_icms = _q2(base_icms * aliq_icms_efet / CEM) if fonte_trad is not None else ZERO
    memoria_tributos.append(
        _entrada_memoria(
            tributo='ICMS',
            bloco='ATUAL',
            aplicavel=valor_icms > ZERO or aliq_icms_efet > ZERO,
            motivo_nao_aplicacao=(
                ''
                if (valor_icms > ZERO or aliq_icms_efet > ZERO)
                else ('EXTINTO_OU_ZERADO_NO_CALENDARIO' if fator_icms == ZERO else 'SEM_INCIDENCIA_NA_REGRA')
            ),
            cst=cst_icms,
            base_bruta=base_operacao,
            deducoes_exclusoes=(
                [{'tributo_ou_item': 'REDUCAO_BC_ICMS', 'valor': _fmt2(base_operacao - base_icms)}]
                if red_icms > ZERO
                else []
            ),
            total_deducoes=base_operacao - base_icms,
            base_calculo=base_icms,
            aliquota_nominal=aliq_icms_nom,
            fator_transicao_percentual=fator_icms,
            reducao_percentual=red_icms,
            aliquota_efetiva=aliq_icms_efet,
            valor_bruto_tributo=valor_icms,
            valor_tributo=valor_icms,
            referencia_origem=ref_trad,
            vigencia_inicio=vig_ini_trad,
            vigencia_fim=vig_fim_trad,
        )
    )

    # DIFAL (quando aplicável em saída interestadual)
    difal_flag = bool(getattr(regra_saida, 'difal_aplicavel', False))
    valor_difal = ZERO
    if difal_flag and _norm_uf(ctx.uf_origem) and _norm_uf(ctx.uf_destino) and _norm_uf(ctx.uf_origem) != _norm_uf(ctx.uf_destino):
        aliq_inter = (
            _d(regra_saida.aliquota_icms_interestadual)
            if regra_saida and regra_saida.aliquota_icms_interestadual is not None
            else (_d(aliquota_uf_dest.aliquota_interestadual) if aliquota_uf_dest else aliq_icms_nom)
        )
        aliq_interna = (
            _d(regra_saida.aliquota_icms_interna_destino)
            if regra_saida and regra_saida.aliquota_icms_interna_destino is not None
            else (_d(aliquota_uf_dest.aliquota_interna) if aliquota_uf_dest else ZERO)
        )
        dif_nom = max(ZERO, aliq_interna - aliq_inter)
        dif_efet = dif_nom * fator_icms / CEM
        usa_base_dupla = bool(aliquota_uf_dest.usa_base_dupla) if aliquota_uf_dest else False
        if usa_base_dupla and aliq_interna > ZERO and aliq_interna < CEM:
            icms_inter_val = _q2(base_operacao * aliq_inter / CEM)
            bc_difal = _q2((base_operacao - icms_inter_val) / (Decimal('1') - aliq_interna / CEM))
        else:
            bc_difal = base_operacao
        valor_difal = _q2(bc_difal * dif_efet / CEM)
        ref_difal = (
            f'{ref_trad} + AliquotaIcmsUF#{aliquota_uf_dest.pk}'
            if aliquota_uf_dest
            else ref_trad
        )
        memoria_tributos.append(
            _entrada_memoria(
                tributo='DIFAL',
                bloco='ATUAL',
                aplicavel=valor_difal > ZERO,
                motivo_nao_aplicacao='' if valor_difal > ZERO else 'DIFERENCA_OU_FATOR_ZERO',
                cst=cst_icms,
                base_bruta=base_operacao,
                base_calculo=bc_difal,
                aliquota_nominal=dif_nom,
                fator_transicao_percentual=fator_icms,
                aliquota_efetiva=dif_efet,
                valor_bruto_tributo=valor_difal,
                valor_tributo=valor_difal,
                referencia_origem=ref_difal,
                vigencia_inicio=aliquota_uf_dest.vigencia_inicio if aliquota_uf_dest else vig_ini_trad,
                vigencia_fim=aliquota_uf_dest.vigencia_fim if aliquota_uf_dest else vig_fim_trad,
            )
        )

    # FCP
    fcp_aplicavel = bool(getattr(fonte_trad, 'fcp_aplicavel', False))
    aliq_fcp_nom = (
        _d(getattr(fonte_trad, 'aliquota_fcp', None))
        if getattr(fonte_trad, 'aliquota_fcp', None) is not None
        else (_d(aliquota_uf_dest.aliquota_fcp) if (fcp_aplicavel and aliquota_uf_dest) else ZERO)
    )
    valor_fcp = ZERO
    if fcp_aplicavel and aliq_fcp_nom > ZERO:
        aliq_fcp_efet = aliq_fcp_nom * fator_icms / CEM
        valor_fcp = _q2(base_icms * aliq_fcp_efet / CEM)
        memoria_tributos.append(
            _entrada_memoria(
                tributo='FCP',
                bloco='ATUAL',
                aplicavel=valor_fcp > ZERO,
                motivo_nao_aplicacao='' if valor_fcp > ZERO else 'EXTINTO_OU_ZERADO_NO_CALENDARIO',
                base_bruta=base_operacao,
                base_calculo=base_icms,
                aliquota_nominal=aliq_fcp_nom,
                fator_transicao_percentual=fator_icms,
                aliquota_efetiva=aliq_fcp_efet,
                valor_bruto_tributo=valor_fcp,
                valor_tributo=valor_fcp,
                referencia_origem=ref_trad,
                vigencia_inicio=vig_ini_trad,
                vigencia_fim=vig_fim_trad,
            )
        )

    # IPI
    aliq_ipi_nom = _d(getattr(fonte_trad, 'aliquota_ipi', None))
    cst_ipi = (
        getattr(fonte_trad, 'cst_ipi', '') or getattr(fonte_trad, 'cst_ipi_esperado', '') or ''
    ).strip()
    aliq_ipi_efet = aliq_ipi_nom * fator_ipi / CEM
    valor_ipi = _q2(base_operacao * aliq_ipi_efet / CEM) if aliq_ipi_nom > ZERO else ZERO
    memoria_tributos.append(
        _entrada_memoria(
            tributo='IPI',
            bloco='ATUAL',
            aplicavel=valor_ipi > ZERO,
            motivo_nao_aplicacao=(
                ''
                if valor_ipi > ZERO
                else ('EXTINTO_OU_ZERADO_NO_CALENDARIO' if (aliq_ipi_nom > ZERO and fator_ipi == ZERO) else 'SEM_INCIDENCIA_NA_REGRA')
            ),
            cst=cst_ipi,
            base_bruta=base_operacao,
            base_calculo=base_operacao,
            aliquota_nominal=aliq_ipi_nom,
            fator_transicao_percentual=fator_ipi,
            aliquota_efetiva=aliq_ipi_efet,
            valor_bruto_tributo=valor_ipi,
            valor_tributo=valor_ipi,
            referencia_origem=ref_trad,
            vigencia_inicio=vig_ini_trad,
            vigencia_fim=vig_fim_trad,
        )
    )

    # PIS
    aliq_pis_nom = _d(getattr(fonte_trad, 'aliquota_pis', None))
    cst_pis = (
        getattr(fonte_trad, 'cst_pis', '') or getattr(fonte_trad, 'cst_pis_esperado', '') or ''
    ).strip()
    ded_icms_pis = bool(getattr(regra_saida, 'deduzir_icms_base_pis', False))
    deducoes_pis = [{'tributo_ou_item': 'ICMS', 'valor': _fmt2(valor_icms)}] if (ded_icms_pis and valor_icms > ZERO) else []
    tot_ded_pis = valor_icms if (ded_icms_pis and valor_icms > ZERO) else ZERO
    base_pis = max(ZERO, base_operacao - tot_ded_pis)
    aliq_pis_efet = aliq_pis_nom * fator_pis_cof / CEM
    valor_pis = _q2(base_pis * aliq_pis_efet / CEM) if aliq_pis_nom > ZERO else ZERO
    memoria_tributos.append(
        _entrada_memoria(
            tributo='PIS',
            bloco='ATUAL',
            aplicavel=valor_pis > ZERO,
            motivo_nao_aplicacao=(
                ''
                if valor_pis > ZERO
                else ('EXTINTO_OU_ZERADO_NO_CALENDARIO' if (aliq_pis_nom > ZERO and fator_pis_cof == ZERO) else 'SEM_INCIDENCIA_NA_REGRA')
            ),
            cst=cst_pis,
            base_bruta=base_operacao,
            deducoes_exclusoes=deducoes_pis,
            total_deducoes=tot_ded_pis,
            base_calculo=base_pis,
            aliquota_nominal=aliq_pis_nom,
            fator_transicao_percentual=fator_pis_cof,
            aliquota_efetiva=aliq_pis_efet,
            valor_bruto_tributo=valor_pis,
            valor_tributo=valor_pis,
            referencia_origem=ref_trad,
            vigencia_inicio=vig_ini_trad,
            vigencia_fim=vig_fim_trad,
        )
    )

    # COFINS
    aliq_cof_nom = _d(getattr(fonte_trad, 'aliquota_cofins', None))
    cst_cof = (
        getattr(fonte_trad, 'cst_cofins', '') or getattr(fonte_trad, 'cst_cofins_esperado', '') or ''
    ).strip()
    ded_icms_cof = bool(getattr(regra_saida, 'deduzir_icms_base_cofins', False))
    deducoes_cof = [{'tributo_ou_item': 'ICMS', 'valor': _fmt2(valor_icms)}] if (ded_icms_cof and valor_icms > ZERO) else []
    tot_ded_cof = valor_icms if (ded_icms_cof and valor_icms > ZERO) else ZERO
    base_cof = max(ZERO, base_operacao - tot_ded_cof)
    aliq_cof_efet = aliq_cof_nom * fator_pis_cof / CEM
    valor_cofins = _q2(base_cof * aliq_cof_efet / CEM) if aliq_cof_nom > ZERO else ZERO
    memoria_tributos.append(
        _entrada_memoria(
            tributo='COFINS',
            bloco='ATUAL',
            aplicavel=valor_cofins > ZERO,
            motivo_nao_aplicacao=(
                ''
                if valor_cofins > ZERO
                else ('EXTINTO_OU_ZERADO_NO_CALENDARIO' if (aliq_cof_nom > ZERO and fator_pis_cof == ZERO) else 'SEM_INCIDENCIA_NA_REGRA')
            ),
            cst=cst_cof,
            base_bruta=base_operacao,
            deducoes_exclusoes=deducoes_cof,
            total_deducoes=tot_ded_cof,
            base_calculo=base_cof,
            aliquota_nominal=aliq_cof_nom,
            fator_transicao_percentual=fator_pis_cof,
            aliquota_efetiva=aliq_cof_efet,
            valor_bruto_tributo=valor_cofins,
            valor_tributo=valor_cofins,
            referencia_origem=ref_trad,
            vigencia_inicio=vig_ini_trad,
            vigencia_fim=vig_fim_trad,
        )
    )

    # ISS (quando informado no item)
    valor_iss_efetivo = _q2(item.valor_iss * fator_iss / CEM) if item.valor_iss > ZERO else ZERO
    if item.valor_iss > ZERO:
        memoria_tributos.append(
            _entrada_memoria(
                tributo='ISS',
                bloco='ATUAL',
                aplicavel=valor_iss_efetivo > ZERO,
                motivo_nao_aplicacao='' if valor_iss_efetivo > ZERO else 'EXTINTO_OU_ZERADO_NO_CALENDARIO',
                base_bruta=base_operacao,
                base_calculo=base_operacao,
                fator_transicao_percentual=fator_iss,
                valor_bruto_tributo=valor_iss_efetivo,
                valor_tributo=valor_iss_efetivo,
                referencia_origem='ITEM_ISS_INFORMADO',
            )
        )

    # ------------------------------------------------------------------
    # 2) BLOCO DA REFORMA TRIBUTÁRIA (CBS, IBS_UF, IBS_MUNICIPAL, IS)
    # ------------------------------------------------------------------
    origem_reforma = 'NAO_ENCONTRADA'
    cst_ref = ''
    cclass_ref = ''
    fundamento_ref = ''
    vig_ini_ref: date | None = None
    vig_fim_ref: date | None = None

    aliq_cbs_nom: Decimal | None = None
    aliq_ibs_uf_nom: Decimal | None = None
    aliq_ibs_mun_nom: Decimal | None = None
    red_cbs = ZERO
    red_ibs = ZERO
    dif_cbs = ZERO
    dif_ibs = ZERO
    cred_pres_cbs = ZERO
    cred_pres_ibs = ZERO

    ded_icms_ref = False
    ded_pis_ref = False
    ded_cof_ref = False
    ded_ipi_ref = False
    ded_iss_ref = False
    permite_credito_dest = False
    cst_isento_ou_imune = False
    ref_origem_cbs = ''
    ref_origem_ibs_uf = ''
    ref_origem_ibs_mun = ''

    regime_dest_norm = _norm_regime(ctx.regime_destinatario)
    destinatario_elegivel_credito = (
        not ctx.consumidor_final
        and regime_dest_norm not in ('nao_contribuinte', 'consumidor_final', 'isento')
        and (ctx.destinatario_contribuinte or '').strip().upper() != 'NAO_CONTRIBUINTE'
    )

    if regra_reforma is not None:
        origem_reforma = 'ESTRUTURADA'
        cst_ref = regra_reforma.cst.codigo
        cst_isento_ou_imune = bool(regra_reforma.cst.isento_ou_imune)
        cclass_ref = (
            regra_reforma.classificacao_tributaria.codigo
            if regra_reforma.classificacao_tributaria_id
            else ''
        )
        fundamento_ref = (
            regra_reforma.fundamento_legal
            or (
                regra_reforma.classificacao_tributaria.fundamento_legal
                if regra_reforma.classificacao_tributaria_id
                else ''
            )
            or regra_reforma.cst.fundamento_legal
        )
        vig_ini_ref = regra_reforma.vigencia_inicio
        vig_fim_ref = regra_reforma.vigencia_fim

        if regra_reforma.aliquota_cbs_override is not None:
            aliq_cbs_nom = regra_reforma.aliquota_cbs_override
            ref_origem_cbs = f'RegraReformaTributaria#{regra_reforma.pk} (override)'
        elif aliquotas_ref['cbs'] is not None:
            aliq_cbs_nom = aliquotas_ref['cbs'].aliquota
            ref_origem_cbs = (
                f'RegraReformaTributaria#{regra_reforma.pk} + '
                f'AliquotaIbsCbsVigencia#{aliquotas_ref["cbs"].pk}'
            )

        if regra_reforma.aliquota_ibs_uf_override is not None:
            aliq_ibs_uf_nom = regra_reforma.aliquota_ibs_uf_override
            ref_origem_ibs_uf = f'RegraReformaTributaria#{regra_reforma.pk} (override)'
        elif aliquotas_ref['ibs_uf'] is not None:
            aliq_ibs_uf_nom = aliquotas_ref['ibs_uf'].aliquota
            ref_origem_ibs_uf = (
                f'RegraReformaTributaria#{regra_reforma.pk} + '
                f'AliquotaIbsCbsVigencia#{aliquotas_ref["ibs_uf"].pk}'
            )

        if regra_reforma.aliquota_ibs_municipal_override is not None:
            aliq_ibs_mun_nom = regra_reforma.aliquota_ibs_municipal_override
            ref_origem_ibs_mun = f'RegraReformaTributaria#{regra_reforma.pk} (override)'
        elif aliquotas_ref['ibs_municipal'] is not None:
            aliq_ibs_mun_nom = aliquotas_ref['ibs_municipal'].aliquota
            ref_origem_ibs_mun = (
                f'RegraReformaTributaria#{regra_reforma.pk} + '
                f'AliquotaIbsCbsVigencia#{aliquotas_ref["ibs_municipal"].pk}'
            )

        red_cbs = (
            regra_reforma.reducao_cbs_override
            if regra_reforma.reducao_cbs_override is not None
            else (
                _d(regra_reforma.classificacao_tributaria.percentual_reducao_cbs)
                if regra_reforma.classificacao_tributaria_id
                else ZERO
            )
        )
        red_ibs = (
            regra_reforma.reducao_ibs_override
            if regra_reforma.reducao_ibs_override is not None
            else (
                _d(regra_reforma.classificacao_tributaria.percentual_reducao_ibs)
                if regra_reforma.classificacao_tributaria_id
                else ZERO
            )
        )
        dif_cbs = _d(regra_reforma.diferimento_cbs)
        dif_ibs = _d(regra_reforma.diferimento_ibs)
        cred_pres_cbs = _d(regra_reforma.credito_presumido_cbs)
        cred_pres_ibs = _d(regra_reforma.credito_presumido_ibs)

        ded_icms_ref = bool(regra_reforma.deduzir_icms_base)
        ded_pis_ref = bool(regra_reforma.deduzir_pis_base)
        ded_cof_ref = bool(regra_reforma.deduzir_cofins_base)
        ded_ipi_ref = bool(regra_reforma.deduzir_ipi_base)
        ded_iss_ref = bool(regra_reforma.deduzir_iss_base)

        cclass_permite_cred = (
            bool(regra_reforma.classificacao_tributaria.permite_aproveitamento_credito)
            if regra_reforma.classificacao_tributaria_id
            else (not regra_reforma.cst.isento_ou_imune)
        )
        permite_credito_dest = cclass_permite_cred and destinatario_elegivel_credito
    else:
        # Fallback 100% retrocompatível para JSONField `reforma_tributaria` legado
        json_legado = None
        if regra_saida is not None and regra_saida.reforma_tributaria:
            json_legado = normalizar_reforma_tributaria(regra_saida.reforma_tributaria)
        elif regra_entrada is not None and regra_entrada.reforma_tributaria:
            json_legado = normalizar_reforma_tributaria(regra_entrada.reforma_tributaria)

        if json_legado:
            origem_reforma = 'JSON_LEGADO'
            cst_ref = str(json_legado.get('cst_ibs_cbs') or '')
            cclass_ref = str(json_legado.get('classificacao_tributaria') or '')
            if 'aliquota_cbs' in json_legado:
                aliq_cbs_nom = normalizar_percentual_reforma(json_legado['aliquota_cbs'])
                ref_origem_cbs = f'{ref_trad}.reforma_tributaria'
            elif aliquotas_ref['cbs'] is not None:
                aliq_cbs_nom = aliquotas_ref['cbs'].aliquota
                ref_origem_cbs = f'AliquotaIbsCbsVigencia#{aliquotas_ref["cbs"].pk}'

            if 'aliquota_ibs_estadual' in json_legado:
                aliq_ibs_uf_nom = normalizar_percentual_reforma(json_legado['aliquota_ibs_estadual'])
                ref_origem_ibs_uf = f'{ref_trad}.reforma_tributaria'
            elif aliquotas_ref['ibs_uf'] is not None:
                aliq_ibs_uf_nom = aliquotas_ref['ibs_uf'].aliquota
                ref_origem_ibs_uf = f'AliquotaIbsCbsVigencia#{aliquotas_ref["ibs_uf"].pk}'

            if 'aliquota_ibs_municipal' in json_legado:
                aliq_ibs_mun_nom = normalizar_percentual_reforma(json_legado['aliquota_ibs_municipal'])
                ref_origem_ibs_mun = f'{ref_trad}.reforma_tributaria'
            elif aliquotas_ref['ibs_municipal'] is not None:
                aliq_ibs_mun_nom = aliquotas_ref['ibs_municipal'].aliquota
                ref_origem_ibs_mun = f'AliquotaIbsCbsVigencia#{aliquotas_ref["ibs_municipal"].pk}'

            red_cbs = normalizar_percentual_reforma(json_legado.get('reducao_cbs'))
            red_ibs = normalizar_percentual_reforma(json_legado.get('reducao_ibs'))
            dif_cbs = normalizar_percentual_reforma(json_legado.get('diferimento_cbs'))
            dif_ibs = normalizar_percentual_reforma(json_legado.get('diferimento_ibs'))
            cred_pres_cbs = normalizar_percentual_reforma(json_legado.get('credito_presumido_cbs'))
            cred_pres_ibs = normalizar_percentual_reforma(json_legado.get('credito_presumido_ibs'))

            ded_icms_ref = bool(json_legado.get('deduzir_icms_base_ibs_cbs'))
            ded_pis_ref = bool(json_legado.get('deduzir_pis_base_ibs_cbs'))
            ded_cof_ref = bool(json_legado.get('deduzir_cofins_base_ibs_cbs'))
            ded_ipi_ref = bool(json_legado.get('deduzir_ipi_base_ibs_cbs'))
            ded_iss_ref = bool(json_legado.get('deduzir_iss_base_ibs_cbs'))
            permite_credito_dest = destinatario_elegivel_credito
            trace_reforma['vencedora'] = {
                'id': None,
                'origem': 'JSON_LEGADO',
                'nome': f'JSON legado de {ref_trad}',
                'cst': cst_ref,
                'classificacao_tributaria': cclass_ref,
                'score': 0,
                'prioridade': 0,
                'motivos_match': ['Fallback retrocompatível para campo reforma_tributaria (JSONField)'],
                'fundamento_legal': '',
                **_vigencia_dict(vig_ini_trad, vig_fim_trad),
            }
        elif any(aliquotas_ref.values()):
            # Mesmo sem regra específica, permite cálculo por tabela vigente de alíquotas de referência
            origem_reforma = 'TABELA_ALIQUOTAS_VIGENTE'
            if aliquotas_ref['cbs'] is not None:
                aliq_cbs_nom = aliquotas_ref['cbs'].aliquota
                ref_origem_cbs = f'AliquotaIbsCbsVigencia#{aliquotas_ref["cbs"].pk}'
            if aliquotas_ref['ibs_uf'] is not None:
                aliq_ibs_uf_nom = aliquotas_ref['ibs_uf'].aliquota
                ref_origem_ibs_uf = f'AliquotaIbsCbsVigencia#{aliquotas_ref["ibs_uf"].pk}'
            if aliquotas_ref['ibs_municipal'] is not None:
                aliq_ibs_mun_nom = aliquotas_ref['ibs_municipal'].aliquota
                ref_origem_ibs_mun = f'AliquotaIbsCbsVigencia#{aliquotas_ref["ibs_municipal"].pk}'
            permite_credito_dest = destinatario_elegivel_credito

    # Deduções na base de IBS/CBS (por fora dos tributos excluídos conforme regra parametrizada)
    deducoes_ref: list[dict[str, str]] = []
    total_deducoes_ref = ZERO
    for flag, nome_t, val_t in (
        (ded_icms_ref, 'ICMS', valor_icms),
        (ded_pis_ref, 'PIS', valor_pis),
        (ded_cof_ref, 'COFINS', valor_cofins),
        (ded_ipi_ref, 'IPI', valor_ipi),
        (ded_iss_ref, 'ISS', valor_iss_efetivo),
    ):
        if flag and val_t > ZERO:
            deducoes_ref.append({'tributo_ou_item': nome_t, 'valor': _fmt2(val_t)})
            total_deducoes_ref += val_t

    cbs_ativa = calendario.cbs_ativa if calendario is not None else (aliq_cbs_nom is not None)
    ibs_ativo = calendario.ibs_ativo if calendario is not None else (
        aliq_ibs_uf_nom is not None or aliq_ibs_mun_nom is not None
    )
    is_ativo = calendario.is_ativo if calendario is not None else (aliquota_is_obj is not None)
    compensavel = bool(calendario.compensavel_com_tributos_atuais) if calendario is not None else False

    mem_cbs = _calcular_tributo_reforma_ad_valorem(
        tributo='CBS',
        ativo_no_calendario=cbs_ativa,
        isento_ou_imune=cst_isento_ou_imune,
        calendario=calendario,
        campo_fator='fator_cbs',
        base_bruta=base_operacao,
        deducoes=deducoes_ref,
        total_deducoes=total_deducoes_ref,
        aliquota_nominal=aliq_cbs_nom,
        reducao_pct=red_cbs,
        diferimento_pct=dif_cbs,
        credito_presumido_pct=cred_pres_cbs,
        cst_codigo=cst_ref,
        cclass_codigo=cclass_ref,
        permite_credito_dest=permite_credito_dest,
        compensavel=compensavel,
        referencia_origem=ref_origem_cbs,
        fundamento_legal=fundamento_ref or (aliquotas_ref['cbs'].fundamento_legal if aliquotas_ref['cbs'] else ''),
        vigencia_inicio=vig_ini_ref or (aliquotas_ref['cbs'].vigencia_inicio if aliquotas_ref['cbs'] else None),
        vigencia_fim=vig_fim_ref or (aliquotas_ref['cbs'].vigencia_fim if aliquotas_ref['cbs'] else None),
    )
    mem_ibs_uf = _calcular_tributo_reforma_ad_valorem(
        tributo='IBS_UF',
        ativo_no_calendario=ibs_ativo,
        isento_ou_imune=cst_isento_ou_imune,
        calendario=calendario,
        campo_fator='fator_ibs_uf',
        base_bruta=base_operacao,
        deducoes=deducoes_ref,
        total_deducoes=total_deducoes_ref,
        aliquota_nominal=aliq_ibs_uf_nom,
        reducao_pct=red_ibs,
        diferimento_pct=dif_ibs,
        credito_presumido_pct=cred_pres_ibs,
        cst_codigo=cst_ref,
        cclass_codigo=cclass_ref,
        permite_credito_dest=permite_credito_dest,
        compensavel=compensavel,
        referencia_origem=ref_origem_ibs_uf,
        fundamento_legal=fundamento_ref or (aliquotas_ref['ibs_uf'].fundamento_legal if aliquotas_ref['ibs_uf'] else ''),
        vigencia_inicio=vig_ini_ref or (aliquotas_ref['ibs_uf'].vigencia_inicio if aliquotas_ref['ibs_uf'] else None),
        vigencia_fim=vig_fim_ref or (aliquotas_ref['ibs_uf'].vigencia_fim if aliquotas_ref['ibs_uf'] else None),
    )
    mem_ibs_mun = _calcular_tributo_reforma_ad_valorem(
        tributo='IBS_MUNICIPAL',
        ativo_no_calendario=ibs_ativo,
        isento_ou_imune=cst_isento_ou_imune,
        calendario=calendario,
        campo_fator='fator_ibs_municipal',
        base_bruta=base_operacao,
        deducoes=deducoes_ref,
        total_deducoes=total_deducoes_ref,
        aliquota_nominal=aliq_ibs_mun_nom,
        reducao_pct=red_ibs,
        diferimento_pct=dif_ibs,
        credito_presumido_pct=cred_pres_ibs,
        cst_codigo=cst_ref,
        cclass_codigo=cclass_ref,
        permite_credito_dest=permite_credito_dest,
        compensavel=compensavel,
        referencia_origem=ref_origem_ibs_mun,
        fundamento_legal=fundamento_ref or (
            aliquotas_ref['ibs_municipal'].fundamento_legal if aliquotas_ref['ibs_municipal'] else ''
        ),
        vigencia_inicio=vig_ini_ref or (
            aliquotas_ref['ibs_municipal'].vigencia_inicio if aliquotas_ref['ibs_municipal'] else None
        ),
        vigencia_fim=vig_fim_ref or (
            aliquotas_ref['ibs_municipal'].vigencia_fim if aliquotas_ref['ibs_municipal'] else None
        ),
    )
    memoria_tributos.extend([mem_cbs, mem_ibs_uf, mem_ibs_mun])

    # Imposto Seletivo (IS)
    base_is = max(ZERO, base_operacao - total_deducoes_ref)
    if not is_ativo:
        mem_is = _entrada_memoria(
            tributo='IS',
            bloco='REFORMA',
            aplicavel=False,
            motivo_nao_aplicacao='INATIVO_NO_CALENDARIO_TRANSICAO',
            base_bruta=base_operacao,
            deducoes_exclusoes=deducoes_ref,
            total_deducoes=total_deducoes_ref,
            base_calculo=base_is,
            referencia_origem=(
                f'AliquotaImpostoSeletivoVigencia#{aliquota_is_obj.pk}' if aliquota_is_obj else ''
            ),
            fundamento_legal=aliquota_is_obj.fundamento_legal if aliquota_is_obj else '',
            vigencia_inicio=aliquota_is_obj.vigencia_inicio if aliquota_is_obj else None,
            vigencia_fim=aliquota_is_obj.vigencia_fim if aliquota_is_obj else None,
        )
    elif aliquota_is_obj is None:
        mem_is = _entrada_memoria(
            tributo='IS',
            bloco='REFORMA',
            aplicavel=False,
            motivo_nao_aplicacao='SEM_INCIDENCIA_DE_IS_PARA_ESCOPO',
            base_bruta=base_operacao,
            deducoes_exclusoes=deducoes_ref,
            total_deducoes=total_deducoes_ref,
            base_calculo=base_is,
        )
    else:
        aliq_is_av = _d(aliquota_is_obj.aliquota_ad_valorem)
        val_is_esp = aliquota_is_obj.valor_especifico_unidade
        parcela_av = ZERO
        parcela_esp = ZERO
        if aliquota_is_obj.modalidade_calculo in (
            AliquotaImpostoSeletivoVigencia.ModalidadeCalculo.AD_VALOREM,
            AliquotaImpostoSeletivoVigencia.ModalidadeCalculo.MISTA,
        ):
            parcela_av = _q2(base_is * aliq_is_av / CEM)
        if aliquota_is_obj.modalidade_calculo in (
            AliquotaImpostoSeletivoVigencia.ModalidadeCalculo.ESPECIFICA,
            AliquotaImpostoSeletivoVigencia.ModalidadeCalculo.MISTA,
        ) and val_is_esp is not None:
            parcela_esp = _q2(item.quantidade * val_is_esp)
        valor_is = _q2(parcela_av + parcela_esp)
        mem_is = _entrada_memoria(
            tributo='IS',
            bloco='REFORMA',
            aplicavel=valor_is > ZERO,
            motivo_nao_aplicacao='' if valor_is > ZERO else 'VALOR_CALCULADO_ZERO',
            base_bruta=base_operacao,
            deducoes_exclusoes=deducoes_ref,
            total_deducoes=total_deducoes_ref,
            base_calculo=base_is,
            aliquota_nominal=aliq_is_av,
            aliquota_efetiva=aliq_is_av,
            valor_bruto_tributo=valor_is,
            valor_tributo=valor_is,
            valor_especifico_unidade=val_is_esp,
            unidade_tributavel=aliquota_is_obj.unidade_tributavel,
            referencia_origem=f'AliquotaImpostoSeletivoVigencia#{aliquota_is_obj.pk}',
            fundamento_legal=aliquota_is_obj.fundamento_legal,
            vigencia_inicio=aliquota_is_obj.vigencia_inicio,
            vigencia_fim=aliquota_is_obj.vigencia_fim,
        )
    memoria_tributos.append(mem_is)

    # Consolidação do item
    total_atuais = sum(
        (_d(m['valor_tributo']) for m in memoria_tributos if m['bloco'] == 'ATUAL'),
        ZERO,
    )
    total_reforma_bruto = sum(
        (_d(m['valor_tributo']) for m in memoria_tributos if m['bloco'] == 'REFORMA'),
        ZERO,
    )
    total_reforma_compensavel = sum(
        (
            _d(m['valor_tributo'])
            for m in memoria_tributos
            if m['bloco'] == 'REFORMA' and m['compensavel_com_tributos_atuais']
        ),
        ZERO,
    )
    total_reforma_efetivo = max(ZERO, total_reforma_bruto - total_reforma_compensavel)
    carga_efetiva = total_atuais + total_reforma_efetivo
    total_creditos_dest = sum(
        (_d(m['valor_credito_destinatario_estimado']) for m in memoria_tributos),
        ZERO,
    )

    return {
        'indice': indice,
        'referencia': item.referencia or f'ITEM-{indice + 1}',
        'produto_id': item.produto_id,
        'ncm': normalize_ncm(item.ncm),
        'quantidade': _fmt4(item.quantidade),
        'base_operacao': _fmt2(base_operacao),
        'origem_reforma': origem_reforma,
        'trace_decisao': {
            'regra_tradicional': trace_trad,
            'regra_reforma': trace_reforma,
            'aliquota_is': trace_is,
            'aliquotas_referencia_ibs_cbs': {
                'cbs_id': aliquotas_ref['cbs'].pk if aliquotas_ref['cbs'] else None,
                'ibs_uf_id': aliquotas_ref['ibs_uf'].pk if aliquotas_ref['ibs_uf'] else None,
                'ibs_municipal_id': (
                    aliquotas_ref['ibs_municipal'].pk if aliquotas_ref['ibs_municipal'] else None
                ),
            },
        },
        'memoria_calculo': memoria_tributos,
        'totais_item': {
            'total_tributos_atuais': _fmt2(total_atuais),
            'total_tributos_reforma_bruto': _fmt2(total_reforma_bruto),
            'total_reforma_compensavel': _fmt2(total_reforma_compensavel),
            'total_tributos_reforma_efetivo': _fmt2(total_reforma_efetivo),
            'carga_tributaria_efetiva': _fmt2(carga_efetiva),
            'carga_percentual': (
                _fmt4(carga_efetiva * CEM / base_operacao) if base_operacao > ZERO else _fmt4(ZERO)
            ),
            'total_credito_destinatario_estimado': _fmt2(total_creditos_dest),
        },
    }


def executar_motor_dual_tax(ctx: ContextoOperacaoDualTax) -> dict[str, Any]:
    """Executa o motor Dual-Tax completo para uma operação em uma `data_operacao` específica."""
    calendario, trace_calendario = _selecionar_calendario_com_trace(
        ctx.data_operacao,
        ctx.empresa_id,
    )
    cenario, trace_cenario = _selecionar_cenario_tradicional_com_trace(ctx)
    aliquota_uf_dest = resolver_aliquota_icms_uf_vigente(_norm_uf(ctx.uf_destino), ctx.data_operacao)

    alertas: list[str] = []
    if calendario is None:
        alertas.append(
            f'Nenhum CalendarioTransicaoReforma ativo encontrado para {ctx.data_operacao.isoformat()}; '
            'fatores de transição não parametrizados assumiram incidência integral das regras vigentes.'
        )

    itens_resultado: list[dict[str, Any]] = []
    soma_base = ZERO
    soma_atuais = ZERO
    soma_ref_bruto = ZERO
    soma_ref_comp = ZERO
    soma_ref_efet = ZERO
    soma_cred_dest = ZERO
    resumo_por_tributo: dict[str, Decimal] = {}

    for idx, item in enumerate(ctx.itens):
        res_item = _avaliar_item_dual_tax(
            ctx,
            item,
            indice=idx,
            cenario=cenario,
            calendario=calendario,
            aliquota_uf_dest=aliquota_uf_dest,
        )
        itens_resultado.append(res_item)
        soma_base += _d(res_item['base_operacao'])
        soma_atuais += _d(res_item['totais_item']['total_tributos_atuais'])
        soma_ref_bruto += _d(res_item['totais_item']['total_tributos_reforma_bruto'])
        soma_ref_comp += _d(res_item['totais_item']['total_reforma_compensavel'])
        soma_ref_efet += _d(res_item['totais_item']['total_tributos_reforma_efetivo'])
        soma_cred_dest += _d(res_item['totais_item']['total_credito_destinatario_estimado'])
        for mem in res_item['memoria_calculo']:
            t = mem['tributo']
            resumo_por_tributo[t] = resumo_por_tributo.get(t, ZERO) + _d(mem['valor_tributo'])

    carga_total = soma_atuais + soma_ref_efet
    carga_pct = (carga_total * CEM / soma_base) if soma_base > ZERO else ZERO

    return {
        'data_operacao': ctx.data_operacao.isoformat(),
        'contexto': {
            'direcao': ctx.direcao,
            'empresa_id': ctx.empresa_id,
            'cenario_id': ctx.cenario_id,
            'regime_emitente': _norm_regime(ctx.regime_emitente),
            'regime_destinatario': _norm_regime(ctx.regime_destinatario),
            'uf_origem': _norm_uf(ctx.uf_origem),
            'uf_destino': _norm_uf(ctx.uf_destino),
            'municipio_destino_ibge': _norm_ibge(ctx.municipio_destino_ibge),
            'destinatario_contribuinte': (ctx.destinatario_contribuinte or '').strip().upper(),
            'consumidor_final': ctx.consumidor_final,
            'tipo_operacao': (ctx.tipo_operacao or '').strip().upper(),
        },
        'alertas': alertas,
        'trace_global': {
            'calendario_transicao': trace_calendario,
            'cenario_tradicional': trace_cenario,
            'aliquota_icms_uf_destino': (
                {
                    'id': aliquota_uf_dest.pk,
                    'uf': aliquota_uf_dest.uf,
                    'aliquota_interna': _fmt4(aliquota_uf_dest.aliquota_interna),
                    'aliquota_interestadual': _fmt4(aliquota_uf_dest.aliquota_interestadual),
                    'aliquota_fcp': (
                        _fmt4(aliquota_uf_dest.aliquota_fcp)
                        if aliquota_uf_dest.aliquota_fcp is not None
                        else None
                    ),
                    'usa_base_dupla': aliquota_uf_dest.usa_base_dupla,
                    **_vigencia_dict(aliquota_uf_dest.vigencia_inicio, aliquota_uf_dest.vigencia_fim),
                }
                if aliquota_uf_dest
                else None
            ),
        },
        'itens': itens_resultado,
        'totais_operacao': {
            'base_operacao_total': _fmt2(soma_base),
            'total_tributos_atuais': _fmt2(soma_atuais),
            'total_tributos_reforma_bruto': _fmt2(soma_ref_bruto),
            'total_reforma_compensavel': _fmt2(soma_ref_comp),
            'total_tributos_reforma_efetivo': _fmt2(soma_ref_efet),
            'carga_tributaria_efetiva': _fmt2(carga_total),
            'carga_percentual': _fmt4(carga_pct),
            'total_credito_destinatario_estimado': _fmt2(soma_cred_dest),
            'por_tributo': {k: _fmt2(v) for k, v in resumo_por_tributo.items()},
        },
    }


def simular_operacao_dual_tax_multi_ano(
    *,
    base_contexto: ContextoOperacaoDualTax,
    datas_comparacao: list[date] | None = None,
) -> dict[str, Any]:
    """
    Executa simulação em data única ou comparativo multi-ano (ex.: 2026, 2027, 2029, 2033).
    """
    datas_alvo = list(datas_comparacao) if datas_comparacao else [base_contexto.data_operacao]
    # Remove duplicadas preservando ordem
    datas_unicas: list[date] = []
    for dt in datas_alvo:
        if dt not in datas_unicas:
            datas_unicas.append(dt)

    resultados: list[dict[str, Any]] = []
    for dt in datas_unicas:
        ctx_dt = ContextoOperacaoDualTax(
            data_operacao=dt,
            direcao=base_contexto.direcao,
            empresa_id=base_contexto.empresa_id,
            cenario_id=base_contexto.cenario_id,
            regime_emitente=base_contexto.regime_emitente,
            regime_destinatario=base_contexto.regime_destinatario,
            uf_origem=base_contexto.uf_origem,
            uf_destino=base_contexto.uf_destino,
            municipio_destino_ibge=base_contexto.municipio_destino_ibge,
            destinatario_contribuinte=base_contexto.destinatario_contribuinte,
            consumidor_final=base_contexto.consumidor_final,
            tipo_operacao=base_contexto.tipo_operacao,
            fornecedor_id=base_contexto.fornecedor_id,
            cfop_origem=base_contexto.cfop_origem,
            itens=base_contexto.itens,
        )
        resultados.append(executar_motor_dual_tax(ctx_dt))

    carga_ref_base = _d(resultados[0]['totais_operacao']['carga_tributaria_efetiva'])
    comparativo: list[dict[str, Any]] = []
    for res in resultados:
        tot = res['totais_operacao']
        cal_v = res['trace_global']['calendario_transicao']['vencedor']
        carga_atual = _d(tot['carga_tributaria_efetiva'])
        delta = carga_atual - carga_ref_base
        delta_pct = (delta * CEM / carga_ref_base) if carga_ref_base > ZERO else ZERO
        comparativo.append(
            {
                'data_operacao': res['data_operacao'],
                'ano': int(res['data_operacao'][:4]),
                'calendario_nome': cal_v['nome'] if cal_v else '',
                'calendario_fase': cal_v['fase'] if cal_v else '',
                'total_tributos_atuais': tot['total_tributos_atuais'],
                'total_tributos_reforma_bruto': tot['total_tributos_reforma_bruto'],
                'total_reforma_compensavel': tot['total_reforma_compensavel'],
                'total_tributos_reforma_efetivo': tot['total_tributos_reforma_efetivo'],
                'carga_tributaria_efetiva': tot['carga_tributaria_efetiva'],
                'carga_percentual': tot['carga_percentual'],
                'total_credito_destinatario_estimado': tot['total_credito_destinatario_estimado'],
                'delta_carga_vs_primeira_data': _fmt2(delta),
                'delta_percentual_vs_primeira_data': _fmt4(delta_pct),
                'por_tributo': tot['por_tributo'],
            },
        )

    return {
        'modo': 'COMPARATIVO_MULTI_ANO' if len(resultados) > 1 else 'DATA_UNICA',
        'datas_simuladas': [r['data_operacao'] for r in resultados],
        'comparativo_resumo': comparativo,
        'resultados_por_data': resultados,
    }
