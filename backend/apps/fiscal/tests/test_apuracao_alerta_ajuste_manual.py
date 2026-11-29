"""Apuração legada: aviso conservador sobre ajustes ativos na conferência."""

from datetime import datetime
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from apps.cadastros.models import Empresa
from apps.fiscal.models import (
    ItemNFeEntradaConferencia,
    ItemNFeEntradaHistoricaImportada,
    NFeEntradaConferencia,
    NFeEntradaHistoricaImportada,
)
from apps.fiscal.services.apuracao_fiscal import build_apuracao_fiscal


class AlertaAjusteManualApuracaoTest(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(
            razao_social='Empresa teste apuração',
            cnpj='11.111.111/0001-11',
            ie='123',
            regime_tributario='Lucro Real',
        )
        self.nf = NFeEntradaHistoricaImportada.objects.create(
            empresa_destinataria=self.empresa,
            chave_acesso='35260311111111111111550010000000011000000010',
            numero='1', serie='1', modelo='55', tp_amb='1', cstat='100',
            dh_emissao=timezone.make_aware(datetime(2026, 3, 10, 10)),
            valor_total_nf=Decimal('100'),
        )
        self.item = ItemNFeEntradaHistoricaImportada.objects.create(
            nf=self.nf, n_item=1,
            prod_json={'CFOP': '1403', 'NCM': '84818099', 'vProd': '100.00'},
            imposto_json={'ICMS': {'ICMS00': {'CST': '00', 'vBC': '100.00', 'vICMS': '18.00'}}},
        )
        self.conf = NFeEntradaConferencia.objects.create(nf_entrada_historica=self.nf)
        self.linha, _ = ItemNFeEntradaConferencia.objects.get_or_create(
            conferencia=self.conf, item_nfe_historico=self.item,
        )
        self.filtros = {
            'empresa_id': str(self.empresa.id),
            'data_inicio': '2026-03-01',
            'data_fim': '2026-03-31',
            'tipo': 'ENTRADA',
            'fonte': 'HISTORICOS',
        }

    @staticmethod
    def avisos(resultado):
        return [a for a in resultado['alertas'] if a['codigo'] == 'APURACAO_XML_COM_AJUSTE_FISCAL_MANUAL']

    def test_ajuste_zero_gera_aviso_sem_mudar_xml_ou_totais(self):
        antes = build_apuracao_fiscal(self.filtros)
        self.assertEqual(self.avisos(antes), [])
        self.linha.valor_icms_efetivo = Decimal('0')
        self.linha.save(update_fields=['valor_icms_efetivo'])
        linha_antes = ItemNFeEntradaConferencia.objects.values().get(pk=self.linha.pk)
        xml_antes = ItemNFeEntradaHistoricaImportada.objects.values().get(pk=self.item.pk)

        depois = build_apuracao_fiscal(self.filtros)

        avisos = self.avisos(depois)
        self.assertEqual(len(avisos), 1)
        self.assertEqual(avisos[0]['documento_id'], self.nf.pk)
        self.assertEqual(avisos[0]['item_id'], self.item.pk)
        self.assertIn('pode divergir', avisos[0]['mensagem'])
        self.assertEqual(antes['resumo'], depois['resumo'])
        self.assertEqual(depois['resumo']['entrada']['valor_icms'], 18.0)
        self.assertEqual(linha_antes, ItemNFeEntradaConferencia.objects.values().get(pk=self.linha.pk))
        self.assertEqual(xml_antes, ItemNFeEntradaHistoricaImportada.objects.values().get(pk=self.item.pk))

    def test_tag_xml_ausente_e_override_zero_tambem_alertam(self):
        self.item.imposto_json = {}
        self.item.save(update_fields=['imposto_json'])
        self.linha.valor_icms_efetivo = Decimal('0')
        self.linha.save(update_fields=['valor_icms_efetivo'])
        resultado = build_apuracao_fiscal(self.filtros)
        self.assertEqual(len(self.avisos(resultado)), 1)
        self.assertEqual(resultado['resumo']['entrada']['valor_icms'], 0.0)

    def test_alerta_conservador_para_override_igual_e_apenas_item_filtrado(self):
        self.linha.ncm_efetivo = '84818099'
        self.linha.save(update_fields=['ncm_efetivo'])
        outro = ItemNFeEntradaHistoricaImportada.objects.create(
            nf=self.nf, n_item=2,
            prod_json={'CFOP': '1556', 'NCM': '84818099', 'vProd': '10.00'},
            imposto_json={},
        )
        linha_outro, _ = ItemNFeEntradaConferencia.objects.get_or_create(
            conferencia=self.conf, item_nfe_historico=outro,
        )
        linha_outro.cfop_entrada_efetivo = '1403'
        linha_outro.save(update_fields=['cfop_entrada_efetivo'])
        resultado = build_apuracao_fiscal({**self.filtros, 'cfop': '1403'})
        self.assertEqual([a['item_id'] for a in self.avisos(resultado)], [self.item.pk])
