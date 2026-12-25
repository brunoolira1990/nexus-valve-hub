"""Bloqueio de alçada no save do pedido de compra (decisão registrada).

Primeiro save dentro da faixa registra o pedido AGUARDANDO_APROVACAO
com solicitação; edição dentro da faixa sem aprovação é bloqueada;
aprovador/admin salva; valor fora da faixa é livre.
"""

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.cadastros.models import Empresa, Fornecedor
from apps.comercial import benchmark_services as services
from apps.comercial.models import PedidoCompra
from apps.comercial.models_benchmark import AlcadaCompra, AprovacaoPedidoCompra

D = Decimal


class AlcadaBloqueioSaveTest(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(
            razao_social='NEXUS VALVULAS E CONEXOES INDUSTRIAIS LTDA',
            cnpj='03.999.102/0001-50',
        )
        self.fornecedor = Fornecedor.objects.create(
            razao_social='Fornecedor Teste', cnpj='11.222.333/0001-81',
        )
        User = get_user_model()
        self.aprovador = User.objects.create_user(username='aprovador')
        self.comprador = User.objects.create_user(username='comprador')
        self.faixa = AlcadaCompra.objects.create(
            empresa=self.empresa, aprovador=self.aprovador,
            valor_minimo=D('5000'), ativa=True,
        )
        self.pedido = PedidoCompra.objects.create(
            numero='PC-TESTE-1', empresa=self.empresa,
            fornecedor=self.fornecedor, data=date(2026, 12, 20),
            valor_total=D('8000'),
        )

    def test_primeiro_save_registra_aguardando_e_solicitacao(self):
        aprovacao = services.registrar_pedido_criado(
            self.pedido, usuario=self.comprador,
        )
        self.assertIsNotNone(aprovacao)
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.status, 'AGUARDANDO_APROVACAO')
        self.assertEqual(
            aprovacao.status, AprovacaoPedidoCompra.Status.PENDENTE,
        )
        # Idempotente: segundo registro não duplica solicitação pendente.
        services.registrar_pedido_criado(
            self.pedido, usuario=self.comprador,
        )
        self.assertEqual(self.pedido.aprovacoes_alcada.count(), 1)

    def test_edicao_dentro_da_faixa_sem_aprovacao_bloqueia(self):
        services.registrar_pedido_criado(
            self.pedido, usuario=self.comprador,
        )
        with self.assertRaises(ValidationError):
            services.validar_save_pedido(
                self.pedido, empresa_id=self.empresa.pk,
                valor_total=D('8000'), usuario=self.comprador,
            )

    def test_aprovador_salva_e_apos_aprovacao_libera(self):
        aprovacao = services.registrar_pedido_criado(
            self.pedido, usuario=self.comprador,
        )
        # O próprio aprovador pode salvar dentro da faixa.
        self.assertIsNone(services.validar_save_pedido(
            self.pedido, empresa_id=self.empresa.pk,
            valor_total=D('8000'), usuario=self.aprovador,
        ))
        services.decidir_aprovacao(
            aprovacao, usuario=self.aprovador, aprovar=True,
        )
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.status, 'APROVADO')
        self.assertIsNone(services.validar_save_pedido(
            self.pedido, empresa_id=self.empresa.pk,
            valor_total=D('8000'), usuario=self.comprador,
        ))
        # Acima do valor aprovado volta a bloquear.
        with self.assertRaises(ValidationError):
            services.validar_save_pedido(
                self.pedido, empresa_id=self.empresa.pk,
                valor_total=D('9000'), usuario=self.comprador,
            )

    def test_fora_da_faixa_livre_e_sem_faixa(self):
        self.assertIsNone(services.validar_save_pedido(
            self.pedido, empresa_id=self.empresa.pk,
            valor_total=D('4999.99'), usuario=self.comprador,
        ))
        self.faixa.ativa = False
        self.faixa.save(update_fields=['ativa'])
        self.assertIsNone(services.registrar_pedido_criado(
            self.pedido, usuario=self.comprador,
        ))
