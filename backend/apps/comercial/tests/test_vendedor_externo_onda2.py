"""Onda 2, Módulo 4 — vendedor externo: recorte, carteira e comissão."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa
from apps.comercial.models import (
    CarteiraCliente,
    FaturamentoPedidoVenda,
    ItemFaturamentoPedidoVenda,
    PedidoVenda,
    Proposta,
    Vendedor,
)
from apps.comercial.tests.test_converter_proposta_pedido import _produto

User = get_user_model()


def _cnpj() -> str:
    h = int(uuid.uuid4().hex[:12], 16)
    return f'{h % 90 + 10:02d}.{h // 100 % 900 + 100:03d}.{h // 100000 % 900 + 100:03d}/0001-{h % 97:02d}'


class VendedorExternoOnda2Tests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('adminm4', 'a@m4.com', 'x')
        self.user_ext = User.objects.create_user('extm4', 'e@m4.com', 'x')
        self.user_int = User.objects.create_user('intm4', 'i@m4.com', 'x')
        self.client = APIClient()
        self.emp = Empresa.objects.create(razao_social='Emit M4', cnpj=_cnpj(), uf='SP')
        self.cli = Cliente.objects.create(razao_social='Cli M4', cnpj=_cnpj(), uf='SP')
        self.cli2 = Cliente.objects.create(razao_social='Cli2 M4', cnpj=_cnpj(), uf='RJ')
        self.ext = Vendedor.objects.create(
            nome='Rep Externo', tipo=Vendedor.Tipo.EXTERNO,
            comissao_percentual=Decimal('5.00'), usuario=self.user_ext,
            empresa=self.emp, ativo=True,
        )
        self.int = Vendedor.objects.create(
            nome='Vendedor Interno', usuario=self.user_int, ativo=True,
        )
        hoje = date.today()
        self.prop_ext = Proposta.objects.create(
            numero='PROP-M4-EXT', cliente=self.cli, empresa_emitente=self.emp,
            data=hoje, validade=hoje + timedelta(days=15), vendedor_ref=self.ext,
        )
        self.prop_int = Proposta.objects.create(
            numero='PROP-M4-INT', cliente=self.cli2, empresa_emitente=self.emp,
            data=hoje, validade=hoje + timedelta(days=15), vendedor_ref=self.int,
        )
        self.ped_ext = PedidoVenda.objects.create(
            numero='PED-M4-EXT', cliente=self.cli, empresa_emitente=self.emp,
            data=hoje, vendedor_ref=self.ext, valor_total=Decimal('10000'),
        )
        self.ped_int = PedidoVenda.objects.create(
            numero='PED-M4-INT', cliente=self.cli2, empresa_emitente=self.emp,
            data=hoje, vendedor_ref=self.int, valor_total=Decimal('20000'),
        )

    def _ids(self, resp):
        data = resp.data
        rows = data if isinstance(data, list) else data.get('results', [])
        return [r['id'] for r in rows]

    def test_externo_ve_so_proprias_propostas_e_pedidos(self):
        self.client.force_authenticate(self.user_ext)
        r = self.client.get('/api/propostas/')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(self._ids(r), [self.prop_ext.pk])
        r = self.client.get(f'/api/propostas/{self.prop_int.pk}/')
        self.assertEqual(r.status_code, 404)
        r = self.client.get('/api/pedidos-venda/')
        self.assertEqual(self._ids(r), [self.ped_ext.pk])

    def test_interno_e_admin_sem_recorte(self):
        self.client.force_authenticate(self.user_int)
        r = self.client.get('/api/propostas/')
        self.assertEqual(sorted(self._ids(r)), sorted([self.prop_ext.pk, self.prop_int.pk]))
        self.client.force_authenticate(self.admin)
        r = self.client.get('/api/pedidos-venda/')
        self.assertEqual(sorted(self._ids(r)), sorted([self.ped_ext.pk, self.ped_int.pk]))

    def test_externo_cria_proposta_com_vendedor_forcado(self):
        self.client.force_authenticate(self.user_ext)
        hoje = date.today()
        r = self.client.post('/api/propostas/', {
            'data': hoje.isoformat(),
            'validade': (hoje + timedelta(days=15)).isoformat(),
            'cliente_id': self.cli.pk,
            'empresa_emitente_id': self.emp.pk,
            'vendedor_id': self.int.pk,
            'status': 'PENDENTE',
            'condicao_pagamento_texto': '30',
            'itens': [],
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['vendedor_id'], self.ext.pk)

    def test_externo_lista_so_ele_e_nao_escreve_cadastro(self):
        self.client.force_authenticate(self.user_ext)
        r = self.client.get('/api/vendedores/')
        self.assertEqual(self._ids(r), [self.ext.pk])
        r = self.client.patch(
            f'/api/vendedores/{self.ext.pk}/',
            {'comissao_percentual': '50.00'}, format='json',
        )
        self.assertEqual(r.status_code, 403)
        self.ext.refresh_from_db()
        self.assertEqual(self.ext.comissao_percentual, Decimal('5.00'))

    def test_carteira_crud_e_externo_so_leitura(self):
        self.client.force_authenticate(self.admin)
        r = self.client.post(
            f'/api/vendedores/{self.ext.pk}/carteira/',
            {'cliente': self.cli.pk}, format='json',
        )
        self.assertEqual(r.status_code, 201, r.data)
        carteira_id = r.data['id']
        # Repetir nao duplica.
        r = self.client.post(
            f'/api/vendedores/{self.ext.pk}/carteira/',
            {'cliente': self.cli.pk}, format='json',
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(CarteiraCliente.objects.count(), 1)

        self.client.force_authenticate(self.user_ext)
        r = self.client.get(f'/api/vendedores/{self.ext.pk}/carteira/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data), 1)
        r = self.client.post(
            f'/api/vendedores/{self.ext.pk}/carteira/',
            {'cliente': self.cli2.pk}, format='json',
        )
        self.assertEqual(r.status_code, 403)

        self.client.force_authenticate(self.admin)
        r = self.client.delete(f'/api/vendedores/{self.ext.pk}/carteira/{carteira_id}/')
        self.assertEqual(r.status_code, 200)
        self.assertFalse(CarteiraCliente.objects.get(pk=carteira_id).ativo)

    def test_comissao_sobre_faturado_com_nfe_sem_frete(self):
        produto = _produto()
        fat = FaturamentoPedidoVenda.objects.create(
            pedido=self.ped_ext,
            status=FaturamentoPedidoVenda.Status.GERADO_NFE,
            valor_frete=Decimal('500.00'),
            nfe_saida_gerada_em=timezone.now(),
        )
        ItemFaturamentoPedidoVenda.objects.create(
            faturamento=fat, item_pedido_id=self._item_pedido(self.ped_ext, produto),
            produto=produto, quantidade=Decimal('1'),
            valor_unitario=Decimal('10000'), valor_total=Decimal('10000.00'),
        )
        # Faturamento sem NF-e nao entra.
        FaturamentoPedidoVenda.objects.create(
            pedido=self.ped_ext, status=FaturamentoPedidoVenda.Status.RASCUNHO,
        )

        self.client.force_authenticate(self.admin)
        r = self.client.get('/api/vendedores/comissoes/')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(len(r.data['vendedores']), 1)
        linha = r.data['vendedores'][0]
        self.assertEqual(linha['vendedor_id'], self.ext.pk)
        self.assertEqual(linha['base_faturada'], '9500.00')
        self.assertEqual(linha['comissao_total'], '475.00')
        self.assertEqual(r.data['total_comissao'], '475.00')

        # Externo ve so a dele, mesmo pedindo outro vendedor.
        self.client.force_authenticate(self.user_ext)
        r = self.client.get('/api/vendedores/comissoes/', {'vendedor_id': self.int.pk})
        self.assertEqual([v['vendedor_id'] for v in r.data['vendedores']], [self.ext.pk])

        # Periodo fora exclui.
        self.client.force_authenticate(self.admin)
        r = self.client.get('/api/vendedores/comissoes/', {
            'inicio': '2000-01-01', 'fim': '2000-01-31',
        })
        self.assertEqual(r.data['vendedores'], [])

    def _item_pedido(self, pedido, produto):
        from apps.comercial.models import ItemPedidoVenda

        item = ItemPedidoVenda.objects.create(
            pedido=pedido, produto=produto, quantidade=Decimal('1'),
            valor_unitario=Decimal('10000'),
        )
        return item.pk
