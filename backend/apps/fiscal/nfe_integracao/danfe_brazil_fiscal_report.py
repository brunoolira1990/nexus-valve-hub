"""DANFE via BrazilFiscalReport — XML NF-e 4.00 preliminar ou autorizado (sem SEFAZ)."""

from __future__ import annotations

import logging
import os
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from io import BytesIO
from pathlib import Path
from typing import Any, NamedTuple

from lxml import etree

from apps.fiscal.nfe_integracao.constants import (
    DANFE_LEIAUTE_NT2026_010_VIGENCIA,
    TZ_AMERICA_SAO_PAULO,
)
from apps.fiscal.nfe_integracao.danfe_empresa_logo import get_emitente_logo_nfe_saida
from apps.fiscal.nfe_integracao.danfe_marca_dagua import (
    resolver_marca_dagua_danfe,
    usar_watermark_cancelada_bfr,
)

logger = logging.getLogger(__name__)

XML_NFE_EXEMPLO_POC = """<?xml version="1.0" encoding="UTF-8"?>
<NFe xmlns="http://www.portalfiscal.inf.br/nfe">
<infNFe Id="NFe35240512345678000190550010000000011000000010" versao="4.00">
<ide>
<cUF>35</cUF><cNF>00000001</cNF><natOp>Venda</natOp><mod>55</mod><serie>1</serie><nNF>1</nNF>
<dhEmi>2024-05-21T10:00:00-03:00</dhEmi><tpNF>1</tpNF><idDest>1</idDest><cMunFG>3550308</cMunFG>
<tpImp>1</tpImp><tpEmis>1</tpEmis><cDV>0</cDV><tpAmb>2</tpAmb><finNFe>1</finNFe><indFinal>1</indFinal><indPres>1</indPres><procEmi>0</procEmi><verProc>NexusPOC</verProc>
</ide>
<emit><CNPJ>12345678000190</CNPJ><xNome>EMITENTE TESTE LTDA</xNome><xFant>EMITENTE</xFant><IE>123456789012</IE><CRT>3</CRT>
<enderEmit><xLgr>Rua Teste</xLgr><nro>100</nro><xBairro>Centro</xBairro><cMun>3550308</cMun><xMun>Sao Paulo</xMun><UF>SP</UF><CEP>01001000</CEP><cPais>1058</cPais><xPais>Brasil</xPais></enderEmit>
</emit>
<dest><CNPJ>98765432000110</CNPJ><xNome>DESTINATARIO TESTE</xNome><indIEDest>9</indIEDest>
<enderDest><xLgr>Av Cliente</xLgr><nro>200</nro><xBairro>Jardim</xBairro><cMun>3550308</cMun><xMun>Sao Paulo</xMun><UF>SP</UF><CEP>02002000</CEP><cPais>1058</cPais><xPais>Brasil</xPais></enderDest>
</dest>
<det nItem="1"><prod><cProd>001</cProd><cEAN>SEM GTIN</cEAN><xProd>Produto POC BrazilFiscalReport</xProd><NCM>84818099</NCM><CFOP>5102</CFOP><uCom>UN</uCom><qCom>1.0000</qCom><vUnCom>100.00</vUnCom><vProd>100.00</vProd><cEANTrib>SEM GTIN</cEANTrib><uTrib>UN</uTrib><qTrib>1.0000</qTrib><vUnTrib>100.00</vUnTrib><indTot>1</indTot></prod>
<imposto><ICMS><ICMS00><orig>0</orig><CST>00</CST><modBC>3</modBC><vBC>100.00</vBC><pICMS>18.00</pICMS><vICMS>18.00</vICMS></ICMS00></ICMS></imposto></det>
<total><ICMSTot><vBC>100.00</vBC><vICMS>18.00</vICMS><vProd>100.00</vProd><vNF>100.00</vNF></ICMSTot></total>
<transp><modFrete>9</modFrete></transp>
<infAdic><infCpl>POC BrazilFiscalReport - conferencia</infCpl></infAdic>
</infNFe>
</NFe>
"""


class DanfeBfrError(Exception):
    """Erro amigável na geração DANFE via BrazilFiscalReport."""


class DanfeBfrIndisponivelError(DanfeBfrError):
    """Biblioteca não instalada ou dependência ausente."""


def _importar_danfe():
    try:
        from brazilfiscalreport.danfe import Danfe
        from brazilfiscalreport.danfe.config import DanfeConfig
    except ImportError as exc:
        raise DanfeBfrIndisponivelError(
            'BrazilFiscalReport não está instalado. Adicione BrazilFiscalReport==0.7.4 ao ambiente.'
        ) from exc
    return Danfe, DanfeConfig


def _tp_amb_do_xml(xml: str) -> str:
    m = re.search(r'<[\w:]*tpAmb>([12])</[\w:]*tpAmb>', xml)
    return m.group(1) if m else '2'


def _xml_tem_protocolo(xml: str) -> bool:
    return bool(re.search(r'<[\w:]*protNFe\b', xml, flags=re.IGNORECASE))


def extrair_dh_emi_xml(xml_string: str) -> str | None:
    """Extrai o texto de <ide><dhEmi> do XML via lxml (sem parser do BFR)."""
    if not (xml_string or '').strip():
        return None
    try:
        parser = etree.XMLParser(recover=False, resolve_entities=False, no_network=True)
        root = etree.fromstring(xml_string.lstrip('\ufeff').encode('utf-8'), parser=parser)
    except Exception:
        return None
    nodos = root.xpath('.//*[local-name()="ide"]/*[local-name()="dhEmi"]')
    if not nodos:
        return None
    texto = (nodos[0].text or '').strip()
    return texto or None


def parsear_dh_emi_sp(raw_dh_emi: str) -> datetime | None:
    """Converte dhEmi ISO 8601 (data ou data/hora) para datetime aware em America/Sao_Paulo."""
    texto = (raw_dh_emi or '').strip()
    if not texto:
        return None
    try:
        dt = datetime.fromisoformat(texto)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=TZ_AMERICA_SAO_PAULO)
    return dt.astimezone(TZ_AMERICA_SAO_PAULO)


def resolver_leiaute_nt2026_010_por_xml(xml_string: str) -> bool:
    """Retorna True se <ide><dhEmi> do XML for >= vigência NT 2026.010; fallback seguro False."""
    raw_dh_emi = extrair_dh_emi_xml(xml_string)
    if not raw_dh_emi:
        logger.warning('dhEmi inválido, usando leiaute antigo (ausente no XML)')
        return False
    dt_sp = parsear_dh_emi_sp(raw_dh_emi)
    if dt_sp is None:
        logger.warning('dhEmi inválido, usando leiaute antigo: %r', raw_dh_emi)
        return False
    return dt_sp >= DANFE_LEIAUTE_NT2026_010_VIGENCIA


