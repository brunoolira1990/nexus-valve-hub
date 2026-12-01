"""Paridade estrutural e visual do DANFE NT 2026.010 entre prévia, homologação e produção."""

from __future__ import annotations

import io
import tempfile
import uuid
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch

from PIL import Image
from brazilfiscalreport.danfe.danfe_block import DanfeBlock
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.cadastros.models import Cliente, Empresa
from apps.fiscal.models import ItemNFeSaida, NFeSaida
from apps.fiscal.nfe_emissao.numeracao_defaults import ensure_numeracao_padrao_nfe
from apps.fiscal.nfe_emissao.xml_oficial import gerar_xml_oficial_emissao
from apps.fiscal.nfe_integracao.constants import TZ_AMERICA_SAO_PAULO
from apps.fiscal.nfe_integracao.danfe_brazil_fiscal_report import (
    gerar_danfe_bfr_de_nfe_saida_preview,
)
from apps.fiscal.nfe_integracao.nfe_chave_acesso import montar_chave_acesso_nfe
from apps.fiscal.nfe_saida_danfe_autorizado import gerar_danfe_autorizado_nfe_saida
from apps.fiscal.nfe_saida_preview import gerar_preview_danfe_nfe_saida
from apps.fiscal.tests.danfe_pdf_assertions import compact_pdf_text, pdf_text
from apps.produtos.models import FamiliaProduto, Produto
from apps.produtos.snapshot import build_produto_snapshot


def _cnpj() -> str:
    h = int(uuid.uuid4().hex[:12], 16)
    return f'{h % 90 + 10:02d}.{h // 100 % 900 + 100:03d}.{h // 100000 % 900 + 100:03d}/0001-{h % 97:02d}'


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new('RGB', (120, 60), color=(15, 70, 140)).save(buf, format='PNG')
    return buf.getvalue()


def _envelopar_proc_nfe(xml_nfe: str, *, tp_amb: str, chave: str, n_prot: str) -> str:
    corpo = xml_nfe
    if corpo.startswith('<?xml'):
        corpo = corpo.split('?>', 1)[1].lstrip()
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">'
        f'{corpo}'
        '<protNFe versao="4.00"><infProt>'
        f'<tpAmb>{tp_amb}</tpAmb><verAplic>SP_NFE</verAplic>'
        f'<chNFe>{chave}</chNFe>'
        '<dhRecbto>2026-12-01T14:00:05-03:00</dhRecbto>'
        f'<nProt>{n_prot}</nProt><digVal>abc</digVal>'
        '<cStat>100</cStat><xMotivo>Autorizado o uso da NF-e</xMotivo>'
        '</infProt></protNFe>'
        '</nfeProc>'
    )


def _capturar_assinatura_blocos(fn) -> tuple[bytes, dict, list[tuple]]:
    """Executa uma função geradora de DANFE e captura a estrutura geométrica dos blocos."""
    blocos: list[tuple] = []
    orig_render = DanfeBlock.render

    def _spy(self_blk):
        res = orig_render(self_blk)
        # Ignora medições simuladas (_disable_writing) e captura apenas a renderização real.
        if not getattr(self_blk.pdf, '_disable_writing_flag', False):
            desc = (getattr(self_blk, 'description', None) or '').strip()
            x = round(float(getattr(self_blk, 'x', 0) or 0), 1)
            y = round(float(getattr(self_blk, 'y', 0) or 0), 1)
            w = round(float(getattr(self_blk, 'w', 0) or 0), 1)
            n_fields = len(getattr(self_blk, 'fields', []) or [])
            blocos.append((desc, x, y, w, n_fields))
        return res

    with patch.object(DanfeBlock, 'render', _spy):
        pdf, meta = fn()

    # Filtra apenas a 2ª passagem (real) quando BFR executa simulação + escrita.
    # Como o cabeçalho ('') abre cada passagem, pegamos do último bloco inicial em diante.
    idx_inicio = 0
    for idx, item in enumerate(blocos):
        if item[0] == '' and item[4] == 12:
            idx_inicio = idx
    return pdf, meta, blocos[idx_inicio:]


