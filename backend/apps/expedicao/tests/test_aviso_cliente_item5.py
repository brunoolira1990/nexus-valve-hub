"""Item 5: registro de aviso ao cliente na expedição (sem envio real)."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa
from apps.expedicao.models import AvisoClienteExpedicao, Expedicao, ExpedicaoEvento

User = get_user_model()


class AvisoClienteTest(TestCase):
    def setUp(self):
        self.emp = Empresa.objects.create(razao_social='Emp Exp', cnpj='12.345.678/0001-90')
        self.cliente = Cliente.objects.create(razao_social='Cli Exp', cnpj='98.765.432/0001-10')
        self.exp = Expedicao.objects.create(
            codigo='EXP-AVISO1', empresa=self.emp, tipo_operacao='ESTOQUE_PROPRIO',
            cliente=self.cliente,
        )
        self.admin = User.objects.create_superuser('admin-exp', 'a@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def test_registrar_aviso_saida_com_mensagem_padrao(self):
        resp = self.client.post(
            f'/api/expedicoes/{self.exp.id}/avisos-cliente/',
            {'tipo': 'SAIDA', 'canal': 'WHATSAPP', 'destinatario': '11999990000'},
            format='json',
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        aviso = AvisoClienteExpedicao.objects.get()
        self.assertEqual(aviso.cliente_id, self.cliente.id)
        self.assertIn('saiu para entrega', aviso.mensagem)
        self.assertTrue(
            ExpedicaoEvento.objects.filter(expedicao=self.exp, tipo='AVISO_CLIENTE').exists()
        )
        lista = self.client.get(f'/api/expedicoes/{self.exp.id}/avisos-cliente/')
        self.assertEqual(len(lista.data), 1)