def _et_local_name(tag: str) -> str:
    return tag.rsplit('}', 1)[-1] if isinstance(tag, str) else ''


def _et_find_child(node, tag: str):
    if node is None:
        return None
    for child in node:
        if _et_local_name(child.tag) == tag:
            return child
    return None


def _et_find_path(node, *tags: str):
    curr = node
    for tag in tags:
        curr = _et_find_child(curr, tag)
        if curr is None:
            return None
    return curr


def _et_text_path(node, *tags: str) -> str | None:
    el = _et_find_path(node, *tags)
    if el is None or el.text is None:
        return None
    texto = el.text.strip()
    return texto if texto else None


def _et_text_descendant(node, tag: str) -> str | None:
    if node is None:
        return None
    for el in node.iter():
        if el is node:
            continue
        if _et_local_name(el.tag) == tag and el.text is not None:
            texto = el.text.strip()
            if texto:
                return texto
    return None


def _format_num_nt2026(raw: str | None, precision: int = 2) -> str:
    from brazilfiscalreport.utils import format_number

    zero = format_number('0', precision=precision)
    if raw is None or not str(raw).strip():
        return zero
    return format_number(str(raw).strip(), precision=precision) or zero


def format_quantidade_danfe(raw: Any) -> str:
    """Formata quantidade visual no DANFE sem zeros decimais desnecessários à direita.

    - Inteiro: sem casas decimais, com separador de milhar brasileiro se >= 1000
      (ex.: ``20.0000`` -> ``20``, ``1200.0000`` -> ``1.200``).
    - Fracionário: apenas casas decimais significativas (até 4 casas,
      ``ROUND_HALF_UP``), com vírgula decimal (ex.: ``20.5000`` -> ``20,5``,
      ``20.2500`` -> ``20,25``, ``0.1250`` -> ``0,125``).
    - Nunca altera ``<qCom>`` / ``<qTrib>`` no XML.
    """
    from apps.fiscal.nfe_integracao.danfe_preco_unitario_format import (
        _com_separador_milhar,
    )

    if raw is None or not str(raw).strip():
        return '0'
    try:
        dec = Decimal(str(raw).strip()).quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        return '0'
    if dec == 0:
        return '0'
    texto = format(dec, '.4f')
    inteira, fracao = texto.split('.', 1)
    fracao = fracao.rstrip('0')
    inteira_fmt = _com_separador_milhar(inteira)
    if not fracao:
        return inteira_fmt
    return f'{inteira_fmt},{fracao}'


def _format_aliq_nt2026(raw: str | None) -> str:
    """Formata alíquota NT 2026.010 com mínimo 2 e máximo 4 casas decimais (padrão BR)."""
    if raw is None or not str(raw).strip():
        return '0,00'
    try:
        dec = Decimal(str(raw).strip().replace(',', '.')).quantize(Decimal('0.0001'))
    except (InvalidOperation, ValueError):
        return '0,00'
    texto = f'{dec:.4f}'
    inteiro, frac = texto.split('.')
    frac = frac.rstrip('0')
    if len(frac) < 2:
        frac = frac.ljust(2, '0')
    return f'{inteiro},{frac}'


def _resolver_aliquota_reforma_item(
    g_ibscbs,
    group_tag: str,
    nominal_tag: str,
    compra_gov_tag: str,
) -> str:
    """Resolve alíquota NT 2026.010: gRed/gCompraGov -> pAliqEfet; senão nominal."""
    tax_group = _et_find_child(g_ibscbs, group_tag)
    raw = (
        _et_text_path(tax_group, 'gRed', 'pAliqEfet')
        or _et_text_path(tax_group, 'gCompraGov', 'pAliqEfet')
        or _et_text_path(g_ibscbs, 'gTribCompraGov', compra_gov_tag)
        or _et_text_path(g_ibscbs, 'gCompraGov', compra_gov_tag)
        or _et_text_path(g_ibscbs, 'gCompraGov', 'pAliqEfet')
        or _et_text_path(tax_group, nominal_tag)
    )
    return _format_aliq_nt2026(raw)


class ProductInfoNt2026(NamedTuple):
    """Linha de item NT 2026.010: 9 colunas limpas (CÓDIGO + layout agrupado NT 2026.010)."""

    code: str
    description: str
    cst_cfop: str
    qtd_un: str
    unit_price: str
    total_price: str
    bases: str
    aliquotas: str
    valores: str


