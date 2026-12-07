"""Fase 2 — Pedido de Compra do Cliente no PedidoVenda / ItemPedidoVenda."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.auditoria.models import RegistroAuditoria
from apps.cadastros.models import Cliente, Empresa
from apps.comercial.converter_proposta_pedido import converter_proposta_em_pedido_venda
from apps.comercial.faturamento_pedido_venda import confirmar_faturamento_pedido, criar_faturamento_pedido
from apps.comercial.models import ItemPedidoVenda, ItemProposta, PedidoVenda, Proposta
from apps.produtos.models import FamiliaProduto, Produto


def _cnpj() -> str:
    h = int(uuid.uuid4().hex[:12], 16)
    return f'{h % 90 + 10:02d}.{h // 100 % 900 + 100:03d}.{h // 100000 % 900 + 100:03d}/0001-{h % 97:02d}'


def _produto() -> Produto:
    suf = uuid.uuid4().hex[:6].upper()
    fam = FamiliaProduto.objects.create(
        codigo_figura=f'PC{suf}',
        descricao_base='Fam PO',
        tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
        tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
        categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
    )
    return Produto.objects.create(
        familia=fam,
        descricao='Valvula Teste PO',
        modo_codigo=Produto.ModoCodigo.MANUAL,
        codigo_completo=f'VALV-{suf}',
        unidade='PC',
        ncm='84818099',
    )


class PedidoVendaPedidoClienteTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('pv_po', 'pv_po@test.com', 'x')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.empresa = Empresa.objects.create(razao_social='Emit PO', cnpj=_cnpj(), uf='SP')
        self.cliente = Cliente.objects.create(razao_social='Cliente PO', cnpj=_cnpj(), uf='RJ')
        self.produto = _produto()

    def _base_payload(self, **extra) -> dict:
        data = {
            'empresa_emitente_id': self.empresa.pk,
            'cliente_id': self.cliente.pk,
            'data': date.today().isoformat(),
            'status': 'ABERTO',
            'pedido_cliente_numero': '  OC-CLIENTE-2026-0099  ',
            'pedido_cliente_observacao': '  Entregar com certificado EN10204  ',
            'itens': [
                {
                    'produto_id': self.produto.pk,
                    'quantidade': '10',
                    'quantidade_negociada': '10',
                    'valor_unitario': '100',
                    'preco_por_unidade_negociada': '100',
                    'desconto': '0',
                    'unidade_negociada': 'PC',
                    'pedido_cliente_numero': '',
                    'pedido_cliente_item': ' 0010 ',
                },
                {
                    'produto_id': self.produto.pk,
                    'quantidade': '4',
                    'quantidade_negociada': '4',
                    'valor_unitario': '50',
                    'preco_por_unidade_negociada': '50',
                    'desconto': '0',
                    'unidade_negociada': 'PC',
                    'pedido_cliente_numero': ' OC-ITEM-77 ',
                    'pedido_cliente_item': ' 0020 ',
                },
            ],
        }
        data.update(extra)
        return data

    def test_create_e_patch_persiste_pedido_cliente_sem_truncar_e_registra_auditoria(self):
        resp = self.client.post('/api/pedidos-venda/', self._base_payload(), format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        self.assertEqual(resp.data['pedido_cliente_numero'], 'OC-CLIENTE-2026-0099')
        self.assertEqual(resp.data['pedido_cliente_observacao'], 'Entregar com certificado EN10204')
        self.assertEqual(resp.data['itens'][0]['pedido_cliente_numero'], '')
        self.assertEqual(resp.data['itens'][0]['pedido_cliente_item'], '0010')
        self.assertEqual(resp.data['itens'][1]['pedido_cliente_numero'], 'OC-ITEM-77')
        self.assertEqual(resp.data['itens'][1]['pedido_cliente_item'], '0020')

        pedido = PedidoVenda.objects.get(pk=resp.data['id'])
        self.assertEqual(pedido.pedido_cliente_numero, 'OC-CLIENTE-2026-0099')

        reg = RegistroAuditoria.objects.filter(
            app_label='comercial',
            model_name='pedidovenda',
            object_id=str(pedido.pk),
            operacao='CREATE',
        ).first()
        self.assertIsNotNone(reg)
        self.assertEqual(reg.alteracoes['pedido_cliente_numero']['depois'], 'OC-CLIENTE-2026-0099')
        self.assertIn('pedido_cliente_observacao', reg.alteracoes)

        patch = self.client.patch(
            f'/api/pedidos-venda/{pedido.pk}/',
            {'pedido_cliente_numero': 'OC-45001234', 'pedido_cliente_observacao': 'Nova obs OC'},
            format='json',
        )
        self.assertEqual(patch.status_code, status.HTTP_200_OK, patch.data)
        self.assertEqual(patch.data['pedido_cliente_numero'], 'OC-45001234')
        self.assertEqual(patch.data['pedido_cliente_observacao'], 'Nova obs OC')

    def test_busca_listagem_encontra_por_pedido_cliente_numero(self):
        r1 = self.client.post(
            '/api/pedidos-venda/',
            self._base_payload(pedido_cliente_numero='4501949217'),
            format='json',
        )
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED, r1.data)
        r2 = self.client.post(
            '/api/pedidos-venda/',
            self._base_payload(pedido_cliente_numero='9988776655'),
            format='json',
        )
        self.assertEqual(r2.status_code, status.HTTP_201_CREATED, r2.data)

        resp = self.client.get('/api/pedidos-venda/?search=450194')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        rows = resp.data['results'] if isinstance(resp.data, dict) else resp.data
        ids = [row['id'] for row in rows]
        self.assertIn(r1.data['id'], ids)
        self.assertNotIn(r2.data['id'], ids)

    def test_converter_proposta_nao_copia_referencia_cliente_para_pedido_cliente(self):
        hoje = date.today()
        proposta = Proposta.objects.create(
            numero=f'PROP-{uuid.uuid4().hex[:6]}',
            data=hoje,
            validade=hoje + timedelta(days=30),
            empresa_emitente=self.empresa,
            cliente=self.cliente,
            uf_origem='SP',
            vendedor='Vend',
            status='Aprovada',
            condicao_pagamento_texto='À vista',
            dias_parcelas=[0],
            quantidade_parcelas=1,
            referencia_cliente='RFQ-COTACAO-9999',
        )
        ItemProposta.objects.create(
            proposta=proposta,
            produto=self.produto,
            quantidade=Decimal('2'),
            quantidade_negociada=Decimal('2'),
            valor_unitario=Decimal('100'),
            preco_por_unidade_negociada=Decimal('100'),
            preco_final=Decimal('100'),
        )
        res = converter_proposta_em_pedido_venda(proposta)
        pedido = PedidoVenda.objects.get(pk=res['pedido_id'])
        self.assertEqual(pedido.pedido_cliente_numero, '')
        self.assertEqual(pedido.pedido_cliente_observacao, '')

    def test_bloqueio_pos_faturamento_parcial_vs_total(self):
        resp = self.client.post('/api/pedidos-venda/', self._base_payload(), format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        pedido = PedidoVenda.objects.get(pk=resp.data['id'])
        item1, item2 = list(pedido.itens.order_by('id'))

        # Fatura parcialmente item1 (4 de 10) e totalmente item2 (4 de 4)
        fat = criar_faturamento_pedido(
            pedido,
            {
                'itens': [
                    {'item_pedido_id': item1.pk, 'quantidade': '4'},
                    {'item_pedido_id': item2.pk, 'quantidade': '4'},
                ],
            },
            usuario=self.user,
        )
        confirmar_faturamento_pedido(pedido, fat['faturamento_id'])
        pedido.refresh_from_db()
        item1.refresh_from_db()
        item2.refresh_from_db()
        self.assertEqual(item1.status_item, ItemPedidoVenda.StatusItem.PARCIAL)
        self.assertEqual(item2.status_item, ItemPedidoVenda.StatusItem.FATURADO)

        def _row(it: ItemPedidoVenda, **patch):
            row = {
                'id': it.pk,
                'produto_id': it.produto_id,
                'quantidade': str(it.quantidade),
                'quantidade_negociada': str(it.quantidade_negociada),
                'valor_unitario': str(it.valor_unitario),
                'preco_por_unidade_negociada': str(it.preco_por_unidade_negociada),
                'desconto': str(it.desconto),
                'unidade_negociada': it.unidade_negociada or 'PC',
                'pedido_cliente_numero': it.pedido_cliente_numero,
                'pedido_cliente_item': it.pedido_cliente_item,
            }
            row.update(patch)
            return row

        # Item PARCIAL: permite ajustar OC/item para o saldo restante
        ok_parcial = self.client.patch(
            f'/api/pedidos-venda/{pedido.pk}/',
            {
                'itens': [
                    _row(item1, pedido_cliente_numero='OC-SALDO-2', pedido_cliente_item='0015'),
                    _row(item2),
                ],
            },
            format='json',
        )
        self.assertEqual(ok_parcial.status_code, status.HTTP_200_OK, ok_parcial.data)
        item1.refresh_from_db()
        self.assertEqual(item1.pedido_cliente_numero, 'OC-SALDO-2')
        self.assertEqual(item1.pedido_cliente_item, '0015')

        # Item FATURADO: bloqueia alteração de OC/item
        blk_item = self.client.patch(
            f'/api/pedidos-venda/{pedido.pk}/',
            {
                'itens': [
                    _row(item1),
                    _row(item2, pedido_cliente_item='9999'),
                ],
            },
            format='json',
        )
        self.assertEqual(blk_item.status_code, status.HTTP_400_BAD_REQUEST)

        # Fatura saldo restante do item1 -> pedido totalmente FATURADO
        fat2 = criar_faturamento_pedido(
            pedido,
            {'itens': [{'item_pedido_id': item1.pk, 'quantidade': '6'}]},
            usuario=self.user,
        )
        confirmar_faturamento_pedido(pedido, fat2['faturamento_id'])
        pedido.refresh_from_db()
        self.assertEqual(pedido.status.upper(), 'FATURADO')

        # Pedido FATURADO: bloqueia envio de itens, mas permite PATCH só de cabeçalho
        blk_ped = self.client.patch(
            f'/api/pedidos-venda/{pedido.pk}/',
            {'itens': [_row(item1), _row(item2)]},
            format='json',
        )
        self.assertEqual(blk_ped.status_code, status.HTTP_400_BAD_REQUEST)

        ok_cab = self.client.patch(
            f'/api/pedidos-venda/{pedido.pk}/',
            {'pedido_cliente_observacao': 'Obs ajustada no cabeçalho'},
            format='json',
        )
        self.assertEqual(ok_cab.status_code, status.HTTP_200_OK, ok_cab.data)
