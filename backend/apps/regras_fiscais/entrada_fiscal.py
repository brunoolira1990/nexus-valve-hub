"""Motor de avaliação fiscal read-only para itens da conferência de NF-e entrada."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, TypedDict

from apps.comercial.pricing import normalize_ncm
from apps.fiscal.models import ItemNFeEntradaConferencia, NFeEntradaConferencia
from apps.fiscal.services.imposto_item_xml import extrair_tributos_item
from apps.regras_fiscais.cst_icms_perspectiva import (
    normalizar_cst_icms_xml_para_entrada,
    obter_cst_icms_bruto_nf,
)
from apps.regras_fiscais.cst_ipi_perspectiva import normalizar_cst_ipi_xml_para_entrada
from apps.regras_fiscais.cst_pis_cofins_perspectiva import normalizar_cst_pis_cofins_xml_para_entrada
from apps.regras_fiscais.models import RegraFiscalEntrada

MSG_SEM_REGRA_FISCAL_ENTRADA = (
    'Não há regra fiscal de entrada configurada para este CFOP/NCM/UF. '
    'Cadastre uma regra ou valide com o fiscal.'
)

TOLERANCIA_ALIQUOTA = Decimal('0.01')
TOLERANCIA_VALOR = Decimal('0.01')


class DivergenciaFiscalDict(TypedDict):
    campo: str
    label: str
    esperado: str
    informado: str
    mensagem: str


class ImpostosSnapshotDict(TypedDict, total=False):
    cst_icms: str
    csosn: str
    modalidade_bc_icms: str
    aliquota_icms: str
    reducao_bc_icms: str
    motivo_desoneracao_icms: str
    codigo_beneficio_icms: str
    icms_st_aplicavel: str
    cst_icms_st: str
    aliquota_icms_st: str
    mva_st: str
    reducao_bc_st: str
    cst_ipi: str
    tipo_calculo_ipi: str
    aliquota_ipi: str
    valor_ipi_unidade: str
    enquadramento_ipi: str
    cst_pis: str
    tipo_calculo_pis: str
    aliquota_pis: str
    reducao_base_pis: str
    valor_minimo_pis_unidade: str
    aliquota_pis_st: str
    cst_cofins: str
    tipo_calculo_cofins: str
    aliquota_cofins: str
    reducao_base_cofins: str
    valor_minimo_cofins_unidade: str
    aliquota_cofins_st: str
    fcp_aplicavel: str
    aliquota_fcp: str
    aliquota_fcp_st: str
    reducao_bc_fcp: str
    valor_fcp_unidade: str
    origem_mercadoria: str
    base_icms: str
    valor_icms: str
    base_icms_st: str
    valor_icms_st: str
    valor_fcp: str
    valor_fcp_st: str
    base_ipi: str
    valor_ipi: str
    base_pis: str
    valor_pis: str
    base_cofins: str
    valor_cofins: str


class ResultadoFiscalEntradaOpcionalDict(TypedDict, total=False):
    tem_reforma_configurada: bool
    reforma_tributaria_esperada: dict[str, str]
    reforma_entrada: dict[str, Any]
    ajustes_fiscais_ativos: list[dict[str, Any]]
    total_ajustes_fiscais: int
    impostos_xml_originais: ImpostosSnapshotDict
    decisao_fiscal_confirmada: bool
    sugestao_fiscal: dict[str, Any]


class ResultadoFiscalEntradaDict(ResultadoFiscalEntradaOpcionalDict):
    status: str
    regra_generico: bool
    regra_id: int | None
    regra_nome: str
    regra_codigo: str
    descricao_cenario: str
    regra_score_especificidade: int
    regra_prioridade: int
    regra_match_motivos: list[str]
    severidade: str
    mensagens: list[str]
    movimenta_estoque: bool | None
    exige_certificado_fornecedor: bool | None
    permite_credito_fiscal: bool | None
    cfop_nf: str
    cfop_entrada_esperado: str
    ncm_nf: str
    cst_icms_nf: str
    csosn_nf: str
    cst_pis_nf: str
    cst_cofins_nf: str
    cst_ipi_nf: str
    impostos_nf: ImpostosSnapshotDict
    impostos_esperados: ImpostosSnapshotDict
    divergencias: list[DivergenciaFiscalDict]


@dataclass(frozen=True)
class ContextoFiscalEntrada:
    uf_origem: str = ''
    uf_destino: str = ''
    fornecedor_id: int | None = None
    tipo_operacao_fiscal: str = ''
    empresa_id: int | None = None
    erro_empresa: str = ''


@dataclass(frozen=True)
class EspecificidadeRegraEntrada:
    score: int
    motivos: list[str]


# Pontuação de especificidade (maior = regra mais específica).
SCORE_BASE_REGRA_GERAL = 10
SCORE_PRODUTO = 1000
SCORE_FORNECEDOR = 200
SCORE_NCM_EXATO = 500
SCORE_NCM_PREFIXO = 300
SCORE_CFOP_ORIGEM = 150
SCORE_UF_ORIGEM = 80
SCORE_UF_DESTINO = 80
SCORE_TIPO_OPERACAO = 100


class ResumoFiscalConferenciaDict(TypedDict):
    total_itens: int
    ok: int
    alerta: int
    sem_regra: int
    bloqueado: int
    movimenta_estoque: int
    exige_certificado_fornecedor: int
    ignorados: int
    uf_origem: str
    uf_destino: str


def _only_digits(value: str) -> str:
    return ''.join(c for c in (value or '') if c.isdigit())


def _norm_cfop(value: str) -> str:
    return _only_digits(value)


def _cfop_origem_regra(regra: RegraFiscalEntrada) -> str:
    return _norm_cfop((regra.cfop_origem or '').strip() or (regra.cfop or '').strip())


def _uf_from_party(party: dict[str, Any] | None) -> str:
    if not isinstance(party, dict):
        return ''
    for key in ('UF', 'uf'):
        val = party.get(key)
        if val:
            return str(val).strip().upper()[:2]
    for nest in ('enderEmit', 'enderDest', 'ender'):
        sub = party.get(nest)
        if isinstance(sub, dict):
            u = sub.get('UF') or sub.get('uf')
            if u:
                return str(u).strip().upper()[:2]
    return ''


def montar_contexto_fiscal_entrada(
    conferencia: NFeEntradaConferencia,
    empresa_id: int | None,
    *,
    derivar_tipo_operacao: bool = False,
) -> ContextoFiscalEntrada:
    """Contexto explícito por empresa; o tipo seguro é opt-in no legado."""
    nf = conferencia.nf_entrada_historica
    if not empresa_id or not nf.empresa_destinataria_id:
        erro_empresa = 'EMPRESA_NAO_IDENTIFICADA'
    elif empresa_id != nf.empresa_destinataria_id:
        erro_empresa = 'EMPRESA_DIVERGENTE'
    else:
        erro_empresa = ''
    # Consumo/ativo, industrialização/insumo e "outros" não determinam
    # uma operação fiscal inequívoca a partir da finalidade isolada.
    finalidades = NFeEntradaConferencia.FinalidadeEntrada
    tipos = RegraFiscalEntrada.TipoOperacaoFiscal
    operacoes = {
        finalidades.COMPRA_REVENDA: tipos.COMPRA,
        finalidades.DEVOLUCAO_VENDA: tipos.DEVOLUCAO_VENDA,
        finalidades.BONIFICACAO: tipos.BONIFICACAO,
        finalidades.FRETE_TRANSPORTE: tipos.FRETE_TRANSPORTE,
    }
    uf_origem = ''
    uf_destino = ''
    if nf.fornecedor_emitente_id and getattr(nf.fornecedor_emitente, 'uf', None):
        uf_origem = (nf.fornecedor_emitente.uf or '').strip().upper()[:2]
    if not uf_origem:
        uf_origem = _uf_from_party(nf.emit_json if isinstance(nf.emit_json, dict) else None)
    if nf.empresa_destinataria_id and getattr(nf.empresa_destinataria, 'uf', None):
        uf_destino = (nf.empresa_destinataria.uf or '').strip().upper()[:2]
    if not uf_destino:
        uf_destino = _uf_from_party(nf.dest_json if isinstance(nf.dest_json, dict) else None)
    fornecedor_id = nf.fornecedor_emitente_id
    return ContextoFiscalEntrada(
        uf_origem=uf_origem,
        uf_destino=uf_destino,
        fornecedor_id=fornecedor_id,
        tipo_operacao_fiscal=operacoes.get(conferencia.finalidade_entrada, '') if derivar_tipo_operacao else '',
        empresa_id=empresa_id,
        erro_empresa=erro_empresa,
    )


def _fmt_decimal(val: Decimal | None, *, casas: int = 2) -> str:
    if val is None:
        return ''
    q = Decimal('1').scaleb(-casas)
    return f'{val.quantize(q):.{casas}f}'


def _fmt_bool(val: bool | None) -> str:
    if val is None:
        return ''
    return 'sim' if val else 'nao'


def _dec_preenchido(val: Decimal | None) -> bool:
    return val is not None


def _str_preenchido(val: str | None) -> bool:
    return bool((val or '').strip())


def _dec_iguais(esperado: Decimal, informado: Decimal, tolerancia: Decimal) -> bool:
    return abs(esperado - informado) <= tolerancia


def _montar_impostos_nf(trib: dict[str, Any]) -> ImpostosSnapshotDict:
    csosn = str(trib.get('csosn') or trib.get('cst_icms_detalhe') or '').strip()
    cst_icms = str(trib.get('cst_icms') or '').strip()
    snap: ImpostosSnapshotDict = {}
    if cst_icms:
        snap['cst_icms'] = cst_icms
    if csosn:
        snap['csosn'] = csosn
    if trib.get('modalidade_bc_icms'):
        snap['modalidade_bc_icms'] = str(trib['modalidade_bc_icms']).strip()
    if trib.get('aliquota_icms') is not None:
        snap['aliquota_icms'] = _fmt_decimal(trib['aliquota_icms'])
    if trib.get('reducao_bc_icms') is not None:
        snap['reducao_bc_icms'] = _fmt_decimal(trib['reducao_bc_icms'])
    if trib.get('motivo_desoneracao_icms'):
        snap['motivo_desoneracao_icms'] = str(trib['motivo_desoneracao_icms']).strip()
    if trib.get('codigo_beneficio_icms'):
        snap['codigo_beneficio_icms'] = str(trib['codigo_beneficio_icms']).strip()
    if trib.get('icms_st_aplicavel_nf') is not None:
        snap['icms_st_aplicavel'] = _fmt_bool(bool(trib['icms_st_aplicavel_nf']))
    if trib.get('cst_icms_st_nf'):
        snap['cst_icms_st'] = str(trib['cst_icms_st_nf']).strip()
    if trib.get('aliquota_icms_st') is not None:
        snap['aliquota_icms_st'] = _fmt_decimal(trib['aliquota_icms_st'])
    if trib.get('mva_st') is not None:
        snap['mva_st'] = _fmt_decimal(trib['mva_st'])
    if trib.get('reducao_bc_st') is not None:
        snap['reducao_bc_st'] = _fmt_decimal(trib['reducao_bc_st'])
    if trib.get('fcp_presente_nf') is not None:
        snap['fcp_aplicavel'] = _fmt_bool(bool(trib.get('fcp_presente_nf')))
    if trib.get('aliquota_fcp') is not None:
        snap['aliquota_fcp'] = _fmt_decimal(trib['aliquota_fcp'])
    if trib.get('aliquota_fcp_st') is not None:
        snap['aliquota_fcp_st'] = _fmt_decimal(trib['aliquota_fcp_st'])
    if trib.get('reducao_bc_fcp') is not None:
        snap['reducao_bc_fcp'] = _fmt_decimal(trib['reducao_bc_fcp'])
    if trib.get('valor_fcp_unidade') is not None:
        snap['valor_fcp_unidade'] = _fmt_decimal(trib['valor_fcp_unidade'], casas=4)
    if trib.get('cst_ipi'):
        snap['cst_ipi'] = str(trib['cst_ipi']).strip()
    if trib.get('aliquota_ipi') is not None:
        snap['aliquota_ipi'] = _fmt_decimal(trib['aliquota_ipi'])
    if trib.get('valor_ipi_unidade') is not None:
        snap['valor_ipi_unidade'] = _fmt_decimal(trib['valor_ipi_unidade'], casas=4)
    if trib.get('enquadramento_ipi'):
        snap['enquadramento_ipi'] = str(trib['enquadramento_ipi']).strip()
    if trib.get('cst_pis'):
        snap['cst_pis'] = str(trib['cst_pis']).strip()
    if trib.get('aliquota_pis') is not None:
        snap['aliquota_pis'] = _fmt_decimal(trib['aliquota_pis'])
    if trib.get('reducao_base_pis') is not None:
        snap['reducao_base_pis'] = _fmt_decimal(trib['reducao_base_pis'])
    if trib.get('cst_cofins'):
        snap['cst_cofins'] = str(trib['cst_cofins']).strip()
    if trib.get('aliquota_cofins') is not None:
        snap['aliquota_cofins'] = _fmt_decimal(trib['aliquota_cofins'])
    if trib.get('reducao_base_cofins') is not None:
        snap['reducao_base_cofins'] = _fmt_decimal(trib['reducao_base_cofins'])
    return snap


def _divergencia(
    *,
    campo: str,
    label: str,
    esperado: str,
    informado: str,
    mensagem: str,
) -> DivergenciaFiscalDict:
    return {
        'campo': campo,
        'label': label,
        'esperado': esperado,
        'informado': informado or '—',
        'mensagem': mensagem,
    }


def _normalizar_cst_comparacao(val: str) -> str:
    """Remove zeros à esquerda para comparar códigos CST equivalentes (ex.: 060 vs 60)."""
    s = (val or '').strip()
    if not s:
        return ''
    digits = ''.join(ch for ch in s if ch.isdigit())
    if not digits:
        return s
    return digits.lstrip('0') or '0'


def _comparar_texto(
    *,
    campo: str,
    label: str,
    esperado: str,
    informado: str,
    informado_alt: str = '',
    normalizar_cst: bool = False,
) -> DivergenciaFiscalDict | None:
    exp = (esperado or '').strip()
    if not exp:
        return None
    at = (informado or '').strip()
    alt = (informado_alt or '').strip()
    if normalizar_cst:
        if _normalizar_cst_comparacao(exp) == _normalizar_cst_comparacao(at):
            return None
    elif exp == at or exp == alt:
        return None
    inf = at or alt or '—'
    return _divergencia(
        campo=campo,
        label=label,
        esperado=exp,
        informado=inf,
        mensagem=f'{label} divergente: esperado "{exp}", informado "{inf}".',
    )


def _comparar_decimal(
    *,
    campo: str,
    label: str,
    esperado: Decimal,
    informado: Decimal | None,
    tolerancia: Decimal,
    sufixo: str = '%',
) -> DivergenciaFiscalDict | None:
    if informado is None:
        return _divergencia(
            campo=campo,
            label=label,
            esperado=_fmt_decimal(esperado),
            informado='—',
            mensagem=f'{label} divergente: esperado {_fmt_decimal(esperado)}{sufixo}, NF sem valor.',
        )
    if _dec_iguais(esperado, informado, tolerancia):
        return None
    esp = _fmt_decimal(esperado)
    inf = _fmt_decimal(informado)
    return _divergencia(
        campo=campo,
        label=label,
        esperado=esp,
        informado=inf,
        mensagem=f'{label} divergente: esperado {esp}{sufixo}, informado {inf}{sufixo}.',
    )


def _nf_tem_fcp(trib: dict[str, Any]) -> bool:
    return bool(trib.get('fcp_presente_nf'))


def _comparar_fcp_aplicavel(
    regra: RegraFiscalEntrada,
    trib: dict[str, Any],
) -> DivergenciaFiscalDict | None:
    if regra.fcp_aplicavel is None:
        return None
    nf_fcp = _nf_tem_fcp(trib)
    if regra.fcp_aplicavel == nf_fcp:
        return None
    esp = _fmt_bool(regra.fcp_aplicavel)
    inf = _fmt_bool(nf_fcp)
    return _divergencia(
        campo='fcp_aplicavel',
        label='FCP aplicável',
        esperado=esp,
        informado=inf,
        mensagem=f'FCP divergente: regra indica "{esp}", NF indica presença de FCP "{inf}".',
    )


def _comparar_decimal_fcp(
    *,
    campo: str,
    label: str,
    esperado: Decimal,
    trib: dict[str, Any],
    chave_nf: str,
    tolerancia: Decimal,
    sufixo: str = '%',
) -> DivergenciaFiscalDict | None:
    informado = trib.get(chave_nf)
    if informado is None and not _nf_tem_fcp(trib):
        return _divergencia(
            campo=campo,
            label=label,
            esperado=_fmt_decimal(esperado),
            informado='—',
            mensagem=(
                f'{label}: regra configurada ({_fmt_decimal(esperado)}{sufixo}), '
                'mas a NF não informa FCP no XML para comparar.'
            ),
        )
    return _comparar_decimal(
        campo=campo,
        label=label,
        esperado=esperado,
        informado=informado,
        tolerancia=tolerancia,
        sufixo=sufixo,
    )


def _comparar_icms_st(
    regra: RegraFiscalEntrada,
    trib: dict[str, Any],
) -> DivergenciaFiscalDict | None:
    if regra.icms_st_aplicavel is None:
        return None
    nf_st = bool(trib.get('icms_st_aplicavel_nf'))
    if regra.icms_st_aplicavel == nf_st:
        return None
    esp = _fmt_bool(regra.icms_st_aplicavel)
    inf = _fmt_bool(nf_st)
    return _divergencia(
        campo='icms_st_aplicavel',
        label='ICMS ST aplicável',
        esperado=esp,
        informado=inf,
        mensagem=f'ICMS ST divergente: regra indica "{esp}", NF indica "{inf}".',
    )


def _montar_impostos_esperados(regra: RegraFiscalEntrada) -> ImpostosSnapshotDict:
    snap: ImpostosSnapshotDict = {}
    if _str_preenchido(regra.cst_icms_esperado):
        snap['cst_icms'] = regra.cst_icms_esperado.strip()
    if _str_preenchido(regra.csosn_esperado):
        snap['csosn'] = regra.csosn_esperado.strip()
    if _str_preenchido(regra.modalidade_bc_icms):
        snap['modalidade_bc_icms'] = regra.modalidade_bc_icms.strip()
    if _dec_preenchido(regra.aliquota_icms):
        snap['aliquota_icms'] = _fmt_decimal(regra.aliquota_icms)
    if _dec_preenchido(regra.reducao_bc_icms):
        snap['reducao_bc_icms'] = _fmt_decimal(regra.reducao_bc_icms)
    if _str_preenchido(regra.motivo_desoneracao_icms):
        snap['motivo_desoneracao_icms'] = regra.motivo_desoneracao_icms.strip()
    if _str_preenchido(regra.codigo_beneficio_icms):
        snap['codigo_beneficio_icms'] = regra.codigo_beneficio_icms.strip()
    if regra.icms_st_aplicavel is not None:
        snap['icms_st_aplicavel'] = _fmt_bool(regra.icms_st_aplicavel)
    if _str_preenchido(regra.cst_icms_st_esperado):
        snap['cst_icms_st'] = regra.cst_icms_st_esperado.strip()
    if _dec_preenchido(regra.aliquota_icms_st):
        snap['aliquota_icms_st'] = _fmt_decimal(regra.aliquota_icms_st)
    if _dec_preenchido(regra.mva_st):
        snap['mva_st'] = _fmt_decimal(regra.mva_st)
    if _dec_preenchido(regra.reducao_bc_st):
        snap['reducao_bc_st'] = _fmt_decimal(regra.reducao_bc_st)
    if regra.fcp_aplicavel is not None:
        snap['fcp_aplicavel'] = _fmt_bool(regra.fcp_aplicavel)
    if _dec_preenchido(regra.aliquota_fcp):
        snap['aliquota_fcp'] = _fmt_decimal(regra.aliquota_fcp)
    if _dec_preenchido(regra.aliquota_fcp_st):
        snap['aliquota_fcp_st'] = _fmt_decimal(regra.aliquota_fcp_st)
    if _dec_preenchido(regra.reducao_bc_fcp):
        snap['reducao_bc_fcp'] = _fmt_decimal(regra.reducao_bc_fcp)
    if _dec_preenchido(regra.valor_fcp_unidade):
        snap['valor_fcp_unidade'] = _fmt_decimal(regra.valor_fcp_unidade, casas=4)
    if _str_preenchido(regra.cst_ipi_esperado):
        snap['cst_ipi'] = regra.cst_ipi_esperado.strip()
    if _str_preenchido(regra.tipo_calculo_ipi):
        snap['tipo_calculo_ipi'] = regra.tipo_calculo_ipi.strip()
    if _dec_preenchido(regra.aliquota_ipi):
        snap['aliquota_ipi'] = _fmt_decimal(regra.aliquota_ipi)
    if _dec_preenchido(regra.valor_ipi_unidade):
        snap['valor_ipi_unidade'] = _fmt_decimal(regra.valor_ipi_unidade, casas=4)
    if _str_preenchido(regra.enquadramento_ipi):
        snap['enquadramento_ipi'] = regra.enquadramento_ipi.strip()
    if _str_preenchido(regra.cst_pis_esperado):
        snap['cst_pis'] = regra.cst_pis_esperado.strip()
    if _str_preenchido(regra.tipo_calculo_pis):
        snap['tipo_calculo_pis'] = regra.tipo_calculo_pis.strip()
    if _dec_preenchido(regra.aliquota_pis):
        snap['aliquota_pis'] = _fmt_decimal(regra.aliquota_pis)
    if _dec_preenchido(regra.reducao_base_pis):
        snap['reducao_base_pis'] = _fmt_decimal(regra.reducao_base_pis)
    if _dec_preenchido(regra.valor_minimo_pis_unidade):
        snap['valor_minimo_pis_unidade'] = _fmt_decimal(regra.valor_minimo_pis_unidade, casas=4)
    if _dec_preenchido(regra.aliquota_pis_st):
        snap['aliquota_pis_st'] = _fmt_decimal(regra.aliquota_pis_st)
    if _str_preenchido(regra.cst_cofins_esperado):
        snap['cst_cofins'] = regra.cst_cofins_esperado.strip()
    if _str_preenchido(regra.tipo_calculo_cofins):
        snap['tipo_calculo_cofins'] = regra.tipo_calculo_cofins.strip()
    if _dec_preenchido(regra.aliquota_cofins):
        snap['aliquota_cofins'] = _fmt_decimal(regra.aliquota_cofins)
    if _dec_preenchido(regra.reducao_base_cofins):
        snap['reducao_base_cofins'] = _fmt_decimal(regra.reducao_base_cofins)
    if _dec_preenchido(regra.valor_minimo_cofins_unidade):
        snap['valor_minimo_cofins_unidade'] = _fmt_decimal(
            regra.valor_minimo_cofins_unidade,
            casas=4,
        )
    if _dec_preenchido(regra.aliquota_cofins_st):
        snap['aliquota_cofins_st'] = _fmt_decimal(regra.aliquota_cofins_st)
    return snap


def _comparar_cst_icms_e_csosn(
    regra: RegraFiscalEntrada,
    trib: dict[str, Any],
    add,
) -> None:
    """
    CST (regime normal) e CSOSN (Simples) são mutuamente exclusivos no XML.
    Não cruzar valores entre os campos na comparação.
    """
    cst_nf = str(trib.get('cst_icms') or '').strip()
    csosn_nf = str(trib.get('csosn') or '').strip()
    cst_bruto_nf = obter_cst_icms_bruto_nf(trib)

    if _str_preenchido(regra.cst_icms_esperado):
        add(
            _comparar_texto(
                campo='cst_icms',
                label='CST ICMS',
                esperado=regra.cst_icms_esperado,
                informado=normalizar_cst_icms_xml_para_entrada(cst_bruto_nf) if cst_bruto_nf else '',
                normalizar_cst=True,
            ),
        )

    if _str_preenchido(regra.csosn_esperado):
        if csosn_nf:
            add(
                _comparar_texto(
                    campo='csosn',
                    label='CSOSN',
                    esperado=regra.csosn_esperado,
                    informado=csosn_nf,
                    normalizar_cst=True,
                ),
            )
        elif not cst_nf:
            add(
                _comparar_texto(
                    campo='csosn',
                    label='CSOSN',
                    esperado=regra.csosn_esperado,
                    informado='',
                    normalizar_cst=True,
                ),
            )


def _comparar_divergencias_cst_regra(
    regra: RegraFiscalEntrada,
    trib: dict[str, Any],
) -> list[DivergenciaFiscalDict]:
    """Compara somente campos CST/CSOSN para ranqueamento de regras candidatas."""
    divergencias: list[DivergenciaFiscalDict] = []

    def add(div: DivergenciaFiscalDict | None) -> None:
        if div:
            divergencias.append(div)

    _comparar_cst_icms_e_csosn(regra, trib, add)
    add(
        _comparar_texto(
            campo='cst_icms_st',
            label='CST ICMS ST',
            esperado=regra.cst_icms_st_esperado,
            informado=str(trib.get('cst_icms_st_nf') or ''),
            normalizar_cst=True,
        ),
    )
    add(
        _comparar_texto(
            campo='cst_ipi',
            label='CST IPI',
            esperado=regra.cst_ipi_esperado,
            informado=normalizar_cst_ipi_xml_para_entrada(str(trib.get('cst_ipi') or '')),
            normalizar_cst=True,
        ),
    )
    add(
        _comparar_texto(
            campo='cst_pis',
            label='CST PIS',
            esperado=regra.cst_pis_esperado,
            informado=normalizar_cst_pis_cofins_xml_para_entrada(str(trib.get('cst_pis') or '')),
            normalizar_cst=True,
        ),
    )
    add(
        _comparar_texto(
            campo='cst_cofins',
            label='CST COFINS',
            esperado=regra.cst_cofins_esperado,
            informado=normalizar_cst_pis_cofins_xml_para_entrada(str(trib.get('cst_cofins') or '')),
            normalizar_cst=True,
        ),
    )
    return divergencias


def _contar_divergencias_cst(regra: RegraFiscalEntrada, trib: dict[str, Any]) -> int:
    """Conta divergências de CST entre a regra e os tributos do item."""
    return len(_comparar_divergencias_cst_regra(regra, trib))


def _comparar_impostos_regra(
    regra: RegraFiscalEntrada,
    trib: dict[str, Any],
) -> list[DivergenciaFiscalDict]:
    divergencias: list[DivergenciaFiscalDict] = []

    def add(div: DivergenciaFiscalDict | None) -> None:
        if div:
            divergencias.append(div)

    _comparar_cst_icms_e_csosn(regra, trib, add)
    add(
        _comparar_texto(
            campo='modalidade_bc_icms',
            label='Modalidade BC ICMS',
            esperado=regra.modalidade_bc_icms,
            informado=str(trib.get('modalidade_bc_icms') or ''),
        ),
    )
    if _dec_preenchido(regra.aliquota_icms):
        add(
            _comparar_decimal(
                campo='aliquota_icms',
                label='Alíquota ICMS',
                esperado=regra.aliquota_icms,
                informado=trib.get('aliquota_icms'),
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    if _dec_preenchido(regra.reducao_bc_icms):
        add(
            _comparar_decimal(
                campo='reducao_bc_icms',
                label='Redução BC ICMS',
                esperado=regra.reducao_bc_icms,
                informado=trib.get('reducao_bc_icms'),
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    add(
        _comparar_texto(
            campo='motivo_desoneracao_icms',
            label='Motivo desoneração ICMS',
            esperado=regra.motivo_desoneracao_icms,
            informado=str(trib.get('motivo_desoneracao_icms') or ''),
        ),
    )
    add(
        _comparar_texto(
            campo='codigo_beneficio_icms',
            label='Código benefício ICMS',
            esperado=regra.codigo_beneficio_icms,
            informado=str(trib.get('codigo_beneficio_icms') or ''),
        ),
    )
    add(_comparar_icms_st(regra, trib))
    add(
        _comparar_texto(
            campo='cst_icms_st',
            label='CST ICMS ST',
            esperado=regra.cst_icms_st_esperado,
            informado=str(trib.get('cst_icms_st_nf') or ''),
            normalizar_cst=True,
        ),
    )
    if _dec_preenchido(regra.aliquota_icms_st):
        add(
            _comparar_decimal(
                campo='aliquota_icms_st',
                label='Alíquota ICMS ST',
                esperado=regra.aliquota_icms_st,
                informado=trib.get('aliquota_icms_st'),
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    if _dec_preenchido(regra.mva_st):
        add(
            _comparar_decimal(
                campo='mva_st',
                label='MVA ST',
                esperado=regra.mva_st,
                informado=trib.get('mva_st'),
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    if _dec_preenchido(regra.reducao_bc_st):
        add(
            _comparar_decimal(
                campo='reducao_bc_st',
                label='Redução BC ST',
                esperado=regra.reducao_bc_st,
                informado=trib.get('reducao_bc_st'),
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    add(_comparar_fcp_aplicavel(regra, trib))
    if _dec_preenchido(regra.aliquota_fcp):
        add(
            _comparar_decimal_fcp(
                campo='aliquota_fcp',
                label='Alíquota FCP',
                esperado=regra.aliquota_fcp,
                trib=trib,
                chave_nf='aliquota_fcp',
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    if _dec_preenchido(regra.aliquota_fcp_st):
        add(
            _comparar_decimal_fcp(
                campo='aliquota_fcp_st',
                label='Alíquota FCP ST',
                esperado=regra.aliquota_fcp_st,
                trib=trib,
                chave_nf='aliquota_fcp_st',
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    if _dec_preenchido(regra.reducao_bc_fcp):
        add(
            _comparar_decimal_fcp(
                campo='reducao_bc_fcp',
                label='Redução BC FCP',
                esperado=regra.reducao_bc_fcp,
                trib=trib,
                chave_nf='reducao_bc_fcp',
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    if _dec_preenchido(regra.valor_fcp_unidade):
        add(
            _comparar_decimal_fcp(
                campo='valor_fcp_unidade',
                label='Valor FCP por unidade',
                esperado=regra.valor_fcp_unidade,
                trib=trib,
                chave_nf='valor_fcp_unidade',
                tolerancia=TOLERANCIA_VALOR,
                sufixo='',
            ),
        )
    add(
        _comparar_texto(
            campo='cst_ipi',
            label='CST IPI',
            esperado=regra.cst_ipi_esperado,
            informado=normalizar_cst_ipi_xml_para_entrada(str(trib.get('cst_ipi') or '')),
            normalizar_cst=True,
        ),
    )
    add(
        _comparar_texto(
            campo='tipo_calculo_ipi',
            label='Tipo cálculo IPI',
            esperado=regra.tipo_calculo_ipi,
            informado=str(trib.get('tipo_calculo_ipi') or ''),
        ),
    )
    if _dec_preenchido(regra.aliquota_ipi):
        add(
            _comparar_decimal(
                campo='aliquota_ipi',
                label='Alíquota IPI',
                esperado=regra.aliquota_ipi,
                informado=trib.get('aliquota_ipi'),
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    if _dec_preenchido(regra.valor_ipi_unidade):
        add(
            _comparar_decimal(
                campo='valor_ipi_unidade',
                label='Valor IPI por unidade',
                esperado=regra.valor_ipi_unidade,
                informado=trib.get('valor_ipi_unidade'),
                tolerancia=TOLERANCIA_VALOR,
                sufixo='',
            ),
        )
    add(
        _comparar_texto(
            campo='enquadramento_ipi',
            label='Enquadramento IPI',
            esperado=regra.enquadramento_ipi,
            informado=str(trib.get('enquadramento_ipi') or ''),
        ),
    )
    add(
        _comparar_texto(
            campo='cst_pis',
            label='CST PIS',
            esperado=regra.cst_pis_esperado,
            informado=normalizar_cst_pis_cofins_xml_para_entrada(str(trib.get('cst_pis') or '')),
            normalizar_cst=True,
        ),
    )
    add(
        _comparar_texto(
            campo='tipo_calculo_pis',
            label='Tipo cálculo PIS',
            esperado=regra.tipo_calculo_pis,
            informado=str(trib.get('tipo_calculo_pis') or ''),
        ),
    )
    if _dec_preenchido(regra.aliquota_pis):
        add(
            _comparar_decimal(
                campo='aliquota_pis',
                label='Alíquota PIS',
                esperado=regra.aliquota_pis,
                informado=trib.get('aliquota_pis'),
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    if _dec_preenchido(regra.reducao_base_pis):
        add(
            _comparar_decimal(
                campo='reducao_base_pis',
                label='Redução base PIS',
                esperado=regra.reducao_base_pis,
                informado=trib.get('reducao_base_pis'),
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    if _dec_preenchido(regra.valor_minimo_pis_unidade):
        add(
            _comparar_decimal(
                campo='valor_minimo_pis_unidade',
                label='Valor mínimo PIS/unidade',
                esperado=regra.valor_minimo_pis_unidade,
                informado=trib.get('valor_minimo_pis_unidade'),
                tolerancia=TOLERANCIA_VALOR,
                sufixo='',
            ),
        )
    if _dec_preenchido(regra.aliquota_pis_st):
        add(
            _comparar_decimal(
                campo='aliquota_pis_st',
                label='Alíquota PIS ST',
                esperado=regra.aliquota_pis_st,
                informado=trib.get('aliquota_pis_st'),
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    add(
        _comparar_texto(
            campo='cst_cofins',
            label='CST COFINS',
            esperado=regra.cst_cofins_esperado,
            informado=normalizar_cst_pis_cofins_xml_para_entrada(str(trib.get('cst_cofins') or '')),
            normalizar_cst=True,
        ),
    )
    add(
        _comparar_texto(
            campo='tipo_calculo_cofins',
            label='Tipo cálculo COFINS',
            esperado=regra.tipo_calculo_cofins,
            informado=str(trib.get('tipo_calculo_cofins') or ''),
        ),
    )
    if _dec_preenchido(regra.aliquota_cofins):
        add(
            _comparar_decimal(
                campo='aliquota_cofins',
                label='Alíquota COFINS',
                esperado=regra.aliquota_cofins,
                informado=trib.get('aliquota_cofins'),
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    if _dec_preenchido(regra.reducao_base_cofins):
        add(
            _comparar_decimal(
                campo='reducao_base_cofins',
                label='Redução base COFINS',
                esperado=regra.reducao_base_cofins,
                informado=trib.get('reducao_base_cofins'),
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    if _dec_preenchido(regra.valor_minimo_cofins_unidade):
        add(
            _comparar_decimal(
                campo='valor_minimo_cofins_unidade',
                label='Valor mínimo COFINS/unidade',
                esperado=regra.valor_minimo_cofins_unidade,
                informado=trib.get('valor_minimo_cofins_unidade'),
                tolerancia=TOLERANCIA_VALOR,
                sufixo='',
            ),
        )
    if _dec_preenchido(regra.aliquota_cofins_st):
        add(
            _comparar_decimal(
                campo='aliquota_cofins_st',
                label='Alíquota COFINS ST',
                esperado=regra.aliquota_cofins_st,
                informado=trib.get('aliquota_cofins_st'),
                tolerancia=TOLERANCIA_ALIQUOTA,
            ),
        )
    return divergencias


def _extrair_tributos_item_conf(item_conf: ItemNFeEntradaConferencia) -> dict[str, Any]:
    prod_json = item_conf.item_nfe_historico.prod_json or {}
    imposto_json = item_conf.item_nfe_historico.imposto_json or {}
    return extrair_tributos_item(prod_json, imposto_json)


@dataclass(frozen=True)
class CampoEfetivoFiscal:
    campo_modelo: str
    chave: str
    label: str
    tipo: str
    destino: str = 'tributo'


# Overrides manuais por item da conferência. Vazio (None/'') = XML/regra.
CAMPOS_EFETIVOS_FISCAIS: tuple[CampoEfetivoFiscal, ...] = (
    CampoEfetivoFiscal('ncm_efetivo', 'NCM', 'NCM', 'texto', 'produto'),
    CampoEfetivoFiscal('cfop_entrada_efetivo', 'CFOP', 'CFOP de entrada', 'texto', 'produto'),
    CampoEfetivoFiscal('cst_icms_efetivo', 'cst_icms', 'CST ICMS', 'texto'),
    CampoEfetivoFiscal('csosn_efetivo', 'csosn', 'CSOSN', 'texto'),
    CampoEfetivoFiscal('cst_ipi_efetivo', 'cst_ipi', 'CST IPI', 'texto'),
    CampoEfetivoFiscal('cst_pis_efetivo', 'cst_pis', 'CST PIS', 'texto'),
    CampoEfetivoFiscal('cst_cofins_efetivo', 'cst_cofins', 'CST COFINS', 'texto'),
    CampoEfetivoFiscal('cst_icms_st_efetivo', 'cst_icms_st_nf', 'CST ICMS ST', 'texto'),
    CampoEfetivoFiscal('origem_mercadoria_efetivo', 'origem_mercadoria', 'Origem da mercadoria', 'texto'),
    CampoEfetivoFiscal('modalidade_bc_icms_efetivo', 'modalidade_bc_icms', 'Modalidade BC ICMS', 'texto'),
    CampoEfetivoFiscal('codigo_beneficio_efetivo', 'codigo_beneficio_icms', 'Código benefício ICMS', 'texto'),
    CampoEfetivoFiscal('motivo_desoneracao_efetivo', 'motivo_desoneracao_icms', 'Motivo desoneração ICMS', 'texto'),
    CampoEfetivoFiscal('base_icms_efetivo', 'base_icms', 'Base ICMS', 'decimal'),
    CampoEfetivoFiscal('aliquota_icms_efetivo', 'aliquota_icms', 'Alíquota ICMS', 'decimal'),
    CampoEfetivoFiscal('valor_icms_efetivo', 'valor_icms', 'Valor ICMS', 'decimal'),
    CampoEfetivoFiscal('reducao_bc_icms_efetivo', 'reducao_bc_icms', 'Redução BC ICMS', 'decimal'),
    CampoEfetivoFiscal('base_icms_st_efetivo', 'base_icms_st', 'Base ICMS ST', 'decimal'),
    CampoEfetivoFiscal('aliquota_icms_st_efetivo', 'aliquota_icms_st', 'Alíquota ICMS ST', 'decimal'),
    CampoEfetivoFiscal('valor_icms_st_efetivo', 'valor_icms_st', 'Valor ICMS ST', 'decimal'),
    CampoEfetivoFiscal('mva_st_efetivo', 'mva_st', 'MVA ST', 'decimal'),
    CampoEfetivoFiscal('reducao_bc_st_efetivo', 'reducao_bc_st', 'Redução BC ST', 'decimal'),
    CampoEfetivoFiscal('aliquota_fcp_efetivo', 'aliquota_fcp', 'Alíquota FCP', 'decimal'),
    CampoEfetivoFiscal('valor_fcp_efetivo', 'valor_fcp', 'Valor FCP', 'decimal'),
    CampoEfetivoFiscal('aliquota_fcp_st_efetivo', 'aliquota_fcp_st', 'Alíquota FCP ST', 'decimal'),
    CampoEfetivoFiscal('valor_fcp_st_efetivo', 'valor_fcp_st', 'Valor FCP ST', 'decimal'),
    CampoEfetivoFiscal('base_ipi_efetivo', 'base_ipi', 'Base IPI', 'decimal'),
    CampoEfetivoFiscal('aliquota_ipi_efetivo', 'aliquota_ipi', 'Alíquota IPI', 'decimal'),
    CampoEfetivoFiscal('valor_ipi_efetivo', 'valor_ipi', 'Valor IPI', 'decimal'),
    CampoEfetivoFiscal('base_pis_efetivo', 'base_pis', 'Base PIS', 'decimal'),
    CampoEfetivoFiscal('aliquota_pis_efetivo', 'aliquota_pis', 'Alíquota PIS', 'decimal'),
    CampoEfetivoFiscal('valor_pis_efetivo', 'valor_pis', 'Valor PIS', 'decimal'),
    CampoEfetivoFiscal('reducao_base_pis_efetivo', 'reducao_base_pis', 'Redução base PIS', 'decimal'),
    CampoEfetivoFiscal('base_cofins_efetivo', 'base_cofins', 'Base COFINS', 'decimal'),
    CampoEfetivoFiscal('aliquota_cofins_efetivo', 'aliquota_cofins', 'Alíquota COFINS', 'decimal'),
    CampoEfetivoFiscal('valor_cofins_efetivo', 'valor_cofins', 'Valor COFINS', 'decimal'),
    CampoEfetivoFiscal('reducao_base_cofins_efetivo', 'reducao_base_cofins', 'Redução base COFINS', 'decimal'),
)

CHAVES_ST_EFETIVO = frozenset({
    'cst_icms_st_nf',
    'base_icms_st',
    'aliquota_icms_st',
    'valor_icms_st',
    'mva_st',
    'reducao_bc_st',
})
CHAVES_FCP_EFETIVO = frozenset({
    'aliquota_fcp',
    'valor_fcp',
    'aliquota_fcp_st',
    'valor_fcp_st',
})


def _dec_efetivo(valor: Any) -> Decimal | None:
    if valor in (None, ''):
        return None
    try:
        return Decimal(str(valor))
    except (InvalidOperation, ValueError):
        return None


def _texto_efetivo(valor: Any) -> str:
    return str(valor or '').strip()


def _valor_efetivo_preenchido(valor: Any, tipo: str) -> bool:
    if tipo == 'decimal':
        return _dec_efetivo(valor) is not None
    return bool(_texto_efetivo(valor))


def _normalizar_valor_efetivo(valor: Any, tipo: str) -> Decimal | str:
    if tipo == 'decimal':
        return _dec_efetivo(valor)
    return _texto_efetivo(valor)


def fmt_valor_efetivo(valor: Any, tipo: str) -> str:
    if tipo == 'decimal':
        dec = _dec_efetivo(valor)
        return '' if dec is None else format(dec.normalize(), 'f')
    return _texto_efetivo(valor)


def valores_efetivos_iguais(anterior: Any, atual: Any, tipo: str) -> bool:
    return _normalizar_valor_efetivo(anterior, tipo) == _normalizar_valor_efetivo(atual, tipo)


def aplicar_overrides_fiscais_entrada(
    item_conf: ItemNFeEntradaConferencia,
    trib: dict[str, Any],
    prod_json: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """Sobrepõe os tributos do XML pelos campos *_efetivo do item.

    Devolve (tributos efetivos, prod_json efetivo, ajustes ativos).
    Campos *_efetivo vazios preservam o comportamento legado (XML).
    """
    trib_ef = dict(trib)
    prod_ef = dict(prod_json or {})
    ajustes: list[dict[str, Any]] = []
    chaves_efetivas: set[str] = set()

    for campo in CAMPOS_EFETIVOS_FISCAIS:
        valor = getattr(item_conf, campo.campo_modelo, None)
        if not _valor_efetivo_preenchido(valor, campo.tipo):
            continue
        alvo = prod_ef if campo.destino == 'produto' else trib_ef
        anterior = alvo.get(campo.chave)
        if valores_efetivos_iguais(anterior, valor, campo.tipo):
            continue
        alvo[campo.chave] = _normalizar_valor_efetivo(valor, campo.tipo)
        chaves_efetivas.add(campo.chave)
        ajustes.append({
            'campo': campo.campo_modelo,
            'rotulo': campo.label,
            'valor_xml': fmt_valor_efetivo(anterior, campo.tipo),
            'valor_efetivo': fmt_valor_efetivo(valor, campo.tipo),
        })

    if chaves_efetivas & CHAVES_ST_EFETIVO:
        trib_ef['icms_st_aplicavel_nf'] = True
    if chaves_efetivas & CHAVES_FCP_EFETIVO:
        trib_ef['fcp_presente_nf'] = True
    return trib_ef, prod_ef, ajustes


def resolver_prod_json_efetivo(item_conf: ItemNFeEntradaConferencia) -> dict[str, Any]:
    _, prod_ef, _ = aplicar_overrides_fiscais_entrada(
        item_conf,
        {},
        item_conf.item_nfe_historico.prod_json or {},
    )
    return prod_ef


def _dados_legados_cst(trib: dict[str, Any], prod_json: dict[str, Any]) -> dict[str, str]:
    csosn = str(trib.get('csosn') or trib.get('cst_icms_detalhe') or '').strip()
    cst_icms = obter_cst_icms_bruto_nf(trib)
    return {
        'cfop_nf': str(prod_json.get('CFOP') or '').strip(),
        'ncm_nf': str(prod_json.get('NCM') or '').strip(),
        'cst_icms_nf': cst_icms,
        'csosn_nf': csosn,
        'cst_pis_nf': str(trib.get('cst_pis') or '').strip(),
        'cst_cofins_nf': str(trib.get('cst_cofins') or '').strip(),
        'cst_ipi_nf': str(trib.get('cst_ipi') or '').strip(),
    }


def _resultado_base(
    trib: dict[str, Any],
    prod_json: dict[str, Any],
) -> ResultadoFiscalEntradaDict:
    dados = _dados_legados_cst(trib, prod_json)
    return {
        'status': 'SEM_REGRA',
        'regra_generico': True,
        'regra_id': None,
        'regra_nome': '',
        'regra_codigo': '',
        'descricao_cenario': '',
        'regra_score_especificidade': 0,
        'regra_prioridade': 0,
        'regra_match_motivos': [],
        'severidade': '',
        'mensagens': [],
        'movimenta_estoque': None,
        'exige_certificado_fornecedor': None,
        'permite_credito_fiscal': None,
        'cfop_entrada_esperado': '',
        'impostos_nf': _montar_impostos_nf(trib),
        'impostos_esperados': {},
        'divergencias': [],
        **dados,
    }


def _regra_tem_criterio(regra: RegraFiscalEntrada) -> bool:
    return bool(
        _cfop_origem_regra(regra)
        or (regra.ncm or '').strip()
        or (regra.uf_origem or '').strip()
        or (regra.uf_destino or '').strip()
        or regra.tipo_operacao_fiscal
        or regra.produto_id
        or regra.fornecedor_id
    )


def _ncm_match(item_ncm: str, regra: RegraFiscalEntrada) -> bool:
    rule_ncm = normalize_ncm(regra.ncm)
    item_n = normalize_ncm(item_ncm)
    if not rule_ncm:
        return True
    if not item_n:
        return False
    if regra.ncm_prefixo:
        return item_n.startswith(rule_ncm)
    return item_n == rule_ncm or item_n.startswith(rule_ncm[:8])


def _ncm_casa_exato(item_ncm: str, regra: RegraFiscalEntrada) -> bool:
    rule_ncm = normalize_ncm(regra.ncm)
    if not rule_ncm or regra.ncm_prefixo:
        return False
    return normalize_ncm(item_ncm) == rule_ncm


def _ncm_casa_prefixo(item_ncm: str, regra: RegraFiscalEntrada) -> bool:
    rule_ncm = normalize_ncm(regra.ncm)
    if not rule_ncm or not regra.ncm_prefixo:
        return False
    item_n = normalize_ncm(item_ncm)
    return bool(item_n) and item_n.startswith(rule_ncm)


def _regra_casa(
    regra: RegraFiscalEntrada,
    *,
    cfop_nf: str,
    ncm_nf: str,
    contexto: ContextoFiscalEntrada,
    produto_id: int | None,
) -> bool:
    if not regra.ativo or not _regra_tem_criterio(regra):
        return False
    cfop_rule = _cfop_origem_regra(regra)
    if cfop_rule and _norm_cfop(cfop_nf) != cfop_rule:
        return False
    if not _ncm_match(ncm_nf, regra):
        return False
    if (regra.uf_origem or '').strip():
        if contexto.uf_origem != (regra.uf_origem or '').strip().upper()[:2]:
            return False
    if (regra.uf_destino or '').strip():
        if contexto.uf_destino != (regra.uf_destino or '').strip().upper()[:2]:
            return False
    if regra.tipo_operacao_fiscal and contexto.tipo_operacao_fiscal:
        if regra.tipo_operacao_fiscal != contexto.tipo_operacao_fiscal:
            return False
    if regra.produto_id and produto_id != regra.produto_id:
        return False
    if regra.fornecedor_id and contexto.fornecedor_id != regra.fornecedor_id:
        return False
    return True


def _status_final(severidade_regra: str, divergencias: list[DivergenciaFiscalDict]) -> str:
    if severidade_regra == RegraFiscalEntrada.Severidade.BLOQUEIO:
        return 'BLOQUEADO'
    if severidade_regra == RegraFiscalEntrada.Severidade.ALERTA or divergencias:
        return 'ALERTA'
    return 'OK'


def calcular_score_especificidade_regra_entrada(
    regra: RegraFiscalEntrada,
    *,
    cfop_nf: str,
    ncm_nf: str,
    contexto: ContextoFiscalEntrada,
    produto_id: int | None,
) -> EspecificidadeRegraEntrada | None:
    """
    Retorna score e motivos se a regra é candidata; None se algum critério preenchido não casa.
    Critério vazio na regra não pontua nem bloqueia.
    """
    if not _regra_casa(
        regra,
        cfop_nf=cfop_nf,
        ncm_nf=ncm_nf,
        contexto=contexto,
        produto_id=produto_id,
    ):
        return None

    score = SCORE_BASE_REGRA_GERAL
    motivos: list[str] = ['Critérios gerais']

    if regra.produto_id and produto_id == regra.produto_id:
        score += SCORE_PRODUTO
        motivos.append('Produto específico')
    if regra.fornecedor_id and contexto.fornecedor_id == regra.fornecedor_id:
        score += SCORE_FORNECEDOR
        motivos.append('Fornecedor específico')
    if _ncm_casa_exato(ncm_nf, regra):
        score += SCORE_NCM_EXATO
        motivos.append('NCM exato')
    elif _ncm_casa_prefixo(ncm_nf, regra):
        score += SCORE_NCM_PREFIXO
        motivos.append('NCM prefixo')
    if _cfop_origem_regra(regra):
        score += SCORE_CFOP_ORIGEM
        motivos.append('CFOP origem')
    if (regra.uf_origem or '').strip() and contexto.uf_origem == (regra.uf_origem or '').strip().upper()[:2]:
        score += SCORE_UF_ORIGEM
        motivos.append('UF origem')
    if (regra.uf_destino or '').strip() and contexto.uf_destino == (regra.uf_destino or '').strip().upper()[:2]:
        score += SCORE_UF_DESTINO
        motivos.append('UF destino')
    if (
        regra.tipo_operacao_fiscal
        and contexto.tipo_operacao_fiscal
        and regra.tipo_operacao_fiscal == contexto.tipo_operacao_fiscal
    ):
        score += SCORE_TIPO_OPERACAO
        motivos.append('Tipo operação')

    return EspecificidadeRegraEntrada(score=score, motivos=motivos)


def _comparar_candidatas_regra_entrada(
    atual: tuple[RegraFiscalEntrada, EspecificidadeRegraEntrada],
    candidata: tuple[RegraFiscalEntrada, EspecificidadeRegraEntrada],
) -> bool:
    """True se candidata deve vencer atual (score, prioridade, id)."""
    regra_c, esp_c = candidata
    regra_a, esp_a = atual
    if esp_c.score != esp_a.score:
        return esp_c.score > esp_a.score
    if regra_c.prioridade != regra_a.prioridade:
        return regra_c.prioridade > regra_a.prioridade
    return (regra_c.id or 0) < (regra_a.id or 0)


def _comparar_candidatas_por_cst(
    atual: tuple[RegraFiscalEntrada, EspecificidadeRegraEntrada],
    candidata: tuple[RegraFiscalEntrada, EspecificidadeRegraEntrada],
    trib: dict[str, Any],
) -> bool:
    """True se candidata deve vencer atual (menos divergências CST; depois prioridade/id)."""
    div_a = _contar_divergencias_cst(atual[0], trib)
    div_c = _contar_divergencias_cst(candidata[0], trib)
    if div_c != div_a:
        return div_c < div_a
    return _comparar_candidatas_regra_entrada(atual, candidata)


def encontrar_regra_fiscal_entrada(
    regras: list[RegraFiscalEntrada],
    *,
    cfop_nf: str,
    ncm_nf: str,
    contexto: ContextoFiscalEntrada,
    produto_id: int | None,
    trib: dict[str, Any] | None = None,
) -> tuple[RegraFiscalEntrada, EspecificidadeRegraEntrada] | None:
    candidatas: list[tuple[RegraFiscalEntrada, EspecificidadeRegraEntrada]] = []
    for regra in regras:
        esp = calcular_score_especificidade_regra_entrada(
            regra,
            cfop_nf=cfop_nf,
            ncm_nf=ncm_nf,
            contexto=contexto,
            produto_id=produto_id,
        )
        if esp is None:
            continue
        candidatas.append((regra, esp))
    if not candidatas:
        return None
    if len(candidatas) == 1:
        return candidatas[0]

    melhor_score = max(esp.score for _regra, esp in candidatas)
    top = [par for par in candidatas if par[1].score == melhor_score]
    if len(top) == 1:
        return top[0]

    melhor = top[0]
    if trib is not None:
        for par in top[1:]:
            if _comparar_candidatas_por_cst(melhor, par, trib):
                melhor = par
        return melhor

    for par in top[1:]:
        if _comparar_candidatas_regra_entrada(melhor, par):
            melhor = par
    return melhor


def avaliar_reforma_item_entrada(
    item_conf: ItemNFeEntradaConferencia,
    contexto: ContextoFiscalEntrada,
    *,
    trib: dict[str, Any] | None = None,
    data_operacao=None,
    regime_destinatario: str = '',
) -> dict[str, Any]:
    """
    Extrai e valida `<IBSCBS>` e `<IS>` do XML do fornecedor contra catálogos/regras
    vigentes na data de emissão e calcula o crédito estimado de CBS/IBS por vigência/regime.

    100% read-only e aditivo: não bloqueia nem altera o fluxo de estoque de 2026.
    """
    from datetime import date, datetime
    from django.utils import timezone

    from apps.regras_fiscais.reforma_2027_service import (
        resolver_calendario_transicao_vigente,
        resolver_classificacao_tributaria_vigente,
        resolver_cst_ibs_cbs_vigente,
        resolver_regra_reforma_vigente,
    )

    if trib is None:
        prod_xml = item_conf.item_nfe_historico.prod_json
        imp_xml = item_conf.item_nfe_historico.imposto_json
        trib = extrair_tributos_item(
            prod_xml if isinstance(prod_xml, dict) else {},
            imp_xml if isinstance(imp_xml, dict) else {},
        )

    nf_hist = item_conf.conferencia.nf_entrada_historica
    dt_ref = data_operacao
    if dt_ref is None:
        dh = getattr(nf_hist, 'dh_emissao', None)
        if isinstance(dh, datetime):
            dt_ref = dh.date()
        elif isinstance(dh, date):
            dt_ref = dh
        else:
            dt_ref = timezone.localdate()

    reg_dest = (regime_destinatario or '').strip().lower()
    if not reg_dest and getattr(nf_hist, 'empresa_destinataria_id', None):
        reg_dest = (getattr(nf_hist.empresa_destinataria, 'regime_tributario', '') or '').strip().lower()

    ibscbs = dict(trib.get('ibscbs_xml') or {})
    is_xml = dict(trib.get('is_xml') or {})
    presente_ibscbs = bool(ibscbs.get('presente'))
    presente_is = bool(is_xml.get('presente'))

    cal = resolver_calendario_transicao_vigente(dt_ref, empresa_id=contexto.empresa_id)
    alertas: list[str] = []
    divergencias_reforma: list[dict[str, str]] = []

    cst_xml = str(ibscbs.get('cst') or '').strip()
    cclass_xml = str(ibscbs.get('cclass_trib') or '').strip()
    cst_cat = resolver_cst_ibs_cbs_vigente(cst_xml, dt_ref) if cst_xml else None
    cclass_cat = resolver_classificacao_tributaria_vigente(cclass_xml, dt_ref) if cclass_xml else None

    if presente_ibscbs:
        if cst_xml and cst_cat is None:
            alertas.append(f'CST IBS/CBS {cst_xml} do XML não cadastrado/vigente em {dt_ref.isoformat()}.')
        if cclass_xml and cclass_cat is None:
            alertas.append(
                f'cClassTrib {cclass_xml} do XML não cadastrada/vigente em {dt_ref.isoformat()}.'
            )
        if cst_cat is not None and cclass_cat is not None and cclass_cat.cst_id != cst_cat.pk:
            divergencias_reforma.append(
                {
                    'campo': 'cClassTrib',
                    'mensagem': (
                        f'cClassTrib {cclass_xml} pertence ao CST {cclass_cat.cst.codigo}, '
                        f'divergente do CST {cst_xml} informado no XML.'
                    ),
                }
            )

    # Validação opcional contra RegraReformaTributaria de entrada vigente
    prod_json = item_conf.item_nfe_historico.prod_json if isinstance(item_conf.item_nfe_historico.prod_json, dict) else {}
    ncm_nf = str(prod_json.get('NCM') or '').strip()
    regra_ref_res = resolver_regra_reforma_vigente(
        data_referencia=dt_ref,
        direcao='ENTRADA',
        empresa_id=contexto.empresa_id,
        produto_id=item_conf.produto_id,
        ncm=ncm_nf,
        uf_origem=contexto.uf_origem,
        uf_destino=contexto.uf_destino,
        regime_tributario=reg_dest,
        tipo_operacao=contexto.tipo_operacao_fiscal,
    )
    compat_esperado = regra_ref_res.get('reforma_json_compat') or {}
    if presente_ibscbs and compat_esperado.get('cst_ibs_cbs') and cst_xml:
        if str(compat_esperado['cst_ibs_cbs']).strip() != cst_xml:
            divergencias_reforma.append(
                {
                    'campo': 'cst_ibs_cbs',
                    'mensagem': (
                        f'CST IBS/CBS no XML ({cst_xml}) diverge da regra esperada '
                        f'({compat_esperado["cst_ibs_cbs"]}).'
                    ),
                }
            )

    # Cálculo de crédito estimado de CBS/IBS conforme vigência, catálogo e regime da destinatária
    v_cbs_xml = Decimal(str(ibscbs.get('cbs_valor') or 0))
    v_ibs_uf_xml = Decimal(str(ibscbs.get('ibs_uf_valor') or 0))
    v_ibs_mun_xml = Decimal(str(ibscbs.get('ibs_mun_valor') or 0))
    v_ibs_xml = Decimal(str(ibscbs.get('ibs_valor') or 0))
    if v_ibs_xml <= 0 and (v_ibs_uf_xml + v_ibs_mun_xml) > 0:
        v_ibs_xml = v_ibs_uf_xml + v_ibs_mun_xml
    v_is_xml = Decimal(str(is_xml.get('valor_is') or 0))

    regime_bloqueia_credito = reg_dest in ('simples_nacional', 'mei', 'nao_contribuinte', 'isento')
    catalogo_permite_credito = True
    if cclass_cat is not None:
        catalogo_permite_credito = bool(cclass_cat.permite_aproveitamento_credito)
    elif cst_cat is not None:
        catalogo_permite_credito = not bool(cst_cat.isento_ou_imune)

    cbs_ativa_cal = cal.cbs_ativa if cal is not None else presente_ibscbs
    ibs_ativo_cal = cal.ibs_ativo if cal is not None else presente_ibscbs
    compensavel_cal = bool(cal.compensavel_com_tributos_atuais) if cal is not None else False

    motivo_credito = ''
    if not presente_ibscbs:
        cred_cbs = Decimal('0.00')
        cred_ibs = Decimal('0.00')
        motivo_credito = 'XML_SEM_IBSCBS'
    elif regime_bloqueia_credito:
        cred_cbs = Decimal('0.00')
        cred_ibs = Decimal('0.00')
        motivo_credito = 'REGIME_DESTINATARIO_SEM_CREDITO_INTEGRAL'
    elif not catalogo_permite_credito:
        cred_cbs = Decimal('0.00')
        cred_ibs = Decimal('0.00')
        motivo_credito = 'CST_OU_CCLASSTRIB_SEM_DIREITO_A_CREDITO'
    elif compensavel_cal:
        cred_cbs = Decimal('0.00')
        cred_ibs = Decimal('0.00')
        motivo_credito = 'FASE_TESTE_COMPENSAVEL_SEM_CREDITO_CUMULATIVO'
    else:
        cred_cbs = v_cbs_xml.quantize(Decimal('0.01')) if cbs_ativa_cal else Decimal('0.00')
        cred_ibs = v_ibs_xml.quantize(Decimal('0.01')) if ibs_ativo_cal else Decimal('0.00')
        motivo_credito = 'CREDITO_ESTIMADO_PELO_XML_E_VIGENCIA'

    return {
        'data_referencia': dt_ref.isoformat(),
        'regime_destinatario': reg_dest,
        'presente_ibscbs': presente_ibscbs,
        'presente_is': presente_is,
        'ibscbs_xml': ibscbs,
        'is_xml': is_xml,
        'calendario_transicao_id': cal.pk if cal else None,
        'calendario_transicao_fase': cal.fase if cal else '',
        'regra_reforma_origem': regra_ref_res.get('origem') or 'NAO_ENCONTRADA',
        'regra_reforma_id': regra_ref_res.get('regra_reforma_id'),
        'credito_estimado': {
            'cbs': f'{cred_cbs:.2f}',
            'ibs': f'{cred_ibs:.2f}',
            'total': f'{(cred_cbs + cred_ibs):.2f}',
            'imposto_seletivo_xml': f'{v_is_xml.quantize(Decimal("0.01")):.2f}',
            'motivo': motivo_credito,
        },
        'divergencias_reforma': divergencias_reforma,
        'alertas': alertas,
    }


def avaliar_item_entrada_fiscal(
    item_conf: ItemNFeEntradaConferencia,
    contexto: ContextoFiscalEntrada,
    regras: list[RegraFiscalEntrada],
) -> ResultadoFiscalEntradaDict:
    """Adapta a sugestão segura ao contrato anterior, sem autorizá-la como decisão.

    Sem decisão humana registrada, o resultado é consultivo (regra,
    divergências e valores esperados) e `decisao_fiscal_confirmada=False`
    mantém a trava: nenhuma sugestão autoriza preparação/aplicação de estoque.
    """
    from apps.regras_fiscais.sugestao_fiscal_segura import gerar_sugestao_fiscal_seguro

    sugestao = gerar_sugestao_fiscal_seguro(item_conf, contexto)
    prod_xml = item_conf.item_nfe_historico.prod_json
    prod = prod_xml if isinstance(prod_xml, dict) else {}
    imposto_xml = item_conf.item_nfe_historico.imposto_json
    trib = extrair_tributos_item(prod, imposto_xml if isinstance(imposto_xml, dict) else {})
    resultado = _resultado_base(trib, prod)
    if trib.get('ibscbs_xml', {}).get('presente') or trib.get('is_xml', {}).get('presente'):
        resultado['reforma_entrada'] = avaliar_reforma_item_entrada(
            item_conf,
            contexto,
            trib=trib,
        )
    situacao_atual = sugestao.get('situacao_atual') or {}
    situacao_codigo = situacao_atual.get('situacao') or 'PENDENTE_DECISAO'
    decisao_humana = sugestao.get('decisao_humana')
    if situacao_codigo in ('CONFIRMADO', 'AJUSTADO') and isinstance(decisao_humana, dict):
        valores_dec = decisao_humana.get('valores') or {}
        movimenta = valores_dec.get('movimenta_estoque')
        if movimenta is None:
            movimenta = True
        resultado.update({
            'status': 'OK',
            'regra_id': decisao_humana.get('regra_id'),
            'cfop_entrada_esperado': str(valores_dec.get('cfop_entrada') or '').strip(),
            'movimenta_estoque': bool(movimenta),
            'exige_certificado_fornecedor': valores_dec.get('exige_certificado_fornecedor'),
            'permite_credito_fiscal': valores_dec.get('permite_credito_fiscal'),
            'mensagens': [],
            'decisao_fiscal_confirmada': True,
            'sugestao_fiscal': sugestao,
        })
        return resultado
    # Sem decisao humana: resultado consultivo da regra (status, divergencias
    # e valores esperados para a tela), mas decisao_fiscal_confirmada=False
    # mantem a trava de preparar/aplicar estoque.
    candidatas = list(regras or [])
    if not candidatas:
        sugestao_valores = sugestao.get('sugestao') or {}
        ids = sugestao_valores.get('regras_equivalentes') or []
        if ids:
            candidatas = list(RegraFiscalEntrada.objects.filter(pk__in=ids))
    encontrada = encontrar_regra_fiscal_entrada(
        candidatas,
        cfop_nf=resultado['cfop_nf'],
        ncm_nf=resultado['ncm_nf'],
        contexto=contexto,
        produto_id=item_conf.produto_id,
        trib=trib,
    )
    if encontrada is None:
        resultado.update({
            'status': 'SEM_REGRA',
            'mensagens': [MSG_SEM_REGRA_FISCAL_ENTRADA],
            'decisao_fiscal_confirmada': False,
            'sugestao_fiscal': sugestao,
        })
        return resultado
    regra, especificidade = encontrada
    divergencias = _comparar_impostos_regra(regra, trib)
    mensagens = [d['mensagem'] for d in divergencias if d.get('mensagem')]
    if (regra.mensagem_padrao or '').strip():
        mensagens.append(regra.mensagem_padrao.strip())
    resultado.update({
        'status': _status_final(regra.severidade, divergencias),
        'regra_generico': not _regra_tem_criterio(regra),
        'regra_id': regra.pk,
        'regra_nome': regra.nome,
        'regra_codigo': regra.codigo or '',
        'descricao_cenario': regra.descricao_cenario or '',
        'regra_score_especificidade': especificidade.score,
        'regra_prioridade': regra.prioridade,
        'regra_match_motivos': especificidade.motivos,
        'severidade': regra.severidade,
        'mensagens': mensagens,
        'movimenta_estoque': regra.movimenta_estoque,
        'exige_certificado_fornecedor': regra.exige_certificado_fornecedor,
        'permite_credito_fiscal': regra.permite_credito_fiscal,
        'cfop_entrada_esperado': _norm_cfop(regra.cfop_entrada or regra.cfop or ''),
        'impostos_esperados': _montar_impostos_esperados(regra),
        'divergencias': divergencias,
        'decisao_fiscal_confirmada': False,
        'sugestao_fiscal': sugestao,
    })
    return resultado


def carregar_regras_fiscais_entrada_ativas(
    *,
    cenario_id: int | None = None,
) -> list[RegraFiscalEntrada]:
    """
    Carrega folhas ativas do cenário informado ou do cenário padrão.
    Mantém fallback para regras sem cenario (legado / transição).
    """
    from django.db.models import Q

    from apps.regras_fiscais.models import CenarioFiscalEntrada

    qs = RegraFiscalEntrada.objects.filter(ativo=True).select_related('cenario', 'escopo')

    if cenario_id is not None:
        qs = qs.filter(Q(cenario_id=cenario_id) | Q(cenario__isnull=True))
    else:
        cenario_padrao = (
            CenarioFiscalEntrada.objects.filter(ativo=True, padrao=True).order_by('id').first()
        )
        if cenario_padrao:
            qs = qs.filter(Q(cenario=cenario_padrao) | Q(cenario__isnull=True))
        # sem cenário padrão: todas as regras ativas (comportamento legado)

    return list(qs.order_by('-prioridade', 'nome', 'id'))


def montar_resumo_fiscal_conferencia(
    resultados: list[ResultadoFiscalEntradaDict],
    contexto: ContextoFiscalEntrada | None = None,
    *,
    linhas_ignoradas: int = 0,
) -> ResumoFiscalConferenciaDict:
    """Agrega status fiscal das linhas (read-only, sem persistir)."""
    resumo: ResumoFiscalConferenciaDict = {
        'total_itens': len(resultados),
        'ok': 0,
        'alerta': 0,
        'sem_regra': 0,
        'bloqueado': 0,
        'movimenta_estoque': 0,
        'exige_certificado_fornecedor': 0,
        'ignorados': linhas_ignoradas,
        'uf_origem': contexto.uf_origem if contexto else '',
        'uf_destino': contexto.uf_destino if contexto else '',
    }
    for row in resultados:
        status = (row.get('status') or 'SEM_REGRA').upper()
        if status == 'OK':
            resumo['ok'] += 1
        elif status == 'ALERTA':
            resumo['alerta'] += 1
        elif status == 'BLOQUEADO':
            resumo['bloqueado'] += 1
        else:
            resumo['sem_regra'] += 1
        if row.get('movimenta_estoque') is True:
            resumo['movimenta_estoque'] += 1
        if row.get('exige_certificado_fornecedor') is True:
            resumo['exige_certificado_fornecedor'] += 1
    return resumo


def descricao_criterios_regra_entrada(regra: RegraFiscalEntrada) -> str:
    """Texto legível dos critérios de match (diagnóstico)."""
    partes: list[str] = []
    cfop_orig = _cfop_origem_regra(regra)
    if cfop_orig:
        partes.append(f'CFOP orig. {cfop_orig}')
    if (regra.cfop_entrada or '').strip():
        partes.append(f'CFOP entr. {_norm_cfop(regra.cfop_entrada)}')
    if (regra.ncm or '').strip():
        suf = ' (prefixo)' if regra.ncm_prefixo else ''
        partes.append(f'NCM {regra.ncm.strip()}{suf}')
    if (regra.uf_origem or '').strip() or (regra.uf_destino or '').strip():
        partes.append(f'UF {regra.uf_origem or "*"}→{regra.uf_destino or "*"}')
    if regra.tipo_operacao_fiscal:
        partes.append(regra.get_tipo_operacao_fiscal_display())
    if regra.produto_id:
        partes.append(f'Produto #{regra.produto_id}')
    if regra.fornecedor_id:
        partes.append(f'Fornecedor #{regra.fornecedor_id}')
    return ' · '.join(partes) if partes else '—'


def _mensagem_bloqueio_fiscal_item(
    n_item: int,
    resultado: ResultadoFiscalEntradaDict,
) -> str:
    cfop = (resultado.get('cfop_nf') or '').strip() or '—'
    ncm = (resultado.get('ncm_nf') or '').strip() or '—'
    regra_nome = (resultado.get('regra_nome') or '').strip() or '—'
    msgs = [m.strip() for m in (resultado.get('mensagens') or []) if (m or '').strip()]
    msg_regra = '; '.join(msgs) if msgs else '—'
    return (
        f'Item {n_item} (CFOP {cfop}, NCM {ncm}): regra fiscal «{regra_nome}» — {msg_regra}'
    )


def validar_bloqueio_fiscal_preparar_conferencia(
    conferencia: NFeEntradaConferencia,
    itens: list[ItemNFeEntradaConferencia],
) -> list[str]:
    """Impede preparar itens sem decisão fiscal confiável."""
    contexto = montar_contexto_fiscal_entrada(conferencia, conferencia.nf_entrada_historica.empresa_destinataria_id)
    regras = carregar_regras_fiscais_entrada_ativas()
    bloqueios: list[str] = []
    for item_conf in itens:
        if item_conf.status == ItemNFeEntradaConferencia.Status.IGNORADO:
            continue
        resultado = avaliar_item_entrada_fiscal(item_conf, contexto, regras)
        if resultado.get('decisao_fiscal_confirmada') is True and resultado.get('status') != 'BLOQUEADO':
            continue
        if resultado.get('decisao_fiscal_confirmada') is not True:
            nota = 'Decisão fiscal humana confiável ainda não registrada; estoque bloqueado.'
            if nota not in (resultado.get('mensagens') or []):
                resultado['mensagens'] = [*(resultado.get('mensagens') or []), nota]
        n_item = item_conf.item_nfe_historico.n_item
        bloqueios.append(_mensagem_bloqueio_fiscal_item(n_item, resultado))
    return bloqueios