def _enriquecer_produto_nt2026_010(product, det) -> ProductInfoNt2026:
    """Aplica geometria de item NT 2026.010 (9 colunas):
    - CÓDIGO | DESCRIÇÃO ([NCM xxx] [cClassTrib xxx]) | CST / CFOP | QTD / UN | VLR UNIT | VLR TOTAL
      | BASES DE CÁLCULO | ALÍQUOTAS | VALOR DOS TRIBUTOS.
    """
    el_prod = _et_find_child(det, 'prod')
    el_imp = _et_find_child(det, 'imposto')
    el_ipi = _et_find_child(el_imp, 'IPI')
    el_is = _et_find_child(el_imp, 'IS')
    el_ibscbs = _et_find_child(el_imp, 'IBSCBS')
    g_ibscbs = _et_find_child(el_ibscbs, 'gIBSCBS')

    ncm = _et_text_path(el_prod, 'NCM') or (product.ncm_sh or '').strip() or '-'
    c_class_trib = _et_text_path(el_ibscbs, 'cClassTrib') or '-'
    partes_desc = [ln.strip() for ln in (product.description or '').splitlines() if ln.strip()]
    if len(partes_desc) > 1:
        linha_1 = f'{partes_desc[0]} [{" ".join(partes_desc[1:])}]'
    elif partes_desc:
        linha_1 = partes_desc[0]
    else:
        linha_1 = _et_text_path(el_prod, 'xProd') or ''
    linha_meta = f'[NCM {ncm}] [cClassTrib {c_class_trib}]'
    nova_desc = f'{linha_1}\n{linha_meta}' if linha_1 else linha_meta

    cst_txt = (product.cst or '').strip() or '-'
    cfop_txt = (product.cfop or '').strip() or '-'
    cst_cfop_texto = f'{cst_txt}\n{cfop_txt}'

    qty_txt = (product.qty or '').strip() or '0'
    unid_txt = (product.unid or '').strip() or '-'
    qtd_un_texto = f'{qty_txt}\n{unid_txt}'

    # 1. BASES DE CÁLCULO (4 linhas rotuladas: ICMS / IBS/CBS / IS / IPI)
    bc_icms = (product.bs_icms or '').strip() or '0,00'
    bc_ibscbs = _format_num_nt2026(_et_text_path(g_ibscbs, 'vBC'))
    bc_is = _format_num_nt2026(_et_text_path(el_is, 'vBCIS'))
    bc_ipi = _format_num_nt2026(_et_text_descendant(el_ipi, 'vBC'))
    bases_texto = (
        f'ICMS: {bc_icms}\n'
        f'IBS/CBS: {bc_ibscbs}\n'
        f'IS: {bc_is}\n'
        f'IPI: {bc_ipi}'
    )

    # 2. ALÍQUOTAS (3 linhas pareadas: ICMS-CBS / IBS UF-IPI / IBS MUN-IS)
    p_icms = (product.icms_rate or '').strip() or '0,00'
    p_ibs_uf = _resolver_aliquota_reforma_item(g_ibscbs, 'gIBSUF', 'pIBSUF', 'pAliqIBSUF')
    p_ibs_mun = _resolver_aliquota_reforma_item(g_ibscbs, 'gIBSMun', 'pIBSMun', 'pAliqIBSMun')
    p_cbs = _resolver_aliquota_reforma_item(g_ibscbs, 'gCBS', 'pCBS', 'pAliqCBS')
    p_ipi = (product.ipi_rate or '').strip() or '0,00'
    p_is = _format_aliq_nt2026(_et_text_path(el_is, 'pIS'))
    aliquotas_texto = (
        f'ICMS {p_icms}% / CBS {p_cbs}%\n'
        f'IBS UF {p_ibs_uf}% / IPI {p_ipi}%\n'
        f'IBS MUN {p_ibs_mun}% / IS {p_is}%'
    )

    # 3. VALOR DOS TRIBUTOS (3 linhas pareadas alinhadas linha a linha com ALÍQUOTAS)
    v_icms = (product.icms_value or '').strip() or '0,00'
    v_ibs_uf = _format_num_nt2026(_et_text_path(g_ibscbs, 'gIBSUF', 'vIBSUF'))
    v_ibs_mun = _format_num_nt2026(_et_text_path(g_ibscbs, 'gIBSMun', 'vIBSMun'))
    v_cbs = _format_num_nt2026(_et_text_path(g_ibscbs, 'gCBS', 'vCBS'))
    v_ipi = (product.ipi_value or '').strip() or '0,00'
    v_is = _format_num_nt2026(_et_text_path(el_is, 'vIS'))
    valores_texto = (
        f'ICMS {v_icms} / CBS {v_cbs}\n'
        f'IBS UF {v_ibs_uf} / IPI {v_ipi}\n'
        f'IBS MUN {v_ibs_mun} / IS {v_is}'
    )

    return ProductInfoNt2026(
        code=product.code,
        description=nova_desc,
        cst_cfop=cst_cfop_texto,
        qtd_un=qtd_un_texto,
        unit_price=product.unit_price,
        total_price=product.total_price,
        bases=bases_texto,
        aliquotas=aliquotas_texto,
        valores=valores_texto,
    )


