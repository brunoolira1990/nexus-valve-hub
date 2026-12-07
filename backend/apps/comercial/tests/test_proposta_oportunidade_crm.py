"""Etapa 1 CRM <-> Comercial: vínculo Proposta -> Oportunidade, filtros e validação."""

from __future__ import annotations

import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente, Empresa
from apps.comercial.converter_proposta_pedido import converter_proposta_em_pedido_venda
from apps.comercial.models import PedidoVenda, Proposta
from apps.crm.models import Lead, Oportunidade
from apps.produtos.models import FamiliaProduto, Produto


def _suf() -> str:
    return uuid.uuid4().hex[:8]


class PropostaOportunidadeVinculoTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(f'crm_com_{_suf()}', password='secret')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.empresa = Empresa.objects.create(
            razao_social=f'Emitente Teste {_suf()}',
            cnpj='22333444000182',
            uf='SP',
        )
        self.cliente_a = Cliente.objects.create(
            razao_social=f'Cliente A {_suf()}',
            cnpj='11222333000181',
            uf='SP',
        )
        self.cliente_b = Cliente.objects.create(
            razao_social=f'Cliente B {_suf()}',
            cnpj='33444555000190',
            uf='RJ',
        )
        familia = FamiliaProduto.objects.create(
            codigo_figura=f'FC{_suf()}'[:16],
            descricao_base=f'Família CRM {_suf()}',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
        )
        self.produto = Produto.objects.create(
            familia=familia,
            descricao=f'Válvula CRM {_suf()}',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo=f'VC-{_suf()}',
            unidade='PC',
            ncm='84818200',
        )

    def _item_payload(self, valor: float = 250.0) -> list[dict]:
        return [
            {
                'produto_id': self.produto.pk,
                'quantidade': 2,
                'valor_unitario': valor,
                'preco_por_unidade_negociada': valor,
            },
        ]

    def test_criar_proposta_vinculada_a_oportunidade_com_mesmo_cliente(self):
        oportunidade = Oportunidade.objects.create(
            titulo='Fornecimento válvulas planta SP',
            cliente=self.cliente_a,
            etapa=Oportunidade.Etapa.PROPOSTA,
            status=Oportunidade.Status.ABERTA,
            valor_estimado=Decimal('1500.00'),
        )

        resp = self.client.post(
            '/api/propostas/',
            {
                'cliente_id': self.cliente_a.pk,
                'oportunidade_id': oportunidade.pk,
                'empresa_emitente_id': self.empresa.pk,
                'itens': self._item_payload(),
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        self.assertEqual(resp.data['oportunidade_id'], oportunidade.pk)
        self.assertEqual(resp.data['oportunidade_titulo'], oportunidade.titulo)
        self.assertEqual(resp.data['oportunidade_status'], Oportunidade.Status.ABERTA)
        self.assertEqual(resp.data['oportunidade_etapa'], Oportunidade.Etapa.PROPOSTA)

        proposta = Proposta.objects.get(pk=resp.data['id'])
        self.assertEqual(proposta.oportunidade_id, oportunidade.pk)

    def test_criar_proposta_cliente_avulso_a_partir_de_oportunidade_com_lead(self):
        lead = Lead.objects.create(nome='Prospect Usinagem', uf='MG')
        oportunidade = Oportunidade.objects.create(
            titulo='Cotação inicial prospect',
            lead=lead,
            etapa=Oportunidade.Etapa.QUALIFICACAO,
            valor_estimado=Decimal('800.00'),
        )

        resp = self.client.post(
            '/api/propostas/',
            {
                'cliente_avulso_nome': 'Prospect Usinagem',
                'uf_destino_avulso': 'MG',
                'oportunidade_id': oportunidade.pk,
                'empresa_emitente_id': self.empresa.pk,
                'itens': self._item_payload(100.0),
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        self.assertIsNone(resp.data['cliente_id'])
        self.assertEqual(resp.data['oportunidade_id'], oportunidade.pk)
        self.assertEqual(resp.data['oportunidade_titulo'], oportunidade.titulo)

    def test_rejeita_proposta_quando_cliente_diverge_da_oportunidade(self):
        oportunidade = Oportunidade.objects.create(
            titulo='Negociação Cliente A',
            cliente=self.cliente_a,
            valor_estimado=Decimal('5000.00'),
        )

        resp = self.client.post(
            '/api/propostas/',
            {
                'cliente_id': self.cliente_b.pk,
                'oportunidade_id': oportunidade.pk,
                'empresa_emitente_id': self.empresa.pk,
                'itens': self._item_payload(),
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('oportunidade_id', resp.data)

    def test_filtrar_propostas_por_oportunidade_id(self):
        opp_1 = Oportunidade.objects.create(titulo='Opp 1', cliente=self.cliente_a)
        opp_2 = Oportunidade.objects.create(titulo='Opp 2', cliente=self.cliente_a)

        r1 = self.client.post(
            '/api/propostas/',
            {
                'cliente_id': self.cliente_a.pk,
                'oportunidade_id': opp_1.pk,
                'empresa_emitente_id': self.empresa.pk,
                'itens': self._item_payload(120.0),
            },
            format='json',
        )
        r2 = self.client.post(
            '/api/propostas/',
            {
                'cliente_id': self.cliente_a.pk,
                'oportunidade_id': opp_2.pk,
                'empresa_emitente_id': self.empresa.pk,
                'itens': self._item_payload(300.0),
            },
            format='json',
        )
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED, r1.data)
        self.assertEqual(r2.status_code, status.HTTP_201_CREATED, r2.data)

        resp = self.client.get(f'/api/propostas/?oportunidade_id={opp_1.pk}')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ids = [row['id'] for row in resp.data['results']]
        self.assertEqual(ids, [r1.data['id']])

        resp_invalido = self.client.get('/api/propostas/?oportunidade_id=abc')
        self.assertEqual(resp_invalido.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(resp_invalido.data['count'], 2)

    def test_excluir_oportunidade_mantem_proposta_com_oportunidade_nula(self):
        oportunidade = Oportunidade.objects.create(titulo='Opp temporária', cliente=self.cliente_a)
        resp = self.client.post(
            '/api/propostas/',
            {
                'cliente_id': self.cliente_a.pk,
                'oportunidade_id': oportunidade.pk,
                'empresa_emitente_id': self.empresa.pk,
                'itens': self._item_payload(),
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        proposta_id = resp.data['id']

        oportunidade.delete()

        proposta = Proposta.objects.get(pk=proposta_id)
        self.assertIsNone(proposta.oportunidade_id)

    def test_conversao_proposta_vinculada_preserva_pedido_cliente_e_reflete_na_oportunidade(self):
        oportunidade = Oportunidade.objects.create(
            titulo='Venda completa válvulas',
            cliente=self.cliente_a,
            etapa=Oportunidade.Etapa.NEGOCIACAO,
        )
        resp = self.client.post(
            '/api/propostas/',
            {
                'cliente_id': self.cliente_a.pk,
                'oportunidade_id': oportunidade.pk,
                'empresa_emitente_id': self.empresa.pk,
                'status': 'Aprovada',
                'condicao_pagamento_texto': 'À vista',
                'itens': self._item_payload(400.0),
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        proposta = Proposta.objects.get(pk=resp.data['id'])

        resultado = converter_proposta_em_pedido_venda(proposta)
        pedido = PedidoVenda.objects.get(pk=resultado['pedido_id'])
        pedido.pedido_cliente_numero = 'OC-CLIENT-9001'
        pedido.save(update_fields=['pedido_cliente_numero'])

        opp_resp = self.client.get(f'/api/crm/oportunidades/{oportunidade.pk}/')
        self.assertEqual(opp_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(opp_resp.data['propostas_count'], 1)
        self.assertEqual(opp_resp.data['propostas_resumo'][0]['id'], proposta.pk)
        self.assertEqual(len(opp_resp.data['pedidos_venda_resumo']), 1)
        self.assertEqual(opp_resp.data['pedidos_venda_resumo'][0]['id'], pedido.pk)
        self.assertEqual(opp_resp.data['pedidos_venda_resumo'][0]['proposta_id'], proposta.pk)

        pedido.refresh_from_db()
        self.assertEqual(pedido.pedido_cliente_numero, 'OC-CLIENT-9001')
