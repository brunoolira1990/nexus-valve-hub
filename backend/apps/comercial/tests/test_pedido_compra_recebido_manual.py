"""Homologacao 25/12: Recebido manual no pedido de compra nao recebe nada.

O recebimento de verdade e a conferencia da nota de compra (estoque +
conta a pagar + baixa do pedido); marcar Recebido na mao e bloqueado.
"""

from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework import serializers

from apps.cadastros.models import Empresa, Fornecedor
from apps.comercial.models import ItemPedidoCompra, PedidoCompra
from apps.comercial.serializers import PedidoCompraSerializer
from apps.produtos.models import Produto


class PedidoCompraRecebidoManualTest(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            cnpj='03.999.102/0001-50',
        )
        self.fornecedor = Fornecedor.objects.create(
            razao_social='Fornecedor Teste', cnpj='11.222.333/0001-81',
        )
        self.produto = Produto.objects.create(descricao='Valvula teste')
        self.pedido = PedidoCompra.objects.create(
            numero='PC-TESTE-REC', empresa=self.empresa,
            fornecedor=self.fornecedor, data=date(2026, 12, 20),
            status='Pendente', valor_total=Decimal('100'),
        )
        self.item = ItemPedidoCompra.objects.create(
            pedido=self.pedido, produto=self.produto,
            quantidade=Decimal('1'), valor_unitario=Decimal('100'),
        )

    def test_marcar_recebido_na_mao_bloqueia(self):
        ser = PedidoCompraSerializer(instance=self.pedido)
        with self.assertRaises(serializers.ValidationError):
            ser.validate_status('Recebido')

    def test_recebido_apos_baixa_completa_libera(self):
        self.item.quantidade_recebida = Decimal('1')
        self.item.save(update_fields=['quantidade_recebida'])
        ser = PedidoCompraSerializer(instance=self.pedido)
        self.assertEqual(ser.validate_status('Recebido'), 'Recebido')
