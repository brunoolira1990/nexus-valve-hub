"""SPEC F — Track A: gate de leiaute do DANFE por data de emissão (NT 2026.010)."""

from __future__ import annotations

import re
from datetime import date, datetime
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from apps.fiscal.nfe_integracao.constants import (
    DANFE_LEIAUTE_NT2026_010_VIGENCIA,
    TZ_AMERICA_SAO_PAULO,
)
from apps.fiscal.nfe_integracao.danfe_brazil_fiscal_report import (
    DanfeNexus,
    XML_NFE_EXEMPLO_POC,
    gerar_danfe_bfr_de_xml_string,
    gerar_danfe_bfr_nfe_preliminar,
    resolver_leiaute_nt2026_010_por_xml,
)
from apps.fiscal.nfe_saida_preview import gerar_preview_xml_nfe_saida
from apps.fiscal.tests.test_nfe_saida_401_bfr_preliminar import _nf_pronta


def _xml_com_dh_emi(dh_emi: str | None) -> str:
    if dh_emi is None:
        return re.sub(r'<dhEmi>[^<]*</dhEmi>', '', XML_NFE_EXEMPLO_POC, count=1)
    return re.sub(
        r'<dhEmi>[^<]*</dhEmi>',
        f'<dhEmi>{dh_emi}</dhEmi>',
        XML_NFE_EXEMPLO_POC,
        count=1,
    )


def _capturar_flag_instancia_danfe(xml_string: str) -> tuple[bytes, bool]:
    """Executa gerar_danfe_bfr_de_xml_string e captura self.leiaute_nt2026_010 em _DanfeNexus."""
    capturado: list[bool] = []
    criar_original = DanfeNexus._criar_classe

    def _criar_espiado():
        cls = criar_original()

        class _DanfeSpy(cls):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                capturado.append(self.leiaute_nt2026_010)

        return _DanfeSpy

    with patch.object(DanfeNexus, '_criar_classe', staticmethod(_criar_espiado)):
        pdf = gerar_danfe_bfr_de_xml_string(xml_string)

    assert len(capturado) == 1, f'Esperava 1 instanciação de _DanfeNexus, obteve {len(capturado)}'
    return pdf, capturado[0]


class DanfeGateLeiauteNt2026Test(TestCase):
    def test_01_dhemi_2026_11_30_antes_vigencia_retorna_false(self):
        xml = _xml_com_dh_emi('2026-11-30T10:00:00-03:00')
        self.assertFalse(resolver_leiaute_nt2026_010_por_xml(xml))
        pdf, flag = _capturar_flag_instancia_danfe(xml)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertFalse(flag)

    def test_02_dhemi_2026_12_01_inicio_vigencia_retorna_true(self):
        xml = _xml_com_dh_emi('2026-12-01T00:00:00-03:00')
        self.assertTrue(resolver_leiaute_nt2026_010_por_xml(xml))
        pdf, flag = _capturar_flag_instancia_danfe(xml)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertTrue(flag)

    def test_03_dhemi_2027_05_15_somente_data_retorna_true(self):
        xml = _xml_com_dh_emi('2027-05-15')
        self.assertTrue(resolver_leiaute_nt2026_010_por_xml(xml))
        with patch.object(DanfeNexus, 'render', return_value=b'%PDF-1.4\n') as mock_render:
            pdf = gerar_danfe_bfr_de_xml_string(xml)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertTrue(mock_render.call_args.kwargs['leiaute_nt2026_010'])

    def test_04_xml_sem_dhemi_fallback_false_com_warning_sem_excecao(self):
        xml = _xml_com_dh_emi(None)
        with self.assertLogs(
            'apps.fiscal.nfe_integracao.danfe_brazil_fiscal_report',
            level='WARNING',
        ) as logs:
            with patch.object(DanfeNexus, 'render', return_value=b'%PDF-1.4\n') as mock_render:
                pdf = gerar_danfe_bfr_de_xml_string(xml)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertFalse(mock_render.call_args.kwargs['leiaute_nt2026_010'])
        self.assertTrue(
            any('dhEmi inválido, usando leiaute antigo' in msg for msg in logs.output),
            f'Warning esperado não encontrado em: {logs.output}',
        )

    def test_05_xml_dhemi_invalido_abc_fallback_false_com_warning(self):
        xml = _xml_com_dh_emi('abc')
        with self.assertLogs(
            'apps.fiscal.nfe_integracao.danfe_brazil_fiscal_report',
            level='WARNING',
        ) as logs:
            with patch.object(DanfeNexus, 'render', return_value=b'%PDF-1.4\n') as mock_render:
                pdf = gerar_danfe_bfr_de_xml_string(xml)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertFalse(mock_render.call_args.kwargs['leiaute_nt2026_010'])
        self.assertTrue(
            any('dhEmi inválido, usando leiaute antigo' in msg for msg in logs.output),
            f'Warning esperado não encontrado em: {logs.output}',
        )

    def test_06_reimpressao_em_01_12_2026_de_xml_de_2025_mantem_flag_false(self):
        xml_2025 = _xml_com_dh_emi('2025-08-10T09:30:00-03:00')
        agora_vigente = datetime(2026, 12, 1, 12, 0, tzinfo=TZ_AMERICA_SAO_PAULO)
        self.assertGreaterEqual(agora_vigente, DANFE_LEIAUTE_NT2026_010_VIGENCIA)
        with patch.object(timezone, 'now', return_value=agora_vigente):
            pdf, flag = _capturar_flag_instancia_danfe(xml_2025)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertFalse(flag)

    def test_07_preview_nfe_saida_emitida_em_01_12_2026_ativa_flag_true(self):
        nf = _nf_pronta()
        nf.data = date(2026, 12, 1)
        nf.serie_nfe = '1'
        nf.numero_nfe = '1'
        nf.save(update_fields=['data', 'serie_nfe', 'numero_nfe'])

        preview = gerar_preview_xml_nfe_saida(nf)
        self.assertFalse(preview.get('bloqueado'), preview)
        self.assertRegex(preview['xml'], r'<(?:\w+:)?dhEmi>2026-12-01T')
        self.assertTrue(resolver_leiaute_nt2026_010_por_xml(preview['xml']))

        capturado: list[bool] = []
        criar_original = DanfeNexus._criar_classe

        def _criar_espiado():
            cls = criar_original()

            class _DanfeSpy(cls):
                def __init__(self, *args, **kwargs):
                    super().__init__(*args, **kwargs)
                    capturado.append(self.leiaute_nt2026_010)

            return _DanfeSpy

        with patch.object(DanfeNexus, '_criar_classe', staticmethod(_criar_espiado)):
            pdf, meta = gerar_danfe_bfr_nfe_preliminar(nf)

        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertEqual(meta['render_engine'], 'brazil_fiscal_report')
        self.assertEqual(capturado, [True])
