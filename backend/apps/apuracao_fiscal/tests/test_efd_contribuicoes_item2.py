"""Item 2: EFD Contribuições de conferência (nada transmitido)."""

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.apuracao_fiscal.models import ApuracaoFiscal
from apps.apuracao_fiscal.services.fechamento import ApuracaoFiscalError
from apps.cadastros.models import Empresa
from apps.fiscal.services.sped_efd_contribuicoes_txt import (
    gerar_efd_contribuicoes_conferencia_txt,
    nome_arquivo_efd_contribuicoes,
)

User = get_user_model()


class EfdContribuicoesConferenciaTest(TestCase):
    def setUp(self):
        self.emp = Empresa.objects.create(
            razao_social='Empresa EFD', cnpj='55.555.555/0001-55', uf='SP'
        )
        self.ap = ApuracaoFiscal.objects.create(
            empresa=self.emp,
            data_inicio=date(2026, 11, 1),
            data_fim=date(2026, 11, 30),
            status=ApuracaoFiscal.Status.FECHADO,
            pis_debito=Decimal('165.00'),
            pis_credito=Decimal('65.00'),
            cofins_debito=Decimal('760.00'),
            cofins_credito=Decimal('260.00'),
        )

    def test_gera_txt_com_saldos_pis_cofins(self):
        txt = gerar_efd_contribuicoes_conferencia_txt(self.ap)
        self.assertIn('CONFERENCIA', txt)
        self.assertIn('|M200|165.00|', txt)
        self.assertIn('100.00', txt)  # saldo PIS a recolher
        self.assertIn('|M600|760.00|', txt)
        self.assertIn('500.00', txt)  # saldo COFINS
        self.assertIn('conferencia', nome_arquivo_efd_contribuicoes(self.ap))

    def test_rascunho_nao_gera(self):
        self.ap.status = ApuracaoFiscal.Status.RASCUNHO
        self.ap.save()
        with self.assertRaises(ApuracaoFiscalError):
            gerar_efd_contribuicoes_conferencia_txt(self.ap)

    def test_endpoint_baixa_arquivo(self):
        admin = User.objects.create_superuser('admin-efd', 'a@test.com', 'x')
        client = APIClient()
        client.force_authenticate(admin)
        resp = client.get(f'/api/fiscal/apuracoes/{self.ap.id}/sped-efd-contribuicoes/')
        self.assertEqual(resp.status_code, 200, resp.content[:200])
        self.assertIn(b'|M200|', resp.content)
