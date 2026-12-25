"""Testes benchmark leva 2 — tabela de preço, venda triangular, alçada."""

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa, Fornecedor
from apps.comercial import benchmark_services as services
from apps.comercial.models import PedidoCompra
from apps.comercial.models_benchmark import (
    AlcadaCompra,
    AprovacaoPedidoCompra,
    ItemTabelaPreco,
    TabelaPreco,
    VendaTriangular,
)
from apps.core.models import UsuarioEmpresaAcesso
from apps.produtos.models import FamiliaProduto, Produto

D = Decimal


class _Base(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            cnpj='03.999.102/0001-50',
        )
        self.outra = Empresa.objects.create(
            razao_social='VEX STEEL REPRESENTACAO LTDA',
            cnpj='11.222.333/0001-81',
        )
        self.familia = FamiliaProduto.objects.create(
            codigo_figura='900', descricao_base='Barra redonda',
        )
        self.produto = Produto.objects.create(
            descricao='Barra redonda 2 pol', familia=self.familia,
        )
        User = get_user_model()
        self.admin = User.objects.create_superuser(
            username='admin', password='x',
        )
        self.aprovador = User.objects.create_user(
            username='aprovador', password='x',
        )
        self.comprador = User.objects.create_user(
            username='comprador', password='x',
        )


