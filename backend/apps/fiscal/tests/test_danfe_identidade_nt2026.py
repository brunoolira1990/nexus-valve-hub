"""SPEC F — Track D: Preservação da identidade visual no DANFE NT 2026.010."""

from __future__ import annotations

import io
import os
import re
import tempfile
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
from brazilfiscalreport.danfe.config import DanfeConfig
from brazilfiscalreport.danfe.danfe_block import DanfeBlock
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from apps.cadastros.models import Empresa
from apps.fiscal.models import NFeSaida
from apps.fiscal.nfe_integracao.danfe_bfr_emit import montar_emit_extras_nfe_saida
from apps.fiscal.nfe_integracao.danfe_brazil_fiscal_report import (
    DanfeBfrError,
    DanfeNexus,
    _montar_config_danfe,
    gerar_danfe_bfr_de_nfe_saida_preview,
    gerar_danfe_bfr_de_xml_string,
    gerar_danfe_bfr_homologacao_autorizada,
    gerar_danfe_bfr_producao_autorizada,
    resolver_leiaute_nt2026_010_por_xml,
    sanitizar_xml_para_bfr,
)
from apps.fiscal.nfe_integracao.danfe_empresa_logo import get_emitente_logo_nfe_saida
from apps.fiscal.nfe_saida_preview import gerar_preview_danfe_nfe_saida
from apps.fiscal.tests.danfe_pdf_assertions import compact_pdf_text, pdf_text
from apps.fiscal.tests.test_danfe_leiaute_nt2026_visual import _xml_nfe_nt2026
from apps.fiscal.tests.test_nfe_saida_401_bfr_preliminar import _nf_pronta


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new('RGB', (120, 60), color=(20, 80, 160)).save(buf, format='PNG')
    return buf.getvalue()


def _montar_nfe_proc_nt2026(*, dh_emi: str, tp_amb: str, x_nome: str, cnpj: str, ie: str) -> str:
    nfe_inner = re.sub(r'<\?xml[^?]*\?>\s*', '', _xml_nfe_nt2026(dh_emi=dh_emi)).strip()
    nfe_inner = re.sub(r'<tpAmb>[^<]*</tpAmb>', f'<tpAmb>{tp_amb}</tpAmb>', nfe_inner, count=1)
    nfe_inner = re.sub(r'<xNome>NEXUS VALVULAS LTDA</xNome>', f'<xNome>{x_nome}</xNome>', nfe_inner, count=1)
    nfe_inner = re.sub(r'<CNPJ>12345678000190</CNPJ>', f'<CNPJ>{cnpj}</CNPJ>', nfe_inner, count=1)
    nfe_inner = re.sub(r'<IE>123456789012</IE>', f'<IE>{ie}</IE>', nfe_inner, count=1)
    prot = (
        '<protNFe versao="4.00"><infProt>'
        f'<tpAmb>{tp_amb}</tpAmb><verAplic>SP_NFE</verAplic>'
        '<chNFe>35261212345678000190550010000000011000000010</chNFe>'
        f'<dhRecbto>{dh_emi}</dhRecbto>'
        '<nProt>135260000123456</nProt><digVal>abc</digVal>'
        '<cStat>100</cStat><xMotivo>Autorizado o uso da NF-e</xMotivo>'
        '</infProt></protNFe>'
    )
    return f'<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">{nfe_inner}{prot}</nfeProc>'


