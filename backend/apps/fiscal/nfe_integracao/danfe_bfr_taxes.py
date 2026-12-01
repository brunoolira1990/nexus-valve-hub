"""
DANFE BFR — quadro Cálculo do Imposto: rótulo «VALOR TOTAL DOS PRODUTOS» em duas linhas.

A biblioteca usa uma única linha na célula estreita e corta o «S» final.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from fpdf.enums import MethodReturnValue

from brazilfiscalreport.danfe.danfe import extract_text, format_number
from brazilfiscalreport.danfe.danfe_basic_field import DanfeBasicField
from brazilfiscalreport.danfe.danfe_block import DanfeBlock
from brazilfiscalreport.danfe.danfe_conf import DEFAULT_FIELD_HEIGHT, DEFAULT_HEIGHT_FONT_CONTENT
from brazilfiscalreport.danfe.models import BaseFieldInfo

from apps.fiscal.danfe_conferencia_layout import IMPOSTO_LABELS_DISPLAY

LABEL_VALOR_TOTAL_PRODUTOS = IMPOSTO_LABELS_DISPLAY['imp_valor_produtos']

FACULTATIVOS_ICMS_NT2026: tuple[tuple[str, str, int], ...] = (
    ('vICMSDeson', 'VALOR ICMS DESONERADO', 2),
    ('vFCP', 'VALOR DO FCP', 2),
    ('vFCPST', 'VALOR DO FCP ST', 2),
    ('vICMSUFDest', 'ICMS UF DESTINO', 2),
    ('vFCPUFDest', 'FCP UF DESTINO', 2),
    ('qBCMono', 'QTD. BC ICMS MONO.', 4),
    ('vICMSMono', 'VALOR ICMS MONO.', 2),
    ('qBCMonoReten', 'QTD. BC MONO. RETEN.', 4),
    ('vICMSMonoReten', 'VALOR ICMS MONO. RETEN.', 2),
)


def _local_name(tag: str) -> str:
    return tag.rsplit('}', 1)[-1] if isinstance(tag, str) else ''


def _find_child(node, tag: str):
    if node is None:
        return None
    for child in node:
        if _local_name(child.tag) == tag:
            return child
    return None


def _find_path(node, *tags: str):
    curr = node
    for tag in tags:
        curr = _find_child(curr, tag)
        if curr is None:
            return None
    return curr


def _text_path(node, *tags: str) -> str | None:
    el = _find_path(node, *tags)
    if el is None or el.text is None:
        return None
    texto = el.text.strip()
    return texto if texto else None


def _text_descendant(node, tag: str) -> str | None:
    if node is None:
        return None
    for el in node.iter():
        if el is node:
            continue
        if _local_name(el.tag) == tag and el.text is not None:
            texto = el.text.strip()
            if texto:
                return texto
    return None


def _format_valor_nt2026(raw: str | None, precision: int = 2) -> str:
    zero = format_number('0', precision=precision)
    if raw is None or not str(raw).strip():
        return zero
    return format_number(str(raw).strip(), precision=precision) or zero


def _valor_positivo_nt2026(raw: str | None) -> bool:
    """Retorna True somente quando o valor numérico da tag facultativa é estritamente maior que zero."""
    if raw is None:
        return False
    texto = str(raw).strip()
    if not texto:
        return False
    try:
        return Decimal(texto.replace(',', '.')) > 0
    except (InvalidOperation, ValueError):
        return False


def _extrair_facultativos_icms_nt2026(totais_node) -> list[BaseFieldInfo]:
    icms_tot = _find_child(totais_node, 'ICMSTot')
    if icms_tot is None:
        return []
    campos: list[BaseFieldInfo] = []
    for tag, label, precision in FACULTATIVOS_ICMS_NT2026:
        raw = _text_path(icms_tot, tag)
        if _valor_positivo_nt2026(raw):
            campos.append(
                BaseFieldInfo(
                    w=0,
                    description=label,
                    content=_format_valor_nt2026(raw, precision=precision),
                    type='number',
                )
            )
    return campos


def _valor_icms_tot(totais_node, icms_tot_node, tag: str) -> str:
    """Lê tag numérica prioritariamente de <total>/<ICMSTot>, evitando colisão com outros subblocos."""
    raw = _text_path(icms_tot_node, tag) if icms_tot_node is not None else None
    if raw is None:
        raw = extract_text(totais_node, tag)
    return _format_valor_nt2026(raw, precision=2)


def _draw_totais_nt2026_010(danfe) -> None:
    """Desenha os 3 blocos de totais da NT 2026.010 (sem PIS/COFINS):
    1) TOTAL DOS PRODUTOS E TOTAL DA NOTA
    2) TOTAL DO ICMS / IPI (+ facultativos positivos, omitindo zerados)
    3) TOTAL DO IBS/CBS/IS
    """
    totais = getattr(danfe, 'totais', None)
    icms_tot = _find_child(totais, 'ICMSTot')

    v_bc = _valor_icms_tot(totais, icms_tot, 'vBC')
    v_icms = _valor_icms_tot(totais, icms_tot, 'vICMS')
    v_bcst = _valor_icms_tot(totais, icms_tot, 'vBCST')
    v_st = _valor_icms_tot(totais, icms_tot, 'vST')
    v_prod = _valor_icms_tot(totais, icms_tot, 'vProd')
    v_frete = _valor_icms_tot(totais, icms_tot, 'vFrete')
    v_seg = _valor_icms_tot(totais, icms_tot, 'vSeg')
    v_desc = _valor_icms_tot(totais, icms_tot, 'vDesc')
    v_outro = _valor_icms_tot(totais, icms_tot, 'vOutro')
    v_ipi = _valor_icms_tot(totais, icms_tot, 'vIPI')
    v_nf = _valor_icms_tot(totais, icms_tot, 'vNF')
    v_tot_trib = _valor_icms_tot(totais, icms_tot, 'vTotTrib')

    # 1. TOTAL DOS PRODUTOS E TOTAL DA NOTA
    block_produtos = NexusDanfeBlock(
        description='TOTAL DOS PRODUTOS E TOTAL DA NOTA',
        rows_heights=(DEFAULT_FIELD_HEIGHT,),
        pdf=danfe,
    )
    linha_produtos = [
        BaseFieldInfo(w=0, description=LABEL_VALOR_TOTAL_PRODUTOS, content=v_prod, type='number'),
        BaseFieldInfo(w=0, description='VALOR DO FRETE', content=v_frete, type='number'),
        BaseFieldInfo(w=0, description='VALOR DO SEGURO', content=v_seg, type='number'),
        BaseFieldInfo(w=0, description='DESCONTO', content=v_desc, type='number'),
        BaseFieldInfo(w=0, description='OUTRAS DESPESAS\nACESSÓRIAS', content=v_outro, type='number'),
        BaseFieldInfo(w=0, description='VALOR APROX.\nTRIBUTOS', content=v_tot_trib, type='number'),
        BaseFieldInfo(w=0, description='VALOR TOTAL\nDA NOTA', content=v_nf, type='number'),
    ]
    block_produtos.add_fields([linha_produtos])
    block_produtos.render()

    # 2. TOTAL DO ICMS / IPI (NT 2026.010: sem PIS/COFINS; + facultativos positivos)
    linha_icms_ipi = [
        BaseFieldInfo(w=0, description='BASE DE CÁLCULO DO ICMS', content=v_bc, type='number'),
        BaseFieldInfo(w=0, description='VALOR DO ICMS', content=v_icms, type='number'),
        BaseFieldInfo(w=0, description='BASE DE CÁLCULO DO ICMS ST', content=v_bcst, type='number'),
        BaseFieldInfo(w=0, description='VALOR DO ICMS ST', content=v_st, type='number'),
        BaseFieldInfo(w=0, description='VALOR DO IPI', content=v_ipi, type='number'),
    ]

    linhas_icms_ipi = [linha_icms_ipi]
    facultativos = _extrair_facultativos_icms_nt2026(totais)
    if facultativos:
        linhas_icms_ipi.extend(
            facultativos[i : i + 4] for i in range(0, len(facultativos), 4)
        )

    block_icms_ipi = NexusDanfeBlock(
        description='TOTAL DO ICMS / IPI',
        rows_heights=tuple(DEFAULT_FIELD_HEIGHT for _ in linhas_icms_ipi),
        pdf=danfe,
    )
    block_icms_ipi.add_fields(linhas_icms_ipi)
    block_icms_ipi.render()

    # 3. TOTAL DO IBS/CBS/IS
    ibscbs_tot = _find_child(totais, 'IBSCBSTot')
    is_tot = _find_child(totais, 'ISTot')

    v_cbs = _format_valor_nt2026(
        _text_path(ibscbs_tot, 'gCBS', 'vCBS') or _text_descendant(ibscbs_tot, 'vCBS')
    )
    v_ibs_uf = _format_valor_nt2026(
        _text_path(ibscbs_tot, 'gIBS', 'gIBSUF', 'vIBSUF')
        or _text_descendant(ibscbs_tot, 'vIBSUF')
    )
    v_ibs_mun = _format_valor_nt2026(
        _text_path(ibscbs_tot, 'gIBS', 'gIBSMun', 'vIBSMun')
        or _text_descendant(ibscbs_tot, 'vIBSMun')
    )
    v_is = _format_valor_nt2026(
        _text_path(is_tot, 'vIS') or _text_descendant(is_tot, 'vIS')
    )

    v_ibs_mono = _format_valor_nt2026(
        _text_path(ibscbs_tot, 'gMono', 'vIBSMono')
        or _text_descendant(ibscbs_tot, 'vIBSMono')
    )
    v_cbs_mono = _format_valor_nt2026(
        _text_path(ibscbs_tot, 'gMono', 'vCBSMono')
        or _text_descendant(ibscbs_tot, 'vCBSMono')
    )
    v_ibs_mono_reten = _format_valor_nt2026(
        _text_path(ibscbs_tot, 'gMono', 'vIBSMonoReten')
        or _text_descendant(ibscbs_tot, 'vIBSMonoReten')
    )
    v_cbs_mono_reten = _format_valor_nt2026(
        _text_path(ibscbs_tot, 'gMono', 'vCBSMonoReten')
        or _text_descendant(ibscbs_tot, 'vCBSMonoReten')
    )

    block_reforma = NexusDanfeBlock(
        description='TOTAL DO IBS/CBS/IS',
        rows_heights=(
            DEFAULT_FIELD_HEIGHT,
            DEFAULT_FIELD_HEIGHT,
        ),
        pdf=danfe,
    )
    linha_1 = [
        BaseFieldInfo(w=0, description='VALOR DA CBS', content=v_cbs, type='number'),
        BaseFieldInfo(w=0, description='VALOR DO IBS UF', content=v_ibs_uf, type='number'),
        BaseFieldInfo(w=0, description='VALOR DO IBS MUN.', content=v_ibs_mun, type='number'),
        BaseFieldInfo(w=0, description='VALOR DO IS', content=v_is, type='number'),
    ]
    linha_2 = [
        BaseFieldInfo(w=0, description='VALOR IBS MONOFÁSICO', content=v_ibs_mono, type='number'),
        BaseFieldInfo(w=0, description='VALOR CBS MONOFÁSICO', content=v_cbs_mono, type='number'),
        BaseFieldInfo(
            w=0,
            description='VALOR IBS MONO. RETENÇÃO',
            content=v_ibs_mono_reten,
            type='number',
        ),
        BaseFieldInfo(
            w=0,
            description='VALOR CBS MONO. RETENÇÃO',
            content=v_cbs_mono_reten,
            type='number',
        ),
    ]
    block_reforma.add_fields([linha_1, linha_2])
    block_reforma.render()


class NexusDanfeBasicField(DanfeBasicField):
    """Rótulo com quebra de linha quando a descrição contém \\n; valor no rodapé da célula."""

    def render(self):
        from brazilfiscalreport.pdf_element import Element

        Element.render(self)
        pdf = self.pdf
        pdf.set_xy(x=self.x, y=self.y)

        font_size_desc = pdf.get_font_size('FONT_SIZE_DESC')
        h_font_desc = pdf.get_font_size('H_FONT_DESC')
        font_size_cont = pdf.get_font_size('FONT_SIZE_CONT', True)
        line_h_cont = DEFAULT_HEIGHT_FONT_CONTENT
        pad_bottom = 0.2

        pdf.set_font(pdf.default_font, '', font_size_desc)
        if '\n' in self.description:
            lines = [ln for ln in self.description.split('\n') if ln]
            reserva_valor = line_h_cont + pad_bottom + 0.1
            lh_desc = min(h_font_desc * 0.9, max(1.8, (self.h - reserva_valor) / max(len(lines), 1)))
            for ln in lines:
                pdf.set_x(self.x)
                pdf.cell(w=self.w, h=lh_desc, text=ln, new_x='LEFT', new_y='NEXT', align='L')
        else:
            pdf.cell(
                w=self.w,
                h=h_font_desc,
                text=self.description,
                new_x='LEFT',
                new_y='NEXT',
                align='L',
            )

        if self.type in ['protocolo', 'chave_acesso']:
            pdf.set_font(pdf.default_font, 'B', font_size_cont)
            align = 'C'
        else:
            pdf.set_font(pdf.default_font, '', font_size_cont)
            align = 'R' if self.type == 'number' else 'L'

        y_val = self.y + self.h - line_h_cont - pad_bottom
        pdf.set_xy(self.x, y_val)
        texto = self.content or ''
        if self.type == 'number' and texto and '\n' not in texto:
            pdf.cell(w=self.w, h=line_h_cont, text=texto, align=align, new_x='LEFT', new_y='TOP')
            self._content_lines = [texto]
        else:
            self._content_lines = pdf.multi_cell(
                w=self.w,
                h=line_h_cont,
                text=texto,
                align=align,
                output=MethodReturnValue.LINES,
            )
        desc_used = h_font_desc if '\n' not in self.description else (self.h - line_h_cont - pad_bottom)
        content_height = max(0.0, self.h - desc_used)
        self._max_content_lines = int(content_height // line_h_cont) if line_h_cont else 0


class NexusDanfeBlock(DanfeBlock):
    def add_fields(self, fields_list):
        for i, fields_line in enumerate(fields_list):
            fields = self.calculate_fields_width(fields_line)
            for field_info in fields:
                self.add_field(
                    NexusDanfeBasicField(
                        w=field_info.w,
                        h=self.rows_heights[i],
                        description=field_info.description,
                        content=field_info.content,
                        type=field_info.type,
                        pdf=self.pdf,
                    )
                )


def draw_taxes_nexus(self) -> None:
    """Substitui Danfe._draw_taxes — layout legado (< 01/12/2026) ou blocos NT 2026.010."""
    if getattr(self, 'leiaute_nt2026_010', False):
        _draw_totais_nt2026_010(self)
        return

    block_impostos = NexusDanfeBlock(
        description='CÁLCULO DO IMPOSTO',
        rows_heights=(
            DEFAULT_FIELD_HEIGHT,
            DEFAULT_FIELD_HEIGHT,
        ),
        pdf=self,
    )

    v_bc = format_number(extract_text(self.totais, 'vBC'), precision=2)
    v_icms = format_number(extract_text(self.totais, 'vICMS'), precision=2)
    v_bcst = format_number(extract_text(self.totais, 'vBCST'), precision=2)
    v_st = format_number(extract_text(self.totais, 'vST'), precision=2)
    v_pis = format_number(extract_text(self.totais, 'vPIS'), precision=2)
    v_prod = format_number(extract_text(self.totais, 'vProd'), precision=2)
    v_frete = format_number(extract_text(self.totais, 'vFrete'), precision=2)
    v_seg = format_number(extract_text(self.totais, 'vSeg'), precision=2)
    v_desc = format_number(extract_text(self.totais, 'vDesc'), precision=2)
    v_outro = format_number(extract_text(self.totais, 'vOutro'), precision=2)
    v_ipi = format_number(extract_text(self.totais, 'vIPI'), precision=2)
    v_confins = format_number(extract_text(self.totais, 'vCOFINS'), precision=2)
    v_nf = format_number(extract_text(self.totais, 'vNF'), precision=2)
    v_tot_trib = format_number(extract_text(self.totais, 'vTotTrib'), precision=2)

    fields_line1 = [
        BaseFieldInfo(w=30, description='BASE DE CÁLCULO DO ICMS', content=v_bc, type='number'),
        BaseFieldInfo(w=30, description='VALOR DO ICMS', content=v_icms, type='number'),
        BaseFieldInfo(
            w=30,
            description='BASE DE CÁLCULO DO ICMS ST',
            content=v_bcst,
            type='number',
        ),
        BaseFieldInfo(w=30, description='VALOR DO ICMS ST ', content=v_st, type='number'),
        BaseFieldInfo(
            w=30,
            description='VALOR APROX. TRIBUTOS',
            content=v_tot_trib,
            type='number',
        ),
        BaseFieldInfo(
            w=0,
            description=LABEL_VALOR_TOTAL_PRODUTOS,
            content=v_prod,
            type='number',
        ),
    ]
    fields_line2 = [
        BaseFieldInfo(w=30, description='VALOR DO FRETE', content=v_frete, type='number'),
        BaseFieldInfo(w=30, description='VALOR DO SEGURO', content=v_seg, type='number'),
        BaseFieldInfo(w=30, description='DESCONTO', content=v_desc, type='number'),
        BaseFieldInfo(
            w=30,
            description='OUTRAS DESPESAS ACESSÓRIAS',
            content=v_outro,
            type='number',
        ),
        BaseFieldInfo(w=30, description='VALOR DO IPI', content=v_ipi, type='number'),
        BaseFieldInfo(w=0, description='VALOR TOTAL DA NOTA', content=v_nf, type='number'),
    ]
    if self.display_pis_cofins:
        fields_line1.insert(
            -1,
            BaseFieldInfo(w=0, description='VALOR DO PIS', content=v_pis, type='number'),
        )
        fields_line2.insert(
            -1,
            BaseFieldInfo(w=0, description='VALOR DO COFINS', content=v_confins, type='number'),
        )
    block_impostos.add_fields([fields_line1, fields_line2])
    block_impostos.render()
