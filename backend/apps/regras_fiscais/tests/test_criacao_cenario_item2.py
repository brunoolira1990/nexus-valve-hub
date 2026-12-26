"""Item 2: tela de criação de regra fiscal — cenário criável pela API."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Empresa
from apps.regras_fiscais.models import (
    CenarioFiscalEntrada,
    CenarioFiscalSaida,
    RegraFiscalSaida,
)

User = get_user_model()


class CriacaoCenarioFiscalTest(TestCase):
    def setUp(self):
        self.emp = Empresa.objects.create(
            razao_social='Empresa Item2', cnpj='44.444.444/0001-44', regime_tributario='LP'
        )
        self.admin = User.objects.create_superuser('admin-item2', 'a@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def test_criar_cenario_saida_na_empresa_ativa_e_escopo(self):
        resp = self.client.post(
            '/api/cenarios-fiscais-saida/',
            {'nome': 'Venda SP teste', 'regime_tributario': 'LP', 'ativo': True},
            format='json',
            HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        cenario = CenarioFiscalSaida.objects.get(pk=resp.data['id'])
        self.assertEqual(cenario.empresa_id, self.emp.id)
        resp2 = self.client.post(
            f'/api/cenarios-fiscais-saida/{cenario.id}/escopos/',
            {'tipo_escopo': 'NCM', 'ncm': '84818095', 'ativo': True, 'prioridade_escopo': 20},
            format='json',
            HTTP_X_EMPRESA_ID=str(self.emp.id),
        )
        self.assertEqual(resp2.status_code, 201, resp2.content)

    def test_criar_cenario_entrada(self):
        resp = self.client.post(
            '/api/cenarios-fiscais-entrada/',
            {'nome': 'Compra teste', 'empresa_id': self.emp.id},
            format='json',
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertTrue(CenarioFiscalEntrada.objects.filter(nome='Compra teste').exists())

    def test_excluir_cenario_com_regra_bloqueado(self):
        cenario = CenarioFiscalSaida.objects.create(nome='Com regra', empresa=self.emp)
        escopo = cenario.escopos.create(tipo_escopo='GERAL')
        RegraFiscalSaida.objects.create(cenario=cenario, escopo=escopo, nome='R1')
        resp = self.client.delete(f'/api/cenarios-fiscais-saida/{cenario.id}/')
        self.assertEqual(resp.status_code, 400)
        self.assertTrue(CenarioFiscalSaida.objects.filter(pk=cenario.id).exists())
