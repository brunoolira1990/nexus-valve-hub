"""SPEC F — Track B-G: Geometria das colunas do item no DANFE NT 2026.010."""

from __future__ import annotations

import io
import os
import tempfile

from PIL import Image
from brazilfiscalreport.danfe.config import DanfeConfig
from django.test import TestCase
from pypdf import PdfReader

from apps.fiscal.nfe_integracao.danfe_brazil_fiscal_report import (
    DanfeNexus,
    ProductInfoNt2026,
    _montar_config_danfe,
    format_quantidade_danfe,
    gerar_danfe_bfr_de_xml_string,
    sanitizar_xml_para_bfr,
)
from apps.fiscal.tests.danfe_pdf_assertions import compact_pdf_text, pdf_text
from apps.fiscal.tests.test_danfe_leiaute_nt2026_visual import _xml_nfe_nt2026


def _dois_itens_nt2026_xml() -> str:
    return (
        '<det nItem="1">'
        '<prod>'
        '<cProd>VALV-101</cProd><cEAN>SEM GTIN</cEAN>'
        '<xProd>VALVULA ESFERA INOX 2 POL</xProd>'
        '<NCM>84818099</NCM><CFOP>5102</CFOP>'
        '<uCom>UN</uCom><qCom>2.0000</qCom><vUnCom>250.00</vUnCom><vProd>500.00</vProd>'
        '<cEANTrib>SEM GTIN</cEANTrib><uTrib>UN</uTrib><qTrib>2.0000</qTrib><vUnTrib>250.00</vUnTrib>'
        '<indTot>1</indTot>'
        '</prod>'
        '<imposto>'
        '<ICMS><ICMS00><orig>0</orig><CST>00</CST><modBC>3</modBC>'
        '<vBC>500.00</vBC><pICMS>18.00</pICMS><vICMS>90.00</vICMS></ICMS00></ICMS>'
        '<IPI><cEnq>999</cEnq><IPITrib><CST>50</CST><vBC>400.00</vBC><pIPI>5.00</pIPI><vIPI>20.00</vIPI></IPITrib></IPI>'
        '<IS><CSTIS>000</CSTIS><cClassTribIS>000001</cClassTribIS>'
        '<vBCIS>300.00</vBCIS><pIS>7.5000</pIS><vIS>22.50</vIS></IS>'
        '<IBSCBS><CST>000</CST><cClassTrib>000001</cClassTrib>'
        '<gIBSCBS><vBC>500.00</vBC>'
        '<gIBSUF><pIBSUF>0.1000</pIBSUF><vIBSUF>0.50</vIBSUF></gIBSUF>'
        '<gIBSMun><pIBSMun>0.0500</pIBSMun><vIBSMun>0.25</vIBSMun></gIBSMun>'
        '<vIBS>0.75</vIBS>'
        '<gCBS><pCBS>0.9000</pCBS><vCBS>4.50</vCBS></gCBS>'
        '</gIBSCBS></IBSCBS>'
        '</imposto>'
        '<infAdProd>Lote A1 - Certificado EN10204</infAdProd>'
        '</det>'
        '<det nItem="2">'
        '<prod>'
        '<cProd>ATU-202</cProd><cEAN>SEM GTIN</cEAN>'
        '<xProd>ATUADOR PNEUMATICO DUPLA ACAO</xProd>'
        '<NCM>84123110</NCM><CFOP>5102</CFOP>'
        '<uCom>PC</uCom><qCom>1.0000</qCom><vUnCom>1000.00</vUnCom><vProd>1000.00</vProd>'
        '<cEANTrib>SEM GTIN</cEANTrib><uTrib>PC</uTrib><qTrib>1.0000</qTrib><vUnTrib>1000.00</vUnTrib>'
        '<indTot>1</indTot>'
        '</prod>'
        '<imposto>'
        '<ICMS><ICMS00><orig>0</orig><CST>00</CST><modBC>3</modBC>'
        '<vBC>1000.00</vBC><pICMS>12.00</pICMS><vICMS>120.00</vICMS></ICMS00></ICMS>'
        '<IPI><cEnq>999</cEnq><IPITrib><CST>50</CST><vBC>1000.00</vBC><pIPI>3.25</pIPI><vIPI>32.50</vIPI></IPITrib></IPI>'
        '<IS><CSTIS>000</CSTIS><cClassTribIS>000002</cClassTribIS>'
        '<vBCIS>200.00</vBCIS><pIS>6.2500</pIS><vIS>12.50</vIS></IS>'
        '<IBSCBS><CST>200</CST><cClassTrib>200003</cClassTrib>'
        '<gIBSCBS><vBC>1000.00</vBC>'
        '<gIBSUF><pIBSUF>11.1100</pIBSUF>'
        '<gRed><pRedAliq>60.0000</pRedAliq><pAliqEfet>4.4400</pAliqEfet></gRed>'
        '<vIBSUF>44.40</vIBSUF></gIBSUF>'
        '<gIBSMun><pIBSMun>5.5500</pIBSMun>'
        '<gRed><pRedAliq>60.0000</pRedAliq><pAliqEfet>2.2200</pAliqEfet></gRed>'
        '<vIBSMun>22.20</vIBSMun></gIBSMun>'
        '<vIBS>66.60</vIBS>'
        '<gCBS><pCBS>8.8800</pCBS>'
        '<gRed><pRedAliq>60.0000</pRedAliq><pAliqEfet>3.5500</pAliqEfet></gRed>'
        '<vCBS>35.50</vCBS></gCBS>'
        '</gIBSCBS></IBSCBS>'
        '</imposto>'
        '</det>'
    )