class TabelaPrecoTest(_Base):
    def setUp(self):
        super().setUp()
        self.tabela = TabelaPreco.objects.create(
            empresa=self.empresa, nome='Tabela 2026',
            vigencia_inicio=date(2026, 1, 1), vigencia_fim=date(2026, 12, 31),
            desconto_maximo_percentual=D('10'),
        )
        ItemTabelaPreco.objects.create(
            tabela=self.tabela, familia=self.familia, preco=D('100'),
        )
        ItemTabelaPreco.objects.create(
            tabela=self.tabela, produto=self.produto, preco=D('120'),
            desconto_maximo_percentual=D('5'),
        )
        ItemTabelaPreco.objects.create(
            tabela=self.tabela, produto=self.produto, preco=D('110'),
            quantidade_minima=D('10'),
        )

    def test_produto_vence_familia_e_faixa_de_quantidade(self):
        consulta = services.consultar_preco(
            empresa_id=self.empresa.pk, produto=self.produto,
            data=date(2026, 6, 1), quantidade=D('1'),
        )
        self.assertEqual(consulta['origem'], 'PRODUTO')
        self.assertEqual(consulta['preco'], D('120'))
        self.assertEqual(consulta['desconto_maximo_percentual'], D('5'))
        self.assertEqual(consulta['preco_minimo'], D('114.00'))
        # Faixa >=10: preço 110, desconto herda o teto da tabela (10%).
        consulta = services.consultar_preco(
            empresa_id=self.empresa.pk, produto=self.produto,
            data=date(2026, 6, 1), quantidade=D('10'),
        )
        self.assertEqual(consulta['preco'], D('110'))
        self.assertEqual(consulta['preco_minimo'], D('99.00'))

    def test_fora_da_vigencia_e_outra_empresa(self):
        self.assertIsNone(services.consultar_preco(
            empresa_id=self.empresa.pk, produto=self.produto,
            data=date(2027, 1, 1),
        ))
        self.assertIsNone(services.consultar_preco(
            empresa_id=self.outra.pk, produto=self.produto,
            data=date(2026, 6, 1),
        ))

    def test_validar_desconto_acima_do_teto(self):
        with self.assertRaises(ValidationError):
            services.validar_desconto(
                empresa_id=self.empresa.pk, produto=self.produto,
                desconto_percentual=D('6'), data=date(2026, 6, 1),
            )
        ok = services.validar_desconto(
            empresa_id=self.empresa.pk, produto=self.produto,
            desconto_percentual=D('5'), data=date(2026, 6, 1),
        )
        self.assertEqual(ok['preco'], D('120'))

    def test_api_consultar_preco_e_escopo_rbac(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        resp = client.get(
            '/api/comercial/tabelas-preco/consultar-preco/',
            {'produto': self.produto.pk, 'data': '2026-06-01'},
            HTTP_X_EMPRESA_ID=str(self.empresa.pk),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['preco'], D('120'))
        # Usuário restrito à outra empresa não vê a tabela da Nexus.
        restrito = get_user_model().objects.create_user(
            username='restrito', password='x',
        )
        UsuarioEmpresaAcesso.objects.create(
            usuario=restrito, empresa=self.outra, papel='operador',
            modulos=['comercial'],
        )
        client.force_authenticate(restrito)
        resp = client.get('/api/comercial/tabelas-preco/')
        self.assertEqual(resp.status_code, 200)
        resultados = resp.data.get('results', resp.data)
        self.assertEqual(len(resultados), 0)
        resp = client.get(
            '/api/comercial/tabelas-preco/',
            HTTP_X_EMPRESA_ID=str(self.empresa.pk),
        )
        self.assertEqual(resp.status_code, 403)


class VendaTriangularTest(_Base):
    def setUp(self):
        super().setUp()
        self.fornecedor = Fornecedor.objects.create(
            razao_social='Fornecedor Industrial SA',
            cnpj='12.345.678/0001-95',
        )
        self.cliente = Cliente.objects.create(
            razao_social='Cliente Final SA', cnpj='98.765.432/0001-98',
        )
        self.venda = VendaTriangular.objects.create(
            empresa=self.empresa, fornecedor=self.fornecedor,
            cliente=self.cliente, data=date(2026, 6, 1),
            valor_venda=D('10000'), valor_custo=D('7000'),
        )

    def test_fluxo_referencias_e_margem(self):
        self.assertTrue(self.venda.numero.startswith('VT-'))
        self.assertEqual(self.venda.status, 'REGISTRADA')
        self.assertEqual(self.venda.margem, D('3000'))
        services.referenciar_nf(
            self.venda, tipo='venda', numero='123',
            chave='1' * 44, data_nf=date(2026, 6, 2),
        )
        self.assertEqual(self.venda.status, 'NF_VENDA_REFERENCIADA')
        services.referenciar_nf(
            self.venda, tipo='remessa', numero='987', chave='2' * 44,
        )
        self.assertEqual(self.venda.status, 'CONCLUIDA')
        with self.assertRaises(ValidationError):
            services.cancelar_venda_triangular(self.venda)

    def test_chave_invalida_e_cancelamento(self):
        with self.assertRaises(ValidationError):
            services.referenciar_nf(
                self.venda, tipo='venda', chave='123',
            )
        services.cancelar_venda_triangular(self.venda)
        self.assertEqual(self.venda.status, 'CANCELADA')
        with self.assertRaises(ValidationError):
            services.referenciar_nf(self.venda, tipo='venda', numero='1')


class AlcadaCompraTest(_Base):
    def setUp(self):
        super().setUp()
        self.fornecedor = Fornecedor.objects.create(
            razao_social='Fornecedor Industrial SA',
            cnpj='12.345.678/0001-95',
        )
        AlcadaCompra.objects.create(
            empresa=self.empresa, aprovador=self.aprovador,
            valor_minimo=D('5000'), valor_maximo=D('20000'),
        )
        AlcadaCompra.objects.create(
            empresa=self.empresa, aprovador=self.admin,
            valor_minimo=D('20000'),
        )

    def _pedido(self, numero, valor):
        return PedidoCompra.objects.create(
            numero=numero, empresa=self.empresa,
            fornecedor=self.fornecedor, data=date(2026, 6, 1),
            valor_total=D(valor),
        )

    def test_abaixo_da_faixa_liberado(self):
        pedido = self._pedido('PC-1', '4999.99')
        self.assertFalse(services.exige_aprovacao(pedido))
        self.assertTrue(services.pedido_liberado(pedido))
        self.assertIsNone(
            services.solicitar_aprovacao(pedido, solicitante=self.comprador)
        )

    def test_faixa_exige_aprovador_e_historico(self):
        pedido = self._pedido('PC-2', '8000')
        self.assertFalse(services.pedido_liberado(pedido))
        aprovacao = services.solicitar_aprovacao(
            pedido, solicitante=self.comprador,
        )
        # Idempotente enquanto pendente.
        self.assertEqual(
            services.solicitar_aprovacao(
                pedido, solicitante=self.comprador,
            ).pk,
            aprovacao.pk,
        )
        self.assertEqual(aprovacao.aprovador, self.aprovador)
        # Comprador não decide a própria solicitação.
        with self.assertRaises(ValidationError):
            services.decidir_aprovacao(
                aprovacao, usuario=self.comprador, aprovar=True,
            )
        services.decidir_aprovacao(
            aprovacao, usuario=self.aprovador, aprovar=True,
        )
        self.assertEqual(aprovacao.status, 'APROVADA')
        self.assertTrue(services.pedido_liberado(pedido))
        self.assertEqual(
            list(aprovacao.historico.values_list('acao', flat=True)),
            ['SOLICITADA', 'APROVADA'],
        )

    def test_rejeicao_exige_motivo_e_faixa_superior(self):
        pedido = self._pedido('PC-3', '50000')
        aprovacao = services.solicitar_aprovacao(
            pedido, solicitante=self.comprador,
        )
        self.assertEqual(aprovacao.aprovador, self.admin)
        with self.assertRaises(ValidationError):
            services.decidir_aprovacao(
                aprovacao, usuario=self.admin, aprovar=False,
            )
        services.decidir_aprovacao(
            aprovacao, usuario=self.admin, aprovar=False,
            motivo='Sem orçamento.',
        )
        self.assertEqual(
            aprovacao.status, AprovacaoPedidoCompra.Status.REJEITADA,
        )
        self.assertFalse(services.pedido_liberado(pedido))

    def test_api_solicitar_e_aprovar(self):
        pedido = self._pedido('PC-4', '8000')
        client = APIClient()
        client.force_authenticate(self.comprador)
        resp = client.post(
            '/api/compras/aprovacoes/', {'pedido_compra': pedido.pk},
            format='json',
        )
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(resp.data['exige_aprovacao'])
        aprovacao_id = resp.data['id']
        client.force_authenticate(self.aprovador)
        resp = client.post(
            f'/api/compras/aprovacoes/{aprovacao_id}/aprovar/', {},
            format='json',
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'], 'APROVADA')
