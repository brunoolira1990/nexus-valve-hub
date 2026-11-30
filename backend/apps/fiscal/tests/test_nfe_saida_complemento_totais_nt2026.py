"""Testes de integração: complemento_descricao -> infAdProd, totais XML (vProd/vDesc/vFrete/vICMSDeson) e DANFE NT 2026.010."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from lxml import etree

from django.test import SimpleTestCase, TestCase

from apps.cadastros.models import Cliente, Empresa
from apps.fiscal.models import ItemNFeSaida, NFeSaida
from apps.fiscal.nfe_emissao.schema_validacao import validar_xml_nfe_schema
from apps.fiscal.nfe_emissao.xml_oficial import montar_tnfe_emissao
from apps.fiscal.nfe_emissao.xml_serializacao import (
    build_cobr_bindings,
    build_icms_tot_bindings,
    serializar_tnfe_nfe,
)
from apps.fiscal.nfe_integracao.danfe_brazil_fiscal_report import gerar_danfe_bfr_de_xml_string
from apps.fiscal.nfe_integracao.danfe_xml_adicionais import montar_inf_ad_prod_item
from apps.fiscal.nfe_integracao.nfe_chave_acesso import montar_chave_acesso_nfe
from apps.fiscal.nfe_integracao.nfe_xml_preliminar import validar_dados_para_xml_preliminar
from apps.fiscal.nfe_saida_conferencia import montar_conferencia_nfe_saida
from apps.fiscal.nfe_saida_preview import (
    _ratear_frete_itens,
    gerar_dados_preview_nfe_saida,
)
from apps.fiscal.nfe_saida_xml_nfelib import (
    _build_det,
    _enriquecer_totais_impostos,
)
from apps.fiscal.tests.danfe_pdf_assertions import compact_pdf_text, pdf_text
from apps.produtos.models import FamiliaProduto, Produto
from apps.produtos.snapshot import build_produto_snapshot


def _xpath_text(root, expr: str) -> str:
    res = root.xpath(expr)
    if not res:
        return ''
    return (res[0].text or '').strip()


class _NfStub:
    pedido_cliente_numero = 'PC-9001'


class _ProdutoStub:
    def __init__(self, comp: str):
        self._comp = comp
        self.complemento_descricao = comp

    def get_complemento_descricao_efetivo(self) -> str:
        return self._comp


class _ItemStub:
    def __init__(
        self,
        *,
        snap_prod: dict | None = None,
        produto=None,
        obs: str = '',
        inf_ad: str = '',
        pc_item: str = '',
    ):
        self.pedido_cliente_numero = ''
        self.pedido_cliente_item = pc_item
        self.observacao_item = obs
        self.informacao_adicional_item = inf_ad
        self.snapshot_produto = snap_prod or {}
        self.produto_id = 1 if produto is not None else None
        self.produto = produto


class ComplementoInfAdProdUnitTests(SimpleTestCase):
    def test_complemento_entra_em_inf_ad_prod_sem_duplicar_e_respeita_500_chars(self):
        comp = 'EXTREMIDADE MAIOR CHANFRADA SCH 40, MENOR PLANA/LISA SCH 80'
        item = _ItemStub(
            snap_prod={'complemento_descricao_snapshot': comp},
            obs=comp,  # repetido propositalmente para testar deduplicação
            inf_ad='Certificado EN10204 3.1',
            pc_item='10',
        )
        texto = montar_inf_ad_prod_item(
            _NfStub(),
            {'item_id': 1, 'snapshot_fiscal': {}},
            item,
            pedido_cabecalho='PC-9001',
        )
        self.assertTrue(texto.startswith('Pedido de compra: PC-9001'))
        self.assertEqual(texto.count(comp), 1)
        self.assertIn('Certificado EN10204 3.1', texto)
        self.assertLessEqual(len(texto), 500)

    def test_complemento_fallback_no_produto_e_truncamento_500_chars(self):
        comp_longo = 'COMPLEMENTO TECNICO ' + ('X' * 450)
        item = _ItemStub(
            snap_prod={},
            produto=_ProdutoStub(comp_longo),
            inf_ad='OBS FINAL ' + ('Y' * 120),
        )
        texto = montar_inf_ad_prod_item(
            _NfStub(),
            {'item_id': 1, 'snapshot_fiscal': {}},
            item,
            pedido_cabecalho='',
        )
        self.assertIn('COMPLEMENTO TECNICO', texto)
        self.assertLessEqual(len(texto), 500)

    def test_rateio_frete_soma_exata(self):
        parcelas = _ratear_frete_itens(
            Decimal('100.00'),
            [Decimal('100.00'), Decimal('100.00'), Decimal('100.00')],
        )
        self.assertEqual(sum(parcelas), Decimal('100.00'))
        self.assertEqual(parcelas, [Decimal('33.33'), Decimal('33.33'), Decimal('33.34')])

    def test_build_cobr_respeita_vorig_menos_vdesc_igual_vliq(self):
        from nfelib.nfe.bindings.v4_0 import nfe_v4_00 as nfe

        cobr = build_cobr_bindings(
            nfe,
            {'v_nf': '190.00', 'v_desc': '10.00'},
            [{'numero': '001', 'vencimento': '2026-12-30', 'valor': '190.00'}],
            n_fat='100',
        )
        self.assertEqual(cobr.fat.vOrig, '200.00')
        self.assertEqual(cobr.fat.vDesc, '10.00')
        self.assertEqual(cobr.fat.vLiq, '190.00')

    def test_build_icms_tot_serializa_vfrete_e_vicmsdeson(self):
        from nfelib.nfe.bindings.v4_0 import nfe_v4_00 as nfe

        icms_tot = build_icms_tot_bindings(
            nfe,
            {
                'v_bc': '1000.00',
                'v_icms': '180.00',
                'v_icms_deson': '50.00',
                'v_prod': '1000.00',
                'v_frete': '75.00',
                'v_desc': '25.00',
                'v_nf': '1000.00',
            },
        )
        self.assertEqual(icms_tot.vICMSDeson, '50.00')
        self.assertEqual(icms_tot.vFrete, '75.00')
        self.assertEqual(icms_tot.vDesc, '25.00')
        self.assertEqual(icms_tot.vNF, '1000.00')


class NFeSaidaComplementoTotaisNt2026Tests(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(
            razao_social='NEXUS VALVULAS LTDA',
            nome_fantasia='NEXUS',
            cnpj='35789123000145',
            ie='111222333444',
            regime_tributario='Lucro Presumido',
            logradouro='Rua Industrial',
            numero='100',
            bairro='Distrito',
            cidade='Itupeva',
            uf='SP',
            cep='13295000',
            telefone='1145911000',
        )
        self.cliente = Cliente.objects.create(
            razao_social='CLIENTE INDUSTRIAL SA',
            cnpj='45789123000188',
            ie='999888777666',
            logradouro='Av Paulista',
            numero='500',
            bairro='Bela Vista',
            cidade='Sao Paulo',
            uf='SP',
            cep='01310100',
        )
        self.familia = FamiliaProduto.objects.create(
            codigo_figura='RED-CON',
            descricao_base='Reducao Concentrica',
            complemento_descricao_padrao='EXTREMIDADE CHANFRADA ASME B16.25',
        )
        self.produto = Produto.objects.create(
            figura='RED-2X1-S40',
            codigo_completo='RED-2X1-S40',
            descricao='REDUCAO CONCENTRICA ACO CARBONO 2 X 1 SCH 40',
            unidade='PC',
            familia=self.familia,
            complemento_descricao='EXTREMIDADE MAIOR CHANFRADA SCH 40, MENOR LISA SCH 80',
        )
        self.produto_herdado = Produto.objects.create(
            figura='RED-3X2-S40',
            codigo_completo='RED-3X2-S40',
            descricao='REDUCAO CONCENTRICA ACO CARBONO 3 X 2 SCH 40',
            unidade='PC',
            familia=self.familia,
            complemento_descricao='',
        )

    def _criar_nf(
        self,
        *,
        itens_cfg: list[dict],
        valor_frete: Decimal = Decimal('0.00'),
        data_nf: date = date(2026, 12, 2),
    ) -> NFeSaida:
        total_nf = sum(
            (Decimal(str(cfg['valor_total'])) for cfg in itens_cfg),
            Decimal('0.00'),
        )
        nf = NFeSaida.objects.create(
            numero='NF-TEST-2026',
            cliente=self.cliente,
            empresa_emitente=self.empresa,
            data=data_nf,
            status='RASCUNHO',
            valor_total=total_nf,
            valor_frete=valor_frete,
            modalidade_frete='0' if valor_frete > 0 else '9',
            ambiente_emissao=NFeSaida.AmbienteEmissao.HOMOLOGACAO,
            serie_nfe='1',
            numero_nfe='123',
            codigo_numerico='12345678',
            ind_final='1',
            ind_pres='1',
            indicadores_fiscais_confirmados=True,
        )
        for cfg in itens_cfg:
            prod = cfg.get('produto', self.produto)
            ItemNFeSaida.objects.create(
                nf=nf,
                produto=prod,
                quantidade=Decimal(str(cfg['quantidade'])),
                valor=Decimal(str(cfg['valor_unitario'])),
                snapshot_produto=build_produto_snapshot(prod),
                snapshot_fiscal=cfg['snapshot_fiscal'],
                snapshot_comercial={
                    'valor_unitario': str(cfg['valor_unitario']),
                    'desconto': str(cfg.get('desconto', '0.00')),
                    'valor_total': str(cfg['valor_total']),
                },
                observacao_item=cfg.get('observacao_item', ''),
                informacao_adicional_item=cfg.get('informacao_adicional_item', ''),
            )
        return nf

    def _montar_xml_emissao_e_validar_xsd(self, nf: NFeSaida) -> tuple[str, etree._Element]:
        dados = gerar_dados_preview_nfe_saida(nf, incluir_validacao_emissao=False)
        _enriquecer_totais_impostos(dados)
        erros_prelim = validar_dados_para_xml_preliminar(nf, dados)
        self.assertEqual(erros_prelim, [], f'Validação preliminar falhou: {erros_prelim}')

        chave = montar_chave_acesso_nfe(
            cuf='35',
            aamm='2612',
            cnpj_emitente=self.empresa.cnpj,
            modelo='55',
            serie='1',
            nnf='123',
            tp_emis='1',
            codigo_numerico='12345678',
        )
        tnfe = montar_tnfe_emissao(
            dados,
            nfe_saida=nf,
            chave=chave,
            serie='1',
            nnf='123',
            codigo_numerico='12345678',
            tp_amb='2',
        )
        xml = serializar_tnfe_nfe(tnfe)
        xsd = validar_xml_nfe_schema(xml, 'NFE')
        # XML ainda não assinado só deve apontar ausência de <Signature> em <NFe>;
        # qualquer erro em <infNFe> (vProd/vDesc/vFrete/vICMSDeson/infAdProd/ICMSTot) falha aqui.
        erros_inf_nfe = [
            e for e in (xsd.get('erros') or [])
            if 'xmldsig#}Signature' not in str(e.get('mensagem') or '')
        ]
        self.assertEqual(erros_inf_nfe, [], f'XSD inválido em <infNFe>: {erros_inf_nfe}')
        root = etree.fromstring(xml.encode('utf-8'))
        return xml, root

    def test_snapshot_heranca_conferencia_e_xml_inf_ad_prod(self):
        snap_own = build_produto_snapshot(self.produto)
        self.assertEqual(
            snap_own['complemento_descricao_snapshot'],
            'EXTREMIDADE MAIOR CHANFRADA SCH 40, MENOR LISA SCH 80',
        )
        snap_fam = build_produto_snapshot(self.produto_herdado)
        self.assertEqual(
            snap_fam['complemento_descricao_snapshot'],
            'EXTREMIDADE CHANFRADA ASME B16.25',
        )

        nf = self._criar_nf(
            itens_cfg=[
                {
                    'produto': self.produto,
                    'quantidade': '2',
                    'valor_unitario': '100.00',
                    'desconto': '10.00',
                    'valor_total': '190.00',
                    'snapshot_fiscal': {
                        'ncm': '73079300',
                        'cfop': '5102',
                        'cst_icms': '00',
                        'base_icms': '190.00',
                        'aliquota_icms': '18.00',
                        'valor_icms': '34.20',
                        'cst_pis': '01',
                        'base_pis': '190.00',
                        'aliquota_pis': '1.65',
                        'valor_pis': '3.14',
                        'cst_cofins': '01',
                        'base_cofins': '190.00',
                        'aliquota_cofins': '7.60',
                        'valor_cofins': '14.44',
                    },
                    'informacao_adicional_item': 'Certificado corrida L-2026',
                },
            ],
        )

        conf = montar_conferencia_nfe_saida(nf)
        item_conf = conf['itens'][0]
        self.assertEqual(
            item_conf['complemento_descricao'],
            'EXTREMIDADE MAIOR CHANFRADA SCH 40, MENOR LISA SCH 80',
        )
        self.assertEqual(item_conf['informacao_adicional_item'], 'Certificado corrida L-2026')
        self.assertEqual(item_conf['produto_codigo'], 'RED-2X1-S40')

        xml, root = self._montar_xml_emissao_e_validar_xsd(nf)
        # xProd <= 120 chars intacto; complemento vai para infAdProd
        self.assertEqual(
            _xpath_text(root, './/*[local-name()="prod"]/*[local-name()="xProd"]'),
            self.produto.descricao,
        )
        inf_ad_prod = _xpath_text(root, './/*[local-name()="det"]/*[local-name()="infAdProd"]')
        self.assertIn('EXTREMIDADE MAIOR CHANFRADA SCH 40, MENOR LISA SCH 80', inf_ad_prod)
        self.assertIn('Certificado corrida L-2026', inf_ad_prod)

        # Consistência SEFAZ 535, 610, 629 (desconto)
        self.assertEqual(_xpath_text(root, './/*[local-name()="prod"]/*[local-name()="vProd"]'), '200.00')
        self.assertEqual(_xpath_text(root, './/*[local-name()="prod"]/*[local-name()="vDesc"]'), '10.00')
        self.assertEqual(_xpath_text(root, './/*[local-name()="ICMSTot"]/*[local-name()="vProd"]'), '200.00')
        self.assertEqual(_xpath_text(root, './/*[local-name()="ICMSTot"]/*[local-name()="vDesc"]'), '10.00')
        self.assertEqual(_xpath_text(root, './/*[local-name()="ICMSTot"]/*[local-name()="vNF"]'), '190.00')

        # DANFE NT 2026.010 a partir do XML real gerado: exibe complemento, CRT, reforma e NÃO imprime facultativos zerados
        xml_nt2026 = xml.replace(
            _xpath_text(root, './/*[local-name()="ide"]/*[local-name()="dhEmi"]'),
            '2026-12-02T10:00:00-03:00',
            1,
        )
        pdf = gerar_danfe_bfr_de_xml_string(xml_nt2026, nfe_saida=nf, ambiente='2', tem_protocolo=False)
        self.assertTrue(pdf.startswith(b'%PDF'))
        comp_pdf = compact_pdf_text(pdf_text(pdf))
        self.assertIn('EXTREMIDADEMAIORCHANFRADASCH40', comp_pdf)
        self.assertIn('CODIGODOREGIMETRIBUTARIO', comp_pdf)
        self.assertIn('TOTALDOIBS/CBS/IS', comp_pdf)
        for label_zero in ('VALORDOFCP', 'VALORDOFCPST', 'ICMSUFDESTINO', 'FCPUFDESTINO'):
            self.assertNotIn(label_zero, comp_pdf)

    def test_xml_emissao_frete_rateado_e_icms_desonerado_passa_xsd(self):
        nf = self._criar_nf(
            valor_frete=Decimal('50.00'),
            itens_cfg=[
                {
                    'produto': self.produto,
                    'quantidade': '1',
                    'valor_unitario': '200.00',
                    'desconto': '0.00',
                    'valor_total': '200.00',
                    'snapshot_fiscal': {
                        'ncm': '73079300',
                        'cfop': '5102',
                        'cst_icms': '20',
                        'reducao_bc_icms': '50.0000',
                        'base_icms': '100.00',
                        'aliquota_icms': '18.00',
                        'valor_icms': '18.00',
                        'motivo_desoneracao_icms': '9',
                        'valor_icms_deson': '18.00',
                        'cst_pis': '08',
                        'cst_cofins': '08',
                    },
                },
                {
                    'produto': self.produto_herdado,
                    'quantidade': '1',
                    'valor_unitario': '300.00',
                    'desconto': '0.00',
                    'valor_total': '300.00',
                    'snapshot_fiscal': {
                        'ncm': '73079300',
                        'cfop': '5102',
                        'cst_icms': '00',
                        'base_icms': '300.00',
                        'aliquota_icms': '18.00',
                        'valor_icms': '54.00',
                        'cst_pis': '08',
                        'cst_cofins': '08',
                    },
                },
            ],
        )

        _, root = self._montar_xml_emissao_e_validar_xsd(nf)
        fretes = [
            Decimal((el.text or '0').strip())
            for el in root.xpath('.//*[local-name()="prod"]/*[local-name()="vFrete"]')
        ]
        self.assertEqual(len(fretes), 2)
        self.assertEqual(sum(fretes), Decimal('50.00'))
        self.assertEqual(_xpath_text(root, './/*[local-name()="ICMSTot"]/*[local-name()="vProd"]'), '500.00')
        self.assertEqual(_xpath_text(root, './/*[local-name()="ICMSTot"]/*[local-name()="vFrete"]'), '50.00')
        self.assertEqual(
            _xpath_text(root, './/*[local-name()="ICMS20"]/*[local-name()="vICMSDeson"]'),
            '18.00',
        )
        self.assertEqual(
            _xpath_text(root, './/*[local-name()="ICMSTot"]/*[local-name()="vICMSDeson"]'),
            '18.00',
        )
        # vNF = 500.00 - 0.00 - 18.00 + 50.00 = 532.00
        self.assertEqual(_xpath_text(root, './/*[local-name()="ICMSTot"]/*[local-name()="vNF"]'), '532.00')

    def test_paridade_previa_homologacao_producao_xml_totais_infadprod_e_danfe_nt2026(self):
        from apps.fiscal.models import NFeNumeracaoConfiguracao
        from apps.fiscal.nfe_integracao.danfe_brazil_fiscal_report import (
            gerar_danfe_bfr_nfe_preliminar,
        )
        from apps.fiscal.nfe_integracao.nfe_xml_preliminar import (
            _xml_preliminar_cache_valido,
            gerar_xml_nfe_preliminar,
        )
        from apps.fiscal.nfe_saida_danfe_autorizado import gerar_danfe_autorizado_nfe_saida

        NFeNumeracaoConfiguracao.objects.create(
            empresa=self.empresa,
            ambiente=NFeNumeracaoConfiguracao.Ambiente.HOMOLOGACAO,
            modelo_documento='55',
            tipo_operacao=NFeNumeracaoConfiguracao.TipoOperacao.SAIDA,
            serie='1',
            proximo_numero=123,
            ativo=True,
        )
        NFeNumeracaoConfiguracao.objects.create(
            empresa=self.empresa,
            ambiente=NFeNumeracaoConfiguracao.Ambiente.PRODUCAO,
            modelo_documento='55',
            tipo_operacao=NFeNumeracaoConfiguracao.TipoOperacao.SAIDA,
            serie='1',
            proximo_numero=123,
            ativo=True,
        )

        nf = self._criar_nf(
            valor_frete=Decimal('50.00'),
            data_nf=date(2026, 12, 2),
            itens_cfg=[
                {
                    'produto': self.produto,
                    'quantidade': '2',
                    'valor_unitario': '100.00',
                    'desconto': '10.00',
                    'valor_total': '190.00',
                    'snapshot_fiscal': {
                        'ncm': '73079300',
                        'cfop': '5102',
                        'cst_icms': '20',
                        'reducao_bc_icms': '50.0000',
                        'base_icms': '95.00',
                        'aliquota_icms': '18.00',
                        'valor_icms': '17.10',
                        'motivo_desoneracao_icms': '9',
                        'valor_icms_deson': '17.10',
                        'cst_pis': '08',
                        'cst_cofins': '08',
                    },
                    'informacao_adicional_item': 'Certificado corrida P-2026',
                },
            ],
        )

        # 1. PRÉVIA / PRELIMINAR (deve aceitar desconto + frete + ICMS20 desonerado sem erro)
        xml_prelim = gerar_xml_nfe_preliminar(nf, persistir=False).decode('utf-8')
        root_prelim = etree.fromstring(xml_prelim.encode('utf-8'))

        # Cache preliminar antigo sem <infAdProd> ou <vFrete> deve ser invalidado
        xml_sem_infad = xml_prelim.replace('<ns0:infAdProd>', '<ns0:xObsTmp>').replace('</ns0:infAdProd>', '</ns0:xObsTmp>')
        self.assertFalse(_xml_preliminar_cache_valido(nf, xml_sem_infad, tp_amb_esperado='2'))
        self.assertTrue(_xml_preliminar_cache_valido(nf, xml_prelim, tp_amb_esperado='2'))

        pdf_prelim, _meta_prelim = gerar_danfe_bfr_nfe_preliminar(nf)
        self.assertTrue(pdf_prelim.startswith(b'%PDF'))

        # 2. HOMOLOGAÇÃO (tpAmb=2) e 3. PRODUÇÃO (tpAmb=1)
        dados = gerar_dados_preview_nfe_saida(nf, incluir_validacao_emissao=False)
        _enriquecer_totais_impostos(dados)
        chave = montar_chave_acesso_nfe(
            cuf='35',
            aamm='2612',
            cnpj_emitente=self.empresa.cnpj,
            modelo='55',
            serie='1',
            nnf='123',
            tp_emis='1',
            codigo_numerico='12345678',
        )

        xmls_modo: dict[str, tuple[str, etree._Element]] = {'previa': (xml_prelim, root_prelim)}
        for modo, tp_amb in (('homologacao', '2'), ('producao', '1')):
            tnfe = montar_tnfe_emissao(
                dados,
                nfe_saida=nf,
                chave=chave,
                serie='1',
                nnf='123',
                codigo_numerico='12345678',
                tp_amb=tp_amb,
            )
            xml_emissao = serializar_tnfe_nfe(tnfe)
            xsd = validar_xml_nfe_schema(xml_emissao, 'NFE')
            erros_inf_nfe = [
                e for e in (xsd.get('erros') or [])
                if 'xmldsig#}Signature' not in str(e.get('mensagem') or '')
            ]
            self.assertEqual(erros_inf_nfe, [], f'XSD inválido ({modo}): {erros_inf_nfe}')
            root_emissao = etree.fromstring(xml_emissao.encode('utf-8'))
            xmls_modo[modo] = (xml_emissao, root_emissao)

        # Paridade estrita de valores, xProd (<=120) e infAdProd (<=500) nos 3 modos
        # vProd=200.00, vDesc=10.00, vFrete=50.00, vICMSDeson=17.10 => vNF = 222.90
        for modo, (_, root) in xmls_modo.items():
            x_prod = _xpath_text(root, './/*[local-name()="prod"]/*[local-name()="xProd"]')
            inf_ad = _xpath_text(root, './/*[local-name()="det"]/*[local-name()="infAdProd"]')
            self.assertLessEqual(len(x_prod), 120, modo)
            self.assertEqual(x_prod, self.produto.descricao, modo)
            self.assertLessEqual(len(inf_ad), 500, modo)
            self.assertIn('EXTREMIDADE MAIOR CHANFRADA SCH 40, MENOR LISA SCH 80', inf_ad, modo)
            self.assertIn('Certificado corrida P-2026', inf_ad, modo)
            self.assertEqual(_xpath_text(root, './/*[local-name()="prod"]/*[local-name()="vProd"]'), '200.00', modo)
            self.assertEqual(_xpath_text(root, './/*[local-name()="prod"]/*[local-name()="vDesc"]'), '10.00', modo)
            self.assertEqual(_xpath_text(root, './/*[local-name()="prod"]/*[local-name()="vFrete"]'), '50.00', modo)
            self.assertEqual(_xpath_text(root, './/*[local-name()="ICMS20"]/*[local-name()="vICMSDeson"]'), '17.10', modo)
            self.assertEqual(_xpath_text(root, './/*[local-name()="ICMSTot"]/*[local-name()="vProd"]'), '200.00', modo)
            self.assertEqual(_xpath_text(root, './/*[local-name()="ICMSTot"]/*[local-name()="vDesc"]'), '10.00', modo)
            self.assertEqual(_xpath_text(root, './/*[local-name()="ICMSTot"]/*[local-name()="vFrete"]'), '50.00', modo)
            self.assertEqual(_xpath_text(root, './/*[local-name()="ICMSTot"]/*[local-name()="vICMSDeson"]'), '17.10', modo)
            self.assertEqual(_xpath_text(root, './/*[local-name()="ICMSTot"]/*[local-name()="vNF"]'), '222.90', modo)

        # DANFE NT 2026.010 nos 3 modos (com dhEmi >= 2026-12-01)
        def _envelopar_proc(xml_nfe: str, tp_amb: str) -> str:
            inner = xml_nfe.split('?>', 1)[-1].strip()
            dh_orig = _xpath_text(etree.fromstring(inner.encode('utf-8')), './/*[local-name()="ide"]/*[local-name()="dhEmi"]')
            inner = inner.replace(dh_orig, '2026-12-02T10:00:00-03:00', 1)
            return (
                '<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">'
                f'{inner}'
                '<protNFe versao="4.00"><infProt>'
                f'<tpAmb>{tp_amb}</tpAmb><verAplic>SP_NFE</verAplic>'
                f'<chNFe>{chave.chave_44}</chNFe><dhRecbto>2026-12-02T10:00:05-03:00</dhRecbto>'
                '<nProt>135260000000099</nProt><digVal>abc</digVal>'
                '<cStat>100</cStat><xMotivo>Autorizado o uso da NF-e</xMotivo>'
                '</infProt></protNFe></nfeProc>'
            )

        # Homologação autorizada
        nf.ambiente_emissao = NFeSaida.AmbienteEmissao.HOMOLOGACAO
        nf.status = 'AUTORIZADA_HOMOLOGACAO'
        nf.status_emissao_sefaz = NFeSaida.StatusEmissaoSefaz.AUTORIZADA_HOMOLOGACAO
        nf.chave_acesso = chave.chave_44
        nf.protocolo_autorizacao = '135260000000099'
        nf.xml_autorizado = _envelopar_proc(xmls_modo['homologacao'][0], '2')
        nf.save()
        pdf_homolog, _ = gerar_danfe_autorizado_nfe_saida(nf)

        # Produção autorizada
        nf.ambiente_emissao = NFeSaida.AmbienteEmissao.PRODUCAO
        nf.status = 'AUTORIZADA_PRODUCAO'
        nf.status_emissao_sefaz = NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO
        nf.xml_autorizado = _envelopar_proc(xmls_modo['producao'][0], '1')
        nf.save()
        pdf_prod, _ = gerar_danfe_autorizado_nfe_saida(nf)

        for rotulo, pdf_bytes, espera_sem_valor in (
            ('previa', pdf_prelim, True),
            ('homologacao', pdf_homolog, True),
            ('producao', pdf_prod, False),
        ):
            self.assertTrue(pdf_bytes.startswith(b'%PDF'), rotulo)
            comp = compact_pdf_text(pdf_text(pdf_bytes))
            self.assertIn('EXTREMIDADEMAIORCHANFRADASCH40', comp, rotulo)
            self.assertIn('CODIGODOREGIMETRIBUTARIO', comp, rotulo)
            self.assertIn('TOTALDOIBS/CBS/IS', comp, rotulo)
            for label_zero in ('VALORDOFCP', 'VALORDOFCPST', 'ICMSUFDESTINO', 'FCPUFDESTINO'):
                self.assertNotIn(label_zero, comp, f'{rotulo}: {label_zero}')
            if espera_sem_valor:
                self.assertIn('SEMVALORFISCAL', comp, rotulo)
            else:
                self.assertNotIn('SEMVALORFISCAL', comp, rotulo)
                self.assertNotIn('CONFERENCIA', comp, rotulo)
