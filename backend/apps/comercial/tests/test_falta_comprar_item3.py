"""Item 3: o que falta comprar (pedidos + mínimo − disponível − a caminho)."""

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa, Fornecedor
from apps.comercial.falta_comprar import montar_falta_comprar
from apps.comercial.models import ItemPedidoCompra, ItemPedidoVenda, PedidoCompra, PedidoVenda
from apps.corridas.models import Corrida
from apps.fiscal.models import EstoqueCorrida
from apps.produtos.models import Produto

User = get_user_model()


class FaltaComprarTest(TestCase):
    def setUp(self):
        self.emp = Empresa.objects.create(razao_social='Emp FC', cnpj='66.666.666/0001-66')
        self.outra = Empresa.objects.create(razao_social='Outra FC', cnpj='77.777.777/0001-77')
        self.cliente = Cliente.objects.create(razao_social='Cli FC', cnpj='11.111.111/0001-11')
        self.fornecedor = Fornecedor.objects.create(
            razao_social='Forn FC', cnpj='22.222.222/0001-22'
        )
        self.produto = Produto.objects.create(
            descricao='Valvula falta comprar', estoque_minimo=Decimal('5'), unidade='PC'
        )
        pv = PedidoVenda.objects.create(
            numero='PV-FC1', empresa_emitente=self.emp, cliente=self.cliente,
            data=date(2026, 12, 20), status='ABERTO',
        )
        ItemPedidoVenda.objects.create(
            pedido=pv, produto=self.produto, quantidade=Decimal('20'),
            valor_unitario=Decimal('10'), quantidade_faturada=Decimal('5'),
        )
        pc = PedidoCompra.objects.create(
            numero='PC-FC1', empresa=self.emp, fornecedor=self.fornecedor,
            data=date(2026, 12, 21), status='Pendente',
        )
        ItemPedidoCompra.objects.create(
            pedido=pc, produto=self.produto, quantidade=Decimal('4'),
            valor_unitario=Decimal('8'), quantidade_recebida=Decimal('1'),
        )
        corrida = Corrida.objects.create(numero='FC-1', empresa=self.emp, data_recebimento=date(2026,12,20), fornecedor=self.fornecedor, produto=self.produto)
        EstoqueCorrida.objects.create(
            produto=self.produto, corrida=corrida, saldo=Decimal('2'), empresa=self.emp
        )

    def test_calculo_sugerido(self):
        # abertos 15 + mínimo 5 − disponível 2 − a caminho 3 = 15
        dados = montar_falta_comprar(empresa_ids=[self.emp.id])
        linhas = [l for l in dados['linhas'] if l['produto_id'] == self.produto.id]
        self.assertEqual(len(linhas), 1)
        linha = linhas[0]
        self.assertEqual(Decimal(linha['pedidos_abertos']), Decimal('15'))
        self.assertEqual(Decimal(linha['compras_a_caminho']), Decimal('3'))
        self.assertEqual(Decimal(linha['saldo_disponivel']), Decimal('2'))
        self.assertEqual(Decimal(linha['quantidade_sugerida']), Decimal('15'))
        self.assertEqual(linha['pedidos_venda'][0]['numero'], 'PV-FC1')

    def test_escopo_outra_empresa_sem_demanda(self):
        dados = montar_falta_comprar(empresa_ids=[self.outra.id])
        linhas = [l for l in dados['linhas'] if l['produto_id'] == self.produto.id]
        # Só o estoque mínimo da outra empresa (sem demanda dela).
        self.assertEqual(len(linhas), 1)
        self.assertEqual(Decimal(linhas[0]['pedidos_abertos']), Decimal('0'))

    def test_endpoint(self):
        admin = User.objects.create_superuser('admin-fc', 'a@test.com', 'x')
        client = APIClient()
        client.force_authenticate(admin)
        resp = client.get(
            '/api/compras/falta-comprar/', HTTP_X_EMPRESA_ID=str(self.emp.id)
        )
        self.assertEqual(resp.status_code, 200, resp.content[:200])
        self.assertGreaterEqual(resp.data['resumo']['produtos_faltando'], 1)
