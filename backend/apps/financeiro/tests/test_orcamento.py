"""Testes de gestão orçamentária: orçado x realizado."""

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Empresa
from apps.financeiro import orcamento_services as services
from apps.financeiro.models import (
    CategoriaFinanceira,
    CentroCusto,
    TituloFinanceiro,
)
from apps.financeiro.models_orcamento import Orcamento

D = Decimal


class OrcamentoTest(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            cnpj='03.999.102/0001-50',
        )
        self.centro = CentroCusto.objects.create(
            empresa=self.empresa, nome='Comercial',
        )
        self.outro_centro = CentroCusto.objects.create(
            empresa=self.empresa, nome='Operações',
        )
        self.categoria = CategoriaFinanceira.objects.create(
            empresa=self.empresa, nome='Marketing', tipo='DESPESA',
        )
        self.orcamento = Orcamento.objects.create(
            empresa=self.empresa, ano=2026, mes=6, tipo='DESPESA',
            centro_custo=self.centro, categoria=self.categoria,
            valor_orcado=D('10000'),
        )

    def _titulo(self, numero, valor, **kwargs):
        defaults = dict(
            empresa=self.empresa, tipo='PAGAR', numero=numero,
            competencia=date(2026, 6, 1),
            data_emissao=date(2026, 6, 5),
            data_vencimento=date(2026, 7, 5),
            valor_original=D(valor), valor_aberto=D(valor),
            centro_custo=self.centro, categoria=self.categoria,
        )
        defaults.update(kwargs)
        return TituloFinanceiro.objects.create(**defaults)

    def test_realizado_filtra_centro_categoria_mes_e_cancelado(self):
        self._titulo('P1', '4000')
        self._titulo('P2', '2500')
        self._titulo('P3', '9999', centro_custo=self.outro_centro)
        self._titulo('P4', '8888', competencia=date(2026, 5, 1))
        self._titulo('P5', '7777', cancelado=True)
        self._titulo('R1', '6666', tipo='RECEBER')
        comparativo = services.comparativo(self.orcamento)
        self.assertEqual(comparativo['valor_realizado'], D('6500.00'))
        self.assertEqual(comparativo['variacao'], D('-3500.00'))
        self.assertEqual(comparativo['percentual_realizado'], D('65.00'))
        self.assertFalse(comparativo['estourado'])

    def test_estouro_despesa_e_consolidado(self):
        self._titulo('P1', '12000')
        self._titulo('P2', '3000', centro_custo=self.outro_centro)
        self.assertTrue(services.comparativo(self.orcamento)['estourado'])
        consolidado = Orcamento.objects.create(
            empresa=self.empresa, ano=2026, mes=6, tipo='DESPESA',
            valor_orcado=D('20000'),
        )
        # Centro/categoria nulos consolidam todos: 12.000 + 3.000.
        self.assertEqual(
            services.realizado_do_orcamento(consolidado), D('15000.00'),
        )

    def test_sem_competencia_usa_emissao(self):
        self._titulo('P1', '1000', competencia=None)
        self.assertEqual(
            services.realizado_do_orcamento(self.orcamento), D('1000.00'),
        )

    def test_api_comparativo(self):
        self._titulo('P1', '4000')
        admin = get_user_model().objects.create_superuser(
            username='admin', password='x',
        )
        client = APIClient()
        client.force_authenticate(admin)
        resp = client.get(
            '/api/financeiro/orcamentos/comparativo/',
            {'ano': 2026, 'mes': 6},
            HTTP_X_EMPRESA_ID=str(self.empresa.pk),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['competencia'], '2026-06')
        self.assertEqual(
            resp.data['totais']['DESPESA']['valor_realizado'], D('4000.00'),
        )
