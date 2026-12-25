"""Multiempresa total — financeiro config: categoria/centro compartilhados x da empresa.

Regra: ``empresa`` null = compartilhada entre empresas. Com contexto
explícito (X-Empresa-Id / ?empresa=), lista as da empresa ativa + as
compartilhadas; consolidado (``todas``) lista tudo; nunca vaza categoria
de outra empresa.
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Empresa
from apps.financeiro.models import CategoriaFinanceira, CentroCusto

CNPJ_NEXUS = '03.999.102/0001-50'
CNPJ_OUTRA = '11.111.111/0001-11'  # fictício, só neste teste


def _nomes(resp):
    dados = resp.data['results'] if isinstance(resp.data, dict) else resp.data
    return {item['nome'] for item in dados}


class MultiempresaTotalFinanceiroConfigTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('me_total_fin', 'me@test.com', 'x')
        self.nexus = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA', cnpj=CNPJ_NEXUS
        )
        self.outra = Empresa.objects.create(
            razao_social='Outra Empresa ME', cnpj=CNPJ_OUTRA
        )
        CategoriaFinanceira.objects.create(nome='Compartilhada ME', empresa=None)
        CategoriaFinanceira.objects.create(nome='So Nexus ME', empresa=self.nexus)
        CategoriaFinanceira.objects.create(nome='So Outra ME', empresa=self.outra)
        CentroCusto.objects.create(nome='CC Compartilhado ME', empresa=None)
        CentroCusto.objects.create(nome='CC So Outra ME', empresa=self.outra)
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_categoria_contexto_explicito_lista_empresa_e_compartilhada(self):
        resp = self.client.get(
            '/api/financeiro/categorias/', HTTP_X_EMPRESA_ID=str(self.outra.pk)
        )
        self.assertEqual(resp.status_code, 200)
        nomes = _nomes(resp)
        self.assertIn('Compartilhada ME', nomes)
        self.assertIn('So Outra ME', nomes)
        self.assertNotIn('So Nexus ME', nomes)

        resp = self.client.get(
            '/api/financeiro/categorias/', {'empresa': self.nexus.pk}
        )
        self.assertEqual(resp.status_code, 200)
        nomes = _nomes(resp)
        self.assertIn('Compartilhada ME', nomes)
        self.assertIn('So Nexus ME', nomes)
        self.assertNotIn('So Outra ME', nomes)

    def test_categoria_consolidado_lista_tudo(self):
        resp = self.client.get(
            '/api/financeiro/categorias/', HTTP_X_EMPRESA_ID='todas'
        )
        self.assertEqual(resp.status_code, 200)
        nomes = _nomes(resp)
        self.assertTrue(
            {'Compartilhada ME', 'So Nexus ME', 'So Outra ME'} <= nomes
        )

    def test_centro_custo_mesma_regra(self):
        resp = self.client.get(
            '/api/financeiro/centros-custo/', HTTP_X_EMPRESA_ID=str(self.nexus.pk)
        )
        self.assertEqual(resp.status_code, 200)
        nomes = _nomes(resp)
        self.assertIn('CC Compartilhado ME', nomes)
        self.assertNotIn('CC So Outra ME', nomes)
