"""Testes da Etapa 7: Escopo Técnico / ItemOportunidade e pré-preenchimento de proposta."""

from __future__ import annotations

import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.cadastros.models import Cliente
from apps.crm.models import HistoricoOportunidade, ItemOportunidade, Oportunidade
from apps.produtos.models import FamiliaProduto, Produto


def _suf() -> str:
    return uuid.uuid4().hex[:8]


class ItemOportunidadeApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(f'crm_item_{_suf()}', password='secret')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.cliente = Cliente.objects.create(
            razao_social=f'Cliente Escopo {_suf()}',
            cnpj='33444555000161',
            uf='SP',
        )
        familia = FamiliaProduto.objects.create(
            codigo_figura=f'IE{_suf()}'[:16],
            descricao_base=f'Família Escopo {_suf()}',
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA,
            tipo_dimensional=FamiliaProduto.TipoDimensional.NPS,
            categoria_produto=FamiliaProduto.CategoriaProduto.PRODUTO_TECNICO,
        )
        self.produto = Produto.objects.create(
            familia=familia,
            descricao='Válvula Esfera Tripartida 2" 300# WCB',
            modo_codigo=Produto.ModoCodigo.MANUAL,
            codigo_completo=f'VE2-{_suf()}',
            unidade='PC',
            ncm='84818200',
        )
        self.opp = Oportunidade.objects.create(
            titulo='Revamp Linha de Vapor',
            cliente=self.cliente,
            etapa=Oportunidade.Etapa.ESPECIFICACAO,
            valor_estimado=Decimal('1000.00'),
            probabilidade=40,
        )

    def test_crud_escopo_tecnico_sem_n_mais_um_e_atualizacao_valor_estimado(self):
        # Validação: item sem produto e sem descrição técnica é rejeitado
        resp_invalido = self.client.post(
            f'/api/crm/oportunidades/{self.opp.pk}/itens-escopo/',
            {'quantidade': '2.000', 'valor_unitario_estimado': '100.00'},
            format='json',
        )
        self.assertEqual(resp_invalido.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('descricao_tecnica', resp_invalido.data)

        # Validação: quantidade <= 0 é rejeitada
        resp_qtd = self.client.post(
            f'/api/crm/oportunidades/{self.opp.pk}/itens-escopo/',
            {'descricao_tecnica': 'Atuador pneumático', 'quantidade': '0'},
            format='json',
        )
        self.assertEqual(resp_qtd.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('quantidade', resp_qtd.data)

        # 1) Item vinculado a produto do catálogo (auto-preenche descricao_tecnica do produto)
        resp_i1 = self.client.post(
            f'/api/crm/oportunidades/{self.opp.pk}/itens-escopo/',
            {
                'produto_id': self.produto.pk,
                'quantidade': '3.000',
                'valor_unitario_estimado': '1500.00',
                'observacao_tecnica': 'Vedação PTFE reforçado',
            },
            format='json',
        )
        self.assertEqual(resp_i1.status_code, status.HTTP_201_CREATED, resp_i1.data)
        self.assertEqual(resp_i1.data['produto_id'], self.produto.pk)
        self.assertEqual(resp_i1.data['produto_codigo'], self.produto.codigo_completo)
        self.assertEqual(resp_i1.data['produto_ncm'], '84818200')
        self.assertEqual(resp_i1.data['produto_unidade'], 'PC')
        self.assertEqual(resp_i1.data['descricao_tecnica'], self.produto.descricao)
        self.assertEqual(resp_i1.data['valor_total_estimado'], 4500.0)
        # Sem flag atualizar_valor_estimado, mantém valor_estimado original
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.valor_estimado, Decimal('1000.00'))

        # 2) Item técnico avulso (sem produto) com atualizar_valor_estimado=True
        resp_i2 = self.client.post(
            f'/api/crm/oportunidades/{self.opp.pk}/itens-escopo/',
            {
                'descricao_tecnica': 'Kit flange sobreposto 2" A105',
                'quantidade': '2.000',
                'valor_unitario_estimado': '250.00',
                'observacao_tecnica': 'Com juntas espiraladas',
                'atualizar_valor_estimado': True,
            },
            format='json',
        )
        self.assertEqual(resp_i2.status_code, status.HTTP_201_CREATED, resp_i2.data)
        self.assertIsNone(resp_i2.data['produto_id'])
        self.assertEqual(resp_i2.data['valor_total_estimado'], 500.0)
        self.assertEqual(resp_i2.data['valor_escopo_estimado'], 5000.0)
        self.assertEqual(resp_i2.data['oportunidade_valor_estimado'], '5000.00')

        self.opp.refresh_from_db()
        self.assertEqual(self.opp.valor_estimado, Decimal('5000.00'))
        self.assertTrue(
            HistoricoOportunidade.objects.filter(
                oportunidade=self.opp,
                tipo=HistoricoOportunidade.Tipo.VALOR_ALTERADO,
            ).exists(),
        )

        # 3) Listagem dedicada sem N+1: 1 opp + 1 select_related itens/produto = 2 queries
        with self.assertNumQueries(2):
            resp_list = self.client.get(f'/api/crm/oportunidades/{self.opp.pk}/itens-escopo/')
        self.assertEqual(resp_list.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_list.data['count'], 2)
        self.assertEqual(resp_list.data['valor_escopo_estimado'], 5000.0)

        # 4) Detalhe da oportunidade expõe itens_escopo pré-carregados (para /propostas/nova?oportunidade_id=)
        # Queries constantes (4): 1 opp + 1 prefetch propostas + 1 prefetch itens_escopo JOIN produto + 1 prefetch stakeholders
        with self.assertNumQueries(4):
            resp_det = self.client.get(f'/api/crm/oportunidades/{self.opp.pk}/')
        self.assertEqual(resp_det.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_det.data['itens_escopo_count'], 2)
        self.assertEqual(resp_det.data['valor_escopo_estimado'], 5000.0)
        self.assertEqual(len(resp_det.data['itens_escopo']), 2)
        self.assertEqual(resp_det.data['itens_escopo'][0]['produto_id'], self.produto.pk)
        self.assertIsNone(resp_det.data['itens_escopo'][1]['produto_id'])

        # 5) Editar item e aplicar soma explicitamente via endpoint aplicar-valor-escopo
        item2_id = resp_i2.data['id']
        resp_patch = self.client.patch(
            f'/api/crm/oportunidades/{self.opp.pk}/itens-escopo/{item2_id}/',
            {'quantidade': '4.000'},
            format='json',
        )
        self.assertEqual(resp_patch.status_code, status.HTTP_200_OK, resp_patch.data)
        self.assertEqual(resp_patch.data['valor_total_estimado'], 1000.0)
        self.assertEqual(resp_patch.data['valor_escopo_estimado'], 5500.0)

        resp_aplicar = self.client.post(f'/api/crm/oportunidades/{self.opp.pk}/aplicar-valor-escopo/')
        self.assertEqual(resp_aplicar.status_code, status.HTTP_200_OK, resp_aplicar.data)
        self.assertEqual(resp_aplicar.data['valor_estimado'], '5500.00')
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.valor_estimado, Decimal('5500.00'))

        # 6) Excluir item com atualizar_valor_estimado=1
        resp_del = self.client.delete(
            f'/api/crm/oportunidades/{self.opp.pk}/itens-escopo/{item2_id}/?atualizar_valor_estimado=1',
        )
        self.assertEqual(resp_del.status_code, status.HTTP_200_OK, resp_del.data)
        self.assertTrue(resp_del.data['deleted'])
        self.assertEqual(resp_del.data['valor_escopo_estimado'], 4500.0)
        self.assertEqual(ItemOportunidade.objects.filter(oportunidade=self.opp).count(), 1)
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.valor_estimado, Decimal('4500.00'))