class DanfeNexus:
    """
    Subclasse da BFR com marca d'água customizada por status fiscal Nexus.

    A biblioteca 0.7.4 só oferece watermark_cancelled (texto fixo «CANCELADA…») ou
    «SEM VALOR FISCAL» automático — insuficiente para conferência.
    """

    @staticmethod
    def _criar_classe():
        from brazilfiscalreport.danfe.danfe import Danfe

        from apps.fiscal.nfe_integracao.danfe_bfr_billing import draw_billing_nexus
        from apps.fiscal.nfe_integracao.danfe_bfr_emit import draw_header_emit_nexus
        from apps.fiscal.nfe_integracao.danfe_bfr_infcpl import (
            draw_additional_data_primeira_pagina,
            escala_efetiva_infcpl,
            normalizar_infcpl_para_danfe_pdf,
            resolver_escala_infcpl_danfe,
        )
        from apps.fiscal.nfe_integracao.danfe_bfr_taxes import draw_taxes_nexus

        class _DanfeNexus(Danfe):
            def __init__(
                self,
                xml,
                config=None,
                *,
                marca_dagua_custom: str | None = None,
                marca_dagua_cancelada_bfr: bool = False,
                emit_extras: dict | None = None,
                nfe_saida=None,
                leiaute_nt2026_010: bool = False,
            ):
                self._marca_dagua_custom = (marca_dagua_custom or '').strip() or None
                self._marca_dagua_cancelada_bfr = marca_dagua_cancelada_bfr
                self._nexus_emit_extras = emit_extras or {}
                self._nexus_nfe_saida = nfe_saida
                self._nexus_infcpl_scale: float | None = None
                self._nexus_infcpl_scale_active = False
                self._nexus_infcpl_texto_fonte: str | None = None
                self.leiaute_nt2026_010: bool = bool(leiaute_nt2026_010)
                super().__init__(xml, config)
                if marca_dagua_cancelada_bfr:
                    self.watermark_cancelled = True

            def _split_additional_data_in_products(
                self,
                available_height_product_table,
                products_for_current_page,
                addit_data_next_pages,
            ):
                """Nexus: não injetar infCpl na tabela de produtos nem paginar overflow."""
                return None, ''

            def _get_additional_data_content(self):
                from brazilfiscalreport.danfe.danfe import extract_text

                from apps.fiscal.nfe_integracao.danfe_xml_adicionais import (
                    inf_cpl_prioriza_pedido_para_danfe,
                    inf_cpl_xml_para_exibicao_danfe,
                    montar_inf_cpl_para_danfe,
                )
                from apps.fiscal.nfe_integracao.documento_fiscal_referenciado import (
                    anexar_referencias_ao_inf_cpl,
                    chaves_ref_nfe_do_ide,
                )

                fisco = extract_text(self.inf_adic, 'infAdFisco')
                if self._nexus_nfe_saida is not None:
                    obs = montar_inf_cpl_para_danfe(self._nexus_nfe_saida)
                else:
                    obs_raw = extract_text(self.inf_adic, 'infCpl') or ''
                    obs = inf_cpl_xml_para_exibicao_danfe(obs_raw)

                # Devolução/ajuste: NFref no ide deve aparecer nas Informações Complementares.
                obs = anexar_referencias_ao_inf_cpl(obs, chaves_ref_nfe_do_ide(self.ide))

                _dest_end, cpl, cpl_truncado = self._get_dest_end_text(self.dest)
                if cpl_truncado and cpl:
                    sufixo = f'Complemento do destinatário: {cpl}.'
                    obs = f'{obs}\n{sufixo}' if obs else sufixo
                if fisco:
                    obs = f'{obs}\n{fisco.strip()}' if obs else fisco.strip()

                return inf_cpl_prioriza_pedido_para_danfe(obs)

            def get_font_size(self, element_type: str, multiplier=False):
                """Escala FONT_SIZE_CONT do infCpl na 1ª página (somente visual)."""
                base = super().get_font_size(element_type, multiplier)
                if (
                    self._nexus_infcpl_scale_active
                    and element_type == 'FONT_SIZE_CONT'
                    and multiplier
                    and self._nexus_infcpl_scale is not None
                ):
                    return escala_efetiva_infcpl(base, self._nexus_infcpl_scale)
                return base

            def _draw_additional_data(self, additional_data, continuation_height=None):
                if continuation_height is not None:
                    return [], 1
                if self._nexus_infcpl_texto_fonte is None:
                    self._nexus_infcpl_texto_fonte = self._get_additional_data_content()
                if self._nexus_infcpl_scale is None:
                    self._nexus_infcpl_scale = resolver_escala_infcpl_danfe(
                        self,
                        self._nexus_infcpl_texto_fonte,
                    )
                return draw_additional_data_primeira_pagina(
                    self,
                    self._nexus_infcpl_texto_fonte,
                    self._nexus_infcpl_scale,
                )

            def _draw_watermark_multiline(self, texto: str, *, font_size: int = 22) -> None:
                linhas = [ln.strip() for ln in texto.split('\n') if ln.strip()]
                if not linhas:
                    return
                self.set_font(self.default_font, 'B', font_size)
                self.set_text_color(r=200, g=170, b=170)
                line_h = font_size * 0.42
                page_width = self.w
                page_height = self.h
                block_h = line_h * len(linhas)
                # Centralizar na área de produtos (~MOC y=17–24 cm), não na página inteira
                pivot_x = page_width / 2
                pivot_y = page_height * 0.68
                y_center = pivot_y
                with self.rotation(55, pivot_x, pivot_y):
                    y0 = y_center - block_h / 2
                    for i, ln in enumerate(linhas):
                        w = self.get_string_width(ln)
                        x = (page_width - w) / 2
                        self.text(x, y0 + i * line_h, ln)
                self.set_text_color(r=0, g=0, b=0)

            def _draw_void_watermark(self):
                if self._marca_dagua_custom:
                    fs = 20 if self._marca_dagua_custom.count('\n') >= 2 else 24
                    self._draw_watermark_multiline(self._marca_dagua_custom, font_size=fs)
                    return
                if self._marca_dagua_cancelada_bfr:
                    super()._draw_void_watermark()
                    return
                super()._draw_void_watermark()

            def _get_products_info(self):
                """BFR 0.7.4: ``price_precision`` e ``quantity_precision`` forçam N casas fixas.

                Override mínimo: reaproveita o restante de ``Danfe._get_products_info``
                e reescreve ``unit_price`` (min 2 / max 3) e ``qty`` (sem zeros decimais
                desnecessários à direita, até 4 casas), preservando o XML intacto.
                Método privado da biblioteca — acoplamento intencional e documentado.
                """
                from brazilfiscalreport.danfe.danfe import URL, extract_text, merge_if_different

                from apps.fiscal.nfe_integracao.danfe_preco_unitario_format import (
                    format_preco_unitario_danfe,
                )

                products = super()._get_products_info()
                usar_nt2026 = bool(getattr(self, 'leiaute_nt2026_010', False))
                reescritos = []
                for product, det in zip(products, self.det):
                    el_prod = det.find(f'{URL}prod')
                    raw_q_com = extract_text(el_prod, 'qCom')
                    raw_q_trib = extract_text(el_prod, 'qTrib')
                    q_com = format_quantidade_danfe(raw_q_com)
                    q_trib = (
                        format_quantidade_danfe(raw_q_trib)
                        if (raw_q_trib or '').strip()
                        else q_com
                    )
                    v_un_com = format_preco_unitario_danfe(extract_text(el_prod, 'vUnCom'))
                    v_un_trib = format_preco_unitario_danfe(extract_text(el_prod, 'vUnTrib'))
                    prod_atualizado = product._replace(
                        qty=merge_if_different(q_com, q_trib),
                        unit_price=merge_if_different(v_un_com, v_un_trib),
                    )
                    if usar_nt2026:
                        prod_atualizado = _enriquecer_produto_nt2026_010(prod_atualizado, det)
                    reescritos.append(prod_atualizado)
                return reescritos

            def _product_col_widths(self, cst_width):
                """Override Nexus: alarga cProd (15->22mm) e CFOP (7->9mm).
                BFR 0.7.4 hardcoda estes valores; codigos longos cortavam
                e CFOP de 4 digitos quebrava em 2 linhas no DANFE.
                """
                from brazilfiscalreport.danfe.config import FontSize

                if getattr(self, 'leiaute_nt2026_010', False):
                    if self.default_font_factor is FontSize.SMALL.value:
                        return (15, None, 11.5, 12.5, 12, 13, 25, 31, 31)
                    return (15, None, 12, 13, 12.5, 13.5, 25.5, 31.5, 31.5)
                if self.default_font_factor is FontSize.SMALL.value:
                    return (22, None, 11, cst_width, 9, 6, 10, 12, 12, 12, 9, 9, 8, 8)
                return (15, None, 14, 8, 8, 8, 12, 13, 15, 14, 13, 10, 9, 9)

            def _draw_products(self, height_product_table, products, additional_data=''):
                if not getattr(self, 'leiaute_nt2026_010', False):
                    return super()._draw_products(
                        height_product_table, products, additional_data
                    )
                from fpdf.enums import Align, VAlign
                from fpdf.fonts import FontFace

                from brazilfiscalreport.danfe.danfe_basic_field import DanfeBasicField
                from brazilfiscalreport.danfe.danfe_block import DanfeBlock

                DanfeBlock(
                    description='DADOS DOS PRODUTOS / SERVIÇOS',
                    pdf=self,
                ).render()
                cst_width = 8 if self.crt in ['1', '4'] else 6
                colunas = [
                    'CÓDIGO',
                    'DESCRIÇÃO DOS PRODUTOS / SERVIÇOS',
                    'CST / CFOP',
                    'QTD / UN',
                    'VLR UNIT',
                    'VLR TOTAL',
                    'BASES DE CÁLCULO',
                    'ALÍQUOTAS',
                    'VALOR DOS TRIBUTOS',
                ]
                header_aligns = (
                    Align.L,  # CÓDIGO
                    Align.L,  # DESCRIÇÃO DOS PRODUTOS / SERVIÇOS
                    Align.C,  # CST / CFOP
                    Align.C,  # QTD / UN
                    Align.R,  # VLR UNIT
                    Align.R,  # VLR TOTAL
                    Align.C,  # BASES DE CÁLCULO
                    Align.C,  # ALÍQUOTAS
                    Align.C,  # VALOR DOS TRIBUTOS
                )
                data_aligns = (
                    Align.L,  # code
                    Align.L,  # description
                    Align.C,  # cst_cfop
                    Align.R,  # qtd_un
                    Align.R,  # unit_price
                    Align.R,  # total_price
                    Align.R,  # bases
                    Align.R,  # aliquotas
                    Align.R,  # valores
                )
                col_widths = self._product_col_widths(cst_width)
                defined_width = sum(filter(None, col_widths))
                none_width = self.edw - defined_width
                fixed_col_widths = tuple(
                    w if w is not None else none_width for w in col_widths
                )
                y_before = self.get_y()
                x_before = self.get_x()
                self.set_font(
                    self.default_font, '', self.get_font_size('PRODUCT_DESCRIPTION', True)
                )
                title_style = FontFace(emphasis='BOLD', size_pt=4.8)
                with self.table(
                    col_widths=fixed_col_widths, line_height=3, width=self.edw, text_align='L'
                ) as table:
                    row = table.row()
                    for idx_col, coluna in enumerate(colunas):
                        row.cell(
                            text=coluna,
                            style=title_style,
                            align=header_aligns[idx_col],
                            v_align=VAlign.M,
                        )
                    for product in products:
                        row = table.row()
                        for i, value in enumerate(product):
                            row.cell(
                                text=value,
                                align=data_aligns[i],
                                v_align=VAlign.T,
                            )
                self.x = x_before

                product_height = self.get_y() - y_before
                h = max(0.0, height_product_table - product_height)

                old_y = self.get_y()
                add_info_lines = max_add_info_lines = None
                if additional_data:
                    add_info_field = DanfeBasicField(
                        description='CONTINUAÇÃO DAS INFORMAÇÕES COMPLEMENTARES',
                        content=additional_data,
                        h=h,
                        pdf=self,
                        w=self.edw,
                        x=self.get_x(),
                        y=self.y,
                    )
                    add_info_field.render()
                    add_info_lines = add_info_field.get_content_lines()
                    max_add_info_lines = add_info_field.get_max_content_lines()
                elif h > 0:
                    self.rect(x=self.x, y=self.y, w=self.edw, h=h)
                self.y = old_y + h
                self.x = x_before

                row_info = list(table._compute_rows_info())
                return row_info, add_info_lines, max_add_info_lines

            _draw_header = draw_header_emit_nexus
            _draw_billing = draw_billing_nexus
            _draw_taxes = draw_taxes_nexus

        return _DanfeNexus

    @classmethod
    def render(
        cls,
        xml: str,
        config,
        *,
        marca_dagua: str | None,
        cancelada_bfr: bool,
        emit_extras: dict | None = None,
        nfe_saida=None,
        leiaute_nt2026_010: bool = False,
    ) -> bytes:
        DanfeCls = cls._criar_classe()
        danfe = DanfeCls(
            xml=xml,
            config=config,
            marca_dagua_custom=marca_dagua,
            marca_dagua_cancelada_bfr=cancelada_bfr,
            emit_extras=emit_extras,
            nfe_saida=nfe_saida,
            leiaute_nt2026_010=leiaute_nt2026_010,
        )
        buffer = BytesIO()
        danfe.output(buffer)
        return buffer.getvalue()


