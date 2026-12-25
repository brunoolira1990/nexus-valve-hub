"""Testes de ordem de corte: sobra barra/chapa, fluxo e baixa de estoque."""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Empresa
from apps.fiscal import ordem_corte_services as services
from apps.fiscal.models import MovimentacaoEstoqueManual
from apps.fiscal.models_ordem_corte import ItemOrdemCorte, OrdemCorte
from apps.produtos.models import Produto

D = Decimal


class OrdemCorteTest(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            cnpj='03.999.102/0001-50',
        )
        self.produto = Produto.objects.create(
            descricao='Barra redonda 2 pol x 6000mm',
        )
        self.admin = get_user_model().objects.create_superuser(
            username='admin', password='x',
        )

    def _ordem_barra(self, **kwargs):
        defaults = dict(
            empresa=self.empresa, produto=self.produto,
            tipo_material='BARRA', comprimento_original_mm=D('6000'),
            perda_corte_mm=D('3'),
        )
        defaults.update(kwargs)
        return OrdemCorte.objects.create(**defaults)

    def test_sobra_barra_com_perda(self):
        ordem = self._ordem_barra()
        ItemOrdemCorte.objects.create(
            ordem=ordem, comprimento_mm=D('1500'), quantidade=3,
        )
        ItemOrdemCorte.objects.create(
            ordem=ordem, comprimento_mm=D('1000'), quantidade=1,
        )
        # Cortado 5.500; perda 4 cortes x 3 = 12; sobra 488.
        sobra = services.calcular_sobra(ordem)
        self.assertEqual(sobra['total_pecas'], 4)
        self.assertEqual(sobra['sobra_mm'], D('488.000'))
        self.assertTrue(sobra['viavel'])

    def test_sobra_chapa_area(self):
        ordem = self._ordem_barra(
            tipo_material='CHAPA', comprimento_original_mm=D('2000'),
            largura_original_mm=D('1000'),
        )
        ItemOrdemCorte.objects.create(
            ordem=ordem, comprimento_mm=D('1000'), largura_mm=D('500'),
            quantidade=2,
        )
        # Original 2.000.000 mm²; cortado 1.000.000; sobra 1.000.000 (50%).
        sobra = services.calcular_sobra(ordem)
        self.assertEqual(sobra['sobra_mm2'], D('1000000.000'))
        self.assertEqual(sobra['aproveitamento_percentual'], D('50.00'))

    def test_plano_inviavel_bloqueia_inicio(self):
        ordem = self._ordem_barra()
        ItemOrdemCorte.objects.create(
            ordem=ordem, comprimento_mm=D('4000'), quantidade=2,
        )
        self.assertFalse(services.calcular_sobra(ordem)['viavel'])
        with self.assertRaises(ValidationError):
            services.transicionar(ordem, novo_status='EM_CORTE')

    def test_fluxo_e_baixa_estoque(self):
        ordem = self._ordem_barra(baixar_estoque=True)
        ItemOrdemCorte.objects.create(
            ordem=ordem, comprimento_mm=D('2000'), quantidade=2,
        )
        with self.assertRaises(ValidationError):
            services.transicionar(ordem, novo_status='CONCLUIDA')
        services.transicionar(ordem, novo_status='EM_CORTE')
        services.transicionar(
            ordem, novo_status='CONCLUIDA', usuario=self.admin,
        )
        self.assertEqual(ordem.status, 'CONCLUIDA')
        self.assertTrue(ordem.estoque_baixado)
        movimento = MovimentacaoEstoqueManual.objects.get(produto=self.produto)
        self.assertEqual(movimento.tipo, 'BAIXA_CORTE')
        self.assertEqual(movimento.quantidade_assinada, D('-1.000'))
        with self.assertRaises(ValidationError):
            services.transicionar(ordem, novo_status='CANCELADA')

    def test_api_fluxo(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        resp = client.post('/api/ordens-corte/', {
            'empresa': self.empresa.pk, 'produto': self.produto.pk,
            'tipo_material': 'BARRA', 'comprimento_original_mm': '6000',
        }, format='json')
        self.assertEqual(resp.status_code, 201)
        ordem_id = resp.data['id']
        resp = client.post('/api/itens-ordem-corte/', {
            'ordem': ordem_id, 'comprimento_mm': '2000', 'quantidade': 2,
        }, format='json')
        self.assertEqual(resp.status_code, 201)
        resp = client.post(
            f'/api/ordens-corte/{ordem_id}/iniciar-corte/', {}, format='json',
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['sobra']['sobra_mm'], '1994.000')
        resp = client.post(
            f'/api/ordens-corte/{ordem_id}/concluir/', {}, format='json',
        )
        self.assertEqual(resp.data['status'], 'CONCLUIDA')