def _extrair_x_cabecalhos_tributo(pdf_bytes: bytes) -> dict[str, float]:
    """Extrai a coordenada X real no PDF dos cabeçalhos BASES, ALÍQUOTAS e VALOR na tabela de itens.

    Usa ``visitor_operand_before`` em operadores ``Tj``/``TJ`` porque, quando todos os
    cabeçalhos ficam em uma única linha (mesmo Y), o ``visitor_text`` do pypdf injeta
    espaço sintético com ``tm=(0, 0)`` para fragmentos subsequentes na mesma linha.
    """
    reader = PdfReader(io.BytesIO(pdf_bytes))
    coords: dict[str, float] = {}

    def _decodificar_arg(arg) -> str:
        if isinstance(arg, bytes):
            return arg.decode('latin-1', errors='ignore')
        if isinstance(arg, str):
            return arg
        if isinstance(arg, list):
            return ''.join(_decodificar_arg(el) for el in arg if isinstance(el, (bytes, str)))
        return ''

    def _visitor_op(op, args, cm, tm):
        if op not in (b'Tj', b'TJ') or not args:
            return
        t = _decodificar_arg(args[0]).strip().upper()
        if not t:
            return
        x = float(tm[4])
        if x <= 0:
            return
        if t.startswith('BASES DE C') and 'BASES' not in coords:
            coords['BASES'] = x
        elif (t.startswith('ALÍQUOTAS') or t.startswith('ALIQUOTAS')) and 'ALIQUOTAS' not in coords:
            coords['ALIQUOTAS'] = x
        elif t.startswith('VALOR DOS TRIBUTOS') and 'VALOR' not in coords:
            coords['VALOR'] = x

    reader.pages[0].extract_text(visitor_operand_before=_visitor_op)
    return coords