def sanitizar_xml_para_bfr(xml: str) -> str:
    """Cópia efêmera do XML para o BFR: limpa comentários e oculta cBenef só no PDF.

    Não altera o argumento ``xml`` original (strings são imutáveis; retorna nova
    string). O XML fiscal persistido/autorizado permanece intacto no chamador.
    """
    from apps.fiscal.nfe_cbenef_sp import ocultar_cbenef_para_danfe

    if not (xml or '').strip():
        raise DanfeBfrError('XML vazio.')

    texto = str(xml)
    texto = re.sub(r'<!--.*?-->', '', texto, flags=re.DOTALL)
    texto = re.sub(r'<\?xml[^?]*\?>\s*', '', texto, flags=re.IGNORECASE)
    texto = texto.replace('\u2014', '-').replace('\u2013', '-')
    # BFR acrescenta "cBenef: …" sob o item; remove tag só nesta cópia.
    texto = ocultar_cbenef_para_danfe(texto)
    texto = texto.strip()
    if not texto.startswith('<'):
        raise DanfeBfrError('XML inválido: conteúdo não parece um documento NF-e.')
    return texto


MSG_MARCA_CONFERENCIA = 'DANFE DE CONFERÊNCIA\nSEM VALOR FISCAL'


def _montar_config_danfe(
    DanfeConfig,
    *,
    nfe_saida=None,
    xml: str | None = None,
    logo_path: str | None = None,
):
    """
    Configura BFR: logo emitente, PIS/COFINS e infCpl compacto no rodapé da 1ª página.

    Overflow visual é omitido no PDF (auto-shrink + clip); XML infCpl permanece intacto.
    """
    from brazilfiscalreport.danfe.config import DecimalConfig, FontSize

    if logo_path is None and nfe_saida is not None:
        logo_path = get_emitente_logo_nfe_saida(nfe_saida)
    if logo_path and not os.path.isfile(logo_path):
        logger.warning('Logo emitente inexistente ou inacessível: ignorando.')
        logo_path = None

    cancelada = False
    if nfe_saida is not None:
        cancelada = usar_watermark_cancelada_bfr(nfe_saida)

    usar_nt2026 = resolver_leiaute_nt2026_010_por_xml(xml) if xml else False

    return DanfeConfig(
        logo=logo_path,
        display_pis_cofins=not usar_nt2026,
        watermark_cancelled=cancelada,
        font_size=FontSize.SMALL,
        # quantity_precision=4: qCom/qTrib. Preço unitário NÃO usa price_precision do BFR
        # (força N casas fixas); DanfeNexus._get_products_info aplica min2/max3 via helper.
        # Totais/impostos/vProd no BFR permanecem com precision=2 hardcoded.
        decimal_config=DecimalConfig(quantity_precision=4),
    )


