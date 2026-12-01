"""SPEC F — Track B: Testes visuais do bloco DANFE NT 2026.010 (condicionado a dhEmi)."""

from __future__ import annotations

import re

from django.test import TestCase

from apps.fiscal.nfe_integracao.danfe_bfr_emit import formatar_crt_danfe_nt2026
from apps.fiscal.nfe_integracao.danfe_brazil_fiscal_report import (
    DanfeNexus,
    _montar_config_danfe,
    gerar_danfe_bfr_de_xml_string,
    sanitizar_xml_para_bfr,
)
from apps.fiscal.tests.danfe_pdf_assertions import compact_pdf_text, pdf_text


def _xml_nfe_nt2026(
    *,
    dh_emi: str,
    crt: str = '3',
    icms_tot_extras: str = '',
    totais_reforma: str = '',
    itens_xml: str | None = None,
) -> str:
    if itens_xml is None:
        itens_xml = (
            '<det nItem="1">'
            '<prod>'
            '<cProd>VALV-001</cProd><cEAN>SEM GTIN</cEAN>'
            '<xProd>VALVULA ESFERA INOX 2 POL</xProd>'
            '<NCM>84818099</NCM><CFOP>5102</CFOP>'
            '<uCom>UN</uCom><qCom>1.0000</qCom><vUnCom>100.00</vUnCom><vProd>100.00</vProd>'
            '<cEANTrib>SEM GTIN</cEANTrib><uTrib>UN</uTrib><qTrib>1.0000</qTrib><vUnTrib>100.00</vUnTrib>'
            '<indTot>1</indTot>'
            '</prod>'
            '<imposto>'
            '<ICMS><ICMS00><orig>0</orig><CST>00</CST><modBC>3</modBC>'
            '<vBC>100.00</vBC><pICMS>18.00</pICMS><vICMS>18.00</vICMS></ICMS00></ICMS>'
            '<IPI><cEnq>999</cEnq><IPITrib><CST>50</CST><vBC>80.00</vBC><pIPI>5.00</pIPI><vIPI>4.00</vIPI></IPITrib></IPI>'
            '<IS><CSTIS>000</CSTIS><cClassTribIS>000001</cClassTribIS>'
            '<vBCIS>50.00</vBCIS><pIS>7.5000</pIS><vIS>3.75</vIS></IS>'
            '<IBSCBS><CST>000</CST><cClassTrib>000001</cClassTrib>'
            '<gIBSCBS><vBC>100.00</vBC>'
            '<gIBSUF><pIBSUF>0.1000</pIBSUF><vIBSUF>0.10</vIBSUF></gIBSUF>'
            '<gIBSMun><pIBSMun>0.0500</pIBSMun><vIBSMun>0.05</vIBSMun></gIBSMun>'
            '<vIBS>0.15</vIBS>'
            '<gCBS><pCBS>0.9000</pCBS><vCBS>0.90</vCBS></gCBS>'
            '</gIBSCBS></IBSCBS>'
            '</imposto>'
            '</det>'
        )

    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<NFe xmlns="http://www.portalfiscal.inf.br/nfe">'
        '<infNFe Id="NFe35261212345678000190550010000000011000000010" versao="4.00">'
        '<ide>'
        '<cUF>35</cUF><cNF>00000001</cNF><natOp>Venda de mercadoria</natOp>'
        '<mod>55</mod><serie>1</serie><nNF>1</nNF>'
        f'<dhEmi>{dh_emi}</dhEmi>'
        '<tpNF>1</tpNF><idDest>1</idDest><cMunFG>3550308</cMunFG>'
        '<tpImp>1</tpImp><tpEmis>1</tpEmis><cDV>0</cDV><tpAmb>1</tpAmb>'
        '<finNFe>1</finNFe><indFinal>1</indFinal><indPres>1</indPres>'
        '<procEmi>0</procEmi><verProc>NexusNT2026</verProc>'
        '</ide>'
        f'<emit><CNPJ>12345678000190</CNPJ><xNome>NEXUS VALVULAS LTDA</xNome>'
        f'<IE>123456789012</IE><CRT>{crt}</CRT>'
        '<enderEmit><xLgr>Rua Industrial</xLgr><nro>100</nro><xBairro>Centro</xBairro>'
        '<cMun>3550308</cMun><xMun>Sao Paulo</xMun><UF>SP</UF><CEP>01001000</CEP>'
        '<cPais>1058</cPais><xPais>Brasil</xPais></enderEmit></emit>'
        '<dest><CNPJ>98765432000110</CNPJ><xNome>CLIENTE INDUSTRIAL SA</xNome>'
        '<indIEDest>1</indIEDest><IE>111222333444</IE>'
        '<enderDest><xLgr>Av Cliente</xLgr><nro>200</nro><xBairro>Jardim</xBairro>'
        '<cMun>3550308</cMun><xMun>Sao Paulo</xMun><UF>SP</UF><CEP>02002000</CEP>'
        '<cPais>1058</cPais><xPais>Brasil</xPais></enderDest></dest>'
        f'{itens_xml}'
        '<total>'
        '<ICMSTot>'
        '<vBC>100.00</vBC><vICMS>18.00</vICMS><vProd>100.00</vProd>'
        '<vIPI>4.00</vIPI><vNF>104.00</vNF>'
        f'{icms_tot_extras}'
        '</ICMSTot>'
        f'{totais_reforma}'
        '</total>'
        '<transp><modFrete>9</modFrete></transp>'
        '<infAdic><infCpl>Teste NT 2026.010</infCpl></infAdic>'
        '</infNFe>'
        '</NFe>'
    )