class DanfeGeometriaItemNt2026Tests(TestCase):
    def _xml_dois_itens(self, *, dh_emi: str = '2026-12-01T10:00:00-03:00', tp_imp: str = '1') -> str:
        xml = _xml_nfe_nt2026(dh_emi=dh_emi, itens_xml=_dois_itens_nt2026_xml())
        if tp_imp != '1':
            xml = xml.replace('<tpImp>1</tpImp>', f'<tpImp>{tp_imp}</tpImp>', 1)
        return xml

    def test_01_ordem_colunas_tributo_x_coords_bases_aliquotas_valor(self):
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tf:
            Image.new('RGB', (120, 60), color=(20, 80, 160)).save(tf.name, format='PNG')
            logo_tmp = tf.name

        try:
            xml = self._xml_dois_itens(dh_emi='2026-12-01T10:00:00-03:00', tp_imp='1')
            pdf = gerar_danfe_bfr_de_xml_string(
                xml,
                tem_protocolo=True,
                ambiente='1',
                logo_path=logo_tmp,
            )
            self.assertTrue(pdf.startswith(b'%PDF'))
            self.assertIn(b'/Subtype /Image', pdf)

            coords = _extrair_x_cabecalhos_tributo(pdf)
            self.assertIn('BASES', coords, f'Cabeçalho BASES não encontrado em {coords}')
            self.assertIn('ALIQUOTAS', coords, f'Cabeçalho ALÍQUOTAS não encontrado em {coords}')
            self.assertIn('VALOR', coords, f'Cabeçalho VALOR não encontrado em {coords}')
            self.assertGreater(coords['BASES'], 300.0, f'Esperado x real > 300pt para BASES: {coords}')
            self.assertLess(
                coords['BASES'],
                coords['ALIQUOTAS'],
                f'Esperado BASES.x < ALIQUOTAS.x, obteve {coords}',
            )
            self.assertLess(
                coords['ALIQUOTAS'],
                coords['VALOR'],
                f'Esperado ALIQUOTAS.x < VALOR.x, obteve {coords}',
            )
        finally:
            if os.path.exists(logo_tmp):
                os.unlink(logo_tmp)

    def test_02_pareamento_4_3_3_e_descricao_duas_linhas_em_dois_itens(self):
        xml = sanitizar_xml_para_bfr(self._xml_dois_itens(dh_emi='2026-12-01T10:00:00-03:00'))
        cfg = _montar_config_danfe(DanfeConfig, xml=xml)
        DanfeCls = DanfeNexus._criar_classe()
        danfe = DanfeCls(xml=xml, config=cfg, leiaute_nt2026_010=True)

        self.assertEqual(len(danfe.products), 2)
        p1, p2 = danfe.products
        self.assertIsInstance(p1, ProductInfoNt2026)
        self.assertIsInstance(p2, ProductInfoNt2026)

        # Item 1 — Descrição: linha 1 = nome + [info adicionais]; linha 2 = [NCM][cClassTrib] (sem prefixo UB14)
        desc1 = p1.description.splitlines()
        self.assertEqual(len(desc1), 2, desc1)
        self.assertEqual(desc1[0], 'VALVULA ESFERA INOX 2 POL [Lote A1 - Certificado EN10204]')
        self.assertEqual(desc1[1], '[NCM 84818099] [cClassTrib 000001]')
        self.assertNotIn('UB14', p1.description)

        self.assertEqual(len(p1), 9)
        self.assertEqual(len(p2), 9)
        self.assertEqual(p1.cst_cfop, '000\n5102')
        self.assertEqual(p1.qtd_un, '2\nUN')

        # Item 1 — BASES: 4 linhas rotuladas ICMS / IBS/CBS / IS / IPI
        bases1 = p1.bases.splitlines()
        self.assertEqual(
            bases1,
            ['ICMS: 500,00', 'IBS/CBS: 500,00', 'IS: 300,00', 'IPI: 400,00'],
        )

        # Item 1 — ALÍQUOTAS: 3 linhas pareadas ICMS-CBS / IBS UF-IPI / IBS MUN-IS
        aliq1 = p1.aliquotas.splitlines()
        self.assertEqual(
            aliq1,
            [
                'ICMS 18,00% / CBS 0,90%',
                'IBS UF 0,10% / IPI 5,00%',
                'IBS MUN 0,05% / IS 7,50%',
            ],
        )

        # Item 1 — VALOR DOS TRIBUTOS: 3 linhas pareadas ICMS-CBS / IBS UF-IPI / IBS MUN-IS
        val1 = p1.valores.splitlines()
        self.assertEqual(
            val1,
            [
                'ICMS 90,00 / CBS 4,50',
                'IBS UF 0,50 / IPI 20,00',
                'IBS MUN 0,25 / IS 22,50',
            ],
        )

        # Item 2 — Sem infAdProd (linha 1 = nome puro, linha 2 = [NCM][cClassTrib]) + gRed->pAliqEfet intacta
        desc2 = p2.description.splitlines()
        self.assertEqual(desc2, ['ATUADOR PNEUMATICO DUPLA ACAO', '[NCM 84123110] [cClassTrib 200003]'])
        self.assertNotIn('UB14', p2.description)
        self.assertEqual(p2.cst_cfop, '000\n5102')
        self.assertEqual(p2.qtd_un, '1\nPC')
        self.assertEqual(
            p2.bases.splitlines(),
            ['ICMS: 1.000,00', 'IBS/CBS: 1.000,00', 'IS: 200,00', 'IPI: 1.000,00'],
        )
        self.assertEqual(
            p2.aliquotas.splitlines(),
            [
                'ICMS 12,00% / CBS 3,55%',
                'IBS UF 4,44% / IPI 3,25%',
                'IBS MUN 2,22% / IS 6,25%',
            ],
        )
        self.assertEqual(
            p2.valores.splitlines(),
            [
                'ICMS 120,00 / CBS 35,50',
                'IBS UF 44,40 / IPI 32,50',
                'IBS MUN 22,20 / IS 12,50',
            ],
        )

    def test_03_orientacoes_retrato_tpimp1_e_paisagem_tpimp2_respeitam_ordem_colunas(self):
        for tp_imp, espera_landscape in (('1', False), ('2', True)):
            xml = self._xml_dois_itens(dh_emi='2026-12-01T10:00:00-03:00', tp_imp=tp_imp)
            pdf = gerar_danfe_bfr_de_xml_string(xml, tem_protocolo=True, ambiente='1')
            self.assertTrue(pdf.startswith(b'%PDF'))

            reader = PdfReader(io.BytesIO(pdf))
            mb = reader.pages[0].mediabox
            width, height = float(mb.width), float(mb.height)
            self.assertEqual(width > height, espera_landscape, f'tpImp={tp_imp} mediabox=({width}, {height})')

            coords = _extrair_x_cabecalhos_tributo(pdf)
            self.assertLess(coords['BASES'], coords['ALIQUOTAS'], f'tpImp={tp_imp} coords={coords}')
            self.assertLess(coords['ALIQUOTAS'], coords['VALOR'], f'tpImp={tp_imp} coords={coords}')

            comp = compact_pdf_text(pdf_text(pdf))
            self.assertIn('VALVULAESFERAINOX2POL[LOTEA1CERTIFICADOEN10204]', comp)
            self.assertIn('[NCM84818099][CCLASSTRIB000001]', comp)
            self.assertIn('[NCM84123110][CCLASSTRIB200003]', comp)
            self.assertNotIn('UB14', comp)
            self.assertIn('TOTALDOSPRODUTOSETOTALDANOTA', comp)
            self.assertIn('TOTALDOICMS/IPI', comp)
            self.assertIn('TOTALDOIBS/CBS/IS', comp)

    def test_04_nota_30_11_2026_mantem_14_colunas_legado_sem_alteracao(self):
        xml = sanitizar_xml_para_bfr(self._xml_dois_itens(dh_emi='2026-11-30T23:59:59-03:00'))
        cfg = _montar_config_danfe(DanfeConfig, xml=xml)
        DanfeCls = DanfeNexus._criar_classe()
        danfe = DanfeCls(xml=xml, config=cfg, leiaute_nt2026_010=False)

        self.assertEqual(len(danfe.products), 2)
        self.assertEqual(len(danfe.products[0]), 14)
        self.assertNotIsInstance(danfe.products[0], ProductInfoNt2026)
        self.assertEqual(danfe.products[0].qty, '2')
        self.assertEqual(danfe.products[1].qty, '1')

    def test_05_formatacao_quantidade_limpa_nt2026_e_legado_sem_alterar_xml(self):
        casos = [
            ('20.0000', '20'),
            ('1200.0000', '1.200'),
            ('20.5000', '20,5'),
            ('20.2500', '20,25'),
            ('0.1250', '0,125'),
            ('0.0001', '0,0001'),
            ('1200.5000', '1.200,5'),
            ('0.0000', '0'),
            ('', '0'),
            (None, '0'),
        ]
        for entrada, esperado in casos:
            self.assertEqual(format_quantidade_danfe(entrada), esperado, f'entrada={entrada!r}')

        for q_xml, q_danfe in (
            ('20.0000', '20'),
            ('1200.0000', '1.200'),
            ('20.5000', '20,5'),
            ('20.2500', '20,25'),
            ('0.1250', '0,125'),
        ):
            base_xml = self._xml_dois_itens(dh_emi='2026-12-01T10:00:00-03:00')
            xml_nt = base_xml.replace('<qCom>2.0000</qCom>', f'<qCom>{q_xml}</qCom>', 1).replace(
                '<qTrib>2.0000</qTrib>', f'<qTrib>{q_xml}</qTrib>', 1
            )
            self.assertIn(f'<qCom>{q_xml}</qCom>', xml_nt)
            self.assertIn(f'<qTrib>{q_xml}</qTrib>', xml_nt)

            xml_nt_limpo = sanitizar_xml_para_bfr(xml_nt)
            self.assertIn(f'<qCom>{q_xml}</qCom>', xml_nt_limpo)
            cfg_nt = _montar_config_danfe(DanfeConfig, xml=xml_nt_limpo)
            DanfeCls = DanfeNexus._criar_classe()
            danfe_nt = DanfeCls(xml=xml_nt_limpo, config=cfg_nt, leiaute_nt2026_010=True)
            self.assertEqual(danfe_nt.products[0].qtd_un, f'{q_danfe}\nUN')

            xml_leg = xml_nt.replace('2026-12-01T10:00:00-03:00', '2026-11-30T23:59:59-03:00', 1)
            xml_leg_limpo = sanitizar_xml_para_bfr(xml_leg)
            cfg_leg = _montar_config_danfe(DanfeConfig, xml=xml_leg_limpo)
            danfe_leg = DanfeCls(xml=xml_leg_limpo, config=cfg_leg, leiaute_nt2026_010=False)
            self.assertEqual(danfe_leg.products[0].qty, q_danfe)