def gerar_danfe_bfr_de_xml_string(
    xml_string: str,
    *,
    nfe_saida=None,
    ambiente: str | None = None,
    tem_protocolo: bool | None = None,
    logo_path: str | None = None,
    emit_extras: dict | None = None,
    marca_dagua: str | None = None,
) -> bytes:
    """Gera PDF DANFE a partir de XML NF-e (string). Não altera NF-e nem transmite SEFAZ."""
    _, DanfeConfig = _importar_danfe()
    xml_limpo = sanitizar_xml_para_bfr(xml_string)
    usar_leiaute_nt2026_010 = resolver_leiaute_nt2026_010_por_xml(xml_limpo)

    if tem_protocolo is None:
        tem_protocolo = _xml_tem_protocolo(xml_limpo)
    if ambiente is None:
        ambiente = _tp_amb_do_xml(xml_limpo)

    marca: str | None = marca_dagua
    cancelada_bfr = False
    if marca is None and nfe_saida is not None:
        marca = resolver_marca_dagua_danfe(
            nfe_saida,
            ambiente,
            tem_protocolo=bool(tem_protocolo),
        )
        cancelada_bfr = usar_watermark_cancelada_bfr(nfe_saida)
    elif marca is None and not tem_protocolo:
        # Homologação e produção sem protocolo: mesma marca da saída em conferência.
        marca = MSG_MARCA_CONFERENCIA

    config = _montar_config_danfe(
        DanfeConfig,
        nfe_saida=nfe_saida,
        xml=xml_limpo,
        logo_path=logo_path,
    )

    if emit_extras is None and nfe_saida is not None:
        from apps.fiscal.nfe_integracao.danfe_bfr_emit import montar_emit_extras_nfe_saida

        emit_extras = montar_emit_extras_nfe_saida(nfe_saida)

    producao_autorizada_protegida = (
        bool(tem_protocolo) and str(ambiente) == '1' and marca is None
    )

    try:
        pdf = DanfeNexus.render(
            xml_limpo,
            config,
            marca_dagua=marca,
            cancelada_bfr=cancelada_bfr,
            emit_extras=emit_extras,
            nfe_saida=nfe_saida,
            leiaute_nt2026_010=usar_leiaute_nt2026_010,
        )
    except DanfeBfrError:
        raise
    except Exception as exc:
        logger.warning('Falha BrazilFiscalReport ao gerar DANFE: %s', type(exc).__name__)
        if nfe_saida is not None:
            # Em produção autorizada (tem_protocolo=True, ambiente='1', marca=None),
            # nenhum retry pode zerar nfe_saida nem remover <protNFe>.
            marca_retry = (
                resolver_marca_dagua_danfe(
                    nfe_saida,
                    ambiente,
                    tem_protocolo=bool(tem_protocolo),
                )
                if producao_autorizada_protegida
                else marca
            )
            try:
                pdf = DanfeNexus.render(
                    xml_limpo,
                    config,
                    marca_dagua=marca_retry,
                    cancelada_bfr=cancelada_bfr,
                    emit_extras=emit_extras,
                    nfe_saida=nfe_saida if producao_autorizada_protegida else None,
                    leiaute_nt2026_010=usar_leiaute_nt2026_010,
                )
                if pdf.startswith(b'%PDF'):
                    return pdf
            except Exception:
                pass
        if not producao_autorizada_protegida:
            from apps.fiscal.nfe_integracao.danfe_xml_autorizado import extrair_nfe_xml_para_bfr

            nfe_xml = extrair_nfe_xml_para_bfr(xml_limpo)
            if nfe_xml and nfe_xml != xml_limpo:
                try:
                    nfe_limpo = sanitizar_xml_para_bfr(nfe_xml)
                    pdf = DanfeNexus.render(
                        nfe_limpo,
                        config,
                        marca_dagua=marca,
                        cancelada_bfr=cancelada_bfr,
                        emit_extras=emit_extras,
                        nfe_saida=nfe_saida,
                        leiaute_nt2026_010=usar_leiaute_nt2026_010,
                    )
                    if pdf.startswith(b'%PDF'):
                        logger.info('DANFE gerado via fallback NFe sem procNFe')
                        return pdf
                except Exception:
                    pass
        detalhe = str(exc).strip() or repr(exc)
        raise DanfeBfrError(f'Não foi possível gerar o DANFE: {detalhe}') from exc

    if not pdf.startswith(b'%PDF'):
        raise DanfeBfrError('Saída não é um PDF válido.')
    return pdf


def gerar_danfe_bfr_de_xml_bytes(
    xml_bytes: bytes,
    *,
    nfe_saida=None,
    ambiente: str | None = None,
    tem_protocolo: bool | None = None,
) -> bytes:
    try:
        xml_string = xml_bytes.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise DanfeBfrError('XML deve estar em UTF-8.') from exc
    return gerar_danfe_bfr_de_xml_string(
        xml_string,
        nfe_saida=nfe_saida,
        ambiente=ambiente,
        tem_protocolo=tem_protocolo,
    )


def gerar_danfe_bfr_de_xml_string_legacy(
    xml_string: str,
    *,
    ajustes_poc: bool = False,
    nfe_saida_id: int | None = None,
    nfe_saida=None,
    ambiente: str | None = None,
    tem_protocolo: bool | None = None,
    logo_path: str | None = None,
    emit_extras: dict | None = None,
    marca_dagua: str | None = None,
) -> bytes:
    """Compat POC antiga — preferir XML preliminar nfelib; preserva identidade do emitente."""
    xml = xml_string
    if ajustes_poc:
        if nfe_saida_id is not None:
            xml = re.sub(r'<nNF>[^<]+</nNF>', f'<nNF>{int(nfe_saida_id)}</nNF>', xml, count=1)
        if '<tpAmb>' not in xml and '</ide>' in xml:
            xml = xml.replace('</ide>', '<tpAmb>2</tpAmb></ide>', 1)
    return gerar_danfe_bfr_de_xml_string(
        xml,
        nfe_saida=nfe_saida,
        ambiente=ambiente,
        tem_protocolo=tem_protocolo,
        logo_path=logo_path,
        emit_extras=emit_extras,
        marca_dagua=marca_dagua,
    )


def gerar_danfe_bfr_debug_file(
    xml: str | bytes,
    output_path: str | Path,
    *,
    nfe_saida=None,
) -> str:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(xml, bytes):
        pdf = gerar_danfe_bfr_de_xml_bytes(xml, nfe_saida=nfe_saida)
    else:
        pdf = gerar_danfe_bfr_de_xml_string(xml, nfe_saida=nfe_saida)
    path.write_bytes(pdf)
    return str(path.resolve())


def brazil_fiscal_report_disponivel() -> bool:
    try:
        _importar_danfe()
        return True
    except DanfeBfrIndisponivelError:
        return False