class DanfeIdentidadeNt2026Tests(TestCase):
    def setUp(self):
        self._media_tmp = tempfile.TemporaryDirectory()
        self._media_override = override_settings(MEDIA_ROOT=self._media_tmp.name)
        self._media_override.enable()

    def tearDown(self):
        self._media_override.disable()
        self._media_tmp.cleanup()

    def _configurar_identidade_empresa(self, empresa: Empresa, *, razao: str = 'NEXUS VALVULAS IDENTIDADE LTDA') -> Empresa:
        empresa.razao_social = razao
        empresa.email = 'fiscal@nexusidentidade.com.br'
        empresa.site = 'nexusidentidade.com.br'
        empresa.telefone = '1145912233'
        empresa.logotipo.save('logo-teste-nt2026.png', SimpleUploadedFile('logo-teste-nt2026.png', _png_bytes(), content_type='image/png'), save=False)
        empresa.save()
        return empresa

    def test_01_producao_autorizada_nt2026_preserva_logo_sem_marca_dagua_e_crt(self):
        nf = _nf_pronta(ie_emit='123456789012')
        emp = self._configurar_identidade_empresa(nf.pedido_venda.empresa_emitente)
        nf.empresa_emitente = emp
        nf.data = date(2026, 12, 1)
        nf.status = 'AUTORIZADA_PRODUCAO'
        nf.status_emissao_sefaz = NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO
        nf.ambiente_emissao = NFeSaida.AmbienteEmissao.PRODUCAO
        nf.protocolo_autorizacao = '135260000123456'
        nf.chave_acesso = '35261212345678000190550010000000011000000010'
        nf.xml_autorizado = _montar_nfe_proc_nt2026(
            dh_emi='2026-12-01T10:00:00-03:00',
            tp_amb='1',
            x_nome=emp.razao_social,
            cnpj='12345678000190',
            ie='123456789012',
        )
        nf.save()

        pdf, meta = gerar_danfe_bfr_producao_autorizada(nf)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertIn(b'/Subtype /Image', pdf)
        self.assertIsNone(meta['marca_dagua'])

        comp = compact_pdf_text(pdf_text(pdf))
        self.assertNotIn('SEMVALORFISCAL', comp)
        self.assertNotIn('CONFERENCIA', comp)
        self.assertIn('NEXUSVALVULASIDENTIDADELTDA', comp)
        self.assertIn('FISCAL@NEXUSIDENTIDADECOMBR', comp)
        self.assertIn('123456789012', comp)
        self.assertIn('12.345.678/0001-90', pdf_text(pdf))
        self.assertIn('CODIGODOREGIMETRIBUTARIO', comp)
        self.assertIn('TIPODEREGIMEDEAPURACAODOIBSEDACBS', comp)
        self.assertIn('TOTALDOIBS/CBS/IS', comp)

    def test_02_homologacao_autorizada_nt2026_preserva_logo_marca_sem_valor_fiscal_e_crt(self):
        nf = _nf_pronta(ie_emit='123456789012')
        emp = self._configurar_identidade_empresa(nf.pedido_venda.empresa_emitente)
        nf.empresa_emitente = emp
        nf.data = date(2026, 12, 1)
        nf.status = 'AUTORIZADA_HOMOLOGACAO'
        nf.status_emissao_sefaz = NFeSaida.StatusEmissaoSefaz.AUTORIZADA_HOMOLOGACAO
        nf.ambiente_emissao = NFeSaida.AmbienteEmissao.HOMOLOGACAO
        nf.protocolo_autorizacao = '135260000123456'
        nf.chave_acesso = '35261212345678000190550010000000011000000010'
        nf.xml_autorizado = _montar_nfe_proc_nt2026(
            dh_emi='2026-12-01T10:00:00-03:00',
            tp_amb='2',
            x_nome=emp.razao_social,
            cnpj='12345678000190',
            ie='123456789012',
        )
        nf.save()

        pdf, meta = gerar_danfe_bfr_homologacao_autorizada(nf)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertIn(b'/Subtype /Image', pdf)
        self.assertEqual(meta['marca_dagua'], 'SEM VALOR FISCAL')

        comp = compact_pdf_text(pdf_text(pdf))
        self.assertIn('SEMVALORFISCAL', comp)
        self.assertNotIn('DANFEDECONFERENCIA', comp)
        self.assertIn('NEXUSVALVULASIDENTIDADELTDA', comp)
        self.assertIn('FISCAL@NEXUSIDENTIDADECOMBR', comp)
        self.assertIn('CODIGODOREGIMETRIBUTARIO', comp)
        self.assertIn('TIPODEREGIMEDEAPURACAODOIBSEDACBS', comp)
        self.assertIn('TOTALDOIBS/CBS/IS', comp)

    def test_03_preview_conferencia_nt2026_preserva_logo_marca_conferencia_e_crt(self):
        nf = _nf_pronta(ie_emit='123456789012')
        emp = self._configurar_identidade_empresa(nf.pedido_venda.empresa_emitente)
        nf.empresa_emitente = emp
        nf.data = date(2026, 12, 1)
        nf.serie_nfe = '1'
        nf.numero_nfe = '15'
        nf.save(update_fields=['empresa_emitente', 'data', 'serie_nfe', 'numero_nfe'])

        pdf, meta = gerar_preview_danfe_nfe_saida(nf)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertEqual(meta['render_engine'], 'brazil_fiscal_report')
        self.assertIn(b'/Subtype /Image', pdf)

        comp = compact_pdf_text(pdf_text(pdf))
        self.assertIn('DANFEDECONFERENCIA', comp)
        self.assertIn('SEMVALORFISCAL', comp)
        self.assertIn('NEXUSVALVULASIDENTIDADELTDA', comp)
        self.assertIn('FISCAL@NEXUSIDENTIDADECOMBR', comp)
        self.assertIn('CODIGODOREGIMETRIBUTARIO', comp)
        self.assertIn('TIPODEREGIMEDEAPURACAODOIBSEDACBS', comp)
        self.assertIn('TOTALDOIBS/CBS/IS', comp)

    def test_04_d1_fallback_preview_ie_ausente_preserva_logo_marca_emit_extras_e_gate(self):
        nf = _nf_pronta(ie_emit='')
        emp = self._configurar_identidade_empresa(nf.pedido_venda.empresa_emitente)
        nf.empresa_emitente = emp
        nf.data = date(2026, 12, 1)
        nf.save(update_fields=['empresa_emitente', 'data'])

        with self.assertLogs(
            'apps.fiscal.nfe_integracao.danfe_brazil_fiscal_report',
            level='WARNING',
        ) as logs:
            pdf, meta = gerar_danfe_bfr_de_nfe_saida_preview(nf)

        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertEqual(meta['render_engine'], 'brazil_fiscal_report_legacy')
        self.assertEqual(meta['marca_dagua'], 'DANFE DE CONFERÊNCIA\nSEM VALOR FISCAL')
        self.assertTrue(
            any('DANFE preliminar falhou' in msg for msg in logs.output),
            f'Warning esperado não encontrado em: {logs.output}',
        )
        # D1: mesmo caindo no fallback legacy por IE ausente, preserva logo, extras, marca e gate NT 2026.010
        self.assertIn(b'/Subtype /Image', pdf)
        comp = compact_pdf_text(pdf_text(pdf))
        self.assertIn('DANFEDECONFERENCIA', comp)
        self.assertIn('SEMVALORFISCAL', comp)
        self.assertIn('NEXUSVALVULASIDENTIDADELTDA', comp)
        self.assertIn('FISCAL@NEXUSIDENTIDADECOMBR', comp)
        self.assertIn('CODIGODOREGIMETRIBUTARIO', comp)
        self.assertIn('TIPODEREGIMEDEAPURACAODOIBSEDACBS', comp)
        self.assertIn('TOTALDOIBS/CBS/IS', comp)

    def test_05_cabecalho_nt2026_mantem_coordenadas_exatas_das_10_caixas_antigas_mais_2_novas(self):
        logo_path = Path(self._media_tmp.name) / 'logo_coords.png'
        logo_path.write_bytes(_png_bytes())

        def _capturar_cabecalho(dh_emi: str):
            xml = sanitizar_xml_para_bfr(_xml_nfe_nt2026(dh_emi=dh_emi))
            gate = resolver_leiaute_nt2026_010_por_xml(xml)
            cfg = _montar_config_danfe(DanfeConfig, xml=xml, logo_path=str(logo_path))
            DanfeCls = DanfeNexus._criar_classe()
            capturados = []
            orig_render = DanfeBlock.render

            def _spy(self_blk):
                res = orig_render(self_blk)
                if self_blk.fields and type(self_blk.fields[0]).__name__ == 'DanfeEmitInfoNexus':
                    capturados.append([
                        (
                            type(f).__name__,
                            getattr(f, 'description', None),
                            round(float(getattr(f, 'x', 0) or 0), 2),
                            round(float(getattr(f, 'y', 0) or 0), 2),
                            round(float(getattr(f, 'w', 0) or 0), 2),
                            round(float(getattr(f, 'h', 0) or 0), 2),
                            bool(getattr(f, 'logo_image', None)),
                        )
                        for f in self_blk.fields
                    ])
                return res

            with patch.object(DanfeBlock, 'render', _spy):
                d = DanfeCls(xml=xml, config=cfg, leiaute_nt2026_010=gate)
                buf = io.BytesIO()
                d.output(buf)
            return gate, capturados[-1]

        gate_antigo, caixas_antigo = _capturar_cabecalho('2026-11-30T10:00:00-03:00')
        gate_novo, caixas_novo = _capturar_cabecalho('2026-12-01T10:00:00-03:00')

        self.assertFalse(gate_antigo)
        self.assertTrue(gate_novo)
        self.assertEqual(len(caixas_antigo), 10)
        self.assertEqual(len(caixas_novo), 12)
        # As 10 primeiras caixas (incluindo logo em DanfeEmitInfoNexus) são idênticas em coords
        self.assertEqual(caixas_novo[:10], caixas_antigo)
        self.assertEqual(caixas_novo[0], ('DanfeEmitInfoNexus', None, 5.0, 24.0, 79.0, 31.0, True))
        # As 2 caixas novas da Track B (CRT + célula reservada vazia) ficam em y=67.0
        self.assertEqual(caixas_novo[10], ('DanfeBasicField', 'CÓDIGO DO REGIME TRIBUTÁRIO', 5.0, 67.0, 100.0, 6.0, False))
        self.assertEqual(
            caixas_novo[11],
            ('DanfeBasicField', 'TIPO DE REGIME DE APURAÇÃO DO IBS E DA CBS', 105.0, 67.0, 100.0, 6.0, False),
        )

    def test_06_d2_producao_autorizada_retry_nao_remove_protnfe_nem_zera_nfe_saida(self):
        nf = _nf_pronta(ie_emit='123456789012')
        emp = self._configurar_identidade_empresa(nf.pedido_venda.empresa_emitente)
        nf.empresa_emitente = emp
        nf.status = 'AUTORIZADA_PRODUCAO'
        nf.status_emissao_sefaz = NFeSaida.StatusEmissaoSefaz.AUTORIZADA_PRODUCAO
        nf.ambiente_emissao = NFeSaida.AmbienteEmissao.PRODUCAO
        nf.protocolo_autorizacao = '135260000123456'
        nf.save()

        xml_prod = _montar_nfe_proc_nt2026(
            dh_emi='2026-12-01T10:00:00-03:00',
            tp_amb='1',
            x_nome=emp.razao_social,
            cnpj='12345678000190',
            ie='123456789012',
        )

        # Caso A: 1ª chamada falha, 2ª chamada (retry) funciona preservando protNFe, nfe_saida e marca=None
        chamadas = []
        render_original = DanfeNexus.render

        def _render_falha_primeira(xml, config, **kwargs):
            chamadas.append((xml, kwargs))
            if len(chamadas) == 1:
                raise RuntimeError('erro transitório simulado')
            return render_original(xml, config, **kwargs)

        with patch.object(DanfeNexus, 'render', side_effect=_render_falha_primeira):
            pdf = gerar_danfe_bfr_de_xml_string(
                xml_prod,
                nfe_saida=nf,
                ambiente='1',
                tem_protocolo=True,
            )

        self.assertEqual(len(chamadas), 2)
        xml_retry, kwargs_retry = chamadas[1]
        self.assertIn('<protNFe', xml_retry)
        self.assertIs(kwargs_retry['nfe_saida'], nf)
        self.assertIsNone(kwargs_retry['marca_dagua'])
        self.assertIn(b'/Subtype /Image', pdf)
        self.assertNotIn('SEMVALORFISCAL', compact_pdf_text(pdf_text(pdf)))

        # Caso B: todas falham -> NUNCA chama extrair_nfe_xml_para_bfr (não remove protNFe)
        with patch.object(DanfeNexus, 'render', side_effect=RuntimeError('falha persistente')):
            with patch('apps.fiscal.nfe_integracao.danfe_xml_autorizado.extrair_nfe_xml_para_bfr') as mock_strip:
                with self.assertRaises(DanfeBfrError):
                    gerar_danfe_bfr_de_xml_string(
                        xml_prod,
                        nfe_saida=nf,
                        ambiente='1',
                        tem_protocolo=True,
                    )
        mock_strip.assert_not_called()

    def test_07_d3_montar_emit_extras_prioriza_nfe_saida_empresa_emitente_igual_logo(self):
        logo_a = Path(self._media_tmp.name) / 'logo_a.png'
        logo_b = Path(self._media_tmp.name) / 'logo_b.png'
        logo_a.write_bytes(_png_bytes())
        logo_b.write_bytes(_png_bytes())

        emp_direta = SimpleNamespace(
            pk=101,
            email='direta@empresa-a.com.br',
            site='empresa-a.com.br',
            telefone='11911110000',
            logotipo=SimpleNamespace(path=str(logo_a)),
        )
        emp_pedido = SimpleNamespace(
            pk=202,
            email='pedido@empresa-b.com.br',
            site='empresa-b.com.br',
            telefone='11922220000',
            logotipo=SimpleNamespace(path=str(logo_b)),
        )

        # Caso 1: NF-e devolução/avulsa (sem pedido_venda) com empresa_emitente direta
        nf_sem_pedido = SimpleNamespace(pk=1, empresa_emitente=emp_direta, pedido_venda=None)
        self.assertEqual(get_emitente_logo_nfe_saida(nf_sem_pedido), str(logo_a))
        self.assertEqual(
            montar_emit_extras_nfe_saida(nf_sem_pedido),
            {'email': 'direta@empresa-a.com.br', 'site': 'empresa-a.com.br', 'telefone': '11911110000'},
        )

        # Caso 2: NF-e com empresa_emitente direta E pedido_venda de outra empresa -> ambos usam emp_direta
        nf_ambas = SimpleNamespace(
            pk=2,
            empresa_emitente=emp_direta,
            pedido_venda=SimpleNamespace(empresa_emitente=emp_pedido),
        )
        self.assertEqual(get_emitente_logo_nfe_saida(nf_ambas), str(logo_a))
        self.assertEqual(
            montar_emit_extras_nfe_saida(nf_ambas),
            {'email': 'direta@empresa-a.com.br', 'site': 'empresa-a.com.br', 'telefone': '11911110000'},
        )

        # Caso 3: NF-e sem empresa_emitente direta -> fallback em pedido_venda.empresa_emitente
        nf_fallback = SimpleNamespace(
            pk=3,
            empresa_emitente=None,
            pedido_venda=SimpleNamespace(empresa_emitente=emp_pedido),
        )
        self.assertEqual(get_emitente_logo_nfe_saida(nf_fallback), str(logo_b))
        self.assertEqual(
            montar_emit_extras_nfe_saida(nf_fallback),
            {'email': 'pedido@empresa-b.com.br', 'site': 'empresa-b.com.br', 'telefone': '11922220000'},
        )

    def test_08_emitente_complemento_ie_formatada_e_heranca_logo_empresa_pai(self):
        nf = _nf_pronta(ie_emit='152.451.500.118')
        emp = self._configurar_identidade_empresa(nf.pedido_venda.empresa_emitente)
        emp.ie = '152.451.500.118'
        emp.complemento = 'GALPAO 02'
        emp.save(update_fields=['ie', 'complemento'])

        filial = Empresa.objects.create(
            razao_social='NEXUS FILIAL TESTE LTDA',
            cnpj='98765432000188',
            uf='SP',
            cidade='SAO PAULO',
            logradouro='RUA FILIAL',
            numero='50',
            complemento='SALA 10',
            bairro='CENTRO',
            cep='01001000',
            ie='152.451.500.118',
            telefone='1145919999',
            email='filial@nexus.com.br',
            site='nexus.com.br',
            empresa_pai=emp,
        )
        nf.empresa_emitente = filial
        nf.data = date(2026, 12, 1)
        nf.serie_nfe = '1'
        nf.numero_nfe = '25'
        nf.save(update_fields=['empresa_emitente', 'data', 'serie_nfe', 'numero_nfe'])

        # Filial sem logo próprio herda logotipo da empresa_pai
        self.assertIsNotNone(get_emitente_logo_nfe_saida(nf))

        pdf, meta = gerar_preview_danfe_nfe_saida(nf)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertIn(b'/Subtype /Image', pdf)
        txt = pdf_text(pdf)
        comp = compact_pdf_text(txt)
        self.assertIn('NEXUSFILIALTESTELTDA', comp)
        self.assertIn('RUAFILIAL,50SALA10', comp)
        self.assertIn('152451500118', comp)
        self.assertIn('FILIAL@NEXUSCOMBR', comp)
        self.assertIn('TOTALDOSPRODUTOSETOTALDANOTA', comp)
        self.assertIn('TOTALDOICMS/IPI', comp)
        self.assertIn('TOTALDOIBS/CBS/IS', comp)
        self.assertNotIn('UB14', comp)