def _strip_pdf_metadata_timestamps(pdf_bytes: bytes) -> bytes:
    """Remove datas de criação e /ID hash variáveis do trailer PDF para comparação byte-a-byte."""
    out = re.sub(rb'/CreationDate\s*\([^)]*\)', b'/CreationDate ()', pdf_bytes)
    out = re.sub(rb'/ID\s*\[[^\]]*\]', b'/ID []', out)
    return out


class DanfeLeiauteNt2026VisualTests(TestCase):
    def test_01_nota_30_11_2026_mantem_layout_antigo_identico(self):
        xml = _xml_nfe_nt2026(
            dh_emi='2026-11-30T23:59:59-03:00',
            totais_reforma=(
                '<ISTot><vIS>3.75</vIS></ISTot>'
                '<IBSCBSTot>'
                '<gIBS><gIBSUF><vIBSUF>0.10</vIBSUF></gIBSUF>'
                '<gIBSMun><vIBSMun>0.05</vIBSMun></gIBSMun></gIBS>'
                '<gCBS><vCBS>0.90</vCBS></gCBS>'
                '</IBSCBSTot>'
            ),
        )
        pdf_auto = gerar_danfe_bfr_de_xml_string(xml, tem_protocolo=True, ambiente='1')
        self.assertTrue(pdf_auto.startswith(b'%PDF'))

        # Compara contra render explícito com leiaute_nt2026_010=False (layout legado puro).
        from brazilfiscalreport.danfe.config import DanfeConfig

        xml_limpo = sanitizar_xml_para_bfr(xml)
        config = _montar_config_danfe(DanfeConfig, xml=xml_limpo)
        pdf_legado = DanfeNexus.render(
            xml_limpo,
            config,
            marca_dagua=None,
            cancelada_bfr=False,
            leiaute_nt2026_010=False,
        )
        self.assertEqual(
            _strip_pdf_metadata_timestamps(pdf_auto),
            _strip_pdf_metadata_timestamps(pdf_legado),
        )

        compacto = compact_pdf_text(pdf_text(pdf_auto))
        self.assertNotIn('TOTALDOSPRODUTOSETOTALDANOTA', compacto)
        self.assertNotIn('TOTALDOICMS/IPI', compacto)
        self.assertNotIn('TOTALDOIBS/CBS/IS', compacto)
        self.assertNotIn('CODIGODOREGIMETRIBUTARIO', compacto)
        self.assertNotIn('TIPODEREGIMEDEAPURACAODOIBSEDACBS', compacto)
        self.assertNotIn('CCLASSTRIB', compacto)

    def test_02_nota_01_12_2026_exibe_crt_celula_vazia_totais_reforma_e_itens(self):
        xml = _xml_nfe_nt2026(
            dh_emi='2026-12-01T00:00:00-03:00',
            crt='3',
            totais_reforma=(
                '<ISTot><vIS>2.50</vIS></ISTot>'
                '<IBSCBSTot>'
                '<vBCIBSCBS>100.00</vBCIBSCBS>'
                '<gIBS>'
                '<gIBSUF><vIBSUF>1.20</vIBSUF></gIBSUF>'
                '<gIBSMun><vIBSMun>0.30</vIBSMun></gIBSMun>'
                '<vIBS>1.50</vIBS>'
                '</gIBS>'
                '<gCBS><vCBS>8.80</vCBS></gCBS>'
                '<gMono>'
                '<vIBSMono>3.10</vIBSMono>'
                '<vCBSMono>4.20</vCBSMono>'
                '<vIBSMonoReten>5.30</vIBSMonoReten>'
                '<vCBSMonoReten>6.40</vCBSMonoReten>'
                '</gMono>'
                '</IBSCBSTot>'
            ),
        )
        pdf = gerar_danfe_bfr_de_xml_string(xml, tem_protocolo=True, ambiente='1')
        self.assertTrue(pdf.startswith(b'%PDF'))

        texto = pdf_text(pdf)
        compacto = compact_pdf_text(texto)

        # 1. Emitente: CRT + célula reservada vazia
        self.assertIn('CODIGODOREGIMETRIBUTARIO', compacto)
        self.assertIn('3REGIMENORMAL', compacto)
        self.assertIn('TIPODEREGIMEDEAPURACAODOIBSEDACBS', compacto)

        # 2. Blocos de totais NT 2026.010 na ordem oficial
        self.assertIn('TOTALDOSPRODUTOSETOTALDANOTA', compacto)
        self.assertIn('TOTALDOICMS/IPI', compacto)
        self.assertIn('TOTALDOIBS/CBS/IS', compacto)
        self.assertLess(
            compacto.index('TOTALDOSPRODUTOSETOTALDANOTA'),
            compacto.index('TOTALDOICMS/IPI'),
        )
        self.assertLess(
            compacto.index('TOTALDOICMS/IPI'),
            compacto.index('TOTALDOIBS/CBS/IS'),
        )
        for esperado in ('8,80', '1,20', '0,30', '2,50', '3,10', '4,20', '5,30', '6,40'):
            self.assertIn(esperado, texto)

        # 4. Itens: 9 colunas limpas (CÓDIGO + DESCRIÇÃO + CST/CFOP + QTD/UN + VLR UNIT + VLR TOTAL + BASES + ALÍQUOTAS + VALOR DOS TRIBUTOS)
        self.assertIn('[NCM84818099][CCLASSTRIB000001]', compacto)
        self.assertNotIn('UB14', compacto)
        self.assertIn('CST/CFOP', compacto)
        self.assertIn('QTD/UN', compacto)
        self.assertIn('VLRUNIT', compacto)
        self.assertIn('VLRTOTAL', compacto)
        self.assertIn('BASESDECALCULO', compacto)
        self.assertIn('ALIQUOTAS', compacto)
        self.assertIn('VALORDOSTRIBUTOS', compacto)
        self.assertNotIn('NCM/SH', compacto)
        self.assertIn('ICMS100,00', compacto)
        self.assertIn('IBS/CBS100,00', compacto)
        self.assertIn('IS50,00', compacto)
        self.assertIn('IPI80,00', compacto)
        self.assertIn('7,50', texto)
        self.assertIn('3,75', texto)

    def test_03_crt_codigos_1_2_3_4_mapeados_e_celula_ibs_cbs_sempre_vazia(self):
        self.assertEqual(formatar_crt_danfe_nt2026('1'), '1 - Simples Nacional')
        self.assertIn('excesso', formatar_crt_danfe_nt2026('2').lower())
        self.assertEqual(formatar_crt_danfe_nt2026('3'), '3 - Regime Normal')
        self.assertIn('MEI', formatar_crt_danfe_nt2026('4'))
        self.assertEqual(formatar_crt_danfe_nt2026(''), '')

        # Verifica renderização com CRT=1 (Simples Nacional) e sem conteúdo na célula reservada
        xml = _xml_nfe_nt2026(dh_emi='2026-12-01T10:00:00-03:00', crt='1')
        pdf = gerar_danfe_bfr_de_xml_string(xml, tem_protocolo=True, ambiente='1')
        texto = pdf_text(pdf)
        compacto = compact_pdf_text(texto)
        self.assertIn('1SIMPLESNACIONAL', compacto)
        self.assertIn('TIPODEREGIMEDEAPURACAODOIBSEDACBS', compacto)
        # Garante que a linha após o rótulo reservado não recebe conteúdo inventado
        m = re.search(
            r'TIPO DE REGIME DE APURAÇÃO DO IBS E DA CBS\s*\n([^\n]*)',
            texto,
        )
        if m:
            proxima_linha = m.group(1).strip()
            self.assertNotIn('REGIME', proxima_linha.upper())

    def test_04_xml_sem_is_e_sem_ibscbstot_imprime_zeros_sem_excecao(self):
        itens_sem_reforma = (
            '<det nItem="1">'
            '<prod>'
            '<cProd>001</cProd><cEAN>SEM GTIN</cEAN><xProd>Produto Sem IS</xProd>'
            '<NCM>84818099</NCM><CFOP>5102</CFOP>'
            '<uCom>UN</uCom><qCom>1.0000</qCom><vUnCom>100.00</vUnCom><vProd>100.00</vProd>'
            '<cEANTrib>SEM GTIN</cEANTrib><uTrib>UN</uTrib><qTrib>1.0000</qTrib><vUnTrib>100.00</vUnTrib>'
            '<indTot>1</indTot>'
            '</prod>'
            '<imposto>'
            '<ICMS><ICMS00><orig>0</orig><CST>00</CST><modBC>3</modBC>'
            '<vBC>100.00</vBC><pICMS>18.00</pICMS><vICMS>18.00</vICMS></ICMS00></ICMS>'
            '</imposto>'
            '</det>'
        )
        xml = _xml_nfe_nt2026(
            dh_emi='2026-12-15T09:00:00-03:00',
            totais_reforma='',
            itens_xml=itens_sem_reforma,
        )
        pdf = gerar_danfe_bfr_de_xml_string(xml, tem_protocolo=True, ambiente='1')
        self.assertTrue(pdf.startswith(b'%PDF'))

        texto = pdf_text(pdf)
        compacto = compact_pdf_text(texto)
        self.assertIn('TOTALDOIBS/CBS/IS', compacto)
        # Pelo menos os 8 zeros do quadro TOTAL DO IBS/CBS/IS estão presentes
        self.assertGreaterEqual(texto.count('0,00'), 8)

    def test_05_gred_presente_imprime_paliqefet_em_vez_de_nominal(self):
        item_com_gred = (
            '<det nItem="1">'
            '<prod>'
            '<cProd>GRED-01</cProd><cEAN>SEM GTIN</cEAN><xProd>Produto Reducao Aliquota</xProd>'
            '<NCM>84818099</NCM><CFOP>5102</CFOP>'
            '<uCom>UN</uCom><qCom>1.0000</qCom><vUnCom>100.00</vUnCom><vProd>100.00</vProd>'
            '<cEANTrib>SEM GTIN</cEANTrib><uTrib>UN</uTrib><qTrib>1.0000</qTrib><vUnTrib>100.00</vUnTrib>'
            '<indTot>1</indTot>'
            '</prod>'
            '<imposto>'
            '<ICMS><ICMS00><orig>0</orig><CST>00</CST><modBC>3</modBC>'
            '<vBC>100.00</vBC><pICMS>18.00</pICMS><vICMS>18.00</vICMS></ICMS00></ICMS>'
            '<IS><CSTIS>000</CSTIS><cClassTribIS>000001</cClassTribIS>'
            '<vBCIS>100.00</vBCIS><pIS>6.2500</pIS><vIS>6.25</vIS></IS>'
            '<IBSCBS><CST>200</CST><cClassTrib>200003</cClassTrib>'
            '<gIBSCBS><vBC>100.00</vBC>'
            '<gIBSUF><pIBSUF>11.1100</pIBSUF>'
            '<gRed><pRedAliq>60.0000</pRedAliq><pAliqEfet>4.4400</pAliqEfet></gRed>'
            '<vIBSUF>4.44</vIBSUF></gIBSUF>'
            '<gIBSMun><pIBSMun>5.5500</pIBSMun>'
            '<gRed><pRedAliq>60.0000</pRedAliq><pAliqEfet>2.2200</pAliqEfet></gRed>'
            '<vIBSMun>2.22</vIBSMun></gIBSMun>'
            '<vIBS>6.66</vIBS>'
            '<gCBS><pCBS>8.8800</pCBS>'
            '<gRed><pRedAliq>60.0000</pRedAliq><pAliqEfet>3.5500</pAliqEfet></gRed>'
            '<vCBS>3.55</vCBS></gCBS>'
            '</gIBSCBS></IBSCBS>'
            '</imposto>'
            '</det>'
        )
        xml = _xml_nfe_nt2026(
            dh_emi='2026-12-02T12:00:00-03:00',
            itens_xml=item_com_gred,
        )
        pdf = gerar_danfe_bfr_de_xml_string(xml, tem_protocolo=True, ambiente='1')
        texto = pdf_text(pdf)
        compacto = compact_pdf_text(texto)

        self.assertIn('[NCM84818099][CCLASSTRIB200003]', compacto)
        self.assertNotIn('UB14', compacto)
        # Alíquotas efetivas impressas (pAliqEfet UB28/UB47/UB66) + pIS UB06
        self.assertIn('4,44', texto)
        self.assertIn('2,22', texto)
        self.assertIn('3,55', texto)
        self.assertIn('6,25', texto)
        # Alíquotas nominais NÃO devem aparecer quando gRed está presente
        self.assertNotIn('11,11', texto)
        self.assertNotIn('5,55', texto)
        self.assertNotIn('8,88', texto)

    def test_06_gcompragov_presente_usa_aliquota_efetiva(self):
        item_compra_gov = (
            '<det nItem="1">'
            '<prod>'
            '<cProd>GOV-01</cProd><cEAN>SEM GTIN</cEAN><xProd>Produto Compra Governamental</xProd>'
            '<NCM>84818099</NCM><CFOP>5102</CFOP>'
            '<uCom>UN</uCom><qCom>1.0000</qCom><vUnCom>100.00</vUnCom><vProd>100.00</vProd>'
            '<cEANTrib>SEM GTIN</cEANTrib><uTrib>UN</uTrib><qTrib>1.0000</qTrib><vUnTrib>100.00</vUnTrib>'
            '<indTot>1</indTot>'
            '</prod>'
            '<imposto>'
            '<ICMS><ICMS00><orig>0</orig><CST>00</CST><modBC>3</modBC>'
            '<vBC>100.00</vBC><pICMS>18.00</pICMS><vICMS>18.00</vICMS></ICMS00></ICMS>'
            '<IBSCBS><CST>000</CST><cClassTrib>000001</cClassTrib>'
            '<gIBSCBS><vBC>100.00</vBC>'
            '<gIBSUF><pIBSUF>12.3400</pIBSUF><vIBSUF>2.47</vIBSUF></gIBSUF>'
            '<gIBSMun><pIBSMun>4.5600</pIBSMun><vIBSMun>0.91</vIBSMun></gIBSMun>'
            '<vIBS>3.38</vIBS>'
            '<gCBS><pCBS>9.8700</pCBS><vCBS>1.97</vCBS></gCBS>'
            '<gTribCompraGov>'
            '<pAliqIBSUF>2.4700</pAliqIBSUF><vTribIBSUF>2.47</vTribIBSUF>'
            '<pAliqIBSMun>0.9100</pAliqIBSMun><vTribIBSMun>0.91</vTribIBSMun>'
            '<pAliqCBS>1.9700</pAliqCBS><vTribCBS>1.97</vTribCBS>'
            '</gTribCompraGov>'
            '</gIBSCBS></IBSCBS>'
            '</imposto>'
            '</det>'
        )
        xml = _xml_nfe_nt2026(
            dh_emi='2026-12-03T12:00:00-03:00',
            itens_xml=item_compra_gov,
        )
        pdf = gerar_danfe_bfr_de_xml_string(xml, tem_protocolo=True, ambiente='1')
        texto = pdf_text(pdf)
        self.assertIn('2,47', texto)
        self.assertIn('0,91', texto)
        self.assertIn('1,97', texto)
        self.assertNotIn('12,34', texto)
        self.assertNotIn('4,56', texto)
        self.assertNotIn('9,87', texto)

    def test_07_facultativos_icms_so_imprimem_quando_presentes_no_xml(self):
        # Caso A: XML SEM facultativos ICMS
        xml_sem = _xml_nfe_nt2026(dh_emi='2026-12-05T10:00:00-03:00', icms_tot_extras='')
        pdf_sem = gerar_danfe_bfr_de_xml_string(xml_sem, tem_protocolo=True, ambiente='1')
        compacto_sem = compact_pdf_text(pdf_text(pdf_sem))
        for label in (
            'VALORDOFCP',
            'VALORDOFCPST',
            'ICMSUFDESTINO',
            'FCPUFDESTINO',
            'QTDBCICMSMONO',
            'VALORICMSMONO',
            'QTDBCMONORETEN',
            'VALORICMSMONORETEN',
        ):
            self.assertNotIn(label, compacto_sem)

        # Caso B: XML COM todos os 8 facultativos ICMS
        xml_com = _xml_nfe_nt2026(
            dh_emi='2026-12-05T10:00:00-03:00',
            icms_tot_extras=(
                '<vFCP>1.11</vFCP>'
                '<vFCPST>2.22</vFCPST>'
                '<vICMSUFDest>3.33</vICMSUFDest>'
                '<vFCPUFDest>4.44</vFCPUFDest>'
                '<qBCMono>5.5555</qBCMono>'
                '<vICMSMono>6.66</vICMSMono>'
                '<qBCMonoReten>7.7777</qBCMonoReten>'
                '<vICMSMonoReten>8.88</vICMSMonoReten>'
            ),
        )
        pdf_com = gerar_danfe_bfr_de_xml_string(xml_com, tem_protocolo=True, ambiente='1')
        texto_com = pdf_text(pdf_com)
        compacto_com = compact_pdf_text(texto_com)
        for label in (
            'VALORDOFCP',
            'VALORDOFCPST',
            'ICMSUFDESTINO',
            'FCPUFDESTINO',
            'QTDBCICMSMONO',
            'VALORICMSMONO',
            'QTDBCMONORETEN',
            'VALORICMSMONORETEN',
        ):
            self.assertIn(label, compacto_com)
        for val in ('1,11', '2,22', '3,33', '4,44', '5,5555', '6,66', '7,7777', '8,88'):
            self.assertIn(val, texto_com)

    def test_07b_facultativos_icms_zerados_nao_imprimem_linha_extra(self):
        # Caso A: todas as tags facultativas presentes com valor zero (padrão emitido por build_icms_tot_bindings)
        xml_zeros = _xml_nfe_nt2026(
            dh_emi='2026-12-05T10:00:00-03:00',
            icms_tot_extras=(
                '<vICMSDeson>0.00</vICMSDeson>'
                '<vFCP>0.00</vFCP>'
                '<vFCPST>0.00</vFCPST>'
                '<vICMSUFDest>0.00</vICMSUFDest>'
                '<vFCPUFDest>0.00</vFCPUFDest>'
                '<qBCMono>0.0000</qBCMono>'
                '<vICMSMono>0.00</vICMSMono>'
                '<qBCMonoReten>0.0000</qBCMonoReten>'
                '<vICMSMonoReten>0.00</vICMSMonoReten>'
            ),
        )
        pdf_zeros = gerar_danfe_bfr_de_xml_string(xml_zeros, tem_protocolo=True, ambiente='1')
        compacto_zeros = compact_pdf_text(pdf_text(pdf_zeros))
        self.assertIn('TOTALDOSPRODUTOSETOTALDANOTA', compacto_zeros)
        self.assertIn('TOTALDOICMS/IPI', compacto_zeros)
        self.assertIn('TOTALDOIBS/CBS/IS', compacto_zeros)
        for label in (
            'VALORICMSDESONERADO',
            'VALORDOFCP',
            'VALORDOFCPST',
            'ICMSUFDESTINO',
            'FCPUFDESTINO',
            'QTDBCICMSMONO',
            'VALORICMSMONO',
            'QTDBCMONORETEN',
            'VALORICMSMONORETEN',
        ):
            self.assertNotIn(label, compacto_zeros)

        # Caso B: mistura de facultativos zerados e positivos — exibe somente os positivos
        xml_parcial = _xml_nfe_nt2026(
            dh_emi='2026-12-05T10:00:00-03:00',
            icms_tot_extras=(
                '<vFCP>0.00</vFCP>'
                '<vFCPST>0.00</vFCPST>'
                '<vICMSUFDest>45.67</vICMSUFDest>'
                '<vFCPUFDest>0.00</vFCPUFDest>'
            ),
        )
        pdf_parcial = gerar_danfe_bfr_de_xml_string(xml_parcial, tem_protocolo=True, ambiente='1')
        texto_parcial = pdf_text(pdf_parcial)
        compacto_parcial = compact_pdf_text(texto_parcial)
        self.assertIn('ICMSUFDESTINO', compacto_parcial)
        self.assertIn('45,67', texto_parcial)
        for label_omitido in ('VALORDOFCP', 'VALORDOFCPST', 'FCPUFDESTINO'):
            self.assertNotIn(label_omitido, compacto_parcial)

    def test_08_multiplos_itens_nt2026_010_renderiza_e_pagina_sem_erro(self):
        itens = []
        for idx in range(1, 13):
            itens.append(
                f'<det nItem="{idx}">'
                f'<prod><cProd>ITEM-{idx:03d}</cProd><cEAN>SEM GTIN</cEAN>'
                f'<xProd>VALVULA INDUSTRIAL SERIE {idx}</xProd>'
                f'<NCM>84818099</NCM><CFOP>5102</CFOP>'
                f'<uCom>UN</uCom><qCom>1.0000</qCom><vUnCom>100.00</vUnCom><vProd>100.00</vProd>'
                f'<cEANTrib>SEM GTIN</cEANTrib><uTrib>UN</uTrib><qTrib>1.0000</qTrib><vUnTrib>100.00</vUnTrib>'
                f'<indTot>1</indTot></prod>'
                f'<imposto>'
                f'<ICMS><ICMS00><orig>0</orig><CST>00</CST><modBC>3</modBC>'
                f'<vBC>100.00</vBC><pICMS>18.00</pICMS><vICMS>18.00</vICMS></ICMS00></ICMS>'
                f'<IBSCBS><CST>000</CST><cClassTrib>000001</cClassTrib>'
                f'<gIBSCBS><vBC>100.00</vBC>'
                f'<gIBSUF><pIBSUF>0.1000</pIBSUF><vIBSUF>0.10</vIBSUF></gIBSUF>'
                f'<gIBSMun><pIBSMun>0.0000</pIBSMun><vIBSMun>0.00</vIBSMun></gIBSMun>'
                f'<vIBS>0.10</vIBS>'
                f'<gCBS><pCBS>0.9000</pCBS><vCBS>0.90</vCBS></gCBS>'
                f'</gIBSCBS></IBSCBS>'
                f'</imposto></det>'
            )
        xml = _xml_nfe_nt2026(
            dh_emi='2026-12-10T14:00:00-03:00',
            itens_xml=''.join(itens),
        )
        pdf = gerar_danfe_bfr_de_xml_string(xml, tem_protocolo=True, ambiente='1')
        self.assertTrue(pdf.startswith(b'%PDF'))
        compacto = compact_pdf_text(pdf_text(pdf))
        self.assertIn('ITEM001', compacto)
        self.assertIn('ITEM012', compacto)
        self.assertIn('TOTALDOIBS/CBS/IS', compacto)

    def test_09_identidade_visual_preservada_com_logo_e_marca_dagua_por_ambiente(self):
        import os
        import tempfile
        from PIL import Image

        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tf:
            Image.new('RGB', (120, 60), color=(20, 80, 160)).save(tf.name, format='PNG')
            logo_tmp = tf.name

        try:
            prot_template = (
                '<protNFe versao="4.00"><infProt>'
                '<tpAmb>{amb}</tpAmb><verAplic>SP_NFE</verAplic>'
                '<chNFe>35261212345678000190550010000000011000000010</chNFe>'
                '<dhRecbto>2026-12-01T10:00:05-03:00</dhRecbto>'
                '<nProt>135260000000009</nProt><digVal>abc</digVal>'
                '<cStat>100</cStat><xMotivo>Autorizado o uso da NF-e</xMotivo>'
                '</infProt></protNFe>'
            )
            extras = {'email': 'fiscal@nexusvalvulas.com.br', 'site': 'nexusvalvulas.com.br', 'telefone': '1145911000'}

            # Produção autorizada: logo presente + SEM marca d'água + CRT + bloco reforma + emit_extras
            xml_prod_inner = re.sub(
                r'<\?xml[^?]*\?>\s*', '', _xml_nfe_nt2026(dh_emi='2026-12-01T10:00:00-03:00')
            )
            xml_prod = (
                '<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">'
                f'{xml_prod_inner}{prot_template.format(amb="1")}</nfeProc>'
            )
            pdf_prod = gerar_danfe_bfr_de_xml_string(
                xml_prod,
                ambiente='1',
                tem_protocolo=True,
                logo_path=logo_tmp,
                emit_extras=extras,
                marca_dagua=None,
            )
            self.assertIn(b'/Subtype /Image', pdf_prod)
            txt_prod = pdf_text(pdf_prod)
            comp_prod = compact_pdf_text(txt_prod)
            self.assertNotIn('SEMVALORFISCAL', comp_prod)
            self.assertNotIn('CONFERENCIA', comp_prod)
            self.assertIn('NEXUSVALVULASLTDA', comp_prod)
            self.assertIn('fiscal@nexusvalvulas.com.br', txt_prod)
            self.assertIn('CODIGODOREGIMETRIBUTARIO', comp_prod)
            self.assertIn('TOTALDOIBS/CBS/IS', comp_prod)

            # Homologação autorizada: logo presente + SEM VALOR FISCAL + CRT + bloco reforma
            xml_hom_inner = xml_prod_inner.replace('<tpAmb>1</tpAmb>', '<tpAmb>2</tpAmb>', 1)
            xml_hom = (
                '<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">'
                f'{xml_hom_inner}{prot_template.format(amb="2")}</nfeProc>'
            )
            pdf_hom = gerar_danfe_bfr_de_xml_string(
                xml_hom,
                ambiente='2',
                tem_protocolo=True,
                logo_path=logo_tmp,
                emit_extras=extras,
                marca_dagua='SEM VALOR FISCAL',
            )
            self.assertIn(b'/Subtype /Image', pdf_hom)
            comp_hom = compact_pdf_text(pdf_text(pdf_hom))
            self.assertIn('SEMVALORFISCAL', comp_hom)
            self.assertNotIn('DANFEDECONFERENCIA', comp_hom)
            self.assertIn('NEXUSVALVULASLTDA', comp_hom)
            self.assertIn('CODIGODOREGIMETRIBUTARIO', comp_hom)
            self.assertIn('TOTALDOIBS/CBS/IS', comp_hom)
        finally:
            if os.path.exists(logo_tmp):
                os.unlink(logo_tmp)

    def test_10_nt2026_omite_pis_cofins_e_alinha_cinco_colunas_total_icms_ipi(self):
        import io
        from pypdf import PdfReader

        xml_nt = _xml_nfe_nt2026(
            dh_emi='2026-12-05T10:00:00-03:00',
            icms_tot_extras=(
                '<vBCST>333.33</vBCST>'
                '<vST>44.44</vST>'
                '<vPIS>53.30</vPIS>'
                '<vCOFINS>246.00</vCOFINS>'
                '<vFCP>0.00</vFCP>'
                '<vICMSDeson>0.00</vICMSDeson>'
            ),
        ).replace('<vBC>100.00</vBC><vICMS>18.00</vICMS><vProd>100.00</vProd><vIPI>4.00</vIPI>', '<vBC>1111.11</vBC><vICMS>222.22</vICMS><vProd>100.00</vProd><vIPI>55.55</vIPI>', 1)

        pdf = gerar_danfe_bfr_de_xml_string(xml_nt, tem_protocolo=True, ambiente='1')
        texto = pdf_text(pdf)
        compacto = compact_pdf_text(texto)

        # 1. Ausência absoluta de PIS e COFINS no DANFE NT 2026.010
        self.assertNotIn('VALORDOPIS', compacto)
        self.assertNotIn('VALORDACOFINS', compacto)
        self.assertNotIn('VALORDO COFINS', texto.upper())
        self.assertNotIn('PIS', compacto)
        self.assertNotIn('COFINS', compacto)
        self.assertNotIn('53,30', texto)
        self.assertNotIn('246,00', texto)

        # 2. Alinhamento exato das 5 colunas do bloco TOTAL DO ICMS / IPI no PDF
        reader = PdfReader(io.BytesIO(pdf))
        tokens: list[tuple[str, float, float]] = []

        def _visit_op(op, args, cm, tm):
            if op == b'Tj' and args:
                raw = args[0].decode('latin-1', errors='ignore') if isinstance(args[0], bytes) else str(args[0])
                txt = raw.strip()
                if txt:
                    tokens.append((txt, float(tm[4]), float(tm[5])))

        reader.pages[0].extract_text(visitor_operand_before=_visit_op)
        y_titulo = next(y for t, _x, y in tokens if t == 'TOTAL DO ICMS / IPI')
        y_reforma = next(y for t, _x, y in tokens if t == 'TOTAL DO IBS/CBS/IS')
        bloco = [(t, x, y) for t, x, y in tokens if y_reforma < y < y_titulo]

        esperados = [
            ('BASE DE CÁLCULO DO ICMS', '1.111,11'),
            ('VALOR DO ICMS', '222,22'),
            ('BASE DE CÁLCULO DO ICMS ST', '333,33'),
            ('VALOR DO ICMS ST', '44,44'),
            ('VALOR DO IPI', '55,55'),
        ]
        labels_xy = [next((x, y) for t, x, y in bloco if t == lbl) for lbl, _ in esperados]
        valores_xy = [next((x, y) for t, x, y in bloco if t == val) for _, val in esperados]

        # Todos os 5 rótulos na mesma linha Y e estritamente ordenados da esquerda para a direita
        for idx in range(len(esperados) - 1):
            self.assertAlmostEqual(labels_xy[idx][1], labels_xy[idx + 1][1], delta=0.5)
            self.assertAlmostEqual(valores_xy[idx][1], valores_xy[idx + 1][1], delta=0.5)
            self.assertLess(labels_xy[idx][0], labels_xy[idx + 1][0])
            self.assertLess(valores_xy[idx][0], valores_xy[idx + 1][0])
            # Cada valor fica dentro da faixa horizontal da própria coluna (antes da coluna seguinte)
            self.assertGreater(valores_xy[idx][0], labels_xy[idx][0])
            self.assertLess(valores_xy[idx][0], labels_xy[idx + 1][0])
        self.assertGreater(valores_xy[-1][0], labels_xy[-1][0])

        # 3. Legado (< 01/12/2026) preserva PIS/COFINS intactos
        xml_legado = xml_nt.replace('2026-12-05T10:00:00-03:00', '2026-11-30T23:59:59-03:00', 1)
        pdf_legado = gerar_danfe_bfr_de_xml_string(xml_legado, tem_protocolo=True, ambiente='1')
        texto_legado = pdf_text(pdf_legado)
        compacto_legado = compact_pdf_text(texto_legado)
        self.assertIn('VALORDOPIS', compacto_legado)
        self.assertIn('VALORDOCOFINS', compacto_legado)
        self.assertIn('53,30', texto_legado)
        self.assertIn('246,00', texto_legado)