def gerar_danfe_bfr_nfe_preliminar(nfe_saida) -> tuple[bytes, dict[str, Any]]:
    """
    Gera DANFE Conferência via BrazilFiscalReport a partir do XML preliminar nfelib.

    Não transmite SEFAZ, não altera status fiscal, não movimenta estoque/financeiro.
    """
    from apps.fiscal.nfe_integracao.nfe_xml_preliminar import (
        AVISO_DANFE_PRELIMINAR,
        NFeXmlPreliminarError,
        gerar_xml_nfe_preliminar,
    )

    if not brazil_fiscal_report_disponivel():
        raise DanfeBfrIndisponivelError('BrazilFiscalReport indisponível neste ambiente.')

    try:
        xml_bytes = gerar_xml_nfe_preliminar(nfe_saida)
    except NFeXmlPreliminarError as exc:
        raise DanfeBfrError(str(exc)) from exc

    xml = xml_bytes.decode('utf-8')
    if _xml_tem_protocolo(xml):
        raise DanfeBfrError('XML preliminar não deve conter protocolo SEFAZ.')

    tp_amb = _tp_amb_do_xml(xml)
    pdf = gerar_danfe_bfr_de_xml_string(
        xml,
        nfe_saida=nfe_saida,
        ambiente=tp_amb,
        tem_protocolo=False,
    )

    m_chave = re.search(r'Id="NFe([0-9]{44})"', xml)
    m_nnf = re.search(r'<[\w:]*nNF>([0-9]+)</[\w:]*nNF>', xml)
    chave = m_chave.group(1) if m_chave else ''
    nnf = m_nnf.group(1) if m_nnf else ''
    marca = resolver_marca_dagua_danfe(nfe_saida, tp_amb, tem_protocolo=False)
    ambiente_label = 'producao' if tp_amb == '1' else 'homologacao'

    meta = {
        'preview': True,
        'conferencia': True,
        'preliminar': True,
        'bloqueado': False,
        'render_engine': 'brazil_fiscal_report',
        'danfe_origem': 'xml_preliminar_nfelib',
        'danfe_renderer_label': 'DANFE Conferência via XML preliminar',
        'xml_format': 'nfelib_4.00_preliminar',
        'chave_acesso_preliminar': chave,
        'numero_fiscal_preliminar': nnf,
        'numero_interno_ref': nfe_saida.numero,
        'nfe_saida_id': nfe_saida.pk,
        'numero': nfe_saida.numero,
        'status': nfe_saida.status,
        'ambiente_emissao': ambiente_label,
        'tp_amb': tp_amb,
        'content_type': 'application/pdf',
        'filename': f'danfe-conferencia-bfr-nfe-{nfe_saida.pk}.pdf',
        'marca_dagua': marca,
        'mensagens': [
            AVISO_DANFE_PRELIMINAR,
            'DANFE gerado por BrazilFiscalReport (XML preliminar).',
            'Não transmitir. Sem protocolo SEFAZ.',
        ],
    }
    return pdf, meta


def gerar_danfe_bfr_producao_autorizada(nfe_saida) -> tuple[bytes, dict[str, Any]]:
    """DANFE via XML autorizado (procNFe) — produção com protocolo SEFAZ."""
    if not brazil_fiscal_report_disponivel():
        raise DanfeBfrIndisponivelError('BrazilFiscalReport indisponível neste ambiente.')

    from apps.fiscal.nfe_integracao.danfe_xml_autorizado import resolver_xml_autorizado_danfe

    xml = resolver_xml_autorizado_danfe(nfe_saida, persistir=True)

    if not _xml_tem_protocolo(xml):
        raise DanfeBfrError('XML autorizado sem protocolo SEFAZ — DANFE indisponível.')

    tp_amb = _tp_amb_do_xml(xml)
    if tp_amb != '1':
        raise DanfeBfrError('XML autorizado de produção deve conter tpAmb=1.')

    pdf = gerar_danfe_bfr_de_xml_string(
        xml,
        nfe_saida=nfe_saida,
        ambiente='1',
        tem_protocolo=True,
    )
    marca = resolver_marca_dagua_danfe(nfe_saida, '1', tem_protocolo=True)
    meta = {
        'preview': False,
        'conferencia': False,
        'producao_autorizada': True,
        'bloqueado': False,
        'render_engine': 'brazil_fiscal_report',
        'danfe_origem': 'xml_autorizado_procNFe',
        'danfe_renderer_label': 'DANFE Produção (autorizada SEFAZ)',
        'protocolo_autorizacao': nfe_saida.protocolo_autorizacao,
        'chave_acesso': nfe_saida.chave_acesso,
        'nfe_saida_id': nfe_saida.pk,
        'numero': nfe_saida.numero_nfe or nfe_saida.numero,
        'serie': nfe_saida.serie_nfe,
        'ambiente_emissao': 'producao',
        'tp_amb': '1',
        'content_type': 'application/pdf',
        'filename': f'danfe-producao-{nfe_saida.pk}.pdf',
        'marca_dagua': marca,
        'mensagens': ['DANFE produção — documento com validade fiscal.', 'Protocolo SEFAZ real.'],
    }
    return pdf, meta


def gerar_danfe_bfr_homologacao_autorizada(nfe_saida) -> tuple[bytes, dict[str, Any]]:
    """DANFE via XML autorizado (procNFe) — homologação com protocolo real SEFAZ."""
    if not brazil_fiscal_report_disponivel():
        raise DanfeBfrIndisponivelError('BrazilFiscalReport indisponível neste ambiente.')

    from apps.fiscal.nfe_integracao.danfe_xml_autorizado import resolver_xml_autorizado_danfe

    xml = resolver_xml_autorizado_danfe(nfe_saida, persistir=True)

    if not _xml_tem_protocolo(xml):
        raise DanfeBfrError('XML autorizado sem protocolo SEFAZ — DANFE indisponível.')

    pdf = gerar_danfe_bfr_de_xml_string(
        xml,
        nfe_saida=nfe_saida,
        ambiente='2',
        tem_protocolo=True,
    )
    marca = resolver_marca_dagua_danfe(nfe_saida, '2', tem_protocolo=True)
    meta = {
        'preview': False,
        'conferencia': False,
        'homologacao_autorizada': True,
        'bloqueado': False,
        'render_engine': 'brazil_fiscal_report',
        'danfe_origem': 'xml_autorizado_procNFe',
        'danfe_renderer_label': 'DANFE Homologação (autorizada SEFAZ)',
        'protocolo_autorizacao': nfe_saida.protocolo_autorizacao,
        'chave_acesso': nfe_saida.chave_acesso,
        'nfe_saida_id': nfe_saida.pk,
        'numero': nfe_saida.numero_nfe or nfe_saida.numero,
        'serie': nfe_saida.serie_nfe,
        'ambiente_emissao': 'homologacao',
        'tp_amb': '2',
        'content_type': 'application/pdf',
        'filename': f'danfe-homologacao-{nfe_saida.pk}.pdf',
        'marca_dagua': marca,
        'mensagens': ['DANFE homologação — SEM VALOR FISCAL.', 'Protocolo SEFAZ real.'],
    }
    return pdf, meta