class DanfeParidadeModosNt2026Tests(TestCase):
    def setUp(self):
        self._media_tmp = tempfile.TemporaryDirectory()
        self._override = override_settings(MEDIA_ROOT=self._media_tmp.name)
        self._override.enable()
        self.addCleanup(self._override.disable)
        self.addCleanup(self._media_tmp.cleanup)

        self.empresa = Empresa.objects.create(
            razao_social='NEXUS PARIDADE DANFE LTDA',
            cnpj=_cnpj(),
            ie='152.451.500.118',
            uf='SP',
            cidade='SAO PAULO',
            logradouro='RUA INDUSTRIAL',
            numero='341',
            complemento='GALPAO A',
            bairro='ITAQUERA',
            cep='08215-330',
            telefone='(11) 4240-8832',
            email='fiscal@nexusparidade.com.br',
            site='www.nexusparidade.com.br',
            regime_tributario='Lucro Presumido',
            nfe_ambiente=Empresa.NfeAmbiente.HOMOLOGACAO,
        )
        self.empresa.logotipo.save(
            'logo-paridade.png',
            SimpleUploadedFile('logo-paridade.png', _png_bytes(), content_type='image/png'),
            save=True,
        )
        ensure_numeracao_padrao_nfe(self.empresa)

        self.cliente = Cliente.objects.create(
            razao_social='CLIENTE PARIDADE INDUSTRIAL LTDA',
            cnpj=_cnpj(),
            ie='111222333444',
            uf='SP',
            cidade='SAO PAULO',
            logradouro='AV PAULISTA',
            numero='500',
            bairro='BELA VISTA',
            cep='01310-100',
        )

        suf = uuid.uuid4().hex[:6].upper()
        self.familia = FamiliaProduto.objects.create(
            codigo_figura=f'PR{suf}',
            descricao_base='Valvula Paridade',
            complemento_descricao_padrao='EXTREMIDADE FLANGEADA ANSI 150',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
        )
        self.produto = Produto.objects.create(
            familia=self.familia,
            descricao='VALVULA ESFERA ACO CARBONO 2 POL',
            complemento_descricao='PASSAGEM PLENA HASTE A PROVA DE EXPULSAO',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo=f'PAR-{suf}',
            unidade='PC',
            ncm='84818099',
        )

    def _criar_nf(self, *, data_nf: date = date(2026, 12, 1)) -> NFeSaida:
        # vProd = 1000.00, vDesc = 50.00, vFrete = 30.00, vICMSDeson = 10.00 -> vNF = 970.00
        nf = NFeSaida.objects.create(
            numero=f'RASCUNHO-PAR-{uuid.uuid4().hex[:5]}',
            cliente=self.cliente,
            empresa_emitente=self.empresa,
            data=data_nf,
            status='RASCUNHO',
            valor_total=Decimal('970.00'),
            valor_frete=Decimal('30.00'),
            modalidade_frete='0',
            quantidade_parcelas=1,
            dias_parcelas=[30],
            titulos_receber=[
                {'parcela': 1, 'vencimento': '2026-12-31', 'valor': '970.00'},
            ],
            ambiente_emissao=NFeSaida.AmbienteEmissao.HOMOLOGACAO,
            serie_nfe='1',
            numero_nfe='000000123',
            codigo_numerico='12345678',
            ind_final='1',
            ind_pres='1',
            indicadores_fiscais_confirmados=True,
        )
        ItemNFeSaida.objects.create(
            nf=nf,
            produto=self.produto,
            quantidade=Decimal('2.000'),
            valor=Decimal('500.00'),
            snapshot_produto=build_produto_snapshot(self.produto),
            snapshot_comercial={
                'valor_unitario': '500.00',
                'desconto': '50.00',
                'valor_total': '950.00',
            },
            snapshot_fiscal={
                'ncm': '84818099',
                'cfop': '5102',
                'cst_icms': '20',
                'reducao_bc_icms': '50.0000',
                'base_icms': '490.00',
                'aliquota_icms': '18.00',
                'valor_icms': '88.20',
                'motivo_desoneracao_icms': '9',
                'valor_icms_deson': '10.00',
                'cst_pis': '01',
                'base_pis': '980.00',
                'aliquota_pis': '0.65',
                'valor_pis': '6.37',
                'cst_cofins': '01',
                'base_cofins': '980.00',
                'aliquota_cofins': '3.00',
                'valor_cofins': '29.40',
                'reforma_tributaria': {
                    'reforma_configurada': True,
                    'status': 'CALCULADA',
                    'cst_ibs_cbs': '000',
                    'classificacao_tributaria': '000001',
                    'base_cbs': '980.00',
                    'aliquota_cbs': '0.90',
                    'valor_cbs': '8.82',
                    'base_ibs_estadual': '980.00',
                    'aliquota_ibs_estadual': '0.10',
                    'valor_ibs_estadual': '0.98',
                    'aliquota_ibs_municipal': '0.00',
                    'valor_ibs_municipal': '0.00',
                    'valor_ibs': '0.98',
                },
            },
            informacao_adicional_item='Lote 2026-A',
        )
        return nf

    @override_settings(
        REFORMA_TRIBUTARIA_NFE_ENABLED=True,
        REFORMA_TRIBUTARIA_NFE_SERIALIZAR_XML=True,
        REFORMA_TRIBUTARIA_NFE_MODO='homologacao',
    )
    def test_01_paridade_estrutural_e_geometrica_previa_homologacao_producao(self):
        nf = self._criar_nf(data_nf=date(2026, 12, 1))
        agora_vigente = datetime(2026, 12, 1, 14, 0, tzinfo=TZ_AMERICA_SAO_PAULO)

        with patch.object(timezone, 'now', return_value=agora_vigente):
            # 1. PRÉVIA / CONFERÊNCIA
            pdf_prev, meta_prev, blocos_prev = _capturar_assinatura_blocos(
                lambda: gerar_preview_danfe_nfe_saida(nf)
            )

            # 2. HOMOLOGAÇÃO AUTORIZADA (XML oficial + protNFe tpAmb=2)
            chave_hom = montar_chave_acesso_nfe(
                cuf='35',
                aamm='2612',
                cnpj_emitente=self.empresa.cnpj,
                modelo='55',
                serie='1',
                nnf='123',
                tp_emis='1',
                codigo_numerico='12345678',
            )
            nf.chave_acesso = chave_hom.chave_44
            nf.digito_verificador = chave_hom.digito_verificador
            nf.ambiente_emissao = NFeSaida.AmbienteEmissao.HOMOLOGACAO
            nf.save(update_fields=['chave_acesso', 'digito_verificador', 'ambiente_emissao'])

            with patch(
                'apps.fiscal.nfe_emissao.xml_oficial.validar_nfe_saida_para_emissao',
                return_value={'pode_emitir': True, 'grupos': {}},
            ):
                xml_hom_raw = gerar_xml_oficial_emissao(nf).decode('utf-8')
            nf.xml_autorizado = _envelopar_proc_nfe(
                xml_hom_raw,
                tp_amb='2',
                chave=chave_hom.chave_44,
                n_prot='135260000000222',
            )
            nf.protocolo_autorizacao = '135260000000222'
            nf.status = 'AUTORIZADA_HOMOLOGACAO'
            nf.status_emissao_sefaz = NFeSaida.StatusEmissaoSefaz.AUTORIZADA_HOMOLOGACAO
            nf.save(
                update_fields=[
                    'xml_autorizado',
                    'protocolo_autorizacao',
                    'status',
                    'status_emissao_sefaz',
                ]
            )
            pdf_hom, meta_hom, blocos_hom = _capturar_assinatura_blocos(
                lambda: gerar_danfe_autorizado_nfe_saida(nf)
            )

            # 3. PRODUÇÃO AUTORIZADA (XML oficial + protNFe tpAmb=1)
            nf.ambiente_emissao = NFeSaida.AmbienteEmissao.PRODUCAO
            nf.status = 'RASCUNHO'
            nf.status_emissao_sefaz = ''
            nf.save(update_fields=['ambiente_emissao', 'status', 'status_emissao_sefaz'])
            with patch(
                'apps.fiscal.nfe_emissao.xml_oficial.validar_nfe_saida_para_emissao',
                return_value={'pode_emitir': True, 'grupos': {}},
            ):
                xml_prod_raw = gerar_xml_oficial_emissao(nf).decode('utf-8')
            nf.xml_autorizado = _envelopar_proc_nfe(
                xml_prod_raw,
                tp_amb='1',
                chave=chave_hom.chave_44,
                n_prot='135260000000111',
            )
            nf.protocolo_autorizacao = '135260000000111'
            nf.status = 'AUTORIZADA_PRODUCAO'
            nf.status_emissao_sefaz = NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO
            nf.save(
                update_fields=[
                    'xml_autorizado',
                    'protocolo_autorizacao',
                    'status',
                    'status_emissao_sefaz',
                ]
            )
            pdf_prod, meta_prod, blocos_prod = _capturar_assinatura_blocos(
                lambda: gerar_danfe_autorizado_nfe_saida(nf)
            )

        # Mesma estrutura exata de blocos e coordenadas nos 3 modos!
        self.assertGreaterEqual(len(blocos_prev), 6)
        self.assertEqual(blocos_prev, blocos_hom)
        self.assertEqual(blocos_hom, blocos_prod)

        # Metadados consistentes
        self.assertEqual(meta_hom.get('ambiente_emissao'), 'homologacao')
        self.assertEqual(meta_hom.get('tp_amb'), '2')
        self.assertEqual(meta_prod.get('ambiente_emissao'), 'producao')
        self.assertEqual(meta_prod.get('tp_amb'), '1')

        # Logo + emitente + blocos NT 2026.010 + complemento + totais presentes nos 3 modos
        for rotulo, pdf in (('previa', pdf_prev), ('homolog', pdf_hom), ('producao', pdf_prod)):
            self.assertTrue(pdf.startswith(b'%PDF'), rotulo)
            self.assertIn(b'/Subtype /Image', pdf, f'Logo ausente em {rotulo}')
            txt = pdf_text(pdf)
            comp = compact_pdf_text(txt)
            self.assertIn('NEXUSPARIDADEDANFELTDA', comp, rotulo)
            self.assertIn('RUAINDUSTRIAL,341GALPAOA', comp, rotulo)
            self.assertIn('152451500118', comp, rotulo)
            self.assertIn('FISCAL@NEXUSPARIDADECOMBR', comp, rotulo)
            self.assertIn('CODIGODOREGIMETRIBUTARIO', comp, rotulo)
            self.assertIn('TIPODEREGIMEDEAPURACAODOIBSEDACBS', comp, rotulo)
            self.assertIn('FATURA/DUPLICATAS', comp, rotulo)
            self.assertIn('TOTALDOSPRODUTOSETOTALDANOTA', comp, rotulo)
            self.assertIn('TOTALDOICMS/IPI', comp, rotulo)
            self.assertIn('VALORICMSDESONERADO', comp, rotulo)
            self.assertNotIn('VALORDOPIS', comp, rotulo)
            self.assertNotIn('VALORDACOFINS', comp, rotulo)
            self.assertNotIn('PIS', comp, rotulo)
            self.assertNotIn('COFINS', comp, rotulo)
            self.assertNotIn('6,37', txt, rotulo)
            self.assertNotIn('29,40', txt, rotulo)
            self.assertIn('490,00', txt, rotulo)
            self.assertIn('88,20', txt, rotulo)
            self.assertIn('TOTALDOIBS/CBS/IS', comp, rotulo)
            self.assertIn('CST/CFOP', comp, rotulo)
            self.assertIn('QTD/UN', comp, rotulo)
            self.assertIn('VLRUNIT', comp, rotulo)
            self.assertIn('VLRTOTAL', comp, rotulo)
            self.assertIn('BASESDECALCULO', comp, rotulo)
            self.assertIn('ALIQUOTAS', comp, rotulo)
            self.assertIn('VALORDOSTRIBUTOS', comp, rotulo)
            self.assertNotIn('NCM/SH', comp, rotulo)
            self.assertIn('[NCM84818099][CCLASSTRIB000001]', comp, rotulo)
            self.assertIn('PASSAGEMP', comp, rotulo)
            self.assertNotIn('UB14', comp, rotulo)
            self.assertNotIn('2,0000', txt, f'Zeros decimais desnecessários em {rotulo}')
            self.assertIn('2\nPC', txt, f'Quantidade limpa ausente em {rotulo}')
            for valor in ('1.000,00', '50,00', '30,00', '10,00', '970,00'):
                self.assertIn(valor, txt, f'Valor {valor} ausente em {rotulo}')

        # Marcas d'água corretas por modo sem alterar geometria
        comp_prev = compact_pdf_text(pdf_text(pdf_prev))
        comp_hom = compact_pdf_text(pdf_text(pdf_hom))
        comp_prod = compact_pdf_text(pdf_text(pdf_prod))
        self.assertIn('DANFEDECONFERENCIA', comp_prev)
        self.assertIn('SEMVALORFISCAL', comp_prev)
        self.assertIn('SEMVALORFISCAL', comp_hom)
        self.assertNotIn('DANFEDECONFERENCIA', comp_hom)
        self.assertNotIn('DANFEDECONFERENCIA', comp_prod)
        self.assertNotIn('SEMVALORFISCAL', comp_prod)

    def test_02_rascunho_criado_antes_de_01_12_2026_mantem_paridade_nt2026_na_previa(self):
        nf = self._criar_nf(data_nf=date(2026, 11, 11))
        agora_vigente = datetime(2026, 12, 1, 16, 0, tzinfo=TZ_AMERICA_SAO_PAULO)

        with patch.object(timezone, 'now', return_value=agora_vigente):
            pdf_prev, _meta = gerar_preview_danfe_nfe_saida(nf)

        comp = compact_pdf_text(pdf_text(pdf_prev))
        self.assertIn('CODIGODOREGIMETRIBUTARIO', comp)
        self.assertIn('TOTALDOSPRODUTOSETOTALDANOTA', comp)
        self.assertIn('TOTALDOICMS/IPI', comp)
        self.assertIn('TOTALDOIBS/CBS/IS', comp)
        self.assertNotIn('UB14', comp)

    def test_03_fallback_preview_e_logo_ausente_no_disco_preservam_layout_nt2026_e_fatura(self):
        # Simula logotipo apontando para arquivo inexistente no disco e IE ausente (força fallback preview)
        self.empresa.logotipo.name = 'logos/inexistente-teste.png'
        self.empresa.ie = ''
        self.empresa.save(update_fields=['logotipo', 'ie'])

        nf = self._criar_nf(data_nf=date(2026, 12, 1))
        pdf, meta = gerar_danfe_bfr_de_nfe_saida_preview(nf)

        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertEqual(meta['render_engine'], 'brazil_fiscal_report_legacy')
        comp = compact_pdf_text(pdf_text(pdf))
        self.assertIn('NEXUSPARIDADEDANFELTDA', comp)
        self.assertIn('FATURA/DUPLICATAS', comp)
        self.assertIn('TOTALDOSPRODUTOSETOTALDANOTA', comp)
        self.assertIn('TOTALDOICMS/IPI', comp)
        self.assertIn('TOTALDOIBS/CBS/IS', comp)
        self.assertNotIn('UB14', comp)