def gerar_danfe_bfr_autorizada(nfe_saida) -> tuple[bytes, dict[str, Any]]:
    """DANFE final via XML autorizado — produção ou homologação conforme status da NF-e."""
    from apps.fiscal.nfe_saida_bloqueio import (
        nf_autorizada_homologacao,
        nf_autorizada_producao,
        nf_cancelada_operacional,
    )

    if nf_autorizada_producao(nfe_saida):
        return gerar_danfe_bfr_producao_autorizada(nfe_saida)
    if nf_autorizada_homologacao(nfe_saida):
        return gerar_danfe_bfr_homologacao_autorizada(nfe_saida)
    if nf_cancelada_operacional(nfe_saida):
        amb = (getattr(nfe_saida, 'ambiente_emissao', '') or '').strip().lower()
        if amb == 'producao':
            return gerar_danfe_bfr_producao_autorizada(nfe_saida)
        return gerar_danfe_bfr_homologacao_autorizada(nfe_saida)
    raise DanfeBfrError('DANFE autorizado disponível apenas após autorização SEFAZ.')


def gerar_danfe_bfr_contingencia(nfe_saida) -> tuple[bytes, dict[str, Any]]:
    """DANFE de contingência (EPEC/SVC) a partir do XML assinado gravado.

    Usa o XML de contingência (chave com tpEmis 4/6/7, dhCont/xJust) — nunca
    o XML preliminar, que sairia com a chave antiga e marca de conferência.
    O protocolo do evento EPEC (quando registrado) vai nos metadados; o campo
    de protocolo de autorização do DANFE só é preenchido após a autorização
    definitiva, como no DANFE válido emitido em contingência.
    """
    if not brazil_fiscal_report_disponivel():
        raise DanfeBfrIndisponivelError('BrazilFiscalReport indisponível neste ambiente.')

    xml = (getattr(nfe_saida, 'xml_assinado', '') or '').strip()
    if not xml:
        raise DanfeBfrError('NF-e em contingência sem XML assinado para gerar o DANFE.')

    tp_emis = (getattr(nfe_saida, 'tipo_emissao', '') or '').strip()
    rotulo = {'4': 'EPEC', '6': 'SVC-AN', '7': 'SVC-RS'}.get(tp_emis, 'CONTINGÊNCIA')
    tp_amb = _tp_amb_do_xml(xml)
    marca = resolver_marca_dagua_danfe(nfe_saida, tp_amb, tem_protocolo=False)
    pdf = gerar_danfe_bfr_de_xml_string(
        xml,
        nfe_saida=nfe_saida,
        ambiente=tp_amb,
        tem_protocolo=False,
        marca_dagua=marca,
    )
    meta = {
        'preview': False,
        'conferencia': False,
        'preliminar': False,
        'contingencia': True,
        'tp_emis': tp_emis,
        'bloqueado': False,
        'render_engine': 'brazil_fiscal_report',
        'danfe_origem': 'xml_assinado_contingencia',
        'danfe_renderer_label': f'DANFE em contingência ({rotulo})',
        'protocolo_evento': getattr(nfe_saida, 'protocolo_autorizacao', '') or '',
        'chave_acesso': getattr(nfe_saida, 'chave_acesso', '') or '',
        'nfe_saida_id': nfe_saida.pk,
        'numero': getattr(nfe_saida, 'numero_nfe', '') or getattr(nfe_saida, 'numero', ''),
        'serie': getattr(nfe_saida, 'serie_nfe', ''),
        'ambiente_emissao': 'producao' if tp_amb == '1' else 'homologacao',
        'tp_amb': tp_amb,
        'content_type': 'application/pdf',
        'filename': f'danfe-contingencia-{rotulo.lower()}-{nfe_saida.pk}.pdf',
        'marca_dagua': marca,
        'mensagens': [
            f'DANFE em contingência ({rotulo}) gerado do XML assinado.',
            'Autorização definitiva pendente de transmissão.',
        ],
    }
    return pdf, meta


def gerar_danfe_bfr_de_nfe_saida_preview(nfe_saida) -> tuple[bytes, dict[str, Any]]:
    """Fluxo legado POC — delega para XML preliminar quando possível.

    NF em contingência (tpEmis 4/6/7) com XML assinado e ainda sem
    autorização definitiva sai pelo DANFE de contingência (chave e legenda
    corretas), nunca pelo preliminar/conferência.
    """
    from apps.fiscal.nfe_saida_xml_nfelib import NFeXmlNfelibError

    tp_emis = (getattr(nfe_saida, 'tipo_emissao', '') or '').strip()
    status_emissao = (getattr(nfe_saida, 'status_emissao_sefaz', '') or '').strip()
    if (
        tp_emis in ('4', '6', '7')
        and (getattr(nfe_saida, 'xml_assinado', '') or '').strip()
        and status_emissao not in ('AUTORIZADA_PRODUCAO', 'AUTORIZADA_HOMOLOGACAO')
    ):
        return gerar_danfe_bfr_contingencia(nfe_saida)

    try:
        return gerar_danfe_bfr_nfe_preliminar(nfe_saida)
    except (DanfeBfrError, DanfeBfrIndisponivelError) as exc_preliminar:
        logger.warning(
            'DANFE preliminar falhou para NF-e %s (%s); usando XML prévia preservando identidade do emitente.',
            getattr(nfe_saida, 'pk', None),
            exc_preliminar,
        )
        from apps.fiscal.nfe_saida_preview import gerar_preview_xml_nfe_saida

        try:
            preview = gerar_preview_xml_nfe_saida(nfe_saida)
        except NFeXmlNfelibError as exc:
            raise DanfeBfrError(str(exc)) from exc
        if preview.get('bloqueado'):
            return b'', {
                'bloqueado': True,
                'mensagens': preview.get('mensagens') or [],
                'render_engine': 'brazil_fiscal_report_legacy',
            }
        xml_preview = preview.get('xml') or ''
        tp_amb = _tp_amb_do_xml(xml_preview)
        marca = resolver_marca_dagua_danfe(nfe_saida, tp_amb, tem_protocolo=False)
        pdf = gerar_danfe_bfr_de_xml_string_legacy(
            xml_preview,
            ajustes_poc=True,
            nfe_saida_id=nfe_saida.pk,
            nfe_saida=nfe_saida,
            ambiente=tp_amb,
            tem_protocolo=False,
            marca_dagua=marca,
        )
        return pdf, {
            'preview': True,
            'conferencia': True,
            'bloqueado': False,
            'render_engine': 'brazil_fiscal_report_legacy',
            'danfe_origem': 'xml_previa_simplificada',
            'danfe_renderer_label': 'DANFE Conferência (XML prévia legado)',
            'nfe_saida_id': nfe_saida.pk,
            'tp_amb': tp_amb,
            'marca_dagua': marca,
            'content_type': 'application/pdf',
            'filename': f'danfe-bfr-legacy-nfe-{nfe_saida.pk}.pdf',
        }
